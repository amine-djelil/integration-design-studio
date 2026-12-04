# Optional LLM assistance — IAF Studio v1.13

[Version française](llm-assisted-review.fr.md) · [Documentation index](README.md)

## What is implemented

IAF continues to work entirely without a model. The engines for contracts, applicability, document consistency, scenarios and dependencies, and the HLD/DD drafts, remain deterministic.

The new **advisory LLM review** plugs in after `evaluate-decision` and **never changes** the existing matrix, candidate, verdict, HLD/DD or ADR. It can spot a gap, a risk or an improvement lead **for an identified alternative and criterion**. It proposes an architect's question and a means of verification. This output does not become an enterprise rule or a human decision.

1. `llm-prepare`: extracts from the result a **bounded request** (criteria, declared ratings, control/evidence references, risks) and generates a versioned prompt. The original document, the slides and secrets are **not** directly included. The request may nevertheless contain internal descriptions: examine the file before any sharing.
2. `llm-import`: accepts the JSON answer written in an external chat or tool. IAF checks the SHA of the request, the freshness of the source result, the allowed fields and **the option/criterion/evidence identifier pairs**. The `ADVISORY.md` report remains marked `NOT_DECIDED`.
3. `llm-call`: explicit call to the OpenAI (Responses) or Anthropic (Messages) APIs, with a key taken from the environment. **No implicit invocation. External calls are accepted only for the `synthetic` classification in this version**, with `--allow-external`. No keys in arguments or artifacts. No tool use and no agentic loop.

## Offline start

```sh
python -m iaf evaluate-decision \
  --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --output /tmp/iaf-decision

python -m iaf llm-prepare --result /tmp/iaf-decision/result.json \
  --output /tmp/iaf-llm-request
```

The file `/tmp/iaf-llm-request/PROMPT.txt` can be submitted manually to an authorized model. Fill in `RESPONSE-TEMPLATE.json` from its answer, with the strict fields per finding: `id`, `option_id`, `criterion_id`, `kind`, `observation`, `claim_ids`, `control_ids`, `assumptions`, `review_question`, `proposed_verification`. Finding types: `EVIDENCE_GAP`, `ARCHITECTURE_RISK`, `POTENTIAL_ALTERNATIVE_IMPROVEMENT`.

```sh
python -m iaf llm-import \
  --result /tmp/iaf-decision/result.json \
  --request /tmp/iaf-llm-request/REQUEST.json \
  --response /tmp/your-llm-answer.json \
  --output /tmp/iaf-llm-advisory
```

## Direct call — fictional data only

```sh
# OpenAI variant: requires an API key separate from the ChatGPT account
export OPENAI_API_KEY='...'  # avoid commands kept in shell history if possible
python -m iaf llm-call --provider openai --model "MODEL_ID" \
  --result /tmp/iaf-decision/result.json \
  --request /tmp/iaf-llm-request/REQUEST.json \
  --allow-external --output /tmp/iaf-llm-api

# Anthropic variant: ANTHROPIC_API_KEY in the environment
python -m iaf llm-call --provider anthropic --model "MODEL_ID" \
  --result /tmp/iaf-decision/result.json \
  --request /tmp/iaf-llm-request/REQUEST.json \
  --allow-external --output /tmp/iaf-llm-claude
```

Both providers require explicit API access. The program does not use the ChatGPT or Claude web subscription; it has no built-in key or account. Real calls are **not validated in CI**: the HTTP tests use a simulated transport, on fictional data. CI only runs `llm-prepare` offline and the boundary software tests.

## Security and limits

- **Classification**: `internal` and `restricted` do not leave IAF towards external APIs. Manual import is possible, but its distribution outside the organization must fall under an explicitly authorized policy.
- **Provenance**: the import validates that IDs refer to the original matrix. An exact reference does **not** imply that the LLM's interpretation is right or that it describes an actual technical situation.
- **Replay**: the SHA of the inputs and of the answer preserves traceability. Replaying the deterministic analysis never requires LLM regeneration; a new output must be imported as a new contribution.
- **Assurance**: no artificial confidence score, no self-approval, no invention of policy texts, no Git publication of internal content, no process execution and no automatic modification of the HLD.
- **Scope**: this is a first assistant for **reviewing existing alternatives**. Generation of new alternatives and autonomous recommendations remain to be designed and qualified by architects; reading diagrams and pictures is a proposal path of `llm-assist` extract (see *Reading visuals with the LLM* below), never a verified fact.
- **Exfiltration**: filtering by classification is a safeguard but does not prove that a misclassified document contains no sensitive data. The user must reread the fictional-data prompt before the call. Costs and data usage follow the contracts of the chosen API.

