"""Whether the words can be read where they stand (P6-02). Only the contrast blocks; the rest is advice.

The rules look at what the renderer measured. Nothing here opens a picture.
"""

from collections.abc import Iterable
from typing import Any

from app.domain.ads import rewritten_scene
from app.domain.catalog import AdSize
from app.domain.readability import EXTRA, MeasuredAd, TextSpot
from app.verification.rules.base import CANNOT, ISSUE, VERIFIED, Finding, RuleContext
from app.verification.rules.places import entry, layout_of, moved

MODULE = "quality"
BODY_CONTRAST, LARGE_CONTRAST = 4.5, 3.0
"""WCAG 2.2, 1.4.3: normal text, and large or bold text."""
LARGE_PIECES = frozenset({"headline", "price", "button"})
SMALLEST = {AdSize.FB: 20, AdSize.IG: 24, AdSize.STORY: 30, AdSize.BANNER: 15}
"""The smallest letters that can be read on a phone, in pixels of the picture: a picture of 1080 pixels is shown about a
third as wide, so 24 become 8 to 9 points. A banner is mostly seen on bigger screens."""
MAX_UNEVENNESS = 0.12
MAX_ON_PRODUCT = 0.05  # of the words' own area: letters may touch the edge of the product
MAX_TEXT_SHARE = 20.0  # percent of the picture
SLACK = 0.5  # percent: rounding of the layout
_SHORTENED = ("headline", "tagline")


class _PictureRule:
    """What they share: they need a measured picture."""

    tier = 1

    def applies(self, ctx: RuleContext) -> bool:
        """Only when the ad was drawn for the check."""
        return ctx.picture is not None


class TextContrast(_PictureRule):
    """Words stand out from what is behind them."""

    code = "text_contrast"

    def applies(self, ctx: RuleContext) -> bool:
        """Also when drawing failed: an ad nobody could look at must not count as verified."""
        return ctx.picture is not None or not ctx.could_draw

    def check(self, ctx: RuleContext) -> list[Finding]:
        """One finding that names every piece with too little contrast."""
        if ctx.picture is None:
            message = "The ad could not be drawn, so nobody can say whether its words can be read."
            return [Finding(MODULE, CANNOT, None, message, "Open the ad and save it again.", code="picture_unknown")]
        weak = {
            one.piece: {"contrast": round(one.contrast, 2), "needed": _needed(one)}
            for one in ctx.picture.texts
            if one.contrast < _needed(one)
        }
        if not weak:
            return [_fine("contrast_ok", "The words stand out from what is behind them.")]
        return [
            _problem(
                "contrast_low",
                f"Hard to read, because the colours are too close: {_names(weak)}.",
                "Choose another text colour, or switch the patch behind the words on.",
                weak,
            )
        ]

    def fix(self, ctx: RuleContext) -> dict[str, Any] | None:
        """Black or white words where that is enough, else the soft patch behind the words."""
        if ctx.picture is None:
            return None
        layout = layout_of(ctx.scene)
        for one in ctx.picture.texts:
            if one.contrast >= _needed(one):
                continue
            place = entry(layout, one.piece)
            if place is not None and one.better_contrast >= _needed(one):
                place["color"] = one.better_ink
            elif not one.on_shape:
                layout["panel"] = True
        return {"layout": layout}


class TextSize(_PictureRule):
    """Letters are big enough for the format."""

    code = "text_size"

    def check(self, ctx: RuleContext) -> list[Finding]:
        """One finding that names every piece with small letters."""
        picture = _picture(ctx)
        least = SMALLEST[picture.size]
        small = {
            one.piece: {"pixels": round(one.pixels), "needed": least} for one in picture.texts if one.pixels < least
        }
        if not small:
            return [_fine("size_ok", "The letters are big enough.")]
        return [
            _problem(
                "size_small",
                f"The letters are small for a phone: {_names(small)}.",
                "Use fewer words or bigger letters.",
                small,
            )
        ]

    def wants_words(self, ctx: RuleContext) -> bool:
        """When long words were made small to fit, not when the seller chose small letters."""
        layout = layout_of(ctx.scene)
        return any(one.piece in _SHORTENED and "fs" not in (layout.get(one.piece) or {}) for one in _small(ctx))

    def fix(self, ctx: RuleContext) -> dict[str, Any] | None:
        """The usual size again, a bigger one for an added text, and shorter words where long ones did not fit."""
        layout, changes = layout_of(ctx.scene), dict[str, Any]()
        for one in _small(ctx):
            place = entry(layout, one.piece)
            if place is None:
                continue
            if one.piece.startswith(EXTRA):
                place["fs"] = round(place.get("fs", 2.4) * SMALLEST[_picture(ctx).size] / one.pixels * 1.05, 2)
            elif "fs" in place:
                del place["fs"]
            elif one.piece in _SHORTENED:
                changes |= _shorter(ctx, one.piece)
        return {**changes, "layout": layout}


