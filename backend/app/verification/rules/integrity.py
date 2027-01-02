"""The ad shows the product's own photo."""

from typing import Any

from app.domain.ads import cutout_of
from app.verification.rules.base import CANNOT, ISSUE, VERIFIED, Finding, RuleContext, SceneRule

_PROBLEMS = {
    "photo_replaced": (
        "warning",
        "The product photo was changed after this ad was made.",
        "Create the ad again to use the new photo.",
    ),
    "cutout_replaced": (
        "warning",
        "The photo without its background was changed after this ad was made.",
        "Show the original photo, then remove the background again.",
    ),
    "photo_missing": (
        "critical",
        "The original photo is missing from storage.",
        "Upload the product photo again.",
    ),
    "photo_unreadable": (
        "critical",
        "The product photo could not be read.",
        "Upload the product photo again, then create the ad again.",
    ),
}


class PhotoUnchanged(SceneRule):
    """The photo is the product's, still stored and readable (otherwise the ad shows a drawn stand-in)."""

    code = "photo_unchanged"

    def check(self, ctx: RuleContext) -> list[Finding]:
        """One finding: the first problem, or that all is well."""
        if not ctx.scene.get("photo_key"):
            return [Finding("integrity", CANNOT, None, "The ad has no product photo to check.", code="photo_none")]
        if problem := _problem(ctx):
            return [Finding("integrity", ISSUE, *_PROBLEMS[problem], code=problem)]
        code, message = "photo_ok", "The ad uses your original photo, unchanged."
        if ctx.scene.get("cutout_key"):
            code = "cutout_ok"
            message = "The ad shows your original photo without its background; the product itself is unchanged."
        return [Finding("integrity", VERIFIED, None, message, code=code)]

    def fix(self, ctx: RuleContext) -> dict[str, Any] | None:
        """The product's own photo of today, without its background when the ad showed it so and that picture exists.

        A file that is gone or damaged has to be uploaded again.
        """
        if not ctx.product.image_path or _problem(ctx) not in ("photo_replaced", "cutout_replaced"):
            return None
        changes: dict[str, Any] = {"photo_key": ctx.product.image_path}
        if ctx.scene.get("cutout_key"):
            changes["cutout_key"] = cutout_of(ctx.product)
        return changes


def _problem(ctx: RuleContext) -> str | None:
    cutout = ctx.scene.get("cutout_key")
    if ctx.scene["photo_key"] != ctx.product.image_path:
        return "photo_replaced"
    if cutout and cutout != cutout_of(ctx.product):
        return "cutout_replaced"
    if not ctx.photo_is_stored:
        return "photo_missing"
    return None if ctx.photo_is_readable else "photo_unreadable"
