# 02 - UI / UX Requirements (all features)

| | |
|---|---|
| **Applies to** | **Every page**: shared shell, all SMUD modules, and all future City features (doc 04). City stories must reuse these tokens and components, not create new ones |
| **Audience** | Trainer and students building pages; anyone reviewing a UI pull request |
| **Related docs** | [00 Consolidated](00-consolidated-requirements.md) · [01 SMUD Stories](01-smud-features-user-stories.md) · [03 Non-functional](03-non-functional-requirements.md) · [04 City](04-city-features-placeholder.md) |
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

**Minimal / Swiss, civic flavor:** white cards on a very light slate page, a deep navy sidebar, one blue for actions, clear type hierarchy, sharp but soft shadows, no decorative imagery.

**Avoid (from the design-system output):** ornate decoration, low contrast, motion effects, purple or pink "AI" gradients, emoji used as icons.

### 3.2 Color tokens

Use token names in code comments and CSS. Never type a new hex value in a page.

| Token | Hex | Use | Contrast |
|---|---|---|---|
| `ink` | `#0F172A` | Body text, sidebar background, header band | 17.1:1 on `bg` |
| `text-muted` | `#475569` | Captions, secondary text, chart "benchmark" bars | 7.6:1 on white |
| `bg` | `#F8FAFC` | Page background | — |
| `surface` | `#FFFFFF` | Cards, chat panel, inputs | — |
| `surface-muted` | `#F1F5F9` | Disclaimer strip, read-only summary rows | — |
| `border-subtle` | `#E2E8F0` | Card borders (decorative) | — |
| `border-control` | `#8392A6` | Input and widget borders (must be ≥ 3:1) | 3.2:1 on white |
| `primary` | `#0369A1` | Buttons, links, active chip, focus ring | 5.9:1 on white; white text on it 5.9:1 |
| `primary-dark` | `#075985` | Text on `primary-tint` | 6.6:1 on tint |
| `primary-tint` | `#E0F2FE` | Selected chip background, info highlight | — |
| `success` / `success-bg` | `#047857` / `#ECFDF5` | Case submitted, "below average" good news | 5.2:1 on its bg |
| `warning` / `warning-bg` | `#B45309` / `#FFFBEB` | Estimate labels, "above average", out-of-territory | 4.8:1 on its bg |
| `danger` / `danger-bg` | `#B91C1C` / `#FEF2F2` | Emergency panel, blocking errors | 5.9:1 on its bg; white on `danger` 6.5:1 |
| `accent-smud` | `#0F766E` | SMUD section accent (card top stripe, icon tile) | 5.5:1 on white |
| `accent-city` | `#4338CA` | City section accent | 7.9:1 on white |

**Sidebar (navy) set:** background `#0F172A`, secondary `#1E293B`, text `#E2E8F0` (14.5:1), muted `#94A3B8` (7.0:1), active/primary `#7DD3FC` (10.7:1), border `#334155`.

**Chart colors (categorical, in this order):** `#0369A1` (you), `#0F766E` (ZIP average), `#475569` (similar homes), `#B45309` (service area), `#4338CA`, `#B91C1C`. All are ≥ 3:1 on white.

Light theme only for the first release. Dark theme is out of scope.

### 3.3 Typography

| Item | Value |
|---|---|
| Font | **Atkinson Hyperlegible** (Google Fonts, weights 400 and 700) for body and headings. Built for readability; recommended for government and accessibility-critical sites. Falls back to the system sans-serif offline |
| Scale | H1 32px/700 · H2 24px/700 · H3 20px/700 · body 16px/400 · small 14px. **Nothing below 14px** |
| Line height | 1.5 for body text |
| Numbers | Money, kWh, case IDs use `font-variant-numeric: tabular-nums` (set in `style.py` for `ca-num`) so columns line up |
| Case ID | Shown in monospace (`st.code` or `ca-mono`) so it is easy to read aloud and copy |
| Casing | Sentence case everywhere ("Report an issue", not "Report An Issue") |

### 3.4 Spacing, radius, elevation

| Item | Value |
|---|---|
| Spacing scale | 4, 8, 12, 16, 24, 32, 48 px. Card padding 16 px (mobile) / 24 px (desktop). Gap between cards 16 px |
| Radius | Controls and chips 8 px (`baseRadius`) · cards and panels 12 px · pills fully rounded |
| Shadow (one level only) | `0 1px 2px rgba(15,23,42,.06), 0 1px 3px rgba(15,23,42,.10)` on cards. No other shadows |
| Section stripe | 4 px top border in the section accent on module cards and page headers |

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
| City section (placeholder) | `apartment` |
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

