[Version française](studio-guide.fr.md) · [Documentation index](README.md)

> **Since v1.23: a single tool, two entry points** ([ADR-033](decisions/ADR-033.md)).
> - **Design** starts from a need: this is the path described below.
> - **Review a design** starts from the document a team presents: this is the `/review` workbench ([guide](review-workbench.md)).
>
> The **My dossiers** list brings both together. **Submit to review** opens a review prefilled with the need and the alternatives of the designed dossier. What remains is to import the presented document and link the criteria to the controls. Conversely, **Repartir en conception** (back to design), on a review, creates a design dossier from its need; what the review does not say becomes an unknown. Each bridge is pinned to the source version and re-verified. No decision passes from one dossier to the other.

# IAF Studio 1.1.0 — user guide

## Getting started in a few minutes

Extract the project, install Python 3.10 or later if necessary, then open
a terminal in this folder and run `python -m iaf app --open`.
On macOS/Linux: `python3 -m iaf app --open`. On Windows: `py -3 -m iaf app --open`.
The launchers provided avoid typing the command. Their operation on Windows
and macOS has not been tested in this delivery; Linux/Python 3.12 has been run.

The browser opens a local address. If it cannot be opened automatically,
copy the URL shown by the terminal. Keep this terminal open.
`Ctrl+C` stops the server; saved projects remain on disk.
The port is free by default; `--port 8080` lets you set it.

The default directory is `IAF-projects` in your user folder.
`--root /chemin/mes-projets` selects another workspace. Another person with
access to the same OS account can access this workspace: it is not a shared tool.

## Path

1. First explore the synthetic case, or create a blank dossier.
2. In Besoin (need), state the business outcome, the systems, the object, the acceptance,
   the deadline and the volume. Propose one of the two patterns; the choice remains human.
3. In Garanties (guarantees), make explicit timeouts, retries, correlation, reconciliation,
   duplicates, security, operations, capacity and go-live. An unknown can
   stay empty, but it prevents approval if it is mandatory.
4. In Contrats (contracts), provide the input contract and at least one valid example and
   one example of an expected rejection. If a transformation is required, describe the mapping,
   its owner, the target contract and the expected outputs of the valid examples.
5. Save to prepare the design. The tool proposes the steps and compares the
   two patterns; the criteria remain explicitly uncertain without qualification.
6. In Design, examine the path, the requirements and the illustrative scenarios.
7. In Revue (review), fix the deterministic failures, justify each human arbitration,
   choose defer/reject/approve, give an overall rationale and then confirm.
8. Changing the need and saving creates a new version and a new review.
   The old decision remains archived and does not apply automatically to the new one.
9. Export the dossier for review, archiving or exchange.

Unsaved changes are flagged. Save before deciding;
the server refuses a decision targeting another exact review. The interface lets you
consult the last saved design while editing the form.

`Draft` means that the basic need is incomplete. `Blocked` indicates at least
one blocking failure. `Partial` flags information or arbitrations to complete.
Satisfied controls do not become evidence of real operation.
The decision is displayed separately from the historical validation result.

## Source documents

The optional source document of the need accepts every usual specification format (v1.31), 8 MiB maximum, the
limit of a review source (64 MiB after DOCX decompression). The type is detected from the **content**: a file whose extension announces another
type is refused (`DOCUMENT_FORMAT`), as are legacy binary Office files (`.doc`, `.ppt`, `.xls`) and macro-enabled ones.
DTDs and XML entities are refused, nothing is executed and no resource is fetched; OCR is not performed.

### Supported documents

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
| Email (RFC 5322 / MIME) | `.eml` | `part` 1 (headers), `part` 2 (body); each attachment as its own document (`attachment` + its own unit key) | From, To, Cc, Date, Subject (RFC 2047 decoded) as document data; the text/plain body, else the text/html body through the HTML reader; charset declared, else UTF-8 then Windows-1252 | Bcc removed at intake, before storage (`bcc_removed_at_intake`): never stored, shown, exported or sent; other header fields (counted), alternative bodies, remote pictures (never fetched; `cid:` pictures are visual candidates); encrypted parts (S/MIME, PGP) not read; signatures reported, **not verified** |
| Outlook message | `.msg` | as `.eml` | subject, sender, To, Cc (display), date (submit or delivery time, UTC); text body, else HTML, else compressed RTF rendered as text (common case); attachments by value and embedded messages | Bcc removed at intake, before storage (`bcc_removed_at_intake`): never stored, shown, exported or sent (display Bcc, Bcc recipients, Bcc of the transport headers, overwritten in place); recipient details, OLE objects and attachments by reference (listed, not read); an RTF body that cannot be read is `rtf_not_read`; S/MIME content not read |

