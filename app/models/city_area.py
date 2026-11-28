"""Result of the City area check (CITY-002, doc 04 section 3.2)."""

from typing import Literal

from pydantic import BaseModel

# inside  : core Rancho Cordova ZIP
# maybe   : ZIP shared with Sacramento County or the City of Sacramento (request can be saved
#           with a note)
# outside : any other ZIP (no request; point the user to their own city or the County)
# no_zip  : no 5-digit ZIP found in the text
CityAreaStatus = Literal["inside", "maybe", "outside", "no_zip"]


class CityAreaCheck(BaseModel):
    status: CityAreaStatus
    zip_code: str | None = None
    message: str  # plain-English text from data/city/city_area.json

    @property
    def can_submit(self) -> bool:
        """True when a City request may be saved ("maybe" is saved with a note)."""
        return self.status in ("inside", "maybe")
