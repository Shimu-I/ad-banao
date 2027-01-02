"""CatalogueService: a workspace's brands and products (create, change, archive, restore, logo and photo uploads).

Built like AdService (ADR 0018): units of work on the request's session, and every call that leaves the process (the
photo screen, storage, the AI) runs between two short transactions, never inside one. Names are kept unique among a
workspace's active brands and a brand's active products by unique indexes. The code asks first, for a clear answer; when
two requests race, the index refuses the second and its `IntegrityError` becomes the same 409 Conflict.
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from typing import Any

from sqlalchemy.exc import IntegrityError

from app.ai.router import AiRouter
from app.core.config import Settings
from app.core.errors import ConflictError, NotFoundError, ValidationFailedError
from app.db.models import Brand, Product
from app.domain import events
from app.domain.catalog import FileKind
from app.domain.events import DomainEvent, Subject, SubjectType
from app.domain.generation import Provider, generate_copy
from app.domain.grounding import facts_from_product
from app.domain.images import (
    MIN_SIDE_LOGO,
    MIN_SIDE_PRODUCT,
    MIN_SIDE_PRODUCT_HARD,
    ImageInfo,
    ImageRejected,
    inspect_image,
)
from app.domain.logo_colors import logo_colors
from app.domain.normalize import price_pair_problem
from app.domain.pagination import cut_page
from app.domain.profile_checks import blocked_for, check_product, issue_fields
from app.domain.sentences import Said, say
from app.repositories import BrandRepository, ProductRepository
from app.schemas.profiles import (
    BrandCreate,
    BrandListQuery,
    BrandLogoResult,
    BrandPage,
    BrandRead,
    BrandUpdate,
    GeneratedCopyRead,
    GroundingIssueRead,
    ImageWarningRead,
    LogoColorsRead,
    ProductCreate,
    ProductImageResult,
    ProductListQuery,
    ProductPage,
    ProductRead,
    ProductUpdate,
    Readiness,
    ReadinessIssue,
)
from app.schemas.words import MessageWords
from app.services.files import StorageService, StoredImage, register, replaced
from app.services.text_checks import reject_bad_words
from app.services.uow import UnitOfWork
from app.services.uploads import NOT_CHECKED_MESSAGE, Picture, image_error, screen_photo, stored_picture
from app.services.workspaces import scope
from app.storage import Storage

BRAND_NAME_TAKEN = say("brand.name_taken")
NO_LOGO = say("brand.no_logo")
PRODUCT_NAME_TAKEN = say("product.name_taken")
BRAND_ARCHIVED = say("brand.archived")
PRODUCT_ARCHIVED = say("product.archived")


@dataclass(frozen=True)
class _Upload:
    """A checked picture, stored, with the warnings to show."""

    image: StoredImage
    info: ImageInfo
    warnings: list[ImageWarningRead]


class CatalogueService:
    """The brand and product use cases for one request.

    Args:
        units: Opens a unit of work (one transaction, events published after commit).
        storage: Where logos and product photos are kept.
        providers: The text AI providers, in the order they are tried; empty means basic text only.
        settings: The app's settings.
        ai_router: Checks photos within the day's budget; without it the keys in the settings are used.
    """

    def __init__(
        self,
        units: Callable[[], UnitOfWork],
        storage: Storage,
        providers: list[Provider],
        settings: Settings,
        ai_router: AiRouter | None = None,
    ) -> None:
        """Keep the request's resources."""
        self._units = units
        self._storage = storage
        self._providers = providers
        self._photo_checkers = ai_router or settings

    # --- brands --------------------------------------------------------------------------------------------------

    def create_brand(self, user_id: int, command: BrandCreate) -> BrandRead:
        """Create a brand in the workspace."""
        with self._units() as uow:
            brands = BrandRepository(uow.session)
            workspace_id = scope(uow, user_id)
            if brands.name_taken(workspace_id, command.name):
                raise ConflictError(BRAND_NAME_TAKEN)
            fields = command.model_dump()
            _check_brand_words(fields)
            _check_word_rules(command.words_always, command.words_never)
            brand = brands.add(workspace_id, Brand(**fields))
            return _commit_brand(uow, brand, user_id, events.BRAND_CREATED)

    def list_brands(self, user_id: int, query: BrandListQuery) -> BrandPage:
        """One page of the workspace's brands in creation order, archived ones only when asked."""
        with self._units() as uow:
            found = BrandRepository(uow.session).list_page(
                scope(uow, user_id),
                include_archived=query.include_archived,
                after=query.cursor,
                limit=query.limit + 1,
            )
            brands, next_cursor = cut_page(found, query.limit, lambda brand: brand.id)
            return BrandPage(items=[BrandRead.model_validate(brand) for brand in brands], next_cursor=next_cursor)

    def get_brand(self, user_id: int, brand_id: int) -> BrandRead:
        """One of the workspace's brands."""
        with self._units() as uow:
            return BrandRead.model_validate(_owned_brand(uow, scope(uow, user_id), brand_id))

    def update_brand(self, user_id: int, brand_id: int, command: BrandUpdate) -> BrandRead:
        """Change the fields of a brand that were sent."""
        with self._units() as uow:
            brand = _editable_brand(uow, scope(uow, user_id), brand_id, lock=True)
            changes = command.model_dump(exclude_unset=True)
            _check_brand_words(changes)
            _check_word_rules(
                changes.get("words_always", brand.words_always), changes.get("words_never", brand.words_never)
            )
            name = new_name(changes, brand.name)
            if name and BrandRepository(uow.session).name_taken(brand.workspace_id, name, exclude_id=brand.id):
                raise ConflictError(BRAND_NAME_TAKEN)
            for field, value in changes.items():
                setattr(brand, field, value)
            return _commit_brand(uow, brand, user_id, events.BRAND_UPDATED)

    def archive_brand(self, user_id: int, brand_id: int) -> BrandRead:
        """Archive a brand: hidden from lists, kept for the products and ads that point at it."""
        with self._units() as uow:
            brand = _owned_brand(uow, scope(uow, user_id), brand_id)
            brand.is_archived = True
            return _commit_brand(uow, brand, user_id, events.BRAND_ARCHIVED)

    def restore_brand(self, user_id: int, brand_id: int) -> BrandRead:
        """Bring an archived brand back, unless an active brand took its name meanwhile."""
        with self._units() as uow:
            brand = _owned_brand(uow, scope(uow, user_id), brand_id)
            brands = BrandRepository(uow.session)
            if brand.is_archived and brands.name_taken(brand.workspace_id, brand.name, exclude_id=brand.id):
                raise ConflictError(BRAND_NAME_TAKEN)
            brand.is_archived = False
            return _commit_brand(uow, brand, user_id, events.BRAND_RESTORED)

    def brand_logo(self, user_id: int, brand_id: int) -> Picture:
        """The brand's logo as stored."""
        with self._units() as uow:
            key = _owned_brand(uow, scope(uow, user_id), brand_id).logo_path
        return stored_picture(self._storage, key, NO_LOGO)

    def saved_logo_colors(self, user_id: int, brand_id: int) -> LogoColorsRead:
        """The colours of the brand's stored logo."""
        with self._units() as uow:
            key = _owned_brand(uow, scope(uow, user_id), brand_id).logo_path
        data = self._storage.get(key) if key else None
        if data is None:
            raise NotFoundError(NO_LOGO)
        return self.picture_colors(data)

    def picture_colors(self, data: bytes) -> LogoColorsRead:
        """The colours of a logo that is only being chosen; nothing is stored."""
        try:
            inspect_image(data, min_side=MIN_SIDE_LOGO, reject_below=MIN_SIDE_LOGO)
        except ImageRejected as exc:
            raise image_error(exc) from exc
        return LogoColorsRead(colors=[color.upper() for color in logo_colors(data)])

    def upload_logo(self, user_id: int, brand_id: int, data: bytes) -> BrandLogoResult:
        """Check a logo (size, kind, adult content), store it unchanged and put it on the brand."""
        with self._units() as uow:
            _editable_brand(uow, scope(uow, user_id), brand_id)
        upload = self._store_checked(data, FileKind.LOGO, min_side=MIN_SIDE_LOGO, reject_below=MIN_SIDE_LOGO)
        with self._units() as uow:
            brand = _editable_brand(uow, scope(uow, user_id), brand_id)
            old, brand.logo_file = brand.logo_file, register(uow, brand.workspace_id, user_id, upload.image)
            replaced(uow, old, brand.logo_file)
            return BrandLogoResult(
                brand=_commit_brand(uow, brand, user_id, events.BRAND_LOGO_UPLOADED), warnings=upload.warnings
            )

    # --- products ------------------------------------------------------------------------------------------------

    def create_product(self, user_id: int, command: ProductCreate) -> ProductRead:
        """Create a product under one of the workspace's active brands."""
        with self._units() as uow:
            brand = _editable_brand(uow, scope(uow, user_id), command.brand_id)
            if ProductRepository(uow.session).name_taken(brand.workspace_id, brand.id, command.name):
                raise ConflictError(PRODUCT_NAME_TAKEN)
            fields = command.model_dump()
            _check_product_words(fields)
            claims = fields.pop("allowed_claims")
            product = ProductRepository(uow.session).add(brand.workspace_id, Product(**fields))
            product.allow_claims(claims, user_id)
            return commit_product(uow, product, user_id, events.PRODUCT_CREATED)

    def list_products(self, user_id: int, query: ProductListQuery) -> ProductPage:
        """One page of the workspace's products in creation order, for one brand when brand_id is given."""
        with self._units() as uow:
            found = ProductRepository(uow.session).list_page(
                scope(uow, user_id),
                brand_id=query.brand_id,
                include_archived=query.include_archived,
                after=query.cursor,
                limit=query.limit + 1,
            )
            products, next_cursor = cut_page(found, query.limit, lambda product: product.id)
            return ProductPage(items=[ProductRead.model_validate(one) for one in products], next_cursor=next_cursor)

    def get_product(self, user_id: int, product_id: int) -> ProductRead:
        """One of the workspace's products."""
        with self._units() as uow:
            return ProductRead.model_validate(owned_product(uow, scope(uow, user_id), product_id))

    def update_product(self, user_id: int, product_id: int, command: ProductUpdate) -> ProductRead:
        """Change a product's facts; prices and units arrive normalised."""
        with self._units() as uow:
            product = editable_product(uow, scope(uow, user_id), product_id, lock=True)
            changes = command.model_dump(exclude_unset=True)
            _check_product_words(changes)
            name = new_name(changes, product.name)
            products, home = ProductRepository(uow.session), product.workspace_id
            if name and products.name_taken(home, product.brand_id, name, exclude_id=product.id):
                raise ConflictError(PRODUCT_NAME_TAKEN)
            problem = price_pair_problem(
                changes.get("price", product.price), changes.get("original_price", product.original_price)
            )
            if problem:
                raise ValidationFailedError(problem)
            if "allowed_claims" in changes:
                product.allow_claims(changes.pop("allowed_claims"), user_id)
            for field, value in changes.items():
                setattr(product, field, value)
            return commit_product(uow, product, user_id, events.PRODUCT_UPDATED)

    def archive_product(self, user_id: int, product_id: int) -> ProductRead:
        """Archive a product: hidden from lists, kept for the ads that point at it."""
        with self._units() as uow:
            product = owned_product(uow, scope(uow, user_id), product_id)
            product.is_archived = True
            return commit_product(uow, product, user_id, events.PRODUCT_ARCHIVED)

    def restore_product(self, user_id: int, product_id: int) -> ProductRead:
        """Bring an archived product back, once its brand is active and its name is still free."""
        with self._units() as uow:
            product = owned_product(uow, scope(uow, user_id), product_id)
            if product.is_archived:
                if product.brand.is_archived:
                    raise ConflictError(BRAND_ARCHIVED)
                products = ProductRepository(uow.session)
                if products.name_taken(product.workspace_id, product.brand_id, product.name, exclude_id=product.id):
                    raise ConflictError(PRODUCT_NAME_TAKEN)
            product.is_archived = False
            return commit_product(uow, product, user_id, events.PRODUCT_RESTORED)

    def product_photo(self, user_id: int, product_id: int, *, direct: bool = False) -> Picture:
        """The original photo exactly as it was uploaded; with direct its bytes, never a link to the bucket."""
        with self._units() as uow:
            key = owned_product(uow, scope(uow, user_id), product_id).image_path
        return stored_picture(self._storage, key, say("product.no_photo"), direct=direct)

    def upload_product_photo(self, user_id: int, product_id: int, data: bytes) -> ProductImageResult:
        """Check the photo, store the original bytes untouched and put them on the product.

        The bytes' hash is kept too: the integrity check compares against it, and another active product of the
        same brand with the same hash gets a "duplicate_image" warning.
        """
        with self._units() as uow:
            editable_product(uow, scope(uow, user_id), product_id)
        upload = self._store_checked(
            data, FileKind.PRODUCT_PHOTO, min_side=MIN_SIDE_PRODUCT, reject_below=MIN_SIDE_PRODUCT_HARD
        )
        with self._units() as uow:
            product = editable_product(uow, scope(uow, user_id), product_id)
            warnings = list(upload.warnings)
            duplicate = ProductRepository(uow.session).with_same_photo(
                product.workspace_id, product.brand_id, upload.info.sha256, exclude_id=product.id
            )
            if duplicate is not None:
                message = say("image.duplicate", id=duplicate.id, name=duplicate.name)
                warnings.insert(len(upload.info.warnings), _remark("duplicate_image", message))
            old, cutout = product.photo, product.cutout
            product.photo = register(uow, product.workspace_id, user_id, upload.image)
            replaced(uow, old, product.photo)
            replaced(uow, cutout, product.cutout)
            return ProductImageResult(
                product=commit_product(uow, product, user_id, events.PRODUCT_PHOTO_UPLOADED), warnings=warnings
            )

    def readiness(self, user_id: int, product_id: int) -> Readiness:
        """Which facts are missing before an ad can be made."""
        with self._units() as uow:
            product = owned_product(uow, scope(uow, user_id), product_id)
            issues = check_product(product, product.brand)
        return Readiness(
            can_generate=not blocked_for(issues, "generation"),
            can_render=not blocked_for(issues, "rendering"),
            issues=[ReadinessIssue(**issue_fields(issue)) for issue in issues],
        )

    def generate_copy(self, user_id: int, product_id: int, language: str) -> GeneratedCopyRead:
        """Write the description, headline, tagline and button text from the product's facts; nothing is saved.

        If AI writing is unavailable or invents facts, plain template text comes back labelled source "basic".
        """
        with self._units() as uow:
            product = owned_product(uow, scope(uow, user_id), product_id)
            issues = check_product(product, product.brand)
            if blocked_for(issues, "generation"):
                raise ValidationFailedError(
                    say("product.not_ready_for_text"),
                    details={"issues": [issue_fields(i) for i in issues if i.blocks == "generation"]},
                )
            facts, name = facts_from_product(product, product.brand), product.name
            home, subject = product.workspace_id, Subject(SubjectType.PRODUCT, product.public_id)
        copy = generate_copy(facts, self._providers, language)
        with self._units() as uow:
            detail = f"{name} ({copy.source})"
            uow.record(DomainEvent(events.COPY_GENERATED, user_id, detail, workspace_id=home, subject=subject))
            uow.commit()
        return GeneratedCopyRead(
            description=copy.description,
            headline=copy.headline,
            tagline=copy.tagline,
            cta=copy.cta,
            source=copy.source,
            language=copy.language,
            warnings=copy.warnings,
            issues=[GroundingIssueRead(**asdict(i), words=MessageWords.of(i.message)) for i in copy.issues],
        )

    # --- helpers -------------------------------------------------------------------------------------------------

    def _store_checked(self, data: bytes, kind: FileKind, *, min_side: int, reject_below: int = 0) -> _Upload:
        """Inspect, screen and store a picture; runs with no transaction open (the screen and storage are remote)."""
        try:
            info = inspect_image(data, min_side=min_side, reject_below=reject_below)
        except ImageRejected as exc:
            raise image_error(exc) from exc
        warnings = [_remark(w.code, w.message) for w in info.warnings]
        if screen_photo(self._photo_checkers, data) == "failed":
            warnings.append(_remark("photo_not_checked", NOT_CHECKED_MESSAGE))
        return _Upload(StorageService(self._storage).save(data, info, kind), info, warnings)


