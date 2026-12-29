"""UT-RND-006: a picture that cannot be read is reported as a typed warning, never passed over in silence (P2-10)."""

import io
import logging

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.rendering import render as renderer
from app.rendering.render import can_read_photo, render, render_ad
from app.rendering.result import WarningCode
from app.rendering.scene import AdScene
from tests.support.plugin import make_app


def _png(colour="red", size=(300, 200)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, colour).save(out, "PNG")
    return out.getvalue()


def _scene(**pictures) -> AdScene:
    return AdScene(
        headline="Mustard oil", tagline="Pure", cta="Order", price="৳285", brand_name="Shonar", photo=_png(), **pictures
    )


@pytest.mark.tc("UT-RND-006")
@pytest.mark.parametrize("damaged", [b"not an image", _png(size=(900, 900))[:200]])
def test_an_unreadable_logo_is_left_out_with_a_warning(damaged, caplog):
    with caplog.at_level(logging.WARNING, logger="app.rendering.render"):
        result = render(_scene(logo=damaged))

    assert [warning.code for warning in result.warnings] == ["logo_unreadable"]
    assert result.png == render(_scene()).png
    assert "logo_unreadable" in caplog.text


@pytest.mark.tc("UT-RND-006")
def test_every_damaged_picture_is_named():
    scene = _scene(logo=b"junk", background=b"junk")
    scene.photo = b"junk"

    codes = [warning.code for warning in render(scene).warnings]

    assert codes == [WarningCode.BACKGROUND_UNREADABLE, WarningCode.PHOTO_UNREADABLE, WarningCode.LOGO_UNREADABLE]


@pytest.mark.tc("UT-RND-006")
def test_good_pictures_give_no_warning_and_render_ad_is_the_same_picture():
    result = render(_scene(logo=_png("blue"), background=_png("green")))

    assert result.warnings == ()
    assert result.png == render_ad(_scene(logo=_png("blue"), background=_png("green")))


@pytest.mark.tc("UT-RND-006")
def test_a_hidden_damaged_logo_is_not_reported():
    assert render(_scene(logo=b"junk")).warnings
    scene = _scene(logo=b"junk")
    scene.layout = {"logo": {"hidden": True}}

    assert render(scene).warnings == ()


@pytest.mark.tc("UT-RND-006")
@pytest.mark.parametrize(("broken", "error"), [("_cover", MemoryError), ("_fit", ZeroDivisionError)])
def test_a_fault_of_our_own_is_raised_not_turned_into_an_ad_without_its_photo(monkeypatch, broken, error):
    def fail(*_args, **_kwargs):
        raise error

    monkeypatch.setattr(renderer, broken, fail)

    with pytest.raises(error):
        render(_scene())


@pytest.mark.tc("UT-RND-006")
@pytest.mark.parametrize(
    ("available", "env", "level"),
    [(True, "test", logging.INFO), (False, "test", logging.WARNING), (False, "production", logging.ERROR)],
)
def test_start_up_says_whether_bangla_can_be_shaped(monkeypatch, caplog, available, env, level):
    monkeypatch.setattr("app.factory.shapes_complex_text", lambda: available)
    app = make_app()  # sets up logging anew, which drops caplog's own handler
    monkeypatch.setattr(app.state.settings.app, "env", env)
    logging.getLogger("app.factory").addHandler(caplog.handler)
    try:
        with TestClient(app):
            pass
    finally:
        logging.getLogger("app.factory").removeHandler(caplog.handler)

    assert [record.levelno for record in caplog.records if "text shaping" in record.message] == [level]


@pytest.mark.tc("UT-RND-006")
@pytest.mark.parametrize("photo", [_png(), _png(size=(900, 900))[:200], b"not an image", b""])
def test_the_ad_check_and_the_renderer_agree_on_what_is_readable(photo):
    scene = _scene()
    scene.photo = photo or b" "

    warned = WarningCode.PHOTO_UNREADABLE in [warning.code for warning in render(scene).warnings]

    assert can_read_photo(scene.photo) is not warned
