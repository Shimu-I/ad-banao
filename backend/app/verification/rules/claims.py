"""The words of the ad add nothing that the product details do not support."""

from dataclasses import replace
from typing import Any

from app.domain.ads import TEXT_FIELDS, contact_line, rewritten_scene
from app.domain.catalog import Language
from app.domain.grounding import check_generated_text, facts_from_product
from app.domain.readability import EXTRA
from app.verification.rules.base import ISSUE, VERIFIED, Finding, RuleContext, SceneRule
from app.verification.rules.places import layout_of

TEXTS = ("headline", "tagline", "cta", "description", "badge", "contact")


def _extra_texts(scene: dict[str, Any]) -> dict[str, str]:
    """The lines the user added to the picture (layout extras), named "extra text 1", "extra text 2", ...

    A hidden one is not on the ad and is left out. Showing it is an edit, so the new version is checked with it.
    """
    layout = scene.get("layout")
    extras = layout.get("extras") if isinstance(layout, dict) else None
    if not isinstance(extras, list):
        return {}
    return {
        f"extra text {number}": extra["text"]
        for number, extra in enumerate((one for one in extras if isinstance(one, dict)), start=1)
        if isinstance(extra.get("text"), str) and extra.get("hidden") is not True
    }


def texts_on_ad(scene: dict[str, Any]) -> dict[str, str]:
    """Every text of the ad that somebody wrote, by the name of its piece."""
    return {**{name: scene.get(name) or "" for name in TEXTS}, **_extra_texts(scene)}


class ClaimsSupported(SceneRule):
    """Looks for numbers, prices, currencies, contacts and risky claims that nobody entered."""

    code = "claims_supported"

    def check(self, ctx: RuleContext) -> list[Finding]:
        """One finding per problem; its code is the one of the fact check."""
        scene = ctx.scene
        texts = texts_on_ad(scene)  # REG-025: words drawn on the picture are checked like the headline
        facts = replace(facts_from_product(ctx.product, ctx.brand), offer=scene.get("offer", ""))
        issues = check_generated_text(texts, facts)
        if not issues:
            message = "The words add no numbers, claims or contact details beyond the product details."
            return [Finding("claims", VERIFIED, None, message, code="claims_ok")]
        return [
            Finding(
                "claims",
                ISSUE,
                "critical" if issue.code in ("invented_number", "wrong_currency") else "warning",
                issue.message,
                f"Change or remove {issue.found!r}, or add it to the product's allowed claims if it is true.",
                {"code": issue.code, "field": issue.field, "found": issue.found},
                code=issue.code,
                values={"field": issue.field, "found": issue.found},
            )
            for issue in issues
        ]

    def wants_words(self, ctx: RuleContext) -> bool:
        """Only for the texts that an AI or the basic template writes."""
        return bool(self._fields(ctx) & set(TEXT_FIELDS))

    def fix(self, ctx: RuleContext) -> dict[str, Any] | None:
        """Other words for each text with a problem; an added text is hidden, so that the seller can still change it."""
        scene, layout = dict(ctx.scene), layout_of(ctx.scene)
        for name in self._fields(ctx):
            if name.startswith(EXTRA):
                extras = [one for one in layout["extras"] if isinstance(one, dict)]
                extras[int(name.removeprefix(EXTRA)) - 1]["hidden"] = True
                scene["layout"] = layout
            elif name == "badge":
                scene["badge"] = _discount_badge(ctx)
            elif name == "contact":
                scene["contact"] = contact_line(ctx.brand)
            elif ctx.words is not None:
                scene = rewritten_scene(scene, name, ctx.words.texts[name], ctx.words.source)
        return {name: value for name, value in scene.items() if value != ctx.scene.get(name)}

    def _fields(self, ctx: RuleContext) -> set[str]:
        return {str(one.values["field"]) for one in self.check(ctx) if one.result == ISSUE}


def _discount_badge(ctx: RuleContext) -> str:
    """The real discount, or no badge when there is none."""
    percent = facts_from_product(ctx.product).discount_percent
    if percent is None:
        return ""
    if ctx.scene.get("language") == Language.BN:
        return f"{percent:f}% ছাড়".translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))
    return f"{percent:f}% off"
