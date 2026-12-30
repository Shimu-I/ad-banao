"""What a playbook file must contain. Each entry has an id; other entries, and stored designs, name it by that id.

All places and sizes are percentages of the picture, as in app.rendering.scene. Labels are for people and come in both
languages; the other texts are instructions for the AI and are in English.
"""

from collections import Counter
from collections.abc import Iterable
from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.domain.catalog import AdSize, BrandTrait, Language, LocationType, ReadingLevel, SpendingLevel
from app.rendering.fonts import FONTS

Id = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", max_length=40)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Colour = Annotated[str, StringConstraints(pattern=r"^#[0-9a-f]{6}$")]
Percent = Annotated[float, Field(ge=0, le=100)]
Swatches = Annotated[tuple[Colour, ...], Field(min_length=1, max_length=5)]
Ids = Annotated[tuple[Id, ...], Field(min_length=1)]


class Slot(StrEnum):
    """A piece of an ad that has a place in every layout."""

    PHOTO = "photo"
    LOGO = "logo"
    BADGE = "badge"
    HEADLINE = "headline"
    TAGLINE = "tagline"
    PRICE = "price"
    BUTTON = "button"
    CONTACT = "contact"


WHOLE = 100  # percent
PICTURE_SLOTS = frozenset({Slot.PHOTO, Slot.LOGO})
"""The slots without words. All others need a font size."""


class Decoration(StrEnum):
    """What is drawn around the pieces of an ad."""

    NONE = "none"
    FRAME = "frame"
    FESTIVAL_FRAME = "festival_frame"


class Align(StrEnum):
    """Where the lines of a layout's texts start."""

    LEFT = "left"
    CENTER = "center"


