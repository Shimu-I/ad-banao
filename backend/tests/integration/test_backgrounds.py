"""BackgroundService: the library first, then a painter, then the app's own drawing (P5-13).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (IT-BG-001 to 004).
"""

import io
import logging
from dataclasses import replace

import pytest
from PIL import Image
from sqlalchemy import func, select

from app.ai.planner.inputs import BrandVoice
from app.ai.planner.plan import make_plan
from app.ai.planner.spec import BackgroundSource
from app.ai.router import AiRouter, AiTask
from app.core.config import Settings
from app.db.models import AiUsage, File
from app.domain.ai_background import AiBackgroundError
from app.domain.backdrops import ColourFamily, LibraryPicture
from app.domain.catalog import FileKind
from app.services import backgrounds as service_module
from app.services.backgrounds import BackgroundService
from app.services.files import register
from app.services.uow import request_units
from app.storage.local import LocalStorage
from tests.unit.test_planner import BRIEF

LIBRARY, GENERATED, PROCEDURAL = BackgroundSource.LIBRARY, BackgroundSource.GENERATED, BackgroundSource.PROCEDURAL
NO_TEXT = '{"text": false, "objects": false, "people": false, "flags": false}'
TEXT = '{"text": true, "objects": false, "people": false, "flags": false}'


def _painting(number):
    out = io.BytesIO()
    Image.new("RGB", (1024, 1024), (number, 90, 60)).save(out, "JPEG")
    return out.getvalue()


def _plan(*sources, **brief):
    plan = make_plan(AiRouter({}, {}), replace(BRIEF, **brief))[0]
    variants = [
        one.model_copy(update={"background": one.background.model_copy(update={"source": source})})
        for one, source in zip(plan.variants, sources, strict=True)
    ]
    return plan.model_copy(update={"variants": tuple(variants)})


class Studio:
    """The service with a painter and a looker that answer as told and note whether a transaction was open."""

    name = "looker"

    def __init__(self, session, folder, *, limit=5, seen=NO_TEXT, without=()):
        self.session, self.seen = session, seen
        self.prompts, self.looks, self.open = [], 0, []
        self.failure = None
        self.storage = LocalStorage(folder)
        self.units = request_units(session)
        keys = {"cloudflare_account_id": "acc", "cloudflare_api_token": "token"} if "painter" not in without else {}
        settings = Settings(_env_file=None, ai_background_daily_limit=limit, **keys)
        router = AiRouter({AiTask.VISION: [self] if "looker" not in without else []}, {})
        self.service = BackgroundService(self.units, self.storage, router, settings)

    def paint(self, _settings, prompt):
        self.open.append(self.session.in_transaction())
        self.prompts.append(prompt)
        if isinstance(self.failure, Exception):
            raise self.failure
        return self.failure or _painting(len(self.prompts))

    def complete_with_image(self, _prompt, _image):
        self.open.append(self.session.in_transaction())
        self.looks += 1
        return self.seen


@pytest.fixture
def person(db_session, model_factories):
    found = model_factories.UserFactory.create_sync().id
    db_session.commit()
    return found


@pytest.fixture
def studio(db_session, person, tmp_path, monkeypatch):
    """Builds a studio; its library is empty unless a test says otherwise."""
    monkeypatch.setattr(service_module, "LIBRARY", ())

    def build(**choices):
        made = Studio(db_session, tmp_path, **choices)
        monkeypatch.setattr("app.providers.backgrounds.generate", made.paint)
        return made

    return build


def _used(session):
    return session.scalar(select(func.coalesce(func.sum(AiUsage.units), 0)))


# --- IT-BG-001: the order --------------------------------------------------------------------------------------------


