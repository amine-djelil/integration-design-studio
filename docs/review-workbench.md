# IAF Studio — Review workbench for General Designs

[Version française](review-workbench.fr.md) · [Documentation index](README.md)

## Role and limits

The review workbench links **the existing engines** for verifying PowerPoint sources, comparing alternatives, organization policies and document production. It is accessible from the local application: the **Review a design** entry on the home page, or the `/review` route.

It produces **no architecture from the free-form content** of a document, creates no policy, does not silently requalify versions and never declares a design approved. Facts, criteria and choices must be expressed by an author; verification then covers quotations, references, scopes, declared constraints and known contradictions. HLD/DD details are **authored**: gaps remain visible.

## Getting started

From the extracted archive, without an API key:

```sh
python -m iaf app --root "$HOME/IAF-projects" --open
```

On the home page, choose **Review a design**. By default the application listens only on `127.0.0.1` and requires a local token per session. The `--demo` mode accepts only synthetic PPTX sources that are already packaged. Do not expose the server on an enterprise/public network: no SSO, identity management or application-level encryption.

### Full demonstration path

1. Click **Explore a fictional case**. The synthetic EDI data set includes the PowerPoint, nine claims, three controls, two alternatives, fictional organization rules and the design details.
2. Optional: **Indexer les diapositives** (index the slides) to check the fingerprint and the extracted text.
3. Go through the tabs. The JSON files carry identifiers and fingerprints; they must not be modified without requalifying the links.
4. Click **Run the review**. Consult the review, the organization rules, the risks, the HLD, the Detailed Design, the coverage and the proposed ADR.
5. **Exporter les rapports ZIP** (export the ZIP reports). By default, the original PPTX is **excluded**; the export still contains dossier information that may be classified. Including the PPTX requires an additional confirmation.
6. To reload all inputs, export with **Also include the original PowerPoint in the ZIP** checked, then **Reimport an IAF ZIP with sources**. The dossier is reloaded *in memory*, then evaluated again on an explicit click.

### Real dossier

1. Import a `.pptx` of at most 8 MiB; only shapes containing text are indexed. Images, screenshots and non-text diagrams do not become verified quotations.
2. Create an empty assessment from the fingerprint and **add a fact and its control** via the guided form, or import an `architecture-assessment/0.1` JSON. For a control, provide an HTTPS reference, an author, a section, a version, an interpretation and its limits. No empty control is accepted at run time.
3. To compare alternatives, fill in the **guided form** of step 03 (1.22), or import the `architecture-decision-evaluation/0.1` JSON. The form covers six sections:
   1. the dossier: identifier and title;
   2. the need: requirements, participants, exchange contracts (fingerprint computed on the workstation from the file), steps and unknowns;
   3. the criteria, each linked to requirements and to controls of the assessment;
   4. at least two alternatives, with their rating per criterion;
   5. the evidence links for each alternative × criterion pair: only the facts required by the criterion's controls are offered;
   6. the question, the proposed option, the consequences and the revision conditions.

   The form reads and writes the JSON, which remains viewable and editable. Fields it does not display (`brief.constraints`) are kept as they are. Renaming an identifier updates its references. A document review alone remains possible when the alternatives dossier is absent.
   Since 1.22, a comparison of alternatives also works **without** a policy pack. Up to 1.21.0, the workbench refused it (`ORG_PAIR`).
4. For organization policies, attach `organization-policy-pack/0.1` and `organization-design-context/0.1` together, along with their sources as text. Declared rules are not authenticated authorizations.
5. For the HLD/DD, provide an `architecture-design-details/0.1` linked to the precise version of the decision; otherwise only the report and the design appendix are rendered.
**Live validation (1.22).** Under each editor, a badge shows whether it conforms to its contract and its references. On error, it shows the code and the path of the faulty field, for example `$.brief.requirements[0].statement : empty string`. If the editor depends on another input, it says what must be provided first. A stale fingerprint offers « Recalculer les empreintes » (recompute the fingerprints). Without a loaded PowerPoint, only the structure and the references are checked. With the PowerPoint, the quotations and the dependent inputs are checked too, one by one: scenarios, dependencies, technical constraints, design details and organization context. The error is attributed to the faulty editor. Route: `POST /api/review/validate`, which records nothing. *Conformant* does not mean *approved*.

6. Run and reread the **open questions, divergent declarations and arbitrations**. A modified version that breaks the fingerprint is refused: go back to the source and explicitly requalify the documents.

### Review from a design dossier (1.23)

