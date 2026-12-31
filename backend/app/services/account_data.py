"""AccountDataService: a person's own data as a backup to download or restore, and removing the whole account.

The backup is a ZIP with ``adbanao-backup.json`` (profile, brands, products, ads, audiences, briefs, designs) and
``files/<key>`` for every picture the account uses. Picture keys are made from the picture's own SHA-256, so putting
the same files back in later gives the same keys and the JSON still points at them.
"""

import hashlib
import io
import json
import re
import zipfile
from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, date, datetime
from decimal import ROUND_DOWN, Decimal, InvalidOperation
from functools import partial
from typing import Any

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.planner.spec import DesignSpec
from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.db.catalogue_values import SPEC_NAME_LENGTH
from app.db.models import Ad, Audience, Brand, Brief, File, Product, User
from app.domain import events
from app.domain.ads import scene_text
from app.domain.catalog import CopySource, Currency, FileKind, Language, Role
from app.domain.events import DomainEvent
from app.domain.images import ImageRejected, inspect_image
from app.domain.naming import numbered_name
from app.domain.normalize import price_pair_problem
from app.domain.security import DUMMY_HASH, verify_password
from app.rendering.cutout import is_cutout_of
from app.repositories import (
    AccountDataRepository,
    AudienceRepository,
    BrandRepository,
    DesignSpecRepository,
    FileRepository,
    OwnedRows,
    ProductRepository,
    UserRepository,
    WorkspaceRepository,
)
from app.schemas.briefs import AudienceCreate, BriefCreate
from app.schemas.profiles import BrandUpdate, normalize_hex_color
from app.services.ad_versions import VersionContent, add_version
from app.services.briefs import with_defaults
from app.services.files import KIND_OF_FOLDER, StorageService, StoredImage, register
from app.services.planner import design_row
from app.services.uow import UnitOfWork
from app.services.uploads import Picture
from app.services.workspaces import scope
from app.storage import Storage

FORMAT = "adbanao-backup"
VERSION = 1
JSON_NAME = "adbanao-backup.json"
FILE_KEY = re.compile(r"^(avatars|brands|products|cutouts|backgrounds|ads)/[0-9a-f]{64}\.(jpg|png|webp)$")
SCENE_KEYS = ("photo_key", "cutout_key", "logo_key", "background")
BRAND_PROFILE = (
    "vision",
    "style_text",
    "traits",
    "type_pair",
    "words_always",
    "words_never",
    "whatsapp",
    "page_name",
    "delivery_area",
)
"""Fields of a brand that go into the backup as they are and come back through the checks of its form."""
AUDIENCE_FIELDS = tuple(AudienceCreate.model_fields)
BRIEF_FIELDS = tuple(BriefCreate.model_fields)
"""The same for all fields of an audience and of a brief."""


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


def file_keys(owned: OwnedRows) -> list[str]:
    """Every stored picture this account uses, once each."""
    keys = [owned.user.avatar_path, *(b.logo_path for b in owned.brands), *(p.image_path for p in owned.products)]
    keys.extend(p.cutout_path for p in owned.products)
    for ad in owned.ads:
        keys.append(ad.rendered_image_path)
        keys.extend(_scene_files(ad.scene))
    return sorted({k for k in keys if k and FILE_KEY.match(k)})


