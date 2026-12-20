"""Shapes returned and accepted by the admin routes. Never includes password hashes."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.types import UtcDateTime


class UserBrief(BaseModel):
    """A user's id, name and email, for lists."""

    id: int
    display_name: str
    email: str
    is_demo: bool


class Stat(BaseModel):
    """One dashboard number and its change against the previous period."""

    value: int
    previous: int
    change_pct: float | None  # None = nothing to compare to


class DayCount(BaseModel):
    """A count for one day."""

    date: str
    count: int


class TopUser(BaseModel):
    """A user with their activity count in the period."""

    user: UserBrief
    sign_ins: int
    actions: int


class Overview(BaseModel):
    """The admin dashboard for one period."""

    start: str
    end: str
    total_users: Stat
    new_signups: Stat
    active_users: Stat
    sign_ins: Stat
    ads_created: Stat
    signups_per_day: list[DayCount]
    active_per_day: list[DayCount]
    top_users: list[TopUser]


class AdminUserRow(BaseModel):
    """One row of the admin user list."""

    id: int
    display_name: str
    email: str
    business_name: str | None
    language: str
    role: str
    is_active: bool
    is_demo: bool
    created_at: UtcDateTime
    last_active: UtcDateTime | None
    sign_ins: int
    brands: int
    products: int


class UserPage(BaseModel):
    """One page of the admin user list."""

    items: list[AdminUserRow]
    total: int
    page: int
    per_page: int


class EventRead(BaseModel):
    """One activity log entry."""

    id: int
    created_at: UtcDateTime
    event_type: str
    detail: str | None
    user: UserBrief | None
    actor: UserBrief | None


class EventPage(BaseModel):
    """One page of the activity log."""

    items: list[EventRead]
    total: int
    page: int
    per_page: int


class AdminUserDetail(AdminUserRow):
    """One user's admin view: the list row plus counts and recent activity."""

    model_config = ConfigDict(from_attributes=True)

    phone: str | None
    open_sessions: int
    has_secret_word: bool
    recent_events: list[EventRead]


class AdminUserUpdate(BaseModel):
    """Only the fields that are sent change. Unknown fields are ignored."""

    role: Literal["user", "admin"] | None = None
    is_active: bool | None = None


class ContentBrand(BaseModel):
    """One brand of a user, as the admin sees it."""

    id: int
    name: str
    is_archived: bool
    has_logo: bool
    created_at: UtcDateTime


class ContentProduct(BaseModel):
    """One product of a user, with the brand it belongs to."""

    id: int
    name: str
    brand_name: str
    is_archived: bool
    has_photo: bool
    created_at: UtcDateTime


class ContentAd(BaseModel):
    """One ad of a user: its words, where it stands and when it changed."""

    id: int
    product_name: str
    headline: str | None
    language: str
    status: str
    approved: bool
    has_picture: bool
    created_at: UtcDateTime
    updated_at: UtcDateTime


class AdminUserContent(BaseModel):
    """Everything a user has made, newest first (up to 100 of each kind)."""

    brands: list[ContentBrand]
    products: list[ContentProduct]
    ads: list[ContentAd]
    brand_total: int
    product_total: int
    ad_total: int
