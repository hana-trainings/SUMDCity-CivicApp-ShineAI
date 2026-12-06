# 02 - UI / UX Requirements (all features)

| | |
|---|---|
| **Applies to** | **Every page**: shared shell, all SMUD modules, and all future City features (doc 04). City stories must reuse these tokens and components, not create new ones |
| **Audience** | Trainer and students building pages; anyone reviewing a UI pull request |
| **Related docs** | [00 Consolidated](00-consolidated-requirements.md) · [01 SMUD Stories](01-smud-features-user-stories.md) · [03 Non-functional](03-non-functional-requirements.md) · [04 City](04-city-features.md) |
| **How it was made** | Design system generated with the `ui-ux-pro-max` skill (query: government public utility citizen services portal; variance 3, motion 3, density 5), adapted to Streamlit's limits using the `developing-with-streamlit` theme and chat references. All color pairs below were checked for WCAG contrast |

> Streamlit's default look is generic. This document defines the extra layer that makes the app look
> **professional and modern** while staying easy for students to build and maintain.

---

## 1. Vision

> **"A calm, trustworthy public-service assistant that feels like a modern app, not a government form."**

| Word | Means | Does not mean |
|---|---|---|
| **Professional** | Consistent spacing, one font, a small color palette, aligned cards, honest labels on every estimate | Corporate grey walls of text |
| **Modern** | Chat-first, quick-reply chips, clean cards, soft shadows, rounded corners, crisp icons | Gradients, glassmorphism, neon, "AI purple", animations everywhere |
| **Civic** | High contrast, plain language, safety information that is impossible to miss | Official SMUD or City branding (we are a demo, see NFR-BRAND-01) |

## 2. Design principles

1. **Safety beats everything.** Emergency content is the most visible thing on any page it appears on.
2. **Chat-first, one question at a time.** No long forms (source §6.3.0, §7.4).
3. **Honest numbers.** Every estimate, benchmark and eligibility result carries a visible label (Estimate / Preliminary).
4. **One app, one look.** SMUD and City share the same components; only the small section accent color differs.
5. **Calm by default.** One primary color for actions. Color for meaning only (success, warning, danger).
6. **Readable for everyone.** Big enough text, strong contrast, works on a phone with one thumb.

## 3. Visual design system

### 3.1 Style

**"Civic blue + amber" (chosen by the trainer, 2026-11-27):** a clean white page, a deep navy-to-blue gradient header band, one bright blue for actions and your chat bubbles, warm amber accents for highlights, soft shadows, open chat layout like claude.ai / ChatGPT. Energetic but trustworthy.

**Avoid:** ornate decoration, low contrast, heavy motion, purple or pink "AI" gradients, emoji used as icons, gradients anywhere except the header band and the soft Home hero tint.

### 3.2 Color tokens

Use token names in code comments and CSS. Never type a new hex value in a page.

| Token | Hex | Use | Contrast |
|---|---|---|---|
| `ink` | `#0F172A` | Body text | 17.9:1 on white |
| `text-muted` | `#475569` | Captions, secondary text, chat disclaimer, chart "similar homes" bars | 7.6:1 on white |
| `page` | `#FFFFFF` | Page background, cards | — |
| `surface-muted` | `#F8FAFC` | Inputs, widget fills, disclaimer box | — |
| `border-subtle` | `#E2E8F0` | Card borders (decorative) | — |
| `border-control` | `#8392A6` | Input and widget borders (must be ≥ 3:1) | 3.2:1 on white |
| `primary` | `#2563EB` | Buttons, links, chips, your chat bubble, focus ring | 5.2:1 on white; white text on it 5.2:1 |
| `primary-dark` | `#1E40AF` | Text on `primary-tint`, header gradient end | 7.2:1 on `#DBEAFE` |
| `primary-tint` | `#EFF6FF` / `#DBEAFE` | Hero tint, amount chips, table headers | — |
| `header-gradient` | `#0B1F3A` → `#1E3A8A` → `#1E40AF` | App header band only (white text ≥ 8.7:1; subtitle `#BFDBFE` 6.1:1) | — |
| `accent-amber` | `#F59E0B` (fill) / `#92400E` (text on `#FEF3C7`) | Brand dot, Estimate/Preliminary chips, highlights. **Never as text on white** (2.2:1) | 6.4:1 text on its tint |
| `success` | `#047857` text · `#059669` fill · `#ECFDF5` bg | Case submitted, good news | 5.5:1 text on white |
| `warning` | `#B45309` / `#FFFBEB` | "Above average", out-of-territory notes | 4.8:1 on its bg |
| `danger` | `#DC2626` · `#991B1B` text on `#FEF2F2` | Emergency panel, blocking errors | 4.8:1 on white; 7.6:1 text on its bg |
| `accent-smud` | `#0D9488` | SMUD section stripe (cards, page header bar) — decoration only | 3.7:1 on white |
| `accent-city` | `#4338CA` | City section stripe | 7.9:1 on white |