def backup_document(owned: OwnedRows) -> dict[str, Any]:
    """The JSON half of the backup."""
    user = owned.user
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
                **{name: getattr(b, name) for name in BRAND_PROFILE},
                "is_archived": b.is_archived,
            }
            for b in owned.brands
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
                "cutout_key": p.cutout_path,
                "is_archived": p.is_archived,
            }
            for p in owned.products
        ],
        "ads": [
            {
                "id": a.id,
                "product_id": a.product_id,
                "headline": scene_text(a.scene, "headline"),
                "caption": scene_text(a.scene, "tagline"),
                "description": scene_text(a.scene, "description"),
                "language": scene_text(a.scene, "language") or Language.EN,
                "template_name": scene_text(a.scene, "template"),
                "rendered_image_key": a.rendered_image_path,
                "scene": a.scene,
                "status": a.status.value,
                "content_hash": a.content_hash,
                "design_id": a.current_version.design_spec_id if a.current_version else None,
            }
            for a in owned.ads
        ],
        "audiences": [
            {"id": a.id, **{name: getattr(a, name) for name in AUDIENCE_FIELDS}, "is_archived": a.is_archived}
            for a in owned.audiences
        ],
        "briefs": [
            {
                "id": b.id,
                **{name: getattr(b, name) for name in BRIEF_FIELDS},
                "offer_ends_on": b.offer_ends_on and b.offer_ends_on.isoformat(),
                "is_archived": b.is_archived,
            }
            for b in owned.briefs
        ],
        "design_specs": [
            {"id": d.id, "brief_id": d.brief_id, "source": d.source, "spec": d.spec} for d in owned.designs
        ],
    }


_README = (
    "AdBanao backup\n\n"
    "adbanao-backup.json holds your brands, products, ads, audiences, briefs and designs. "
    "The folder files/ holds their pictures.\n"
    "To use it again, sign in to AdBanao, open Profile and choose 'Restore from a backup', then pick this ZIP file.\n"
    "Your password is never part of a backup.\n"
)


def _backup_zip(document: dict[str, Any], keys: list[str], storage: Storage) -> bytes:
    """The whole backup as ZIP bytes (pictures are already compressed, so they are stored as they are)."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(JSON_NAME, json.dumps(document, ensure_ascii=False, indent=2))
        zf.writestr("README.txt", _README)
        for key in keys:
            data = storage.get(key)
            if data is not None:
                zf.writestr(zipfile.ZipInfo(f"files/{key}"), data, zipfile.ZIP_STORED)
    return out.getvalue()


MAX_ZIP_BYTES = 60 * 1024 * 1024
MAX_ENTRIES = 1000
MAX_ENTRY_BYTES = 15 * 1024 * 1024
MAX_TOTAL_BYTES = 150 * 1024 * 1024
MAX_JSON_BYTES = 5 * 1024 * 1024
MAX_AMOUNT = Decimal("1e10")
NAME_TAKEN_MEANWHILE = "Your brands were changed while the backup was being added. Nothing was added; try again."


def _text(value: object, limit: int) -> str | None:
    return value[:limit] if isinstance(value, str) else None


def _strings(value: object) -> list[str]:
    return [v[:300] for v in value if isinstance(v, str)][:50] if isinstance(value, list) else []


def _money(value: object) -> Decimal | None:
    if value is None:
        return None
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return None
    if not amount.is_finite() or not 0 <= amount < MAX_AMOUNT:
        return None
    return amount.quantize(Decimal("0.01"), ROUND_DOWN)  # rounded here, so that prices are compared as they are stored


def _colors(value: object) -> list[str]:
    """The colours that are colours, each once, as the database wants them."""
    found: list[str] = []
    for item in _strings(value):
        with suppress(ValueError):
            found.append(normalize_hex_color(item))
    return list(dict.fromkeys(found))


def _brand_profile(item: dict[str, Any]) -> dict[str, Any]:
    """The parts of a brand's profile that its form would accept; a damaged one is left out, the rest stays."""
    kept: dict[str, Any] = {}
    for name in (name for name in BRAND_PROFILE if name in item):
        with suppress(ValidationError):
            kept[name] = getattr(BrandUpdate.model_validate({name: item[name]}), name)
    return kept


def _specs(value: object) -> dict[str, Any]:
    """The facts whose name fits; two names that differ only beyond the limit cannot both stay."""
    return {k: v for k, v in value.items() if len(k) <= SPEC_NAME_LENGTH} if isinstance(value, dict) else {}


