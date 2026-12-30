"""A person's own data: download a backup, restore one, and delete the account."""

from fastapi import APIRouter, File, Response, UploadFile

from app.api.v1.common import binary_route
from app.api.v1.deps import SESSION_COOKIE, AccountData, Backups, RequestSettings, SignedIn, Verified
from app.db.models import User
from app.schemas.auth import AccountDelete
from app.services.account_data import MAX_ZIP_BYTES

router = APIRouter(prefix="/users/me", tags=["account"])


@router.get(
    "/export",
    operation_id="download_backup",
    **binary_route("application/zip", description="A ZIP with your brands, products, ads and their pictures."),
)
def download_backup(backups: Backups, user: User = SignedIn) -> Response:
    """Everything the person made, as a ZIP they can keep and restore later. The password is never in it."""
    backup = backups.backup(user.id)
    headers = {"Content-Disposition": f'attachment; filename="{backup.filename}"', "Cache-Control": "no-store"}
    return Response(content=backup.data, media_type=backup.media_type, headers=headers)


@router.post("/delete", operation_id="delete_my_account", status_code=204)
def delete_my_account(
    body: AccountDelete, response: Response, settings: RequestSettings, accounts: AccountData, user: User = SignedIn
) -> None:
    """Delete the account and everything in it, after checking the password. This cannot be undone."""
    accounts.delete(user.id, body.password)
    response.delete_cookie(SESSION_COOKIE, path="/", domain=settings.auth.cookie_domain or None)


@router.post("/import", operation_id="restore_from_backup")
def restore_from_backup(backups: Backups, file: UploadFile = File(...), user: User = Verified) -> dict[str, int]:
    """Put a backup ZIP back: its brands, products and ads are added to this account (ads come back as drafts)."""
    return backups.restore(user.id, file.file.read(MAX_ZIP_BYTES + 1))  # one byte more shows that it is too large