**Sidebar (deep navy) set:** background `#0B1F3A`, secondary `#13294B`, text `#E2E8F0` (13.4:1), active/link `#93C5FD` (9.2:1), border `#1E3A5F`.

**Chart colors (categorical, in this order):** `#2563EB` (you), `#0D9488` (ZIP average), `#475569` (similar homes), `#D97706` (service area), `#7C3AED`, `#DC2626`. All are ≥ 3:1 on white.

Light theme only for the first release. Dark theme is out of scope.

### 3.3 Typography

| Item | Value |
|---|---|
| Font | **Atkinson Hyperlegible** (Google Fonts, weights 400 and 700) for body and headings. Built for readability; recommended for government and accessibility-critical sites. Falls back to the system sans-serif offline |
| Scale | H1 30px/700 · H2 24px/700 · H3 20px/700 · body 16px/400 · small 14px. **Nothing below 14px** |
| Line height | 1.5 for body text |
| Numbers | Money, kWh, case IDs use `font-variant-numeric: tabular-nums` (set in `style.py` for `ca-num`) so columns line up |
| Case ID | Shown in monospace (`st.code` or `ca-mono`) so it is easy to read aloud and copy |
| Casing | Sentence case everywhere ("Report an issue", not "Report An Issue") |

### 3.4 Spacing, radius, elevation

| Item | Value |
|---|---|
| Spacing scale | 4, 8, 12, 16, 24, 32, 48 px. Card padding 16 px (mobile) / 24 px (desktop). Gap between cards 16 px |
| Radius | Inputs 10 px (`baseRadius`) · buttons and chips fully rounded (`buttonRadius`) · cards and panels 14 px · chat bubbles 18 px |
| Shadow | Cards: `0 1px 2px rgba(15,23,42,.05), 0 4px 12px rgba(15,23,42,.06)`. Header band and your chat bubble: a soft blue glow. No other shadows |
| Section stripe | 4 px top border in the section accent on module cards; 5 px left bar on page headers |

### 3.5 Icons

Material Symbols only (`:material/name:`), never emoji. Each icon appears with a text label.

| Place | Icon |
|---|---|
| App / Home | `location_city` / `home` |
| Bill Comparison | `receipt_long` |
| Report an issue | `report` |
| Incentive Finder | `savings` |
| Incentive live search | `travel_explore` |
| Equipment Advisor | `schedule` |
| City section | `apartment` |
| Report a street problem (RanchoFix) | `construction` |
| Recycling helper (RanchoGreen) | `recycling` |
| Permit helper (RanchoPermit) | `assignment` |
| Grant navigator (RanchoGrant) | `volunteer_activism` |
| Add a photo | `photo_camera` |
| Checklist download | `download` |
| Assistant avatar | `support_agent` · User avatar: `person` |
| Emergency | `warning` · phone links `call` |
| Estimate / preliminary label | `info` |
| Success / receipt | `check_circle` |
| Start over | `restart_alt` |
| Official link | `open_in_new` |

## 4. How we style Streamlit (the rules)

Three layers, in this order. Use the first layer that can do the job.

| Layer | What | Where | Rule |
|---|---|---|---|
| **1. Theme** | Colors, font, radius, borders, sidebar, chart and dataframe colors | `.streamlit/config.toml` | Everything the theme supports goes here (§10) |
| **2. Shared stylesheet** | Cards, stripes, emergency panel, receipt, hero, header band, number styling | `app/components/style.py` (one `_CSS` string injected once per run with `st.html`) | CSS may target **only** `.st-key-<key>` containers (created with `st.container(key=...)`) and our own `ca-` classes. Uses the tokens from §3 |
| **3. Components** | Reusable functions that draw a piece of UI | `app/components/*.py` | Pages call components. **Pages never contain CSS, `<style>` or inline `style=`** |