In the Studio, **Submit to review** opens the workbench with a prefilled alternatives dossier. It contains the need and the alternatives of the current revision, pinned by SHA-256. The links between criteria and controls, the evidence links and the assessment remain to be built from the document actually presented.

At run time, the pin is re-verified. The review then records three pieces of information:
- whether the need and the alternatives are taken over as they are or modified;
- whether the design dossier has changed since;
- the link to that dossier.

On a review that contains an alternatives dossier, **Repartir en conception** (back to design) creates a design dossier from its need; the gaps become unknowns. Routes: `GET /api/projects/{id}/review-seed`, `GET /api/review/cases/{id}/design-seed`, `POST /api/projects/from-review`, `GET /api/dossiers`, `GET /api/dossiers/archived`.

### Local contracts and storage

The dedicated local APIs are: `GET /api/review/example`, `GET /api/review/cases`, `GET /api/review/cases/{id}`, `GET /api/review/cases/{id}/export`, `POST /api/review/preview`, `POST /api/review/import`, `POST /api/review/cases`, and since 1.19: `POST /api/review/repin`, `POST /api/review/assist/prepare`, `POST /api/review/assist/import`, `POST /api/review/skeleton`, `GET /api/review/styles`, and since 1.22 `POST /api/review/validate`. All of them, except the static page, require the local token. The JSON body of the review path is limited to 16 MiB; individual PPTX files to 8 MiB; JSON files to 2 MiB; organization sources to 30 files / 1 MiB of text. No LLM call is made.

