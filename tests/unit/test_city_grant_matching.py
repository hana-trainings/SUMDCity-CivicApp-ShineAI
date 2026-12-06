"""CITY-405: every program ranked, best first."""

from datetime import date

from app.services.city import grants

TODAY = date(2026, 12, 6)


def test_ordering_likely_then_check_then_not():
    answers = {
        "org_type": "business",
        "benefits_rc": "yes",
        "purpose": "Sports",
        "free_and_open": "yes",
        "amount": "up_to_5000",
    }
    ranked = [(p.id, r.result) for p, r in grants.rank_programs(answers)]
    # CEIF allows businesses; Micro Grant and CDBG don't.
    assert ranked == [
        ("ceif", "likely_eligible"),
        ("micro_grant", "likely_not_eligible"),
        ("cdbg", "likely_not_eligible"),
    ]


def test_check_with_staff_sits_between():
    answers = {
        "org_type": "nonprofit",
        "benefits_rc": "yes",
        "purpose": "Sports",
        "free_and_open": "yes",
        "amount": "up_to_5000",
    }
    results = [r.result for _, r in grants.rank_programs(answers)]
    assert results == sorted(results, key=grants.RESULT_ORDER.index)
    assert results[-1] == "check_with_staff"  # CDBG


def test_rows_have_name_summary_amount_dates_and_link():
    answers = {"org_type": "nonprofit"}
    block = grants.programs_block(answers, "", TODAY, 2)
    row = next(r for r in block["rows"] if r["id"] == "ceif")
    text = " ".join(row["lines"])
    assert "**Amount:**" in text and "**Dates:**" in text
    assert "closed on Mar 13, 2026" in text  # a past cycle is never shown as open
    assert row["links"] == [("Official page", grants.get_program("ceif").source_url)]


def test_cdbg_shows_who_it_is_for():
    block = grants.programs_block({}, "", TODAY, 2)
    cdbg = next(r for r in block["rows"] if r["id"] == "cdbg")
    assert "For programs that mainly serve low- and moderate-income residents" in " ".join(
        cdbg["lines"]
    )


def test_dollar_signs_are_escaped_for_markdown():
    block = grants.programs_block({}, "", TODAY, 2)
    cdbg = next(r for r in block["rows"] if r["id"] == "cdbg")
    assert r"\$675,050" in " ".join(cdbg["lines"])
