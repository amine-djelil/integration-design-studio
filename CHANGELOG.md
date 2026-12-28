## 1.33.1 — 2026-12-27 — Decks refused by the interface inventory

- **A deck was refused when a table had one column for both ends and another for the source or the target.** The proposal of `iaf.interface_inventory` contradicted its own check (`INVENTORY_CONFIRMATION`, "One column holds both ends"), so nothing could be confirmed, even when the table was not a list of interfaces. The ends are now read from their two columns when both exist, from the shared one otherwise. The user can still change it.

## 1.33.0 — 2026-12-27 — Interface inventory and pre-analysis

**Before you upgrade.** A migration dossier that passed with 1.32.7 can now get `REVISION_REQUIRED`: the migration checklist has five more controls (see "Controls for flow migrations").

**Experimental.** The pre-analysis (ADR-039) and the rules of an organization (ADR-040) are proposed, not ratified: their contracts, at version 0.1, can still change. They were tested on fictional decks only.

### Controls for flow migrations

The migration checklist had two controls. It now has seven. A migration dossier that does not address the P0 / P1 ones gets `REVISION_REQUIRED`, where it could pass before.

- **Embedded base, 30 → 35 controls.** New for `esb-ipaas-migration`: reference version of the existing flow (`ref.mig.baseline`, P0), equivalence evidence (`ref.mig.regression`, P1, moved from the example organization pack, where it was P0, now that it has a neutral reference), limits of the evidence (`ref.mig.proof_coverage`, P1), existing behaviour kept, fixed or dropped (`ref.mig.behaviours`, P1), no success without the delivery (`ref.mig.completion`, P0). References checked on 2026-12-22: Feathers, *Patterns of Legacy Displacement*, Fowler, NIST SP 800-128, EIP. Priorities are proposed by IAF.
- **Example organization pack, 14 → 15 controls.** New, with no direct public reference: variants of a flow, and number of values per key of a code mapping.
- **Facets, 50 → 56**, one per new question, so that one fact never answers two controls.
- **Search.** On the 20 synthetic paraphrases, the hybrid ranking with the test embedder goes from 17 to 15 at recall@5 (BM25 stays at 14). `RESULTS.json` and the guide are updated.

### Interface inventory (ADR-038)

- **Tables read cell by cell.** `iaf.pptx_tables.read_tables` keeps rows, columns, empty cells, case, merges, strikethrough and hidden slides. The existing slide text, and the quotations checked against it, do not change.
- **Interface inventory and checks, without LLM.** `iaf.interface_inventory` proposes the header rows, the column roles and the announced number; the user confirms them and names the reference system. It then reports empty required fields, values to specify (TBD, "à définir"…), inconsistent directions, repeated identifiers, values that differ between lists, struck rows and a number of interfaces that does not match. New contract `interface-inventory/0.1`.
- **Panel in the review workbench,** step 01, English and French: read the tables, confirm, check, download the inventory as JSON. Nothing is saved with the review.
- **Same findings however the list is presented.** Measured on 768 generated decks (header words, column order, merges, lists over several slides, groups, inherited strikethrough): no finding missed, no false alert. Now read: strikethrough inherited from the cell's list style, a direction written "A to B" / "A -> B" / "A vers B" with the two systems of the row, a list that goes on without its header. A repeated header and a total row are set aside and listed. On headers never used to adjust the reader, 41 of 64 columns and 7 of 8 lists are proposed right: the confirmation stays necessary.

### Pre-analysis (ADR-039, proposed) — experimental

- **Draft of the pre-analysis,** without LLM, from one or several PowerPoint decks: identity, functional need, business flows, technical flows, remarks by severity. Markdown and printable HTML, English or French. Every value cites its slide or comes from the confirmation; what is missing is written "to specify". No verdict is proposed and no remark is a blocker by default.
- **Command `preanalysis`.** The first call writes the confirmations to read and stops (code 2); `--accept deck.pptx=SYSTEM` confirms deck by deck. Nothing is written in a Git repository unless the decks are declared synthetic, and an existing document is never overwritten.
- **Reading of an ordinary general design.** A column "#", "N°" or 1, 2, 3 is no longer the identifier when a column holds the name or the code of the interface; "API / Topic" is a transport. A field without a column names the columns that were not recognised instead of "to specify". Two tables that name the same systems without a common identifier are reported before the confirmation, unless they have the same headers (one list cut over several slides), on the panel and on the command line. New fictional deck `gd-like-deck.pptx`, its findings written before the correction. The 768 generated decks give the same findings as before.
- **Workbench panel.** Same steps on screen, with the three downloads. A confirmation can serve another deck with the same headers; the reference system is always named again.
- New contracts `preanalysis-confirmation/0.1` and `preanalysis-settings/0.1`.
- **Rules of your organization (ADR-040, proposed), experimental.** A declarative file, `interface-rules/0.1`, kept outside the repository: required field, forbidden pattern or transport for a pair of systems, expected pattern by direction, volume limit, allowed values, identifier format. What cannot be read for certain is "not evaluated", never "respected". Fictional pack of eight rules in `examples/interface_rules/`.
- **Measure on your own decks.** `tools/measure_preanalysis.py` compares the findings with the remarks an architect wrote by hand, in a folder outside the repository. It prints counts and minutes only; an uncertain match is left to the architect.

### Consolidation

- **Coverage of the reference controls.** The report says "question raised" instead of `ADDRESSED`: a question is raised, not answered. The recorded status does not change. A review with a declared style, replayed, is reported as different, as it already is since the migration controls.
- **CI.** macOS, Python 3.14 and 3.15, and the interface tests with jsdom on Ubuntu and macOS.
- **Documents.** The state documents no longer describe 1.18; the README says that the interface starts in English. Unused imports removed.

## 1.32.7 — 2026-12-04 — First public preview

- **Bcc residue refused.** Removing the Bcc fields and recipients is no longer the last check. If a removed Bcc recipient still appears anywhere in the bytes kept, the email is refused (`DOCUMENT_TYPE`) and nothing is stored. A recipient is identified by its address, or by a display name of 5 characters or more. The places covered include another property, the unused bytes of a compound-file sector, a copy in the body or in an attached email. The search ignores ASCII case and covers 8-bit and UTF-16 text. An email that names a Bcc recipient elsewhere on purpose (for example the same person in To and Bcc) is therefore refused rather than stored. This answers an unconfirmed report from a counter-review of 1.32.6, whose reproduction was not supplied; it closes every place the report could have meant.
- **README.** The formats read are listed (13, emails included). The test count is no longer a stale number. The three opt-in features that can make a network call are named: links (`--allow-downloads`), Confluence (`knowledge-import --confluence`) and a private LLM endpoint (`IAF_LLM_ENDPOINT`).
- **License.** Apache License 2.0 (`LICENSE`, official text), with `NOTICE`, the `license` field in `pyproject.toml`, and a License section in both READMEs. The vendored FINOS CALM 1.2 schemas keep their own Apache-2.0 notice.
- **Install.** The README clones the public repository `amine-djelil/integration-design-studio`.

## 1.32.6 — 2026-11-20 — Fixes from the counter-review of 1.32.5

A counter-review of 1.32.5 (ChatGPT, read-only, synthetic data) confirmed one blocker and four minor findings. Each is fixed here, with tests that fail on 1.32.5.

The claim of 1.32.1 and 1.32.2 that Bcc is "always" removed was too broad. The exact rule is that Bcc is removed at intake, or else the email is refused when a Bcc field cannot be removed for sure. Either way, nothing with a Bcc is stored.

- **N-01, Bcc behind a NUL, control byte or byte-order mark (blocker).** In `.msg` transport headers (UTF-16 or ASCII), a `Bcc:` line preceded by such bytes was not parsed as a field. It was therefore neither removed nor caught, and it was stored and exported. The residual check now sees a Bcc field name behind any such bytes, and the email is refused (`DOCUMENT_TYPE`) before anything is stored. The same check now runs on every MIME header block of an `.eml`, attached messages included. A top-level `.eml` with such a line is not an email header block, and the intake already refused it (`DOCUMENT_TYPE`).
- **N-02, pictures of an email in the pre-fill.** A confirmed transcription can now cite a picture in an email body (`part`) or an attached picture (`attachment`, a number or a path), but only where the email embeds that picture, rechecked by SHA-256. Any other place is refused (`PROVENANCE_LOCATION_UNKNOWN`). Emails are never rendered, so there is no "not rechecked" case for them.
- **N-03, text I/O guard aliases.** Import aliases are now resolved per scope (module, class, function). An import inside one function no longer hides, or invents, a call in another. Dynamic forms (`getattr`, `importlib`, `functools.partial`) remain out of reach of a syntactic check, and this is documented.
- **N-04, Windows errors.** Only sharing and lock violations (Windows errors 32 and 33) become a 409 conflict when they persist. An access refusal (error 5) is retried, because a folder move reports it while a file inside is open. If it persists, it is raised as it is. A POSIX permission error is never retried and never reported as busy.
- **N-05, restore.** The archive note is removed only after the folder has moved. A restore refused as busy leaves the archived dossier and its note intact, and a retry restores it.

## 1.32.5 — 2026-11-20 — Windows: concurrent archive, restore and update

On `windows-latest` / CPython 3.10, the GitHub Actions run of 1.32.4 passed every test but one. `test_archive_restore_update_mix_keeps_each_project_in_one_place` got a 400 `REQUEST_ERROR` where only 200, 404 or 409 are allowed.

Cause: Windows refuses to move a folder, or replace a file, while another request holds a handle on it. That can be the lock file of a writer that is about to refuse because the project is being archived, or a reader of the index. The move failed with `PermissionError`, which surfaced as an unreadable-input error.

- New `store.replace_with_retry`. On Windows, a replace or folder move is retried for about 2 s on a sharing violation; elsewhere there is one attempt, as before. If the violation persists, it becomes a retryable conflict (409): `PROJECT_BUSY` for a design dossier, `REVIEW_BUSY` for a review, `WORKSPACE_BUSY` for an atomic file write. Previous versions are kept, and an interrupted archive completes when archiving again.
- Used for every replace in the stores: atomic JSON writes, archiving and restoring design dossiers and reviews, publishing a design generation and a review, and the embedding index.
- Tests: `tests/test_replace_retry.py` (retry, persistent conflict, no temporary file left behind). The four HTTP concurrency races were also replayed with sharing violations injected into 40 % of replaces, over five seeds: all passed.

## 1.32.4 — 2026-11-19 — Windows CI: a test-only fix

On `windows-latest` / CPython 3.10.11, the GitHub Actions run of 1.32.3 passed every test except one, the test added in 1.32.3 for the tar extraction fallback (1333 run, 1 error).

The product code was right. The test itself failed on that Python, which has no `data` filter to remove: `mock.patch(..., create=True)` tried to delete the filter a second time on exit. The test now removes the filter by hand, and puts it back only if this Python had it. It passes with the filter (3.13, 3.10.12) and without it.

## 1.32.3 — 2026-11-19 — Windows CI: the last three failures

The GitHub Actions run of 1.32.1 on `windows-latest` / CPython 3.10 passed 1327 of 1330 tests (1.31.0 had 84 failures). The last three failures came from Windows defaults and from the older Python of that runner. Each is fixed here, and the Windows emulation used for verification now reproduces the first one.

