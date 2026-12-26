#!/usr/bin/env python3
"""Fetch the newest list of disposable email domains into backend/app/data (P3-13).

The list (CC0) comes from github.com/disposable-email-domains/disposable-email-domains, at the newest commit of its
main branch. A list that could lock out real people is refused and nothing is written: one that names a common mailbox
provider or a whole country's domains, holds a line that is no domain, or lost more than a tenth of the entries.

    python scripts/refresh_blocklist.py     # make blocklist; the workflow blocklist.yml runs it every week
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import urllib.request
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.domain.email_policy import COMMON_DOMAINS  # noqa: E402  (needs backend/ on the path first)

DATA = ROOT / "backend" / "app" / "data"
LIST_NAME = "disposable_email_blocklist.conf"
REPOSITORY = "disposable-email-domains/disposable-email-domains"
TIMEOUT_SECONDS = 30
LARGEST_LOSS = 0.1
# An entry also blocks every name under it, so these would refuse all addresses of a country.
SHARED_SUFFIXES = frozenset({"com.bd", "net.bd", "org.bd", "edu.bd", "ac.bd", "gov.bd", "co.uk", "ac.uk", "co.in"})
DOMAIN = re.compile(r"([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?")
README_ROW = re.compile(rf"(?m)^(\| {re.escape(LIST_NAME)} \|.*commit )[0-9a-f]+( \|.*\| )\d{{4}}-\d\d-\d\d \|$")


def fetch_newest() -> tuple[str, str]:
    """The newest commit of the upstream list, and the list at that commit."""
    listed = subprocess.run(
        ["git", "ls-remote", f"https://github.com/{REPOSITORY}", "refs/heads/main"],
        capture_output=True,
        text=True,
        check=True,
        timeout=TIMEOUT_SECONDS,
    )
    commit = listed.stdout.split()[0]
    address = f"https://raw.githubusercontent.com/{REPOSITORY}/{commit}/{LIST_NAME}"
    with urllib.request.urlopen(address, timeout=TIMEOUT_SECONDS) as answer:
        return commit, answer.read().decode("utf-8")


def _domains(text: str) -> set[str]:
    lines = (line.strip().lower() for line in text.splitlines())
    return {line for line in lines if line and not line.startswith("#")}


def checked(text: str, current: frozenset[str]) -> list[str]:
    """The domains of a new list, sorted, when it is safe to use.

    Args:
        text: The new list, one domain per line.
        current: The domains of the list in use.

    Returns:
        The new domains without doubles.

    Raises:
        ValueError: The list would refuse real people, or does not look like the list.
    """
    domains = _domains(text)
    malformed = sorted(domain for domain in domains if not DOMAIN.fullmatch(domain))
    if malformed:
        raise ValueError(f"not a domain: {', '.join(malformed[:5])}")
    needed = sorted(domains & (SHARED_SUFFIXES | set(COMMON_DOMAINS)))
    if needed:
        raise ValueError(f"real people use {', '.join(needed)}")
    lost = len(current - domains)
    if lost > LARGEST_LOSS * len(current):
        raise ValueError(f"{lost} of {len(current)} entries are gone")
    return sorted(domains)


def main(argv: Sequence[str] | None = None, fetch: Callable[[], tuple[str, str]] = fetch_newest) -> int:
    """Refresh the list and its row in the data README.

    Args:
        argv: Command-line arguments without the program name; defaults to ``sys.argv[1:]``.
        fetch: Gives the newest commit and list; tests pass their own.

    Returns:
        0 when the list is (now) the newest, 1 when the new list was refused.
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, default=DATA, help="the folder of the list (default: backend/app/data)")
    data = parser.parse_args(argv).data
    path, readme = data / LIST_NAME, data / "README.md"
    current = frozenset(_domains(path.read_text(encoding="utf-8")))
    commit, text = fetch()
    try:
        domains = checked(text, current)
    except ValueError as problem:
        print(f"refused the list at commit {commit[:7]}: {problem}. Nothing was changed.")
        return 1
    added, removed = len(set(domains) - current), len(current - set(domains))
    if added or removed:
        path.write_text("\n".join(domains) + "\n", encoding="utf-8", newline="\n")
        today = datetime.now(UTC).date().isoformat()
        row = README_ROW.sub(rf"\g<1>{commit[:7]}\g<2>{today} |", readme.read_text(encoding="utf-8"))
        readme.write_text(row, encoding="utf-8", newline="\n")
    print(f"{len(domains)} domains at commit {commit[:7]}: {added} added, {removed} removed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
