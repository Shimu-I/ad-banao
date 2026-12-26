"""Long work as jobs (docs/testing/api.md, API-JOB-*; P2-08): `Prefer: respond-async` answers 202 with a job to poll."""

import json
from contextlib import nullcontext

import pytest
from sqlalchemy import func, select

from app.core.config import get_settings
from app.db.models import Ad
from app.jobs.worker import JobWorker
from app.services import ads as ads_service
from app.services.ad_jobs import ad_job_handler
from tests.support.plugin import use_ai_providers

ASYNC = {"Prefer": "respond-async"}
COPY = {"description": "Mustard oil.", "headline": "Fresh Mustard Oil", "tagline": "Cold pressed", "cta": "Order now"}


@pytest.fixture
def background(api_app, db_session):
    """Give the app a worker that runs a job only when the test says so: `background(providers).run_next()`."""

    def install(providers=()) -> JobWorker:
        def sessions():
            return nullcontext(db_session)

        storage = api_app.state.resources.storage
        worker = JobWorker(sessions, ad_job_handler(sessions, storage, list(providers), get_settings()))
        api_app.state.job_worker = worker
        return worker

    return install


def _generate(seller, body=None):
    return seller.client.post(f"/api/v1/products/{seller.product['id']}/ads", json=body or {}, headers=ASYNC)


@pytest.mark.tc("API-JOB-001")
def test_generation_is_queued_runs_and_links_the_ad(user_a, background):
    seen = []

    class Watching:
        name = "scripted"

        def complete(self, prompt):
            seen.append(user_a.client.get(location).json()["status"])
            return json.dumps(COPY)

    worker = background([Watching()])
    accepted = _generate(user_a)
    location = accepted.headers["Location"]
    job = accepted.json()

    assert accepted.status_code == 202
    assert location == f"/api/v1/jobs/{job['job_id']}"
    assert user_a.client.get(location).json()["status"] == "queued"
    assert user_a.client.get("/api/v1/ads").json()["items"] == []  # nothing was made inside the request

    assert worker.run_next() is True

    done = user_a.client.get(location).json()
    assert seen == ["running"]
    assert (done["status"], done["error"]) == ("succeeded", None)
    ad = user_a.client.get(f"/api/v1/ads/{done['result']['ad_id']}").json()
    assert ad["headline"] == COPY["headline"]
    image = user_a.client.get(ad["image_url"])
    assert image.headers["ETag"] == f'"{done["result"]["content_hash"]}"'  # the exact content the job made


@pytest.mark.tc("API-JOB-002")
def test_another_persons_job_does_not_exist(user_a, user_b, background):
    background()
    job_id = _generate(user_a).json()["job_id"]

    assert user_a.client.get(f"/api/v1/jobs/{job_id}").status_code == 200
    assert user_b.client.get(f"/api/v1/jobs/{job_id}").status_code == 404


@pytest.mark.tc("API-JOB-002")
def test_nobody_can_queue_work_on_another_persons_ad(user_a, user_b, background):
    background()

    assert _generate(user_b).status_code == 202
    stranger = user_b.client.post(f"/api/v1/products/{user_a.product['id']}/ads", json={}, headers=ASYNC)
    assert stranger.status_code == 404


@pytest.mark.tc("API-JOB-001")
def test_a_refused_job_carries_the_same_error_the_request_would(user_a, background, api_app, monkeypatch):
    ad = user_a.client.post(f"/api/v1/products/{user_a.product['id']}/ads", json={}).json()
    use_ai_providers(api_app, monkeypatch, [])
    direct = user_a.client.post(f"/api/v1/ads/{ad['id']}/rewrite", json={"field": "headline"})
    worker = background()
    queued = user_a.client.post(f"/api/v1/ads/{ad['id']}/rewrite", json={"field": "headline"}, headers=ASYNC)

    worker.run_next()

    job = user_a.client.get(f"/api/v1/jobs/{queued.json()['job_id']}").json()
    assert (job["status"], job["error"]["status"]) == ("failed", direct.status_code)
    refusal = direct.json()["error"]
    assert (job["error"]["message"], job["error"]["details"]) == (refusal["message"], refusal["details"])
    assert job["error"]["code"] == refusal["code"]


@pytest.mark.tc("API-JOB-001")
def test_an_edit_can_be_drawn_as_a_job_and_keeps_what_was_not_sent(user_a, background):
    ad = user_a.client.post(
        f"/api/v1/products/{user_a.product['id']}/ads", json={"background": None, "tagline": "Keep me"}
    ).json()
    worker = background()
    queued = user_a.client.patch(f"/api/v1/ads/{ad['id']}", json={"headline": "New words"}, headers=ASYNC)

    worker.run_next()

    assert queued.status_code == 202
    after = user_a.client.get(f"/api/v1/ads/{ad['id']}").json()
    assert (after["headline"], after["tagline"]) == ("New words", "Keep me")


@pytest.mark.tc("UT-JOB-001")
def test_a_crash_without_a_worker_ends_the_job_instead_of_leaving_it_queued(user_a, monkeypatch):
    def broken(*_args, **_kwargs):
        raise RuntimeError("the renderer fell over")

    monkeypatch.setattr("app.services.ads.render_scene", broken)
    job = user_a.client.get(_generate(user_a).headers["Location"]).json()

    assert (job["status"], job["error"]["status"]) == ("failed", 500)


@pytest.mark.tc("API-JOB-001")
def test_without_a_worker_the_job_is_finished_when_the_answer_arrives(user_a, db_session):
    job_id = _generate(user_a).json()["job_id"]

    job = user_a.client.get(f"/api/v1/jobs/{job_id}").json()
    assert job["status"] == "succeeded"
    assert db_session.scalar(select(func.count(Ad.id)).where(Ad.id == job["result"]["ad_id"])) == 1


@pytest.mark.tc("API-JOB-001")
def test_ads_drawn_inside_requests_take_turns(user_a, api_app, monkeypatch):
    free_while_drawing = []
    turn = api_app.state.resources.drawing_turn
    real = ads_service.render_scene

    def watched(scene, storage):
        free = turn.acquire(blocking=False)
        if free:
            turn.release()
        free_while_drawing.append(free)
        return real(scene, storage)

    monkeypatch.setattr(ads_service, "render_scene", watched)
    path = f"/api/v1/products/{user_a.product['id']}/ads"
    assert user_a.client.post(path, json={}).status_code == 201
    assert _generate(user_a).status_code == 202  # no worker: the job runs inside this request

    assert free_while_drawing == [False, False]
    assert turn.acquire(blocking=False)  # given back afterwards
    turn.release()
