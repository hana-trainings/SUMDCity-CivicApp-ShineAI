"""Data shapes for the Recycling helper (RanchoGreen, doc 04 section 5).

A WasteItem is one entry of `items` in data/city/waste_guide.json.
"""

from pydantic import BaseModel, Field


class WasteItem(BaseModel):
    name: str  # e.g. "pizza box"
    aliases: list[str] = Field(default_factory=list)  # other words people use for it
    bin: str  # one of the five bin ids: recycling, organics, garbage, ewaste, hazardous
    tip: str = ""
    safety: bool = False  # True: show the safety note first (CITY-204)
    program: str | None = None  # id of a curbside program, e.g. "batteries"
    no_dropoff: bool = False  # True: no drop-off site takes it (fireworks, ammunition)
    inferred: str | None = None  # why the answer is inferred when the guide doesn't name it

    @property
    def words(self) -> list[str]:
        """The name plus every alias: all the phrases that point to this item."""
        return [self.name, *self.aliases]


UNSURE_BELOW = 0.6  # same rule as the vision helper (doc 04 section 3.2)


class BinGuess(BaseModel):
    """What the AI thinks: a bin id (validated against the five bins) and a short item name."""

    bin: str = "unknown"  # one of the five bin ids, or "unknown"
    item: str = ""  # a few plain words, e.g. "pizza box"; "" when the AI gave none
    confidence: float = 0.0
    failed: bool = False  # True when the AI could not be reached

    @property
    def unsure(self) -> bool:
        """True when the user should choose the bin instead of trusting the AI."""
        return self.failed or self.bin == "unknown" or self.confidence < UNSURE_BELOW
