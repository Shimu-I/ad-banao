"""Which database backups are kept, and what the backup script refuses (P7-04)."""

import importlib.util
import sys
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path

import pytest
from botocore.exceptions import ClientError, EndpointConnectionError

from app.storage import LocalStorage

pytestmark = pytest.mark.tc("IT-STOR-001")

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "backup_db.py"
NIGHT = datetime(2027, 1, 1, 20, 30, tzinfo=UTC)
ADDRESS = "postgresql://owner:p4ss-word@db.example.com:5432/adbanao"


def load():
    spec = importlib.util.spec_from_file_location("backup_db", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look their module up by name
    spec.loader.exec_module(module)
    return module


script = load()


def _put(storage, moment, *endings):
    for ending in endings or ("dump", "json"):
        storage.put(script._key(moment, ending), b"x")


@pytest.mark.tc("IT-BKP-002")
def test_after_months_of_nights_seven_days_and_four_weeks_are_kept(tmp_path):
    storage = LocalStorage(tmp_path)
    for night in range(90):
        _put(storage, NIGHT + timedelta(days=night))
        script.prune(storage)

    left = script.backups(storage)
    last = NIGHT + timedelta(days=89)
    ages = [(last - moment).days for moment in left]

    assert ages[:7] == [0, 1, 2, 3, 4, 5, 6]
    assert len(ages) == 7 + 4
    assert ages[7] == 7  # the newest of a week that is still leaving the seven days
    assert {older - newer for newer, older in pairwise(ages[8:])} == {7}
    assert ages[-1] >= 22
    assert len(list(storage.objects("database"))) == 2 * len(left)


def test_several_backups_of_one_day_count_once():
    day = [NIGHT + timedelta(minutes=minute) for minute in range(3)]
    before = [NIGHT - timedelta(days=days) for days in range(1, 7)]

    assert script.kept([*day, *before]) == {day[-1], *before}


def test_old_backups_stay_when_no_new_ones_are_made():
    nights = [NIGHT - timedelta(days=400 + night) for night in range(7)]

    assert script.kept(nights) == set(nights)


def test_a_run_that_stopped_half_way_is_no_backup_and_is_cleared_by_the_next(tmp_path):
    storage = LocalStorage(tmp_path)
    _put(storage, NIGHT, "dump")
    assert script.backups(storage) == []
    assert script.prune(storage) == 0

    _put(storage, NIGHT + timedelta(days=1))

    assert script.prune(storage) == 1
    assert script.backups(storage) == [NIGHT + timedelta(days=1)]
    assert not storage.exists(script._key(NIGHT, "dump"))


@pytest.mark.tc("IT-BKP-002")
def test_other_things_in_the_bucket_are_left_alone(tmp_path):
    storage = LocalStorage(tmp_path)
    storage.put("database/notes.txt", b"mine")
    for night in range(30):
        _put(storage, NIGHT + timedelta(days=night))

    script.prune(storage)

    assert storage.get("database/notes.txt") == b"mine"


def test_an_error_does_not_give_the_address_away():
    said = 'connection to "db.example.com" as "owner" with p4ss-word failed'

    assert script._scrubbed(said, ADDRESS) == 'connection to "***" as "***" with *** failed'


@pytest.mark.parametrize(
    ("command", "environment", "said"),
    [
        ("backup", {}, "DATABASE_URL"),
        ("backup", {"DATABASE_URL": "sqlite:///x.db"}, "PostgreSQL"),
        ("restore", {"DATABASE_URL": ADDRESS}, "RESTORE_DATABASE_URL"),
        ("backup", {"DATABASE_URL": ADDRESS}, "BACKUP_S3_BUCKET"),
    ],
)
def test_a_missing_setting_stops_it(command, environment, said, capsys):
    assert script.main([command], environment) == 1
    assert said in capsys.readouterr().err


@pytest.mark.parametrize(
    ("problem", "said"),
    [
        (EndpointConnectionError(endpoint_url="https://secret-project.example.com"), "does not answer"),
        (
            ClientError({"Error": {"Code": "EntityTooLarge", "Message": "secret-project"}}, "PutObject"),
            "EntityTooLarge",
        ),
    ],
)
def test_a_bucket_problem_is_one_line_without_its_address(problem, said, monkeypatch, capsys):
    def fail(environment):
        raise problem

    monkeypatch.setattr(script, "_place", fail)

    assert script.main(["list"], {}) == 1
    error = capsys.readouterr().err
    assert said in error
    assert "secret-project" not in error
