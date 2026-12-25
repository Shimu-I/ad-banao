"""Session rules: when a session ends, how often its use is noted, and what is kept about the browser (P3-02)."""

from datetime import UTC, datetime, timedelta

import pytest

from app.domain.sessions import Browser, has_ended, should_mark_seen

NOW = datetime(2026, 1, 20, tzinfo=UTC)


@pytest.mark.tc("SEC-SESS-005")
@pytest.mark.parametrize(
    ("age", "idle", "ended"),
    [
        (timedelta(days=13), timedelta(hours=1), False),
        (timedelta(days=14), timedelta(hours=1), True),
        (timedelta(days=8), timedelta(days=7, seconds=-1), False),
        (timedelta(days=8), timedelta(days=7), True),
    ],
)
def test_a_session_ends_after_14_days_or_7_idle_ones(age, idle, ended):
    made = NOW - age
    # The stored expiry is later on purpose: the age of the session counts by itself.
    assert has_ended(created_at=made, last_seen_at=NOW - idle, expires_at=NOW + age, now=NOW) is ended


@pytest.mark.tc("SEC-SESS-005")
def test_use_is_noted_once_an_hour():
    assert not should_mark_seen(NOW - timedelta(minutes=59), NOW)
    assert should_mark_seen(NOW - timedelta(hours=1), NOW)


@pytest.mark.tc("SEC-SESS-003")
def test_the_address_digest_needs_the_session_token():
    browser = Browser("Firefox", "203.0.113.9")

    assert browser.address_hash("token-a") == Browser("Chrome", "203.0.113.9").address_hash("token-a")
    assert browser.address_hash("token-a") != browser.address_hash("token-b")
    assert Browser("Firefox", None).address_hash("token-a") is None


@pytest.mark.tc("SEC-SESS-003")
def test_a_long_or_empty_browser_description_is_cut_or_left_out():
    assert len(Browser("x" * 1000).short_user_agent()) == 300
    assert Browser("").short_user_agent() is None
