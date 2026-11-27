"""Turn the customer's words into incentive fields (SMUD-401 AC1) and smud.org queries.

These phrase rules are language helpers, so they stay as Python constants (data/README.md).
Programs, amounts and territory ZIPs are NOT here: they come from data/smud/*.json.

Matching uses whole words, so "range" (cooktop) does not match "Orangevale" and
"ev" does not match "every".
"""

import re
from typing import Any

from app.models.smud_incentives import EquipmentType
from app.services.seed_data import load_json
from app.services.territory import check_address, extract_zip

Rules = list[tuple[tuple[str, ...], str]]

# Order matters: the first rule that matches wins, so specific phrases come first
# ("ev charger" before "ev", "heat pump water heater" before "heat pump").
EQUIPMENT_RULES: Rules = [
    (
        (
            "commercial ev",
            "workplace charging",
            "workplace charger",
            "fleet ev",
            "business charging",
            "business charger",
        ),
        "commercial_ev_charging",
    ),
    (
        (
            "charge@home",
            "ev charger",
            "ev chargers",
            "ev charging",
            "home charger",
            "level 2",
            "wall connector",
            "car charger",
            "charger",
            "charging station",
        ),
        "ev_charger",
    ),
    (
        (
            "electric vehicle",
            "electric car",
            "buy an ev",
            "new ev",
            "used ev",
            "lease an ev",
            "ev",
            "evs",
        ),
        "ev_vehicle",
    ),
    (("commercial hvac", "business hvac"), "commercial_hvac"),
    (("commercial refrigeration", "walk-in cooler", "walk in cooler"), "commercial_refrigeration"),
    (
        ("heat pump water heater", "heat pump water", "water heater", "hpwh"),
        "heat_pump_water_heater",
    ),
    (
        (
            "heat pump hvac",
            "heat pump",
            "heat pumps",
            "hvac",
            "furnace",
            "air conditioner",
            "air conditioning",
            "heating and cooling",
            "heating & cooling",
        ),
        "heat_pump_hvac",
    ),
    (("induction", "cooktop", "electric range", "induction range"), "induction_cooktop"),
    (("thermostat", "smart thermostat"), "smart_thermostat"),
    (("insulation", "insulate", "attic"), "insulation"),
    (("weatherization", "weatherize", "drafts"), "weatherization"),
    (
        (
            "appliance",
            "appliances",
            "applicances",  # common typos seen in the old cohort's chats
            "applicance",
            "refrigerator",
            "fridge",
            "freezer",
            "washer",
            "washing machine",
            "dryer",
            "dishwasher",
            "energy star",
        ),
        "home_appliances",
    ),
]

APPLICANT_RULES: Rules = [
    (("landlord", "rental property", "rental properties", "i rent out"), "landlord"),
    (("homeowner", "home owner", "own my home", "own a home", "own my house"), "homeowner"),
    (("renter", "i rent", "tenant", "renting", "apartment"), "renter"),
    (("business", "commercial", "company", "workplace", "my store", "office"), "business"),
]

FUEL_RULES: Rules = [
    (("propane",), "propane"),
    (("natural gas", "gas"), "gas"),
    (("old electric", "electric resistance", "older electric"), "electric_old"),
    (("electric",), "electric"),
]

# Answers that mean "I don't know" for the fuel question.
UNSURE_PHRASES = ("not sure", "don't know", "dont know", "no idea", "skip", "unsure")

# Cities commonly served by SMUD (not exhaustive). A ZIP, when given, wins over these.
SMUD_TERRITORY_HINTS = (
    "sacramento",
    "folsom",
    "citrus heights",
    "rancho cordova",
    "gold river",
    "fair oaks",
    "carmichael",
    "orangevale",
    "antelope",
    "rio linda",
    "elk grove",
    "galt",
    "north highlands",
    "arden-arcade",
    "natomas",
)

# Phrases that mean "I am inside SMUD territory" (used by the out-of-territory chip).
IN_TERRITORY_PHRASES = ("in smud territory", "smud customer", "in smud's area", "in smud area")
OUT_OF_TERRITORY_PATTERN = re.compile(r"\bnot in smud\b|\boutside smud\b|\bpg&e\b|\bpge\b")

