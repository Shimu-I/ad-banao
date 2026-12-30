"""The order of docs/agent/TASKS.md: the numbers are the order of the work, and no open task waits for a later one."""

import re
from pathlib import Path
from typing import NamedTuple

import pytest

AGENT = Path(__file__).resolve().parents[3] / "docs" / "agent"
FIRST_IN_ORDER = 5  # the phases before were done in another order than their numbers
ROW = re.compile(r"^\| (P(\d+)-\d{2}) \| (\w+) \| ([^|]*) \|", re.M)


class Task(NamedTuple):
    """One row of the ledger."""

    id: str
    phase: int
    status: str
    needs: list[str]


def expand(cell: str) -> list[str]:
    """The task or phase ids of a Deps cell: `P5-08`, a range such as `P8-07..12`, or a whole phase such as `P7`."""
    ids: list[str] = []
    for part in filter(None, (piece.strip() for piece in cell.split(","))):
        if part == "-":
            continue
        if spread := re.fullmatch(r"(P\d+)-(\d{2})\.\.(\d{2})", part):
            ids += [f"{spread[1]}-{n:02}" for n in range(int(spread[2]), int(spread[3]) + 1)]
        else:
            assert re.fullmatch(r"P\d+(-\d{2})?", part), f"cannot read the dependency {part!r}"
            ids.append(part)
    return ids


def read(ledger: str) -> list[Task]:
    """Every row of the ledger, in order."""
    return [Task(id_, int(phase), status, expand(needs)) for id_, phase, status, needs in ROW.findall(ledger)]


def problems(tasks: list[Task]) -> list[str]:
    """What would keep an open task from starting when the rows are done from top to bottom."""
    status = {task.id: task.status for task in tasks}
    found = [f"{task.id} is there twice" for task in tasks if sum(other.id == task.id for other in tasks) > 1]
    above: set[str] = set()
    for task in tasks:
        for need in task.needs if task.status not in {"done", "skip"} else []:
            if "-" not in need:
                if int(need[1:]) >= task.phase:
                    found.append(f"{task.id} needs the whole phase {need}, which is not an earlier one")
            elif need not in status:
                found.append(f"{task.id} needs {need}, which does not exist")
            elif status[need] == "skip":
                found.append(f"{task.id} needs {need}, which is skipped")
            elif status[need] != "done" and int(need[1:].split("-")[0]) > task.phase:
                found.append(f"{task.id} needs {need} of a later phase")
            elif status[need] != "done" and need not in above:
                found.append(f"{task.id} needs {need}, which stands below it")
        above.add(task.id)
    return found


@pytest.mark.tc("LINT-ALL-028")
def test_open_tasks_can_be_done_from_top_to_bottom():
    tasks = read((AGENT / "TASKS.md").read_text(encoding="utf-8"))

    assert len(tasks) > 100
    assert problems(tasks) == []


@pytest.mark.tc("LINT-ALL-028")
def test_the_numbers_from_p5_on_are_the_order_of_the_work():
    ids = [task.id for task in read((AGENT / "TASKS.md").read_text(encoding="utf-8")) if task.phase >= FIRST_IN_ORDER]
    last = max(int(id_[1]) for id_ in ids)
    numbers = {phase: sum(id_.startswith(f"P{phase}-") for id_ in ids) for phase in range(FIRST_IN_ORDER, last + 1)}

    assert ids == [f"P{phase}-{n:02}" for phase, count in numbers.items() for n in range(1, count + 1)]


@pytest.mark.tc("LINT-ALL-028")
def test_a_proposed_case_has_an_id_of_its_own():
    rows = re.compile(r"^\| ([A-Z0-9]+(?:-[A-Z]+)?-\d{3}) \|", re.M)
    text = (AGENT / "P1-25-proposed-cases.md").read_text(encoding="utf-8")
    proposed = [id_ for id_ in rows.findall(text) if id_ != "UT-IMG-006"]  # a change of a case, not a new one
    catalogue = {
        id_
        for path in (AGENT.parent / "testing").glob("*.md")
        if path.name != "all-tests.md"
        for id_ in rows.findall(path.read_text(encoding="utf-8"))
    }

    assert proposed
    assert sorted(id_ for id_ in set(proposed) if proposed.count(id_) > 1 or id_ in catalogue) == []


@pytest.mark.tc("LINT-ALL-028")
def test_every_open_task_is_described_in_its_phase_file():
    tasks = read((AGENT / "TASKS.md").read_text(encoding="utf-8"))
    missing = [
        task.id
        for task in tasks
        if task.status not in {"done", "skip"}
        and f"\n## {task.id} " not in (AGENT / "phases" / f"P{task.phase}.md").read_text(encoding="utf-8")
    ]

    assert missing == []


@pytest.mark.tc("LINT-ALL-028")
def test_each_kind_of_blocked_task_is_found():
    rows = [
        "| P1-01 | todo | P2-01 | a | b |",  # a later phase
        "| P1-02 | todo | P1-03 | a | b |",  # a row below
        "| P1-03 | todo | P1 | a | b |",  # its own phase
        "| P1-04 | todo | P1-09 | a | b |",  # no such task
        "| P1-05 | skip | - | a | b |",
        "| P1-06 | todo | P1-03..05 | a | b |",  # one of the range is skipped
        "| P2-01 | todo | P1,P1-06 | a | b |",  # fine
    ]

    assert problems(read("\n".join(rows))) == [
        "P1-01 needs P2-01 of a later phase",
        "P1-02 needs P1-03, which stands below it",
        "P1-03 needs the whole phase P1, which is not an earlier one",
        "P1-04 needs P1-09, which does not exist",
        "P1-06 needs P1-05, which is skipped",
    ]
