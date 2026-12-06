"""The app's shared CSS, in ONE place (doc 02 sections 3 and 4, CORE-07).

How it works: st.container(key="hero") gets the CSS class `st-key-hero`. This CSS only
targets those keyed classes and our own `ca-` classes, never Streamlit's internal class
names, so a Streamlit update can't break it. Colors are the doc 02 section 3.2 tokens
("Civic blue + amber"):

  ink #0F172A   text-muted #475569   page #FFFFFF   surface-muted #F8FAFC
  border-subtle #E2E8F0   primary #2563EB   primary-dark #1E40AF   primary-tint #EFF6FF
  header gradient #0B1F3A -> #1E40AF   accent amber #F59E0B (fills only, dark text #92400E)
  success #047857 text / #059669 fill / #ECFDF5 bg   danger #DC2626 / #FEF2F2
  accent-smud #0D9488   accent-city #4338CA

Pages never write CSS. To style something new, add a keyed selector here.
"""

import streamlit as st

_CSS = """
<style>
/* ---------- app header band: deep navy-to-blue gradient ---------- */
.st-key-site_header {
  background: linear-gradient(120deg, #0B1F3A 0%, #1E3A8A 55%, #1E40AF 100%);
  border-radius: 14px;
  padding: 14px 24px;
  box-shadow: 0 6px 18px rgba(30, 64, 175, .18);
}
.st-key-site_header p, .st-key-site_header span { color: #FFFFFF; }
.st-key-site_header .ca-brand { font-size: 20px; font-weight: 700; letter-spacing: .2px; margin: 0; }
.st-key-site_header .ca-brand-dot { color: #F59E0B; }
.st-key-site_header .ca-section { font-size: 14px; color: #BFDBFE; margin: 0; }

/* ---------- page header: clean title row with a short accent bar, no card ---------- */
.st-key-page_header_smud, .st-key-page_header_city, .st-key-page_header_home {
  padding: 2px 0 4px 16px;
  border-left: 5px solid #2563EB;
}
.st-key-page_header_smud { border-left-color: #0D9488; }
.st-key-page_header_city { border-left-color: #4338CA; }

/* ---------- cards: white, subtle border, soft shadow ---------- */
[class*="st-key-card-"], .st-key-hero, .st-key-confirm_card,
[class*="st-key-program-"], .st-key-result_card {
  background: #FFFFFF;
  border: 1px solid #E2E8F0;
  border-radius: 14px;
  padding: 22px;
  box-shadow: 0 1px 2px rgba(15, 23, 42, .05), 0 4px 12px rgba(15, 23, 42, .06);
}
[class*="st-key-card-smud-"] { border-top: 4px solid #0D9488; }
[class*="st-key-card-city-"] { border-top: 4px solid #4338CA; }
.st-key-hero {
  background: linear-gradient(135deg, #EFF6FF 0%, #FFFFFF 60%, #FFFBEB 100%);
  border: 1px solid #BFDBFE;
}

/* ---------- chat: open layout like claude.ai / ChatGPT (doc 02 section 7) ----------
   No box around the conversation. Assistant replies are plain text with an avatar.
   Your messages are solid blue bubbles on the right (white text, 5.2:1).
   Position AND color differ, so the difference never depends on color alone. */
[class*="st-key-msg-user-"] {
  background: #2563EB;
  border-radius: 18px 18px 4px 18px;
  padding: 10px 16px;
  width: fit-content;
  max-width: 78%;
  margin-left: auto;
  box-shadow: 0 2px 6px rgba(37, 99, 235, .25);
}
[class*="st-key-msg-user-"] .ca-user-text {
  color: #FFFFFF; margin: 0; line-height: 1.5; white-space: pre-wrap; overflow-wrap: anywhere;
}
[class*="st-key-chips_"] { padding-top: 2px; }
.ca-chat-disclaimer { text-align: center; color: #475569; font-size: 14px; margin: 2px 0 0 0; }

/* ---------- safety strip and emergency panel (danger) ---------- */
.st-key-safety_strip {
  background: #FEF2F2; border-left: 6px solid #DC2626; border-radius: 12px; padding: 12px 16px;
}
.st-key-safety_strip p { color: #7F1D1D; margin: 0; }
[class*="st-key-emergency_panel"] {
  background: #FEF2F2; border: 1px solid #FECACA; border-left: 6px solid #DC2626;
  border-radius: 14px; padding: 24px;
}
[class*="st-key-emergency_panel"] h2, [class*="st-key-emergency_panel"] h3 { color: #991B1B; }
.ca-tel {
  display: inline-block; min-height: 44px; line-height: 44px; font-size: 20px;
  font-weight: 700; color: #B91C1C; text-decoration: none;
}
.ca-tel:focus-visible { outline: 3px solid #2563EB; outline-offset: 2px; }

/* ---------- confirm card and case receipt (SMUD case_receipt, City city_receipt) ---------- */
.st-key-confirm_card { border-left: 6px solid #2563EB; }
[class*="st-key-case_receipt"], [class*="st-key-city_receipt"] {
  background: #ECFDF5; border: 1px solid #A7F3D0; border-left: 6px solid #059669;
  border-radius: 14px; padding: 24px;
}
.ca-row-label { color: #475569; font-size: 14px; margin: 0; }
.ca-row-value { color: #0F172A; margin: 0 0 8px 0; }

/* ---------- small labels ---------- */
.ca-chip {
  display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 14px; font-weight: 700;
}
.ca-chip-estimate { background: #FEF3C7; color: #92400E; border: 1px solid #F59E0B; }
.ca-chip-amount { background: #DBEAFE; color: #1E40AF; }
.ca-chip-success { background: #ECFDF5; color: #047857; }

/* ---------- numbers line up ---------- */
.ca-num, .ca-mono { font-variant-numeric: tabular-nums; }
.ca-mono { font-family: ui-monospace, "Cascadia Mono", Consolas, monospace; font-size: 22px; font-weight: 700; }

/* ---------- disclaimer footer (pages without chat) ---------- */
.st-key-disclaimer { background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 10px; padding: 12px 16px; }
.st-key-disclaimer p { color: #475569; font-size: 14px; margin: 0 0 4px 0; }

@media (max-width: 640px) {
  [class*="st-key-card-"], .st-key-hero, [class*="st-key-emergency_panel"],
  [class*="st-key-case_receipt"], [class*="st-key-city_receipt"], .st-key-confirm_card, [class*="st-key-program-"] { padding: 16px; }
  .st-key-site_header { padding: 12px 16px; }
  [class*="st-key-msg-user-"] { max-width: 88%; }
}

/* City answer card (answer_card in app/components/city_cards.py, doc 02 section 5).
   White card with an accent-city (#4338CA) left border. The badge is st.badge (theme
   violet = accent-city) with an icon AND words. */
[class*="st-key-answer-card-"] {
  background: #FFFFFF;
  border: 1px solid #E2E8F0;
  border-left: 6px solid #4338CA;
  border-radius: 14px;
  padding: 20px 24px;
  box-shadow: 0 1px 2px rgba(15, 23, 42, .05), 0 4px 12px rgba(15, 23, 42, .06);
}
[class*="st-key-answer-card-"] .ca-answer-title { font-size: 20px; font-weight: 700; color: #0F172A; margin: 0; }
@media (max-width: 640px) {
  [class*="st-key-answer-card-"] { padding: 16px; }
}
</style>
"""


def inject_styles() -> None:
    """Add the shared CSS to the page. Called once per run by app/streamlit_app.py."""
    st.html(_CSS)