def _owned_brand(uow: UnitOfWork, workspace_id: int, brand_id: int, *, lock: bool = False) -> Brand:
    """Another workspace's brand looks exactly like a missing one (404), so ids reveal nothing."""
    brand = BrandRepository(uow.session).get(workspace_id, brand_id, lock=lock)
    if brand is None:
        raise NotFoundError(say("missing.brand"))
    return brand


def _editable_brand(uow: UnitOfWork, workspace_id: int, brand_id: int, *, lock: bool = False) -> Brand:
    brand = _owned_brand(uow, workspace_id, brand_id, lock=lock)
    if brand.is_archived:
        raise ConflictError(BRAND_ARCHIVED)
    return brand


def owned_product(uow: UnitOfWork, workspace_id: int, product_id: int, *, lock: bool = False) -> Product:
    """A product belongs to a workspace; from any other it is a 404."""
    product = ProductRepository(uow.session).get(workspace_id, product_id, lock=lock)
    if product is None:
        raise NotFoundError(say("missing.product"))
    return product


def editable_product(uow: UnitOfWork, workspace_id: int, product_id: int, *, lock: bool = False) -> Product:
    """The product, when it can still be changed and used; an archived one is a 409."""
    product = owned_product(uow, workspace_id, product_id, lock=lock)
    if product.is_archived:
        raise ConflictError(PRODUCT_ARCHIVED)
    return product