**Email messages** (v1.32). An `.eml` is recognised by its header block (From, and Date, Message-ID or MIME-Version),
never by its name: a `.eml` without such headers, or a `.txt` that holds an email, is refused as a mismatch. An `.msg` is
an OLE2 compound file read by a small stdlib reader with strict limits (sector chains checked for loops and bounds,
directory and stream sizes bounded); a compound file without Outlook property streams is refused. Each attachment is
read by the same intake as its own sub-document (its type checked against its content), at most two levels deep (an
attachment of an attached email), at most 50 attachments per message, 8 MiB each and 30 MiB in all; ZIP bomb rules apply
to Office attachments. An attachment that cannot be read is listed with its reason (`PICTURE`, `TYPE_MISMATCH`,
`DEPTH_LIMIT`, `SIZE_LIMIT`, `UNSUPPORTED_TYPE`, `OLE_OBJECT`, `BY_REFERENCE`...). A quotation cites a unit of an
attachment with its number and that unit: `{"attachment": 2, "page": 3, "kind": "text", "quote": "..."}` (report:
*attachment 2, page 3*); an attachment of an attached email is `{"attachment": [2, 1], ...}`.

**Email addresses are document data.** The header fields and the body follow the classification of the dossier like
any other content of the source (a `synthetic` dossier must not hold real addresses); the LLM path keeps its consent
rules (public providers: synthetic documents only), and the redaction patterns of an LLM request apply to the header
and body text as to any unit. A signature is never verified: its presence proves nothing about the sender.

The Studio shows the extracted text with the location of each unit (`[sheet 1 — Interfaces]`, `row 2: ...`) and, under
the file input, what was not read (units with gaps, document-level gaps, active content, a Windows-1252 decoding).
UTF-8 TXT, Markdown and DOCX answer exactly as before. As before, **nothing is mapped into the need**: the file
remains a source, its facts must be entered and confirmed in the need (or proposed by the optional pre-fill below
and accepted one by one). Its content is kept in the inputs and snapshots
of the dossier. Do not put secrets in it.

**Import from a link** (opt-in): when the application is started with `iaf app --allow-downloads`, the need also
offers an https URL (or a Confluence page, see `review-workbench.md`, *Other document formats and import from a
link*). Each download needs its own consent naming the host and the classification of the dossier; the document is
pinned by SHA-256 and the dossier generation keeps `source-download.json` (URL, time, host, consent).

## Pre-fill the need from a document (v1.32)

After a document is imported, the need offers **Propose answers with the LLM**. The architect stays the author of the
need: the tool never fills an answer silently.

1. **Prepare** (no network): the Studio builds a bounded `prefill` request from the document index (units with their
   location keys, as for the review workbench `extract`), with the closed list of questions it may answer and their
   allowed values: objective, sending and receiving systems, business object, success criterion, immediate result,
   transformation, deadline, peak, idempotency, the five pattern questions (`fan_out`, `batch_files`, `multi_step`,
   `compensation_possible`, `system_composition`) and the reference controls of the catalogue patterns
   (`pattern_facts`). The contract and the preferred pattern are never asked. The document is framed between nonce
   fences and scanned for injection phrasings (signal only). Copy the prompt into an LLM tool authorised for the
   classification and paste its JSON answer back, or, when the application runs with `iaf app --allow-llm-calls`,
   let the local server call the model: the provider and the host that receive the request are shown, each call
   needs its own consent, public providers accept synthetic documents only (same guards as `llm-assist-call`).
2. **Check**: the answer must be pinned to the request. Each proposal shows the question, the proposed value, the
   quotation with its location (`section 1`, `page 2`...), the quotation state and the confidence. A quotation that is
   not an exact substring of a cited unit is `QUOTE_NOT_FOUND`; a proposal for an unknown question or with a value
   outside the allowed values is refused and listed; a question without a proposal stays unknown (never defaulted).
3. **Decide, one by one**: **Accept** fills the field (marked *from document, accepted*), **Edit** accepts a corrected
   value, **Reject** leaves the answer unchanged and is logged. A `QUOTE_NOT_FOUND` proposal can only be accepted after
   ticking an explicit override, which is recorded. A reference control of a pattern is accepted once that pattern is
   chosen. Changing an accepted answer by hand removes its mark and its attribution.