- **Fixture zips built on Windows.** On Windows, `zipfile` records the creating system as 0 (MS-DOS) instead of 3 (Unix), which changes the bytes. The six deterministic zip builders (document fixtures, realistic deck, benchmark decks, blind review kit) now set it to Unix on every OS. Existing fixtures and the expert kit (`2811d434…`) are unchanged.
- **Rollback of a dossier migration on CPython 3.10.11.** That Python, the last Windows installer of 3.10, has no tarfile `data` filter. Where the filter is missing, the archive members are now checked by hand: regular files and folders only, relative paths without `..` or a drive, nothing outside the destination, and no set-id or group/other write bits. Otherwise the members are refused (`ROLLBACK_INVALID`).
- **Command shown for signing a decision.** The root path is now quoted for the user's shell: POSIX single quotes, or Windows double quotes. The test compares resolved paths, because a Windows temporary folder can be spelled in its short 8.3 form.

## 1.32.2 — 2026-11-18 — Fixes from the counter-review of 1.32.1

A counter-review of 1.32.1 (ChatGPT, read-only, synthetic data) confirmed F-02, F-04, F-05 and F-06 as fixed. It found that F-01, F-03 and F-07 were only partly fixed (CR-01, CR-02, CR-03), so the claims of 1.32.1 for those three were too broad. All three are fixed here, with tests that fail on 1.32.1.

- **CR-01, Bcc in Outlook transport headers (blocker).** In a `.msg`, transport headers whose lines end with a lone CR kept their Bcc, which was then stored and exported. Transport headers are now split on CRLF, LF and lone CR. Removal now fails closed: if a Bcc field name is still at the start of a line after scrubbing, the email is refused (`DOCUMENT_TYPE`). The canary test now also covers transport headers with lone-CR and LF line ends and mixed-case field names.
- **CR-02, locations of image transcriptions (major).** A transcription read in an image could cite a slide or page that does not exist (slide 999) and still be reported as rechecked against the dossier document. Now:
  - the cited page or slide must exist in the document: a unit of its index, a page without text that the index counts, or a place where the document embeds a picture;
  - an embedded image must be at the cited place, otherwise the save is refused (`PROVENANCE_LOCATION_UNKNOWN`);
  - when an image cannot be rechecked (a rendered page), the session reports `AGAINST_DOSSIER_DOCUMENT_EXCEPT_IMAGE_TRANSCRIPTIONS_NOT_RECHECKED`, never a full recheck.
- **CR-03, text I/O guard (minor).** The guard now resolves import aliases (`import subprocess as sp`, `from subprocess import run`, `import os as fs`, `from io import open as o`, and so on). It also checks the text modes of `tempfile.NamedTemporaryFile`, `TemporaryFile` and `SpooledTemporaryFile`. Negative tests with aliases are added. It remains a syntactic check, not proof of native Windows behaviour.
- **Compound files cut short.** Every sector a stream uses must be in the file, and the last one at least up to the end of the stream's data. The reader no longer pads missing bytes with zeros. Cutting only unused padding at the end of a file is still accepted, and then reads exactly the same.

## 1.32.1 — 2026-11-16 — Fixes from an independent review of 1.31.1 and 1.32.0

An independent review (Codex, read-only, synthetic data) reported seven findings on 1.31.1 and 1.32.0, all reproduced. Each is fixed here, its reproduction turned into a test.

### Emails
- **F-01, Bcc kept in the stored original (blocker).** 1.32.0 kept Bcc out of units and prompts, but stored the original email bytes, Bcc included, and exported them (`input.json`, review sources). Bcc is now **removed at intake, before anything is stored or hashed**, on every path (Design import, review workbench, bundle import, link download, document reader):
  - `.eml`: each Bcc / Resent-Bcc field (folded lines included), at every level, in attached messages and in emails attached as base64 or quoted-printable, is replaced by `X-IAF-Bcc-Removed: at intake`; every other byte is kept.
  - `.msg`: the display Bcc, every stream of a Bcc recipient and the Bcc fields of the transport headers are overwritten in place, embedded messages included.
  - If a Bcc cannot be removed for sure, the document is refused and nothing is stored. New gap `bcc_removed_at_intake`.
  - The pinned SHA-256 of an email is now the SHA of its Bcc-free bytes (`email_documents.fingerprint`); the two email assessment fixtures were regenerated. A review pinned to the original email's SHA is refused (`ASSESSMENT_SOURCE_HASH`); a 1.32.0 email review replays as `RESULT_CHANGED` (its report sentence changed), not as tampered.
  - A canary test feeds Bcc canaries through every path and scans every byte written (files, audit log, ZIP members, decoded JSON, MIME parts, compound-file streams).
- **F-05, compound file streams.** A stream's sector chain must hold exactly the sectors its declared size needs; an empty-chain start is accepted only for an empty stream. FAT, MiniFAT, the root mini stream and the MiniFAT chain itself are checked.
- **F-06, compressed RTF.** The output must be exactly the declared size; uncompressed (MELA) content must have CRC 0 (MS-OXRTFCP). Anything else is `rtf_not_read`, never a partial text.
- 17 malformed compound-file mutants (cycles, out-of-range sectors, directory loops, oversized declarations) must fail fast with a structured error.

### Pre-fill provenance
- **F-03, location fallback (an integration error of 1.32.0).** An unknown location fell back to another unit (an attachment location was "rechecked" against the email body). Locations now match the document index exactly, or are refused (`PROVENANCE_LOCATION_UNKNOWN`).
- **F-02, forged provenance.** A session must name the dossier's own stored document (`PROVENANCE_DOCUMENT_MISMATCH`) and a request this server builds or prepared for it (`PROVENANCE_REQUEST_MISMATCH`). Every quotation is rechecked at its location. A server call must match this server's call record; a pasted response is recorded as `pasted-response-not-verified`. Human decisions are labelled as declared by the user in this tool, not authenticated. A transcription read in an image is rechecked against the document's embedded images, or labelled `NOT_RECHECKED_NOT_AN_EMBEDDED_IMAGE`.
- Saving a dossier whose session names another document, a forged request or an unindexed location now fails. Importing another document in the Design entry drops the previous pre-fill sessions (answers stay, as typed by hand).

### Classification of model calls
- **F-04.** The Studio server takes a call's classification from its own record of the prepared request (and from a saved dossier's stored classification), never from the request body: a request it did not prepare is refused (`ASSIST_NOT_PREPARED`), a relabelled one too (`CLASSIFICATION_MISMATCH`). Model calls attached to a review must match the review's classification. The CLI records its classification as `DECLARED_BY_THE_USER_NOT_DETECTED`. The documentation says plainly that classification is declared by the user: the tool cannot detect confidential content, and public providers are for synthetic or demonstration documents only.

### Windows text I/O
- **F-07, guard blind spots.** The guard is now an importable module (`tools/text_io_guard.py`) with its own tests, and also covers `os.fdopen`, `io.open`, `codecs.open`, `Path.open()` and subprocess text output; 34 subprocess calls now decode UTF-8.
- The CLI now writes UTF-8 when its output is a pipe or a file. On Windows such output defaulted to cp1252, so a result with a character outside it (such as "→") ended in `IO_ERROR`.
- `.gitattributes` wording: no conversion at checkout; the listed text types are normalized to LF when committed.

## 1.32.0 — 2026-11-12 — Emails as sources, LLM pre-fill of the Design need

### Emails (`.eml`, `.msg`) in both entries
- New `iaf/email_documents.py`: an email is read through the shared intake (Design import, review workbench, document index, evidence, visual units, link import). Recognised by its header block, never by its name.
- Units: part 1 is the headers (From, To, Cc, Date as written, Subject; RFC 2047 decoded), part 2 the body (text, else HTML through the existing reader, nothing remote fetched; `cid:` pictures become visual candidates). **Bcc is never read or shown** (gap `bcc_not_shown`). The declared charset is used when it decodes the bytes, else the UTF-8 / Windows-1252 fallback, reported.
- Attachments are read as their own documents (type checked against the content), up to depth 2, 50 per message, 8 MiB each, 30 MiB in all. One that cannot be read is listed with its reason. Evidence cites `{"attachment": 2, "page": 3}` ("attachment 2, page 3"); an attachment of an attached email is `[2, 1]`. New status `INVALID_ATTACHMENT`.
- Encrypted parts (S/MIME, PGP) are reported as not read; signatures as `NOT_VERIFIED`, said so in the report.
- `.msg` (Outlook): new stdlib reader `iaf/cfb.py` (Compound File, bounded and loop-checked). Subject, sender, To/Cc, date, body (text, else HTML, else compressed RTF with CRC-checked LZFu and plain-text conversion; otherwise `rtf_not_read`, never guessed), attachments (files and embedded messages; OLE objects and by-reference attachments listed as not read). Not done: named properties, recipient table details, HTML rebuilt from RTF.
- Redaction patterns apply to headers and body.

### LLM pre-fill of the Design need
- New operation `prefill` (`iaf/prefill.py`): after a document import, the model proposes an answer to each question of the need from a closed list of 43 questions with their value types and allowed values. `contract` and `preferred_pattern` are never asked.
- Each proposal carries its quotation and location. A quotation not found in the document needs an explicit override (`QUOTE_NOT_FOUND_ACCEPTED`); an unknown question, a value not allowed or a duplicate is refused; a question without proposal stays unknown, never defaulted. Proposals read in an image need a recorded confirmation.
- Studio: "Propose answers with the LLM", then Accept / Edit / Reject per proposal. Nothing is filled without a decision and nothing is saved before the normal Save. Two paths: copy the prompt and paste the answer, or a server-side call when the app runs with `--allow-llm-calls` (consent per call).
- Provenance: the dossier records which answers come from an accepted proposal, with the document SHA-256, the quotation and location, the request and response SHA-256 and the call record; re-checked on save. Without a pre-fill, inputs and outputs are unchanged.
- CLI: `llm-assist-prepare --op prefill --source DOC` (`--redact`, `--visuals`, `--source-url`), then `llm-assist-import` or `llm-assist-call`, which write `prefill-review.json` with every proposal `PENDING`.
- An email can be pre-filled from: a proposal cites the email part or the attachment page.

## 1.31.1 — 2026-11-12 — Windows: the suite passes, files stay byte-exact

The Windows CI job (`windows-latest`) failed 84 tests on 1.31.0. Two causes, both platform defaults, none in the review logic:

- **Line endings at checkout.** Git on Windows converted text files not listed in `.gitattributes` (`.txt`, `.html`, `.js`, …) to CRLF. These files are pinned by SHA-256, so the tool correctly reported them as changed (`ORG_SOURCE_TAMPERED`, `ASSESSMENT_SOURCE_HASH`). `.gitattributes` now starts with `* -text`: every file is checked out byte for byte as committed, on every OS.
- **Text I/O defaults.** Reads without an encoding used cp1252 on Windows, which silently turned UTF-8 characters into other characters and changed digests (`DECISION_STALE_SOURCE`, `CONTEXT_STALE_DECISION`, `DOSSIER_STALE`) or raised `UnicodeDecodeError`; writes without `newline` produced CRLF. Every `read_text`/`write_text`/text-mode `open` in `iaf/`, `tools/`, `tests/` and `evaluation/` now states `encoding='utf-8'`, and every text write states `newline='\n'`.
- **Paths in outputs.** Relative paths recorded in knowledge-search locators, the qualification summary and two tests now use `/` on every OS (`as_posix()`).
- **Guard.** `tools/check.py` refuses any new `read_text`/`write_text`/text-mode `open` without an explicit encoding (and `newline` when writing), so the regression cannot come back.
- Verified here by replaying the suite on a Windows-style checkout (`core.autocrlf=true`) with Windows text I/O defaults emulated (cp1252, CRLF): 84 failures reproduced before, none after.

## 1.31.0 — 2026-11-12 — Every spec format, links, search by meaning, fuller PPTX reading

