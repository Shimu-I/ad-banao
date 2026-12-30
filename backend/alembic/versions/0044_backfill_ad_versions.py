"""Make version 1 of every ad from what the ad holds now (P3-07, ADR 0030).

Works in batches on ads that have no version yet, so it can run again. A picture is never opened.

Revision ID: 0044
Revises: 0043
"""

import logging
from collections.abc import Iterator, Sequence
from typing import Any

import sqlalchemy as sa

from alembic import op

revision = "0044"
down_revision = "0043"
branch_labels = None
depends_on = None

BATCH = 1000
COPY_SOURCES = {"you", "basic", "mixed", "gemini", "groq", "openrouter", "cloudflare", "fake"}
SIZES = {"fb", "ig", "story", "banner"}
PLATFORMS = ("facebook", "whatsapp", "fbreels", "igreels")

WITHOUT = """SELECT id, scene, rendered_image_path FROM ads
    WHERE id > :last AND current_version_id IS NULL ORDER BY id LIMIT :size"""
WITH = """SELECT id FROM ads WHERE id > :last AND current_version_id IS NOT NULL ORDER BY id LIMIT :size"""

# The scene is copied inside the database, so it stays exactly as it was. Before P3-07 only the owner of the brand
# could make or approve an ad.
VERSIONS = """INSERT INTO ad_versions
        (workspace_id, ad_id, version_no, scene, scene_schema_version, content_hash, copy_source, created_by,
        created_at)
    SELECT a.workspace_id, a.id, 1, a.scene, 1, a.content_hash, 'basic', b.user_id, a.created_at
    FROM ads a JOIN products p ON p.id = a.product_id JOIN brands b ON b.id = p.brand_id
    WHERE a.current_version_id IS NULL AND a.id BETWEEN :first AND :last"""
SOURCE = "UPDATE ad_versions SET copy_source = :source WHERE ad_id = :ad AND version_no = 1"
RENDER = """INSERT INTO ad_renders (ad_version_id, size, workspace_id, file_id)
    SELECT v.id, :size, v.workspace_id, f.id FROM ad_versions v
    JOIN files f ON f.workspace_id = v.workspace_id AND f.storage_key = :key
    WHERE v.ad_id = :ad AND v.version_no = 1"""
POST = """INSERT INTO ad_post_texts (ad_version_id, platform, body)
    SELECT id, :platform, :body FROM ad_versions WHERE ad_id = :ad AND version_no = 1"""
APPROVALS = """INSERT INTO ad_approvals (ad_version_id, approved_by, approved_at)
    SELECT v.id, v.created_by, coalesce(a.approved_at, a.updated_at) FROM ads a JOIN ad_versions v ON v.ad_id = a.id
    WHERE a.current_version_id IS NULL AND a.status = 'approved' AND a.approved_content_hash = a.content_hash
    AND a.id BETWEEN :first AND :last"""
REPORTS = """UPDATE verification_reports SET ad_version_id = (SELECT v.id FROM ad_versions v
        WHERE v.ad_id = verification_reports.ad_id AND v.version_no = 1
        AND v.content_hash = verification_reports.content_hash)
    WHERE ad_version_id IS NULL AND ad_id BETWEEN :first AND :last"""
CURRENT = """UPDATE ads SET current_version_id = (SELECT v.id FROM ad_versions v
        WHERE v.ad_id = ads.id AND v.version_no = 1)
    WHERE current_version_id IS NULL AND id BETWEEN :first AND :last"""

BACK = """UPDATE ads SET
        scene = (SELECT v.scene FROM ad_versions v WHERE v.id = ads.current_version_id),
        content_hash = (SELECT v.content_hash FROM ad_versions v WHERE v.id = ads.current_version_id),
        rendered_image_path = (SELECT min(f.storage_key) FROM files f JOIN ad_renders r ON r.file_id = f.id
            WHERE r.ad_version_id = ads.current_version_id)
    WHERE current_version_id IS NOT NULL AND id BETWEEN :first AND :last"""
BACK_APPROVED = """UPDATE ads SET approved_content_hash = content_hash,
        approved_at = (SELECT p.approved_at FROM ad_approvals p WHERE p.ad_version_id = ads.current_version_id)
    WHERE id BETWEEN :first AND :last
    AND EXISTS (SELECT 1 FROM ad_approvals p WHERE p.ad_version_id = ads.current_version_id)"""
