"""A person's own data: download a backup, and delete the account."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, Response, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.common import binary_route
from app.api.v1.deps import SESSION_COOKIE, FileStorage, Resources, get_current_user
from app.core.errors import BadRequestError, ConflictError
from app.db import activity
from app.db.models import User
from app.db.session import get_db
from app.domain import events
from app.domain.catalog import Role
from app.domain.security import verify_password
from app.schemas.auth import AccountDelete
from app.services import account_data

router = APIRouter(prefix="/users/me", tags=["account"])


@router.get(
    "/export",
    operation_id="download_backup",
    **binary_route("application/zip", description="A ZIP with your brands, products, ads and their pictures."),
)
def download_backup(
    storage: FileStorage, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    """Everything the person made, as a ZIP they can keep and restore later. The password is never in it."""
    data = account_data.build_backup(account_data.Account(db, user), storage)
    activity.record(db, events.BACKUP_DOWNLOADED, user.id)
    db.commit()
    name = f"adbanao-backup-{datetime.now(UTC):%Y-%m-%d}.zip"
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"},
    )


@router.post("/delete", operation_id="delete_my_account", status_code=204)
def delete_my_account(
    body: AccountDelete,
    response: Response,
    resources: Resources,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete the account and everything in it, after checking the password. This cannot be undone."""
    if not verify_password(body.password, user.password_hash):
        raise BadRequestError("That password is not right.")
    if user.role == Role.ADMIN:
        others = db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role == Role.ADMIN, User.is_active.is_(True), User.id != user.id)
        )
        if not others:
            raise ConflictError("You are the only admin. Make someone else an admin before deleting this account.")
    account_data.delete_account(db, user, resources.storage, events.ACCOUNT_DELETED)
    response.delete_cookie(SESSION_COOKIE, path="/", domain=resources.settings.auth.cookie_domain or None)


@router.post("/import", operation_id="restore_from_backup")
def restore_from_backup(
    storage: FileStorage,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Put a backup ZIP back: its brands, products and ads are added to this account (ads come back as drafts)."""
    raw = file.file.read(account_data.MAX_ZIP_BYTES + 1)
    try:
        counts = account_data.restore_backup(db, user, raw, storage)
    except account_data.BackupRejectedError as error:
        db.rollback()
        raise BadRequestError(str(error)) from None
    detail = f"{counts['brands']} brands, {counts['products']} products, {counts['ads']} ads"
    activity.record(db, events.BACKUP_RESTORED, user.id, detail=detail)
    db.commit()
    return counts
