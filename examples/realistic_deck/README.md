# Realistic design deck — PPTX intake test (SYNTHETIC)

`source.pptx` is a 33-slide General Design deck for a **fictional** company (Northwind Cosmetics) and
**fictional** systems (ERP-X, EventHub, GateOne, WMS-North, BankLink, WebShop). No real client data.
It reproduces what real decks contain, so that the PPTX intake can be checked against it: what it
**must** extract, and what it **cannot** extract and must report as a gap rather than invent.

- Built by `tools/build_realistic_deck.py` (python-pptx, developer-only). The build is byte-reproducible:
  fixed core properties, fixed workbook date, archive and embedded workbook rewritten with fixed timestamps
  and stored members, PNG pictures in stored deflate blocks: no byte depends on the zlib build. The pin is
  for python-pptx 1.0.2 and xlsxwriter 3.3.1 (`TOOLCHAIN` in the builder); other versions may write other XML.
  python-pptx cannot create Office 2016 `chartex` charts: the builder injects a minimal waterfall part
  (`ppt/charts/chartEx1.xml`, its frame on slide 21, relationship and content type) from fixed strings (`CHARTEX_*`).
  Pinned SHA-256: `a69be80b662552dbaaa06702d9cff62c969172f049c0b92e9b1e895b0ff1e759`.
- `assessment.json`: one human-curated claim per trap, with the status the evidence review must give.
- Mirrored in `iaf/fixtures/realistic_deck/` (packaged; accepted by the synthetic-only Studio preview).
- Checked by `tests/test_realistic_deck.py`.