def new_name(changes: dict[str, Any], current: str) -> str | None:
    """The name the changes give, when it differs from the current one by more than letter case."""
    name: str | None = changes.get("name")
    return name if name and name.lower() != current.lower() else None


def _check_brand_words(fields: dict[str, Any]) -> None:
    """Refuse rude words, but not in `words_never`: a brand may forbid exactly those."""
    names = ("name", "tone_notes", "vision", "style_text", "page_name", "delivery_area", "words_always")
    reject_bad_words("brand details", *(fields.get(name) for name in names))


def _check_word_rules(always: list[str], never: list[str]) -> None:
    """No ad can keep both rules when one phrase is in both lists."""
    forbidden = {phrase.casefold() for phrase in never}
    for phrase in always:
        if phrase.casefold() in forbidden:
            raise ValidationFailedError(say("brand.word_in_both_lists", phrase=phrase))


def _check_product_words(fields: dict[str, Any]) -> None:
    specs = fields.get("specs") or {}
    reject_bad_words(
        "product details",
        fields.get("name"),
        fields.get("description"),
        fields.get("unit"),
        fields.get("key_features") or [],
        fields.get("allowed_claims") or [],
        [str(v) for v in specs.values()],
        list(specs.keys()),
    )


@contextmanager
def unique_name(taken: Said) -> Iterator[None]:
    """A duplicate the database itself refuses is the same Conflict the code check raises.

    The name is the only value a person chooses that must be unique. Any other broken rule is a bug and stays an error.

    Args:
        taken: What to tell the person.
    """
    try:
        yield
    except IntegrityError as exc:
        if "unique constraint" not in str(exc.orig).lower():
            raise
        raise ConflictError(taken) from exc


def _commit_brand(uow: UnitOfWork, brand: Brand, user_id: int, event: str) -> BrandRead:
    """Save the brand with the event that says what was done to it."""
    with unique_name(BRAND_NAME_TAKEN):
        uow.session.flush()  # a new brand gets its public id here
        subject = Subject(SubjectType.BRAND, brand.public_id)
        uow.record(DomainEvent(event, user_id, brand.name, workspace_id=brand.workspace_id, subject=subject))
        uow.commit()
    uow.session.refresh(brand)  # the id and timestamps the database set
    return BrandRead.model_validate(brand)


def commit_product(uow: UnitOfWork, product: Product, user_id: int, event: str) -> ProductRead:
    """Save the product with the event that says what was done to it."""
    with unique_name(PRODUCT_NAME_TAKEN):
        uow.session.flush()  # a new product gets its public id here
        subject = Subject(SubjectType.PRODUCT, product.public_id)
        uow.record(DomainEvent(event, user_id, product.name, workspace_id=product.workspace_id, subject=subject))
        uow.commit()
    uow.session.refresh(product)
    return ProductRead.model_validate(product)


def _remark(code: str, message: Said) -> ImageWarningRead:
    return ImageWarningRead(code=code, message=message, words=MessageWords.of(message))
