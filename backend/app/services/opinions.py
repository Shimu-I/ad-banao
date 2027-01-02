"""OpinionService: an AI looks at a finished ad when the seller asks for it (P6-12, ADR 0065).

The ad and its brief are read first, the AI is asked with no transaction open, then its opinion is added to the check
of that version. It is advice: the outcome of the check and an approval stay as they are.
"""

import logging
from collections.abc import Callable
from typing import Any

from app.ai.critic import ask_critic, known_of_brand, known_of_brief
from app.ai.router import AiRouter, AiTask
from app.core.errors import ConflictError, UnavailableError
from app.db.conventions import utcnow
from app.db.models import Ad
from app.domain.ads import scene_size
from app.domain.generation import ProviderError
from app.domain.jobs import JobKind
from app.domain.sentences import say
from app.jobs.queue import ClaimedJob
from app.jobs.worker import Handler, Sessions
from app.repositories import CheckRuleRepository
from app.schemas.ads import VerificationRead
from app.schemas.jobs import JobResult
from app.services.ads import brief_of, checked_run, finding_row, owned_ad, rule_context, verification_read
from app.services.planner import brand_voice, plan_input
from app.services.uow import UnitOfWork, request_units
from app.services.uploads import PICTURE_MISSING
from app.services.workspaces import scope
from app.storage import Storage
from app.verification.rules import run_rules
from app.verification.rules.opinion import AiOpinion

logger = logging.getLogger(__name__)


class OpinionService:
    """The AI's opinion for one request or job.

    Args:
        units: Opens a unit of work.
        storage: Where the finished pictures are.
        ai_router: Asks the services that can look at pictures.
    """

    def __init__(self, units: Callable[[], UnitOfWork], storage: Storage, ai_router: AiRouter) -> None:
        """Keep the request's resources."""
        self._units = units
        self._storage = storage
        self._ai_router = ai_router

    def give(self, user_id: int, ad_id: int, version_no: int) -> VerificationRead:
        """Add an AI's opinion to the latest check of this version. A version that has one is not asked about again.

        Raises:
            NotFoundError: The workspace has no such ad.
            ConflictError: The ad shows another version, or this one was not checked; also when that happened while the
                AI was asked.
            UnavailableError: No AI is set up, or none answered (also when today's free calls are used up). Nothing is
                saved then.
        """
        with self._units() as uow:
            ad = owned_ad(uow, scope(uow, user_id), ad_id)
            run = checked_run(uow, ad, version_no)
            if any(one.rule_code == AiOpinion.code for one in run.findings):
                return verification_read(ad, run)
            key, known = ad.rendered_image_path, _known(uow, ad, user_id)
        if not self._ai_router.is_set_up(AiTask.CRITIQUE):
            raise UnavailableError(say("ad.ai_opinion_off"))
        picture = self._storage.get(key) if key else None
        if picture is None:
            raise ConflictError(PICTURE_MISSING)
        try:
            opinion = ask_critic(self._ai_router, picture, known)
        except (ProviderError, OSError) as exc:  # OSError: Pillow cannot read the picture
            logger.warning("no AI gave an opinion on an ad: %s", exc)
            raise UnavailableError(say("ad.ai_no_opinion")) from exc
        with self._units() as uow:
            ad = owned_ad(uow, scope(uow, user_id), ad_id, lock=True)
            run = checked_run(uow, ad, version_no)
            rules = [one for one in CheckRuleRepository(uow.session).definitions() if one.code == AiOpinion.code]
            found = run_rules(rule_context(uow, ad, utcnow(), opinion=opinion), rules, (AiOpinion(),))
            others = [one for one in run.findings if one.rule_code != AiOpinion.code]  # two requests at once
            run.findings = [*others, *(finding_row(one) for one in found)]
            uow.commit()
            uow.session.refresh(run)
            return verification_read(ad, run)


def _known(uow: UnitOfWork, ad: Ad, user_id: int) -> dict[str, Any]:
    """What the AI is told: the brief of the ad as it is now, or only the brand when it has none."""
    if brief := brief_of(uow, ad):
        return known_of_brief(plan_input(uow, ad.workspace_id, user_id, brief))
    brand = ad.product.brand
    return known_of_brand(brand_voice(brand), brand.tone_notes or "", scene_size(ad.scene or {}))


def with_opinions(
    sessions: Sessions, service: Callable[[Callable[[], UnitOfWork]], OpinionService], otherwise: Handler
) -> Handler:
    """A job handler that asks for opinions, in a session of their own, and gives every other job to otherwise.

    Args:
        sessions: Opens a session for one job.
        service: Builds the service that works in the job's units of work.
        otherwise: Handles the other kinds.
    """

    def handle(job: ClaimedJob) -> dict[str, Any]:
        if job.kind != JobKind.AD_OPINION:
            return otherwise(job)
        if job.user_id is None:
            raise ValueError(f"nobody asked for this {job.kind} job")
        with sessions() as session:
            units, ad_id = request_units(session, None, job.payload["workspace_id"]), job.payload["ad_id"]
            service(units).give(job.user_id, ad_id, job.payload["version_no"])
            return JobResult(ad_id=ad_id).model_dump()

    return handle
