"""Adding a version to an ad: the only way its words, choices or picture change (ADR 0011)."""

from dataclasses import dataclass
from typing import Any

from app.db.conventions import utcnow
from app.db.models import Ad, AdPostText, AdRender, AdVersion, File
from app.domain.ads import post_texts, scene_copy_source, scene_size


@dataclass(frozen=True)
class VersionContent:
    """What a version holds."""

    scene: dict[str, Any] | None
    content_hash: str | None
    picture: File | None
    renderer_version: int | None


def add_version(
    ad: Ad,
    user_id: int,
    content: VersionContent,
    *,
    made_from: AdVersion | None = None,
    design_id: int | None = None,
) -> AdVersion:
    """Add the next version and make it the current one. It has no check and no approval yet, so the ad is a draft.

    The ad must be in its workspace already and, unless it is new, locked: two requests must not take one number.

    Args:
        ad: The ad to change.
        user_id: Who made the version.
        content: What the version holds.
        made_from: The version it was made from, when that is not the current one.
        design_id: The plan a new ad was made from; later versions take it from the one they were made from.
    """
    before = ad.current_version
    parent = made_from or before
    version = AdVersion(
        ad=ad,
        workspace_id=ad.workspace_id,
        version_no=before.version_no + 1 if before else 1,
        parent_version_id=parent.id if parent else None,
        design_spec_id=parent.design_spec_id if parent else design_id,
        scene=content.scene,
        content_hash=content.content_hash,
        renderer_version=content.renderer_version,
        copy_source=scene_copy_source(content.scene),
        created_by=user_id,
        posts=[AdPostText(platform=platform, body=body) for platform, body in post_texts(content.scene).items()],
    )
    if content.picture is not None:
        size = scene_size(content.scene)
        version.renders = [AdRender(workspace_id=ad.workspace_id, size=size, file=content.picture)]
    ad.current_version = version
    ad.updated_at = utcnow()  # the ad changed, although most of the change is in other tables
    return version