**Forbidden:** targeting Streamlit's internal classes or test IDs (`.css-…`, `.e1…`, `[data-testid=…]`, `.block-container`, `.stButton`), `!important`, unsafe HTML with user text (always escape user input, NFR-SEC-05), CSS in `app/views`.
Why: internal class names change between Streamlit releases and break silently. Keyed containers are a stable public feature, so the look survives upgrades.

Key naming: `snake_case` for one-off containers (`site_header`, `emergency_panel`) and `kind-variant-id` for repeated ones (`card-smud-bill`, `program-ev_charger_rebate`). Use `[class*="st-key-card-"]` selectors for repeated ones.

## 5. Component library (`app/components`)

| Component | Function (suggested) | Look | Used on |
|---|---|---|---|
| **App header band** | `app_header(section)` | `header-gradient` band, white app name with an amber dot, `#BFDBFE` section label ("SMUD" / "Rancho Cordova"), 14 px radius, soft blue glow | Every page (CORE-01) |
| **Page header** | `page_header(title, subtitle, icon, section)` | Compact: icon + H1 + one-line muted subtitle, 5 px left bar in the section accent, no card | Every page |
| **Module card** | `module_card(title, desc, icon, page, section, badge=None)` | White card, accent top stripe, icon tile, title, one line, full-width secondary button "Open" or "Coming soon" badge | Home |
| **Safety strip** | `safety_strip()` | `danger-bg`, left 6 px `danger` border, `warning` icon, "Power line down or sparking? Stay 35 ft away and call 911." + link | Home, Report Issue intro |
| **Chat panel** | `chat_panel(module_key, start, respond, placeholder=, render_block=, uses_llm=, disclaimer=)` | Open layout (§7): Start over + progress caption, borderless auto-scrolling conversation (assistant = avatar + plain text; you = blue bubble on the right), chips, input in the page flow, one-line disclaimer | All chat modules (CORE-06); City pages pass `disclaimer=CITY_CHAT_DISCLAIMER` (CITY-007) |
| **Quick-reply chips** | inside chat panel, `st.pills` | Pill-shaped, `primary` when selected; multi-select steps add a primary "Send" button | Enum steps |
| **Confirm card** | `confirm_card(rows)` | White card, `primary` left border, title "Please check your report", two-column label/value rows (labels muted), chips "Submit report" (primary) and "Change something" | Report Issue |
| **Case receipt** | `case_receipt(case)` | `success-bg` card, `check_circle`, "Report saved", case ID large monospace with copy, timestamp, official form link button, demo disclaimer | Report Issue |
| **Emergency panel** | `emergency_panel(kind)` | Full-width `danger-bg` card, 6 px `danger` left border, H2 "Stay safe: move at least 35 feet away", numbered instructions, phone list as large tappable `tel:` links (≥ 44 px high, 911 first and bold), official links, "Start over" | Report Issue (replaces the chat input) |
| **Result metrics** | native `st.metric(..., border=True)` in columns | Tabular numbers, delta colored by meaning with a text label ("12% above average") | Bill, Equipment |
| **Comparison chart** | `bill_comparison_chart(data)` | Horizontal bars, chart palette §3.2, labeled values, no gridline clutter, "You" bar first | Bill |
| **Program card** | `program_card(program)` | White card, name, amount range chip (`$min–$max`), **Preliminary** warning chip, 2–3 eligibility bullets, expander "How to apply" (steps, documents, deadline), link button "Official page" with `open_in_new` | Incentive Finder |
| **Search result row** | `search_hit(hit)` | Title link, one-line snippet, muted "smud.org" source label | Incentive Finder, Live search |
| **Estimate label** | `estimate_note(text)` | Small amber chip (`#FEF3C7` fill, `#92400E` text) "Estimate" or "Preliminary" + caption | All results |
| **Disclaimer footer** | `page_footer()` / `disclaimer_footer()` | `surface-muted` box, 14 px muted text, `info` icon, three lines from §9.3. Skipped on chat pages, which show `chat_disclaimer()` under the input | Pages without chat |
| **Setup needed card** | `setup_needed(missing)` | Neutral card with `settings` icon, names the missing setting and the steps to fix it | When `OPENAI_API_KEY` is missing |
| **Coming soon panel** | `coming_soon(title, link=None)` | Muted card, `schedule` icon, one line, optional official link | City pages, pole graffiti |
| **Data vintage caption** | `data_vintage()` / `data_freshness(last_updated)` | `st.caption` "Data last updated: Jul 14, 2026". City pages: "Data last refreshed: Nov 27, 2026" with an `info` icon and a tooltip (`help=`) saying the data was copied from official pages on that date, may have changed, and to check the official page | Home, results, every City page (doc 04 §3.3) |
| **Photo input** | `photo_input(key)` (`app/components/photo.py`) | Expander "Add a photo" with `photo_camera` icon; tabs **Take photo** (`st.camera_input`) / **Upload photo** (`st.file_uploader`); small preview; caption "Please don't include faces or license plates." Sits above the chat | RanchoFix, RanchoGreen (CITY-003) |
| **City receipt** | `city_receipt(id, lines)` | Same look as Case receipt; label "Demo reference number", the RCC- ID in monospace, department, link button "Rancho Cordova Connect", and the City receipt disclaimer (§9.3) | RanchoFix (CITY-005) |
| **Answer card** | `answer_card(title, badge, lines, links)` | White card, `accent-city` left border, a badge (bin, "Permit likely required", "Likely eligible") shown with icon **and** words, short lines, official link buttons | RanchoGreen, RanchoPermit, RanchoGrant |
| **Checklist** | `checklist(items, key, download_name)` | `st.checkbox` per item (state per page key), then `st.download_button` (`download` icon) that saves the list as a `.md` file | RanchoPermit, RanchoGrant |

