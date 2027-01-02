"""The saved ad scene: building it, changing it, and the hash an approval is tied to.

An ad is saved as a *scene*: a small JSON dictionary with everything needed to draw it again (the words, the size,
the colour set, the chosen background, the price as it was when the ad was made, and the key of the user's photo).
The rendered PNG is stored next to it. Editing an ad changes the scene and draws it again, so the original photo is
never touched and nothing depends on a flattened image. Drawing a scene is app/rendering/drawing.py.
"""

import hashlib
import json
from typing import Any

from app.domain.catalog import AdSize, CopySource, PostPlatform
from app.domain.money import format_price
from app.domain.records import BlobStore, BrandRecord, ProductRecord
from app.domain.sentences import SaidError, say

SCENE_VERSION = 1
TEXT_FIELDS = ("headline", "tagline", "cta", "description")


class SceneError(SaidError):
    """The scene cannot be drawn (for example, the photo is gone). The message is safe to show."""


def build_scene(
    product: ProductRecord,
    brand: BrandRecord,
    *,
    size: str,
    template: str,
    background: str | None,
    language: str,
    texts: dict[str, str],
    copy_source: str,
    cutout: bool = False,
) -> dict[str, Any]:
    """Everything needed to draw the ad.

    With cutout the product is shown without its background, when the seller has such a picture of it.

    Prices are written as text now, so a later price change does not rewrite an old ad. They have the digits of the
    ad's language.

    Raises:
        SceneError: The product has no price (the readiness check blocks this before an ad is made).
    """
    if product.price is None:
        raise SceneError(say("ad.no_price"))
    scene = {
        "version": SCENE_VERSION,
        "product_id": product.id,
        "size": size,
        "template": template,
        "background": background,
        "language": language,
        "headline": texts["headline"],
        "tagline": texts["tagline"],
        "cta": texts["cta"],
        "description": texts["description"],
        "copy_source": copy_source,
        "price": format_price(product.price, product.currency, language),
        "original_price": format_price(product.original_price, product.currency, language)
        if product.original_price
        else "",
        "unit": product.unit or "",
        "brand_name": brand.name,
        "photo_key": product.image_path,
        "logo_key": brand.logo_path,
    }
    return with_cutout(scene, cutout_of(product) if cutout else None)


def cutout_of(product: ProductRecord) -> str | None:
    """Storage key of the product's photo without its background, if there is one."""
    return getattr(product, "cutout_path", None)


def with_cutout(scene: dict[str, Any], key: str | None) -> dict[str, Any]:
    """The scene showing this cutout of its photo, or with None the photo itself. The photo stays named either way."""
    rest = {name: value for name, value in scene.items() if name != "cutout_key"}
    return {**rest, "cutout_key": key} if key else rest


def contact_line(brand: BrandRecord) -> str:
    """The WhatsApp number of the brand, or else the name of its page."""
    if number := getattr(brand, "whatsapp", None):
        return f"WhatsApp {number}"
    return getattr(brand, "page_name", None) or ""


def with_texts(scene: dict[str, Any], texts: dict[str, str], copy_source: str) -> dict[str, Any]:
    """The scene with its four texts and their source replaced (texts must name every field in TEXT_FIELDS)."""
    return {**scene, **{name: texts[name] for name in TEXT_FIELDS}, "copy_source": copy_source}


def edited_scene(scene: dict[str, Any], changes: dict[str, Any], *, logo_key: str | None) -> dict[str, Any]:
    """The scene after a user's edit.

    Args:
        scene: The saved scene.
        changes: The fields the user sent. A "layout" key replaces the saved layout, and None removes it.
        logo_key: The brand's logo now, so a logo added since the ad was made shows up on the next draw.
    """
    edited = {**scene, **{name: value for name, value in changes.items() if name != "layout"}, "logo_key": logo_key}
    if "layout" in changes:
        edited.pop("layout", None)
        if changes["layout"] is not None:
            edited["layout"] = changes["layout"]
    elif "size" in changes and changes["size"] != scene.get("size"):
        edited.pop("layout", None)  # positions are percentages of one size; another size starts from its own default
    if any(name in changes and changes[name] != scene.get(name) for name in TEXT_FIELDS):
        edited["copy_source"] = CopySource.YOU  # the words are no longer purely AI or basic text
    return edited


def rewritten_scene(scene: dict[str, Any], field: str, text: str, source: str) -> dict[str, Any]:
    """The scene with one text replaced by an AI's rewrite.

    The label stays the AI's only if the whole ad was already written by this AI; otherwise it becomes a mix.
    """
    before = scene.get("copy_source", CopySource.BASIC)
    return {**scene, field: text, "copy_source": source if before == source else CopySource.MIXED}


def scene_text(scene: dict[str, Any] | None, name: str) -> str | None:
    """One text of a scene; None when it is missing. A scene from a backup may hold anything there."""
    found = (scene or {}).get(name)
    return found if isinstance(found, str) else None


def scene_size(scene: dict[str, Any] | None) -> AdSize:
    """The size the scene is drawn in; a scene from a backup may name none that we know."""
    found = (scene or {}).get("size")
    return next((size for size in AdSize if size == found), AdSize.FB)


def scene_copy_source(scene: dict[str, Any] | None) -> CopySource:
    """Who wrote the words, as one of the values we store; a name we do not know counts as a mix."""
    found = (scene or {}).get("copy_source", CopySource.BASIC)
    return next((source for source in CopySource if source == found), CopySource.MIXED)


def post_texts(scene: dict[str, Any] | None) -> dict[PostPlatform, str]:
    """The texts to post with the ad, for the platforms we know, without the blank ones."""
    post = (scene or {}).get("post")
    texts = post.get("texts") if isinstance(post, dict) else None
    if not isinstance(texts, dict):
        return {}
    found = {platform: texts.get(platform.value) for platform in PostPlatform}
    return {platform: text for platform, text in found.items() if isinstance(text, str) and text.strip()}


def content_hash(scene: dict[str, Any], png: bytes) -> str:
    """Changes whenever the words, the choices or the picture change. An approval is tied to this value."""
    digest = hashlib.sha256()
    digest.update(json.dumps(scene, sort_keys=True, ensure_ascii=False).encode())
    digest.update(hashlib.sha256(png).digest())
    return digest.hexdigest()


def store_png(storage: BlobStore, png: bytes) -> str:
    """Keep the picture under a key made from its own hash, and return the key. A damaged file there is replaced."""
    key = f"ads/{hashlib.sha256(png).hexdigest()}.png"
    if storage.get(key) != png:
        storage.put(key, png, "image/png")
    return key