class _Part(BaseModel):
    """A part of the playbook: it cannot change, and a field nobody knows is a mistake."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class Words(_Part):
    """One text in both languages."""

    en: Text
    bn: Text


class Segment(_Part):
    """A group of buyers. It steers how an ad looks and speaks, never what the ad says about people.

    Attributes:
        id: Its name.
        label: Its name for people.
        age_min: The youngest buyers it means.
        age_max: The oldest buyers it means.
        locations: Where they live.
        spending: What they usually spend.
        interests: Words that point to this group.
        occasion_only: Whether it is only for ads with an occasion, such as Eid.
        reading_level: How much text they read with ease.
        languages: The languages for the words, the best one first.
        looks: The looks that fit, the best one first.
        archetypes: The arrangements that fit, the best one first.
        sizes: The ad sizes, the most useful one first.
        copy_style: How the words should sound.
    """

    id: Id
    label: Words
    age_min: Annotated[int, Field(ge=13, le=100)]
    age_max: Annotated[int, Field(ge=13, le=100)]
    locations: Annotated[tuple[LocationType, ...], Field(min_length=1)]
    spending: Annotated[tuple[SpendingLevel, ...], Field(min_length=1)]
    interests: tuple[Id, ...]
    occasion_only: bool
    reading_level: ReadingLevel
    languages: Annotated[tuple[Language, ...], Field(min_length=1)]
    looks: Ids
    archetypes: Ids
    sizes: Annotated[tuple[AdSize, ...], Field(min_length=1)]
    copy_style: Text

    @model_validator(mode="after")
    def _ages_in_order(self) -> Self:
        if self.age_min > self.age_max:
            raise ValueError(f"segment {self.id}: age_min is above age_max")
        return self


class Goal(_Part):
    """What an ad has to achieve.

    Attributes:
        id: Its name.
        label: Its name for people.
        hierarchy: The slots the ad uses, the most important one first. The others stay empty.
        optional: The slots of the hierarchy that go when there is no content for them or too much text.
        copy_frame: How the words make their point.
        cta: Texts for the button; the first one is the default.
    """

    id: Id
    label: Words
    hierarchy: Annotated[tuple[Slot, ...], Field(min_length=1)]
    optional: tuple[Slot, ...]
    copy_frame: Text
    cta: Annotated[tuple[Words, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def _optional_slots_are_shown(self) -> Self:
        if unused := set(self.optional) - set(self.hierarchy):
            raise ValueError(f"goal {self.id}: {_listed(unused)} is optional but not in the hierarchy")
        return self

    def required_texts(self) -> int:
        """How many pieces with words the ad has at least."""
        return len(set(self.hierarchy) - set(self.optional) - PICTURE_SLOTS)


class Box(_Part):
    """The place of one piece, in percent of the picture; the font size is in percent of its width."""

    x: Percent
    y: Percent
    w: Annotated[float, Field(gt=0, le=100)]
    h: Annotated[float, Field(gt=0, le=100)]
    font_size: Annotated[float, Field(ge=1, le=12)] | None = None


class SafeZone(_Part):
    """The edges that words and logo stay out of, because the platform covers or cuts them. In percent."""

    top: Percent
    right: Percent
    bottom: Percent
    left: Percent

    def holds(self, box: Box) -> bool:
        """Whether the box is completely inside."""
        inside_x = box.x >= self.left and box.x + box.w <= WHOLE - self.right
        return inside_x and box.y >= self.top and box.y + box.h <= WHOLE - self.bottom


class Archetype(_Part):
    """A tested arrangement of the pieces, with a layout for every ad size.

    Attributes:
        id: Its name.
        label: Its name for people.
        goals: The goals it suits.
        align: Where the lines of its texts start.
        decoration: What is drawn around the pieces.
        layouts: The place of every slot, for each ad size.
    """

    id: Id
    label: Words
    goals: Ids
    align: Align
    decoration: Decoration
    layouts: dict[AdSize, dict[Slot, Box]]

    @model_validator(mode="after")
    def _layouts_are_complete(self) -> Self:
        if missing := set(AdSize) - set(self.layouts):
            raise ValueError(f"archetype {self.id}: no layout for {_listed(missing)}")
        for size, layout in self.layouts.items():
            where = f"archetype {self.id}, {size}"
            if missing_slots := set(Slot) - set(layout):
                raise ValueError(f"{where}: no place for {_listed(missing_slots)}")
            for slot, box in layout.items():
                if box.x + box.w > WHOLE or box.y + box.h > WHOLE:
                    raise ValueError(f"{where}: {slot} leaves the picture")
                if (box.font_size is None) != (slot in PICTURE_SLOTS):
                    raise ValueError(f"{where}: {slot} needs a font size exactly when it has words")
        return self


class FontChoice(_Part):
    """The fonts of one kind of text, by their ids in app.rendering.fonts, and how bold it is."""

    latin: str
    bangla: str
    weight: int

    @model_validator(mode="after")
    def _fonts_exist(self) -> Self:
        for font_id, language in ((self.latin, Language.EN), (self.bangla, Language.BN)):
            font = FONTS.get(font_id)
            if font is None or language not in font.languages:
                raise ValueError(f"{font_id!r} is not a bundled font for {language}")
            if self.weight not in font.files:
                raise ValueError(f"{font_id!r} has no weight {self.weight}")
        return self


class TypePair(_Part):
    """Fonts for the headline and for all other text, with the brand traits they express."""

    id: Id
    label: Words
    headline: FontChoice
    body: FontChoice
    traits: Annotated[tuple[BrandTrait, ...], Field(min_length=1)]


class Look(_Part):
    """An overall style: colours for a brand that has none of its own, and the font pairs that fit."""

    id: Id
    label: Words
    swatches: Swatches
    type_pairs: Ids


class Occasion(_Part):
    """A festival or season with its colours, the most typical one first."""

    id: Id
    label: Words
    swatches: Swatches


class PaletteRules(_Part):
    """How colours are derived from swatches.

    Attributes:
        body_contrast: The lowest contrast of normal text with what is behind it (WCAG).
        large_contrast: The same for large text.
        occasion_share: How much of the accent colour comes from the occasion; the rest is the brand's.
    """

    body_contrast: Annotated[float, Field(ge=4.5, le=21)]
    large_contrast: Annotated[float, Field(ge=3, le=21)]
    occasion_share: Annotated[float, Field(ge=0, le=1)]


class ReadingRule(_Part):
    """How much text a reading level allows.

    Attributes:
        headline_words: The most words in the headline.
        tagline_words: The most words in the tagline.
        text_pieces: The most pieces with words on the ad, price and button included.
        style: Which words to use.
    """

    headline_words: Annotated[int, Field(gt=0)]
    tagline_words: Annotated[int, Field(gt=0)]
    text_pieces: Annotated[int, Field(gt=0)]
    style: Text


class BannedClaims(_Part):
    """Claims that may only be made when the seller's own facts contain them."""

    en: Annotated[tuple[Text, ...], Field(min_length=1)]
    bn: Annotated[tuple[Text, ...], Field(min_length=1)]


