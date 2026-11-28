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