INCOME_WORDS = ("qualify", "low", "eligible", "based", "limited", "assistance")
NOT_INCOME_PHRASES = ("not income", "don't qualify", "dont qualify", "not low income")

FORCE_SEARCH_PHRASES = (
    "stop asking",
    "just tell me",
    "show me the incentive",
    "what are the incentive",
    "enough questions",
    "already told you",
)

# smud.org search phrases tuned against PageFullAjax. Stacking "rebate incentive" often
# returns zero hits even when the program page exists, so keep these short.
EQUIPMENT_SEARCH_TERMS: dict[str, list[str]] = {
    "ev_charger": ["Charge@Home", "ev charger"],
    "ev_vehicle": ["driving electric", "electric vehicle"],
    "heat_pump_hvac": ["heat pump HVAC", "heat pump rebate"],
    "heat_pump_water_heater": ["heat pump water heater", "water heater rebate"],
    "induction_cooktop": ["induction cooktop", "residential go electric"],
    "smart_thermostat": ["smart thermostat", "thermostat rebate"],
    "insulation": ["insulation", "home rebates"],
    "weatherization": ["weatherization", "home rebates"],
    "home_appliances": ["appliance rebates", "rebates for my home", "home rebates"],
    "commercial_ev_charging": ["commercial ev", "business electric vehicles"],
    "commercial_hvac": ["business hvac", "commercial hvac"],
    "commercial_refrigeration": ["commercial refrigeration"],
}

# When no equipment is found, map common phrasing to a search term that returns hits.
GENERIC_SEARCH_RULES: Rules = [
    (("rebate", "rebates", "incentive", "incentives", "save money"), "rebates for my home"),
]
GENERAL_FALLBACK_QUERIES = ["rebates for my home", "home rebates"]


def _normalize(text: str) -> str:
    return " ".join((text or "").lower().replace("’", "'").split())


def has_phrase(text: str, phrase: str) -> bool:
    """True when `phrase` appears in `text` as whole word(s), ignoring case."""
    pattern = r"(?<![a-z0-9])" + re.escape(phrase.lower()) + r"(?![a-z0-9])"
    return re.search(pattern, _normalize(text)) is not None


def match_rules(text: str, rules: Rules) -> str | None:
    """Return the value of the first rule with a phrase found in the text."""
    for phrases, value in rules:
        if any(has_phrase(text, phrase) for phrase in phrases):
            return value
    return None


def detect_territory(text: str) -> bool | None:
    """True / False when the text names a place, None when it says nothing about location."""
    norm = _normalize(text)
    if OUT_OF_TERRITORY_PATTERN.search(norm):
        return False
    if any(phrase in norm for phrase in IN_TERRITORY_PHRASES):
        return True
    if extract_zip(text):
        # The shared territory check knows the ZIP lists and excluded city names.
        return check_address(text).in_territory
    excluded = load_json("smud/smud_territory.json")["excluded_city_keywords"]
    if any(has_phrase(norm, city) for city in excluded):
        return False
    if any(has_phrase(norm, city) for city in SMUD_TERRITORY_HINTS):
        return True
    return None


def detect_income(text: str) -> bool | None:
    norm = _normalize(text)
    if any(phrase in norm for phrase in NOT_INCOME_PHRASES):
        return False
    if "income" in norm and any(word in norm for word in INCOME_WORDS):
        return True
    return None


def is_unsure(text: str) -> bool:
    norm = _normalize(text)
    return any(phrase in norm for phrase in UNSURE_PHRASES)


def extract_from_text(text: str) -> dict[str, Any]:
    """Pull incentive fields from one message. Only fields that were mentioned are returned."""
    fields: dict[str, Any] = {}
    for name, rules in (("equipment_type", EQUIPMENT_RULES), ("applicant_type", APPLICANT_RULES)):
        value = match_rules(text, rules)
        if value:
            fields[name] = value
    # "electric car" is a project, not the fuel the old equipment uses.
    fuel_text = re.sub(r"electric (vehicle|car)s?", " ", _normalize(text))
    fuel = match_rules(fuel_text, FUEL_RULES)
    if fuel:
        fields["current_fuel"] = fuel
    territory = detect_territory(text)
    if territory is not None:
        fields["in_smud_territory"] = territory
    income = detect_income(text)
    if income is not None:
        fields["income_qualified"] = income
    norm = _normalize(text)
    if any(p in norm for p in ("already bought", "already purchased", "already installed")):
        fields["already_purchased"] = True
    return fields