def test_the_library_comes_first_then_the_painter_and_a_plain_wish_is_drawn(studio, person, db_session, monkeypatch):
    plan = _plan(LIBRARY, GENERATED, PROCEDURAL)
    looks = tuple(variant.palette for variant in plan.variants)
    fitting = LibraryPicture("teal-wash", dark=False, families=frozenset(ColourFamily), looks=looks)
    monkeypatch.setattr(service_module, "LIBRARY", (fitting,))
    made = studio()

    found = made.service.choose(person, plan)

    assert [one.source for one in found] == [LIBRARY, GENERATED, PROCEDURAL]  # one picture is not used twice
    assert (found[0].key, found[0].image) == ("teal-wash", None)
    assert plan.variants[1].background.prompt in made.prompts[0]
    assert made.open == [False, False]
    assert _used(db_session) == 1


def test_the_real_library_serves_a_plain_brief_without_any_ai(db_session, person, tmp_path):
    made = Studio(db_session, tmp_path, without=("painter", "looker"))
    natural = _plan(LIBRARY, LIBRARY, LIBRARY, brand=BrandVoice(swatches=("#eef3e6", "#2f3e2b", "#6b8e3d")))
    tagged = [
        one.model_copy(update={"background": one.background.model_copy(update={"tags": ("leaves", "watercolour")})})
        for one in natural.variants
    ]

    found = made.service.choose(person, natural.model_copy(update={"variants": tuple(tagged)}))

    assert LIBRARY in [one.source for one in found]
    assert len({one.key for one in found}) == 3
    assert "tricolour-brush" not in {one.key for one in found}


# --- IT-BG-002: when there is no painting ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("choices", "painted_and_used"),
    [
        ({"without": ["painter"]}, (0, 0)),
        ({"without": ["looker"]}, (0, 0)),  # nobody could look for text, so nothing is painted for nothing
        ({"seen": TEXT}, (3, 3)),
        ({"seen": "no JSON"}, (1, 1)),  # and nothing more is painted that nobody can look at
        ({"limit": 1, "seen": TEXT}, (1, 1)),
    ],
)
def test_without_a_painting_that_is_known_to_have_no_text_the_app_draws(
    studio, person, db_session, choices, painted_and_used
):
    made = studio(**choices)

    found = made.service.choose(person, _plan(GENERATED, GENERATED, LIBRARY))

    assert [one.source for one in found] == [PROCEDURAL] * 3
    assert (len(made.prompts), _used(db_session)) == painted_and_used


@pytest.mark.parametrize("failure", [AiBackgroundError("no answer"), b"no picture"])
def test_a_painter_that_fails_costs_nothing_and_its_secrets_stay_out_of_the_log(
    studio, person, db_session, caplog, failure
):
    made = studio()
    made.failure = failure

    with caplog.at_level(logging.WARNING):
        found = made.service.choose(person, _plan(GENERATED, PROCEDURAL, PROCEDURAL))

    assert found[0].source == PROCEDURAL
    assert _used(db_session) == 0
    assert "background" in caplog.text
    assert "token" not in caplog.text


# --- IT-BG-003: files ------------------------------------------------------------------------------------------------


def test_painted_and_drawn_backgrounds_are_stored_as_backgrounds(studio, person, db_session, model_factories):
    made = studio()
    workspace_id = model_factories.BrandFactory.create_sync().workspace_id
    db_session.commit()

    found = made.service.choose(person, _plan(GENERATED, PROCEDURAL, PROCEDURAL))

    assert db_session.scalar(select(func.count(File.id))) == 0  # a row comes with the ad that uses it
    for one in found:
        assert one.key == f"ai:{one.image.storage_key}"
        assert made.storage.get(one.image.storage_key)
    with made.units() as uow:
        rows = [register(uow, workspace_id, person, one.image) for one in found]
        assert {row.kind for row in rows} == {FileKind.BACKGROUND}
        uow.commit()
    assert len({one.key for one in found}) == 3


# --- IT-BG-004: a refused picture ------------------------------------------------------------------------------------


def test_a_painting_with_text_is_not_kept(studio, person):
    made = studio(seen=TEXT)

    found = made.service.choose(person, _plan(GENERATED, PROCEDURAL, PROCEDURAL))

    kept = {one.key for one in made.storage.objects("backgrounds")}
    assert kept == {one.image.storage_key for one in found}
    assert made.looks == 1