## Provider adapters, output budget and truncation (v1.27)

`llm-call` (`iaf/llm_review.py`) and `llm-assist call` (`iaf/llm_assist.py`) share one transport layer:

- **One adapter per provider wire format**, in a small registry (`ADAPTERS`, `register_adapter`): `openai` (Responses API), `anthropic` (Messages API) and `private` (OpenAI-compatible chat completions at `IAF_LLM_ENDPOINT`). An adapter only builds the request (`build_request`), reads the text (`parse_text`) and reports the stop reason (`stop_reason`). Adding a provider means adding one adapter class; the call sites do not change. Public adapters must declare a fixed `https://` endpoint.
- **The guards stay outside the adapters** and apply to every provider: explicit `--allow-external` (public providers) or `--allow-private` (private endpoint), `synthetic` classification only for public providers, credentials from the environment only, fixed endpoints, no redirects, bounded timeouts, request/response size limits, and full revalidation of the answer against the pinned request. Tests use an injected `send` function; no test touches the network.
- **Output budget derived from the response bound**, not a fixed number: `llm-call` asks for `256 + MAX_FINDINGS × 350` tokens (10 756 for 30 findings; previously 1 800, too small for 30 findings); `llm-assist` uses a per-operation budget (`extract`/`challenge`: 60 items, `alternatives`: 6 items). The value is capped at 16 384 tokens, below what the 96 KiB response bound can carry. For a model with a lower ceiling, pass `--max-output-tokens N` (256–16 384) to `llm-call` or `llm-assist-call`, or `max_output_tokens` from Python; a value out of range is refused (`LLM_LIMIT`) before any call. `CALL-PROVENANCE.json` records the budget sent (`max_output_tokens`) and whether it was `requested` or `derived` (`max_output_tokens_source`). `--timeout` accepts decimal seconds on both commands.
- **One consent flag per kind of provider** (`llm-assist-call`): `--allow-external` goes with `openai`/`anthropic`, `--allow-private` with `private`. The other flag is refused (`ASSIST_INPUT`, exit 4) instead of being silently ignored.
- **Explicit truncation**: the stop reason is checked **before** any text is read. OpenAI `status: incomplete` with `incomplete_details.reason: max_output_tokens`, Anthropic `stop_reason: max_tokens` and private `finish_reason: length` fail with **`LLM_TRUNCATED`**; the truncated JSON is never parsed (it used to surface as a misleading `INVALID_JSON`). Any other non-final stop reason (content filter, refusal, …) fails with `LLM_REMOTE_INCOMPLETE`, with the provider's reason sanitized in the message.

## Reading visuals with the LLM (v1.29, `llm-assist-prepare --op extract --visuals`)

The deterministic intake reads shape text only and reports pictures, charts, SmartArt, groups and embedded objects as **not read**. Following the chantier-2 decision (*the LLM reads and proposes, the human validates, the deterministic engine verifies*), reading those visuals is the job of the LLM `extract` operation, for both formats the tool manages (PPTX and DOCX). IAF itself never OCRs or interprets an image.

```sh
python -m iaf llm-assist-prepare --op extract --source gd.pptx --classification synthetic \
  --visuals rendered --output ./assist-visual        # REQUEST.json + PROMPT.txt + VISUALS/*.png, no network call
python -m iaf llm-assist-call --request ./assist-visual/REQUEST.json --provider anthropic --model <model> \
  --allow-external --output ./assist-visual-call     # sends the prompt AND the pinned images
```

