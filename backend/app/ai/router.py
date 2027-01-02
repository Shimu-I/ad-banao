"""The AI router: tries the providers of a task in order and checks that the reply has the right shape.

A provider is passed over for the rest of the day (UTC) when its daily budget is used up, when it reports that its quota
is reached, or after two failures in a row. A reply with the wrong shape gets one repair call before it is a failure.
The app counts the calls in the database (app/services/provider_calls.py), so a restart changes no budget. Which
provider is passed over after failures is known only to this process.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from enum import StrEnum
from threading import Lock
from typing import Generic, Protocol, TypeVar, runtime_checkable

from pydantic import BaseModel, ValidationError

from app.domain.generation import Provider, ProviderError, QuotaReachedError, json_object

FAILURES_BEFORE_SKIP = 2

T = TypeVar("T", bound=BaseModel)


class AiTask(StrEnum):
    """What an AI is asked to do. Each task has its own list of providers."""

    COPY = "copy"
    BRIEF = "brief"
    PLAN = "plan"
    VISION = "vision"
    CRITIQUE = "critique"


@dataclass(frozen=True)
class AiRequest:
    """What is sent to a provider: the prompt and, for a vision task, one JPEG."""

    prompt: str
    image: bytes | None = None


@dataclass(frozen=True)
class AiResult(Generic[T]):
    """A reply that fits the schema, who gave it, and its text as it was received."""

    value: T
    provider: str
    raw: str


@runtime_checkable
class VisionProvider(Protocol):
    """A provider that can also look at a picture."""

    name: str

    def complete_with_image(self, prompt: str, image: bytes) -> str:
        """Return the model's reply text for the prompt about this JPEG."""
        ...


class CallCounts(Protocol):
    """Where the calls per provider and UTC day are counted."""

    def take(self, provider: str, day: date, limit: int | None) -> bool:
        """Count one call, or return False when the day already has `limit` calls; None means no limit.

        It has to be one step, so parallel calls cannot pass the limit together. It may raise ProviderError when it
        cannot count, and then the call is not made.
        """
        ...

    def used(self, provider: str, day: date) -> int:
        """How many calls the provider got on the day."""
        ...


class CallsInMemory:
    """Counts for as long as the object lives: for tests, and for a single check outside the app."""

    def __init__(self) -> None:
        """Start with nothing used."""
        self._lock = Lock()
        self._calls: dict[tuple[date, str], int] = {}

    def take(self, provider: str, day: date, limit: int | None) -> bool:
        """Count one call, or return False when the day already has `limit` calls."""
        with self._lock:
            calls = self._calls.get((day, provider), 0)
            if limit is not None and calls >= limit:
                return False
            self._calls[day, provider] = calls + 1
            return True

    def used(self, provider: str, day: date) -> int:
        """How many calls the provider got on the day."""
        with self._lock:
            return self._calls.get((day, provider), 0)


