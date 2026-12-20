"""Password hashing, password policy and session tokens: the UT-AUTH cases from docs/testing/unit.md."""

import ast
import inspect
import re
import string
from collections.abc import Callable

import pytest

from app.domain import one_time_codes, security
from app.domain.security import hash_password, hash_token, new_session_token, password_problem, verify_password

PASSWORD = "blue-River-42"


@pytest.mark.tc("UT-AUTH-001")
def test_a_password_hash_is_salted_scrypt():
    first, second = hash_password(PASSWORD), hash_password(PASSWORD)

    assert first.startswith("scrypt$16384$8$1$")
    assert first != second


@pytest.mark.tc("UT-AUTH-002")
@pytest.mark.parametrize(
    ("password", "stored", "expected"),
    [(PASSWORD, None, True), ("blue-River-43", None, False), (PASSWORD, "scrypt$16384$broken", False)],
    ids=["correct", "wrong", "malformed"],
)
def test_verify_never_raises(password, stored, expected):
    assert verify_password(password, stored or hash_password(PASSWORD)) is expected


@pytest.mark.tc("UT-AUTH-003")
def test_the_password_policy_names_each_problem():
    email = "seller@example.com"
    weak = ["short", "x" * 129, email, "12345678", "aaaaaaaa"]

    problems = [password_problem(password, email) for password in weak]

    assert all(problems)
    assert len(set(problems)) == len(weak), problems
    assert password_problem(PASSWORD, email) is None


@pytest.mark.tc("UT-AUTH-004")
def test_session_tokens_are_unique_long_and_url_safe():
    tokens = [new_session_token() for _ in range(1000)]
    url_safe = set(string.ascii_letters + string.digits + "-_")

    assert len(set(tokens)) == len(tokens)
    assert all(len(token) >= 43 and set(token) <= url_safe for token in tokens)


@pytest.mark.tc("UT-AUTH-005")
def test_a_token_hash_is_64_hex_and_deterministic():
    token = new_session_token()

    first, second = hash_token(token), hash_token(token)

    assert re.fullmatch(r"[0-9a-f]{64}", first)
    assert first == second


def _calls_compare_digest(function: Callable[..., object]) -> bool:
    tree = ast.parse(inspect.getsource(function))
    return any(isinstance(node, ast.Attribute) and node.attr == "compare_digest" for node in ast.walk(tree))


@pytest.mark.tc("UT-AUTH-006")
def test_secret_comparisons_are_constant_time():
    assert _calls_compare_digest(security.verify_password)
    assert _calls_compare_digest(one_time_codes.check_code)