**One approved exception:** `[class*="st-key-msg-"] [data-testid="stChatMessage"] { background: transparent; }` in `style.py`, so our question/answer bubble colors (§7) show through Streamlit's default grey. It only clears a background inside our own keyed wrappers; if a Streamlit upgrade breaks it, bubbles fall back to the default look, nothing else. Do not add more.

Why: internal class names change between Streamlit releases and break silently. Keyed containers are a stable public feature, so the look survives upgrades.

Key naming: `snake_case` for one-off containers (`site_header`, `emergency_panel`) and `kind-variant-id` for repeated ones (`card-smud-bill`, `program-ev_charger_rebate`). Use `[class*="st-key-card-"]` selectors for repeated ones.

## 5. Component library (`app/components`)

| Component | Function (suggested) | Look | Used on |
|---|---|---|---|
| **App header band** | `render_app_header(section)` | Navy band (`ink`), white app name + small section label ("SMUD" / "Rancho Cordova"), 12 px radius, 16–24 px padding | Every page (CORE-01) |
| **Page header** | `render_page_header(title, subtitle, icon, section)` | Icon tile (40 px, accent tint) + H1 + one-line muted subtitle, accent stripe | Every page |
| **Module card** | `module_card(title, desc, icon, page, section, badge=None)` | White card, accent top stripe, icon tile, title, one line, full-width secondary button "Open" or "Coming soon" badge | Home |
| **Safety strip** | `safety_strip()` | `danger-bg`, left 6 px `danger` border, `warning` icon, "Power line down or sparking? Stay 35 ft away and call 911." + link | Home, Report Issue intro |
| **Chat panel** | `chat_panel(module_key, handler, suggestions, placeholder)` | Native `st.chat_message` with assistant/user avatars (§3.5), chips under the latest assistant message, `st.chat_input` pinned at bottom, "Start over" tertiary button at top-right of panel, progress caption | All SMUD modules (CORE-06) |
| **Quick-reply chips** | inside chat panel, `st.pills` | Rounded, `primary-tint` when selected, max ~6 per row; "Skip" and "I don't know" chips use neutral style | Enum steps |
| **Confirm card** | `confirm_card(rows)` | White card, `primary` left border, title "Please check your report", two-column label/value rows (labels muted), chips "Submit report" (primary) and "Change something" | Report Issue |
| **Case receipt** | `case_receipt(case)` | `success-bg` card, `check_circle`, "Report saved", case ID large monospace with copy, timestamp, official form link button, demo disclaimer | Report Issue |
| **Emergency panel** | `emergency_panel(kind)` | Full-width `danger-bg` card, 6 px `danger` left border, H2 "Stay safe: move at least 35 feet away", numbered instructions, phone list as large tappable `tel:` links (≥ 44 px high, 911 first and bold), official links, "Start over" | Report Issue (replaces the chat input) |
| **Result metrics** | native `st.metric(..., border=True)` in columns | Tabular numbers, delta colored by meaning with a text label ("12% above average") | Bill, Equipment |
| **Comparison chart** | `bill_comparison_chart(data)` | Horizontal bars, chart palette §3.2, labeled values, no gridline clutter, "You" bar first | Bill |
| **Program card** | `program_card(program)` | White card, name, amount range chip (`$min–$max`), **Preliminary** warning chip, 2–3 eligibility bullets, expander "How to apply" (steps, documents, deadline), link button "Official page" with `open_in_new` | Incentive Finder |
| **Search result row** | `search_hit(hit)` | Title link, one-line snippet, muted "smud.org" source label | Incentive Finder, Live search |
| **Estimate label** | `estimate_note(text)` | Small `warning` chip "Estimate" or "Preliminary" + caption | All results |
| **Disclaimer footer** | `disclaimer_footer()` | `surface-muted` strip, 14 px muted text, `info` icon, three demo lines from §9.3 | Every page bottom |
| **Setup needed card** | `setup_needed(missing)` | Neutral card with `settings` icon, names the missing setting and the steps to fix it | When `OPENAI_API_KEY` is missing |
| **Coming soon panel** | `coming_soon(title, link=None)` | Muted card, `schedule` icon, one line, optional official link | City pages, pole graffiti |
| **Data vintage caption** | `data_vintage()` | `st.caption` "Data last updated: Jul 14, 2026" | Home, results |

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
└── Rancho Cordova
    └── City services (coming soon)   ← replaced by real pages from doc 04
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
| Transcript | Messages sit in a fixed-height scroll box (`TRANSCRIPT_HEIGHT` in `chat.py`) that auto-scrolls to the newest message; chips sit right under it, above the input, so the latest question and its answers are always on screen without scrolling the page |
| Question vs answer | Assistant messages: white card, 4 px `primary` left edge, left side. User messages: `primary-tint` bubble with a light-blue border, right side. Position AND color differ (never color alone) |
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
- "SMUD tools" heading + 5 module cards (2-column grid). "Rancho Cordova" heading + 1 coming-soon card.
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