## 6. Layout and information architecture

### 6.1 Sitemap and navigation

```
Sidebar (navy, st.navigation)
├── Home
├── SMUD
│   ├── Bill comparison
│   ├── Report an issue
│   ├── Incentive finder
│   ├── Incentive live search
│   └── Equipment advisor
└── Rancho Cordova (doc 04)
    ├── Report a street problem      (RanchoFix, base app)
    ├── Recycling helper             (RanchoGreen, base app)
    ├── Permit helper                (RanchoPermit, student; coming soon until built)
    └── Grant navigator              (RanchoGrant, student; coming soon until built)
```

- Navigation in the sidebar; on mobile Streamlit collapses it to a menu button.
- Section labels are nouns; page names are short verbs or nouns in sentence case.

### 6.2 Page layout

`layout="centered"` (decision D4) for a readable column, which suits chat. Every page follows the same order:

1. App header band
2. Page header (icon, title, one-line subtitle)
3. Optional intro: one sentence plus an expander "What can I ask?" (never a wall of text)
4. Main area (chat panel, or results)
5. Disclaimer footer

Home uses a two-column card grid (stacks to one column on phones).

## 7. Chat design (all chat modules)

| Rule | Requirement |
|---|---|
| Layout | Open, like claude.ai / ChatGPT. Top to bottom: Start over · conversation · chips · input · one-line disclaimer. **No box** around the conversation |
| Transcript | A borderless area that auto-scrolls to the newest message. Once the conversation is long enough to scroll it has a fixed height (`TRANSCRIPT_HEIGHT` in `chat.py`); a short one (just the greeting) uses its natural height, so there is no empty gap |
| Question vs answer | Assistant replies: plain text with the assistant avatar, no bubble, left side (reads like an article; result cards render inside). Your messages: solid `primary` bubble with white text, right side, no avatar, shown as escaped plain text. Position AND color differ (never color alone) |
| Input and disclaimer | The input sits in the page flow (inside a container, not pinned) so the one-line disclaimer (`CHAT_DISCLAIMER`) can sit right under it; chat pages skip the big footer box |
| Greeting | Assistant speaks first: one friendly sentence on what it can do + suggestion chips (the demo starters in doc 01) |
| One question per turn | Max 2–3 short sentences per assistant message; one question, ending in "?" |
| Chips | Every enum, yes/no, skip and confirm step offers chips. Typing still works. A chip click is the same as typing that answer |
| Skip | Optional steps always show "Skip"; skipping is accepted the first time |
| Progress | Long flows show a muted caption "Step 4 of ~13"; never a progress bar that jumps backwards |
| Thinking | While the LLM runs: `st.status(":shimmer[Thinking]", type="compact")` or `st.spinner`; input uses `submit_mode="disable"` |
| Rich answers | Results (metrics, chart, program cards, receipt) render **inside** the assistant message so the conversation reads top to bottom |
| Errors | Soft and specific: "I didn't catch that ZIP. Is it 95814?" Never field names, stack traces or red dumps |
| Language | Plain words: "pole number (if you can see it)" not `ud_number`; "Is this on private or public property?" not `property_type` |
| Start over | Always visible; asks nothing, just resets that module |
| Emergency | Chat input is hidden; only the emergency panel and "Start over" remain |

