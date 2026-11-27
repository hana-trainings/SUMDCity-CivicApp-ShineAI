"""Draws the Equipment Advisor result inside the assistant's chat message (SMUD-601, doc 02 S6)."""

from typing import Any

import streamlit as st

from app.components.layout import estimate_note
from app.models.smud_equipment import EquipmentAdvisorResult
from app.services.smud.equipment_chat import RESULT_BLOCK

NOTE = "Illustrative rates from SMUD's 2026 summer Time-of-Day prices; not a bill quote."
CURRENCY = "$%.2f"


def render_block(block: dict[str, Any]) -> None:
    """Peak window note, cost table, total savings metric and the Estimate label."""
    if block.get("type") != RESULT_BLOCK:
        return
    result = EquipmentAdvisorResult.model_validate(block["data"])

    # Keys starting with "card-" get the white card style; result_id keeps each one unique.
    with st.container(key=f"card-equipment-{block.get('result_id', 0)}"):
        st.markdown(f":material/schedule: **Peak hours:** {result.peak_window}")
        rows = [
            {
                "Appliance": item.name,
                "Peak $/hr": item.peak_cost_per_hour,
                "Off-peak $/hr": item.off_peak_cost_per_hour,
                "Monthly savings": item.monthly_savings,
            }
            for item in result.appliances
        ]
        st.dataframe(
            rows,
            hide_index=True,
            width="stretch",
            column_config={
                "Appliance": st.column_config.TextColumn("Appliance"),
                "Peak $/hr": st.column_config.NumberColumn("Peak $/hr", format=CURRENCY),
                "Off-peak $/hr": st.column_config.NumberColumn("Off-peak $/hr", format=CURRENCY),
                "Monthly savings": st.column_config.NumberColumn(
                    "Monthly savings", format=CURRENCY
                ),
            },
        )
        st.metric(
            "Total monthly savings",
            f"${result.total_monthly_savings:,.2f}",
            border=True,
        )
        estimate_note(NOTE)
