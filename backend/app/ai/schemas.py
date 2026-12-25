"""What the reply to each AI task must contain. Extra keys (such as a model's reasoning) are ignored."""

from typing import Annotated

from pydantic import BaseModel, StrictBool, StringConstraints

Words = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class CopyReply(BaseModel):
    """The four texts of an ad. Lengths and facts are checked by app.domain.generation, which may ask again."""

    description: Words
    headline: Words
    tagline: Words
    cta: Words


class PhotoVerdict(BaseModel):
    """What the photo check saw. Only true and false are accepted, so a vague answer is never a pass."""

    adult: StrictBool
    violent_or_disturbing: StrictBool
    hateful_symbols: StrictBool = False