Dossiers are saved under `<root>/dossiers/r-...` (since v1.27.0; `<root>/review-workbench/r-...` before, read-only until migrated: see [Migrating dossiers](studio-guide.md#migrating-dossiers-v1270)) as input data, evidence, reports and metadata. Dossiers are created via staging and then atomic publication. The root must not be in a Git repository when an `internal` or `restricted` dossier is processed. Do not write secrets in the documents. Files are under the OS account's permissions, **without application-level encryption**.

### Studio provenance (1.19.1)

The Studio is not the author of the dossier; what it recomputes or inserts in place of the author is recorded:

- **Fingerprint recomputation.** The “Recompute chained fingerprints (repin)” button calls `POST /api/review/repin`, which recomputes `assessment_sha256`, `decision_sha256` and the dependent pins **without ever recomputing `assessment.source_sha256`** when the loaded PowerPoint differs from the one the assessment pins (`REPIN_SOURCE_MISMATCH`). The Studio then asks for explicit confirmation and resends the request with `allow_source_repin: true`; the recomputation is recorded like the others.
- **Items from a language model.** Facts and controls added from the « Assistant LLM en amont » (upstream LLM assistant) panel are recorded (`kind`, `id`, `operation`, `request_sha256`).
- **Saving.** `POST /api/review/cases` accepts `studio_provenance` (`repin_changes`, `llm_applied`, at most 500 items; an identifier absent from the dossier is refused: `REVIEW_PROVENANCE`). The metadata carry `pin_mode` (`AUTHOR_PINNED` or `STUDIO_REPINNED`), `repinned_fields`, `llm_applied_items`, `llm_applied_claim_ids`, `llm_applied_control_ids`; the dossier contains `inputs/studio-provenance.json` (`studio-provenance/0.1`) and a « Provenance Studio » section in `evidence/REVIEW.md` and `reports/DECISION-REVIEW.md`. The results screen shows « Empreintes » (fingerprints) and « Éléments issus du LLM » (items from the LLM).
- **Classification and redaction.** The panel shows the classification of the assessment; the patterns entered in “Patterns to redact” are applied to the document text before it is put in the prompt (`redact`, ≤ 20 regular expressions); a `restricted` document requires confirmation (`acknowledge_restricted`, otherwise `ASSIST_RESTRICTED`). The prompt instructions and the facet table are not redacted: only the document texts are.

A `STUDIO_REPINNED` dossier is not invalid: it means that the author did not provide the fingerprints themselves and that the SHA-256 chain was recomputed on the state edited in the Studio. The alternatives, context and warrants sub-dossiers must still be validated by the architect.

The ZIP import rejects traversing paths, symbolic links, duplicates, excessive sizes and a missing original PowerPoint. It does not requalify the archive: replay validates the sources and references again.

### What the PPTX intake reads and what it does not

The intake reads PowerPoint XML only: no rendering, no OCR, no macro, no external resource. Test deck: `examples/realistic_deck/` (33 fictional slides, one trap per slide, see its README).

**Read (evidence text, quotations are verified against it):** the text of every shape on the slide, including grouped and nested-group shapes, tables (cell by cell, row by row, merged cells once), autoshapes and their labels, hyperlink **text**, cached field values (for example a slide number, possibly stale), and hidden slides. Runs of one paragraph are joined (a word formatted in two parts stays one word); a line break counts as a space; text is NFKC-normalized and case-folded, so accents, CJK and emoji are kept. Slides are numbered as PowerPoint shows them (order of the presentation's slide list), not by internal part name. A quotation found on a hidden slide is `QUOTE_PRESENT` and its evidence carries `on_hidden_slide: true` (shown `QUOTE_PRESENT (hidden slide)` in `REVIEW.md`, v1.31): it may describe a discarded option.

**Read from the chart's data cache (evidence text, a separate unit per chart):** charts. A PowerPoint or Word chart part (`ppt/charts/chartN.xml`, `word/charts/chartN.xml`) stores a cached copy of what the chart displays; `iaf/chart_data.py` reads chart type, title, axis titles, series names, categories and values from that cache (`c:strCache`, `c:numCache`, literals) only. Office 2016 chart types (waterfall, treemap, sunburst, funnel, histogram/Pareto, box and whisker) are stored in a `chartex` part (`ppt/charts/chartExN.xml`, also in DOCX) and are read the same way from its `cx:chartData` cache (`cx:strDim` / `cx:numDim` with `cx:lvl` / `cx:pt`; hierarchical categories read outer to inner, `North / Leaf`), with the same statuses and limits; the chart type is the series `layoutId` (v1.31). **Values (v1.31):** a chart value is cached raw (`0.25` for a cell shown `25%`). When the series (or point) format code is in the supported subset, the display text follows the raw value in brackets: `Q1=0.25 (25%)`. A quotation is verified against that chart text, so it may use **either** the raw value (`Q1=0.25`) **or** the displayed one (`25%`), but not a mix that the text does not contain (`Q1=25%` is `QUOTE_NOT_FOUND`). Supported subset (`chart_data.format_number`): `General`; digit placeholders `0` and `#`, one decimal point, thousands separator `,` and scaling by 1 000 with trailing commas; `%`; literals (`"text"`, `\x`, `_x` as a space, `$ - + ( ) / : ! ^ & ' ~ { } < > =`, space and non-ASCII symbols such as `€`); `[$€-407]` currency tags; colour tags ignored; up to four `;` sections (positive; negative; zero; text). Rounding is half away from zero and separators are the invariant `,` and `.` in which format codes are stored (Office shows them in the reader's locale, `25 %` or `10 000` in French). Any other format (dates, times, fractions, scientific, `?`, `@`, conditions) keeps the raw value alone. Charts whose displayed text equals the cache (for example `General` integers) are unchanged. The embedded workbook is never opened; a chart whose data is not cached is not reconstructed and stays a gap with status `CHART_CACHE_MISSING` (also `CHART_PART_MISSING`, `CHART_UNREADABLE`, `CHART_TOO_LARGE_NOT_READ`). Each read chart becomes one text `chart: <title> | axis: <axis title> | <series>: <category>=<value>; ...`: in the document index it is appended to its slide (or DOCX section) under `[chart]`; in the evidence review a quotation is `QUOTE_PRESENT` if it lies entirely in the slide's shape text or entirely in one chart's text (the evidence then carries `found_in: chart`, shown as `QUOTE_PRESENT (chart data)` in `REVIEW.md`). The preview adds `charts: [text]` to the slide, `evidence-index` a `charts` list, and both indexes `chart_data: READ_FROM_CACHE`; all absent for decks without charts. Reading a cached value proves what the chart displays, not that it is correct or current.

**Read but not evidence:** speaker notes. They go into the document index for the LLM assistant (under `[notes]`, attached to their own slide) and are listed in the gaps; a quotation taken from the notes is `QUOTE_NOT_FOUND` in the evidence review.

**Not read (never invented; reported as a gap):** text inside pictures (screenshots of diagrams), picture alt text, charts without a readable data cache (`chart`, with their status, classic or `chartex`), SmartArt diagrams, embedded objects, media, and the text that slide masters or layouts carry outside placeholders (footers, banners). Layout prompt text ("Click to add title") is never slide content. A claim that needs any of this uses `visual` evidence (`VISUAL_REVIEW_REQUIRED`) and a human check. To have these visuals read, use the LLM path below (*Reading what the intake does not read*): the model proposes, a human confirms.

**Extracted but probably not visible (warnings, v1.31):** the text below is **still extracted and quotable** (never dropped), but nobody looking at the slide is likely to see it, so `iaf/slide_visibility.py` reports it: `text_off_slide` (the shape's box, through the offsets and scales of its groups, lies entirely outside the slide area `p:sldSz`; a shape partly on the slide, a placeholder without its own position and rotation are not evaluated), `text_hidden_shape` (the shape or one of its groups has `cNvPr hidden="1"`), `text_invisible_color` (a run with `a:noFill`, a colour with `alpha` 0, or an explicit solid fill equal to the background behind it: the shape's own solid fill, otherwise the slide background from the slide, layout or master `p:bg`; scheme colours are resolved through the colour map and the theme when the theme is in the package; a gradient or picture fill, colour modifiers such as `lumMod`, table and shape styles or a run without explicit colour cannot be resolved and are **never** flagged) and `text_tiny_font` (an explicit run size below 2 pt after the body's `normAutofit` font scale). Only shape and table text is checked. `slide_inventory` adds `text_warnings: [{kind, shape, text}]` to the slide, `inventory_gaps` a row for it (with `text_warnings`), the preview `text_warnings: {kind: count}` (shown as a dashed *text probably not visible* badge and a paragraph of the summary box), and `REVIEW.md` a **Text probably not visible on the slide** section (slide, warning, shape, text) naming the claims whose quotation lies in such text. All absent when no text is flagged: the realistic deck flags its slides 24 (off-slide box) and 25 (white on white); the benchmark and demo decks flag nothing.

**Where gaps are shown:** `POST /api/review/preview` adds `hidden: true` and `not_extracted: {kind: count}` to the affected slides (absent for text-only decks; the workbench preview shows them as badges per slide and a summary box); `document-index` and `evidence-index` add `hidden_slides`, `not_extracted`, `master_or_layout_text` and, for the index, `truncated_units`; `evidence/REVIEW.md` ends with a **Source content not read by the intake** section listing those slides and the claims citing a hidden slide. Text-only decks produce no such section, so their reports are unchanged.

**Reading what the intake does not read (v1.29):** the intake still never interprets an image. The upstream LLM assistant can read the visuals instead: in step 02, *Read visuals with the LLM* (none / embedded pictures / rendered slides, the latter only when LibreOffice is found on the computer) prepares an extraction request that lists the images, their count and total size, and offers each image file for download, to be attached to the LLM tool together with the prompt (the page itself makes no network call). The classification rule is shown next to the option: public tools for synthetic documents only, a private endpoint authorised for the classification otherwise, and redaction does not apply to images (with redaction patterns on a non-synthetic document the page asks for an explicit confirmation). Claims the model read in an image are listed separately with the status `LLM_TRANSCRIBED_REVIEW_REQUIRED` and a **Confirm transcription** action; *Add the verified proposals* never adds them. A confirmed claim enters the draft with `visual` evidence (`VISUAL_REVIEW_REQUIRED` in the evidence review) and its origin, with the image SHA-256, is recorded in the Studio provenance. Command line and contract: `llm-assisted-review.md`, *Reading visuals with the LLM*.

**Limits (fail closed with `PPTX_SOURCE`):** source ≤ 30 MiB (8 MiB in the Studio), ≤ 3 000 archive members, ≤ 80 MiB of declared XML, ≤ 8 MiB per slide, ≤ 500 slides, no DTD/entity in any part read, a slide list pointing to a missing or repeated part is refused. Notes parts above 2 MiB are not read and reported `TOO_LARGE_NOT_READ`; chart parts above 2 MiB, more than 100 series or 5 000 points per series are not read and reported `CHART_TOO_LARGE_NOT_READ`; more than 200 charts in a document is refused. Display truncation: 5 000 characters per slide in the preview, 6 000 per unit in the document index (flagged); evidence checks always use the full slide text.

### Interface inventory (ADR-038)

With a PowerPoint source, step 01 shows an **Interface inventory** panel. It checks the tables that list interfaces, without any LLM.

1. **Read the tables.** IAF shows each table and proposes its use, its header rows and the role of each column. Tables of a hidden slide are proposed as ignored. A column that only numbers the rows ("#", "N°", or 1, 2, 3) is not proposed as the identifier when another column holds the name or the code of the interface.
2. **Confirm.** Correct the proposal if needed, tick every spelling of the reference system, then choose the required fields and the announced number of interfaces. A warning names two tables with different headers that share no identifier although they name the same systems: either one list goes on, or the identifier column is wrong and nothing will be compared. It blocks nothing; the command line gives it too, in `warnings`.
3. **Check.** The panel lists the findings with their slide and row, what could not be checked and why, and the interfaces read. The result can be downloaded as JSON (`interface-inventory/0.1`).

A finding is an observation to confirm: it creates no fact and changes no verdict. The inventory is not saved with the review. The page calls `POST /api/review/interfaces`; the same checks run without the page through `iaf.pptx_tables.read_tables` and `iaf.interface_inventory` (`propose`, `inventory`).

### Pre-analysis (ADR-039)

After the checks, the same panel writes a draft: identity, functional need, business flows, technical flows, remarks by severity.
Give the request ID, tick the sentences to quote, add the open points, then **Write the pre-analysis**. It downloads as Markdown or
printable HTML, with the confirmation as JSON. Every value comes from the deck (slide cited) or from the confirmation; the rest is
marked "to specify" or "to be completed by the architect". When a field has no column and some columns were not recognised, the draft
names them ("column not recognised: Endpoint") instead of saying "to specify". No verdict is proposed.

For several decks, use the command line. The first call writes one confirmation file per deck and stops (exit code 2). Read them, then accept deck by deck:

```sh
python -m iaf preanalysis --classification internal --output ~/drafts/june --source a.pptx --source b.pptx
python -m iaf preanalysis --classification internal --output ~/drafts/june --source a.pptx --source b.pptx \
  --accept "a.pptx=ERP" --accept "b.pptx=ERP" --accept "b.pptx=ERP (S4)" --need "a.pptx=4"
```

- `--accept DECK=SYSTEM` confirms the reading and names the reference system; repeat it for several spellings, or leave the name empty for none.
- `--need DECK=NUMBER` quotes a text numbered in the confirmation file (`read.texts`).
- To correct a reading, use the panel, download the confirmation and put it in the output folder as `<deck>.confirmation.json`.
- `--reuse FILE` proposes the reading confirmed for a deck with the same headers. It is still to be accepted.
- `--settings FILE` changes severities: `{"schema": "preanalysis-settings/0.1", "severities": {"DIRECTION_MISMATCH": "condition"}}`. Values: `blocker`, `condition`, `architecture`, `pending` (default), `settled`, `documentary`, `disagreement`.
- The command also writes the inventory of each deck (`<deck>.inventory.json`), which [the measure](measure-preanalysis.md) reads.
- `--rules FILE` applies [the rules of your organization](interface-rules.md).
- `--lang fr`, before the command name, gives the French document. The output folder must be outside any Git repository unless `--classification synthetic`.

### PDF sources (v1.30)

Step 01 also accepts a **PDF** (`.pdf`, 8 MiB in the Studio, 30 MiB on the command line). The name and the content must agree (`%PDF-` header; a renamed file is refused, `REVIEW_SOURCE`). Pages are the units: the preview lists **pages** instead of slides (`POST /api/review/preview` answers `type: pdf`, `pages: [{number, text, truncated, not_extracted?, no_text?, likely_scanned?}]`, `pages_without_text`), quotations are checked as exact substrings of the normalized page text (same NFKC + case-folding as slides), and claims cite the page: `{"page": N, "kind": "text", "quote": "..."}` or `{"page": N, "kind": "visual"}` (a `slide` key on a PDF, or a `page` key on a PPTX, is `INVALID_PAGE` / `INVALID_SLIDE`). The guided fact form writes `page` when the source is a PDF. The review stores `inputs/source.pdf`, replays byte for byte and exports/re-imports like a PowerPoint review.

**Reader.** `iaf/pdf_text.py`, stdlib only (no new dependency; see *Why a reader of our own* below). It reads the page tree, content streams and form XObjects (FlateDecode, LZW, ASCIIHex, ASCII85, RunLength, PNG predictors), objects inside object streams, the text operators `Tj`/`TJ`/`'`/`"`, and decodes characters through the font's `ToUnicode` CMap or, for simple fonts, WinAnsi/MacRoman/Standard with `/Differences` glyph names. A positioning operator or a large `TJ` gap separates words, so the text of a table reads cell by cell, row by row. It never executes anything: JavaScript, embedded files, launch actions, forms and annotations are not processed and their presence is reported (`active_content`).

**Not read (reported, never guessed):** pages without extractable text (most often **scanned** pages; no OCR), pictures (`picture`, `inline_image`), vector drawings (`vector_drawing`), glyphs of a font that cannot be mapped to characters (`undecoded_glyphs`, e.g. a composite font without `ToUnicode`) and content streams with an unsupported filter (`unreadable_stream`). The preview shows them as page badges and a box, the document index lists `pages_without_text` and `not_extracted`, and `evidence/REVIEW.md` ends with **Source content not read by the intake** (page, text extracted, likely scanned, not extracted) and names the claims citing a page without text. Visual reading works on PDFs too: *embedded* sends the pictures drawn on each page (JPEG as stored; 8-bit grey/RGB Flate images re-wrapped losslessly as PNG; other encodings `FORMAT_NOT_SENDABLE`), *rendered* adds a PNG, made by a local LibreOffice, of each page carrying pictures or drawings or no text; images are located by `page`.

**Limits (fail closed):** encrypted PDF refused (`PDF_ENCRYPTED`); at most 300 pages, 50 000 objects, nesting depth 40, 16 MiB per decoded stream and 128 MiB decoded in all (decompression-bomb guard), otherwise `PDF_LIMIT`; size `DOCUMENT_LIMIT`; not a PDF `DOCUMENT_TYPE`.

**Why a reader of our own.** IAF is stdlib-only at runtime. The intake needs exactly the text a common text PDF already carries, page by page, and must report the rest as not read; a bounded reader of that subset fits in one module with explicit limits and refusals, and keeps the review reproducible without a third-party parser whose output could change between versions. Its limits are stated: it does not lay out text by coordinates (word order is the content-stream order), does not decode Type 3 glyph procedures or CID fonts without `ToUnicode`, and does no OCR. The synthetic fixture `iaf/fixtures/pdf/` (built by `tools/build_pdf_fixture.py`, see its README) pins what it must and must not read.

### Other document formats and import from a link (v1.31)

Step 01 accepts every usual specification format, through one intake (`iaf/documents.py`, stdlib only): Word, PDF,
PowerPoint, Markdown, plain text, HTML (wiki and Confluence exports), OpenDocument text, presentation and spreadsheet,
and Excel. The type is detected from the content (PDF header, ZIP members, ODF `mimetype`, text decoding) and must
agree with the extension: a renamed file is refused (`REVIEW_SOURCE`, `... does not match its name`). PPTX and PDF
keep their own readers and answers, unchanged; the other types share one unit model:

| Format | Extensions | Units (evidence key) | Read | Not read (reported) |
|---|---|---|---|---|
| PowerPoint | `.pptx` | slide (`slide`) | shape, group and table text; chart data caches | pictures, unread charts, SmartArt, embedded objects, notes, masters |
| PDF | `.pdf` | page (`page`) | page text (fonts decoded) | scanned pages (no OCR), pictures, drawings, undecodable glyphs; active content listed |
| Word | `.docx` | section between headings (`section`) | paragraph and table text; chart data caches | pictures, drawings, SmartArt, embedded objects, headers/footers, footnotes, comments |
| OpenDocument text | `.odt` | section between headings (`section`) | paragraphs, lists, tables, text boxes | pictures, objects, footnotes, comments, hidden text, headers/footers |
| OpenDocument presentation | `.odp` | slide (`slide`) | text boxes, shapes, tables | hidden slides, speaker notes, pictures, objects |
| Excel | `.xlsx` | sheet (`sheet`, optionally `row` or `cell`) | cell values as stored (shared/inline strings, numbers unformatted, a date or time format adding the ISO form: `45611 (2024-11-15)`, 1900 or 1904 date system; cached formula results, booleans); chart data caches | hidden sheets, rows and columns; formulas without a cached value; comments, pictures, shape text; macros, data connections, external links reported |
| OpenDocument spreadsheet | `.ods` | sheet (`sheet`, optionally `row` or `cell`) | cell text or stored value | hidden sheets, rows and columns; formulas without a value; pictures, objects, comments |
| Markdown | `.md`, `.markdown` | section between headings (`section`) | text without markup (heading marks, emphasis, link targets, table rules removed; fenced code kept) | pictures, embedded HTML objects; scripts reported |
| HTML (wiki, Confluence export) | `.html`, `.htm` | section between `h1`-`h6` (`section`) | text and tables (cells joined by ` \| `), entities decoded | scripts, styles, frames, objects, SVG, canvas, media, hidden elements; no resource is fetched; event handlers and script URLs reported |
| Plain text | `.txt` | block of paragraphs (`block`) | everything | — (encoding: BOM, then UTF-8, then Windows-1252, reported) |
| Email (RFC 5322 / MIME) | `.eml` | `part` 1 (headers), `part` 2 (body); attachments as their own documents (`attachment` + their unit key) | From, To, Cc, Date, Subject (RFC 2047 decoded) as document data; text/plain body, else text/html through the HTML reader | Bcc removed at intake, before storage (`bcc_removed_at_intake`): never stored, shown, exported or sent; other header fields, alternative bodies, remote pictures (never fetched); encrypted parts not read; signatures **not verified** |
| Outlook message | `.msg` | as `.eml` | subject, sender, To, Cc, date; text body, else HTML, else compressed RTF as text (common case); attachments, embedded messages | Bcc removed at intake, before storage (`bcc_removed_at_intake`): never stored, shown, exported or sent (display Bcc, Bcc recipients, Bcc of the transport headers, overwritten in place); recipient details, OLE objects, attachments by reference; `rtf_not_read`; S/MIME content |

- **Preview** (`POST /api/review/preview`): `type`, `unit_kind`, `units: [{number, kind, title?, text, truncated,
  not_extracted?, hidden?, no_text?, rows?, row_count?, charts?}]`, plus `document_gaps`, `active_content` and
  `encoding` when they apply. The page shows units by kind (*Sheet 1 — Interfaces*, *Section 2 — Error handling*),
  their gap badges, the rows of a sheet as the spreadsheet numbers them, and a box of what was not read.
- **Evidence**: each claim cites exactly one location key, the one of its type: `slide`, `page`, `section`, `block` or
  `sheet`; a sheet citation may narrow to one row (`{"sheet": 1, "row": 2}`) or one cell (`{"sheet": 1, "cell": "D2"}`).
  The quotation is checked as an exact substring of that unit's (row's, cell's) normalized text, or of one chart text
  of the unit. Cells of a row are joined by ` | `: a quotation inside one cell matches as is. A unit that does not
  exist is `INVALID_SECTION`, `INVALID_BLOCK` or `INVALID_SHEET`; a row or cell without a readable value (empty or
  hidden) is `INVALID_ROW` / `INVALID_CELL`. A DOCX section cited with `slide` (the key of `llm-assist` drafts) is
  accepted. The schema (`iaf/schemas/architecture-assessment.schema.json`) lists every form.
- **Email messages** (v1.32, `.eml`, `.msg`): the preview adds `email` (From, To, Cc, Date, Subject as data; the
  Bcc is removed at intake, before storage (an email whose Bcc cannot be removed for sure is refused): it is never stored, shown, exported or sent), `signature: NOT_VERIFIED` when the message is signed, and `attachments: [{number, name, media_type, bytes,
  status, reason?, type?, unit_kind?, preview?}]`, each attachment read with its own units and gaps (`preview`) or listed
  with the reason it was not read. The page shows the header fields, parts 1 and 2, then every attachment with its
  units. A claim cites a unit of an attachment with `{"attachment": 2, "page": 3}` (an attachment of an attached email:
  `"attachment": [2, 1]`); the entry assistant has an *Attachment* field for it. An attachment that does not exist is
  `INVALID_ATTACHMENT`; a quotation in an attachment not read is `QUOTE_NOT_FOUND`. An `.eml` is recognised by its
  headers, never by its name; an `.msg` by its Outlook property streams. Limits: two levels of attachments, 50
  attachments per message, 8 MiB each, 30 MiB in all; MIME without its boundaries and malformed compound files are
  refused (`DOCUMENT_TYPE`). Email addresses are document data: they follow the classification of the review, the LLM
  consent rules apply, redaction patterns apply to header and body text. Signatures are never verified.
- **Report**: `evidence/REVIEW.md` names the source type and its unit count, cites locations as `sheet 1, row 2`,
  and ends with **Source content not read by the intake** (units, document-level gaps, active content, a
  Windows-1252 decoding). The review stores `inputs/source.<type>`, replays byte for byte and exports/re-imports.
- **Never done**: no macro, script or formula is executed, no picture or linked resource is fetched, no OCR.
  Hidden sheets and slides are not read (their quotations are `QUOTE_NOT_FOUND`). Limits fail closed: 8 MiB in the
  Studio (30 MiB on the command line), at most 3000 package members, a compression ratio above 200 is refused as a ZIP
  bomb, 300 000 non-empty cells, 8 MiB of text (`DOCUMENT_LIMIT`).
- The synthetic fixtures `iaf/fixtures/documents/` (built by `tools/build_document_fixtures.py`, see their README)
  pin what each format must and must not yield, with one assessment per format.

**Import from a link** (opt-in, both entries). Off by default: IAF makes no network call. With
**`iaf app --allow-downloads`** step 01 (and the Studio need) shows *Import from a link*:

- an **https URL**, fetched without any credential or cookie; or a **Confluence page** (id or page URL) of the site
  configured on the server (`IAF_CONFLUENCE_URL`), read with the bearer token of the server environment
  (`IAF_CONFLUENCE_TOKEN`, as `knowledge-import --confluence`). The page never supplies or sees the token, and cannot
  send it to another host.
- *Check the link* shows, without any network call, the **host**, the **classification** and whether a credential is
  sent; *Download* needs an explicit consent for this download (`consent: {host, classification, confirmed}`),
  cleared after it.
- https only, no credentials in the URL, redirects followed on the same host only (at most 3; a redirect to another
  host is refused with its target, to be imported explicitly), 8 MiB limit, 30 s timeout; the announced media type must
  agree with the type detected from the content (`LINK_TYPE`).
- The bytes are pinned by **SHA-256**; `<root>/downloads/<id>/DOWNLOAD-PROVENANCE.json` records the URL, the time, the
  host, the consent and the detected type, and the audit log gets a `source.download` event (`DOWNLOADED` or `FAILED`
  with its code). A review created from it names the download (`source_download`); the server checks the record
  against the source bytes and the assessment classification, copies it to `inputs/source-download.json` and lists it
  in the metadata. A design dossier keeps it in `generations/<n>/source-download.json`.
- Routes: `GET /api/links` (`enabled`, configured Confluence host), `POST /api/links/plan` (no network),
  `POST /api/links/fetch` (`LINKS_DISABLED` unless enabled). Refused on a synthetic-only server.
- Command line: `--source-url <https URL>` or `--confluence-page <id or URL>` with **`--allow-download`** on
  `evidence-review`, `document-index` and `llm-assist-prepare` (the record goes next to the output and its
  `downloads/` folder; without `--allow-download` the command stops before any request, `LINK_CONSENT`).

### Calling the model from the local server (v1.30, opt-in)

By default nothing changes: step 02 prepares a prompt and the page makes no network call. When the person who starts the application passes **`iaf app --allow-llm-calls`**, the assistant panel also offers **Call the model now**: the local server sends the prepared request with exactly the guards of `iaf llm-assist-call` (see `llm-assisted-review.md`, *Server-side call from the review workbench*).

- The box lists the providers the server knows (`openai`, `anthropic`: fixed public endpoints, synthetic documents only; `private`: the endpoint of `IAF_LLM_ENDPOINT`, internal or restricted allowed), each with its **endpoint host** and whether it is configured. Credentials are read from the server environment (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `IAF_LLM_API_KEY`); the page never sends or sees one.
- Before sending, it states **what will leave and where**: host and provider, classification, prompt size, image count and bytes (not redacted). A public provider with an internal or restricted document is flagged and the button stays disabled.
- The button needs a model identifier and an **explicit consent for this call** (`allow_external` for a public provider, `allow_private` for the private endpoint; the images of a request prepared with *images leave unredacted* need that confirmation again). Consent is cleared after each call.
- The answer goes through the same validation as a pasted response: proposals are displayed, *Add the verified proposals* and *Confirm transcription* stay the only ways into the draft. Nothing becomes a fact without them.
- Each call is recorded under `<root>/llm-calls/<call-id>/` (`CALL-PROVENANCE.json`, `AI-RESPONSE.json`) and in the audit log (`review.assist_call`, outcome `RESPONSE_VALIDATED`, or `FAILED` with the error code when the request had left). A review created afterwards names its calls (`llm_calls`); the server copies their provenance into `inputs/llm-call-provenance.json`, lists them in the metadata (`llm_call_ids`) and in the Studio-provenance annex of the reports.
- Routes: `GET /api/review/assist/call-options` (`{enabled: false}` unless enabled), `POST /api/review/assist/call` (`LLM_CALLS_DISABLED` unless enabled). Refused on a network preview.

## Tests for this increment

```sh
python -m unittest tests.test_review_workbench tests.test_web -v
python -m unittest discover -s tests -p 'test_*.py' -q
```

The historical CLI remains available and unchanged. The existing Studio (`/`) keeps its need → guarantees → contracts → design → decision path; the review workbench is a second path integrating the advanced tools. **No human approval or technical validity of the architecture is inferred from passing software controls.**
