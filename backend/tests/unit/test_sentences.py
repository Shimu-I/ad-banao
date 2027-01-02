"""Every sentence the server sends has a code and values, so that a page can say it in Bangla (P6-09)."""

import ast
import copy
import json
import string
from decimal import Decimal
from pathlib import Path

import pytest

from app.core.errors import AppError, NotFoundError
from app.domain.sentences import FINDINGS, NO_ADVICE, PARTS, SENTENCES, say, words_of

ROOT = Path(__file__).parents[3]
RULES = ROOT / "backend" / "app" / "verification" / "rules"


def test_a_sentence_is_plain_text_that_knows_its_code_and_values():
    said = say("image.too_small", width=200, height=100, least=320)

    assert said == "The image is 200x100; it must be at least 320px on the short side."
    assert words_of(said) == {"code": "image.too_small", "values": {"width": 200, "height": 100, "least": 320}}
    assert words_of("Something else") is None


def test_it_survives_an_exception_a_copy_and_a_sentence_around_it():
    inner = say("price.missing")
    error = ValueError(inner)
    outer = say("form.field_problem", field="price", problem=inner)

    assert words_of(error.args[0]) == words_of(copy.deepcopy(inner)) == {"code": "price.missing", "values": {}}
    assert outer == "price: price is missing"
    assert words_of(outer)["values"] == {"field": "price", "problem": {"code": "price.missing", "values": {}}}


def test_values_can_be_stored_as_json():
    said = say("discount.wrong", claimed=Decimal("50"), real=Decimal("33.30"))

    assert json.loads(json.dumps(words_of(said))) == words_of(said)
    assert words_of(said)["values"] == {"claimed": "50", "real": "33.30"}


def test_a_wrong_code_or_value_is_a_mistake_in_the_code():
    with pytest.raises(KeyError):
        say("no.such_sentence")
    with pytest.raises(KeyError):
        say("image.too_large")


def test_an_error_gives_the_words_of_its_sentence():
    assert NotFoundError(say("missing.ad")).words == {"code": "missing.ad", "values": {}}
    assert AppError("Plain text").words is None


def test_every_finding_of_a_rule_is_listed():
    used = set()
    for file in RULES.glob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in {"_PROBLEMS", "_MESSAGES"}:
                used |= set(ast.literal_eval(node.value))
            if isinstance(node, ast.Call):
                used |= {
                    one.value.value
                    for one in node.keywords
                    if one.arg == "code" and isinstance(one.value, ast.Constant)
                }
                if getattr(node.func, "id", "") in {"_fine", "_problem"} and isinstance(node.args[0], ast.Constant):
                    used.add(node.args[0].value)
    facts = {"invented_number", "wrong_currency", "risky_claim", "inappropriate_language", "invented_contact"}

    assert used | facts | {"photo_ok", "cutout_ok"} == set(FINDINGS)


def test_the_list_for_the_web_app_is_up_to_date():
    """`python -m app.cli messages --write` writes it; the web app's tests read it."""
    listed = json.loads((ROOT / "tests" / "contract" / "messages.json").read_text(encoding="utf-8"))

    assert listed == {"sentences": SENTENCES, "findings": FINDINGS, "no_advice": list(NO_ADVICE), "parts": list(PARTS)}


def test_every_use_names_a_sentence_and_its_values():
    wrong = []
    for file in (ROOT / "backend" / "app").rglob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "say" and node.args:
                code = node.args[0]
                if isinstance(code, ast.Constant) and (
                    code.value not in SENTENCES or _values(SENTENCES[code.value]) != {one.arg for one in node.keywords}
                ):
                    wrong.append(f"{file.name}:{node.lineno}: {code.value}")

    assert wrong == []


def _values(template):
    return {name for _, name, _, _ in string.Formatter().parse(template) if name}


def test_every_sentence_is_used():
    used = "".join(
        file.read_text(encoding="utf-8")
        for file in (ROOT / "backend" / "app").rglob("*.py")
        if file.name != "sentences.py"
    )

    assert [code for code in SENTENCES if not code.startswith(("invalid.", "http.")) and f'"{code}"' not in used] == []


def test_templates_have_named_values_only():
    for code, template in SENTENCES.items():
        assert all(name is None or name.isidentifier() for _, name, _, _ in string.Formatter().parse(template)), code
