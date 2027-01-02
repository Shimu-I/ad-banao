"""Admin commands for the person running the server.

    python -m app.cli make-admin   someone@example.com [--secret-word WORD]
    python -m app.cli set-secret   someone@example.com [--secret-word WORD]
    python -m app.cli remove-admin someone@example.com
    python -m app.cli list-admins
    python -m app.cli clean-files [--delete]
    python -m app.cli copy-files
    python -m app.cli openapi [--write]
    python -m app.cli messages [--write]

This is the way to create the first admin in production, where the ADMIN_EMAILS list is ignored.
The person must already have signed up. An admin signs in on the admin page with email,
password and a secret word; the word is stored only as a hash. Without --secret-word the
command asks for it (typing is hidden), which keeps it out of your shell history.

`clean-files` counts the stored pictures that nothing uses; with --delete it deletes them (docs/07-operations.md).

`copy-files` copies the pictures kept in the database to the bucket and checks every copy (docs/07-operations.md).

`openapi` prints the API's OpenAPI document as JSON; with --write (`make openapi`) it updates the reviewed copy.

`messages` does the same with the list of every sentence of the API, which the web app must have a text for.
"""

import argparse
import getpass
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import ENV_FILE, Settings, get_settings
from app.db import activity
from app.db.models import User
from app.db.session import make_engine, make_sessionmaker
from app.domain import events
from app.domain.catalog import AccountStatus, Role
from app.domain.events import DomainEvent
from app.domain.roles import secret_word_problem
from app.domain.security import hash_password, normalize_email
from app.domain.sentences import FINDINGS, NO_ADVICE, PARTS, SENTENCES
from app.factory import create_app
from app.resources import build_resources
from app.services.file_cleanup import FileCleanup
from app.services.file_copy import FileCopy
from app.services.uow import UnitOfWork
from app.storage import DatabaseStorage, build_bucket

CONTRACT_FILE = ENV_FILE.parent / "tests" / "contract" / "openapi.json"
"""The reviewed OpenAPI document (LINT-API-014)."""
MESSAGES_FILE = CONTRACT_FILE.with_name("messages.json")
"""Every sentence of the API, for the tests of the web app (ADR 0063)."""


def _open_session() -> Session:
    """A session on the configured database; the command line has no app whose engine it could borrow."""
    return make_sessionmaker(make_engine(get_settings().database.url))()


def _ask_secret() -> str | None:
    first = getpass.getpass("Secret word for the admin sign-in page: ")
    if first != getpass.getpass("Type it again: "):
        print("The two words are different.", file=sys.stderr)
        return None
    return first


def _set_secret(user: User, word: str | None) -> bool:
    word = (word if word is not None else _ask_secret()) or ""
    problem = secret_word_problem(word)
    if problem:
        print(problem, file=sys.stderr)
        return False
    user.admin_secret_hash = hash_password(word.strip())
    return True


def _make_admin(email: str, word: str | None) -> int:
    with _open_session() as db:
        user = db.scalar(select(User).where(User.email == normalize_email(email)))
        if user is None:
            print(f"No user with email {email}. They must sign up first.", file=sys.stderr)
            return 1
        if (word is not None or not user.admin_secret_hash) and not _set_secret(user, word):
            return 1
        if user.role != Role.ADMIN:
            activity.record(db, DomainEvent(events.ADMIN_ROLE_CHANGED, user.id, "user -> admin (command line)"))
            user.role = Role.ADMIN
        db.commit()
        print(f"{user.email} is an admin and can sign in on the admin page.")
        return 0


def _set_secret_cmd(email: str, word: str | None) -> int:
    with _open_session() as db:
        user = db.scalar(select(User).where(User.email == normalize_email(email)))
        if user is None:
            print(f"No user with email {email}.", file=sys.stderr)
            return 1
        if user.role != Role.ADMIN:
            print("That user is not an admin. Use make-admin first.", file=sys.stderr)
            return 1
        if not _set_secret(user, word):
            return 1
        # Browsers verified with the old word are signed out of the admin area.
        for s in user.sessions:
            s.admin_verified = False
        db.commit()
        print(f"Secret word changed for {user.email}.")
        return 0


