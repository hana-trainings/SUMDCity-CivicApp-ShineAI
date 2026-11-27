"""smud.org search results: only SMUD links survive, invisible characters are removed."""

import pytest

from app.services.smud import smud_search


@pytest.mark.parametrize(
    ("href", "expected"),
    [
        ("/Rebates/EV", "https://www.smud.org/Rebates/EV"),
        ("https://www.smud.org/Rebates", "https://www.smud.org/Rebates"),
        ("http://www.smud.org/Rebates", "https://www.smud.org/Rebates"),  # upgraded to https
        ("https://myaccount.smud.org/x", "https://myaccount.smud.org/x"),
        ("https://evil.example.com/smud.org", None),
        ("https://smud.org.evil.example/", None),
        ("//evil.example.com/x", None),
        ("javascript:alert(1)", None),
        ("mailto:someone@smud.org", None),
    ],
)
def test_only_smud_links_are_kept(href, expected):
    assert smud_search._absolute_url(href) == expected


def test_zero_width_characters_are_removed():
    html = (
        '<div class="hit"><div class="hit-title"><a href="/Home-Performance">'
        "​Home Performance Program</a></div>"
        '<div class="hit-description">Save​ energy.</div></div>'
    )
    hits = smud_search.parse_hits(html)
    assert hits[0].title == "Home Performance Program"
    assert "​" not in hits[0].snippet
