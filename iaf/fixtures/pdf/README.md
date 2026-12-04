# Synthetic PDF design — PDF intake test (SYNTHETIC)

`synthetic-design.pdf` is a 5-page design summary for a **fictional** order integration (web shop, ERP,
warehouse, bank). No real organization or data. It exercises what the PDF intake (`iaf/pdf_text.py`) **must**
read, and what it **cannot** read and must report as not read rather than guess.

- Built by `tools/build_pdf_fixture.py` (stdlib only). Byte-reproducible: no date, no random identifier, and
  every FlateDecode stream is written as stored deflate blocks, so no byte depends on the zlib build.
  `python tools/build_pdf_fixture.py --check` compares the files with what the builder writes.
- `synthetic-assessment.json`: one human-curated claim per trap, cited by page (`{"page": N}`), with the
  status the evidence review must give.
- Accepted by the synthetic-only Studio preview (`iaf app --demo`).
- Checked by `tests/test_pdf_intake.py`.

## Pages and expected behaviour

| Page | Content | MUST be extracted | NOT read (reported, never invented) |
|---:|---|---|---|
| 1 | Plain text: `Tj`, a `TJ` array with a word gap, `T*` line breaks, escaped parentheses | every sentence, e.g. `Orders flow from the web shop to the ERP over HTTPS.`, `Acknowledgement is synchronous and returned within 2 seconds.` | — |
| 2 | **Scanned-like page**: one grey image (a caption `RETRY 3X THEN PARK` drawn as pixels), no text at all | nothing | the whole page: `no_text`, `likely_scanned`, `picture`; not a unit of the document index; a quotation there is `QUOTE_NOT_FOUND`. Visual reading: embedded picture `img-001` (PNG, page 2); rendered pages 2 and 3 when LibreOffice is available |
| 3 | **Table-like page**: a grid of lines, one text object per cell | cell text row by row: `id source target protocol if-01 web shop erp https if-02 erp warehouse sftp ...` | the grid lines (`vector_drawing`) |
| 4 | **Non-ASCII**: WinAnsi accents (`reçues à Zürich`), and a font whose `ToUnicode` CMap maps two codes to `→` and `€` | `Les commandes reçues à Zürich ...`, `Web shop → ERP: 3 € per 1000 orders` | — |
| 5 | A composite font (`Identity-H`) **without** `ToUnicode` | the title line | 3 glyphs counted as `undecoded_glyphs` and left out of the text |

## Expected evidence review (`synthetic-assessment.json`)

| Claim | Evidence | Status |
|---|---|---|
| `pdf-transport` | page 1, `Orders flow from the web shop to the ERP over HTTPS.` | `QUOTE_PRESENT` |
| `pdf-ack` | page 1, `Acknowledgement is synchronous` | `QUOTE_PRESENT` |
| `pdf-table-row` | page 3, `IF-02 ERP Warehouse SFTP` | `QUOTE_PRESENT` |
| `pdf-latency` | page 4, `commandes reçues à Zürich sont traitées en moins de 5 s` | `QUOTE_PRESENT` |
| `pdf-scan` | page 2, visual | `VISUAL_REVIEW_REQUIRED` (the page has no text) |
| `pdf-not-found` | page 1, `retried five times` | `QUOTE_NOT_FOUND` |

The report lists pages 2, 3 and 5 under *Source content not read by the intake* and names `pdf-scan` as a claim
citing a page without extractable text.
