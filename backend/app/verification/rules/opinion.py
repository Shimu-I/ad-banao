"""What an AI thinks of the finished ad (P6-12, ADR 0065)."""

from app.domain.opinion import BEST, LOW
from app.verification.rules.base import ISSUE, VERIFIED, Finding, RuleContext

MODULE = "opinion"
_MESSAGES = {
    "tone_fit_ok": ("The AI finds that the tone fits", None),
    "tone_fit_low": (
        "The AI finds that the tone does not fit well",
        "Choose words, colours or a background that suit the brand and the occasion better.",
    ),
    "focal_point_ok": ("The AI sees at once what the ad is about", None),
    "focal_point_low": (
        "The AI does not see at once what the ad is about",
        "Make the product bigger, or take away what draws the eye from it.",
    ),
    "clutter_ok": ("The AI finds the ad tidy", None),
    "clutter_low": (
        "The AI finds the ad crowded",
        "Take away a text or choose a calmer background, and look for words that lie over other words.",
    ),
    "audience_fit_ok": ("The AI finds that the ad suits its buyers", None),
    "audience_fit_low": (
        "The AI finds that the ad does not suit its buyers well",
        "Choose words and a background that speak to these buyers.",
    ),
}


class AiOpinion:
    """Advice only: an AI can be wrong, and may say something else the next time."""

    code = "ai_opinion"
    tier = 3

    def applies(self, ctx: RuleContext) -> bool:
        """Only when an AI was asked and answered."""
        return bool(ctx.opinion)

    def check(self, ctx: RuleContext) -> list[Finding]:
        """One finding for each thing that was judged."""
        findings = []
        for criterion, judged in (ctx.opinion or {}).items():
            low = judged.score <= LOW
            code = f"{criterion}_{'low' if low else 'ok'}"
            message, advice = _MESSAGES[code]
            values = {"score": judged.score, "note_en": judged.note_en, "note_bn": judged.note_bn}
            sentence = f"{message} ({judged.score} of {BEST}). {judged.note_en}".strip()
            findings.append(
                Finding(MODULE, ISSUE if low else VERIFIED, None, sentence, advice, code=code, values=values)
            )
        return findings
