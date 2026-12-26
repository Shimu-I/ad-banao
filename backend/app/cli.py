"""Admin commands for the person running the server.

    python -m app.cli make-admin   someone@example.com [--secret-word WORD]
    python -m app.cli set-secret   someone@example.com [--secret-word WORD]
    python -m app.cli remove-admin someone@example.com
    python -m app.cli list-admins
    python -m app.cli clean-files [--delete]
    python -m app.cli openapi [--write]

This is the way to create the first admin in production, where the ADMIN_EMAILS list is ignored.
The person must already have signed up. An admin signs in on the admin page with email,
password and a secret word; the word is stored only as a hash. Without --secret-word the
command asks for it (typing is hidden), which keeps it out of your shell history.

`clean-files` counts the stored pictures that nothing uses; with --delete it deletes them (docs/07-operations.md).

`openapi` prints the API's OpenAPI document as JSON; with --write (`make openapi`) it updates the reviewed copy.
"""

import argparse
import getpass
import json
import sys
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
from app.factory import create_app
from app.resources import build_resources
from app.services.file_cleanup import FileCleanup
from app.services.uow import UnitOfWork

CONTRACT_FILE = ENV_FILE.parent / "tests" / "contract" / "openapi.json"
"""The reviewed OpenAPI document (LINT-API-014)."""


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


def openapi_document() -> dict[str, Any]:
    """The API's OpenAPI document, the same on every machine: it does not read .env and opens no database."""
    return create_app(Settings(_env_file=None, app_env="development", sentry_dsn="")).openapi()


def _export_openapi(*, write: bool) -> int:
    text = json.dumps(openapi_document(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if write:
        CONTRACT_FILE.write_text(text, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(text)
    return 0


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
    sub.add_parser("openapi").add_argument("--write", action="store_true")
    args = parser.parse_args(argv)

    if args.cmd == "openapi":
        return _export_openapi(write=args.write)
    if args.cmd == "clean-files":
        return _clean_files(delete=args.delete)
    if args.cmd == "make-admin":
        return _make_admin(args.email, args.secret_word)
    if args.cmd == "set-secret":
        return _set_secret_cmd(args.email, args.secret_word)
    if args.cmd == "remove-admin":
        return _remove_admin(args.email)
    with _open_session() as db:
        for u in db.scalars(select(User).where(User.role == Role.ADMIN).order_by(User.id)):
            state = "active" if u.is_active else "suspended"
            print(f"{u.email}\t{state}\t{'secret word set' if u.admin_secret_hash else 'NO secret word'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