### S7 City placeholder
Page header with `accent-city`, coming-soon panel "City services are on the way." Replaced by doc 04 screens; those screens must use this document.

### S8 System states (all pages)
Setup needed card · generic error ("Something went wrong. Please try again." + Start over) · loading (compact status) · toast for small confirmations (e.g. "Report saved").

## 9. Content and tone

### 9.1 Voice
Friendly, calm, short. "Thanks! What kind of light is it?" Not "Please specify the light type field."

### 9.2 Words
- Buttons and chips are verbs or answers: "Submit report", "Start over", "Skip", "Yes", "No".
- Same words everywhere: *Estimate*, *Preliminary*, *Report*, *Case number*.
- All copy and examples must be suitable for all ages (training groups may include minors).

### 9.3 Disclaimers (exact text, shown in the footer and on every result)
- "Educational prototype for SMUD demonstration and cohort learning. Not official SMUD or City software."
- "Estimates and preliminary eligibility only."
- "Reports are saved on this computer for the demo and are **not** sent to SMUD."

## 10. Theme configuration (`.streamlit/config.toml`)

CORE-07 must set at least the following (values from §3):

```toml
[theme]
base = "light"
primaryColor = "#0369A1"
linkColor = "#0369A1"
backgroundColor = "#F8FAFC"
secondaryBackgroundColor = "#FFFFFF"
textColor = "#0F172A"
borderColor = "#8392A6"
font = "'Atkinson Hyperlegible':https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&display=swap"
baseFontSize = 16
headingFontSizes = ["32px", "24px", "20px", "16px", "14px", "14px"]
headingFontWeights = [700, 700, 700, 700, 700, 700]
baseRadius = "8px"
metricValueFontWeight = 700
linkUnderline = false

redColor = "#B91C1C"
orangeColor = "#B45309"
yellowColor = "#B45309"
greenColor = "#047857"
blueColor = "#0369A1"
violetColor = "#4338CA"
grayColor = "#475569"

chartCategoricalColors = ["#0369A1", "#0F766E", "#475569", "#B45309", "#4338CA", "#B91C1C"]
dataframeHeaderBackgroundColor = "#F1F5F9"
dataframeHeaderTextColor = "#0F172A"
dataframeBorderColor = "#E2E8F0"

[theme.sidebar]
backgroundColor = "#0F172A"
secondaryBackgroundColor = "#1E293B"
textColor = "#E2E8F0"
linkColor = "#7DD3FC"
primaryColor = "#7DD3FC"
borderColor = "#334155"
codeBackgroundColor = "#1E293B"
codeTextColor = "#E2E8F0"

[client]
showErrorDetails = "none"
toolbarMode = "minimal"
```

Starter for `style.py` (extend only with keyed selectors):

```css
[class*="st-key-card-"], .st-key-confirm_card, .st-key-hero {
  background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 12px;
  padding: 24px; box-shadow: 0 1px 2px rgba(15,23,42,.06), 0 1px 3px rgba(15,23,42,.10);
}
[class*="st-key-card-smud-"] { border-top: 4px solid #0F766E; }
[class*="st-key-card-city-"] { border-top: 4px solid #4338CA; }
.st-key-site_header { background: #0F172A; border-radius: 12px; padding: 16px 24px; }
.st-key-site_header p, .st-key-site_header h1 { color: #FFFFFF; }
.st-key-emergency_panel { background: #FEF2F2; border-left: 6px solid #B91C1C; border-radius: 12px; padding: 24px; }
.st-key-case_receipt { background: #ECFDF5; border-left: 6px solid #047857; border-radius: 12px; padding: 24px; }
.st-key-disclaimer { background: #F1F5F9; border-radius: 8px; padding: 12px 16px; }
.ca-num  { font-variant-numeric: tabular-nums; }
.ca-tel  { display: inline-block; min-height: 44px; line-height: 44px; font-size: 20px; font-weight: 700; color: #B91C1C; }
@media (max-width: 640px) { [class*="st-key-card-"], .st-key-emergency_panel { padding: 16px; } }
```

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
| Chat bubbles can't be restyled safely (internal classes) | Wrap each message in a keyed container and style the wrapper; one documented exception clears the inner grey fill (§4) |
| The page does not scroll to new content after a rerun | Transcript in a fixed-height container with `autoscroll=True` (§7) |
| Every interaction reruns the script | Keep chat state in `st.session_state`; chips via `st.pills` |
| `layout` is set once per app | One `centered` layout for all pages |
| Hover-only effects aren't reliable on touch | Never hide information behind hover |