def _prices(item: dict[str, Any]) -> dict[str, Any]:
    """Price, original price and currency as the database accepts them.

    An amount in a currency we do not know is left out: under another currency's sign it would be a wrong price.
    """
    currency = _text(item.get("currency"), 3) or Currency.BDT
    if currency not in set(Currency):
        return {"price": None, "original_price": None, "currency": Currency.BDT}
    price, original = _money(item.get("price")), _money(item.get("original_price"))
    if price_pair_problem(price, original):
        original = None  # no discount to show
    return {"price": price, "original_price": original, "currency": currency}


class _FreeNames:
    """Gives a restored row the name it had, or "Name (2)" when an active row already has that one."""

    def __init__(self, limit: int, taken: Callable[[str], bool]) -> None:
        self._limit = limit
        self._taken = taken
        self._next: dict[str, int] = {}  # so that a backup with one name many times does not count from 2 each time

    def __call__(self, name: str) -> str:
        number = self._next.get(name.lower(), 1)
        while self._taken(free := numbered_name(name, number, self._limit)):
            number += 1
        self._next[name.lower()] = number + 1
        return free


def _read_zip(raw: bytes) -> tuple[dict[str, Any], dict[str, bytes]]:
    """Open the ZIP safely: size limits first, then only the JSON and the picture files that are named right."""
    if len(raw) > MAX_ZIP_BYTES:
        raise BadRequestError("That file is too large to be a backup.")
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile:
        raise BadRequestError("That is not a ZIP file.") from None
    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_ENTRIES or sum(i.file_size for i in infos) > MAX_TOTAL_BYTES:
            raise BadRequestError("That backup is too large.")
        if any(i.file_size > MAX_ENTRY_BYTES for i in infos):
            raise BadRequestError("That backup holds a file that is too large.")
        try:
            meta = next(i for i in infos if i.filename == JSON_NAME)
        except StopIteration:
            raise BadRequestError("That ZIP is not an AdBanao backup.") from None
        if meta.file_size > MAX_JSON_BYTES:
            raise BadRequestError("That backup is not readable.")
        try:
            doc = json.loads(zf.read(meta))
        except (ValueError, zipfile.BadZipFile, RuntimeError):
            raise BadRequestError("That backup is not readable.") from None
        if not isinstance(doc, dict) or doc.get("format") != FORMAT or doc.get("version") != VERSION:
            raise BadRequestError("That ZIP is not an AdBanao backup.")
        files: dict[str, bytes] = {}
        for info in infos:
            name = info.filename
            if name.startswith("files/") and FILE_KEY.match(name[6:]):
                files[name[6:]] = zf.read(info)
    return doc, files


def _good_pictures(files: dict[str, bytes], storage: Storage) -> dict[str, StoredImage]:
    """Store each picture that really is the image its name says (SHA-256); return them by key."""
    pictures = StorageService(storage)
    good: dict[str, StoredImage] = {}
    for key, data in files.items():
        stem, _, ext = key.rpartition("/")[2].partition(".")
        if hashlib.sha256(data).hexdigest() != stem:
            continue
        try:
            info = inspect_image(data)
        except ImageRejected:
            continue
        if info.extension != "." + ext:
            continue
        good[key] = pictures.save(data, info, KIND_OF_FOLDER[key.partition("/")[0]])
    return good


def _without_forged_cutouts(
    good: dict[str, StoredImage], doc: dict[str, Any], files: dict[str, bytes]
) -> dict[str, StoredImage]:
    """The good pictures without the cutouts that were not cut from the photo of their product.

    A cutout never goes back to an ad on somebody's word: it shows the seller's product, unchanged (invariant 1).
    """
    real = set()
    for item in [i for i in doc.get("products", []) if isinstance(i, dict)]:
        photo, cutout = item.get("image_key"), item.get("cutout_key")
        if not (isinstance(photo, str) and isinstance(cutout, str) and photo in good and cutout in good):
            continue
        if is_cutout_of(files[cutout], files[photo]):
            real.add(cutout)
    return {key: image for key, image in good.items() if image.kind != FileKind.CUTOUT or key in real}


