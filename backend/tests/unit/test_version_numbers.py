"""RENDERER_VERSION and RULESET_VERSION rise when the pictures or the rules change (P5-01).

backend/tests/goldens/versions.json keeps a fingerprint of the pictures and of the rules for every version so far. When
one changes, raise the version in the code and add the line that the failing test prints. Never change an old line: ad
versions and check runs that name it are already stored.

What a fingerprint sees: the golden pictures and the tables of sizes, colours, places and font sizes; the list of rules,
the phrases that need support, and what the checks find in the example ads below.
"""

import hashlib
import json
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.domain import grounding
from app.domain.check_rules import RULES, RULESET_VERSION
from app.rendering import scene
from app.verification.ads import verify_ad

GOLDENS = Path(__file__).resolve().parents[1] / "goldens"
RECORD = GOLDENS / "versions.json"

BRAND = SimpleNamespace(name="Shonar Gram", tone_notes="")
PRODUCT = {
    "name": "Mustard Oil",
    "price": Decimal(285),
    "original_price": Decimal(300),
    "currency": "BDT",
    "unit": "500 g",
    "key_features": ["Cold pressed"],
    "allowed_claims": ["Certified organic"],
    "specs": {},
    "image_path": "products/abc.png",
}
SCENE = {
    "headline": "Fresh Mustard Oil",
    "tagline": "Cold pressed",
    "cta": "Order now",
    "description": "Mustard oil from Shonar Gram, 500 g.",
    "price": "৳285",
    "original_price": "৳300",
    "unit": "500 g",
    "brand_name": "Shonar Gram",
    "photo_key": "products/abc.png",
}
# (changes to the ad, changes to the product, is the photo stored, can it be read)
EXAMPLES = (
    ({}, {}, True, True),
    ({"price": "৳250"}, {}, True, True),
    ({"original_price": ""}, {}, True, True),
    ({"unit": "1 kg"}, {}, True, True),
    ({}, {"price": None}, True, True),
    ({"headline": "Best oil, 50% off"}, {}, True, True),
    ({"headline": "সেরা তেল ৯৯ টাকা"}, {}, True, True),
    ({"tagline": "Certified organic"}, {}, True, True),
    ({"tagline": "Only $285"}, {}, True, True),
    ({"description": "Call 01711-223344 or see www.example.com"}, {}, True, True),
    ({"cta": "Call 01711-223344"}, {"key_features": ["Order at 01711-223344"]}, True, True),
    ({"layout": {"extras": [{"text": "Free delivery"}]}}, {}, True, True),
    ({"brand_name": "Other"}, {}, True, True),
    ({"photo_key": None}, {}, True, True),
    ({"photo_key": "products/old.png"}, {}, True, True),
    ({}, {}, False, True),
    ({}, {}, True, False),
)


def _digest(*parts):
    return hashlib.sha256(json.dumps(parts, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def pictures(folder=GOLDENS / "render"):
    golden = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in folder.glob("*.png")}
    return _digest(golden, scene.SIZES, scene.TEMPLATES, scene.LAYOUTS, scene.FONT_PCT)


def _decisions():
    """What the checks decide on each example. The sentences are left out: new wording is no new rule."""
    for ad, product, stored, readable in EXAMPLES:
        outcomes = verify_ad(
            {**SCENE, **ad},
            SimpleNamespace(**{**PRODUCT, **product}),
            BRAND,
            photo_is_stored=stored,
            photo_is_readable=readable,
        )
        yield [[o.module, o.result, o.severity, o.evidence] for o in outcomes]


def rules():
    table = [{key: value for key, value in asdict(rule).items() if key != "description"} for rule in RULES]
    return _digest(table, grounding.RISKY_PHRASES, list(_decisions()))


def problem(name, version, fingerprint, record):
    """What to do when the version and the fingerprint do not fit the record; None when they do."""
    if list(record) != [str(number) for number in range(1, len(record) + 1)]:
        return f"{RECORD.name}: the versions under {name!r} must be 1, 2, 3, ..."
    if record.get(str(version)) == fingerprint and len(record) == version:
        return None
    if str(version) in record and record[str(version)] != fingerprint:
        return f'what {name} {version} stands for has changed: raise it and add "{version + 1}": "{fingerprint}"'
    if version == len(record) + 1:
        return f'add "{version}": "{fingerprint}" under {name!r} in {RECORD.name}'
    return f"{name} is {version}, but {RECORD.name} goes up to {len(record)}"


@pytest.mark.tc("LINT-ALL-029")
@pytest.mark.parametrize(
    ("name", "version", "fingerprint"),
    [("RENDERER_VERSION", scene.RENDERER_VERSION, pictures), ("RULESET_VERSION", RULESET_VERSION, rules)],
)
def test_the_version_rises_with_what_it_stands_for(name, version, fingerprint):
    record = json.loads(RECORD.read_text(encoding="utf-8"))[name]

    assert problem(name, version, fingerprint(), record) is None


@pytest.mark.tc("LINT-ALL-029")
def test_a_changed_picture_or_rule_changes_the_fingerprint(monkeypatch, tmp_path):
    (tmp_path / "a.png").write_bytes(b"one")
    before, rules_before = pictures(tmp_path), rules()

    (tmp_path / "a.png").write_bytes(b"two")
    changed_picture = pictures(tmp_path)
    monkeypatch.setitem(scene.TEMPLATES, "forest", ("#000000", "#ffffff", "#ffffff"))
    changed_colour = pictures(tmp_path)
    monkeypatch.setattr(grounding, "find_bad_words", lambda *_: ["oil"])

    assert len({before, changed_picture, changed_colour}) == 3
    assert rules() != rules_before


@pytest.mark.tc("LINT-ALL-029")
def test_each_mistake_is_told():
    record = {"1": "old", "2": "now"}

    assert problem("V", 2, "now", record) is None
    assert 'raise it and add "3": "new"' in problem("V", 2, "new", record)
    assert 'add "3": "new"' in problem("V", 3, "new", record)
    assert "goes up to 2" in problem("V", 1, "old", record)
    assert "goes up to 2" in problem("V", 4, "new", record)
    assert "must be 1, 2, 3" in problem("V", 2, "now", {"2": "now"})