@dataclass
class _Today:
    """The failures since midnight UTC."""

    day: date
    failures: dict[tuple[AiTask, str], int] = field(default_factory=dict)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class AiRouter:
    """Sends each task to the first provider that is in good health and within its budget.

    Args:
        chains: The providers of each task, in the order they are tried.
        budgets: The most calls a day for each provider name, over all tasks; a name that is missing has no limit.
        now: The clock, for tests.
        calls: Where calls are counted; without it, in the memory of this router.
        reserves: How many calls of every budget a task leaves for the other tasks.
    """

    def __init__(
        self,
        chains: Mapping[AiTask, Sequence[Provider | VisionProvider]],
        budgets: Mapping[str, int],
        now: Callable[[], datetime] = _utc_now,
        calls: CallCounts | None = None,
        reserves: Mapping[AiTask, int] | None = None,
    ) -> None:
        """Start with nothing used and every provider in good health."""
        self._chains, self._budgets, self._now = chains, budgets, now
        self._reserves = reserves or {}
        self._calls = calls if calls is not None else CallsInMemory()
        self._lock = Lock()
        self._state = _Today(now().date())

    def run(
        self, task: AiTask, payload: AiRequest, schema: type[T], check: Callable[[T], None] | None = None
    ) -> AiResult[T]:
        """Return the first reply that fits the schema and passes the check.

        Args:
            task: Whose providers are asked.
            payload: What they get.
            schema: The shape of a reply.
            check: Raises ProviderError for a reply that has the shape but cannot be used; the provider is told why.

        Raises:
            ProviderError: No provider gave one; the message lists the reason for each.
        """
        reasons = []
        for provider in self._chains.get(task, ()):
            try:
                return self.ask(provider, task, payload, schema, check)
            except ProviderError as exc:
                reasons.append(f"{provider.name}: {exc}")
        raise ProviderError("; ".join(reasons) or "no AI service is set up for this task")

    def writers(self, task: AiTask, schema: type[BaseModel]) -> list[Provider]:
        """The task's text providers, each behind this router's budget, health and repair.

        For callers that judge a reply by more than its shape, such as generate_copy with its fact check.
        """
        return [_RoutedProvider(self, p, task, schema) for p in self._chains.get(task, ()) if isinstance(p, Provider)]

    def is_set_up(self, task: AiTask) -> bool:
        """True when at least one provider is configured for the task."""
        return bool(self._chains.get(task))

    def used_today(self, provider: str) -> int:
        """How many calls this provider got since midnight UTC."""
        return self._calls.used(provider, self._now().date())

    def ask(
        self,
        provider: Provider | VisionProvider,
        task: AiTask,
        payload: AiRequest,
        schema: type[T],
        check: Callable[[T], None] | None = None,
    ) -> AiResult[T]:
        """Ask one provider of the task, with one repair call for a reply of the wrong shape or that fails the check.

        Raises:
            ProviderError: It is passed over today, it did not answer, or its repaired reply does not fit either.
        """
        self._check_health(task, provider.name)
        self._count_call(task, provider.name)
        try:
            raw = _send(provider, payload)
            try:
                value = _read(raw, schema, check)
            except ProviderError as problem:
                self._count_call(task, provider.name)
                raw = _send(provider, AiRequest(_repair_prompt(payload.prompt, problem), payload.image))
                value = _read(raw, schema, check)
        except ProviderError as exc:
            self._note_failure(task, provider.name, for_the_day=isinstance(exc, QuotaReachedError))
            raise
        self._note_success(task, provider.name)
        return AiResult(value, provider.name, raw)

    def _today(self) -> _Today:
        """Today's failures, new after midnight; call it only while holding the lock."""
        day = self._now().date()
        if day != self._state.day:
            self._state = _Today(day)
        return self._state

    def _check_health(self, task: AiTask, name: str) -> None:
        with self._lock:
            if self._today().failures.get((task, name), 0) >= FAILURES_BEFORE_SKIP:
                raise ProviderError("not tried again today after a used-up quota or repeated failures")

    def _count_call(self, task: AiTask, name: str) -> None:
        """Count a call before it is made, so parallel calls cannot pass the budget together."""
        budget = self._budgets.get(name)
        if budget is not None:
            budget = max(0, budget - self._reserves.get(task, 0))
        if not self._calls.take(name, self._now().date(), budget):
            raise QuotaReachedError(f"today's limit of {budget} calls is used up")

    def _note_failure(self, task: AiTask, name: str, *, for_the_day: bool) -> None:
        with self._lock:
            failures = self._today().failures
            failures[task, name] = FAILURES_BEFORE_SKIP if for_the_day else failures.get((task, name), 0) + 1

    def _note_success(self, task: AiTask, name: str) -> None:
        with self._lock:
            self._today().failures.pop((task, name), None)


class _RoutedProvider:
    """One provider of a task, called through the router; it looks like any other text provider."""

    def __init__(self, router: AiRouter, provider: Provider, task: AiTask, schema: type[BaseModel]) -> None:
        self._router, self._provider, self._task, self._schema = router, provider, task, schema
        self.name = provider.name
        self.model = getattr(provider, "model", "")

    def complete(self, prompt: str) -> str:
        """Return a reply that fits the schema, or raise ProviderError."""
        return self._router.ask(self._provider, self._task, AiRequest(prompt), self._schema).raw


def _send(provider: Provider | VisionProvider, payload: AiRequest) -> str:
    if payload.image is None:
        if isinstance(provider, Provider):
            return provider.complete(payload.prompt)
        raise ProviderError("it only reads pictures")
    if isinstance(provider, VisionProvider):
        return provider.complete_with_image(payload.prompt, payload.image)
    raise ProviderError("it cannot read pictures")


def _read(raw: str, schema: type[T], check: Callable[[T], None] | None) -> T:
    """The reply as the schema's type. The error names the fields but never repeats the reply's own text."""
    data = json_object(raw)
    try:
        value = schema.model_validate(data)
    except ValidationError as exc:
        problems = [f"{'.'.join(str(part) for part in e['loc'])}: {e['type']}" for e in exc.errors()]
        raise ProviderError(f"the reply had the wrong shape ({', '.join(problems)})") from exc
    if check:
        check(value)
    return value


def _repair_prompt(prompt: str, problem: ProviderError) -> str:
    """Ask again. The original request comes last and unchanged, so the facts in it stay the only data."""
    return (
        f"Your last reply to the request below could not be used: {problem}. "
        "Answer it again with one JSON object that has every key it asks for, and nothing else.\n\n"
        f"{prompt}"
    )
