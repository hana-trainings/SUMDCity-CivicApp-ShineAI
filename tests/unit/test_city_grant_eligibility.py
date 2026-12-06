"""CITY-404: preliminary eligibility rules (pure function, no AI)."""

from app.services.city import grants

GOOD = {
    "org_type": "nonprofit",
    "benefits_rc": "yes",
    "purpose": "Sports",
    "free_and_open": "yes",
    "amount": "up_to_5000",
}


def check(program_id, answers, text=""):
    return grants.check_eligibility(grants.get_program(program_id), answers, text)


def test_likely_eligible_with_reasons():
    result = check("micro_grant", GOOD)
    assert result.result == "likely_eligible"
    assert "Your type of group can apply." in result.reasons


def test_wrong_group_type_is_likely_not_eligible():
    result = check("micro_grant", {**GOOD, "org_type": "business"})
    assert result.result == "likely_not_eligible"
    assert "501(c)(3)" in result.reasons[0]


def test_not_benefiting_rancho_cordova_is_not_eligible():
    assert check("ceif", {**GOOD, "benefits_rc": "no"}).result == "likely_not_eligible"


def test_partly_benefits_means_check_with_staff():
    assert check("ceif", {**GOOD, "benefits_rc": "partly"}).result == "check_with_staff"


def test_amount_above_max_is_never_a_hard_no():
    result = check("micro_grant", {**GOOD, "amount": "over_10000"})
    assert result.result == "check_with_staff"
    assert any("no stated maximum" in reason for reason in result.reasons)


def test_ceif_has_no_maximum_so_amount_never_blocks_it():
    assert check("ceif", {**GOOD, "amount": "over_10000"}).result == "likely_eligible"


def test_not_free_and_open_blocks_the_micro_grant_only():
    answers = {**GOOD, "free_and_open": "no"}
    assert check("micro_grant", answers).result == "likely_not_eligible"
    assert check("ceif", answers).result == "likely_eligible"


def test_purpose_outside_ceif_areas_means_check():
    assert check("ceif", {**GOOD, "purpose": "Something else"}).result == "check_with_staff"


def test_red_flag_words_mean_check_with_staff():
    result = check("ceif", GOOD, "it's a fundraiser for a political campaign")
    assert result.result == "check_with_staff"
    assert any("political" in reason for reason in result.reasons)


def test_cdbg_always_needs_staff_review():
    assert check("cdbg", GOOD).result == "check_with_staff"


def test_not_sure_means_check_with_staff():
    assert check("micro_grant", {**GOOD, "org_type": "not_sure"}).result == "check_with_staff"


def test_result_card_has_badge_reasons_and_confirm_line():
    from datetime import date

    from app.services.city.contacts import CONFIRM_LINE

    block = grants.eligibility_block(grants.get_program("ceif"), GOOD, "", date(2026, 12, 6), 4)
    assert block["badge"] == "Likely eligible" and block["icon"] == "check_circle"
    assert block["lines"][-1] == f"*{CONFIRM_LINE}*"