## 8. Screen requirements

Each screen must work at **desktop 1280 px** and **phone 390 px**, in all listed states.

### S0 App shell
Navy sidebar navigation, app header band, disclaimer footer on every page.

### S1 Home
- Hero card (white, accent stripe): "Your civic helper for energy and city services", one-line purpose, demo note.
- Safety strip.
- "SMUD tools" heading + 5 module cards (2-column grid). "Rancho Cordova" heading + 4 City cards (built pages open; others show "Coming soon"), CITY-001.
- Data vintage caption.

### S2 Bill comparison
- Expander "Have a PDF bill? Upload it" with `st.file_uploader` (PDF only) above the chat.
- Chat panel with starter chip.
- **States:** greeting · collecting · PDF read (assistant shows extracted values for confirmation) · scanned PDF (soft message) · out of territory · results (3 metric tiles: your cost per kWh, vs ZIP, vs similar homes; comparison chart; 2–3 sentence summary; privacy note; Estimate label) · ZIP group too small (says so, still shows other comparisons).

### S3 Report an issue
- Safety strip under page header (before the chat starts).
- Chat panel with chips: "Streetlight out", "Power theft", "Power line down", "Something else".
- **States:** greeting · collecting (with progress caption) · confirm card · submitted (case receipt) · **emergency** (emergency panel replaces chat input; nothing else competes for attention) · out of territory (soft message + lookup link) · pole graffiti coming soon · setup needed (LLM missing; rule-based path still works if built).

### S4 Incentive finder
- Chat panel with starter chip. Results: "Programs that may fit" (program cards, best match first, max 5 then "Show more") + "From smud.org" (search result rows).
- **States:** collecting · results · no catalog match (suggest live search) · live results unavailable note · out of territory.

### S5 Incentive live search
- Chat panel. Assistant answer in plain English, then result rows, then "See all results on smud.org" link.
- **States:** searching · results · empty (fallback message + rebates link) · search failed.

### S6 Equipment advisor
- Chat panel with appliance chips (multi-select) and "Do you run them weekdays 5–8 PM?" yes/no chips.
- Results: peak-window note card, table (appliance, peak $/hr, off-peak $/hr, monthly savings) with currency formatting, total savings metric, Estimate label.

### S7 City coming soon
Page header with `accent-city`, coming-soon panel "<Feature> is on the way." Used by any City page whose stories are not built yet.

### S9 Report a street problem (RanchoFix, doc 04 §4)
- Photo input above the chat; greeting chips "Pothole", "Sidewalk", "Graffiti", "Illegal dumping", "Something else".
- **States:** greeting · photo read ("This looks like a pothole. Is that right?") · choose category · collecting (progress caption) · review card (with photo thumbnail, "Edit description") · receipt (City receipt) · emergency (emergency panel, 911 + Public Works 24-hour line) · outside City (soft message + County / Sacramento 311) · photo refused (content check).

### S10 Recycling helper (RanchoGreen, doc 04 §5)
- Photo input above the chat; chips "Pizza box", "Battery", "Old phone", "Plastic bag".
- **States:** answer card (bin badge with icon + words, tip, data date) · choose bin · safety note first (dangerous items) · drop-off list (name, address, hours, `tel:` link).

### S11 Permit helper (RanchoPermit, doc 04 §6)
- Chat only. **States:** greeting · question with chips · answer card ("Permit likely required" / "Likely no permit" / "Depends") · checklist with download · project not listed (Permit Services contact card) · confirm line on every answer.

### S12 Grant navigator (RanchoGrant, doc 04 §7)
- Chat only. **States:** greeting · eligibility questions · result card ("Likely eligible" / "Likely not eligible" / "Check with City staff" + reasons) · matching programs · checklist with download · deadlines card (days left, or "last cycle closed") · draft proposal (editable text area + download, labeled "Draft").

### S8 System states (all pages)
Setup needed card · generic error ("Something went wrong. Please try again." + Start over) · loading (compact status) · toast for small confirmations (e.g. "Report saved").

