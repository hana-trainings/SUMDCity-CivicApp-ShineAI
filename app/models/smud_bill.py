"""Data shapes for SMUD Bill Comparison (SMUD-201 to 203, source spec section 9).

The service validates input with these models, so bad numbers from chat, a PDF or the
LLM are caught in Python before any math runs.
"""

from enum import StrEnum

from pydantic import BaseModel, Field, field_validator


class HousingType(StrEnum):
    SINGLE_FAMILY = "single_family"
    MULTIFAMILY = "multifamily"
    CONDO = "condo"
    TOWNHOUSE = "townhouse"


# Friendly words for chips and summaries (never show "single_family" to a customer).
HOUSING_LABELS: dict[HousingType, str] = {
    HousingType.SINGLE_FAMILY: "Single-family home",
    HousingType.MULTIFAMILY: "Apartment",
    HousingType.CONDO: "Condo",
    HousingType.TOWNHOUSE: "Townhouse",
}


class BillComparisonInput(BaseModel):
    bill_amount: float = Field(..., gt=0, le=10_000, description="Monthly bill in dollars")
    kwh_usage: float = Field(..., gt=0, le=20_000, description="Monthly kWh used")
    zip_code: str = Field(..., min_length=5, max_length=5)
    home_size_sqft: int = Field(..., gt=0, le=20_000)
    occupants: int = Field(..., ge=1, le=20)
    housing_type: HousingType

    @field_validator("zip_code")
    @classmethod
    def zip_is_digits(cls, value: str) -> str:
        if not value.isdigit():
            raise ValueError("ZIP code must be 5 digits")
        return value


class BenchmarkResult(BaseModel):
    """One comparison group: ZIP average, similar homes, or the whole service area."""

    key: str  # "zip", "similar_homes" or "service_area"
    name: str
    available: bool = True  # False when the group is too small to share (privacy)
    avg_kwh: float = 0
    avg_bill: float = 0
    kwh_pct: float = 0  # your kWh vs the group, in percent (+ = above)
    bill_pct: float = 0
    summary: str = ""
    cohort_size: int | None = None


class BillComparisonResult(BaseModel):
    bill_amount: float
    kwh_usage: float
    cost_per_kwh: float
    zip_code: str
    housing_type: HousingType
    benchmarks: list[BenchmarkResult]
    summary_lines: list[str]
    privacy_note: str
    data_vintage: str

    def benchmark(self, key: str) -> BenchmarkResult | None:
        """The benchmark with this key, or None."""
        return next((b for b in self.benchmarks if b.key == key), None)
