"""The designs planned for the briefs of a workspace (P5-10)."""

from app.db.models import DesignSpecRecord
from app.repositories.base import TenantRepository


class DesignSpecRepository(TenantRepository[DesignSpecRecord]):
    """A workspace's designs. They are only added; P5-15 reads them back."""
