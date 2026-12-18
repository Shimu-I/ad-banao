"""Check commit messages: Conventional Commits with a task id at the end of the subject (P1-01).

A good subject looks like ``fix(ai): default Groq model to gpt-oss-120b (P0-01)``. Several tasks are written
``(P1-02, P1-03)``. GitHub's squash merge appends ``(#140)``, which is accepted after the task id.

This is a standard-library script rather than the Node commitlint package, so the hook and the CI job need no
install step (the commitlint CLI pulls in tens of MB of packages, over the 1 MB dependency limit in CLAUDE.md).

Usage:
    python scripts/check_commit_msg.py .git/COMMIT_EDITMSG    # commit-msg hook (pre-commit passes the file)
    python scripts/check_commit_msg.py --range BASE..HEAD     # every non-merge commit in a range (CI)
    python scripts/check_commit_msg.py --text "feat(x): y (P1-01)"   # one subject, e.g. a pull request title
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

TYPES = ("feat", "fix", "docs", "style", "refactor", "perf", "test", "build", "ci", "chore", "revert")
MAX_SUBJECT_LENGTH = 100
TASK_ID = r"P\d+-\d{2}"
SUBJECT_PATTERN = re.compile(
    rf"^(?P<type>[a-z]+)(?:\((?P<scope>[a-z0-9][a-z0-9/._-]*)\))?(?P<breaking>!)?: (?P<description>.+?)"
    rf" \((?P<tasks>{TASK_ID}(?:, {TASK_ID})*)\)(?: \(#\d+\))?$"
)
HEADER_PATTERN = re.compile(r"^(?P<type>[a-z]+)(?:\([^)]*\))?!?: ")
# Subjects git or GitHub write themselves; the commits they refer to are checked on their own.
GENERATED_PREFIXES = ("Merge ", 'Revert "', "fixup! ", "squash! ", "amend! ")
EXAMPLE = "fix(ai): default Groq model to gpt-oss-120b (P0-01)"


def message_lines(message: str) -> list[str]:
    """Return the message lines without git's comment lines and the diff that ``commit -v`` adds.

    Args:
        message: The raw commit message, as git writes it to the message file.

    Returns:
        The lines git keeps when it records the commit, with leading blank lines dropped.
    """
    lines: list[str] = []
    for line in message.splitlines():
        if line.startswith("# ------------------------ >8 ------------------------"):
            break
        if line.startswith("#"):
            continue
        lines.append(line.rstrip())
    while lines and not lines[0]:
        lines.pop(0)
    return lines


def check_subject(subject: str) -> list[str]:
    """Check one subject line.

    Args:
        subject: The first line of a commit message, or a pull request title.

    Returns:
        One plain-language problem per broken rule; empty when the subject is valid.
    """
    if subject.startswith(GENERATED_PREFIXES):
        return []
    if not subject.strip():
        return ["the subject is empty"]
    problems: list[str] = []
    if len(subject) > MAX_SUBJECT_LENGTH:
        problems.append(f"the subject is {len(subject)} characters; the limit is {MAX_SUBJECT_LENGTH}")
    header = HEADER_PATTERN.match(subject)
    if header is None:
        problems.append("the subject must start with 'type: ' or 'type(scope): ', for example 'fix(ai): '")
    elif header.group("type") not in TYPES:
        problems.append(f"'{header.group('type')}' is not a commit type; use one of: {', '.join(TYPES)}")
    match = SUBJECT_PATTERN.match(subject)
    if match is None:
        if not re.search(rf"\({TASK_ID}(?:, {TASK_ID})*\)(?: \(#\d+\))?$", subject):
            problems.append("the subject must end with the task id in brackets, for example '(P1-01)'")
        elif header is not None and not problems:
            problems.append("the scope may use only lower-case letters, digits and / . _ -")
        return problems
    description = match.group("description")
    if description[0].isupper():
        problems.append("the description must start with a lower-case letter")
    if description.endswith("."):
        problems.append("the description must not end with a full stop")
    return problems


def check_message(message: str) -> list[str]:
    """Check a whole commit message: the subject and the blank line before the body.

    Args:
        message: The raw commit message.

    Returns:
        One plain-language problem per broken rule; empty when the message is valid.
    """
    lines = message_lines(message)
    if not lines:
        return ["the commit message is empty"]
    problems = check_subject(lines[0])
    if len(lines) > 1 and lines[1]:
        problems.append("leave one blank line between the subject and the body")
    return problems


def commits_in_range(revision_range: str) -> list[tuple[str, str]]:
    """List the non-merge commits in a git revision range.

    Args:
        revision_range: A range git understands, such as ``origin/main..HEAD``.

    Returns:
        ``(short sha, full message)`` pairs, oldest first.
    """
    output = subprocess.run(
        ["git", "log", "--no-merges", "--reverse", "--format=%h%x00%B%x1e", revision_range],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout
    commits: list[tuple[str, str]] = []
    for raw_record in output.split("\x1e"):
        record = raw_record.strip("\n")
        if record:
            sha, _, body = record.partition("\x00")
            commits.append((sha, body))
    return commits


def report(label: str, problems: Sequence[str]) -> None:
    """Print the problems found in one message to standard error."""
    print(f"{label}:", file=sys.stderr)
    for problem in problems:
        print(f"  - {problem}", file=sys.stderr)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the check and return the process exit code (0 valid, 1 invalid)."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("message_file", nargs="?", type=Path, help="file holding the commit message")
    source.add_argument("--range", dest="revision_range", help="check every non-merge commit in BASE..HEAD")
    source.add_argument("--text", help="check one subject line, such as a pull request title")
    arguments = parser.parse_args(argv)

    if arguments.revision_range:
        targets = [(f"commit {sha}", body) for sha, body in commits_in_range(arguments.revision_range)]
    elif arguments.text is not None:
        targets = [("title", arguments.text)]
    else:
        targets = [("commit message", arguments.message_file.read_text(encoding="utf-8"))]

    failed = False
    for label, message in targets:
        problems = check_message(message)
        if problems:
            failed = True
            subject = (message_lines(message) or [""])[0]
            report(f"{label} '{subject}'", problems)
    if failed:
        print(f"\nExpected: type(scope): description (task id). Example: {EXAMPLE}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