# An ad that was not touched since the upgrade keeps the approval of older content it had: it never counted.
BACK_NOT_APPROVED = """UPDATE ads SET approved_content_hash = NULL, approved_at = NULL
    WHERE id BETWEEN :first AND :last AND current_version_id IS NOT NULL
    AND NOT EXISTS (SELECT 1 FROM ad_approvals p WHERE p.ad_version_id = ads.current_version_id)
    AND (approved_content_hash = content_hash
        OR EXISTS (SELECT 1 FROM ad_versions v WHERE v.id = ads.current_version_id AND v.version_no > 1))"""

log = logging.getLogger("alembic.runtime.migration")


def _updated_at_trigger(connection: sa.Connection, state: str) -> None:
    """Describing the same ad in another way is not a change of it, so updated_at must stay."""
    if connection.dialect.name == "postgresql":
        op.execute("SET CONSTRAINTS ALL IMMEDIATE")  # PostgreSQL alters no table that still has checks waiting
        op.execute(f"ALTER TABLE ads {state} TRIGGER trg_ads_set_updated_at")


def _batches(connection: sa.Connection, query: str) -> Iterator[Sequence[sa.Row[Any]]]:
    statement = sa.text(query)
    if query is WITHOUT:
        statement = statement.columns(scene=sa.JSON())
    last = 0
    while rows := connection.execute(statement, {"last": last, "size": BATCH}).all():
        yield rows
        last = rows[-1].id


def _scene(row: sa.Row[Any]) -> dict[str, Any]:
    return row.scene if isinstance(row.scene, dict) else {}


def _source(scene: dict[str, Any]) -> str:
    """A name we do not know (an AI that is no longer used) counts as a mix."""
    found = scene.get("copy_source", "basic")
    return found if isinstance(found, str) and found in COPY_SOURCES else "mixed"


def _size(scene: dict[str, Any]) -> str:
    found = scene.get("size")
    return found if isinstance(found, str) and found in SIZES else "fb"


def _posts(row: sa.Row[Any]) -> list[dict[str, Any]]:
    post = _scene(row).get("post")
    texts = post.get("texts") if isinstance(post, dict) else None
    if not isinstance(texts, dict):
        return []
    found = [(platform, texts.get(platform)) for platform in PLATFORMS]
    return [{"ad": row.id, "platform": name, "body": t} for name, t in found if isinstance(t, str) and t.strip()]


def _run(connection: sa.Connection, statement: str, values: list[dict[str, Any]]) -> None:
    if values:
        connection.execute(sa.text(statement), values)


def upgrade() -> None:
    """Fill the version tables, then the links to them."""
    connection = op.get_bind()
    _updated_at_trigger(connection, "DISABLE")
    for rows in _batches(connection, WITHOUT):
        limits = {"first": rows[0].id, "last": rows[-1].id}
        connection.execute(sa.text(VERSIONS), limits)
        sources = [{"ad": row.id, "source": _source(_scene(row))} for row in rows]
        _run(connection, SOURCE, [one for one in sources if one["source"] != "basic"])
        drawn = [row for row in rows if row.rendered_image_path]
        _run(
            connection,
            RENDER,
            [{"ad": row.id, "size": _size(_scene(row)), "key": row.rendered_image_path} for row in drawn],
        )
        _run(connection, POST, [post for row in rows for post in _posts(row)])
        for statement in (APPROVALS, REPORTS, CURRENT):
            connection.execute(sa.text(statement), limits)
        log.info("ad versions: ads %s to %s done", rows[0].id, rows[-1].id)
    _updated_at_trigger(connection, "ENABLE")


def downgrade() -> None:
    """Write the current versions into the old columns, then delete all versions; the history is lost.

    Without deleting them, an edit by the old code would be missed when this revision runs again.
    """
    connection = op.get_bind()
    _updated_at_trigger(connection, "DISABLE")
    for rows in _batches(connection, WITH):
        limits = {"first": rows[0].id, "last": rows[-1].id}
        for statement in (BACK, BACK_APPROVED, BACK_NOT_APPROVED):
            connection.execute(sa.text(statement), limits)
    op.execute("UPDATE verification_reports SET ad_version_id = NULL WHERE ad_version_id IS NOT NULL")
    op.execute("UPDATE ads SET current_version_id = NULL WHERE current_version_id IS NOT NULL")
    op.execute("DELETE FROM ad_approvals")
    op.execute("DELETE FROM ad_post_texts")
    op.execute("DELETE FROM ad_renders")
    op.execute("UPDATE ad_versions SET parent_version_id = NULL WHERE parent_version_id IS NOT NULL")
    op.execute("DELETE FROM ad_versions")
    _updated_at_trigger(connection, "ENABLE")
