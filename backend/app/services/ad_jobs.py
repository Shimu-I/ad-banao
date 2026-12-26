"""What the ad jobs do: each one is a single AdService use case, run by the job worker instead of the request.

A job may run twice (its worker can die after saving the ad and before saying so). For a change to an ad that repeats
the same change; for a new ad it can leave a second draft, which the person can see and ignore.
"""

from contextlib import AbstractContextManager
from typing import Any

from app.core.config import Settings
from app.domain.generation import Provider
from app.domain.jobs import JobKind
from app.jobs.queue import ClaimedJob
from app.jobs.worker import Handler, Sessions
from app.schemas.ads import AdAiBackground, AdCreate, AdRead, AdRewrite, AdUpdate
from app.schemas.jobs import JobResult
from app.services.activity_log import activity_log
from app.services.ads import AdService
from app.services.uow import request_units
from app.storage import Storage


def ad_job_handler(
    sessions: Sessions,
    storage: Storage,
    providers: list[Provider],
    settings: Settings,
    drawing_turn: AbstractContextManager[object] | None = None,
) -> Handler:
    """A job handler that gives every job its own session and AdService.

    The worker runs one job at a time, so it needs no drawing_turn; jobs run inside requests do (see AdService).
    """

    def handle(job: ClaimedJob) -> dict[str, Any]:
        if job.user_id is None:
            raise ValueError(f"nobody asked for this {job.kind} job")
        with sessions() as session:
            # Jobs queued before P3-03 name no workspace: they belong to the one the person owns.
            units = request_units(session, activity_log(session), job.payload.get("workspace_id"))
            ads = AdService(units, storage, providers, settings, drawing_turn)
            ad = _run(ads, job, job.user_id)
            return JobResult(ad_id=ad.id, content_hash=ads.content_hash(job.user_id, ad.id)).model_dump()

    return handle


def _run(ads: AdService, job: ClaimedJob, user_id: int) -> AdRead:
    command = job.payload["command"]
    if "product_id" in job.payload:
        return ads.create_draft(user_id, job.payload["product_id"], AdCreate.model_validate(command))
    ad_id = job.payload["ad_id"]
    match job.kind:
        case JobKind.AD_GENERATE_COPY:
            return ads.rewrite_field(user_id, ad_id, AdRewrite.model_validate(command))
        case JobKind.AD_AI_BACKGROUND:
            return ads.set_ai_background(user_id, ad_id, AdAiBackground.model_validate(command))
        case JobKind.AD_RENDER:
            return ads.edit(user_id, ad_id, AdUpdate.model_validate(command))
        case _:
            raise ValueError(f"unknown job kind {job.kind}")
