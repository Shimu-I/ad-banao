"""A person's own data: a backup they can download, and removing the whole account.

The backup is a ZIP with ``adbanao-backup.json`` (profile, brands, products, ads) and ``files/<key>`` for every picture
the account uses. Picture keys are made from the picture's own SHA-256, so putting the same files back in later gives
the same keys and the JSON still points at them.
"""

import io
import json
import re
import zipfile
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import String, cast, delete, or_, select, update
from sqlalchemy.orm import Session

from app.db import activity
from app.db.models import (
    ActivityEvent,
    Ad,
    Brand,
    IssueReport,
    Notification,
    OneTimeCode,
    PendingSignup,
    Product,
    User,
    UserSession,
    VerificationCheck,
    VerificationReport,
)
from app.storage import Storage

FORMAT = "adbanao-backup"
VERSION = 1
JSON_NAME = "adbanao-backup.json"
FILE_KEY = re.compile(r"^(avatars|brands|products|backgrounds|ads)/[0-9a-f]{64}\.(jpg|png|webp)$")
SCENE_KEYS = ("photo_key", "logo_key", "background")


def _scene_files(scene: dict[str, Any] | None) -> list[str]:
    """The picture keys an ad's scene points at (the AI background carries an ``ai:`` prefix)."""
    keys: list[str] = []
    for name in SCENE_KEYS:
        value = (scene or {}).get(name)
        if isinstance(value, str):
            value = value.removeprefix("ai:")
            if FILE_KEY.match(value):
                keys.append(value)
    return keys


class Account:
    """Everything one person owns, read once."""

    def __init__(self, db: Session, user: User) -> None:
        """Load the person's brands, products and ads."""
        self.user = user
        self.brands = list(db.scalars(select(Brand).where(Brand.user_id == user.id).order_by(Brand.id)))
        brand_ids = [b.id for b in self.brands]
        self.products = list(
            db.scalars(select(Product).where(Product.brand_id.in_(brand_ids)).order_by(Product.id)) if brand_ids else []
        )
        product_ids = [p.id for p in self.products]
        self.ads = list(
            db.scalars(select(Ad).where(Ad.product_id.in_(product_ids)).order_by(Ad.id)) if product_ids else []
        )

    def file_keys(self) -> list[str]:
        """Every stored picture this account uses, once each."""
        keys = [self.user.avatar_path, *(b.logo_path for b in self.brands), *(p.image_path for p in self.products)]
        for ad in self.ads:
            keys.append(ad.rendered_image_path)
            keys.extend(_scene_files(ad.scene))
        return sorted({k for k in keys if k and FILE_KEY.match(k)})


def backup_document(account: Account) -> dict[str, Any]:
    """The JSON half of the backup."""
    user = account.user
    return {
        "format": FORMAT,
        "version": VERSION,
        "exported_at": datetime.now(UTC).isoformat(),
        "profile": {
            "display_name": user.display_name,
            "business_name": user.business_name,
            "phone": user.phone,
            "language": user.language,
            "avatar_key": user.avatar_path,
        },
        "brands": [
            {
                "id": b.id,
                "name": b.name,
                "primary_colors": b.primary_colors,
                "secondary_colors": b.secondary_colors,
                "fonts": b.fonts,
                "logo_key": b.logo_path,
                "tone_notes": b.tone_notes,
                "is_archived": b.is_archived,
            }
            for b in account.brands
        ],
        "products": [
            {
                "id": p.id,
                "brand_id": p.brand_id,
                "name": p.name,
                "description": p.description,
                "price": None if p.price is None else str(p.price),
                "original_price": None if p.original_price is None else str(p.original_price),
                "currency": p.currency,
                "unit": p.unit,
                "specs": p.specs,
                "allowed_claims": p.allowed_claims,
                "key_features": p.key_features,
                "image_key": p.image_path,
                "image_sha256": p.image_sha256,
                "is_archived": p.is_archived,
            }
            for p in account.products
        ],
        "ads": [
            {
                "id": a.id,
                "product_id": a.product_id,
                "headline": a.headline,
                "caption": a.caption,
                "description": a.description,
                "language": a.language,
                "template_name": a.template_name,
                "rendered_image_key": a.rendered_image_path,
                "scene": a.scene,
                "status": a.status.value,
                "content_hash": a.content_hash,
            }
            for a in account.ads
        ],
    }


_README = (
    "AdBanao backup\n\n"
    "adbanao-backup.json holds your brands, products and ads. The folder files/ holds their pictures.\n"
    "To use it again, sign in to AdBanao, open Profile and choose 'Restore from a backup', then pick this ZIP file.\n"
    "Your password is never part of a backup.\n"
)


def build_backup(account: Account, storage: Storage) -> bytes:
    """The whole backup as ZIP bytes (pictures are already compressed, so they are stored as they are)."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(JSON_NAME, json.dumps(backup_document(account), ensure_ascii=False, indent=2))
        zf.writestr("README.txt", _README)
        for key in account.file_keys():
            data = storage.get(key)
            if data is not None:
                zf.writestr(zipfile.ZipInfo(f"files/{key}"), data, zipfile.ZIP_STORED)
    return out.getvalue()


def _still_used(db: Session, key: str) -> bool:
    """True when someone else's row still points at this stored file (the same picture can be shared by hash)."""
    return bool(
        db.scalar(
            select(User.id)
            .where(User.avatar_path == key)
            .union_all(
                select(Brand.id).where(Brand.logo_path == key),
                select(Product.id).where(Product.image_path == key),
                select(Ad.id).where(or_(Ad.rendered_image_path == key, cast(Ad.scene, String).like(f"%{key}%"))),
            )
            .limit(1)
        )
    )


def delete_account(db: Session, user: User, storage: Storage, event: str) -> int:
    """Remove the person and everything they made. Returns how many stored pictures were deleted.

    The activity log keeps its lines but loses the link to the person; one line, with no name or email, records that
    an account was deleted. Pictures go last, and only those no other account still uses.
    """
    account = Account(db, user)
    keys = account.file_keys()
    ad_ids = [a.id for a in account.ads]
    product_ids = [p.id for p in account.products]
    brand_ids = [b.id for b in account.brands]
    email = user.email
    if ad_ids:
        report_ids = select(VerificationReport.id).where(VerificationReport.ad_id.in_(ad_ids))
        db.execute(delete(VerificationCheck).where(VerificationCheck.report_id.in_(report_ids)))
        db.execute(delete(VerificationReport).where(VerificationReport.ad_id.in_(ad_ids)))
        db.execute(delete(Ad).where(Ad.id.in_(ad_ids)))
    if product_ids:
        db.execute(delete(Product).where(Product.id.in_(product_ids)))
    if brand_ids:
        db.execute(delete(Brand).where(Brand.id.in_(brand_ids)))
    db.execute(delete(Notification).where(Notification.user_id == user.id))
    db.execute(delete(IssueReport).where(IssueReport.user_id == user.id))
    db.execute(delete(OneTimeCode).where(OneTimeCode.user_id == user.id))
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    db.execute(delete(PendingSignup).where(PendingSignup.email == email))
    db.execute(update(ActivityEvent).where(ActivityEvent.user_id == user.id).values(user_id=None))
    db.execute(update(ActivityEvent).where(ActivityEvent.actor_id == user.id).values(actor_id=None))
    db.expire_all()
    db.delete(db.get(User, user.id))
    activity.record(db, event, None, detail="an account was deleted")
    db.commit()
    removed = 0
    for key in keys:
        if not _still_used(db, key):
            storage.delete(key)
            removed += 1
    return removed
