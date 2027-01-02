"""The fixed lists the product is built from: ad sizes, colour templates, roles, languages, currencies and copy sources.

Each is a `StrEnum`, so a member equals its stored string (`Role.ADMIN == "admin"`): database rows, JSON and API
values keep their plain strings, and code names the member instead of repeating the string.
"""

from enum import StrEnum

VARIANTS = 3
"""How many ads are suggested for a brief."""


class AdSize(StrEnum):
    """Where the ad will be posted; each size has its own picture dimensions and layout (app/rendering/scene.py)."""

    FB = "fb"
    IG = "ig"
    STORY = "story"
    BANNER = "banner"


class Template(StrEnum):
    """The colour template of an ad (background, text and accent colours in app/rendering/scene.py)."""

    FOREST = "forest"
    CREAM = "cream"
    SUNRISE = "sunrise"
    MIDNIGHT = "midnight"
    SAGE = "sage"


class Role(StrEnum):
    """What an account may do: a seller (user) or an admin."""

    USER = "user"
    ADMIN = "admin"


class WorkspaceRole(StrEnum):
    """What a member may do in a workspace: owners and editors change its content, viewers only read it."""

    OWNER = "owner"
    EDITOR = "editor"
    VIEWER = "viewer"


class AccountStatus(StrEnum):
    """Whether an account may be used; an admin suspends and reactivates it."""

    ACTIVE = "active"
    SUSPENDED = "suspended"


class FactorKind(StrEnum):
    """What an admin proves besides the password."""

    WORD = "secret_word"


class Language(StrEnum):
    """The language of the interface and of an ad's words."""

    EN = "en"
    BN = "bn"


class Currency(StrEnum):
    """The currencies a price may be given in; BDT is the default for sellers in Bangladesh."""

    BDT = "BDT"
    USD = "USD"
    EUR = "EUR"
    GBP = "GBP"
    INR = "INR"


class ColorRole(StrEnum):
    """Which of a brand's two colour lists a colour belongs to."""

    PRIMARY = "primary"
    SECONDARY = "secondary"


class BrandTrait(StrEnum):
    """A word for a brand's character; the ad's words and look follow it (P5-06)."""

    FRIENDLY = "friendly"
    PREMIUM = "premium"
    PLAYFUL = "playful"
    TRUSTWORTHY = "trustworthy"
    TRADITIONAL = "traditional"
    MODERN = "modern"
    BOLD = "bold"
    CALM = "calm"


class TypePairId(StrEnum):
    """The pairs of fonts a brand can choose from; the playbook (app/ai/playbook) says what each one looks like."""

    CLEAR = "clear"
    WARM = "warm"
    STRONG = "strong"
    PUNCHY = "punchy"
    LIGHT = "light"
    SOFT = "soft"


class WordRule(StrEnum):
    """Whether a phrase must be in a brand's ads or must stay out of them (P5-10)."""

    ALWAYS = "always"
    NEVER = "never"


class LocationType(StrEnum):
    """Where the buyers of an ad live; the language and the delivery line follow it."""

    MAJOR_CITY = "major_city"
    OTHER_CITY = "other_city"
    TOWN = "town"
    RURAL = "rural"
    ABROAD = "abroad"


class ReadingLevel(StrEnum):
    """How much text, and which words, the buyers of an ad read with ease."""

    SIMPLE = "simple"
    EVERYDAY = "everyday"
    PROFESSIONAL = "professional"


class SpendingLevel(StrEnum):
    """What the buyers of an ad usually spend; a lower level makes the discount louder."""

    BUDGET = "budget"
    MID = "mid"
    PREMIUM = "premium"


class GenderFocus(StrEnum):
    """Whom an ad speaks to; it steers the pictures and the words, never what an ad says about people."""

    ANY = "any"
    WOMEN = "women"
    MEN = "men"


class GoalId(StrEnum):
    """What an ad can have to achieve; the playbook (app/ai/playbook) says what each one changes."""

    SELL_NOW = "sell_now"
    OFFER = "offer"
    LAUNCH = "launch"
    AWARENESS = "awareness"
    MESSAGES = "messages"
    RESTOCK = "restock"


class SegmentId(StrEnum):
    """The groups of buyers of the playbook, for a seller who has no audience of their own."""

    URBAN_GEN_Z = "urban_gen_z"
    YOUNG_PROFESSIONALS = "young_professionals"
    FAMILY_SHOPPERS = "family_shoppers"
    TOWN_AND_RURAL = "town_and_rural"
    PREMIUM_BUYERS = "premium_buyers"
    FESTIVE_SHOPPERS = "festive_shoppers"
    EXPAT_BANGLADESHIS = "expat_bangladeshis"


class OccasionId(StrEnum):
    """The festivals and seasons of the playbook."""

    EID = "eid"
    POHELA_BOISHAKH = "pohela_boishakh"
    VICTORY_DAY = "victory_day"
    WINTER = "winter"
    WEDDING = "wedding"
    BACK_TO_SCHOOL = "back_to_school"


class FileKind(StrEnum):
    """What a stored picture is for."""

    PRODUCT_PHOTO = "product_photo"
    LOGO = "logo"
    AVATAR = "avatar"
    AD_RENDER = "ad_render"
    BACKGROUND = "background"
    BACKGROUND_LIBRARY = "background_library"
    CUTOUT = "cutout"


class CopySource(StrEnum):
    """Who wrote an ad's words: the user, the built-in template, an AI provider, or a mix after edits."""

    YOU = "you"
    BASIC = "basic"
    MIXED = "mixed"
    GEMINI = "gemini"
    GROQ = "groq"
    OPENROUTER = "openrouter"
    CLOUDFLARE = "cloudflare"
    FAKE = "fake"


class BackgroundSource(StrEnum):
    """Where a background comes from. app.services.backgrounds takes the next one when there is none."""

    LIBRARY = "library"
    GENERATED = "generated"
    PROCEDURAL = "procedural"


class PostPlatform(StrEnum):
    """Where the text that goes with an ad is posted."""

    FACEBOOK = "facebook"
    WHATSAPP = "whatsapp"
    FACEBOOK_REELS = "fbreels"
    INSTAGRAM_REELS = "igreels"
    INSTAGRAM = "instagram"
