"""SMUD-203: bill comparison math and privacy rules."""

import copy

import pytest

from app.models.smud_bill import BillComparisonInput, HousingType
from app.services.smud import bill_comparison


def make_input(**changes) -> BillComparisonInput:
    values = {
        "bill_amount": 145,
        "kwh_usage": 750,
        "zip_code": "95814",
        "home_size_sqft": 1800,
        "occupants": 4,
        "housing_type": "single_family",
    }
    values.update(changes)
    return BillComparisonInput(**values)


def test_demo_bill_has_all_three_benchmarks():
    result = bill_comparison.compare_bill(make_input())
    assert result.cost_per_kwh == pytest.approx(145 / 750, abs=1e-4)
    zip_bench = result.benchmark("zip")
    assert zip_bench.available and zip_bench.cohort_size == 312
    assert zip_bench.kwh_pct == pytest.approx(21.0)
    assert result.benchmark("similar_homes").avg_kwh == 680  # single_family_medium band
    assert result.benchmark("service_area").avg_kwh == 750
    assert "above" in zip_bench.summary
    assert "about the same" in result.benchmark("service_area").summary
    assert result.privacy_note.startswith("All benchmarks use aggregated")


def test_zip_without_data_says_too_small_but_keeps_other_comparisons():
    result = bill_comparison.compare_bill(make_input(zip_code="95811"))
    zip_bench = result.benchmark("zip")
    assert not zip_bench.available
    assert "ZIP group too small to share" in zip_bench.summary
    assert result.benchmark("similar_homes").available
    assert result.benchmark("service_area").available
    assert not any("ZIP 95811 average" in line for line in result.summary_lines)


def test_zip_with_small_cohort_is_hidden(monkeypatch):
    data = copy.deepcopy(bill_comparison.benchmarks_data())
    data["zip_averages"]["95814"]["cohort_size"] = 49
    monkeypatch.setattr(bill_comparison, "benchmarks_data", lambda: data)
    result = bill_comparison.compare_bill(make_input())
    assert not result.benchmark("zip").available


@pytest.mark.parametrize("zip_code", ["90210", "95677"])
def test_out_of_territory_zip_is_rejected(zip_code):
    with pytest.raises(bill_comparison.OutOfTerritoryError):
        bill_comparison.compare_bill(make_input(zip_code=zip_code))


def test_townhouse_uses_single_family_group_and_defaults():
    town = bill_comparison.compare_bill(make_input(housing_type="townhouse"))
    single = bill_comparison.compare_bill(make_input())
    assert town.benchmark("similar_homes") == single.benchmark("similar_homes")
    assert bill_comparison.housing_defaults(HousingType.TOWNHOUSE) == (
        bill_comparison.housing_defaults(HousingType.SINGLE_FAMILY)
    )


@pytest.mark.parametrize(
    ("housing", "sqft", "people", "expected_kwh"),
    [
        ("single_family", 1200, 2, 520),
        ("single_family", 3000, 5, 890),
        ("multifamily", 900, 2, 380),
        ("multifamily", 1500, 3, 480),
        ("condo", 1100, 2, 420),
        ("single_family", 1200, 8, 520),  # no exact band: size match wins
    ],
)
def test_similar_home_band(housing, sqft, people, expected_kwh):
    inputs = make_input(housing_type=housing, home_size_sqft=sqft, occupants=people)
    result = bill_comparison.compare_bill(inputs)
    assert result.benchmark("similar_homes").avg_kwh == expected_kwh


def test_pct_and_words():
    assert bill_comparison.pct_diff(110, 100) == 10.0
    assert bill_comparison.pct_diff(5, 0) == 0.0
    assert bill_comparison.describe_pct(10) == "10% above"
    assert bill_comparison.describe_pct(-25.4) == "25% below"
    assert bill_comparison.describe_pct(0.5) == "about the same as"


def test_input_model_rejects_bad_values():
    with pytest.raises(ValueError):
        make_input(kwh_usage=0)
    with pytest.raises(ValueError):
        make_input(zip_code="9581a")
    with pytest.raises(ValueError):
        make_input(housing_type="castle")
