"""Bill comparison math (SMUD-203, source spec section 6.2).

Plain Python, no Streamlit: compare_bill() takes validated input and returns numbers
plus plain-language sentences. All benchmark numbers come from data/smud/benchmarks.json.
"""

from typing import Any

from app.models.smud_bill import (
    BenchmarkResult,
    BillComparisonInput,
    BillComparisonResult,
    HousingType,
)
from app.services import territory
from app.services.seed_data import load_json

# Differences smaller than this are reported as "about the same".
SAME_THRESHOLD_PCT = 1.0


class OutOfTerritoryError(ValueError):
    """The ZIP is not in SMUD's service area, so no comparison is made."""


def benchmarks_data() -> dict[str, Any]:
    return load_json("smud/benchmarks.json")


def housing_defaults(housing_type: HousingType) -> dict[str, int]:
    """Typical home size and occupants for a housing type, from the seed data."""
    defaults = benchmarks_data()["housing_defaults"]
    return dict(defaults.get(housing_type.value, defaults[HousingType.SINGLE_FAMILY.value]))


def pct_diff(yours: float, typical: float) -> float:
    """How far `yours` is from `typical`, in percent (positive = above)."""
    if typical == 0:
        return 0.0
    return round((yours - typical) / typical * 100, 1)


def describe_pct(pct: float) -> str:
    """'12% above', '5% below' or 'about the same as'."""
    if abs(pct) < SAME_THRESHOLD_PCT:
        return "about the same as"
    direction = "above" if pct > 0 else "below"
    return f"{abs(pct):.0f}% {direction}"


def _build(
    key: str, name: str, phrase: str, group: dict, inputs: BillComparisonInput
) -> BenchmarkResult:
    """One available benchmark. `phrase` reads well in a sentence, e.g. 'similar homes'."""
    kwh_pct = pct_diff(inputs.kwh_usage, group["avg_kwh"])
    return BenchmarkResult(
        key=key,
        name=name,
        avg_kwh=group["avg_kwh"],
        avg_bill=group["avg_bill"],
        kwh_pct=kwh_pct,
        bill_pct=pct_diff(inputs.bill_amount, group["avg_bill"]),
        summary=f"Your usage is {describe_pct(kwh_pct)} {phrase} "
        f"(typical: {group['avg_kwh']:,.0f} kWh).",
        cohort_size=group.get("cohort_size"),
    )


def zip_benchmark(inputs: BillComparisonInput, data: dict) -> BenchmarkResult:
    """ZIP average, shown ONLY if enough homes are in the group (NFR-PRIV-01)."""
    name = f"ZIP {inputs.zip_code} average"
    group = data["zip_averages"].get(inputs.zip_code)
    minimum = data.get("minimum_cohort_size", 50)
    if not group or group.get("cohort_size", 0) < minimum:
        return BenchmarkResult(
            key="zip",
            name=name,
            available=False,
            summary=f"ZIP group too small to share: we skip the ZIP {inputs.zip_code} "
            "comparison to protect privacy.",
        )
    return _build("zip", name, f"the ZIP {inputs.zip_code} average", group, inputs)


def find_similar_group(inputs: BillComparisonInput, data: dict) -> dict | None:
    """Pick the similar-homes band for this housing type, size and household.

    Townhouses use the single-family groups (benchmarks.json -> housing_type_benchmark_group).
    If no band fits both size and occupants, fall back to a size-only match, then the first.
    """
    prefix = data["housing_type_benchmark_group"].get(inputs.housing_type.value)
    if not prefix:
        return None
    groups = [g for k, g in data["similar_homes"].items() if k.startswith(prefix)]
    sqft, people = inputs.home_size_sqft, inputs.occupants

    def fits_size(group: dict) -> bool:
        return group["sqft_min"] <= sqft <= group["sqft_max"]

    for group in groups:
        if fits_size(group) and group["occupants_min"] <= people <= group["occupants_max"]:
            return group
    size_matches = [g for g in groups if fits_size(g)]
    if size_matches:
        return size_matches[0]
    return groups[0] if groups else None


def summary_lines(inputs: BillComparisonInput, benchmarks: list[BenchmarkResult]) -> list[str]:
    """Two or three short sentences for the results card."""
    cost = inputs.bill_amount / inputs.kwh_usage
    lines = [
        f"You paid ${inputs.bill_amount:,.2f} for {inputs.kwh_usage:,.0f} kWh, "
        f"about ${cost:.3f} per kWh."
    ]
    lines += [b.summary for b in benchmarks if b.available]
    return lines


def compare_bill(inputs: BillComparisonInput) -> BillComparisonResult:
    """Compare one bill with the ZIP, similar-homes and service-area benchmarks."""
    check = territory.check_zip(inputs.zip_code)
    if not check.in_territory:
        raise OutOfTerritoryError(check.message)

    data = benchmarks_data()
    benchmarks = [zip_benchmark(inputs, data)]
    similar = find_similar_group(inputs, data)
    if similar:
        benchmarks.append(
            _build("similar_homes", "Similar homes", "similar homes", similar, inputs)
        )
    benchmarks.append(
        _build(
            "service_area",
            "SMUD service area",
            "the SMUD service-area average",
            data["smud_service_area"],
            inputs,
        )
    )

    return BillComparisonResult(
        bill_amount=inputs.bill_amount,
        kwh_usage=inputs.kwh_usage,
        cost_per_kwh=round(inputs.bill_amount / inputs.kwh_usage, 4),
        zip_code=inputs.zip_code,
        housing_type=inputs.housing_type,
        benchmarks=benchmarks,
        summary_lines=summary_lines(inputs, benchmarks),
        privacy_note=data.get("privacy_note", ""),
        data_vintage=str(data.get("last_updated", "unknown")),
    )
