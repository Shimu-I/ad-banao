#!/usr/bin/env python3
"""Approval step for golden images (UT-RND-004; P1-19): a changed picture becomes the golden only when a person says so.

    python scripts/approve_goldens.py                          # make goldens-review: list + reports/goldens/review.html
    python scripts/approve_goldens.py --approve --reason "..." # make goldens-approve REASON="...": every candidate
    python scripts/approve_goldens.py --approve --reason "..." --name fb-forest   # only some

The golden test (backend/tests/unit/test_golden_images.py) writes a candidate, a diff picture and its score to
reports/goldens/ for every picture that is new or differs. Review them side by side, then approve with a reason: the
candidates are copied to backend/tests/goldens/render/ and a row (date, approver, pictures, scores, reason) is added
to backend/tests/goldens/APPROVALS.md, so the change and its reason are reviewed with the commit.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = ROOT / "reports" / "goldens"
GOLDENS = ROOT / "backend" / "tests" / "goldens" / "render"
APPROVALS = ROOT / "backend" / "tests" / "goldens" / "APPROVALS.md"
APPROVALS_HEADER = (
    "# Golden image approvals\n\nEvery change to backend/tests/goldens/render/ (UT-RND-004), written by "
    "`make goldens-approve`. Scores are the mean difference from the old golden (new = no golden before).\n\n"
    "| Date | Approved by | Pictures (score) | Reason |\n|---|---|---|---|\n"
)


@dataclass(frozen=True)
class Candidate:
    """A picture waiting for approval.

    Attributes:
        name: `<size>-<template>`.
        score: Mean difference from the current golden, or None when there is none.
    """

    name: str
    score: float | None


def candidates(folder: Path | None = None) -> list[Candidate]:
    """The candidates the golden test left, by name.

    Args:
        folder: Where the test writes them (default: CANDIDATES, read when called so a test can patch it).

    Returns:
        The candidates that have a picture.
    """
    folder = folder or CANDIDATES
    found = []
    for meta in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        data = json.loads(meta.read_text(encoding="utf-8"))
        if (folder / f"{data['name']}.png").is_file():
            found.append(Candidate(str(data["name"]), data.get("score")))
    return found


def _score(candidate: Candidate) -> str:
    return "new" if candidate.score is None else f"{candidate.score:.2f}"


def review_page(found: list[Candidate], folder: Path | None = None, goldens: Path | None = None) -> str:
    """A static page with golden, candidate and diff side by side.

    Args:
        found: The candidates.
        folder: Where the candidates are (the page is written there).
        goldens: The approved pictures.

    Returns:
        The page.
    """
    folder, goldens = folder or CANDIDATES, goldens or GOLDENS
    rows = []
    for candidate in found:
        golden = goldens / f"{candidate.name}.png"
        cells = [
            f'<img src="{golden.as_uri()}" alt="golden">' if golden.is_file() else "no golden yet",
            f'<img src="{candidate.name}.png" alt="candidate">',
            f'<img src="{candidate.name}-diff.png" alt="diff">' if (folder / f"{candidate.name}-diff.png").is_file()
            else "-",
        ]  # fmt: skip
        rows.append(
            f"<tr><th>{html.escape(candidate.name)}<br>{_score(candidate)}</th>"
            + "".join(f"<td>{cell}</td>" for cell in cells)
            + "</tr>"
        )
    return (
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><title>Golden images to review</title><style>'
        "body{font:14px system-ui,sans-serif;margin:1rem}img{max-width:30vw;border:1px solid #ccc}"
        "td,th{vertical-align:top;padding:.4rem;text-align:left}</style></head><body><h1>Golden images to review</h1>"
        "<p>Golden (approved) | candidate (drawn now) | difference x8. Approve with "
        '<code>make goldens-approve REASON="..."</code>.</p>'
        f"<table><tr><th>Picture</th><th>Golden</th><th>Candidate</th><th>Diff</th></tr>{''.join(rows)}</table>"
        "</body></html>\n"
    )


def approver() -> str:
    """The git user name, else the login name."""
    try:
        name = subprocess.run(
            ["git", "config", "user.name"], cwd=ROOT, capture_output=True, text=True, check=False
        ).stdout.strip()
    except OSError:
        name = ""
    return name or os.environ.get("USER") or os.environ.get("USERNAME") or "unknown"


def approve(  # noqa: PLR0913 (the paths are parameters so tests can use a scratch folder)
    chosen: list[Candidate],
    reason: str,
    who: str,
    *,
    folder: Path | None = None,
    goldens: Path | None = None,
    approvals: Path | None = None,
) -> None:
    """Make the candidates the goldens and record the approval.

    Args:
        chosen: The candidates to approve.
        reason: Why the pictures changed.
        who: The approver.
        folder: Where the candidates are.
        goldens: The approved pictures.
        approvals: The approval log.

    The path defaults are the module constants, read when called, so a test that patches them never writes to the
    real goldens.
    """
    folder, goldens, approvals = folder or CANDIDATES, goldens or GOLDENS, approvals or APPROVALS
    goldens.mkdir(parents=True, exist_ok=True)
    for candidate in chosen:
        shutil.copyfile(folder / f"{candidate.name}.png", goldens / f"{candidate.name}.png")
        for suffix in (".png", "-diff.png", ".json"):
            (folder / f"{candidate.name}{suffix}").unlink(missing_ok=True)
    if not approvals.is_file():
        approvals.write_text(APPROVALS_HEADER, encoding="utf-8")
    pictures = ", ".join(f"{c.name} ({_score(c)})" for c in chosen)
    cleaned = reason.replace("|", "/").replace("\n", " ").strip()
    with approvals.open("a", encoding="utf-8") as log:
        log.write(f"| {datetime.now().astimezone().date().isoformat()} | {who} | {pictures} | {cleaned} |\n")


def main(argv: list[str] | None = None) -> int:
    """List or approve the candidates.

    Args:
        argv: Command-line arguments (default: sys.argv[1:]).

    Returns:
        The exit code: 1 when --approve has nothing to approve or no reason.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--approve", action="store_true", help="make the candidates the goldens")
    parser.add_argument("--reason", default="", help="why the pictures changed (required with --approve)")
    parser.add_argument("--name", action="append", default=[], help="approve only this picture (repeatable)")
    parser.add_argument("--by", default="", help="who approves (default: git user.name)")
    arguments = parser.parse_args(argv)
    found = candidates()
    if arguments.name:
        found = [c for c in found if c.name in set(arguments.name)]
    if not arguments.approve:
        if found:
            (CANDIDATES / "review.html").write_text(review_page(found), encoding="utf-8")
            print(f"Review: {CANDIDATES / 'review.html'}")
        for candidate in found:
            print(f"  {candidate.name}: {_score(candidate)}")
        print("Nothing to review." if not found else 'Then: make goldens-approve REASON="..."')
        return 0
    if not found:
        print("Nothing to approve: run the golden test first (it writes candidates to reports/goldens/).")
        return 1
    if not arguments.reason.strip():
        print('Say why the pictures changed: --reason "..." (make goldens-approve REASON="...").')
        return 1
    approve(found, arguments.reason, arguments.by.strip() or approver())
    print(f"Approved {len(found)} picture(s); recorded in {APPROVALS.relative_to(ROOT)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
