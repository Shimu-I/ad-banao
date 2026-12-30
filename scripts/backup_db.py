#!/usr/bin/env python3
"""Back up the whole database to a bucket, and restore a backup into an empty database (P7-04, ADR 0036).

    python scripts/backup_db.py backup            # make backup: dump, upload, check, delete what is too old
    python scripts/backup_db.py list              # the backups in the bucket, newest first
    python scripts/backup_db.py restore [NAME]    # make restore: the newest one, or NAME from the list

Settings come from the environment only, never from .env, so nobody backs up or fills a database by accident:
DATABASE_URL (what to back up), RESTORE_DATABASE_URL (an empty database to restore into), and the bucket in
BACKUP_S3_BUCKET, BACKUP_S3_ENDPOINT_URL, BACKUP_S3_ACCESS_KEY_ID, BACKUP_S3_SECRET_ACCESS_KEY and BACKUP_S3_REGION.
BACKUP_DIR, a folder on this computer, takes the place of the bucket when it is set.
pg_dump and pg_restore must be at least as new as the server.

A backup is two objects: the dump, and a list with its SHA-256 and the number of rows of every table at the moment of
the dump. A restore compares both. Pictures that are in a bucket are not part of it. The output names no host, no
account and no table contents, because the logs of the workflow backup.yml are public.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psycopg
from botocore.exceptions import BotoCoreError, ClientError
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.storage import LocalStorage, S3Storage, Storage  # noqa: E402  (needs backend/ on the path first)

FOLDER = "database"
STAMP = "%Y%m%dT%H%M%SZ"
OBJECT = re.compile(rf"{FOLDER}/adbanao-(\d{{8}}T\d{{6}}Z)\.(dump|json)")
DAILY = 7
WEEKLY = 4
CONNECT_SECONDS = 15


class BackupError(Exception):
    """The backup or restore did not happen, or cannot be trusted; the message says why."""


@dataclass(frozen=True)
class Manifest:
    """What a dump must contain."""

    sha256: str
    size_bytes: int
    server_version: str
    rows: dict[str, int]
    """Rows of every table, counted in the same snapshot that pg_dump read."""


def kept(moments: Sequence[datetime]) -> set[datetime]:
    """The backups to keep: the newest of each of the last 7 days that have one, then of 4 weeks before those.

    Days and weeks without a backup do not count, so when the nightly run stops, the old backups stay.
    """
    by_day: dict[Any, datetime] = {}
    for moment in sorted(moments):
        by_day[moment.date()] = moment
    days = sorted(by_day.values(), reverse=True)
    by_week: dict[Any, datetime] = {}
    for moment in reversed(days[DAILY:]):
        by_week[moment.isocalendar()[:2]] = moment
    return {*days[:DAILY], *sorted(by_week.values(), reverse=True)[:WEEKLY]}


def _key(moment: datetime, ending: str) -> str:
    return f"{FOLDER}/adbanao-{moment.strftime(STAMP)}.{ending}"


def _stamps(storage: Storage) -> dict[datetime, set[str]]:
    """The moments that have an object of ours, with the endings that are there."""
    found: dict[datetime, set[str]] = {}
    for stored in storage.objects(FOLDER):
        match = OBJECT.fullmatch(stored.key)
        if match:
            moment = datetime.strptime(match[1], STAMP).replace(tzinfo=UTC)
            found.setdefault(moment, set()).add(match[2])
    return found


def backups(storage: Storage) -> list[datetime]:
    """The complete backups, newest first; one that stopped half-way has no manifest and is not listed."""
    return sorted((moment for moment, endings in _stamps(storage).items() if len(endings) > 1), reverse=True)


def prune(storage: Storage) -> int:
    """Delete backups that are too old, and leftovers of runs that stopped before the newest one; returns how many."""
    complete = backups(storage)
    if not complete:
        return 0
    keep = kept(complete)
    old = [moment for moment in _stamps(storage) if moment not in keep and moment < complete[0]]
    for moment in old:
        for ending in ("json", "dump"):  # the manifest first: without it the backup no longer counts
            storage.delete(_key(moment, ending))
    return len(old)


def _scrubbed(text: str, url: str) -> str:
    """The text without the parts of the database address, which must not reach a public log."""
    parts = conninfo_to_dict(url)
    for name in ("password", "host", "hostaddr", "user"):
        if parts.get(name):
            text = text.replace(str(parts[name]), "***")
    return text.strip()


def _run(command: Sequence[str], url: str) -> str:
    """Run a PostgreSQL tool against the database; the password travels in the environment, not in the arguments."""
    parts: dict[str, Any] = dict(conninfo_to_dict(url))
    password = parts.pop("password", None)
    environment = {**os.environ, "PGCONNECT_TIMEOUT": str(CONNECT_SECONDS)}
    if password:
        environment["PGPASSWORD"] = str(password)
    target = f"--dbname={make_conninfo(**parts)}"
    try:
        done = subprocess.run([*command, target], env=environment, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        raise BackupError(f"{command[0]} is not installed (PostgreSQL client tools)") from None
    if done.returncode != 0:
        raise BackupError(f"{command[0]} failed: {_scrubbed(done.stderr, url)}")
    return done.stdout


def _connect(url: str) -> psycopg.Connection[Any]:
    try:
        return psycopg.connect(url, connect_timeout=CONNECT_SECONDS)
    except psycopg.OperationalError as exc:
        raise BackupError(f"the database does not answer: {_scrubbed(str(exc), url)}") from None


def _count_rows(db: psycopg.Connection[Any]) -> dict[str, int]:
    """Rows per table of the schema public."""
    tables = db.execute("select tablename from pg_tables where schemaname = 'public' order by tablename").fetchall()
    counts = {}
    for (table,) in tables:
        counted = db.execute(sql.SQL("select count(*) from public.{}").format(sql.Identifier(table))).fetchone()
        counts[table] = counted[0] if counted else 0
    return counts


def dump(url: str, target: Path) -> Manifest:
    """Write the database to the file with pg_dump, and count its rows in the very same snapshot.

    Only the schema public is dumped: Supabase keeps schemas of its own that cannot be restored elsewhere.
    """
    with _connect(url) as db:
        db.execute("set transaction isolation level repeatable read, read only")
        exported = db.execute("select pg_export_snapshot(), current_setting('server_version')").fetchone()
        if exported is None:
            raise BackupError("the database gave no snapshot")
        snapshot, version = exported
        rows = _count_rows(db)
        if not rows:
            raise BackupError("the database has no tables; nothing was backed up")
        citext = db.execute("select 1 from pg_extension where extname = 'citext'").fetchone()
        extension = ["--extension=citext"] if citext else []  # pg_dump stops when it is asked for one that is not there
        options = ["--format=custom", "--schema=public", "--no-owner", "--no-privileges", *extension]
        _run(["pg_dump", *options, f"--snapshot={snapshot}", f"--file={target}"], url)
    data = target.read_bytes()
    return Manifest(hashlib.sha256(data).hexdigest(), len(data), version, rows)


def backup(url: str, storage: Storage, now: datetime) -> Manifest:
    """Dump the database, upload it, check what the bucket gives back, then delete what is too old.

    The manifest is written last, so a run that stops half-way leaves no backup that looks complete.
    """
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "database.dump"
        manifest = dump(url, file)
        storage.put(_key(now, "dump"), file.read_bytes(), "application/octet-stream")
    _checked_dump(storage, now, manifest)
    storage.put(_key(now, "json"), json.dumps(asdict(manifest)).encode(), "application/json")
    return manifest


def _checked_dump(storage: Storage, moment: datetime, manifest: Manifest) -> bytes:
    data: bytes | None = storage.get(_key(moment, "dump"))
    if data is None or hashlib.sha256(data).hexdigest() != manifest.sha256:
        raise BackupError("the dump in the bucket is not the one that was made")
    return data


def restore(url: str, storage: Storage, moment: datetime) -> Manifest:
    """Fill an empty database from a backup and compare the rows of every table.

    Everything happens in one transaction: when it fails, the database is empty again.

    Raises:
        BackupError: The database is not empty, the backup is damaged, or the rows differ afterwards.
    """
    stored = storage.get(_key(moment, "json"))
    if stored is None:
        raise BackupError("there is no such backup")
    manifest = Manifest(**json.loads(stored))
    data = _checked_dump(storage, moment, manifest)
    with _connect(url) as db:
        if db.execute("select 1 from pg_class where relnamespace = 'public'::regnamespace limit 1").fetchone():
            raise BackupError("the database to restore into is not empty; nothing was changed")
    with tempfile.TemporaryDirectory() as folder:
        file, contents = Path(folder) / "database.dump", Path(folder) / "contents"
        file.write_bytes(data)
        listed = subprocess.run(["pg_restore", "--list", str(file)], capture_output=True, text=True, check=False)
        if listed.returncode != 0:
            raise BackupError(f"pg_restore cannot read the dump: {listed.stderr.strip()}")
        # Every database has a schema public already, and creating it again would stop the restore.
        lines = [line for line in listed.stdout.splitlines() if " SCHEMA - public " not in line]
        contents.write_text("\n".join(lines), encoding="utf-8")
        options = ["--single-transaction", "--exit-on-error", "--no-owner", "--no-privileges"]
        _run(["pg_restore", *options, f"--use-list={contents}", str(file)], url)
    with _connect(url) as db:
        rows = _count_rows(db)
    different = sorted(name for name in {*rows, *manifest.rows} if rows.get(name) != manifest.rows.get(name))
    if different:
        raise BackupError(f"restored, but these tables have other rows than the backup: {', '.join(different)}")
    return manifest


def _setting(environment: Mapping[str, str], name: str) -> str:
    value = environment.get(name, "").strip()
    if not value:
        raise BackupError(f"set {name} first")
    return value


def _database(environment: Mapping[str, str], name: str) -> str:
    url = _setting(environment, name).replace("postgresql+psycopg://", "postgresql://", 1)
    if not url.startswith(("postgresql://", "postgres://")):
        raise BackupError(f"{name} must be a PostgreSQL address")
    return url


def _place(environment: Mapping[str, str]) -> Storage:
    folder = environment.get("BACKUP_DIR", "").strip()
    if folder:
        return LocalStorage(folder)
    return S3Storage(
        bucket=_setting(environment, "BACKUP_S3_BUCKET"),
        endpoint_url=_setting(environment, "BACKUP_S3_ENDPOINT_URL"),
        access_key=_setting(environment, "BACKUP_S3_ACCESS_KEY_ID"),
        secret_key=_setting(environment, "BACKUP_S3_SECRET_ACCESS_KEY"),
        region=_setting(environment, "BACKUP_S3_REGION"),
    )


def _summary(manifest: Manifest, started: float) -> str:
    megabytes = manifest.size_bytes / 1_000_000
    return (
        f"{len(manifest.rows)} tables, {sum(manifest.rows.values())} rows, {megabytes:.2f} MB, "
        f"{time.monotonic() - started:.1f} s"
    )


def _chosen(storage: Storage, name: str | None) -> datetime:
    if name:
        try:
            return datetime.strptime(name, STAMP).replace(tzinfo=UTC)
        except ValueError:
            raise BackupError(f"{name} is not a name from the list") from None
    complete = backups(storage)
    if not complete:
        raise BackupError("there is no backup in the bucket")
    return complete[0]


def _do(arguments: argparse.Namespace, environment: Mapping[str, str]) -> None:
    started = time.monotonic()
    if arguments.command == "backup":
        url, storage = _database(environment, "DATABASE_URL"), _place(environment)
        now = datetime.now(UTC).replace(microsecond=0)
        manifest = backup(url, storage, now)
        print(f"Backed up {now.strftime(STAMP)}: {_summary(manifest, started)}. Deleted {prune(storage)} old ones.")
    elif arguments.command == "restore":
        url, storage = _database(environment, "RESTORE_DATABASE_URL"), _place(environment)
        moment = _chosen(storage, arguments.name)
        manifest = restore(url, storage, moment)
        print(f"Restored {moment.strftime(STAMP)}: {_summary(manifest, started)}. Every table has the rows it had.")
    else:
        for moment in backups(_place(environment)):
            print(moment.strftime(STAMP))


def main(argv: Sequence[str], environment: Mapping[str, str]) -> int:
    """Run one command; returns the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("backup")
    commands.add_parser("list")
    commands.add_parser("restore").add_argument("name", nargs="?")
    try:
        _do(parser.parse_args(argv), environment)
    except BackupError as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1
    except ClientError as exc:
        print(f"FAILED: the bucket refused: {exc.response['Error'].get('Code')}", file=sys.stderr)
        return 1
    except BotoCoreError as exc:  # its text names the address, which must not reach a public log
        print(f"FAILED: the bucket does not answer ({type(exc).__name__})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