- **`--visuals none|embedded|rendered`** (default `none`: the request, prompt and files are byte-identical to v1.28). `embedded` collects the pictures stored in the package (`ppt/media`, `word/media`) referenced from a slide or from the DOCX body, with their location (slide number; for DOCX the heading-delimited section number of the text index), alt text, size and pixel dimensions. `rendered` adds a PNG rendering, by a local LibreOffice (`soffice`), of every slide that carries pictures, charts, SmartArt, embedded objects, groups or connectors, and of every DOCX page with pictures or vector drawings (location `page`). Rendering runs as a subprocess with a timeout, in a temporary directory with a throw-away profile, on a sanitized copy whose external relationships are removed; LibreOffice is an optional tool of the machine, not a dependency. Without `soffice` only the embedded pictures are collected and `visuals.render.status` says `SOFFICE_NOT_AVAILABLE`.
- **Formats and limits** (refused, never resampled): PNG, JPEG and GIF are sendable, detected from the bytes; EMF, WMF, SVG, TIFF, BMP and others are listed under `visuals.not_sent` with `FORMAT_NOT_SENDABLE` (a rendered slide or page shows them). At most 40 images, 4 MiB each, 24 MiB in all; beyond that `IMAGE_LIMIT`, `IMAGE_TOO_LARGE` or `TOTAL_LIMIT`. Externally linked pictures are never fetched (`EXTERNAL_LINK_NOT_FETCHED`).
- **Request**: `visuals` lists each image by `id` (`img-001`, `slide-010`, `page-003`), location(s), `sha256`, media type, bytes and alt text, plus what was not sent and why; `prompt_version` becomes `architecture-llm-assist-visual/1`. The bytes are written to `VISUALS/` next to `REQUEST.json`; `llm-assist-call` re-reads them and refuses any file whose SHA-256, size or type differs (`VISUAL_PIN`) or that is missing (`VISUAL_MISSING`).
- **Provider content parts**: OpenAI Responses `input_image` with a data URL, Anthropic Messages `image` block in base64, private OpenAI-compatible chat `image_url` with a data URL; each image is preceded by a text part naming its id and location. All existing guards apply unchanged (consent flags, public providers synthetic only, private endpoint for internal/restricted, fixed endpoints, no redirects, size limits, full response revalidation). `CALL-PROVENANCE.json` adds `images: {count, bytes, sha256: [...]}`.
- **Redaction cannot apply to images.** `--redact` still masks the text (and alt text), but pixels leave unredacted: `--visuals` together with `--redact` on an `internal`/`restricted` document is refused (`ASSIST_VISUAL_REDACTION`) unless `--allow-unredacted-visuals` acknowledges it (recorded as `visuals.unredacted_images_acknowledged`).
- **Response contract**: claims read in an image go in `visual_claims` (`id, subject, attribute, scope, value, image, unit, transcription, confidence`). `image` must be an image sent with this request and `unit` one of its locations (`ASSIST_SCOPE` otherwise); an empty or missing `transcription` is `ASSIST_CONTRACT`. A transcription cannot be checked as an exact substring, so the proposal carries the explicit status **`LLM_TRANSCRIBED_REVIEW_REQUIRED`**, `basis: llm_proposal`, evidence `{kind: visual_llm, image, image_sha256, slide|section|page, transcription}` and a value signal (`VALUE_IN_TRANSCRIPTION` / `VALUE_NOT_IN_TRANSCRIPTION`).
- **Adoption**: visual claims never enter `claims-draft.json`; `llm-assist-import`/`llm-assist-call` write them to `visual-claims-to-confirm.json`. A reviewer confirms each transcription against the image in the review workbench; the claim then enters the assessment with the existing `visual` evidence (`{slide, kind: visual}`), which the evidence review reports as `VISUAL_REVIEW_REQUIRED`, and the Studio provenance records the request and image SHA-256.

## PDF sources (v1.30)

`llm-assist-prepare --op extract --source design.pdf` indexes a PDF by page (`iaf/pdf_text.py`, stdlib only): the document index has `type: pdf`, `unit_kind: page`, one unit per page **with extractable text**, `pages`, `pages_without_text` (most often scanned pages; no OCR) and `not_extracted` rows. Extracted claims cite `{"page": N}`, and a quotation is `QUOTE_PRESENT` only on the exact text of that page. `--visuals embedded|rendered` works the same way with images located by `page` (pictures drawn on the pages; with LibreOffice, a rendering of each page carrying pictures or drawings or no text). Encrypted PDFs are refused (`PDF_ENCRYPTED`); size, page, object, nesting and decompression limits fail closed (`PDF_LIMIT`). Details and the reasons for a reader of our own: `review-workbench.md`, *PDF sources*.