class CopyRules(_Part):
    """The limits for an ad's words."""

    max_characters: dict[Id, Annotated[int, Field(gt=0)]]
    banned_claims: BannedClaims
    reading_levels: dict[ReadingLevel, ReadingRule]

    @model_validator(mode="after")
    def _complete(self) -> Self:
        if missing := {"description", "headline", "tagline", "cta", "badge"} - set(self.max_characters):
            raise ValueError(f"copy_rules: no length for {_listed(missing)}")
        if missing_levels := set(ReadingLevel) - set(self.reading_levels):
            raise ValueError(f"copy_rules: no rule for {_listed(missing_levels)}")
        return self


class Defaults(_Part):
    """What is used when the seller says nothing."""

    segment: Id
    goal: Id


class Playbook(_Part):
    """One version of the whole playbook, with every reference between its entries checked."""

    version: Annotated[int, Field(ge=1)]
    defaults: Defaults
    segments: Annotated[tuple[Segment, ...], Field(min_length=1)]
    goals: Annotated[tuple[Goal, ...], Field(min_length=1)]
    looks: Annotated[tuple[Look, ...], Field(min_length=1)]
    occasions: Annotated[tuple[Occasion, ...], Field(min_length=1)]
    type_pairs: Annotated[tuple[TypePair, ...], Field(min_length=1)]
    palette_rules: PaletteRules
    copy_rules: CopyRules
    safe_zones: dict[AdSize, SafeZone]
    archetypes: Annotated[tuple[Archetype, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def _references_exist(self) -> Self:
        segments = _ids("segments", self.segments)
        goals = _ids("goals", self.goals)
        looks = _ids("looks", self.looks)
        _ids("occasions", self.occasions)
        type_pairs = _ids("type_pairs", self.type_pairs)
        archetypes = _ids("archetypes", self.archetypes)
        _known("defaults", [self.defaults.segment], segments)
        _known("defaults", [self.defaults.goal], goals)
        for segment in self.segments:
            _known(f"segment {segment.id}", segment.looks, looks)
            _known(f"segment {segment.id}", segment.archetypes, archetypes)
        for look in self.looks:
            _known(f"look {look.id}", look.type_pairs, type_pairs)
        for archetype in self.archetypes:
            _known(f"archetype {archetype.id}", archetype.goals, goals)
        return self

    @model_validator(mode="after")
    def _words_fit(self) -> Self:
        limit = self.copy_rules.max_characters["cta"]
        fewest = min(rule.text_pieces for rule in self.copy_rules.reading_levels.values())
        for goal in self.goals:
            for text in (text for words in goal.cta for text in (words.en, words.bn)):
                if len(text) > limit:
                    raise ValueError(f"goal {goal.id}: button text {text!r} has {len(text)} characters, not {limit}")
            if goal.required_texts() > fewest:
                raise ValueError(f"goal {goal.id}: needs {goal.required_texts()} texts, but a reader may get {fewest}")
        return self

    @model_validator(mode="after")
    def _words_stay_in_the_safe_zone(self) -> Self:
        if missing := set(AdSize) - set(self.safe_zones):
            raise ValueError(f"safe_zones: none for {_listed(missing)}")
        for archetype in self.archetypes:
            for size, layout in archetype.layouts.items():
                for slot, box in layout.items():
                    if slot != Slot.PHOTO and not self.safe_zones[size].holds(box):
                        raise ValueError(f"archetype {archetype.id}, {size}: {slot} is outside the safe zone")
        return self


def _listed(names: Iterable[str]) -> str:
    return ", ".join(sorted(names))


def _ids(where: str, entries: Iterable[Segment | Goal | Look | Occasion | TypePair | Archetype]) -> set[str]:
    """The ids of the entries; two entries with one id are a mistake."""
    count = Counter(entry.id for entry in entries)
    if repeated := [name for name, times in count.items() if times > 1]:
        raise ValueError(f"{where}: {_listed(repeated)} is there twice")
    return set(count)


def _known(where: str, names: Iterable[str], known: set[str]) -> None:
    if unknown := set(names) - known:
        raise ValueError(f"{where}: {_listed(unknown)} does not exist")
