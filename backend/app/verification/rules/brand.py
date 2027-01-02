"""The brand on the ad is the brand as it is now."""

from typing import Any

from app.domain.ads import contact_line
from app.verification.rules.base import ISSUE, VERIFIED, Finding, RuleContext, SceneRule


class BrandNameMatches(SceneRule):
    """Compares the brand's name, and its contact when the ad shows one."""

    code = "brand_name_matches"

    def check(self, ctx: RuleContext) -> list[Finding]:
        """One finding: the first thing that differs, or that all is well."""
        name, on_ad = ctx.brand.name, ctx.scene.get("brand_name")
        if on_ad != name:
            return [
                Finding(
                    "brand",
                    ISSUE,
                    "warning",
                    f"The ad says {on_ad!r} but the brand is now {name!r}.",
                    "Create the ad again.",
                    code="brand_differs",
                    values={"on_ad": on_ad, "brand": name},
                )
            ]
        contact = ctx.scene.get("contact")
        if contact and contact != contact_line(ctx.brand):
            return [
                Finding(
                    "brand",
                    ISSUE,
                    "warning",
                    f"The ad says {contact!r}, which is not how the brand is reached now.",
                    "Hide the contact, or create the ad again.",
                    code="contact_differs",
                    values={"on_ad": contact},
                )
            ]
        return [
            Finding("brand", VERIFIED, None, f"Brand name {name!r} matches.", code="brand_ok", values={"brand": name})
        ]

    def fix(self, ctx: RuleContext) -> dict[str, Any] | None:
        """The brand's name, and its contact when the ad shows one, as they are now."""
        changes = {"brand_name": ctx.brand.name}
        if ctx.scene.get("contact"):
            changes["contact"] = contact_line(ctx.brand)
        return changes