4. **Save** as usual: nothing is saved before. The input then carries `answer_provenance` (document name and SHA-256,
   request and response SHA-256, call identifier, each accepted or edited answer with its quotation, location, state,
   confidence and override, and the rejected proposals). The server checks that every attributed answer still holds its
   accepted value and (v1.32.x, review F-02/F-03) refuses a session that does not name the document saved with the
   dossier (`PROVENANCE_DOCUMENT_MISMATCH`), whose request is not the one this server builds or prepared for that
   document (`PROVENANCE_REQUEST_MISMATCH`), or whose location is not exactly a unit of the document index
   (`PROVENANCE_LOCATION_UNKNOWN`; an email unit is cited by its full location, e.g. `{"attachment": [2, 1], "page": 3}`,
   another document by its unit kind and number). Every quotation marked as found is rechecked at that location. A
   server-side call is read from the server's store (`llm-calls/<id>`, same request and response SHA-256:
   `response_assurance: server-call-record-matched`); a pasted response cannot be verified and is recorded as
   `pasted-response-not-verified`. The decisions are declared by the user in this tool, not authenticated
   (`human_decision_assurance`). Importing another document drops the provenance of the previous one (the answers stay,
   as typed by hand). The generation keeps `answer-provenance.json`, which is exported with the dossier and summarised
   in `DESIGN.md`. A dossier that does not use the pre-fill is unchanged.

The command line offers the same operation: `iaf llm-assist-prepare --op prefill --source DOC --output DIR`
(`--redact`, `--visuals embedded|rendered`, `--source-url` as for `extract`), then `llm-assist-import` or
`llm-assist-call`; the import writes `PROPOSALS.json`, `PROPOSALS.md` and `prefill-review.json`, where every proposal is
`PENDING`. Proposals read in images are `LLM_TRANSCRIBED_REVIEW_REQUIRED` and need a recorded transcription
confirmation.

## Supported contracts

This is a closed subset, not a general implementation of JSON Schema.
Each node requires a single `type`: object, array, string, integer, number, boolean or null.

| Type | Supported constraints |
|---|---|
| All | non-empty enum, const; text annotations $schema, $id, title, description |
| object | properties, required (declared fields), boolean additionalProperties |
| array | single mandatory items, minItems, maxItems |
| string | minLength, maxLength, restricted pattern, date or date-time format |
| integer / number | minimum, maximum |

Constraints assigned to the wrong type and unknown keywords are refused.
`$ref`, anyOf, oneOf, allOf, tuples and remote schemas are not resolved.
Maximum depth 24. Regular expressions are limited to 120 characters,
without groups, alternations, backreferences or multiple quantifiers.
Date: YYYY-MM-DD; date-time: YYYY-MM-DDTHH:MM:SS with optional fraction and
zone Z or ±HH:MM. This subset does not support leap seconds.
enum/const equality uses the engine's canonical JSON representation: 1 and 1.0
are distinguished, as are true and 1. Do not equate this behavior with the full standard.

Payload examples:

```json
[
  {"label":"Valide","payload":{"id":"A-1"},"expected_valid":true,"expected_output":null},
  {"label":"Identité absente","payload":{},"expected_valid":false,"expected_output":null}
]
```

A witness proves only the result of that example. It does not prove business
exhaustiveness, compatibility between versions or the conformance of a platform.

## Declarative mapping

Example: `[{"source":"order.id","target":"erp.code","op":"uppercase"}]`.
The operations are copy, uppercase and lowercase; paths traverse
object fields. No scripts, loops, joins or executable expressions.
Conflicting targets and absent sources are refused. Maximum 200 rules and
100 contract witnesses. An expected output is required for each valid witness
when the transformation is required. The tool does not generate a native iPaaS mapping.

## Organization rules

In **2 · Guarantees**, open “Versioned local policies (optional)”. Enter a list of
catalogs `{id, version, owner, rules}`. The rules follow the `RULE` contract
of `iaf/policy.py`; the files in `iaf/fixtures/governance` provide **draft**
examples to adapt, without presuming that they are mandatory for your organization.
The engine handles the generic/organization/technology scope, dates, declared
conflicts and human review. An unspecified target or organization is not a
way of avoiding a rule whose applicability remains unknown.

Publication remains declarative: `validated_by` and `approval_pr` prove
no authenticated identity. Have the rules approved by their owners
in your Git process. For technical catalogs of deterministic RuleSets,
use the CLI path documented in guided-workflow.md; the interface does not provide
a universal predicate editor.