class _Pictures:
    """The backup's good pictures; one that is used becomes a file of the workspace."""

    def __init__(self, good: dict[str, StoredImage], add: Callable[[StoredImage], File]) -> None:
        self._good = good
        self._add = add
        self._files: dict[str, File] = {}

    def file(self, key: object) -> File | None:
        if not isinstance(key, str) or key not in self._good:
            return None
        if key not in self._files:
            self._files[key] = self._add(self._good[key])
        return self._files[key]

    def key(self, key: object) -> str | None:
        file = self.file(key)
        return file.storage_key if file else None


def _add_photo(product: Product, item: dict[str, Any], pictures: _Pictures) -> None:
    """Put the photo back on the product, and with it the one without its background."""
    photo, cutout = pictures.file(item.get("image_key")), pictures.file(item.get("cutout_key"))
    if photo is not None:
        product.photo = photo
        if cutout is not None:
            product.cutout = cutout


def _add_contents(
    session: Session, workspace_id: int, user_id: int, doc: dict[str, Any], pictures: _Pictures
) -> dict[str, int]:
    """Add the document's brands, products and ads to this workspace; only good pictures are kept."""
    brands, products = BrandRepository(session), ProductRepository(session)
    brand_name = _FreeNames(200, partial(brands.name_taken, workspace_id))
    product_names: dict[int, _FreeNames] = {}
    brand_map: dict[Any, int] = {}
    for item in [i for i in doc.get("brands", []) if isinstance(i, dict)]:
        name = _text(item.get("name"), 200)
        if not name:
            continue
        archived = bool(item.get("is_archived"))
        brand = Brand(
            workspace_id=workspace_id,
            name=name if archived else brand_name(name),
            primary_colors=_colors(item.get("primary_colors")),
            secondary_colors=_colors(item.get("secondary_colors")),
            fonts=_strings(item.get("fonts")),
            logo_file=pictures.file(item.get("logo_key")),
            tone_notes=_text(item.get("tone_notes"), 5000),
            **_brand_profile(item),
            is_archived=archived,
        )
        session.add(brand)
        session.flush()
        brand_map[item.get("id")] = brand.id

    product_map: dict[Any, int] = {}
    for item in [i for i in doc.get("products", []) if isinstance(i, dict)]:
        name = _text(item.get("name"), 300)
        if not name or item.get("brand_id") not in brand_map:
            continue
        brand_id, archived = brand_map[item["brand_id"]], bool(item.get("is_archived"))
        free_name = product_names.setdefault(
            brand_id, _FreeNames(300, partial(products.name_taken, workspace_id, brand_id))
        )
        product = Product(
            workspace_id=workspace_id,
            brand_id=brand_id,
            name=name if archived else free_name(name),
            description=_text(item.get("description"), 5000),
            **_prices(item),
            unit=_text(item.get("unit"), 50),
            specs=_specs(item.get("specs")),
            key_features=_strings(item.get("key_features")),
            is_archived=archived,
        )
        product.allow_claims(_strings(item.get("allowed_claims")), user_id)
        _add_photo(product, item, pictures)
        session.add(product)
        session.flush()
        product_map[item.get("id")] = product.id

    briefs = _add_briefs(session, workspace_id, doc, product_map)
    designs = _add_designs(session, workspace_id, user_id, doc, briefs)
    added_ads = 0
    for item in [i for i in doc.get("ads", []) if isinstance(i, dict)]:
        if item.get("product_id") not in product_map:
            continue
        scene = item.get("scene") if isinstance(item.get("scene"), dict) else None
        if scene is not None:
            scene = dict(scene)
            for name in SCENE_KEYS:
                value = scene.get(name)
                if isinstance(value, str) and pictures.key(value.removeprefix("ai:")) is None:
                    scene[name] = None
            if scene.get("product_id") in product_map:
                scene["product_id"] = product_map[scene["product_id"]]
            else:
                scene.pop("product_id", None)
        ad = Ad(workspace_id=workspace_id, product_id=product_map[item["product_id"]])
        session.add(ad)
        old_design = item.get("design_id")
        add_version(
            ad,
            user_id,
            VersionContent(scene, None, pictures.file(item.get("rendered_image_key")), None),
            design_id=designs.get(old_design) if isinstance(old_design, int) else None,
        )
        added_ads += 1
    return {"brands": len(brand_map), "products": len(product_map), "ads": added_ads}


