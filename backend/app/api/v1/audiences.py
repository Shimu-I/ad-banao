"""Audience routes: create, list, read, change, archive and restore the groups of buyers a seller described.

HTTP only: each route calls one BriefService method (app/services/briefs.py). An audience of another workspace looks
exactly like a missing one (404).
"""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.v1.common import PathId, created_links
from app.api.v1.deps import Briefs, SignedIn, Verified
from app.db.models import User
from app.schemas.briefs import AudienceCreate, AudienceListQuery, AudiencePage, AudienceRead, AudienceUpdate

router = APIRouter(prefix="/audiences", tags=["audiences"])


@router.post(
    "",
    operation_id="create_audience",
    response_model=AudienceRead,
    status_code=201,
    responses=created_links("audience_id", "get_audience", "update_audience"),
)
def create_audience(payload: AudienceCreate, briefs: Briefs, user: User = Verified) -> AudienceRead:
    """Create an audience; only the name is needed."""
    return briefs.create_audience(user.id, payload)


@router.get("", operation_id="list_audiences", response_model=AudiencePage)
def list_audiences(query: Annotated[AudienceListQuery, Query()], briefs: Briefs, user: User = SignedIn) -> AudiencePage:
    """One page of the signed-in user's audiences, optionally including archived ones."""
    return briefs.list_audiences(user.id, query)


@router.get("/{audience_id}", operation_id="get_audience", response_model=AudienceRead)
def get_audience(audience_id: PathId, briefs: Briefs, user: User = SignedIn) -> AudienceRead:
    """Return one of the signed-in user's audiences."""
    return briefs.get_audience(user.id, audience_id)


@router.patch("/{audience_id}", operation_id="update_audience", response_model=AudienceRead)
def update_audience(
    audience_id: PathId, payload: AudienceUpdate, briefs: Briefs, user: User = SignedIn
) -> AudienceRead:
    """Change the fields of an audience that are sent."""
    return briefs.update_audience(user.id, audience_id, payload)


@router.post("/{audience_id}/archive", operation_id="archive_audience", response_model=AudienceRead)
def archive_audience(audience_id: PathId, briefs: Briefs, user: User = SignedIn) -> AudienceRead:
    """Archive an audience: hidden from lists, kept for the briefs that use it."""
    return briefs.archive_audience(user.id, audience_id)


@router.post("/{audience_id}/restore", operation_id="restore_audience", response_model=AudienceRead)
def restore_audience(audience_id: PathId, briefs: Briefs, user: User = SignedIn) -> AudienceRead:
    """Bring an archived audience back."""
    return briefs.restore_audience(user.id, audience_id)