class CalmBackground(_PictureRule):
    """What is behind the words is calm."""

    code = "calm_background"

    def check(self, ctx: RuleContext) -> list[Finding]:
        """One finding that names every piece on a busy ground."""
        busy = {
            one.piece: {"unevenness": round(one.unevenness, 2)}
            for one in _picture(ctx).texts
            if not one.on_shape and one.unevenness > MAX_UNEVENNESS
        }
        if not busy:
            return [_fine("background_calm", "The background behind the words is calm.")]
        return [
            _problem(
                "background_busy",
                f"The background is busy behind: {_names(busy)}.",
                "Choose a calmer background, or move the words.",
                busy,
            )
        ]

    def fix(self, ctx: RuleContext) -> dict[str, Any] | None:
        """The soft patch behind the words, when the seller switched it off."""
        layout = layout_of(ctx.scene)
        return {"layout": {**layout, "panel": True}} if layout.get("panel") is False else None


class TextOffProduct(_PictureRule):
    """No words cover the product."""

    code = "text_off_product"

    def check(self, ctx: RuleContext) -> list[Finding]:
        """One finding that names every piece on the product."""
        picture = _picture(ctx)
        over = {}
        for one in picture.texts if picture.product else ():
            covered = one.box.common(picture.product).share / one.box.share if picture.product and one.box.share else 0
            if covered > MAX_ON_PRODUCT:
                over[one.piece] = {"percent": round(covered * 100)}
        if not over:
            return [_fine("product_free", "No words cover the product.")]
        return [
            _problem(
                "product_covered",
                f"These words lie on the product: {_names(over)}.",
                "Move the words beside the product.",
                over,
            )
        ]

    def fix(self, ctx: RuleContext) -> dict[str, Any] | None:
        """The words on the nearest free place."""
        return moved(ctx.scene, _picture(ctx), _pieces(self.check(ctx)))


class SafeZone(_PictureRule):
    """No words where the platform has its own buttons or cuts the picture."""

    code = "safe_zone"

    def check(self, ctx: RuleContext) -> list[Finding]:
        """One finding that names every piece that sticks out of the zone."""
        picture = _picture(ctx)
        out: dict[str, Any] = {one.piece: {} for one in picture.texts if not picture.safe.holds(one.box, SLACK)}
        if not out:
            return [_fine("zone_ok", "All words are where the platform does not cover them.")]
        return [
            _problem(
                "zone_left",
                f"The platform may cover or cut: {_names(out)}.",
                "Move the words further from the edge.",
                out,
            )
        ]

    def fix(self, ctx: RuleContext) -> dict[str, Any] | None:
        """The words on the nearest free place."""
        return moved(ctx.scene, _picture(ctx), _pieces(self.check(ctx)))


class TextShare(_PictureRule):
    """The picture is not full of words."""

    code = "text_share"

    def check(self, ctx: RuleContext) -> list[Finding]:
        """One finding about all words together."""
        percent = round(sum(one.box.share for one in _picture(ctx).texts), 1)
        values = {"percent": percent, "most": MAX_TEXT_SHARE}
        if percent <= MAX_TEXT_SHARE:
            return [_fine("share_ok", "The words leave room for the picture.")]
        message = f"Words fill {percent:g}% of the picture; more than {MAX_TEXT_SHARE:g}% puts people off."
        suggestion = "Use fewer words or smaller letters."
        return [Finding(MODULE, ISSUE, None, message, suggestion, values, code="share_high", values=values)]

    def wants_words(self, ctx: RuleContext) -> bool:
        """Always: only fewer words help."""
        return True

    def fix(self, ctx: RuleContext) -> dict[str, Any] | None:
        """Shorter words, when there are any."""
        return {name: value for piece in _SHORTENED for name, value in _shorter(ctx, piece).items()}


READABILITY = (TextContrast(), TextSize(), CalmBackground(), TextOffProduct(), SafeZone(), TextShare())


def _picture(ctx: RuleContext) -> MeasuredAd:
    if ctx.picture is None:  # applies() said no; asking anyway is a mistake of the caller
        raise ValueError("this rule needs a measured picture")
    return ctx.picture


def _small(ctx: RuleContext) -> list[TextSpot]:
    picture = _picture(ctx)
    return [one for one in picture.texts if one.pixels < SMALLEST[picture.size]]


def _shorter(ctx: RuleContext, name: str) -> dict[str, Any]:
    """The text and its source to change; empty when the new words are not shorter."""
    if ctx.words is None or len(ctx.words.texts[name]) >= len(ctx.scene.get(name) or ""):
        return {}
    scene = rewritten_scene(ctx.scene, name, ctx.words.texts[name], ctx.words.source)
    return {key: scene[key] for key in (name, "copy_source")}


def _pieces(found: list[Finding]) -> list[str]:
    return [piece for one in found for piece in one.values.get("pieces", [])]


def _needed(spot: TextSpot) -> float:
    return LARGE_CONTRAST if spot.bold and spot.piece in LARGE_PIECES else BODY_CONTRAST


def _names(pieces: Iterable[str]) -> str:
    return ", ".join(pieces)


def _fine(code: str, message: str) -> Finding:
    return Finding(MODULE, VERIFIED, None, message, code=code)


def _problem(code: str, message: str, suggestion: str, pieces: dict[str, Any]) -> Finding:
    """A problem of some pieces; its severity is the catalogue's."""
    return Finding(MODULE, ISSUE, None, message, suggestion, pieces, code=code, values={"pieces": list(pieces)})
