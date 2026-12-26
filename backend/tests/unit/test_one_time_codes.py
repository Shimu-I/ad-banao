"""Emailed codes and links: generation, expiry, attempts, single use (P3-14)."""

from collections import Counter
from datetime import UTC, datetime, timedelta

import pytest

from app.domain import one_time_codes as otc

NOW = datetime(2026, 12, 17, 9, 0, tzinfo=UTC)
CHI_SQUARE_9_DF_P0001 = 33.720  # critical value for 9 degrees of freedom at p = 0.0001


@pytest.mark.tc("UT-EMAIL-011")
def test_codes_are_six_digits_with_a_uniform_first_digit():
    codes = [otc.new_code() for _ in range(10_000)]
    counts = Counter(code[0] for code in codes)
    expected = len(codes) / 10
    chi_square = sum((counts[str(digit)] - expected) ** 2 / expected for digit in range(10))

    assert all(len(code) == 6 and code.isdigit() for code in codes)
    assert chi_square < CHI_SQUARE_9_DF_P0001


@pytest.mark.tc("UT-EMAIL-011")
def test_only_the_hash_is_kept():
    code = otc.new_code()
    token = otc.new_link_token()

    assert otc.digest(code) != code
    assert len(otc.digest(code)) == 64
    assert code not in otc.digest(code)
    assert len(token) >= 40  # 32 random bytes, URL-safe


@pytest.mark.tc("UT-EMAIL-012")
def test_code_expires_after_ten_minutes():
    stored = otc.digest("123456")
    expires = NOW + timedelta(minutes=otc.CODE_MINUTES)

    fresh = otc.check_code("123456", stored, expires_at=expires, attempts=0, now=NOW + timedelta(minutes=9))
    late = otc.check_code("123456", stored, expires_at=expires, attempts=0, now=NOW + timedelta(minutes=10, seconds=1))

    assert fresh.status is otc.CodeStatus.VALID
    assert late.status is otc.CodeStatus.EXPIRED
    assert not late.accepted


@pytest.mark.tc("UT-EMAIL-012", "SEC-EMAIL-001")
def test_fifth_wrong_attempt_locks_and_sixth_is_refused_even_when_right():
    stored = otc.digest("123456")
    expires = NOW + timedelta(minutes=otc.CODE_MINUTES)
    attempts = 0
    results = []
    for _ in range(otc.MAX_ATTEMPTS):
        result = otc.check_code("000000", stored, expires_at=expires, attempts=attempts, now=NOW)
        attempts = result.attempts
        results.append(result)

    sixth = otc.check_code("123456", stored, expires_at=expires, attempts=attempts, now=NOW)

    assert [r.status for r in results[:-1]] == [otc.CodeStatus.WRONG] * (otc.MAX_ATTEMPTS - 1)
    assert results[-1].status is otc.CodeStatus.LOCKED
    assert results[-1].invalidate
    assert sixth.status is otc.CodeStatus.LOCKED
    assert not sixth.accepted


@pytest.mark.tc("UT-EMAIL-012", "SEC-EMAIL-003")
def test_link_is_single_use_and_expires_after_thirty_minutes():
    expires = NOW + timedelta(minutes=otc.LINK_MINUTES)

    assert otc.link_status(expires_at=expires, used_at=None, now=NOW) is otc.CodeStatus.VALID
    assert otc.link_status(expires_at=expires, used_at=NOW, now=NOW) is otc.CodeStatus.USED
    assert (
        otc.link_status(expires_at=expires, used_at=None, now=expires + timedelta(seconds=1)) is otc.CodeStatus.EXPIRED
    )


@pytest.mark.tc("SEC-EMAIL-001")
def test_resend_waits_a_minute_and_stops_after_five_a_day():
    assert otc.resend_wait_seconds(last_sent_at=NOW - timedelta(seconds=20), sent_today=1, now=NOW) == 40
    assert otc.resend_wait_seconds(last_sent_at=NOW - timedelta(seconds=61), sent_today=1, now=NOW) == 0
    assert otc.resend_wait_seconds(last_sent_at=None, sent_today=0, now=NOW) == 0
    day_wait = otc.resend_wait_seconds(last_sent_at=NOW - timedelta(hours=1), sent_today=otc.DAILY_SENDS, now=NOW)
    assert day_wait > otc.RESEND_SECONDS
