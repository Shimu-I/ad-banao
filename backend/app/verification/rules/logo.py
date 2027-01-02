"""The logo on the ad is the brand's logo of today, as it was uploaded (P6-03)."""

from typing import Any

from app.verification.rules.base import ISSUE, VERIFIED, Finding, RuleContext, SceneRule

_PROBLEMS = {
    "logo_missing": (
        "The ad was made before the brand had its logo.",
        "Open the ad and save it again.",
    ),
    "logo_replaced": ("The brand's logo was changed after this ad was made.", "Open the ad and save it again."),
    "logo_lost": ("The logo is missing from storage, so the ad shows none.", "Upload the brand's logo again."),
    "logo_damaged": ("The stored logo is not the file that was uploaded.", "Upload the brand's logo again."),
}


class LogoMatches(SceneRule):
    """Advice only: an old or missing logo is no false statement about the product."""

    code = "logo_matches"

    def applies(self, ctx: RuleContext) -> bool:
        """When the brand or the ad has a logo, and the seller did not hide it."""
        layout = ctx.scene.get("layout")
        place = layout.get("logo") if isinstance(layout, dict) else None
        hidden = isinstance(place, dict) and place.get("hidden") is True
        return not hidden and bool(ctx.scene.get("logo_key") or _logo_now(ctx))

    def check(self, ctx: RuleContext) -> list[Finding]:
        """One finding: the first problem, or that all is well."""
        if problem := _problem(ctx):
            return [Finding("brand", ISSUE, None, *_PROBLEMS[problem], code=problem)]
        return [Finding("brand", VERIFIED, None, "The ad has the brand's logo, unchanged.", code="logo_ok")]

    def fix(self, ctx: RuleContext) -> dict[str, Any] | None:
        """The brand's logo of today. A file that is gone or damaged has to be uploaded again."""
        return {"logo_key": _logo_now(ctx)} if _problem(ctx) in ("logo_missing", "logo_replaced") else None


def _logo_now(ctx: RuleContext) -> str | None:
    return getattr(ctx.brand, "logo_path", None)


def _problem(ctx: RuleContext) -> str | None:
    on_ad = ctx.scene.get("logo_key")
    if not on_ad:
        return "logo_missing"
    if on_ad != _logo_now(ctx):
        return "logo_replaced"
    if not ctx.logo_is_stored:
        return "logo_lost"
    return None if ctx.logo_is_intact else "logo_damaged"
