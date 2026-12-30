"""Brief routes: what an ad for a product should do and for whom, and a draft of it from free words.

HTTP only: each route calls one BriefService method (app/services/briefs.py). A brief of another workspace looks
exactly like a missing one (404).
"""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.v1.common import PathId, created_links
from app.api.v1.deps import Briefs, SignedIn, Verified
from app.api.v1.limits import by_user, limit
from app.db.models import User
from app.domain.rate_limits import AI
from app.schemas.briefs import (
    BriefCreate,
    BriefDraftRead,
    BriefDraftRequest,
    BriefListQuery,
    BriefPage,
    BriefRead,
    BriefUpdate,
)

router = APIRouter(prefix="/briefs", tags=["briefs"])


@router.post(
    "",
    operation_id="create_brief",
    response_model=BriefRead,
    status_code=201,
    responses=created_links("brief_id", "get_brief", "update_brief"),
)
def create_brief(payload: BriefCreate, briefs: Briefs, user: User = Verified) -> BriefRead:
    """Create a brief for a product with a photo and a price; what is left out gets a default."""
    return briefs.create_brief(user.id, payload)


@router.get("", operation_id="list_briefs", response_model=BriefPage)
def list_briefs(query: Annotated[BriefListQuery, Query()], briefs: Briefs, user: User = SignedIn) -> BriefPage:
    """One page of the signed-in user's briefs, optionally for one product or including archived ones."""
    return briefs.list_briefs(user.id, query)


@router.post("/draft", operation_id="draft_brief", response_model=BriefDraftRead, dependencies=[limit(AI, by_user)])
def draft_brief(payload: BriefDraftRequest, briefs: Briefs, user: User = Verified) -> BriefDraftRead:
    """Fill in the form of a brief from the seller's own words; nothing is stored."""
    return briefs.draft_brief(user.id, payload)


@router.get("/{brief_id}", operation_id="get_brief", response_model=BriefRead)
def get_brief(brief_id: PathId, briefs: Briefs, user: User = SignedIn) -> BriefRead:
    """Return one of the signed-in user's briefs."""
    return briefs.get_brief(user.id, brief_id)


@router.patch("/{brief_id}", operation_id="update_brief", response_model=BriefRead)
def update_brief(brief_id: PathId, payload: BriefUpdate, briefs: Briefs, user: User = SignedIn) -> BriefRead:
    """Change the fields of a brief that are sent."""
    return briefs.update_brief(user.id, brief_id, payload)


@router.post("/{brief_id}/archive", operation_id="archive_brief", response_model=BriefRead)
def archive_brief(brief_id: PathId, briefs: Briefs, user: User = SignedIn) -> BriefRead:
    """Archive a brief: hidden from lists, nothing is lost."""
    return briefs.archive_brief(user.id, brief_id)


@router.post("/{brief_id}/restore", operation_id="restore_brief", response_model=BriefRead)
def restore_brief(brief_id: PathId, briefs: Briefs, user: User = SignedIn) -> BriefRead:
    """Bring an archived brief back."""
    return briefs.restore_brief(user.id, brief_id)
