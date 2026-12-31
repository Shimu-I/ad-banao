"""The render spec as the API returns it: everything a client must know to place handles on an ad."""

from pydantic import BaseModel

from app.domain.catalog import AdSize, Language


class SizeSpec(BaseModel):
    """One picture size, in pixels."""

    key: AdSize
    label: str
    width: int
    height: int


class SlotSpec(BaseModel):
    """Where a piece starts, in percent of the picture; the names are those of a saved layout."""

    x: float
    y: float
    w: float | None = None  # none: as wide as its words
    h: float | None = None  # the photo only; a text is as high as its lines
    fs: float | None = None  # text size (for the logo: a factor of its height), percent of the picture's width


class SlotsSpec(BaseModel):
    """The pieces of an ad and where they start."""

    photo: SlotSpec
    logo: SlotSpec
    headline: SlotSpec
    tagline: SlotSpec
    price: SlotSpec
    button: SlotSpec


class ArchetypeSpec(BaseModel):
    """One way to arrange the pieces, with its slots for every size."""

    key: str
    label: str
    layouts: dict[AdSize, SlotsSpec]


class ArrangementSpec(BaseModel):
    """One arrangement of the playbook, for ads that have a design. Only its slots that a design names are drawn."""

    key: str
    playbook_version: int
    centred: bool  # the lines of its texts are centred in their boxes
    layouts: dict[AdSize, dict[str, SlotSpec]]  # by the names of a saved layout


class TemplateSpec(BaseModel):
    """One colour set, as #rrggbb. The accent is behind the price and the button, whose words use the background."""

    key: str
    label: str
    background: str
    text: str
    accent: str


class BackgroundSpec(BaseModel):
    """One picture that can go behind an ad."""

    key: str
    label: str
    image_url: str  # a small copy, for choosing


class FontSpec(BaseModel):
    """One font the renderer has. Letters of a language no font lists come out as empty boxes."""

    family: str
    languages: list[Language]


class LimitsSpec(BaseModel):
    """Where the renderer stops a user's numbers, in percent of the picture unless said otherwise."""

    max_position: float
    min_text_width: float
    min_photo_size: float
    min_font_size: float
    max_font_size: float
    max_zoom: float  # a factor
    max_extras: int  # texts the user adds
    max_extra_text: int  # characters
    preview_max_side: int  # pixels


class RenderSpec(BaseModel):
    """What the renderer can draw and where it puts things. The first of each list is the default."""

    version: str  # changes whenever anything below does
    renderer_version: int
    sizes: list[SizeSpec]
    archetypes: list[ArchetypeSpec]  # for ads without a design
    arrangements: list[ArrangementSpec]
    templates: list[TemplateSpec]
    backgrounds: list[BackgroundSpec]
    fonts: list[FontSpec]
    limits: LimitsSpec