## 9. Content and tone

### 9.1 Voice
Friendly, calm, short. "Thanks! What kind of light is it?" Not "Please specify the light type field."

### 9.2 Words
- Buttons and chips are verbs or answers: "Submit report", "Start over", "Skip", "Yes", "No".
- Same words everywhere: *Estimate*, *Preliminary*, *Report*, *Case number*.
- All copy and examples must be suitable for all ages (training groups may include minors).

### 9.3 Disclaimers (exact text)
Pages without chat (Home, City) show the full footer box:
- "Educational prototype for SMUD demonstration and cohort learning. Not official SMUD or City software."
- "Estimates and preliminary eligibility only."
- "Reports are saved on this computer for the demo and are **not** sent to SMUD."

Chat pages show one line under the input instead (`CHAT_DISCLAIMER` in `layout.py`):
"Educational demo. Not official SMUD or City software. Estimates only; reports aren't sent to SMUD."

City chat pages use `CITY_CHAT_DISCLAIMER` (CITY-007):
"Educational demo. Not official City of Rancho Cordova software. Demo reference numbers are not real and nothing is sent to the City."

City receipt (RanchoFix): "This is not a real City number. Your request was saved on this computer for the demo and was **not** sent to the City. To report it for real, use Rancho Cordova Connect."

Permit and grant answers end with: "Preliminary information only. Confirm with the City before you start or apply."
Results still carry their own Estimate / Preliminary label.

## 10. Theme configuration and stylesheet

The tokens in §3 are implemented in exactly two files. They are the reference; this document
does not copy them, so the two can't drift apart.

| File | What it holds |
|---|---|
| `.streamlit/config.toml` | Theme: primary, page and surface colors, font, radii, named badge colors, chart and table colors, the deep navy sidebar set. Each line names its token |
| `app/components/style.py` | The shared CSS: header gradient, page header bar, cards, chat bubbles, chips, emergency panel, receipt, disclaimer. Keyed selectors only (§4) |

To change a color: update the §3.2 table (with its contrast ratio), then `config.toml` or
`style.py`. Check contrast with the snippet in the PR checklist (§12).

## 11. Accessibility and responsiveness

- **WCAG 2.1 AA:** 4.5:1 for text, 3:1 for large text, icons and control borders (all §3.2 tokens comply; keep it that way).
- Never color alone: deltas say "above" / "below", states have an icon **and** a word.
- Keyboard: everything reachable by Tab; visible focus (Streamlit's focus ring in `primary`; never remove it).
- Touch targets ≥ 44 × 44 px; phone numbers are `tel:` links.
- Breakpoints to test: 390 px, 768 px, 1280 px. No horizontal scrolling; columns stack.
- No animations beyond Streamlit's own; no balloons or confetti.
- Charts have a text summary next to them (screen readers can't read the chart).

## 12. UI checklist for every pull request

- [ ] Uses only components from §5 and tokens from §3; no new colors or fonts
- [ ] No CSS, `<style>` or inline `style=` in `app/views`; new CSS only in `style.py` with keyed selectors
- [ ] Page header, disclaimer footer, and correct section accent present
- [ ] Chat rules in §7 followed (one question per turn, chips, skip, soft errors, Start over)
- [ ] Every number from an estimate has an Estimate / Preliminary label
- [ ] Material Symbols icons with text labels; no emoji icons
- [ ] Checked at 390 px and 1280 px; screenshots attached to the PR
- [ ] Text contrast checked for any new color pairing

## 13. Streamlit constraints (what we can't do)

| Constraint | What we do instead |
|---|---|
| No true top navigation bar | Navy sidebar + app header band component |
| Chat bubbles can't be restyled safely (internal classes) | Your messages don't use `st.chat_message` at all: a keyed container styled in `style.py`. Assistant messages keep Streamlit's plain look |
| The page does not scroll to new content after a rerun | Transcript in a container with `autoscroll=True` and a fixed height once it is long (§7) |
| A top-level `st.chat_input` is pinned to the screen bottom, so later content lands between chat and input | Put the input inside a container (page flow) and draw the disclaimer after it (§7) |
| Every interaction reruns the script | Keep chat state in `st.session_state`; chips via `st.pills` |
| `layout` is set once per app | One `centered` layout for all pages |
| Hover-only effects aren't reliable on touch | Never hide information behind hover |