def user_wants_immediate_results(text: str) -> bool:
    norm = _normalize(text)
    return any(phrase in norm for phrase in FORCE_SEARCH_PHRASES)


def infer_equipment_fallback(text: str) -> str | None:
    """Last-resort guess when the user demands results but the equipment is vague."""
    norm = _normalize(text)
    if "charg" in norm:
        return "ev_charger"
    if "heat" in norm:
        return "heat_pump_hvac"
    if "rebate" in norm or "incentive" in norm:
        return "home_appliances"
    return None


def equipment_for_applicant(equipment: str, applicant: str) -> str:
    """Businesses use the commercial version of some programs (e.g. EV charging)."""
    if applicant != "business":
        return equipment
    commercial = {
        "ev_charger": "commercial_ev_charging",
        "heat_pump_hvac": "commercial_hvac",
    }
    return commercial.get(equipment, equipment)


def build_search_query(fields: dict[str, Any]) -> str:
    """The best smud.org search phrase for the collected fields."""
    equipment = equipment_for_applicant(
        str(fields.get("equipment_type", "")), str(fields.get("applicant_type", "homeowner"))
    )
    terms = EQUIPMENT_SEARCH_TERMS.get(equipment)
    if terms:
        return terms[0]
    return equipment.replace("_", " ") if equipment else GENERAL_FALLBACK_QUERIES[0]


def search_fallback_queries(fields: dict[str, Any]) -> list[str]:
    """Other phrases to try when the main search returns nothing."""
    equipment = equipment_for_applicant(
        str(fields.get("equipment_type", "")), str(fields.get("applicant_type", "homeowner"))
    )
    return [*EQUIPMENT_SEARCH_TERMS.get(equipment, [])[1:], *GENERAL_FALLBACK_QUERIES]


def build_live_query(text: str) -> tuple[str, list[str]]:
    """Live search page: a query from the user's own words, plus fallbacks.

    Known equipment gets a tuned phrase; anything else is searched as typed (trimmed).
    """
    equipment = match_rules(text, EQUIPMENT_RULES)
    applicant = match_rules(text, APPLICANT_RULES) or "homeowner"
    if equipment:
        fields = {"equipment_type": equipment, "applicant_type": applicant}
        return build_search_query(fields), search_fallback_queries(fields)
    cleaned = re.sub(r"[^\w@&' -]", " ", text or "")
    cleaned = " ".join(cleaned.split())[:80]
    generic = match_rules(text, GENERIC_SEARCH_RULES)
    fallbacks = [generic] if generic else []
    if not cleaned:
        return "", []
    return cleaned, [*fallbacks, *GENERAL_FALLBACK_QUERIES]


def equipment_label(equipment: str) -> str:
    """Friendly name for an equipment value, e.g. "heat_pump_hvac" -> "heat pump HVAC"."""
    labels = {
        EquipmentType.EV_CHARGER.value: "an EV charger",
        EquipmentType.EV_VEHICLE.value: "an electric vehicle",
        EquipmentType.HEAT_PUMP_HVAC.value: "heat pump heating and cooling",
        EquipmentType.HEAT_PUMP_WATER_HEATER.value: "a heat pump water heater",
        EquipmentType.INDUCTION_COOKTOP.value: "an induction cooktop",
        EquipmentType.SMART_THERMOSTAT.value: "a smart thermostat",
        EquipmentType.HOME_APPLIANCES.value: "home appliances",
        EquipmentType.COMMERCIAL_EV_CHARGING.value: "business EV charging",
        EquipmentType.COMMERCIAL_HVAC.value: "business HVAC",
        EquipmentType.COMMERCIAL_REFRIGERATION.value: "business refrigeration",
    }
    return labels.get(equipment, equipment.replace("_", " "))
