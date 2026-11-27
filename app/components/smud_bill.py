"""Draws the Bill Comparison result inside the assistant message (SMUD-203 AC4, doc 02 S2).

The chat panel calls render_block(block) for any message that has a block. We only draw
blocks of type "bill_result"; their data is BillComparisonResult.model_dump() + "assumed".
"""

from typing import Any

import pandas as pd
import streamlit as st

from app.components.layout import estimate_note

# Chart palette from doc 02 section 3.2, in order: you, ZIP, similar homes, service area.
BAR_COLORS = {
    "you": "#0369A1",
    "zip": "#0F766E",
    "similar_homes": "#475569",
    "service_area": "#B45309",
}
FIELD_NAMES = {"home_size_sqft": "home size", "occupants": "people at home"}
ESTIMATE_TEXT = "Benchmarks are illustrative, educational averages, not official SMUD account data."


def _md(text: str) -> str:
    """Escape $ so Markdown does not turn '$145 ... $0.19' into a math formula."""
    return text.replace("$", "\\$")


def _delta_words(pct: float) -> str:
    """'+21% above', '-12% below' or 'about the same'. Words, not only color (a11y)."""
    if abs(pct) < 1:
        return "about the same"
    return f"{pct:+.0f}% {'above' if pct > 0 else 'below'}"


def _benchmark(data: dict[str, Any], key: str) -> dict[str, Any] | None:
    return next((b for b in data["benchmarks"] if b["key"] == key), None)


def _benchmark_metric(bench: dict[str, Any] | None, label: str) -> None:
    """One tile: the group's typical kWh, and how your usage compares in words."""
    if bench is None or not bench["available"]:
        st.metric(
            label,
            "Too small to share",
            border=True,
            help="ZIP group too small to share. We only show groups of 50 homes or more.",
        )
        return
    st.metric(
        label,
        f"{bench['avg_kwh']:,.0f} kWh",
        delta=_delta_words(bench["kwh_pct"]),
        delta_color="inverse",  # using more than typical shows as a warning, less as good
        delta_description="your usage vs. typical",
        border=True,
    )


def _metrics(data: dict[str, Any]) -> None:
    zip_bench = _benchmark(data, "zip")
    zip_label = zip_bench["name"] if zip_bench else "ZIP average"
    col_you, col_zip, col_similar = st.columns(3)
    with col_you:
        st.metric(
            "Your cost per kWh",
            f"${data['cost_per_kwh']:.3f}",
            border=True,
            help="Your bill divided by the kWh you used.",
        )
    with col_zip:
        _benchmark_metric(zip_bench, f"vs {zip_label}")
    with col_similar:
        _benchmark_metric(_benchmark(data, "similar_homes"), "vs similar homes")


def comparison_chart(data: dict[str, Any]) -> None:
    """Horizontal bars: your kWh first, then each benchmark we are allowed to show."""
    rows = [{"Group": "You", "kWh": data["kwh_usage"], "color": BAR_COLORS["you"]}]
    for bench in data["benchmarks"]:
        if bench["available"]:
            color = BAR_COLORS.get(bench["key"], BAR_COLORS["similar_homes"])
            rows.append({"Group": bench["name"], "kWh": bench["avg_kwh"], "color": color})
    st.caption("Monthly energy use (kWh)")
    st.bar_chart(
        pd.DataFrame(rows),
        x="Group",
        y="kWh",
        color="color",  # a column of hex colors gives each bar its palette color
        horizontal=True,
        sort=False,  # keep "You" first
        height=60 + 45 * len(rows),
    )


def _details(data: dict[str, Any]) -> None:
    st.markdown("\n".join(f"- {_md(line)}" for line in data["summary_lines"]))
    zip_bench = _benchmark(data, "zip")
    if zip_bench and not zip_bench["available"]:
        st.caption(f":material/lock: {_md(zip_bench['summary'])}")
    assumed = [FIELD_NAMES[name] for name in data.get("assumed", []) if name in FIELD_NAMES]
    if assumed:
        st.caption(f"Based on typical values for: {', '.join(assumed)}.")
    st.caption(f":material/shield: {_md(data['privacy_note'])}")
    estimate_note(ESTIMATE_TEXT)


def bill_result(data: dict[str, Any], *, superseded: bool = False) -> None:
    """The whole result card. Older cards use a plain border so the card key stays unique."""
    card = st.container(border=True) if superseded else st.container(key="result_card")
    with card:
        _metrics(data)
        comparison_chart(data)
        _details(data)


def render_block(block: dict[str, Any]) -> None:
    """Chat panel hook: draw the blocks this module knows about."""
    if block.get("type") == "bill_result":
        bill_result(block["data"], superseded=bool(block.get("superseded")))
