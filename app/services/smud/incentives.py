"""Match SMUD incentive programs from the catalog (SMUD-401, source spec section 6.4).

Rule-based scoring over data/smud/incentives.json, so it works WITHOUT OpenAI.
Every result is preliminary: SMUD decides eligibility and amounts, never this app.

Score (higher is a better fit; a program needs MIN_SCORE to be shown):
- category must fit the applicant (business -> commercial, everyone else -> residential)
- territory  +30 (a program that needs SMUD territory is dropped when the customer is outside)
- applicant  +25 (dropped when the applicant type is not allowed)
- equipment  +30 for the project itself, +22 for a related program (EV car -> charger)
- fuel       +10 when it fits, -20 when it may not, 0 when we don't know the fuel
- income     +15 when the customer said they qualify; +5 "may apply" for programs that
             allow it; otherwise income-only programs are dropped
"""

from typing import Any

from app.models.smud_incentives import (
    ApplicantType,
    EquipmentType,
    FuelType,
    IncentiveMatch,
    IncentiveQuery,
)
from app.services.seed_data import load_json

MIN_SCORE = 40

DISCLAIMER = (
    "Preliminary eligibility only. SMUD makes the final decision on eligibility and amounts."
)
PURCHASE_WARNING = (
    "Check the program rules on the official page before you buy or install anything; "
    "some programs need approval first."
)

# Buying an EV usually means installing a charger too, and the other way round (AC3).
RELATED_EQUIPMENT: dict[EquipmentType, list[EquipmentType]] = {
    EquipmentType.EV_VEHICLE: [EquipmentType.EV_CHARGER],
    EquipmentType.EV_CHARGER: [EquipmentType.EV_VEHICLE],
}

# "electric" without more detail could be either kind of electric system in the catalog.
ELECTRIC_FUELS = {FuelType.ELECTRIC_OLD.value, FuelType.ELECTRIC_STANDARD.value}


def programs() -> list[dict[str, Any]]:
    return load_json("smud/incentives.json")["programs"]


def fuel_matters(equipment: str) -> bool:
    """True when some program for this equipment only accepts certain fuels (ask about it)."""
    return any(
        equipment in p.get("equipment_types", []) and "any" not in p.get("fuel_types", ["any"])
        for p in programs()
    )


def income_programs_exist(equipment: str) -> bool:
    """True when an income-qualified program covers this equipment (offer the income chip)."""
    return any(
        equipment in p.get("equipment_types", []) and p.get("income_qualified")
        for p in programs()
    )


def _fuel_fits(query_fuel: FuelType, program_fuels: list[str]) -> bool | None:
    """True / False when we can tell, None when the customer's fuel is unknown."""
    if "any" in program_fuels:
        return True
    if query_fuel == FuelType.ANY:
        return None
    if query_fuel == FuelType.ELECTRIC:
        return bool(ELECTRIC_FUELS & set(program_fuels))
    return query_fuel.value in program_fuels


def _score_program(
    program: dict[str, Any], query: IncentiveQuery, equipment: EquipmentType, is_primary: bool
) -> tuple[float, list[str]]:
    """Score one program for one equipment type. 0 means "not a fit"."""
    if equipment.value not in program.get("equipment_types", []):
        return 0, []
    score = 0.0
    reasons: list[str] = []

    if program.get("requires_smud_territory"):
        if not query.in_smud_territory:
            return 0, []
        score += 30
        reasons.append("For customers in SMUD's service area")

    applicant = query.applicant_type.value
    if applicant not in program.get("applicant_types", []):
        return 0, []
    score += 25
    reasons.append(f"Open to {applicant}s")

    if is_primary:
        score += 30
        reasons.append("Matches your project")
    else:
        score += 22
        reasons.append("Related to your project")

    fuel_fit = _fuel_fits(query.current_fuel, program.get("fuel_types", ["any"]))
    if fuel_fit is True:
        score += 10
    elif fuel_fit is False:
        score -= 20
        reasons.append("Your current fuel may not qualify; check the official page")
    else:
        reasons.append("Depends on what your current system runs on")

    if program.get("income_qualified"):
        if query.income_qualified:
            score += 15
            reasons.append("Income-qualified program (you said you may qualify)")
        elif program.get("conditional_without_income"):
            score += 5
            reasons.append("May apply if you meet income limits")
        else:
            return 0, []

    if query.already_purchased:
        score -= 15
        reasons.append("You already bought it; some programs need approval before purchase")

    return max(score, 0), reasons


def _to_match(program: dict[str, Any], score: float, reasons: list[str]) -> IncentiveMatch:
    return IncentiveMatch(
        program_id=program["id"],
        name=program["name"],
        match_score=score,
        incentive_min=program.get("incentive_min", 0),
        incentive_max=program.get("incentive_max", 0),
        eligibility=program.get("eligibility", ""),
        required_documents=program.get("required_documents", []),
        contractor_required=program.get("contractor_required", False),
        application_steps=program.get("application_steps", []),
        deadline=program.get("deadline", ""),
        official_url=program["official_url"],
        match_reasons=reasons,
    )


def find_incentives(query: IncentiveQuery) -> list[IncentiveMatch]:
    """Programs that may fit, best match first. Empty when nothing fits (or out of territory)."""
    category = "commercial" if query.applicant_type == ApplicantType.BUSINESS else "residential"
    to_check = [(query.equipment_type, True)]
    to_check += [(e, False) for e in RELATED_EQUIPMENT.get(query.equipment_type, [])]

    matches: list[IncentiveMatch] = []
    for program in programs():
        if program.get("category") != category:
            continue
        best_score, best_reasons = 0.0, []
        for equipment, is_primary in to_check:
            score, reasons = _score_program(program, query, equipment, is_primary)
            if score > best_score:
                best_score, best_reasons = score, reasons
        if best_score >= MIN_SCORE:
            matches.append(_to_match(program, best_score, best_reasons))

    # Ties keep the catalog order (sorted() is stable), so results are predictable.
    return sorted(matches, key=lambda m: m.match_score, reverse=True)