def _day(value: object) -> date | None:
    """A day as the backup writes it. An offer that is over by now keeps its day, which the form would refuse."""
    with suppress(ValueError, TypeError):
        return date.fromisoformat(value) if isinstance(value, str) else None
    return None


def _add_briefs(
    session: Session, workspace_id: int, doc: dict[str, Any], product_map: dict[Any, int]
) -> dict[Any, Brief]:
    """Add the document's audiences and briefs that their forms would accept. An older backup has none.

    A brief whose audience did not come back is for the default buyers; one whose product did not is left out.

    Returns:
        The new briefs by their ids in the document.
    """
    audiences = AudienceRepository(session)
    free_name = _FreeNames(100, partial(audiences.name_taken, workspace_id))
    known: dict[Any, Audience] = {}
    for item in [i for i in doc.get("audiences") or [] if isinstance(i, dict)]:
        try:
            form = AudienceCreate.model_validate({name: item[name] for name in AUDIENCE_FIELDS if name in item})
        except ValidationError:
            continue
        audience = audiences.add(workspace_id, Audience(**form.model_dump(), is_archived=bool(item.get("is_archived"))))
        if not audience.is_archived:
            audience.name = free_name(form.name)
        session.flush()
        known[item.get("id")] = audience
    briefs: dict[Any, Brief] = {}
    for item in [i for i in doc.get("briefs") or [] if isinstance(i, dict)]:
        buyers = known.get(item.get("audience_id"))
        links = {
            "product_id": product_map.get(item.get("product_id")),
            "audience_id": buyers and buyers.id,
            "offer_ends_on": None,
        }
        try:
            wanted = BriefCreate.model_validate({name: item[name] for name in BRIEF_FIELDS if name in item} | links)
        except ValidationError:
            continue
        fields = with_defaults(wanted.model_dump(), buyers) | {"offer_ends_on": _day(item.get("offer_ends_on"))}
        brief = Brief(workspace_id=workspace_id, **fields, is_archived=bool(item.get("is_archived")))
        session.add(brief)
        if isinstance(old_id := item.get("id"), int):  # a backup from before designs has none
            briefs[old_id] = brief
    session.flush()
    return briefs


def _add_designs(
    session: Session, workspace_id: int, user_id: int, doc: dict[str, Any], briefs: dict[Any, Brief]
) -> dict[int, int]:
    """Add the document's designs whose brief came back; a damaged one is left out. An older backup has none.

    Returns:
        The new ids of the designs by their ids in the document.
    """
    designs = DesignSpecRepository(session)
    added: dict[int, int] = {}
    for item in [i for i in doc.get("design_specs") or [] if isinstance(i, dict)]:
        brief_id, source = item.get("brief_id"), item.get("source")
        if not isinstance(brief_id, int) or brief_id not in briefs or source not in list(CopySource):
            continue
        try:
            spec = DesignSpec.model_validate(item.get("spec"))
        except ValidationError:
            continue
        row = designs.add(workspace_id, design_row(briefs[brief_id].id, user_id, source, spec))
        session.flush()
        if isinstance(old_id := item.get("id"), int):  # a backup from before P5-15 has none
            added[old_id] = row.id
    return added