### Every usual spec format in both entries
- New `iaf/documents.py`: one intake for the Design import and the review workbench. Word, PDF, PowerPoint, Markdown, plain text, HTML (wiki/Confluence exports), OpenDocument (ODT, ODP, ODS) and Excel (XLSX). The type comes from the content; a name announcing another type, legacy binary formats (`.doc`, `.ppt`, `.xls`) and macro-enabled files are refused. Same safety rules as the existing readers (size, member count, compression-ratio and cell limits, safe XML, HTML parsed without fetching anything, encoding detection with a reported Windows-1252 fallback).
- One unit model (slide, page, section, block, sheet) with gaps: hidden sheets/rows/columns/slides, formulas without a stored value, scripts and active content, pictures. XLSX dates read as `serial (ISO date)`.
- Evidence: exactly one location key (`slide`, `page`, `section`, `block`, `sheet` with optional `row`/`cell`); new statuses `INVALID_SECTION`, `INVALID_BLOCK`, `INVALID_SHEET`, `INVALID_ROW`, `INVALID_CELL`. The Design import limit is now the review source limit (8 MiB). Existing PPTX/DOCX/PDF results are byte-identical. The Design import shows the text; it does not fill the need automatically.

### Import from a link
- Confluence page or https URL, off unless the app is started with `iaf app --allow-downloads` (refused on a synthetic-only server). Per-download consent naming host and classification; https only, no credentials in the URL, no cookies, same-host redirects only, media type checked against the detected type, 8 MiB, 30 s. The Confluence token (`IAF_CONFLUENCE_TOKEN`) only goes to the site in the new `IAF_CONFLUENCE_URL`. Bytes pinned by SHA-256 in `<root>/downloads/<id>/DOWNLOAD-PROVENANCE.json`, audit event `source.download`, provenance carried into the review or design dossier. CLI `--source-url` / `--confluence-page` with `--allow-download`.

### Search by meaning (ADR-037, proposed)
- New `iaf/embeddings.py`: optional embedding retrieval next to BM25, which stays the default. Embedders: private endpoint (`IAF_EMBED_ENDPOINT`), local model on this computer (`IAF_EMBED_LOCAL_URL`, loopback only), a lexical test embedder, and plugins (`iaf.embedders`). Same transfer rules as the LLM: public embedders synthetic-only, private endpoint with consent, a query is internal by default.
- `iaf knowledge-embed` builds `EMBEDDINGS.bin` + `EMBEDDINGS.json` (`knowledge-embedding-index/0.1`); stale entries are never used; a different embedder or model is refused. `knowledge-search --semantic` fuses BM25 and vector ranks (RRF, k=60); an entry containing every query term is never dropped. `challenge --semantic` cites only retrieved ids. Workbench: "Search by meaning" when `iaf app --embedding-index` is set.

### Fuller PPTX reading
- chartex charts (waterfall, treemap, histogram, funnel, sunburst, box) read from their data cache, in PPTX and DOCX.
- Chart values also shown as displayed (`q1=0.25 (25%)`, documented subset of Excel formats); a quote matches the raw or the displayed value.
- Text probably not visible is warned about, never dropped: off the slide, invisible colour (no fill, transparent, same as the background), hidden shape, font under 2 pt. Quotes on a hidden slide carry `on_hidden_slide`. Badges in the preview and a report section. Existing decks are byte-identical and trigger no new warning.

## 1.30.0 — 2026-11-11 — Pattern catalogue, PDF intake, workbench LLM call, signed decisions

### Studio pattern catalogue beyond two delivery patterns (ADR-035, proposed)
- Four sourced patterns are now proposed and evaluated by the Studio: `studio.pubsub-fanout`, `studio.file-transfer`, `studio.saga-compensation`, `studio.api-led-layers` (pattern library 0.2.0, `studio_selectable` now a boolean with a required `studio` block). Optional guided questions `fan_out`, `batch_files`, `multi_step`, `compensation_possible`, `system_composition`; declared `pattern_facts`.
- The Studio gives each of the six candidates a verdict (fits / does not fit / to qualify) with reasons and the questions still missing; the architect chooses. The review adds `pattern-fit` (a contradiction blocks), `pattern-structure`, `pattern-controls` (n/N declared) and a human `pattern-review`; each undeclared fact is an open human point. Starter briefs point to their pattern.
- Needs that do not trigger the new patterns give the same results as before (demos and benchmarks: 745 files, 0 difference); existing dossiers replay as `IDENTICAL_UNDER_CURRENT_ENGINE`.

### PDF intake (stdlib only)
- New `iaf/pdf_text.py`: page tree, object streams, Flate/LZW/ASCIIHex/ASCII85/RunLength with predictors, `Tj`/`TJ`/`'`/`"` text through `ToUnicode` or standard encodings, form XObjects. Not read and reported: pages without text (likely scanned), pictures, drawings, undecodable glyphs, unsupported filters; JavaScript, embedded files and forms are listed as active content and never executed. Encrypted PDFs are refused (`PDF_ENCRYPTED`); size, page, object, depth and decompression limits (`PDF_LIMIT`).
- Pages are evidence units (`{"page": N}`, `INVALID_PAGE`), document-index units, preview rows with gaps, and visual units for LLM reading (embedded images, or pages rendered through LibreOffice). Synthetic fixture built reproducibly by `tools/build_pdf_fixture.py`. The Studio document import still accepts PPTX and DOCX only.

### Model call from the review workbench
- `POST /api/review/assist/call`, off unless the app is started with `iaf app --allow-llm-calls` (refused on a network preview). Same guards as `llm-assist-call`: closed request fields (no credential or URL from the browser), per-call consent mirroring `--allow-external` / `--allow-private` / `--allow-unredacted-visuals`, images re-verified against their pins. The response goes through the existing validation; nothing is applied automatically. Each call is recorded under `<root>/llm-calls/<id>/` with `CALL-PROVENANCE.json`, logged (`review.assist_call`) and can be linked to the review it informs.

### Signed decisions (ADR-036, proposed)
- Optional SSH signatures (`ssh-keygen -Y`, namespace `iaf-decision`) on decision records, verified against `<root>/allowed_signers` (and an optional per-dossier file). Approval statuses: `DECLARED_NOT_AUTHENTICATED`, `SIGNED_VERIFIED`, `SIGNED_UNTRUSTED`, `SIGNATURE_UNVERIFIABLE` (ssh-keygen absent, does not block), `SIGNATURE_INVALID` (read-only display, writes and exports refused).
- CLI `decision-sign`, `decision-record --sign-key`, `decision-verify`, `decision-canonical`; the web app never handles private keys and shows the command and the hash to sign (the local root path is masked on a network preview). Verified on display, every write, replay, migration and export (`decision-signatures.json`). A signature proves possession of a listed key, not organizational authority.
- Compatibility: unsigned records are unchanged. A signature added later is a new `iaf-dossier-signature/0.1` record that IAF 1.29 and earlier read as a broken chain (fail closed).

