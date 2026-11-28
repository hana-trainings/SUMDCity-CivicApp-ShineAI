"""The app's shared CSS, in ONE place (doc 02 sections 3 and 4, CORE-07).

How it works: st.container(key="hero") gets the CSS class `st-key-hero`. This CSS only
targets those keyed classes and our own `ca-` classes, never Streamlit's internal class
names, so a Streamlit update can't break it. Colors are the doc 02 section 3.2 tokens:

  ink #0F172A   text-muted #475569   bg #F8FAFC   surface #FFFFFF   surface-muted #F1F5F9
  border-subtle #E2E8F0   primary #0369A1   primary-tint #E0F2FE
  success #047857/#ECFDF5   warning #B45309/#FFFBEB   danger #B91C1C/#FEF2F2
  accent-smud #0F766E   accent-city #4338CA

Pages never write CSS. To style something new, add a keyed selector here.
"""

import streamlit as st

_CSS = """
<style>
/* ---------- cards: white, subtle border, one soft shadow ---------- */
[class*="st-key-card-"], .st-key-hero, .st-key-confirm_card,
[class*="st-key-program-"], .st-key-result_card {
  background: #FFFFFF;
  border: 1px solid #E2E8F0;
  border-radius: 12px;
  padding: 24px;
  box-shadow: 0 1px 2px rgba(15, 23, 42, .06), 0 1px 3px rgba(15, 23, 42, .10);
}
[class*="st-key-card-smud-"] { border-top: 4px solid #0F766E; }
[class*="st-key-card-city-"] { border-top: 4px solid #4338CA; }
.st-key-hero { border-top: 4px solid #0369A1; }

/* page header stripe follows the section (keys: page_header_smud / _city / _home) */
.st-key-page_header_smud, .st-key-page_header_city, .st-key-page_header_home {
  background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 12px; padding: 20px 24px;
  box-shadow: 0 1px 2px rgba(15, 23, 42, .06), 0 1px 3px rgba(15, 23, 42, .10);
}
.st-key-page_header_smud { border-top: 4px solid #0F766E; }
.st-key-page_header_city { border-top: 4px solid #4338CA; }
.st-key-page_header_home { border-top: 4px solid #0369A1; }

/* ---------- app header band (navy) ---------- */
.st-key-site_header {
  background: #0F172A;
  border-radius: 12px;
  padding: 14px 24px;
}
.st-key-site_header p, .st-key-site_header span { color: #FFFFFF; }
.ca-brand { font-size: 20px; font-weight: 700; letter-spacing: .2px; margin: 0; }
.ca-section { font-size: 14px; color: #CBD5E1 !important; margin: 0; }

/* ---------- safety strip and emergency panel (danger) ---------- */
.st-key-safety_strip {
  background: #FEF2F2; border-left: 6px solid #B91C1C; border-radius: 12px; padding: 12px 16px;
}
.st-key-safety_strip p { color: #7F1D1D; margin: 0; }
[class*="st-key-emergency_panel"] {
  background: #FEF2F2; border-left: 6px solid #B91C1C; border-radius: 12px; padding: 24px;
}
[class*="st-key-emergency_panel"] h2, [class*="st-key-emergency_panel"] h3 { color: #991B1B; }
.ca-tel {
  display: inline-block; min-height: 44px; line-height: 44px; font-size: 20px;
  font-weight: 700; color: #B91C1C; text-decoration: none;
}
.ca-tel:focus-visible { outline: 3px solid #0369A1; outline-offset: 2px; }

/* ---------- confirm card and case receipt ---------- */
.st-key-confirm_card { border-left: 6px solid #0369A1; }
[class*="st-key-case_receipt"] {
  background: #ECFDF5; border-left: 6px solid #047857; border-radius: 12px; padding: 24px;
}
.ca-row-label { color: #475569; font-size: 14px; margin: 0; }
.ca-row-value { color: #0F172A; margin: 0 0 8px 0; }

/* ---------- chat: tell questions and answers apart (doc 02 section 7) ----------
   Assistant = white card with a blue edge on the left. User = light blue bubble on the right.
   Alignment AND color differ, so the difference never depends on color alone. */
[class*="st-key-chat_box_"] { background: #F8FAFC; border-radius: 12px; }
[class*="st-key-msg-assistant-"] {
  background: #FFFFFF; border: 1px solid #E2E8F0; border-left: 4px solid #0369A1;
  border-radius: 12px; padding: 4px 10px; width: 92%; box-sizing: border-box;
  box-shadow: 0 1px 2px rgba(15, 23, 42, .06);
}
[class*="st-key-msg-user-"] {
  background: #E0F2FE; border: 1px solid #7DD3FC; border-radius: 12px;
  padding: 4px 10px; width: 80%; margin-left: auto; box-sizing: border-box;
}
/* The ONE allowed selector on Streamlit's own markup (doc 02 section 4): the chat message's
   test id, used only to clear its default grey fill so our bubble colors show through. */
[class*="st-key-msg-"] [data-testid="stChatMessage"] { background: transparent; }

/* ---------- small labels ---------- */
.ca-chip {
  display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 14px; font-weight: 700;
}
.ca-chip-estimate { background: #FFFBEB; color: #92400E; border: 1px solid #FCD34D; }
.ca-chip-amount { background: #E0F2FE; color: #075985; }
.ca-chip-success { background: #ECFDF5; color: #065F46; }

/* ---------- numbers line up ---------- */
.ca-num, .ca-mono { font-variant-numeric: tabular-nums; }
.ca-mono { font-family: ui-monospace, "Cascadia Mono", Consolas, monospace; font-size: 22px; font-weight: 700; }

/* ---------- disclaimer footer ---------- */
.st-key-disclaimer { background: #F1F5F9; border-radius: 8px; padding: 12px 16px; }
.st-key-disclaimer p { color: #475569; font-size: 14px; margin: 0 0 4px 0; }

@media (max-width: 640px) {
  [class*="st-key-card-"], .st-key-hero, [class*="st-key-emergency_panel"],
  [class*="st-key-case_receipt"], .st-key-confirm_card, [class*="st-key-program-"] { padding: 16px; }
  .st-key-site_header { padding: 12px 16px; }
  [class*="st-key-msg-assistant-"] { width: 100%; }
  [class*="st-key-msg-user-"] { width: 90%; }
}
</style>
"""


def inject_styles() -> None:
    """Add the shared CSS to the page. Called once per run by app/streamlit_app.py."""
    st.html(_CSS)
