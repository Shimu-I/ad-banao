"""Check that every TODO/FIXME marker names a task, like ``TODO(P2-11): reason`` (P1-08, LINT-ALL-007).

A marker is the word in capitals followed by a space, a colon, an opening bracket or the end of the line. It must be
written ``TODO(<id>)`` or ``TODO(<id>, <id>)`` with ids such as ``P1-08``, and every id must be a row of the task
ledger. The ledger (docs/agent/TASKS.md) is kept out of git, so where it is missing (CI) only the form is checked and a
note says so.

Markdown files are skipped: the docs describe the convention in prose. This file is skipped too, because it spells the
markers out.

Usage:
    python scripts/check_todos.py                  # every file git knows about (tracked or new, not ignored)
    python scripts/check_todos.py FILE...          # only these files (pre-commit passes the staged ones)
    python scripts/check_todos.py --tasks PATH     # another ledger, e.g. in tests
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TASKS = ROOT / "docs" / "agent" / "TASKS.md"
TASK_ID = r"P\d+-\d{2}"
MARKER = re.compile(r"\b(?:TODO|FIXME)\b(?=[\s:(]|$)")
TAGGED = re.compile(rf"\((?P<ids>{TASK_ID}(?:, {TASK_ID})*)\)")
LEDGER_ROW = re.compile(rf"^\|\s*({TASK_ID})\s*\|", re.MULTILINE)
SKIPPED_SUFFIXES = {".md", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".pdf", ".ttf", ".otf", ".woff", ".woff2"}
SELF = Path(__file__).resolve()


def known_tasks(ledger: Path) -> set[str] | None:
    """Return the task ids in the ledger, or None when the ledger file is missing.

    Args:
        ledger: Path to the task ledger (a Markdown table whose first column is the task id).

    Returns:
        The set of ids, or None if the file does not exist.
    """
    if not ledger.is_file():
        return None
    return set(LEDGER_ROW.findall(ledger.read_text(encoding="utf-8")))


def repository_files() -> list[Path]:
    """Return every file git tracks or would track (new and not ignored) that still exists on disk."""
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout.splitlines()
    return [ROOT / name for name in sorted(set(listed)) if (ROOT / name).is_file()]


def problems_in(path: Path, tasks: set[str] | None) -> list[str]:
    """Return one message per marker in ``path`` that has no task tag or names an unknown task.

    Args:
        path: The file to read. Binary files and files that are not UTF-8 are skipped.
        tasks: Known task ids, or None to check only the form.

    Returns:
        Messages such as ``backend/app/x.py:12: TODO without (<task-id>)``.
    """
    if path.suffix.lower() in SKIPPED_SUFFIXES or path.resolve() == SELF:
        return []
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return []
    if "\x00" in text:
        return []
    shown = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
    found = []
    for number, line in enumerate(text.splitlines(), start=1):
        for marker in MARKER.finditer(line):
            word = marker.group(0)
            tag = TAGGED.match(line, marker.end())
            if not tag:
                found.append(f"{shown}:{number}: {word} without (<task-id>), e.g. {word}(P1-08): reason")
                continue
            unknown = [task for task in tag.group("ids").split(", ") if tasks is not None and task not in tasks]
            if unknown:
                found.append(f"{shown}:{number}: {word} names {', '.join(unknown)}, which is not in the task ledger")
    return found


def check(paths: Iterable[Path], tasks: set[str] | None) -> list[str]:
    """Collect the problems in every path.

    Args:
        paths: Files to check.
        tasks: Known task ids, or None to check only the form.

    Returns:
        All problems, in file order.
    """
    return [problem for path in paths for problem in problems_in(path, tasks)]


def main(argv: Sequence[str] | None = None) -> int:
    """Run the check and print the result.

    Args:
        argv: Command-line arguments without the program name; defaults to ``sys.argv[1:]``.

    Returns:
        0 when every marker is tagged with known tasks, 1 otherwise.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="*", type=Path, help="files to check (default: every file git knows about)")
    parser.add_argument("--tasks", type=Path, default=DEFAULT_TASKS, help="the task ledger")
    args = parser.parse_args(argv)
    tasks = known_tasks(args.tasks)
    if tasks is None:
        print(f"note: {args.tasks} not found; checking the form of each marker only, not that its task exists")
    paths = [path.resolve() for path in args.files] if args.files else repository_files()
    problems = check(paths, tasks)
    for problem in problems:
        print(problem)
    if problems:
        print(f"{len(problems)} marker(s) need a task id: write TODO(<task-id>): reason (see docs/09-contributing.md)")
        return 1
    print(f"OK: every marker names a task ({len(paths)} files checked)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