### Fixes
- **Published schemas**: `iaf/schemas` now holds the full generated set (49; six contracts were missing and two were stale and stricter than the code, e.g. `knowledge-source` rejected IAF's own checklists). `tools/check.py` and a test fail on any drift.
- **Review read during an archive or restore**: a lock-free read (review view, design seed, create-from) that lost the race answered 422 `READ_ERROR`; it is now a clean 404 `NOT_FOUND` (found by the CI replay of this release).
- **HTTP listen backlog** raised from 5 to 64: under load, simultaneous connections beyond the backlog were reset on macOS (the intermittent concurrency test failure).

## 1.29.1 — 2026-11-11 — Organization-neutral repository

- **Employer-specific context and an internal tool name removed** from the whole repository: documentation (ADR-007, ADR-009, ADR-020 and their French versions, design workflow EN/FR, a release note), the workbench boundary placeholder (`partner-to-platform`), synthetic fixtures, tests, the benchmark builder, and historical verification records (v1.7, v1.15), which were edited textually. Neutral wording is used instead ("integration platform", "legacy ESB", "organization rules", "any organization-specific context").
- **CLI behaviour change — source adapter renamed**: `source-import --adapter` now accepts `migration-plan` (formerly an internal tool's name); there is no alias for the old value, which is now rejected by argument parsing. The adapter is still a read-only bridge; its `source-evidence/0.1` output now records `adapter: migration-plan/0.1` and `origin: migration-plan target-design export`. The synthetic fixture is now `examples/design/migration-plan.synthetic.json` (mirror in `iaf/fixtures/design/`); `evidence/design-v0.2/adapter-check.json` updated accordingly.
- **Synthetic ids renamed** to neutral ones: boundary `platform-to-erp` (edi-cross-boundary benchmark case, deck included), claim `mft-platform` and boundaries `platform-service` and `consumer-platform` (`examples/evidence/synthetic-assessment.json`), each formerly carrying the team name. Benchmark fixtures regenerated with `tools/build_architecture_benchmark_fixtures.py` (only the edi-cross-boundary case changes; the other five are byte-identical), technical-warrant fixtures with `tools/build_technical_warrant_fixtures.py`, the semantic-challenge bridge and manifest repinned, and the decision/context/stress/organization fixtures pinned to the synthetic assessment repinned (mirrors in `iaf/fixtures/`). Benchmark (architectures, semantic, technical) and demo (`demo`, `design-demo`, `review-demo`, `guide-demo`, `behavior-demo`) outputs are identical to 1.29.0 once SHA-256 values, generated ids and timestamps are normalized and the renamed ids and texts are mapped.
- **New permanent guard** `tests/test_no_employer_context.py`: scans every tracked file and the text of every member of every tracked ZIP container (PPTX, DOCX, ZIP), nothing excluded; the patterns are stored ROT13-encoded so the test does not spell the names. `tests/test_design.py` keeps its vendor-word check and uses the same encoded patterns for organization names.
- No version bump (the package version stays 1.29.0).

## 1.29.0 — 2026-11-11 — Visuals read by the LLM, chart data read deterministically

The design rule of the v1.18 audit (chantier 2) is applied to visuals: the LLM reads and proposes, a human confirms, the engine verifies. The intake itself still never interprets an image.

### Charts read from their data cache (no LLM)
- New `iaf/chart_data.py`: PPTX and DOCX charts are read from the chart parts' XML caches (type, title, axis titles, series, categories, values with format code). Statuses `READ`, `CHART_CACHE_MISSING`, `CHART_PART_MISSING`, `CHART_UNREADABLE`, `CHART_TOO_LARGE_NOT_READ`; the embedded workbook is never opened; limits on part size, series, points and chart count.
- Chart text is quotable evidence: a quote that lies entirely in one chart's text is `QUOTE_PRESENT` with `found_in: chart`. It is indexed under `[chart]` for the LLM assistant and shown in the workbench preview ("Chart data: …"). Read charts are no longer listed as intake gaps; unread ones still are, with their status.
- Decks without charts give byte-identical output (14 existing decks checked).

### Visuals read by the LLM (PPTX and DOCX)
- New `iaf/visual_units.py`: embedded pictures (PNG/JPEG/GIF sent; EMF/WMF/SVG/TIFF/BMP listed as not sendable; external links never fetched), and optionally a PNG render of each slide or page carrying visuals through LibreOffice when it is installed (subprocess with timeout, throw-away profile, external relationships removed). Every image is pinned by SHA-256. Limits: 40 images, 4 MiB each, 24 MiB in total; refused, never downscaled.
- `llm-assist-prepare --op extract --visuals none|embedded|rendered` (default `none`: request byte-identical to 1.28). Images are sent as content parts by the three adapters (OpenAI `input_image`, Anthropic `image`, private endpoint `image_url`); public providers stay synthetic-only, internal/restricted documents need the private endpoint. Redaction cannot apply to images: visuals with redaction patterns on a non-synthetic document are refused unless `--allow-unredacted-visuals` is given (recorded). `CALL-PROVENANCE.json` records image count, bytes and SHA-256 list.
- **Visual claims** cite a sent image and its location, carry a transcription, and get `LLM_TRANSCRIBED_REVIEW_REQUIRED`, `basis: llm_proposal`; they never enter the claims draft automatically (`visual-claims-to-confirm.json`). In the workbench (step 02, *Read visuals with the LLM*) they are listed apart with a **Confirm transcription** action; a confirmed claim enters with `visual` evidence (`VISUAL_REVIEW_REQUIRED`) and the image SHA-256 in the Studio provenance.

## 1.28.1 — 2026-11-11 — Neutral benchmark, client name removed

- **Real client name removed** from the documentation (validation campaign, compact state, two release notes, a v1.13 verification note) and from a redaction placeholder in the workbench; neutral wording ("restricted client PowerPoint", "client data") instead.
- **Expert metrics**: an unaddressed reference control is now listed once among the IAF items (`reference:<id>`); it was also listed as an open point, which skewed precision and false positives.
- **Synthetic architecture benchmark made neutral**: the six PPTX decks no longer carry python-pptx template metadata (author "Steve Canny", "generated using python-pptx", 2013 dates, template application name); `tools/build_architecture_benchmark_fixtures.py` now writes fixed fictional metadata ("IAF synthetic benchmark", 2026-11-06, revision 1, empty keywords/comments) and a byte-reproducible archive (fixed member times, stored members). The 12 option titles now state what each option does without judging it (e.g. "Direct synchronous API treating 200 as business completion" → "Synchronous REST call to the ERP order API, response used as the confirmation"); option ids, criteria, ratings, claims, policies and expectations are unchanged. Benchmark, semantic-challenge and technical-warrant fixtures regenerated and repinned (mirrors in `iaf/fixtures/`); the architecture, semantic and technical benchmark outputs are identical to 1.28.0 once SHA-256 values and the option titles are normalized. The blind review kit test also checks the deck metadata and the absence of judging words in option titles.

## 1.28.0 — 2026-11-11 — External validation kit and realistic PPTX intake (lot 7)

### Blind external review kit (T-C11)
- `tools/make_blind_review_kit.py` builds a byte-reproducible kit (date derived from the pinned contexts): START-HERE in English and French (about 25 min per case, at least three common cases), a review form per case in EN and FR (verdict per option, preferred option, findings with severity and evidence, applicable policies, open points, time spent), the six synthetic PPTX sources, the fictional policy pack, blank `expert-review-record/0.1` files per reviewer slot, `SHA256SUMS.txt`. Options `--deadline`, `--contact`, `--reviewer-slots`.
- **Blindness enforced by test**: the kit is unzipped (PPTX XML included) and searched for every expected value, pin, IAF result digest and answer-key word; a planted-leak test proves the check works. Option ids are now ordered per case by SHA-256 so the risky option is no longer always `option-a`.
- **Two-phase analysis** (`tools/analyze_expert_reviews.py`, `iaf/expert_campaign.py`): phase A collects blind records and writes `BLIND-RECEIPT.json`; phase B runs IAF and the matching sheets; `analyze` refuses edited blind records (`EXPERT_TAMPERED`) or a changed IAF result (`EXPERT_STALE`) and reports recall, precision, omissions, false positives and inter-reviewer agreement. Publication gate: `PUBLISHABLE` only with at least 2 independent reviewers on at least 3 common cases.
- `iaf/expert_metrics.py`: optional fields (`option_verdicts`, `preferred_option`, `attribution`, per-finding `option_id`/`evidence`), percent agreement and Cohen's kappa, duplicate reviewers refused.
- Docs: `docs/expert-review-protocol.md` (EN/FR) rewritten with "After the reviews come back"; `verification/expert-review/REPORT-TEMPLATE.md`. The pipeline is rehearsed in tests with records labelled SIMULATED — NOT TO BE REPORTED.

### Realistic synthetic deck and PPTX intake
- `tools/build_realistic_deck.py` builds a reproducible 33-slide fictional deck (`examples/realistic_deck/`) with the traps of real decks: tables, merged cells, notes, groups, charts, hidden slides, text in images, alt text, master footers, long lists, non-ASCII, split runs, moved slide, empty slides.
- **Fixes found with it**: slides are numbered in presentation order (a moved slide shifted every later number); words split across formatting runs no longer get a space inserted; speaker notes given to the LLM assistant are attached to the right slide, oversized notes are reported and malformed notes fail closed.
- **Content not read is now reported, never invented**: pictures, charts, SmartArt, embedded objects, media, alt text, hidden slides, slides without text, master/layout text and truncated units are listed in the document index, the evidence index, `REVIEW.md` ("Source content not read by the intake") and the workbench preview (badges per slide and a summary box, EN/FR). Text-only decks are unchanged; extraction of the 14 existing decks is byte-identical.
- **Behaviour change**: a quote that only matched because of the old space between formatting runs is now `QUOTE_NOT_FOUND`.
- The realistic deck no longer depends on the zlib build (PNG in stored deflate blocks, embedded workbook rewritten with stored members); its pin is tied to python-pptx 1.0.2 / xlsxwriter 3.3.1 and the rebuild test skips the pin comparison with other versions (reproducibility is still checked).

### Tests
- 978 → **1012 test cases**, plus jsdom e2e for the intake gaps.

## 1.27.1 — 2026-11-11 — Decision records in the Studio

- **Studio decision area** (`/`, review tab): below the canonical ArchitectureDecision list (kept as is), a "Decision records" view shows each `iaf-dossier-decision/0.1` record: outcome, rationale, version (`target.revision`) and run, time, declarant, `DECLARED_NOT_AUTHENTICATED` with the "declared, not authenticated" wording, and the SHA-256 chain status. A canonical decision without a record (pre-1.27 dossier, interrupted write) is shown as a "Missing decision record" marker, never invented.
- **Same view in the review workbench** (`/review`, "Review decision and minutes"): one shared helper (`decisionRecordsView` in `iaf/ui/dossier-store.js`), same fields and wording. French in `iaf/ui/i18n.js`.
- **Broken chain surfaced**: `GET /api/projects/{id}` and `GET /api/review/cases/{id}` now answer with `decision_chain` (`EMPTY` / `INTACT` / `BROKEN`, `broken_at`, `verified`, `files`) instead of failing when a record was modified, removed or reordered. Only the verified prefix is returned, `approval.status` is `CHAIN_BROKEN`, the page shows a clear warning and hides the decision form. Every write, rerun, export and the sidebar row still refuse such a dossier (`DOSSIER_INTEGRITY`, unchanged).
- Project payload: new `decision_chain` and `missing_decision_records` (`architecture_decision`, `outcome`, `rationale`, `decided_at`, `run`, `record: MISSING`); `dossier_decisions`, `approval` and `decision_records` are unchanged. `iaf/dossier_store.py` gains `decision_chain(path)`; `read_decisions` keeps raising on a broken chain.
- Tests: `tests/test_decision_records_view.py`, jsdom `tests/ui/ui_studio_decision_e2e.mjs` (EN, FR, broken chain).

## 1.27.0 — 2026-11-11 — Guided forms, one dossier store, decoupled engine

### One dossier, one store (ADR-033 step 3 — implemented, pending maintainer ratification)
- **Single store** `<root>/dossiers/<id>/` for both kinds (`kind: design|review`), with archived dossiers under `dossiers/_archived/`. Ids keep their `p-`/`r-` prefixes, so `/#project=p-…` and `/review#case=r-…` still open the dossier and every existing route still works.
- **One decision record** `iaf-dossier-decision/0.1` (append-only, SHA-256 chained) for Studio decisions and review approvals or minutes. Approval stays `DECLARED_NOT_AUTHENTICATED`. New route `POST /api/review/cases/{id}/decision`: the review is recomputed first (`REVIEW_RESULT_CHANGED` if it no longer matches); the case itself stays immutable.
- **Migration** `iaf migrate-dossiers --root R [--dry-run|--apply|--rollback] [--skip ID]` (default `--dry-run`): backup tar with a SHA-256 manifest, full replay of every dossier before and after (designs with ADR-032 equivalence, reviews by recomputation), byte comparison, `MIGRATION-REPORT.json`, audit events `dossiers.migrate` / `dossiers.rollback`. Any mismatch aborts with the old trees untouched; rollback restores them byte for byte and refuses if a migrated dossier changed since. Run it with the application stopped.
- **Until migrated, old dossiers are read-only**: they are listed and opened, and any change answers 409 `MIGRATION_REQUIRED`. The home page shows a banner. `GET /api/dossiers` reports `storage: UNIFIED` or `UNIFIED_WITH_LEGACY_READ_ONLY`.
- Reviews created before 1.27 replay as `IDENTICAL_LEGACY_SCOPE_ORDER` (only the key order of fact scopes in the evidence report differs); new reviews render that report from the sorted result.
- **Per-review lock**: archive, restore, decision/minutes and create-from take the review's lock (root move lock first, then dossier lock). Conflicts answer 409 `REVIEW_BUSY` / `REVIEW_STALE`.

### Guided forms in the review workbench (T-E01 part 2)
- **Step 04 Organisation**: policy pack, sources with text snapshots (SHA-256 computed in the browser), policies, declared exceptions and the design context, without writing JSON. Renaming a source or policy updates every reference.
- **Step 05 Design**: HLD / Detailed Design details of the proposed option in eight groups. An unticked or emptied element stays a visible `NOT_SPECIFIED` gap.
- **Step 03 Risk**: stress scenarios (effects kept aligned on every alternative), criterion dependencies and technical constraints (values typed by unit).
- The JSON editors stay the source of truth; choices come from the current alternatives dossier and assessment; pins use the existing "Recompute fingerprints" flow.

### Studio (T-E03)
- A "What this status means" panel explains Draft / Partial / Continue / Blocked: Partial with human arbitrations is the normal outcome of a sound design; it lists what Continue would require and the human points left. Engine statuses are unchanged.
- **Topology starters** `brief-catalog/0.1` (`iaf/brief_catalog/`): pub/sub fan-out, B2B file transfer, saga with compensation, API-led layers. Each is a full `design-brief/0.1` with public references (title, URL, section). They seed a new Studio dossier and the review skeleton; the Studio still proposes its two delivery patterns.

### Engine and extensions (T-A02, T-A07 — ADR-034, proposed)
- `iaf/engine.py` imports only the kernel (`model`, new `registry`). Built-in finding sources (design, pilot, policy) are injected by the application layer (`iaf/finding_sources.py`).
- **Opt-in plugins** through entry points `iaf.finding_sources`, `iaf.predicates` (`x-` ops) and `iaf.providers`, loaded only when named (`--plugins` or `IAF_PLUGINS`). Loaded plugins are recorded in the analysis and run provenance; replay with different plugins is refused (`PLUGIN_MISMATCH`). Without plugins, outputs are byte-identical.

### LLM adapters (T-B03, T-B06)
- One adapter per provider (OpenAI responses, Anthropic messages, private OpenAI-compatible endpoint) and a registry. A truncated answer fails with `LLM_TRUNCATED` and is never parsed. The output budget is derived from the response limits (overridable with `--max-output-tokens`, recorded in `CALL-PROVENANCE.json`).
- The kernel's ADVISORY mechanism is documented as reserved: LLM outputs point at no rule and cite no dossier evidence.

### Command line (T-A05)
- `iaf/cli.py` is split into `cli_core`, `cli_design`, `cli_review`, `cli_knowledge`, `cli_llm`, `cli_bench`; every command, option and help text is unchanged.
- **Behaviour changes**: options that the chosen mode silently ignored are now refused (exit 4): `llm-assist-prepare` operation-specific inputs, `knowledge-import --space/--label/--kind` contradictions, `expert-metrics --record/--case-id`, `llm-assist-call --allow-private` with a public provider and `--allow-external` with `private`. `knowledge-import --issuer` is required for Markdown and Confluence and refused with `--reviews`. The hidden `app --strictPort` is removed. `llm-call --timeout` accepts decimals.

### Fixes
- Concurrent archive or restore of the same project or review could answer 400 "local storage error"; moves are now serialised by a root lock and the loser gets 404 / 409.

### Tests
- 855 → **969 test cases**, plus jsdom e2e for the three forms, the starters and the unified store. New: HTTP concurrency (10 clients on a real server), seeded property tests on `engine.predicate`, `engine.applicability` and `context_rules`, plugins, LLM adapters, CLI per domain (CLI coverage 58% → 99%), dossier migration.

## 1.26.0 — 2026-11-10 — English-first tool: reports, demo data, knowledge base and documentation (FR kept)

From this version on, changelog entries are written in English. Earlier entries keep their original French.

### Reports and engine texts (planned as 1.25, delivered here)
- **Generated reports in English by default**: DECISION-REVIEW, EVIDENCE-REVIEW, ORGANIZATION-GOVERNANCE, HLD/DD drafts, DESIGN-COVERAGE, ADR drafts, stress and dependency reviews, technical warrants, benchmarks, expert forms, contextual rules, git review, LLM advisory, Studio DESIGN.md and the guided questions.
- **French on demand.** Use `iaf --lang fr <command>` or `IAF_LANG=fr` from the command line. In the application, reports follow the screen language through the `X-IAF-Lang` header, falling back to the server default (`iaf app --lang en|fr`).
- **New module `iaf/i18n.py`.** It provides `tr()` and `language()`, and merges the French catalogue fragments in `iaf/i18n_fr/` (`decision`, `governance`, `studio`, `evaluation`; about 830 entries). A conflicting translation of the same English text is refused at load time.
- **Machine data is never translated**: codes, statuses, identifiers and JSON keys. Human sentences stored in results are now in English; only rendered text goes through `tr()`. The scope notice is English and is translated at render time (`assurance.scope_notice()`).
- Guidance pages (`iaf/guidance/*.md`) are in English, with `.fr.md` copies picked automatically in French mode.
- Existing dossiers recorded with French engine texts show `CHANGED_UNDER_CURRENT_ENGINE` and must be replayed (ADR-032). This was accepted by the maintainer: only test data existed.

### Demo data, packs and knowledge base
- Translated to English: the embedded knowledge base (`iaf/knowledge/*.json`), the pattern catalogue, the optional knowledge packs, the synthetic-orders review cluster, the Studio demo data (`pilot.demo_input`, `iaf/demo.py`), the design, guided, governance and contextual examples, and the architecture benchmark cases.
- The benchmark decks were regenerated with their builder, so quotations still match the slides. Every SHA-256 pin was recomputed (repin, builders) and the `iaf/fixtures` mirrors are byte-identical. `evidence/demo` and `evidence/guided-v0.4` were regenerated.
- Metadata of real references (titles, authors, URLs, locators, statuses) is kept exactly as it was, including a few French locators written earlier.

### Documentation
- **English first.** `X.md` is now English and the French text is kept as `X.fr.md`. The old `X.en.md` copies are removed, and every page carries a language-switch line.
- The English quick start is `START-HERE.md`; `COMMENCER-ICI.md` stays in French.
- The 33 ADRs, the guides, README, CONTRIBUTING and GOVERNANCE are all translated, and every relative link resolves.
- Not translated: `docs/releases/` and `verification/` (historical records).

### Tests
- 828 → **855 test cases**. New: `test_i18n_reports.py`, which checks catalogue completeness, placeholders and the absence of conflicts, plus `test_i18n_decision`, `test_i18n_governance`, `test_i18n_studio` and `test_i18n_evaluation`, which check English by default, French on demand and stored results independent of the language.
- The jsdom check `ui_i18n_e2e.mjs` now also verifies that a review run from the French screen produces French reports, and an English one from the English screen.

## 1.24.0 — 2026-11-10 — Interface en anglais, français en option (i18n, 1re partie)

- **Interface en anglais par défaut.** L'accueil, la conception, l'atelier de revue, les formulaires, les validations et les messages, soit environ 600 libellés, sont écrits en anglais dans le code (`app.js`, `home.js`, `review.js`, `review-forms.js`, `index.html`, `review.html`). La correspondance anglais → français est dans `iaf/ui/i18n.js`, chargé en premier sur chaque page.
- **Français disponible.** La langue se choisit dans cet ordre :
  1. un sélecteur EN/FR en haut de chaque page ;
  2. `?lang=fr` ou `?lang=en` dans l'adresse ;
  3. le choix mémorisé par le navigateur ;
  4. la langue par défaut du serveur, `iaf app --lang en|fr` (anglais si rien n'est précisé).

  Les textes statiques des pages sont traduits au chargement ; les textes dynamiques passent par `tr()`. Un texte absent du catalogue s'affiche en anglais.
- **Terminologie anglaise** : *assessment* pour la grille d'évaluation, *alternatives dossier* pour le dossier d'alternatives, *fingerprint* pour l'empreinte, *Design / Review* pour les deux portes d'entrée.
- **Pas encore traduits** : les rapports générés (`DECISION-REVIEW.md`, HLD/DD…) et les textes produits par le moteur restent en français. Ils passeront en anglais en v1.25, avec l'option `--lang` ; les démonstrations, les packs et la documentation suivront en v1.26.
- 823 → **828 cas de test** :
  - `tests/test_i18n_ui.py` : chaque `tr()` a sa traduction française, il ne reste plus de français dans le code ni dans les pages, et `i18n.js` est chargé en premier ;
  - `tests/test_web.py` : langue par défaut et option `--lang`.

  Les tests e2e jsdom sont passés en anglais, et le nouveau `ui_i18n_e2e.mjs` vérifie l'anglais par défaut, le français à la demande et mémorisé, et le retour à l'anglais.

## 1.23.0 — 2026-11-10 — Un seul dossier d'architecture, deux portes d'entrée (ADR-033, étapes 1 et 2)

- **Une seule application.** L'accueil `/` propose **Concevoir** (à partir d'un besoin) et **Revoir un design** (à partir du document présenté). La liste **Mes dossiers** réunit les dossiers de conception et les revues : chaque ligne affiche son type et son origine. La liste des dossiers archivés est commune, avec une restauration propre à chaque type. L'atelier gagne un lien « ← Mes dossiers ». Les liens directs `/#project=p-…` et `/review#case=r-…` ouvrent un dossier. Côté serveur : `GET /api/dossiers` et `GET /api/dossiers/archived`, qui lisent les deux stockages existants sans rien migrer.
- **Soumettre à revue.** Le bouton se trouve sur un dossier de conception enregistré. Il ouvre l'atelier avec un dossier d'alternatives prérempli : le besoin et les alternatives de la révision courante, recalculés de façon déterministe et épinglés par SHA-256. Le relecteur importe le document réellement présenté, en relève les faits et les contrôles, puis relie les critères aux contrôles dans le formulaire de l'étape 03. À l'exécution, l'épingle est revérifiée : `ORIGIN_STALE` ou `ORIGIN_INVALID` en cas d'écart. La revue enregistre :
  - si le besoin et les alternatives sont repris tels quels (`AS_SEEDED`) ou modifiés (`EDITED_AFTER_SEED`) ;
  - si le dossier de conception a évolué depuis.
- **Repartir en conception.** Le bouton se trouve sur une revue qui contient un dossier d'alternatives. Il crée un dossier de conception qui reprend l'objectif, l'émetteur de la première étape, le destinataire de la dernière, l'objet métier et le premier critère d'acceptation. Contrat, patron, reprises, idempotence, exemples et mapping restent des **inconnues explicites**, et les questions ouvertes de la revue sont rappelées. L'épingle porte l'empreinte du dossier d'alternatives et est revérifiée à la création (`POST /api/projects/from-review`).
- **Provenance hors des entrées.** Elle est enregistrée dans `origin.json` à côté du projet et dans `metadata.origin` pour une revue. Les empreintes des entrées, le rejeu (ADR-032) et les dossiers créés avant la 1.23 sont inchangés. Le journal d'audit trace `origin_kind`. Aucune décision ne passe d'un dossier à l'autre.
- **ADR-033** : étapes 1 et 2 réalisées. L'étape 3 (stockage et décision uniques, migration vérifiée par rejeu) est proposée, à décider.
- 811 → **823 cas de test** (`tests/test_dossiers.py`, `tests/test_web.py`). Nouveaux e2e jsdom :
  - `ui_dossier_e2e.mjs` : conception, soumission à revue, liens au formulaire, revue exécutée, retour en conception, liste unifiée ;
  - `ui_archive_e2e_v123.mjs` : archivage avec les scripts compagnons chargés comme dans la page servie.

## 1.22.0 — 2026-11-10 — Formulaire guidé des alternatives et validation en direct (T-E01, 1re partie)

- **Formulaire guidé de l'étape 03 de `/review`.** Le dossier d'alternatives se construit sans écrire de JSON, en six sections :
  1. dossier ;
  2. besoin : exigences, participants, contrats (empreinte SHA-256 calculée sur le poste à partir du fichier, qui n'est pas envoyé), étapes avec nature, origine, destination, contrats et exigences, enchaînement automatique des étapes, inconnues ;
  3. critères, chacun relié à des exigences et à des contrôles de la grille ;
  4. alternatives, avec une appréciation par critère ;
  5. liens de preuve pour chaque couple alternative × critère, qui ne proposent que les faits exigés par les contrôles du critère ;
  6. question, option proposée, conséquences et conditions de révision.

  Le JSON reste la source de vérité : le formulaire le lit et l'écrit. L'import, le squelette depuis le style, le recalcul des empreintes et la démonstration fonctionnent comme avant. Les champs non affichés (`brief.constraints`) sont conservés. Renommer un identifiant met à jour toutes ses références. « Repartir d'un dossier vide » signale les éditeurs qui renvoient encore aux alternatives précédentes.
- **Validation en direct de chaque éditeur.** Nouvelle route `POST /api/review/validate`, qui n'enregistre rien. Sous chaque éditeur, une pastille indique :
  - *conforme* ;
  - *invalide*, avec le code, un libellé en français et le chemin du champ (par exemple `$.criterion_links[3].requirement_ids`) ;
  - *à vérifier après…*, quand un prérequis manque.

  Sans PowerPoint chargé, la structure et les références du dossier d'alternatives sont vérifiées (vue de la grille reconstruite à partir des faits exigés). Avec le PowerPoint, les citations sont vérifiées, ainsi que les scénarios, dépendances, contraintes techniques, détails de conception et contexte d'organisation, chacun séparément : l'erreur est attribuée à l'éditeur fautif. Une empreinte périmée affiche un bouton « Recalculer les empreintes ».
- **Défaut corrigé : comparaison sans policy pack.** L'atelier transmettait toujours une racine de sources d'organisation. Toute revue avec dossier d'alternatives mais sans policy pack échouait donc par `ORG_PAIR` (« Source root cannot be supplied without an organization pack »). Ce défaut existait au moins depuis la 1.19 et n'était couvert par aucun test. Il a été trouvé par le nouveau test e2e du formulaire.
- 797 → **811 cas de test** (`tests/test_review_forms.py`, `tests/test_web.py`). Nouveau test e2e jsdom du formulaire : la démonstration est relue dans le formulaire, puis un dossier est construit de zéro au formulaire seul et la revue s'exécute.

## 1.21.0 — 2026-11-10 — Fiabilité des revues (lot v1.21 de l'audit)

- **Une valeur absente de sa citation bloque un fait exigé (T-C03).** Un fait demandé par un contrôle, dont la citation ne contient pas la valeur déclarée, passe au statut `VALUE_NOT_IN_QUOTE`. Le contrôle passe à `VALUE_CONFIRMATION_REQUIRED`, ce qui rend la revue `REVISION_REQUIRED` pour un contrôle P0 ou P1. Le relecteur lève ce blocage en ajoutant à l'affirmation `value_confirmation: {by, rationale}` (déclaration non authentifiée, listée sous `quality_signals.value_confirmed_by_reviewer`). Nouvelle section de rapport : « Valeur absente de la citation ». Sur une affirmation qu'aucun contrôle n'exige, le signal reste informatif. Aucun exemple livré ne change de statut.
- **Revue des dérogations (T-C09).** Le résultat de gouvernance contient désormais `exception_review`, qui couvre chaque dérogation déclarée pour chaque alternative visée. Chaque entrée indique le cycle de vie, l'applicabilité, la date de fin, le nombre de jours restants, `expires_within_30_days` et un statut :
  - `COVERS_DECLARED_GAP` : la dérogation couvre un écart obligatoire, qui **reste compté** ;
  - `NO_GAP_TO_COVER` : rien à couvrir ;
  - `NOT_IN_FORCE` : pas encore en vigueur, expirée ou seulement proposée ;
  - `OUT_OF_SCOPE` ou `SCOPE_UNDETERMINED` : hors du périmètre ou périmètre indéterminé.

  Chaque ligne de la matrice reçoit `exception_coverage`. Le résumé compte quatre nouveaux indicateurs : `gaps_with_declared_exception`, `exceptions_expiring_within_30_days`, `exceptions_without_gap` et `exceptions_not_in_force`. `ORGANIZATION-GOVERNANCE.md` gagne une section « Dérogations déclarées ». Une dérogation ne lève toujours aucune obligation.
- **Données non fiables encadrées et injections signalées (T-B05).** Dans `llm-assist` et `llm-review`, la requête est placée entre `<<<IAF-UNTRUSTED-<nonce>` et `IAF-UNTRUSTED-<nonce>>>>`. Le nonce est dérivé de l'empreinte de la requête, et le préfixe du marqueur est neutralisé s'il apparaît dans les données. Le nouveau module `iaf/prompt_safety.py` recherche, en français et en anglais, huit familles de tournures d'injection :
  - consignes à ignorer ;
  - changement de rôle ;
  - mention du prompt système ;
  - balises de rôle ;
  - réponse imposée ;
  - exfiltration ;
  - marqueur falsifié ;
  - variante française des consignes à ignorer.

  Le résultat est écrit dans `UNTRUSTED-CONTENT-SCAN.json` et affiché comme avertissement dans l'atelier `/review`. C'est un signal seulement : la requête et son empreinte ne changent pas. Aucun faux positif sur les 82 exemples livrés.
- **Journal d'audit local chaîné (T-D04).** Le fichier `audit-log.jsonl`, à la racine des projets, reçoit une ligne par action réussie :
  - Studio : création, mise à jour, rejeu, décision, archivage, restauration, export ;
  - atelier : création, archivage, restauration, export.

  Chaque ligne porte l'empreinte SHA-256 de la précédente, et les écritures sont protégées par un verrou système. Le journal ne contient que des identifiants, des révisions, des classifications et des empreintes, jamais de texte de dossier, de nom ou de justification. `iaf audit-log verify|show --root …` détecte une ligne modifiée, retirée, déplacée ou illisible, et affiche l'empreinte de tête à consigner ailleurs. Limites : le journal révèle une altération mais ne l'empêche pas, puisqu'il peut être réécrit en entier ; l'acteur est le compte système local, non authentifié.
- **Tests de concurrence et tests aléatoires (T-F06).** Nouveau fichier `tests/test_robustness.py`, à graine fixe, surchargeable par `IAF_FUZZ_SEED`. Il couvre :
  - mises à jour concurrentes d'une même révision (un seul gagnant) ;
  - créations concurrentes ;
  - archivage en concurrence avec une mise à jour ;
  - second écrivain sur un espace de travail ;
  - stabilité de `canonical` et de `digest` ;
  - aller-retour de l'encadrement sur données aléatoires ;
  - détection de toute altération d'un octet du journal ;
  - indépendance des résultats de gouvernance et d'évaluation vis-à-vis de l'ordre des listes.
- **Défaut corrigé, révélé par ces tests.** `Pilot.archive` relâchait le verrou du dossier avant de le déplacer : une mise à jour concurrente pouvait alors écrire dans un dossier en cours de déplacement (`FileNotFoundError` non gérée). La note d'archivage est désormais posée sous le verrou. Tout écrivain qui prend le verrou ensuite s'arrête par `NOT_FOUND`, de même si le dossier a disparu. La restauration retire la note avant de replacer le dossier.
- 753 → **797 cas de test**.

## 1.20.1 — 2026-11-10 — Petits correctifs de l'audit

- **Archivage réversible (T-E06).** Bouton « Archiver » dans le Studio `/` et dans la liste des revues de l'atelier `/review`. Le dossier ou la revue est déplacé dans `_archived/` (rien n'est supprimé), accompagné d'une note `archived.json`, puis peut être restauré depuis « Dossiers archivés » ou « Revues archivées ». Routes : `POST /api/projects/{id}/archive` (`expected_revision`, `confirmed`), `GET /api/projects/archived`, `POST /api/projects/archived/{id}/restore` ; `POST /api/review/cases/{id}/archive`, `GET /api/review/archived`, `POST /api/review/archived/{id}/restore`.
- **Aucun chemin local dans les erreurs (T-D02).** `READ_ERROR` ne cite plus que le nom du fichier et la cause. Un dossier inexistant renvoie `NOT_FOUND` (404). Le serveur masque en plus la racine des projets et le répertoire personnel dans tout message d'erreur.
- **Nom de document assaini (T-D03).** `extract_document` ne conserve qu'un nom de fichier simple, sans répertoire ni caractère de contrôle, de 180 caractères au plus (`DOCUMENT_NAME`).
- **Verrou d'écriture sûr après un arrêt brutal (T-D06).** `Store.transaction` prend un verrou système (`flock`, ou `msvcrt` sous Windows) sur un fichier persistant, libéré par le système à la mort du processus. Un `.iaf.lock` resté d'une version antérieure ne bloque plus. Le conflit renvoie `WORKSPACE_BUSY` (409).
- **Aperçu réseau explicite (T-D08).** `--preview` écoute désormais sur `127.0.0.1`. L'écoute sur `0.0.0.0` exige `--host 0.0.0.0 --preview --demo` et affiche un avertissement `NETWORK_EXPOSED`. L'option `--host`, jusqu'ici masquée et sans effet, est documentée et prise en compte.
- **`test_calm` ignoré sans `jsonschema` récent (T-F04)** : le `jsonschema` 3.2 de certaines distributions ne fait plus échouer la suite.
- 745 → **753 cas de test** (`tests/test_small_fixes.py`).

## 1.20.0 — 2026-11-10 — Base de connaissance sourcée (D-07)

Principe arrêté par l'auteur : IAF n'embarque que des patterns et des contrôles tirés de références claires, au consensus établi, chacun avec sa source. L'organisation apporte ses propres règles et, si elle le souhaite, des référentiels d'éditeur.

- **30 contrôles de référence gardés**, chacun avec `references[]` (titre, émetteur, nature, statut, section, lien HTTPS, date de vérification 2026-11-10) : RFC 9110 et RFC 9457 (IETF), OpenAPI 3.2.0, AsyncAPI 3.0.0, CloudEvents 1.0 (CNCF), W3C Trace Context, SemVer 2.0.0, ASC X12 (TA1/997/999), ISO 9735 / UN/EDIFACT (CONTRL), OWASP API Security Top 10 2023, OWASP Secrets Management, OWASP Top 10 for LLM Applications 2026, OWASP Top 10 for Agentic Applications 2026, *Enterprise Integration Patterns*, *Release It!* 2e éd., Fowler *Strangler Fig*, DAMA-DMBOK 2e éd., *Sagas* (ACM SIGMOD 1987). Le brouillon Idempotency-Key de l'IETF est cité comme informatif.
- **14 contrôles retirés** de la base, faute de référence publique directe. Ils sont déplacés dans `examples/knowledge/iaf-example-organization-controls.json`, exemple de pack d'organisation.
- **SAP ISA-M sort de la base embarquée** : c'est un référentiel d'éditeur. Il devient un pack facultatif, `examples/knowledge/sap-isa-m.json` (`kind: vendor_reference`), corrigé au passage : Process, Data, Analytics, User et Thing Integration sont des *styles* ISA-M, pas des domaines. Les candidats d'alternatives des styles ne citent plus que des patterns EIP.
- **Priorités** : chaque contrôle embarqué porte `priority_basis: proposed_by_iaf`. Les rapports affichent « (proposée IAF) » et rappellent que l'organisation peut les surcharger.
- **Validation** (`KNOWLEDGE_UNSOURCED`) : la base embarquée refuse tout contrôle sans référence normative neutre, toute référence `vendor` ou `organization`, toute référence sans lien, toute priorité non marquée et toute paraphrase `declared_approved`. Les paraphrases EIP passent en `lifecycle: proposed`. Nouveau type de source `vendor_reference`, nouvelles natures de référence.
- **Rapport `REFERENCE-CONTROLS.md`** : nouvelle colonne « Références » (titre, section, nature) et liens sous chaque question à instruire.
- 738 → **745 cas de test** (`tests/test_knowledge_sourcing.py`).

## 1.19.3 — 2026-11-10 — Liste rapide et portée explicite (T-A03, lot 3)

- **Liste des dossiers sans rejeu systématique (T-A03).** Chaque ligne de la liste du Studio est conservée dans `list-cache.json`, avec une signature de tous les fichiers du dossier (chemin, taille, date), de l'empreinte du moteur et du mode du serveur. Elle est recalculée par un `get()` complet dès que l'un d'eux change. L'ouverture d'un dossier le revérifie toujours entièrement ; les erreurs ne sont jamais mises en cache. Mesure : 50 dossiers, de 7,4 s à 0,16 s au second affichage.
- **Portée explicite (T-C01).** Tous les rapports de revue (`DESIGN.md`, `DECISION-REVIEW.md`, revue des preuves, contrôles de référence, gouvernance, dépendances, HLD, DD, couverture, robustesse, ADR MADR, revues Git, qualification des règles, contre-revue sémantique, alternatives dérivées du style) portent, sous leur titre, la même mention (`iaf/assurance.py`). IAF vérifie la cohérence et la traçabilité des déclarations, sans jugement d'architecture et sans approbation. La mention apparaît aussi dans l'onglet Revue du Studio et dans l'écran de résultats de l'atelier.
- **Mention IA (T-B01).** « IA optionnelle » est remplacé, dans le Studio, par « Assistant LLM facultatif : atelier de revue », avec un lien vers `/review`, seul écran où l'assistance existe.
- **Documentation d'entrée (T-E05).** Nouveau `README.md` (FR) et `README.en.md` (EN) orientés usage : à quoi sert et ne sert pas IAF, installation, trois parcours, données, limites. `COMMENCER-ICI` mis à jour. Les notes de version, contextes compacts, `LIVRAISON.md`, `DEMARRER.txt`, `LIRE-EN-PREMIER` et les anciens README sont déplacés dans `docs/releases/`, avec leurs liens corrigés.
- 730 → **738 cas de test** (`tests/test_pilot_list_cache.py`, `tests/test_scope_notice.py`).

## 1.19.2 — 2026-11-10 — Les dossiers survivent aux mises à jour (T-A01)

Correctif du constat T-A01 de l'audit technique (High, démontré) et de T-A06. Voir ADR-032 (proposé).

- **Rejeu par équivalence.** Un dossier produit par une version antérieure du moteur reste lisible, listable, exportable et révisable. Le moteur courant le recalcule sous l'empreinte enregistrée et le classe `IDENTICAL`, `IDENTICAL_UNDER_CURRENT_ENGINE` ou `CHANGED_UNDER_CURRENT_ENGINE` (`ENGINE_RESULT_CHANGED`). L'empreinte elle-même est inchangée (format et contenu) : aucun dossier n'est réépinglé.
- **Décisions.** Une nouvelle décision est acceptée sur un résultat reproduit, refusée sur un résultat que le moteur courant ne reproduit plus. Les décisions existantes sur un tel résultat sont conservées mais marquées `approval_applies: false` avec `engine_note`.
- **Rejeu explicite.** `Pilot.rerun`, `POST /api/projects/{id}/rerun` (`expected_revision`, `confirmed: true`) et bouton Studio « Rejouer avec le moteur courant » : nouvelle révision avec les mêmes données, historique `reason: ENGINE_RERUN`, `previous_engine`, `previous_replay_state`.
- **Intégrité inchangée.** Avec le même moteur, toute divergence reste une erreur d'intégrité, y compris à la lecture. Le rejeu strict reste le défaut de `service.replay`, `design.verify_document`, de la CLI et de la CI ; `iaf replay` et `iaf design-verify` acceptent `--allow-engine-change`.
- **Studio `/`.** Bloc « état de rejeu » dans l'onglet Revue, formulaire de décision masqué tant qu'un rejeu est requis, mention « à rejouer » dans la liste, rejeux visibles dans l'historique. `DESIGN.md` exporté comporte une section « Rejeu par le moteur courant ».
- **T-A06.** `Pilot.list()` ne masque plus les exceptions : seules `FrameworkError`, `OSError` et `ValueError` sont capturées, avec le code d'erreur dans la ligne.
- 722 → **730 cas de test** (`tests/test_engine_upgrade.py`, dont la reproduction du scénario de l'audit sur une copie réelle du paquet modifiée).

## 1.19.1 — 2026-11-09 — Correctifs de l'audit technique (revue du delta v1.19)

Réponse aux constats D-02 à D-11 de `reviews/IAF-v1.18/01-technical-audit/IAF_V1.19_DELTA_REVIEW.md` et au reliquat d'ingénierie du plan de remédiation (T-C05, T-C06, T-C07, T-C08, T-E04, T-D07, T-F02). Aucune nouvelle capacité d'analyse : le moteur ne juge toujours pas le contenu ; il rend visibles davantage de choses au relecteur.

- **Provenance Studio (D-02, D-03).** Le client `/review` transmet `studio_provenance` (recalculs d'empreintes effectués par le bouton repin, éléments ajoutés depuis des propositions LLM). Le dossier enregistré porte `pin_mode` (`AUTHOR_PINNED` / `STUDIO_REPINNED`), `repinned_fields`, `llm_applied_items`, les identifiants concernés, `inputs/studio-provenance.json` (`studio-provenance/0.1`) et une section « Provenance Studio » dans `evidence/REVIEW.md` et `reports/DECISION-REVIEW.md`. Un identifiant déclaré absent du dossier est refusé (`REVIEW_PROVENANCE`).
- **Empreinte du document protégée (D-02).** `POST /api/review/repin` refuse de recalculer `assessment.source_sha256` lorsque le PowerPoint chargé n'est pas celui que la grille épingle (`REPIN_SOURCE_MISMATCH`) ; le Studio demande une confirmation explicite, transmise par `allow_source_repin: true`, et consigne le recalcul.
- **Valeur contre citation (D-04, T-C05).** Chaque affirmation reçoit `value_check` (`VALUE_IN_QUOTE` / `VALUE_NOT_IN_QUOTE` / `NOT_CHECKED`) en amont (`llm-assist-import`, colonne « Valeur dans la citation », `summary.value_not_in_quote`) comme en aval (`architecture-assessment-result`). Les clés de fait quasi identiques (casse, `_`/`-`, espaces) sont signalées (`near_duplicate_keys`, T-C06). Ces signaux sont regroupés sous `quality_signals` avec `assurance: REVIEWER_SIGNALS_ONLY_NO_STATUS_CHANGE` : **aucun statut ne change**, le relecteur confronte la slide.
- **Prompt et classification (D-05).** Le panneau « Assistant LLM en amont » affiche la classification du dossier, accepte des motifs de caviardage (`redact`, ≤ 20 regex, mêmes sémantiques que `--redact`) et exige une confirmation (`acknowledge_restricted`) avant de placer le texte d'un document `restricted` dans un prompt (`ASSIST_RESTRICTED` sinon).
- **Provenance d'appel (D-06).** `CALL-PROVENANCE.json` enregistre le nom d'hôte de `IAF_LLM_ENDPOINT` (sans chemin ni paramètres) plutôt que le seul libellé `private`.
- **Formulation des avis conditionnels (D-08).** « Bloqué tant que ces points ne sont pas levés (constat calculé, pas un avis d'architecture) » et « Instruction requise avant comité » remplacent les tournures qui pouvaient se lire comme une recommandation.
- **Analyse XML défensive (D-09).** `safe_xml` refuse tout XML Office contenant `<!DOCTYPE` ou `<!ENTITY` (PPTX des grilles, PPTX/DOCX de l'assistant) ; refus typé `PPTX_SOURCE` / rejet silencieux de l'unité pour l'assistant.
- **Importeur HTML (D-11).** Les entités HTML des exports Confluence/Git sont décodées avant indexation.
- **Sémantique des règles (T-C07, T-C08, T-E04, T-D07, T-F02).** `min_count` ne compte plus les caractères d'une chaîne (retourne « inconnu » hors liste/dictionnaire) ; `eq`/`in` comparent les nombres par valeur sans jamais assimiler booléens ou chaînes ; `check_rulebook(book, today=None)` ; les constats d'applicabilité indéterminée conservent `method: human`, portent un message constant et ne proposent plus `accept_proposal` : `record_decision` les refuse (`RESOLUTION_INVALID`, « complétez le contexte au lieu de l'arbitrer »).
- **Hygiène.** Lanceurs `Demarrer-*` alignés sur `~/IAF-projects` ; `docs/contracts.md` documente `min_count` ; `CONTRIBUTING.md` explique l'exécution des outils `tools/*.py` depuis un clone (`pip install -e .` ou `PYTHONPATH=.`) ; dossiers `verification/v1.18/` et `verification/v1.19/` ajoutés (journaux de rejeu indépendant : 659 et 711 cas) ; 711 → **722 cas de test** (`tests/test_studio_provenance.py`). Les fixtures `technical_warrants` sont ré-épinglées (l'empreinte du résultat inclut `engine_version`).

## 1.19.0 — 2026-11-09 — De la ressaisie à l'ingestion de connaissance

Réponse à l'audit indépendant du 8 novembre 2026 (`reviews/IAF-v1.18/02-framework-audit/`). Six chantiers, un fil : **l'outil ingère et applique de la connaissance au lieu de la faire ressaisir**.

- **Chantier 1 — Knowledge Layer réel.** `iaf/knowledge.py` : sources de connaissance versionnées et sourcées (`knowledge-source/0.1`), index lexical local (BM25, sans dépendance), importeurs Markdown/HTML (export Confluence ou Git), Confluence REST (jeton d'environnement) et revues précédentes. Corpus embarqué : 36 patterns EIP (paraphrases sourcées), vocabulaire ISA-M (16 entrées), **44 contrôles de référence** pour six styles d'intégration. `evaluate-decision --style <style>` compare ces contrôles à ceux du dossier et signale **`CONTROL_NOT_ADDRESSED` : ce que le dossier ne demande pas** (REFERENCE-CONTROLS.md).
- **Chantier 3 — Un vocabulaire, un périmètre, zéro empreinte à la main.** `iaf/facets.py` + `knowledge/facets.json` (50 facettes canoniques avec alias ; rapport ALIAS/UNKNOWN avec suggestions dans chaque revue) ; périmètre unifié `{phase, flow, boundary, country?, system?, environment?}` accepté par les faits, les règles, la gouvernance et les contraintes techniques ; `iaf repin` recalcule la chaîne de SHA-256 (dry-run par défaut) ; `integration-style/0.1` et `iaf alternatives` : 2 à 3 candidats **sourcés et non notés** par style (fin des deux patrons codés en dur comme seule proposition).
- **Chantier 2 — LLM en amont, sous le bornage existant.** `iaf/llm_assist.py` : `extract` (faits candidats avec citation vérifiée mot pour mot, DOCX accepté), `challenge` (contrôles manquants, ambiguïtés, contradictions candidates — chaque proposition cite une entrée de l'index), `alternatives` (candidats sourcés, appréciations `uncertain`). Tout est `basis: llm_proposal`. Fournisseur `private` (endpoint OpenAI-compatible, `IAF_LLM_ENDPOINT`, `--allow-private`) autorisé sur données `internal/restricted` avec `CALL-PROVENANCE.json` et redaction ; fournisseurs publics toujours limités au synthétique. Studio : panneau « Assistant LLM en amont » (prompt à copier, réponse à coller, propositions vérifiées ajoutées au brouillon), sélecteur de style, bouton repin.
- **Chantier 4 — Déclaré vs déduit.** Matrice à deux colonnes (`declared_rating` / `engine_finding`), `findings` (déductions du moteur) séparés des `open_points` (incertitudes déclarées, questions non posées), **verdict discriminant** `MANDATORY_CONFLICT / OPEN_POINTS_ONLY / NO_FINDING` avec sa base (`declared_only`, `deduced_only`, `declared_and_deduced`), **avis conditionnel par option** généré par règles (sans score). Gouvernance : attendus composables (`all/any/not`), conflits numériques détectés, colonne **Document** (`DOCUMENT_SUPPORTS / CONTRADICTS / NO_DOCUMENT_FACT`) comparant les politiques aux affirmations du document via le dictionnaire de facettes, `declaration_without_source` ; contre-revue symétrique (`UNFAVORABLE_VS_DECLARED_ALIGNMENT`, `DECLARED_ALIGNMENT_VS_DOCUMENT`).
- **Chantier 5 — Sorties de comité.** `ADR-DRAFT.md` au format **MADR 4.0** (contexte, drivers, options, outcome non enregistré, pros/cons, confirmation) ; `--calm` / Studio : `CALM-REVIEW.json` (CALM 1.2 : participants, étapes, contrôles, politiques, contrôles de référence ; validé contre le schéma épinglé) ; `iaf decision-skeleton` et Studio : squelette de dossier d'alternatives dont les critères sont liés aux **contrôles réellement présents**.
- **Chantier 6 — Mesure externe.** `iaf expert-metrics` : fiches `expert-review-record/0.1` de relecteurs externes (aveugles, indépendance déclarée), apport / rappel / précision comptés, **critère go/no-go** (≥ 2 apports pertinents). Le logiciel compte ; il ne note pas.
- `status` conserve sa sémantique historique ; 659 → **711 cas de test exécutés** (52 nouveaux ; les chiffres 655/707 publiés initialement ne correspondaient pas au décompte `unittest` — corrigés en 1.19.1 d'après le rejeu indépendant consigné dans `verification/v1.18` et `verification/v1.19` ; suite complète verte en deux moitiés `test_[a-g]*` / `test_[h-z]*`). Les six `warrants.json` du corpus `examples/technical_warrants` ont été re-épinglés (`source_assessment_result_sha256`) car l'empreinte du résultat d'évaluation inclut `engine_version` : tout changement de version invalide ces pins — c'est exactement le cas d'usage de `iaf repin`. Pas de passerelle complète entre le noyau canonique (A) et la chaîne de revue (B) : différé, voir docs/architecture.md.

## 1.18.0 — 2026-11-07

- Atelier local `/review` dans Studio : PowerPoint, contrôles sourcés, alternatives, politiques organisationnelles, HLD, DD et ADR dans un même parcours.
- Saisie guidée de faits/citations et références, import de JSON facultatifs, démo synthétique et conservation locale des revues.
- Import/export ZIP sécurisé ; PPTX original omis par défaut ; pas de modèle externe, d'approbation implicite ni d'analyse libre inventée.
- Service borné, dossiers publiés atomiquement, restrictions de classification, tests HTTP, stockage, provenance et sécurité.
- Le Studio initial est conservé. Les intrants de comparaison restent explicitement qualifiés par un architecte.

## 1.17.0 — Technical warrant challenges (synthetic)
- Optional typed project-requirement vs design-fact cross-check, independent from organization policies, SHA-pinned to source and decision.
- Scope-safe, unit-safe comparisons with explicit unknowns and no inferred compliance.
- Six intentionally incorrect favorable ratings and six matching negative controls, maintainer-authored only.
- Optional blind expert review intake and bounded disagreement reporting; no expert opinions fabricated or authenticated.
- HLD/DD technical warranty annexes, CLI, schema export, CI and reproducible fixtures.

## 1.16.0 — 2026-11-06
- Add opt-in SHA-pinned semantic bridge between organization obligations and mandatory decision criteria.
- Detect seeded favorable-rating contradictions without converting declared policy checks into approval.
- Add six-domain mutation benchmark, controls, CLI/CI integration and ADR-028.
- Preserve the unchanged v1.15 decision path when no bridge is supplied.

## 1.15.0 — Architecture review benchmark (synthetic)

- Six representative fictional design dossiers with SHA-pinned PPTX evidence and organizational policy packs.
- 39 maintainer-authored assertions spanning evidence gaps, contradictory declarations, scoped organization violations and the absence of approval.
- CLI `benchmark-architectures`, Markdown/JSON report, blinded expert review template, and CI checks.
- Security and negative-case tests; real confidential case analysed offline but excluded from release.
- Benchmark success is **software regression**, not independent proof of architectural correctness.

## 1.14.0 — Organizational governance and decisions

- Added organization-scoped, versioned policy/ADR/constraint packs and pinned project facts, with source SHA-256 and date-sensitive applicability.
- Added mandatory conflict, rule conflict, expired/superseded policies, and exception handling without automatic waivers.
- Added organization compliance matrix to architecture review, HLD, Detailed Design and coverage; updated bounded LLM advisory prompts to carry organizational constraints.
- Added synthetic fixtures, adversarial tests, schemas and CI review; no company-specific policies or restricted sources published.

## 1.13.0 — 2026-11-06

- Revue qualitative assistée par LLM, strictement consultative et séparée des verdicts du moteur.
- Demande/prompt bornés et versionnés, liés par SHA à la décision ; import contrôlé des observations avec ID de preuve et périmètre.
- Appels OpenAI Responses et Anthropic Messages **sur consentement explicite** et données `synthetic` seulement ; API absente par défaut.
- Tests d'absence de fuite de secrets, de sources inventées, de citations hors périmètre, de classement/approbation implicite et de non-régression.
- Documentation du protocole, sécurité des données et ADR-025.

## 1.12.0 — 2026-11-06

- Contrat fermé `architecture-design-details/0.1` lié au SHA d'une revue et à l'option candidate exacte.
- Brouillons HLD et Detailed Design, diagramme logique Mermaid, matrice de complétude et responsabilités, sans mécanismes inventés.
- Contrôles de références croisées (participants, étapes, contrats, critères, contrôles et citations déjà liées).
- Protection de la classification, des données restreintes dans Git et de l'approbation humaine ; CI exclusivement synthétique.
- Correctif de version CLI héritée de la v1.10.

## 1.10.0 — 2026-11-06

- Scénarios d'architecture déclaratifs et épinglés à la décision, comparaison complète de toutes les alternatives.
- Sensibilités, conflits obligatoires préexistants vs introduits par hypothèse, compromis opposés réservés aux critères négociables.
- Traçabilité des demandes de revue vers exigences, contrôles, question et propriétaire déclaré ; aucun jugement implicitement approuvé.
- Quatre scénarios synthétiques de domaines distincts et 20 attentes manuscrites, intégrés aux contrôles CI.
- Revue Markdown dédiée et JSON reproductible, contrat JSON versionné, documentation et ADR-022.

## 1.9.0 — 2026-11-06

- Applicabilité ternaire de règles versionnées par alternative, provenance et frontières d'autorité.
- Source documentaire utilisée uniquement sur correspondance exacte de propriété, valeur et périmètre.
- Évaluation contextualisée optionnelle dans `evaluate-decision`, sortie source + matrice.
- Corpus multi-cas synthétique et protocole de collecte/confrontation d'avis experts déclarés.
- Nouveaux contrats et schémas, tests, exemple CI ; aucune approbation ni choix de pattern automatiques.

# v1.8.0 — 2026-11-06

- Evaluation d’architecture `evaluate-decision` : chaîne exigences → critères → contrôles → citations → options.
- Rejeu des preuves du General Design, détection de références hors périmètre, des contradictions et des omissions.
- Matrice comparative sans classement automatique, risques explicites, rapport et ADR à arbitrer.
- Dossier synthétique, tests d’intégrité/régressions, schéma exportable et contexte compact de reprise.

# Historique

## 1.7.0 — 6 novembre 2026

- Revue documentaire locale à partir de PowerPoint (`evidence-index`, `evidence-review`).
- Contrat JSON fermé de faits contextualisés ; empreinte de source et vérification des citations.
- Détection de divergences de déclarations sur une même frontière, distinction des différences de périmètre.
- Contrôles de complétude des preuves et rapport sourcé avec questions, responsables et ADR non approuvé.
- Corpus synthétique, tests de sécurité/absence/faux positifs et revue locale d’un dossier restreint.
- La validité d’une architecture reste soumise à qualification humaine, sans automatisme d’approbation.


## 1.6.0 — 2 novembre 2026

- Revue Git-native de dossiers versionnés : manifests fermés, contrats hashés, chemins confinés.
- Réutilisation du moteur design et rejeu ; composition EIP synthétique facultative.
- Rapport par dossier, résumé consolidé, provenance, empreintes de fichiers et brouillons ADR sans décision implicite.
- Quatre cas : EIP, ERP, saga microservices et diagnostic agentique (deux derniers documentaires).
- CI GitHub : job autonome avec code de sortie bloquant, résumé dans Checks et artefacts conservés 14 jours.
- L’approbation humaine doit être imposée par règles de dépôt ; pas d’exécution de plateforme ni d’agent.


## 0.4.0 — 1 novembre 2026

- Objectif court, collecte guidée terminal/fichiers et deux patrons de topologie proposés.
- Conservation des réponses, contrats, seuils et inconnues dans les preuves du dossier.
- Catalogues de gouvernance indépendants de la cible ; cycle de vie déclaré, dates et conflits déclarés.
- Protection des politiques conservées dans la filiation d’un design et lors des révisions.
- Condition contains dans rule-bundle/1.1 ; correction du filtrage exact des tags financiers.
- Démonstration hors ligne du nouveau parcours, tests et contrats publiés.
- Limites : patrons limités, publication non authentifiée, profils non qualifiés, aucun runtime réel.


## Documentation — 31 octobre 2026, après le tag 0.1.0

Audit de provenance et comparaison avec ISA-M ; distinction de la méthode SAP et
du périmètre de son outil Integration Assessment. Retrait d’une affirmation générale
non vérifiable sur l’absence de reprise textuelle. Aucun changement de moteur,
de contrat, d’ADR ou de licence. Le tag 0.1.0 et son archive sont conservés.

## 0.1.0 — 31 octobre 2026

Première implémentation locale complète du parcours de conception et revue.
Conception globale, contrats et six ADR ; CLI modulaire sans dépendance runtime ;
catalogues fédérés, règles contextualisées, validations, arbitrages, décisions,
impact transitif, rejeu, exports/imports et rapports. Quatre procédures d’assistance.
85 tests locaux et installation du wheel vérifiée hors source.
Aucune publication distante, exécution native iPaaS ou qualification de modèle réel.
# Version 0.2.0 31 octobre 2026

- Entrée design-brief indépendante des sources, cibles et organisations.
- Proposition de design déterministe, profils explicites, inconnues et contrôles
  de couverture, références et ordre des étapes.
- Observations neutres source-evidence ; adaptateur facultatif d’exports de plan de migration.
- Deux vues illustratives Workato et Boomi ; aucun binding qualifié ou exécuté.
- Archivage dans les dossiers existants, rejeu et export/réimport de la fermeture.
- ADR-007 et limites explicites sur les décisions et preuves runtime.
- Schémas canoniques 1.0 conservés ; supports de conception expérimentaux 0.1.

# Version 0.3.0 31 octobre 2026

- Recalcul obligatoire des contrôles détaillés dans chaque AnalysisResult, même
  pour un run ordinaire employant un jeu de règles minimal.
- Contrats d’options et de mécanismes, arbitrages humains séparés de la couverture.
- Approbation liée au Run et à la fermeture exacte du design ; aucune décision automatique.
- Révisions dans le même projet, conservation des anciens documents, impacts et refus des bases dépassées.
- Formulaire humain lié au Run exact, commande de statut et démonstration de revue synthétique.
- Applicabilité contextualisée explicite et refus de masquer une filiation ou un contexte incohérent.
- Documents et propositions 0.2 ; schémas canoniques 1.0 conservés, anciens briefs/profils 0.1 acceptés.
- Migration explicite du scope des règles de démonstration sans sélecteur d’organisation.

# Version 0.5.0 1 novembre 2026

- Comportement agnostique versionné : erreurs, corrélation, persistance avant reçu,
  succès métier distinct, réponse perdue, réconciliation et reprises bornées.
- Guide enrichi d’un questionnaire complémentaire sans valeurs inventées.
- Contrôles de complétude et de budget des tentatives intégrés à chaque revue.
- Traces pédagogiques sur événements étiquetés ; aucun accès plateforme ou mesure.
- Révisions, transfert du comportement et rejeu couverts, avec démonstration dédiée.
- Propositions/documents 0.3 ; objets canoniques 1.0 inchangés.


## 1.11.0 — 2026-11-06
- Add explicit SHA-pinned criterion dependency graph, with transitive *review only* propagation.
- Generate cross-referenced architecture design annex as an unapproved draft.
- Reject cycles, stale or unknown graph references; CLI integration and synthetic regression tests.