## Export, Git and backup

The ZIP export contains DESIGN.md, DESIGN.html printable to PDF by your browser,
the architecture.calm.json projection and its calm-projection.json report,
the canonical bundle of all Runs and decisions of the workspace, the local results
of the contract tests, the current input and the version log. Historical
snapshots are kept in the bundle. Exploratory traces from the interface
are not recorded as evidence; the behavior-trace CLI lets you reproduce them.

The bundle allows import and strict replay by the CLI with **the same engine version**;
`iaf replay --allow-engine-change` accepts a more recent version that recomputes the result
identically (ADR-032).
See `python -m iaf --help` and docs/unified-design-review.md. On its own it does not
recreate a project editable in the Studio. To back up/restore an editable project,
stop the application and then copy its entire `dossiers/p-...` directory (v1.27.0; into `<root>/dossiers/` when restoring), or the whole
`IAF-projects` directory, to a controlled location. Restart with the same
`--root`; the project appears in the list. Restoration by copy and then reading
is verified in the delivery tests. No application ZIP import is exposed.

Git is optional for using the interface. To version the dossiers, use
a **private** repository suited to their classification; configure your review
and backup policy. The application code is separate from the user data.
No publication or remote branch protection is installed automatically.

## Errors and recovery

- Version conflict: reload the project; another session saved before you.
- Project busy: a write is in progress; wait for it to finish. The OS application lock
  is released even if the process stops.
- Inconsistent fingerprint: keep the files, restore a verified backup;
  do not edit the log to erase the error. Since 1.19.2, the list shows the
  error code next to `IntegrityError`.
- After an IAF update (ADR-032): dossiers remain readable and exportable.
  The **5 · Review** tab shows the replay state. “recomputes it identically”: you can
  decide. “the current version computes a different result”: the archived result remains
  displayed, but a new decision requires « Rejouer avec le moteur courant » (replay with the current engine). This button
  creates a new version with the same data; earlier versions and decisions
  are kept. A decision whose result is no longer reproduced is flagged and no
  longer applies.
- Archiving a dossier (1.20.1): « Archiver » (archive) button in the dossier header. The dossier
  leaves the list and goes into `_archived/`, without deleting anything; “Archived dossiers”,
  below the list, lets you restore it. The `/review` workbench offers the same action for
  saved reviews.
- Audit log (1.21): each successful creation, update, replay, decision, archiving,
  restoration and export adds a line to `audit-log.jsonl`, at the root of the
  projects. The file contains only identifiers, revisions, classifications and fingerprints,
  chained by SHA-256. `python -m iaf audit-log verify --root <racine>` reports a line
  that was modified, removed or moved and shows the head fingerprint, to be recorded elsewhere to
  detect a complete rewrite. The actor shown is the local system account, not
  authenticated.
- An abrupt stop during a write no longer blocks the workspace: the lock is
  now held by the system and released when the process dies.
- Dossier list (1.19.3): each line is kept in `list-cache.json` and
  recomputed as soon as a file of the dossier, the engine version or the server mode changes.
  Opening a dossier always re-verifies it entirely. This file can be deleted
  safely; it is rebuilt at the next display.
- Interrupted save: the last published generation remains readable. A
  new attempt prepares a different generation; the staging-
  and unpublished- directories remain available for investigation.
- Core lock `.iaf.lock` after an interruption during a decision: stop
  all IAF processes, back up the project, check that no write is
  active, then remove only this residual lock. Restart and verify the dossier.
  Do not modify the canonical objects to "repair" a validation.
- Disk space: copied generations favor isolation. Monitor
  the space and back up; no quota or automatic purge service is provided.

Local editing does not encrypt the files. Use the OS protections and backups
of your workstation. Automatic migrations between future **schemas** are not
promised; keep the application version with the archived dossiers. A change
of **code** without a schema change is covered by equivalence replay (ADR-032).

## CALM 1.2 projection (edition 1.1)

The export includes a logical CALM view, without transferring the authority of decisions.
The projection report specifies the details kept only as metadata.
For a CLI design document that has already been verified:

```bash
python -m iaf calm-export --file /chemin/design.json --output /nouveau/calme
```

internal/restricted sources require --include-restricted. The export does not perform
a full schema validation; the optional tool tools/validate_calm.py
performs it outside the runtime. See calm-assessment.md. The core and the application still
require no external dependency.

## Sourced catalog (edition 1.3)

