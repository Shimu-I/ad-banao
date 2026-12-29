"""The refresh of the disposable email domains takes only a list that cannot lock out real people (P3-13)."""

import importlib.util
from pathlib import Path

import pytest

from app.domain.email_policy import COMMON_DOMAINS

pytestmark = pytest.mark.tc("SEC-EMAIL-002")

ROOT = Path(__file__).resolve().parents[3]
COMMIT = "5eb01f8b3f0a3b350f0a6100a70e99347e38e656"
README = (
    "# app/data\n\n"
    "| disposable_email_blocklist.conf | github.com/x/x, commit c08bf2d | CC0 1.0 | 2026-12-17 |\n"
    "| disposable_email_allowlist.conf | ours | project | 2026-12-17 |\n"
)


def _load():
    spec = importlib.util.spec_from_file_location("refresh_blocklist", ROOT / "scripts" / "refresh_blocklist.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


refresh = _load()
CURRENT = frozenset(f"trash{number}.com" for number in range(100))


def _text(*extra, drop=0):
    return "\n".join([*sorted(CURRENT)[drop:], *extra]) + "\n"


@pytest.fixture
def data(tmp_path):
    (tmp_path / refresh.LIST_NAME).write_text(_text(), encoding="utf-8")
    (tmp_path / "README.md").write_text(README, encoding="utf-8")
    return tmp_path


def _run(data, text):
    return refresh.main(["--data", str(data)], fetch=lambda: (COMMIT, text))


def test_a_good_list_is_stored_sorted_with_its_source(data, capsys):
    assert _run(data, _text("new-trash.com", "New-Trash.com", "", "# a comment", "a-first.com")) == 0

    lines = (data / refresh.LIST_NAME).read_text(encoding="utf-8").splitlines()
    assert lines == sorted({*CURRENT, "new-trash.com", "a-first.com"})
    readme = (data / "README.md").read_text(encoding="utf-8")
    assert "commit 5eb01f8" in readme
    assert "c08bf2d" not in readme
    assert "| disposable_email_allowlist.conf | ours | project | 2026-12-17 |" in readme
    assert "2 added, 0 removed" in capsys.readouterr().out


def test_an_unchanged_list_changes_no_file(data):
    before = (data / "README.md").read_text(encoding="utf-8")

    assert _run(data, _text()) == 0
    assert (data / "README.md").read_text(encoding="utf-8") == before


@pytest.mark.tc("UT-EMAIL-013")
@pytest.mark.parametrize("domain", [*COMMON_DOMAINS, "com.bd", "edu.bd", "co.uk"])
def test_a_list_that_blocks_a_common_provider_or_a_whole_country_is_refused(domain):
    with pytest.raises(ValueError, match=domain):
        refresh.checked(_text(domain), CURRENT)


@pytest.mark.tc("UT-EMAIL-013")
@pytest.mark.parametrize("line", ["com", "<html>", "a b.com", "-a.com", "a..com", "ｍail.com", "x@trash.com"])
def test_a_line_that_is_no_domain_is_refused(line):
    with pytest.raises(ValueError, match="not a domain"):
        refresh.checked(_text(line), CURRENT)


@pytest.mark.tc("UT-EMAIL-013")
def test_a_list_that_lost_more_than_a_tenth_is_refused():
    assert len(refresh.checked(_text(drop=10), CURRENT)) == 90
    with pytest.raises(ValueError, match="11 of 100"):
        refresh.checked(_text(drop=11), CURRENT)


@pytest.mark.tc("UT-EMAIL-013")
def test_a_refused_list_leaves_the_files_alone(data, capsys):
    before = (data / refresh.LIST_NAME).read_bytes()

    assert _run(data, "") == 1
    assert (data / refresh.LIST_NAME).read_bytes() == before
    assert "refused" in capsys.readouterr().out


def test_the_shipped_list_passes_its_own_check():
    text = (ROOT / "backend" / "app" / "data" / refresh.LIST_NAME).read_text(encoding="utf-8")

    assert refresh.checked(text, frozenset()) == text.splitlines()
