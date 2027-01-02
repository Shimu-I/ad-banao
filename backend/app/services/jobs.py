"""JobService: queue long ad work for the worker, and let the person who asked follow it.

Only that the product, brief or ad is in the workspace is checked before queueing; every other rule is checked by the
use case itself when the job runs, and a refusal is kept on the job exactly as the request would have answered it.
"""

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from app.core.errors import NotFoundError
from app.domain.jobs import MAX_ATTEMPTS, JobKind, JobStatus
from app.domain.sentences import say
from app.jobs.queue import JobQueue
from app.jobs.worker import JobWorker
from app.repositories import AdRepository, BriefRepository, ProductRepository
from app.schemas.ads import AdAiBackground, AdCreate, AdRewrite, AdUpdate
from app.schemas.jobs import JobAccepted, JobRead
from app.services.uow import UnitOfWork
from app.services.workspaces import scope


class JobService:
    """Queue and follow jobs for one request.

    Args:
        units: Opens a unit of work.
        worker: The app's running worker, or None when it has none (SQLite).
        inline: Runs the job before the request answers when there is no worker.
    """

    def __init__(self, units: Callable[[], UnitOfWork], worker: JobWorker | None, inline: JobWorker) -> None:
        """Keep the request's resources."""
        self._units = units
        self._worker = worker
        self._inline = inline

    def create_draft(self, user_id: int, product_id: int, command: AdCreate) -> JobAccepted:
        """Queue the making of a draft ad."""
        with self._units() as uow:
            if ProductRepository(uow.session).get(scope(uow, user_id), product_id) is None:
                raise NotFoundError(say("missing.product"))
        return self._enqueue(user_id, JobKind.AD_GENERATE_COPY, {"product_id": product_id}, command)

    def create_variants(self, user_id: int, brief_id: int) -> JobAccepted:
        """Queue the making of three suggested ads for a brief."""
        with self._units() as uow:
            if BriefRepository(uow.session).get(scope(uow, user_id), brief_id) is None:
                raise NotFoundError(say("missing.brief"))
        return self._enqueue(user_id, JobKind.AD_VARIANTS, {"brief_id": brief_id})

    def edit(self, user_id: int, ad_id: int, command: AdUpdate) -> JobAccepted:
        """Queue an edit, which draws the ad again."""
        return self._change(user_id, JobKind.AD_RENDER, ad_id, command)

    def rewrite_field(self, user_id: int, ad_id: int, command: AdRewrite) -> JobAccepted:
        """Queue new AI wording for one text."""
        return self._change(user_id, JobKind.AD_GENERATE_COPY, ad_id, command)

    def set_ai_background(self, user_id: int, ad_id: int, command: AdAiBackground) -> JobAccepted:
        """Queue the painting of an AI background."""
        return self._change(user_id, JobKind.AD_AI_BACKGROUND, ad_id, command)

    def give_opinion(self, user_id: int, ad_id: int, version_no: int) -> JobAccepted:
        """Queue an AI's look at the finished ad."""
        self._find_ad(user_id, ad_id)
        return self._enqueue(user_id, JobKind.AD_OPINION, {"ad_id": ad_id, "version_no": version_no})

    def read(self, user_id: int, job_id: int) -> JobRead:
        """A job's state; another person's job looks exactly like a missing one."""
        with self._units() as uow:
            job = JobQueue(uow.session).get_owned(user_id, job_id)
            if job is None:
                raise NotFoundError(say("missing.job"))
            return JobRead.model_validate(job)

    def _change(self, user_id: int, kind: JobKind, ad_id: int, command: BaseModel) -> JobAccepted:
        self._find_ad(user_id, ad_id)
        return self._enqueue(user_id, kind, {"ad_id": ad_id}, command)

    def _find_ad(self, user_id: int, ad_id: int) -> None:
        with self._units() as uow:
            if AdRepository(uow.session).get(scope(uow, user_id), ad_id) is None:
                raise NotFoundError(say("missing.ad"))

    def _enqueue(
        self, user_id: int, kind: JobKind, target: dict[str, Any], command: BaseModel | None = None
    ) -> JobAccepted:
        # Only what was sent: for an edit, a field left out and a field set to null mean different things.
        sent = command.model_dump(mode="json", exclude_unset=True) if command else {}
        with self._units() as uow:
            payload = {**target, "workspace_id": scope(uow, user_id), "command": sent}  # the job outlives the request
            # Without a worker nobody would come back for a second attempt.
            attempts = MAX_ATTEMPTS if self._worker is not None else 1
            job = JobQueue(uow.session).enqueue(user_id, kind, payload, max_attempts=attempts)
            uow.commit()
            job_id = job.id
        if self._worker is not None:
            self._worker.wake()
            return JobAccepted(job_id=job_id, status=JobStatus.QUEUED)
        self._inline.run_next(job_id)
        return JobAccepted(job_id=job_id, status=self.read(user_id, job_id).status)