def _remove_admin(email: str) -> int:
    with _open_session() as db:
        user = db.scalar(select(User).where(User.email == normalize_email(email)))
        if user is None:
            print(f"No user with email {email}.", file=sys.stderr)
            return 1
        if user.role == Role.USER:
            print(f"{user.email} is already a normal user.")
            return 0
        others = db.scalar(
            select(User.id)
            .where(User.role == Role.ADMIN, User.status == AccountStatus.ACTIVE, User.id != user.id)
            .limit(1)
        )
        if others is None:
            print("Refusing: this is the last active admin.", file=sys.stderr)
            return 1
        activity.record(db, DomainEvent(events.ADMIN_ROLE_CHANGED, user.id, "admin -> user (command line)"))
        user.role = Role.USER
        user.admin_secret_hash = None
        for s in user.sessions:
            s.admin_verified = False
        db.commit()
        print(f"{user.email} is now a normal user.")
        return 0


def _list_admins() -> int:
    with _open_session() as db:
        for u in db.scalars(select(User).where(User.role == Role.ADMIN).order_by(User.id)):
            state = "active" if u.is_active else "suspended"
            print(f"{u.email}\t{state}\t{'secret word set' if u.admin_secret_hash else 'NO secret word'}")
    return 0


def _clean_files(*, delete: bool) -> int:
    resources = build_resources(get_settings())
    try:
        found = FileCleanup(lambda: UnitOfWork(resources.sessionmaker), resources.storage).run(delete=delete)
    finally:
        resources.engine.dispose()
    done = "Deleted" if delete else "Would delete"
    print(
        f"{done} {found.rows} rows and {found.objects} of {found.objects_seen} stored pictures ({found.bytes} bytes)."
    )
    return 0


def _copy_files() -> int:
    settings = get_settings()
    bucket = settings.storage
    if not (bucket.s3_bucket and bucket.s3_access_key_id and bucket.s3_secret_access_key):
        print("Set S3_BUCKET, S3_ENDPOINT_URL, S3_ACCESS_KEY_ID and S3_SECRET_ACCESS_KEY first.", file=sys.stderr)
        return 1
    engine = make_engine(settings.database.url)
    sessions = make_sessionmaker(engine)
    try:
        report = FileCopy(lambda: UnitOfWork(sessions), DatabaseStorage(sessions), build_bucket(settings)).run()
    finally:
        engine.dispose()
    print(
        f"Copied {report.copied} pictures, {report.present} were there already; "
        f"filled in the size of {report.described} rows."
    )
    for key in report.damaged:
        print(f"NOT COPIED, damaged in the database: {key}", file=sys.stderr)
    for key in report.unverified:
        print(f"NOT VERIFIED, the bucket gave back something else: {key}", file=sys.stderr)
    return 0 if report.complete else 1


def openapi_document() -> dict[str, Any]:
    """The API's OpenAPI document, the same on every machine: it does not read .env and opens no database."""
    return create_app(Settings(_env_file=None, app_env="development", sentry_dsn="")).openapi()


def _export(document: dict[str, Any], file: Path, *, write: bool, sort: bool = False) -> int:
    text = json.dumps(document, indent=2, sort_keys=sort, ensure_ascii=False) + "\n"
    if write:
        file.write_text(text, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(text)
    return 0


def _messages() -> dict[str, Any]:
    return {"sentences": SENTENCES, "findings": FINDINGS, "no_advice": list(NO_ADVICE), "parts": list(PARTS)}


def main(argv: list[str] | None = None) -> int:
    """Run one admin command and return the exit code."""
    parser = argparse.ArgumentParser(prog="python -m app.cli", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("make-admin", "set-secret"):
        p = sub.add_parser(name)
        p.add_argument("email")
        p.add_argument("--secret-word", default=None)
    sub.add_parser("remove-admin").add_argument("email")
    sub.add_parser("list-admins")
    sub.add_parser("clean-files").add_argument("--delete", action="store_true")
    sub.add_parser("copy-files")
    for name in ("openapi", "messages"):
        sub.add_parser(name).add_argument("--write", action="store_true")
    args = parser.parse_args(argv)

    commands: dict[str, Callable[[], int]] = {
        "make-admin": lambda: _make_admin(args.email, args.secret_word),
        "set-secret": lambda: _set_secret_cmd(args.email, args.secret_word),
        "remove-admin": lambda: _remove_admin(args.email),
        "list-admins": _list_admins,
        "clean-files": lambda: _clean_files(delete=args.delete),
        "copy-files": _copy_files,
        "openapi": lambda: _export(openapi_document(), CONTRACT_FILE, write=args.write, sort=True),
        "messages": lambda: _export(_messages(), MESSAGES_FILE, write=args.write),
    }
    return commands[args.cmd]()


if __name__ == "__main__":
    raise SystemExit(main())