## Other document formats (v1.31)

`document-index` and `llm-assist-prepare --op extract --source <file>` index every format of the intake
(`iaf/documents.py`): Markdown, plain text and HTML, OpenDocument text, presentation and spreadsheet, and Excel, besides
PPTX, DOCX and PDF (whose indexes are unchanged). The index of a new type carries `unit_kind` (`section`, `block`,
`slide` or `sheet`), one unit per unit with text (hidden sheets and slides are not units), and the `not_extracted`,
`document_not_extracted`, `active_content` and `encoding` it applies. Extracted claims cite the unit with that key
(`{"sheet": 1}`, `{"section": 3}`); the quotation must be an exact substring of the unit text, as for slides and pages.
`--visuals embedded` sends the pictures stored in ODT, ODP, ODS and XLSX packages, located by their unit; pictures of
Markdown and HTML are links and are never fetched (`EXTERNAL_LINK_NOT_FETCHED`); `rendered` makes no rendering for
these types (`NOT_SUPPORTED_FOR_TYPE`). The source may also be downloaded with an explicit consent:
`--source-url <https URL>` or `--confluence-page <id>` with `--allow-download` (see `review-workbench.md`, *Other
document formats and import from a link*); the index then records `source_download` (URL, host, time, SHA-256).

## Assistance operations (`llm-assist-prepare --op`)

| Operation | Input | Output (proposals, never facts) | Acceptance |
|---|---|---|---|
| `extract` | an indexed document (`--source`) | candidate claims citing a unit and an exact quotation; `claims-draft.json` keeps only verified quotations | the reviewer adopts claims in the review workbench |
| `challenge` | a validated assessment | missing controls, ambiguities, questions citing knowledge entries of the input; `controls-draft.json` | an architect adopts controls |
| `alternatives` | a design brief and a style | 2 to 6 candidate options citing knowledge entries, every assessment `uncertain`; `options-draft.json` | an architect qualifies them |
| `prefill` (v1.32) | an indexed document (`--source`) | proposed answers to the guided questions of the Design entry, each citing units and a quotation; refused proposals (unknown question, value not allowed) listed; `prefill-review.json` with every proposal `PENDING` | the architect accepts, edits or rejects each one in the Studio; `QUOTE_NOT_FOUND` only with a recorded override; unanswered questions stay unknown (see `studio-guide.md`, *Pre-fill the need from a document*) |

`--visuals embedded|rendered` applies to `extract` and `prefill`; claims or answers read in images are
`LLM_TRANSCRIBED_REVIEW_REQUIRED`. `llm-assist-call` and the Studio server call apply the same guards to every operation.

## Server-side call from the review workbench (v1.30, `iaf app --allow-llm-calls`)

Off by default. With the flag, `POST /api/review/assist/call` sends one request prepared by the workbench through `llm_assist.remote_response`, the function behind `llm-assist-call`, so the guards are identical:

- **Body** (closed shape): `request` (as prepared), `provider` (`openai` | `anthropic` | `private`), `model`, `allow_external`, `allow_private`, `allow_unredacted_visuals`, `images` (`[{id, content_base64}]`, the pinned images of a visual request, same order), optional `timeout` (1–120 s, default 60) and `max_output_tokens`. There is no field for a key, a URL or a header: credentials and the private endpoint come from the server environment only (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `IAF_LLM_ENDPOINT`, `IAF_LLM_API_KEY`).
- **Consent per call**, mirroring the CLI: `allow_external` for a public provider, `allow_private` for the private endpoint, the other one refused (`ASSIST_INPUT`); a request whose preparation acknowledged unredacted images also needs `allow_unredacted_visuals` (`ASSIST_VISUAL_REDACTION`). Public providers stay synthetic-only (`LLM_CLASSIFICATION`), the synthetic-only preview refuses anything else (`REVIEW_DEMO_ONLY`).
- **Bounds**: prompt bound, 96 KiB response bound, no redirect, stop reason checked before parsing, response pinned to the request SHA and revalidated; each image re-verified against its SHA-256, size and type (`VISUAL_PIN`, `VISUAL_MISSING`). Classified call records are never written into a Git checkout (`LLM_RESTRICTED_GIT`).
- **Result**: the answer of `POST /api/review/assist/import` (proposals, Markdown, controls draft) plus `response`, `call_id` and `call_provenance`. Nothing is applied: the human actions of the workbench are unchanged.
- **Provenance**: `<root>/llm-calls/<call-id>/CALL-PROVENANCE.json` (the `llm-assist-call` record plus `call_id`, `channel: STUDIO_SERVER`, `endpoint_host`, `consent_recorded`, `called_at`) and `AI-RESPONSE.json`; audit event `review.assist_call` (identifiers and digests only). A review created with `llm_calls: [call-id, ...]` stores the records in `inputs/llm-call-provenance.json`; unknown identifiers are refused (`REVIEW_LLM_CALL`).
- `GET /api/review/assist/call-options` tells the page which providers are configured and their endpoint hosts, never a credential.
- **Classification bound by the server** (v1.32.x, review F-04): the server calls a model only with a request it prepared itself. `POST /api/review/assist/prepare` records `<root>/llm-prepared/<request-sha256>.json` (operation, classification, document SHA-256, no content) and an audit event `review.assist_prepare`; the call takes its classification from that record, never from the request body. A request that was not prepared by this server is refused (`ASSIST_NOT_PREPARED`); a request whose classification was changed after preparation is refused (`CLASSIFICATION_MISMATCH`). When the Studio edits a saved dossier, the preparation names it (`project`) and its **stored** classification must be the request's (`CLASSIFICATION_MISMATCH`). A saved dossier's classification is never changed in place, upward or downward (`PROJECT_CLASSIFICATION`): create a new dossier, which is journaled with its classification (`project.create`). `CALL-PROVENANCE.json` records `classification_basis` (`DECLARED_BY_THE_USER_AT_PREPARATION` or `STORED_DOSSIER_CLASSIFICATION`) and `prepared_request: RECORDED_BY_THIS_SERVER`.

### What the classification is, and what it is not

The classification (`synthetic`, `internal`, `restricted`) is **declared by the user**. IAF does not and cannot detect
confidential content in a document: a misclassified document is sent as declared. The guards only make the declaration
explicit, consistent and recorded (the same value from preparation to call, the stored value of a saved dossier, the
audit log). **Public providers are for synthetic or demonstration documents only**; internal and restricted documents
go to an authorised private endpoint (`--allow-private`). On the command line, `llm-assist-call` keeps the
classification written in `REQUEST.json` and says so: its result and `CALL-PROVENANCE.json` carry
`classification_basis: DECLARED_BY_THE_USER_NOT_DETECTED` and a `classification_note`.

Tests use an injected transport (`iaf.web.server(..., llm_send=...)`, `assist_call.call(..., send=...)`); no test reaches the network.

## Relation to the kernel `ADVISORY` status

The analysis kernel (`iaf/engine.py`) has its own advisory frontier: a ruleset rule with `method: assisted` becomes `ADVISORY` when a provider contribution (`provider/1.0`: `rule_id`, `message`, `evidence` references pinned in the dossier) is supplied with `--assistant-output` (`iaf/providers.py`, `FileProvider`). `ADVISORY` on a mandatory rule keeps the analysis `Partial`; it never makes it `Continue`.

**Decision (v1.27): the LLM review and the LLM assistance are deliberately not wired into that frontier.** Their outputs have a different shape and subject: `llm-call`/`llm-import` produce findings on *decision-matrix pairs* (option × criterion) of an `evaluate-decision` result, and `llm-assist` produces *proposals* (claims, controls, candidate options) that a human must adopt before they enter a dossier. Neither targets a ruleset `rule_id`, and neither cites dossier store references, so a mapping would have to invent the link. The kernel `ADVISORY` status is therefore **reserved** for `assisted` rules fed by an explicit, schema-validated `provider/1.0` file (as in the demo). A future bridge would need its own contract (which `assisted` rule, which pinned evidence) and is out of scope.

## Transport protocol references

- OpenAI, *Responses API — Create a response*, https://platform.openai.com/docs/api-reference/responses/create (text generation API, not proof that IAF analyses are correct; consulted 2026-11-06).
- Anthropic, *Messages API*, https://platform.claude.com/docs/en/api/messages, `POST /v1/messages` (generation API, not an architecture rule; consulted 2026-11-06).

The prompt and the contribution schema `architecture-llm-response/0.1` are **IAF adaptations**, not standards proposed by these providers.