The sidebar opens 24 entries with filters, sources and proposed IAF rules.
Consulting them preserves the form in progress. The four EIP models are
available in the Python lab; the microservices and agent entries are
documentary. Since ADR-035, four of them (`studio.*`) are also proposed and evaluated by the
design journey, beside its two delivery patterns (see "Candidate patterns beyond the two
delivery patterns").
See [usage, bibliography and limits](pattern-catalog.md).

## EIP composition (edition 1.5)

See [the full path](studio-composition.md): editing, control, review, versions and export of a synthetic supplementary composition.

## Statuses and topology starters (v1.27)

### What the status means

The badge next to the dossier title, and the "What this status means" panel in the
Review tab, explain the status computed by the engine. The statuses themselves are unchanged.

| Status | Meaning |
| --- | --- |
| `Draft` | No review computed yet: one of the essential fields is missing (sending system, receiving system, business object, success criterion, contract, proposed option). The panel lists which ones. |
| `Partial` | The deterministic controls ran; mandatory points remain that only a human can judge, or that lack information. |
| `Continue` | Every mandatory control is satisfied or not applicable, and no mandatory point is pending. |
| `Blocked` | A mandatory control that cannot be waived fails: correct the declarations or the examples and save again. |

**Partial is the normal outcome of a sound design.** Every Studio design proposal carries
mandatory human points (for example the review of the objective and of each design
check that only an owner can confirm). IAF never settles them itself, so a Studio design
does not reach `Continue` on its own. "Continue" would require: no failing non-waivable
control, no open deterministic mandatory control, and no open mandatory human point. The panel
shows this checklist with the open counts, and lists the human points to answer in your
decision. Your recorded decision answers them for that exact version; it does not change
the engine status, and it remains a declaration, not an authenticated approval.

### Topology starters

The home page offers starters for four topologies that the two-system form cannot draw by
itself: publish/subscribe fan-out, file transfer (B2B/EDI batch), saga with compensation, and
API-led layers (experience/process/system). They come from the versioned catalogue
`iaf/brief_catalog/starter-briefs.json` (`brief-catalog/0.1`), served at `/api/brief-catalog`
and validated by `iaf/starter_briefs.py`: every entry is a `design-brief/0.1` accepted by
`design_contracts.check_brief` (requirements, participants, contracts, steps, dependencies,
constraints, unknowns).

- **Design:** "Start from this starter" opens a new dossier with the objective, the business
  object, the success criterion and, where the topology implies it, the immediate-result and
  transformation answers. The systems stay empty (with a hint), so they remain visible
  unknowns. A "Starter" panel shows the full structure, the questions to answer, the cited
  references and the limits, and the brief as JSON.
- **Review:** in the review workbench, "Topology starter" (under "Generate a skeleton
  alternatives dossier") copies the same brief into the skeleton input. The closest review style
  is suggested; you declare it yourself. The saga has no matching style.

Limits, stated on purpose:

- A starter structures the need; it is not a design, a recommendation or an approval.
- A starter leads to its matching catalogue pattern (see the next section), which the Studio
  proposes among its candidates; the starter never chooses it. The Studio form keeps one
  sending and one receiving system; other subscribers or participants are grouped into one
  participant of the pattern topology and detailed in the starter panel and the review brief.
- The starter panel is not saved in the dossier; only the form fields are.
- Contract fingerprints in the starter briefs are placeholders (64 zeros) until you provide
  your contracts. `design-brief/0.1` has no compensation step: saga compensations are
  declared as constraints and unknowns.
- References are cited by title, URL and section only (Enterprise Integration Patterns,
  Microsoft Learn Azure Architecture Center, microservices.io, Salesforce Trailhead for
  API-led connectivity, X12); no claim of a source is reproduced or certified. Catalogue
  content is in English in both UI languages.

## Candidate patterns beyond the two delivery patterns (ADR-035)

Besides request-response and durable asynchronous delivery, the Studio proposes and evaluates
four sourced catalogue patterns: **publish/subscribe fan-out**, **file transfer (B2B/EDI
batch)**, **saga with compensation** and **API-led layers** (experience, process, system).
Their definitions are in the pattern catalogue (`iaf/pattern_catalog/patterns.json`, entries
`studio.*`, served at `/api/patterns`) with preconditions, limits, cited sources and the
reference controls the review checks.

**1. Answer the questions that decide the pattern.** In "Express the need", under "Questions
that decide the pattern": several independent consumers, files or batches, a transaction over
several services, compensable steps, a result composed from several systems of record. Leave
"To qualify" when you do not know. The existing "Immediate business result" answer also
counts.

**2. Read the candidates.** "Candidate patterns for this need" lists the six candidates, each
with a verdict and its reasons:

| Verdict | Meaning |
|---|---|
| Fits the need | at least one answer supports it and none contradicts it |
| Does not fit | an answer contradicts it; the reason is shown (for example a saga whose steps cannot be compensated) |
| To qualify | the deciding answers are unknown; they are listed |

Words of the objective (for example "EDI files") only prompt the matching question; they
never answer it. Each catalogue candidate shows its preconditions, limits, sources and the
number of reference controls the review will check.

**3. Choose.** "Choose this pattern" (or the radio button) is your decision; nothing is chosen
for you. For a catalogue pattern, "Reference controls of the chosen pattern" lists its
controls (for example ordering key, subscriber idempotency, dead-letter handling, retention
and replay, event versioning for publish/subscribe; durable reception, file integrity,
duplicate files, partner acknowledgements for file transfer; compensations, point of no
return, idempotent steps, failed compensation for the saga; owner and versioning per layer,
isolation of the systems of record, deadline budget per layer for API-led). Declare what you
know.

**4. Save and read the review.** The dossier carries the six candidates (criterion `need-fit`
added to response, resilience and capacity) and the topology of the chosen pattern. The review
adds:

| Check | Method | Result |
|---|---|---|
| `pattern-fit` | deterministic | PASS if the need supports the choice, FAIL if an answer contradicts it (the dossier is Blocked), NOT_EVALUATED if the deciding answers are unknown |
| `pattern-structure` | deterministic | expected topology (fan-out from the channel, durable store and partner acknowledgement, several participants and a recorded outcome, three API layers and no direct call to the system of record) |
| `pattern-controls` | deterministic | n/N reference controls declared |
| `pattern-review` | human | review the pattern against its preconditions, limits and sources |

Each undeclared control is an open human point (`question-fact-…`); each declared one is a
human point to review. A declaration is not a proof.

**From a starter.** "Start from this starter" also sets the answers its topology implies
(for example "several independent consumers: Yes" for publish/subscribe). The matching pattern
then appears as "Fits the need", and you choose it.

Limits: a need that answers none of these questions and keeps a delivery pattern gives exactly
the earlier result. The fit signals are few and explicit and do not replace your judgment. The
publish/subscribe and file-transfer patterns use the durable asynchronous behaviour model,
API-led uses request-response, and the saga uses one or the other according to the
immediate-result answer. Nothing is executed on a platform.

## Migrating dossiers (v1.27.0)

Since v1.27.0, design and review dossiers live in one store, `<root>/dossiers/<id>/` (archived ones
in `<root>/dossiers/_archived/<id>/`), and share one decision record (`iaf-dossier-decision/0.1`,
declared by the local account, not authenticated; ADR-033 step 3). Dossiers saved by an earlier
version (`<root>/p-...`, `<root>/_archived/p-...`, `<root>/review-workbench/r-...`) stay readable,
but are **read-only** until migrated: the home page says so and any change is refused with
`MIGRATION_REQUIRED`. Links `/#project=p-...` and `/review#case=r-...` keep working before and after.

1. Stop the application (`Ctrl+C`).
2. `python -m iaf migrate-dossiers --root <root> --dry-run` — verifies every dossier in a temporary
   copy and writes nothing. Each dossier must be `VERIFIED`.
3. `python -m iaf migrate-dossiers --root <root> --apply` — backs up the old folders
   (`dossier-migration/<run>/backup.tar` with a SHA-256 manifest), replays every dossier before
   (designs revision by revision, ADR-032; reviews recomputed from their inputs), copies them, replays
   the copies and compares them byte for byte, then moves them. Any mismatch aborts and leaves the old
   folders untouched. `MIGRATION-REPORT.json` lists each dossier with its before/after fingerprints;
   the audit log records `dossiers.migrate`.
4. Restart the application with the same `--root`.

`--rollback` restores the last migration from its backup, provided the migrated dossiers have not
changed since (otherwise `ROLLBACK_DIVERGED`, nothing is restored). Both commands can be run again
safely. `--skip ID` leaves one dossier in the old layout (still read-only), for example a dossier
whose replay fails. A review recorded before v1.27.0 may show `IDENTICAL_LEGACY_SCOPE_ORDER`: its
evidence report printed fact scopes in another key order, nothing else differs.