Slide numbers below are the numbers PowerPoint shows (the order of the presentation's slide list).

## Trap slides and expected behaviour

| Slide | Trap | MUST be extracted | CANNOT be extracted (reported, never invented) |
|---:|---|---|---|
| 1 | Cover; master and layout carry their own footer/banner text | title, subtitle lines | master footer `Northwind Cosmetics - SYNTHETIC deck - master footer text`, layout banner: listed under *master or layout text* |
| 2 | Executive summary authored last and **moved** to position 2 (its part is `slide33.xml`) | `MOVED-SLIDE: ...` **as slide 2** | — |
| 3 | Agenda bullets | all bullets | — |
| 4 | Table (interface inventory) | every cell, row by row | — |
| 5 | Body text + **speaker notes** | body text | notes are not evidence text: quote from notes = `QUOTE_NOT_FOUND`; notes appear in the document index under `[notes]` **of slide 5** |
| 6 | Grouped shapes, nested group | `GROUP: ...`, both `NESTED GROUP: ...` | — |
| 7 | SmartArt-like process (chevrons in a group, connector without text) | `STEP 1..4` | — |
| 8 | **Chart** (title, categories, series) | slide title; `CHART-TITLE`, `CHART-CATEGORY`, `CHART-SERIES` and the values **read from the chart's data cache** (`ppt/charts/chart1.xml`), as a separate unit: `[chart] chart: <title> \| <series>: <category>=<value>; ...` in the document index, never in the shape text | the embedded workbook (not opened); a chart without cached data would be counted as `chart` with status `CHART_CACHE_MISSING` |
| 9 | **Hidden** slide | its text (hidden slides are extracted) | flagged `hidden` |
| 10 | **Text inside an image** (screenshot `ERP-X -> EVENTHUB / TOPIC ORDERS V2`) | slide title only | image text: counted as `picture`; a text quote of it = `QUOTE_NOT_FOUND`; a `visual` evidence = `VISUAL_REVIEW_REQUIRED` |
| 11 | Picture with **alt text** | slide title only | alt text `ALT-TEXT: ...`: counted as `alt_text` |
| 12, 13 | **Duplicated title** `Error handling` | both, each on its own slide number | — |
| 14 | **Very long list** (120 bullets, ~11 000 characters) | full text for evidence checks (last bullet included) | Studio preview truncates at 5 000 characters (`truncated: true`), document index at 6 000 (`truncated_units`) |
| 15 | **Non-ASCII**: é, ü, ß, ≤, 中文, emoji, NFKC (`ﬁ`, full-width `ＳＦＴＰ`) | all, NFKC + case-folded | — |
| 16 | **Hyperlink** | link text | the URL |
| 17 | Decorative picture only, **no text** | — | flagged *no text*, `picture` |
| 18 | **Blank** slide | — | flagged *no text* |
| 19 | Word split across two formatting runs (`Event`**`Hub`**, `ERP-`**`X`**) | `eventhub`, `erp-x` as one word | — |
| 20 | Line break inside a paragraph | both lines, separated by a space | — |
| 21 | Slide-number field + speaker notes + **chartex waterfall** (v1.31) | field text (its **cached** value, here a stale `20`); the waterfall's title, series, categories and values **read from the `cx:chartData` cache** of `ppt/charts/chartEx1.xml`, with the display text of the `#,##0` format code next to each raw value: `[chart] chart: cx-title daily order backlog bridge \| cx-series orders: cx-category opening backlog=10000 (10,000); ...` | notes: as slide 5 |
| 22 | Table with merged and empty cells | non-empty cells | — |
| 23 | Empty layout placeholder | title | the layout prompt text (never slide content) |
| 24 | Text box **outside the slide area** | extracted and quotable (nobody sees it on screen) | v1.31: warned `text_off_slide` (inventory, *Text probably not visible on the slide* in `REVIEW.md`, preview badge) |
| 25 | **White-on-white** text | extracted and quotable (invisible on screen) | v1.31: warned `text_invisible_color` (white run on the master background `bg1` resolved through the theme) |
| 26 | Shapes with labels, arrow | labels | — |
| 27 | Table next to a **chart** (no title) | table cells; chart series and values from the data cache (`[chart] chart \| ...`) | — |
| 28 | Design declarations (pipe-separated lines) | all | — |
| 29 | Section header | title | — |
| 30 | Glossary table with CJK | cells | — |
| 31 | Second **hidden** slide contradicting slide 28 | its text | flagged `hidden`; the evidence report names the claim citing it |
| 32 | Picture + text | text | `picture` |
| 33 | Closing slide | text | — |

## Expected evidence-review statuses (`assessment.json`)

`QUOTE_PRESENT`: table-cell, grouped-shape, chart-title, hidden-declaration, visible-declaration, split-runs,
non-ascii, cjk-table, moved-slide, long-list-tail. `QUOTE_NOT_FOUND`: notes-only, image-text, alt-text,
master-footer. Since charts are read from their data cache, chart-title moved from `QUOTE_NOT_FOUND` to
`QUOTE_PRESENT`: its evidence carries `found_in: chart` and `REVIEW.md` shows `QUOTE_PRESENT (chart data)`
(a quotation must lie entirely in the slide's shape text or entirely in one chart's text). `VISUAL_REVIEW_REQUIRED`: image-visual. The `distribution` control is
`CONFLICTING_DECLARATIONS` (visible slide 28 against hidden slide 31); the review is `REVISION_REQUIRED`.
v1.31: chartex-raw (`CX-CATEGORY closing backlog=12000`) and chartex-formatted (`opening backlog=10000 (10,000)`)
are `QUOTE_PRESENT` with `found_in: chart` (a quotation may use the raw or the displayed value, both are in the chart
text); off-slide-text (slide 24) and white-text (slide 25) are `QUOTE_PRESENT` (the text stays quotable) and are named
under *Text probably not visible on the slide*; hidden-declaration carries `on_hidden_slide: true` and is shown
`QUOTE_PRESENT (hidden slide)`.
`REVIEW.md` ends with a *Source content not read by the intake* section listing slides 5, 9, 10, 11,
17, 18, 21, 31, 32 and the master/layout parts (slides 8, 21 and 27 have their chart cache read), followed by
*Text probably not visible on the slide* (slides 24 and 25).

## Reading the visuals with an LLM (v1.29)

What the intake cannot read (slides 8, 10, 11, 17, 27, 32 and the grouped shapes of slides 6-7) can be **proposed** by an LLM:
`llm-assist-prepare --op extract --visuals embedded` sends the four embedded pictures (`img-001` = slide 10, `img-002` =
slide 11 with its alt text, `img-003` = slide 17, `img-004` = slide 32); `--visuals rendered` also sends a LibreOffice
rendering of slides 6, 7, 8, 10, 11, 17, 27 and 32 when `soffice` is installed. What the model reads comes back with the
status `LLM_TRANSCRIBED_REVIEW_REQUIRED` and becomes `visual` evidence only after a reviewer confirms the transcription
(see `docs/llm-assisted-review.md`, *Reading visuals with the LLM*). Checked by `tests/test_visual_reading.py`.

## Run it

```
python -m iaf document-index --source examples/realistic_deck/source.pptx --output /tmp/index.json --classification synthetic
python -m iaf evidence-review --file examples/realistic_deck/assessment.json --source examples/realistic_deck/source.pptx --output /tmp/realistic-review
```
