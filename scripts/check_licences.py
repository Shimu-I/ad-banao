"""Check the licences of every locked dependency against the allow-list (LINT-DEP-017, P1-28).

Python: each package pinned in backend/requirements.txt and requirements-dev.txt, read from the installed package's
metadata (SPDX ``License-Expression``, then ``License ::`` classifiers, then the free-text ``License`` field). Packages
whose lock line has an environment marker (``; sys_platform == ...``) are only checked where they are installed.
npm: every package in web/package-lock.json, from its ``license`` field (no node_modules needed).

A licence passes when it belongs to an allowed family (MIT, BSD, Apache-2.0, ISC, MPL-2.0, PSF, Unlicense, CC0, OFL).
An SPDX ``OR`` passes when one side passes, ``AND`` when every side does. GPL, AGPL and non-commercial licences are
disallowed. Anything else (LGPL, an unknown or missing licence) must have a reviewed row in tests/licence-exceptions.txt
(``package | licence | reason``). A row that no longer matches a dependency fails too, so the list only shrinks.

Usage:
    python scripts/check_licences.py
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCKS = (ROOT / "backend" / "requirements.txt", ROOT / "backend" / "requirements-dev.txt")
NPM_LOCK = ROOT / "web" / "package-lock.json"
EXCEPTIONS = ROOT / "tests" / "licence-exceptions.txt"
PIN = re.compile(r"^(?P<name>[A-Za-z0-9_.\-]+)==\S+(?P<marker>\s*;.*?)?(?:\s*\\)?$")
ALLOWED = (
    ("MIT", re.compile(r"\bMIT\b|Expat", re.IGNORECASE)),
    ("BSD", re.compile(r"\b0?BSD\b", re.IGNORECASE)),
    ("Apache-2.0", re.compile(r"Apache", re.IGNORECASE)),
    ("ISC", re.compile(r"\bISCL?\b", re.IGNORECASE)),
    ("MPL-2.0", re.compile(r"MPL|Mozilla Public License 2", re.IGNORECASE)),
    ("PSF", re.compile(r"PSF|Python Software Foundation|CNRI-Python", re.IGNORECASE)),
    ("Unlicense", re.compile(r"Unlicense", re.IGNORECASE)),
    ("CC0", re.compile(r"CC0", re.IGNORECASE)),
    ("OFL", re.compile(r"OFL|Open Font License", re.IGNORECASE)),
)
DISALLOWED = re.compile(r"(?<!L)\bA?GPL|GNU General Public|non.?commercial|\bNC\b", re.IGNORECASE)


@dataclass(frozen=True)
class Dependency:
    """One locked package and the licence text found for it."""

    ecosystem: str
    name: str
    licence: str


def verdict(licence: str) -> str:
    """Classify a licence text as ``allowed``, ``disallowed`` or ``review``.

    Args:
        licence: An SPDX expression or a free-text licence name; empty when none was found.

    Returns:
        ``allowed`` for an allowed family, ``disallowed`` for GPL/AGPL/non-commercial, otherwise ``review``.
    """
    text = licence.strip().strip("()")
    if not text:
        return "review"
    options = re.split(r"\s+OR\s+|;\s*", text)
    results = []
    for option in options:
        parts = [part.strip().strip("()") for part in re.split(r"\s+AND\s+", option)]
        part_results = [_single(part) for part in parts]
        if "disallowed" in part_results:
            results.append("disallowed")
        elif all(result == "allowed" for result in part_results):
            results.append("allowed")
        else:
            results.append("review")
    if "allowed" in results:
        return "allowed"
    return "disallowed" if all(result == "disallowed" for result in results) else "review"


def _single(licence: str) -> str:
    if DISALLOWED.search(licence):
        return "disallowed"
    if re.search(r"LGPL|Lesser General", licence, re.IGNORECASE):
        return "review"
    return "allowed" if any(pattern.search(licence) for _, pattern in ALLOWED) else "review"


def python_licence(distribution: importlib.metadata.Distribution) -> str:
    """The licence of an installed Python package, from its metadata.

    Args:
        distribution: The installed distribution.

    Returns:
        The SPDX expression, the classifier names joined by "; ", or the free-text field; "" when none is given.
    """
    metadata = distribution.metadata
    expression = (metadata.get("License-Expression") or "").strip()
    if expression:
        return expression
    classifiers = [
        line.split("::")[-1].strip() for line in metadata.get_all("Classifier") or [] if line.startswith("License ::")
    ]
    classifiers = [name for name in classifiers if name != "OSI Approved"]
    if classifiers:
        return "; ".join(classifiers)
    return (metadata.get("License") or "").strip().splitlines()[0] if metadata.get("License") else ""


def python_dependencies(locks: tuple[Path, ...] = LOCKS) -> tuple[list[Dependency], list[str]]:
    """Every pinned Python package with its licence.

    Args:
        locks: The hash-locked requirements files.

    Returns:
        The dependencies, and problems for unconditional pins that are not installed.
    """
    found: dict[str, Dependency] = {}
    problems: list[str] = []
    for lock in locks:
        for line in lock.read_text(encoding="utf-8").splitlines():
            match = PIN.match(line.strip())
            if not match or match["name"].lower() in found:
                continue
            name = match["name"].lower()
            try:
                found[name] = Dependency("python", name, python_licence(importlib.metadata.distribution(name)))
            except importlib.metadata.PackageNotFoundError:
                if not match["marker"]:
                    problems.append(f"python {name}: pinned in {lock.name} but not installed (run make setup)")
    return list(found.values()), problems


def npm_dependencies(lock: Path = NPM_LOCK) -> list[Dependency]:
    """Every package in the npm lockfile with its licence field.

    Args:
        lock: web/package-lock.json (lockfile version 2 or 3).

    Returns:
        One dependency per package path; the root project is skipped.
    """
    packages = json.loads(lock.read_text(encoding="utf-8")).get("packages", {})
    return [
        Dependency("npm", path.rsplit("node_modules/", 1)[-1], str(entry.get("license") or ""))
        for path, entry in packages.items()
        if path
    ]


def read_exceptions(path: Path = EXCEPTIONS) -> dict[tuple[str, str], str]:
    """The reviewed exceptions: ``ecosystem name | licence | reason`` per line, ``#`` for comments.

    Args:
        path: The exceptions file.

    Returns:
        (ecosystem, name) -> the licence text the review covered.
    """
    rows: dict[tuple[str, str], str] = {}
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        package, licence, _reason = (cell.strip() for cell in line.split("|", 2))
        ecosystem, _, name = package.partition(" ")
        rows[(ecosystem, name.lower())] = licence
    return rows


def check(dependencies: list[Dependency], exceptions: dict[tuple[str, str], str]) -> list[str]:
    """Problems: disallowed licences, unreviewed ones, and exceptions that match nothing.

    Args:
        dependencies: Every dependency with its licence.
        exceptions: The reviewed exceptions from read_exceptions.

    Returns:
        One line per problem; empty when the gate passes.
    """
    problems = []
    used = set()
    for dependency in sorted(dependencies, key=lambda item: (item.ecosystem, item.name)):
        result = verdict(dependency.licence)
        key = (dependency.ecosystem, dependency.name.lower())
        if result == "allowed":
            continue
        if result == "review" and exceptions.get(key) == dependency.licence:
            used.add(key)
            continue
        shown = dependency.licence or "no licence given"
        reason = "disallowed" if result == "disallowed" else "needs a reviewed row in tests/licence-exceptions.txt"
        problems.append(f"{dependency.ecosystem} {dependency.name}: {shown} ({reason})")
    unused = sorted(set(exceptions) - used)
    problems += [f"{ecosystem} {name}: exception matches no dependency" for ecosystem, name in unused]
    return problems


def main(argv: list[str] | None = None) -> int:
    """Run the gate and print one line per problem.

    Args:
        argv: Command-line arguments (none are used yet; kept for tests).

    Returns:
        0 when every licence is allowed or reviewed, 1 otherwise.
    """
    argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None).parse_args(argv)
    python, problems = python_dependencies()
    dependencies = python + npm_dependencies()
    problems += check(dependencies, read_exceptions())
    for problem in problems:
        print(problem)
    print(f"licences: {'FAIL' if problems else 'PASS'} | {len(dependencies)} packages | {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
