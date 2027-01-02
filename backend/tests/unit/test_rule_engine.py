"""The rule engine: which rules run, what a finding carries and what stops an approval (P6-01)."""

import logging
from dataclasses import replace
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.domain.check_rules import RULES
from app.verification.ads import CANNOT, ISSUE, VERIFIED, overall, verify_ad
from app.verification.rules import REGISTRY, Finding, FixableRule, Rule, RuleContext, RuleMissingError, run_rules

BRAND = SimpleNamespace(name="Shonar Gram", tone_notes="")
PRODUCT = {
    "name": "Mustard Oil",
    "price": Decimal("285"),
    "original_price": None,
    "currency": "BDT",
    "unit": "500 g",
    "key_features": ["Cold pressed"],
    "allowed_claims": [],
    "specs": {},
    "image_path": "products/abc.png",
}
SCENE = {
    "headline": "Fresh Mustard Oil",
    "tagline": "Cold pressed",
    "cta": "Order now",
    "description": "Mustard oil from Shonar Gram, 500 g.",
    "price": "৳285",
    "original_price": "",
    "unit": "500 g",
    "brand_name": "Shonar Gram",
    "photo_key": "products/abc.png",
}


def _context(scene=None, product=None, *, stored=True, readable=True):
    return RuleContext(
        scene={**SCENE, **(scene or {})},
        product=SimpleNamespace(**{**PRODUCT, **(product or {})}),
        brand=BRAND,
        photo_is_stored=stored,
        photo_is_readable=readable,
    )


class _Always:
    """A rule that finds what it is given."""

    tier = 1

    def __init__(self, code, *results, applies=True):
        self.code, self._results, self._applies = code, results, applies

    def applies(self, ctx):
        return self._applies

    def check(self, ctx):
        return [Finding("", result, None, "said") for result in self._results]


def _definition(code, **changes):
    return replace(RULES[0], code=code, **changes)


def test_every_rule_of_the_catalogue_is_built_and_every_built_rule_is_in_it():
    assert [(rule.code, rule.tier) for rule in REGISTRY] == [(one.code, one.tier) for one in RULES]
    assert all(isinstance(rule, Rule) for rule in REGISTRY)


def test_findings_name_their_rule_and_come_in_the_order_of_the_registry():
    found = run_rules(_context(), tuple(reversed(RULES)))

    assert [one.rule for one in found] == [rule.code for rule in REGISTRY if rule.applies(_context())]
    assert [one.module for one in found] == ["price", "claims", "brand", "integrity"]


def test_a_rule_that_does_not_apply_finds_nothing_and_nothing_is_never_verified():
    rules = (_Always("one", VERIFIED, applies=False),)

    found = run_rules(_context(), [_definition("one")], rules)

    assert found == []
    assert overall(found) == CANNOT


def test_the_catalogue_decides_severity_module_and_what_blocks():
    rules = (_Always("one", ISSUE, VERIFIED),)

    issue, fine = run_rules(
        _context(), [_definition("one", module="quality", severity="suggestion", blocking=False)], rules
    )

    assert (issue.module, issue.severity, issue.blocking) == ("quality", "suggestion", False)
    assert fine.severity is None


def test_a_finding_keeps_a_severity_of_its_own():
    [issue] = [one for one in run_rules(_context({"headline": "Oil for 999"}), RULES) if one.result == ISSUE]

    assert (issue.rule, issue.severity) == ("claims_supported", "critical")  # the catalogue says warning


@pytest.mark.parametrize(
    ("results", "outcome"),
    [
        ([(VERIFIED, True), (ISSUE, False)], VERIFIED),
        ([(VERIFIED, True), (CANNOT, False)], VERIFIED),
        ([(CANNOT, True), (ISSUE, False)], CANNOT),
        ([(ISSUE, True), (VERIFIED, False)], ISSUE),
        ([(VERIFIED, False)], CANNOT),  # advice alone proves nothing
    ],
)
def test_only_blocking_rules_decide_the_outcome(results, outcome):
    assert overall([Finding("quality", result, None, "", blocking=blocking) for result, blocking in results]) == outcome


def test_a_built_rule_without_a_row_stops_the_check():
    with pytest.raises(RuleMissingError, match="price_matches"):
        run_rules(_context(), RULES[1:])


def test_a_row_of_a_newer_version_is_left_out_with_a_warning(caplog):
    with caplog.at_level(logging.WARNING):
        found = run_rules(_context(), [*RULES, _definition("from_tomorrow"), _definition("read_back", tier=2)])

    assert len(found) == len(run_rules(_context(), RULES))
    assert "from_tomorrow" in caplog.text
    assert "read_back" not in caplog.text  # other tiers run elsewhere


def test_a_fix_is_optional():
    class Fixing(_Always):
        def fix(self, ctx):
            return {"price": "৳285"}

    assert isinstance(Fixing("one"), FixableRule)
    assert not isinstance(_Always("one"), FixableRule)


@pytest.mark.parametrize(
    ("context", "code", "values"),
    [
        (_context(), "price_ok", {"price": "৳285"}),
        (_context({"price": "৳250"}), "price_differs", {"price": {"on_ad": "৳250", "product": "৳285"}}),
        (_context(product={"price": None}), "price_unknown", {}),
        (_context(), "claims_ok", {}),
        (_context({"headline": "Best oil"}), "risky_claim", {"field": "headline", "found": "best"}),
        (_context(), "brand_ok", {"brand": "Shonar Gram"}),
        (_context({"brand_name": "Other"}), "brand_differs", {"on_ad": "Other", "brand": "Shonar Gram"}),
        (_context(), "photo_ok", {}),
        (_context({"photo_key": None}), "photo_none", {}),
        (_context({"photo_key": "products/old.png"}), "photo_replaced", {}),
        (_context(stored=False), "photo_missing", {}),
        (_context(readable=False), "photo_unreadable", {}),
    ],
)
def test_a_finding_carries_its_code_and_values(context, code, values):
    found = {one.code: one.values for one in run_rules(context, RULES)}

    assert code in found
    assert {key: str(value).lower() for key, value in found[code].items()} == {
        key: str(value).lower() for key, value in values.items()
    }


def test_the_contact_and_the_cutout_have_codes_too():
    brand = SimpleNamespace(**vars(BRAND), whatsapp="+8801711223344", page_name=None, delivery_area=None)
    contact = replace(_context({"contact": "WhatsApp +8801811000000"}), brand=brand)
    cutout = _context({"cutout_key": "cutouts/old.webp"}, {"images": []})

    assert "contact_differs" in {one.code for one in run_rules(contact, RULES)}
    assert "cutout_replaced" in {one.code for one in run_rules(cutout, RULES)}


def test_a_problem_of_a_rule_that_only_advises_does_not_stop_the_ad():
    advisory = [replace(one, blocking=False) if one.code == "brand_name_matches" else one for one in RULES]
    wrong = {**SCENE, "brand_name": "Other"}

    assert overall(verify_ad(wrong, SimpleNamespace(**PRODUCT), BRAND, photo_is_stored=True)) == ISSUE
    assert overall(run_rules(_context(wrong), advisory)) == VERIFIED
