"""Shapes returned and accepted by the admin routes. Never includes password hashes."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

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
    ads: int
    suspended_at: UtcDateTime | None = None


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
    suspended_reason: str | None = None
    usage: list["UsageCount"] = []  # what they used the app for, all time, most used first
    recent_events: list[EventRead]


class AdminUserUpdate(BaseModel):
    """Only the fields that are sent change. Unknown fields are ignored."""

    role: Literal["user", "admin"] | None = None
    is_active: bool | None = None
    # The admin's note on why, kept with a suspension (shown only to admins). Ignored when reactivating.
    reason: str | None = Field(default=None, max_length=300)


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


class UsageCount(BaseModel):
    """How many times one kind of event happened."""

    event_type: str
    count: int


class HourCount(BaseModel):
    """Activity in one hour of the day (UTC, 0-23)."""

    hour: int
    count: int


class Creator(BaseModel):
    """A user and the ads they made in the period."""

    user: UserBrief
    ads: int


class ActivityLevels(BaseModel):
    """Every account sorted by what it did in the period."""

    power: int  # 10 or more actions
    regular: int  # 1 to 9 actions
    signed_in_only: int  # signed in but made nothing
    inactive: int  # did nothing at all


class Analytics(BaseModel):
    """Platform health: accounts, ad creation, engagement and usage patterns for one period."""

    start: str
    end: str
    total_users: int
    active_accounts: int
    suspended_accounts: int
    admins: int
    total_ads: int
    ads_in_period: int
    creators: int  # accounts that made at least one ad, ever
    users_without_ads: int
    avg_ads_per_creator: float
    dau: int  # active today
    wau: int  # active in the last 7 days
    mau: int  # active in the last 30 days
    new_active: int  # active in the period and joined in it
    returning_active: int  # active in the period, joined before it
    levels: ActivityLevels
    ads_per_day: list[DayCount]
    feature_use: list[UsageCount]
    by_hour: list[HourCount]
    top_creators: list[Creator]


AdminUserDetail.model_rebuild()  # it names UsageCount, defined below it
