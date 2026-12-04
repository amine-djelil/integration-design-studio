# Synthetic multi-format documents — intake test (SYNTHETIC)

One small design summary for a **fictional** order integration (web shop, ERP, warehouse), written once in each
format the intake reads besides PPTX, DOCX and PDF. No real organization or data. Each file holds text the intake
**must** read and content it **cannot** read and must report, never guess.

- Built by `tools/build_document_fixtures.py` (stdlib only). Byte-reproducible: ZIP members are stored (no
  compression) with a fixed timestamp. `python tools/build_document_fixtures.py --check` compares the files with what
  the builder writes.
- `assessment-<type>.json`: two human-curated claims per file, `<type>-present` (a quotation that is there) and
  `<type>-not-read` (a quotation that only exists in content the intake does not read), with the status below. The
  email assessments add `<type>-attachment`, a quotation in a unit of an attachment.
- `spec.eml` is assembled by hand (fixed MIME boundaries, base64 lines of 76 characters); `spec.msg` is written by the
  builder's small compound file writer (`cfb_bytes`: version 3, 512-byte sectors, FAT and MiniFAT, no timestamp, no
  CLSID). Every address is fictional (`example.invalid`).
- Accepted by the synthetic-only Studio preview (`iaf app --demo`).
- Checked by `tests/test_document_formats.py` and `tests/ui/ui_formats_e2e.mjs`.

## Files and expected behaviour

| File | Units | MUST be extracted | NOT read (reported) |
|---|---|---|---|
| `spec.md` | 4 sections (ATX `#`/`##` and one setext heading) | `Orders flow from the web shop to the ERP over HTTPS.`; table rows as `if-01 \| web shop \| erp \| https`; the fenced JSON | the picture `![Target diagram](diagram.png)` (`picture`, `alt_text`, section 2); the link target |
| `spec.txt` | 1 block | every paragraph, including `Les commandes reçues à Zürich` | — ; the file is **Windows-1252**: `encoding: cp1252` is reported |
| `spec.html` | 3 sections (`h1`, `h2`, `h2`) | paragraphs and the table (`id \| source \| target \| protocol` ...), `&amp;` decoded | `<script>` (active content `script`), the `onclick` handler (`event_handler`), the `hidden` div (`hidden_content`), the picture and its alt text, the `<iframe>` (`embedded_object`); no resource is fetched |
| `spec.odt` | 2 sections (`text:h`) | paragraphs, `text:s` spaces, the table cells | the footnote (`footnote`), the picture `Pictures/diagram.png` (`picture`, `alt_text`; visual candidate, section 2) |
| `spec.odp` | 3 slides | slide 1 (title and text box), slide 3 shape text `EventHub topic orders.v1` | speaker notes of slide 1 (`speaker_notes`); slide 2 is **hidden** (`hidden_slide`, no text); slide 3 picture (visual candidate) and embedded object (`chart_or_object`) |
| `spec.ods` | 2 sheets | sheet 1 rows `id \| protocol`, `if-01 \| https`, the stored value `2` of a formula | sheet 2 is **hidden** (`hidden_sheet`); a formula without a stored value (`formula_without_value`) |
| `spec.eml` | `part` 1 (headers), `part` 2 (body); 2 attachments | From `Renée Martin <renee.martin@shop.example.invalid>` (RFC 2047, ISO-8859-1), To, Cc, Date as written, Subject `Order integration — design summary` (RFC 2047, UTF-8); the HTML body `Orders flow from the web shop to the ERP over HTTPS.`; attachment 1 `interfaces.xlsx` (1 sheet, `IF-01 \| HTTPS`), attachment 2 `design.pdf` (3 pages, page 3 `Errors are retried three times, then parked for an operator.`) | the Bcc field, removed at intake before storage (`bcc_removed_at_intake`: never stored, shown, exported or sent; the line `X-IAF-Bcc-Removed: at intake` takes its place); 4 other header fields (`other_headers`); the `cid:` picture (`picture`, `alt_text`; a visual candidate at `part` 2) and the remote picture (`picture`; never fetched, `EXTERNAL_LINK_NOT_FETCHED`) |
| `spec.msg` | `part` 1, `part` 2; 1 attachment | subject, sender name and SMTP address, To and Cc (display), the submit time `2026-11-02T08:30:00Z`, the text body; attachment 1 `interfaces.md` (2 sections) | the display Bcc, overwritten with zeros at intake before storage (`bcc_removed_at_intake`: never stored, shown, exported or sent); the recipient table (`recipient_details`) |
| `spec.xlsx` | 3 sheets | sheet 1 rows 1-3 and 5 (shared strings, a cached formula value `6`, an inline string, a boolean `TRUE`), sheet 3 | sheet 2 is **hidden** (`hidden_sheet`); row 4 is hidden (`hidden_row`); `B5` is a formula without a cached value (`formula_without_value`); the picture of the drawing (`picture`, `alt_text`; visual candidate, sheet 1) |

Sheet cells of one row are joined by ` | `: a quotation inside one cell matches as is; one crossing cells keeps the
separator. A sheet citation may narrow to one row (`{"sheet": 1, "row": 2}`) or one cell (`{"sheet": 1, "cell": "D2"}`).

## Expected evidence review

| Assessment | `<type>-present` | `<type>-not-read` |
|---|---|---|
| `assessment-md.json` | section 1 — `QUOTE_PRESENT` | section 2, the picture caption — `QUOTE_NOT_FOUND` |
| `assessment-txt.json` | block 1 — `QUOTE_PRESENT` | block 1, the accented sentence (cp1252) — `QUOTE_PRESENT` |
| `assessment-html.json` | section 1 — `QUOTE_PRESENT` | section 1, the hidden draft — `QUOTE_NOT_FOUND` |
| `assessment-odt.json` | section 1 — `QUOTE_PRESENT` | section 1, the footnote — `QUOTE_NOT_FOUND` |
| `assessment-odp.json` | slide 1 — `QUOTE_PRESENT` | slide 2 (hidden) — `QUOTE_NOT_FOUND` |
| `assessment-ods.json` | sheet 1 row 2 — `QUOTE_PRESENT` | sheet 2 (hidden) — `QUOTE_NOT_FOUND` |
| `assessment-xlsx.json` | sheet 1 cell D2 — `QUOTE_PRESENT` | sheet 2 (hidden) — `QUOTE_NOT_FOUND` |
| `assessment-eml.json` | part 2 — `QUOTE_PRESENT` | part 1, the Bcc address — `QUOTE_NOT_FOUND`; `eml-attachment`: attachment 2, page 3 — `QUOTE_PRESENT` |
| `assessment-msg.json` | part 2 — `QUOTE_PRESENT` | part 1, the Bcc address — `QUOTE_NOT_FOUND`; `msg-attachment`: attachment 1, section 2 — `QUOTE_PRESENT` |

Every assessment ends `REVIEW_REQUIRED`: nothing is approved by IAF.

The two email assessments pin the SHA-256 of the message **as the intake keeps it**, without its Bcc
(`iaf.email_documents.fingerprint`): the stored source, the preview, the link download record and the LLM document
index all carry that fingerprint. The SHA-256 of the file as given (with its Bcc) is still accepted by the evidence
check of a file on disk. The Bcc canaries of `tests/test_email_bcc_canary.py` are built in memory by
`tools/build_document_fixtures.py` (`canary_eml`, `canary_msg`) and are not written here.