class AccountDataService:
    """Backup, restore and account deletion for one request.

    Args:
        units: Opens a unit of work (one transaction, events published after commit).
        storage: Where pictures are kept; may be remote, so it is only called between units of work.
    """

    def __init__(self, units: Callable[[], UnitOfWork], storage: Storage) -> None:
        """Keep the request's resources."""
        self._units = units
        self._storage = storage

    def backup(self, user_id: int) -> Picture:
        """Everything in the workspace, as a ZIP they can keep and restore later. The password is never in it."""
        with self._units() as uow:
            owned = AccountDataRepository(uow.session).owned_by(_account(uow, user_id), [scope(uow, user_id)])
            document, keys = backup_document(owned), file_keys(owned)
        data = _backup_zip(document, keys, self._storage)
        with self._units() as uow:
            uow.record(DomainEvent(events.BACKUP_DOWNLOADED, user_id, workspace_id=scope(uow, user_id)))
            uow.commit()
        return Picture(data, "application/zip", filename=f"adbanao-backup-{datetime.now(UTC):%Y-%m-%d}.zip")

    def restore(self, user_id: int, raw: bytes) -> dict[str, int]:
        """Add the brands, products and ads from a backup to the workspace. Nothing existing is changed or removed.

        A brand or product whose name is in use comes back as "Name (2)".
        Ads come back as drafts (they have to be checked again). Pictures missing from the ZIP are simply left out.

        Returns:
            How many brands, products and ads were added.

        Raises:
            BadRequestError: The file is not a backup this app can read.
            ConflictError: Somebody took one of the names while the backup was being added.
        """
        doc, files = _read_zip(raw)
        good = _without_forged_cutouts(_good_pictures(files, self._storage), doc, files)
        with self._units() as uow:
            try:
                workspace_id = scope(uow, user_id)
                pictures = _Pictures(good, partial(register, uow, workspace_id, user_id))
                counts = _add_contents(uow.session, workspace_id, user_id, doc, pictures)
            except IntegrityError as exc:
                raise ConflictError(NAME_TAKEN_MEANWHILE) from exc
            detail = f"{counts['brands']} brands, {counts['products']} products, {counts['ads']} ads"
            uow.record(DomainEvent(events.BACKUP_RESTORED, user_id, detail, workspace_id=workspace_id))
            uow.commit()
        return counts

    def delete(self, user_id: int, password: str) -> None:
        """Remove the person and every workspace they own. This cannot be undone.

        The activity log keeps its lines but loses the link to the person; one line, with no name or email, records
        that an account was deleted. Pictures go last, and only those no other account still uses.

        Raises:
            BadRequestError: The password is wrong.
            ConflictError: The person is the only active admin, or owns a workspace that others work in.
        """
        with self._units() as uow:
            user = _account(uow, user_id)
            if not verify_password(password, user.password_hash or DUMMY_HASH):
                raise BadRequestError("That password is not right.")
            if user.role == Role.ADMIN and UserRepository(uow.session).count_active_admins() <= 1:
                raise ConflictError("You are the only admin. Make someone else an admin before deleting this account.")
            workspaces = WorkspaceRepository(uow.session)
            owned_ids = workspaces.owned_ids(user_id)
            if workspaces.any_shared(owned_ids):
                raise ConflictError("Other people work in your workspace. Remove them before deleting this account.")
            accounts = AccountDataRepository(uow.session)
            keys = set(file_keys(accounts.owned_by(user, owned_ids)))
            keys.update(FileRepository(uow.session).keys_of(user_id, owned_ids))  # also what no ad shows any more
            accounts.erase(user, owned_ids)
            uow.record(DomainEvent(events.ACCOUNT_DELETED, None, "an account was deleted"))
            uow.commit()
        for key in sorted(keys):
            if not self._in_use(key):
                self._storage.delete(key)

    def _in_use(self, key: str) -> bool:
        """Asked again for each picture, right before it goes: someone may have uploaded the same one meanwhile."""
        with self._units() as uow:
            return AccountDataRepository(uow.session).picture_in_use(key)


def _account(uow: UnitOfWork, user_id: int) -> User:
    user = UserRepository(uow.session).get(user_id)
    if user is None:
        raise NotFoundError("User not found")
    return user
