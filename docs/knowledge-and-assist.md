[Version française](knowledge-and-assist.fr.md)

# Ingested knowledge, styles, upstream LLM assistance and committee outputs (v1.19)

[Documentation index (EN)](README.md) · [Architecture](architecture.md) · [ADR-031](decisions/ADR-031.md) · Originating audit: `reviews/IAF-v1.18/02-framework-audit/`

This guide covers what v1.19 adds to the review chain. Principle: **the tool ingests knowledge once and applies it to every dossier**; the architect validates, the engine verifies, the LLM proposes.

---

## 1. Ingested knowledge (`iaf/knowledge.py`)

### 1.1 Embedded sources

**Principle (1.20.0, D-07).** The embedded base contains only patterns and controls tied to **neutral references to established consensus**. Vendor references, and rules specific to an organization, come from packs that the organization loads itself (`--knowledge`). Validation enforces this (`KNOWLEDGE_UNSOURCED`): a control in the embedded base must cite at least one normative reference of kind `standard`, `reference_book`, `reference_paper` or `community_guidance`. It must provide an HTTPS link and a verification date, and may not cite any `vendor` or `organization` reference. Its priorities carry `priority_basis: proposed_by_iaf`, and no paraphrase claims endorsement.

| Source | Content | Status |
|---|---|---|
| `eip-hohpe-woolf` | 36 EIP patterns, paraphrased by IAF (context, limits), with each pattern's URL on enterpriseintegrationpatterns.com | `public`, lifecycle `proposed` (paraphrases not reviewed by the authors) |
| `iaf-reference-checklists` | 35 reference controls for six styles. Each cites its references, with the date they were verified: RFC 9110 and 9457, OpenAPI 3.2, AsyncAPI 3.0, CloudEvents, W3C Trace Context, SemVer, ASC X12, ISO 9735 / UN/EDIFACT, OWASP (API 2023, Secrets Management, LLM 2026, Agentic 2026), EIP, *Release It!*, Fowler, Feathers, NIST SP 800-128, DAMA-DMBOK, *Sagas* | `public`, lifecycle `proposed`. Priorities **proposed by IAF**, since no source sets them |

Optional packs provided in `examples/knowledge/` (load with `--knowledge examples/knowledge` from a clone; they are also shipped in the wheel under `iaf/fixtures/knowledge/`):

| Pack | Content | Why outside the base |
|---|---|---|
| `sap-isa-m` | 14 SAP ISA-M vocabulary entries (styles, use cases, phases) | **Vendor** framework (`kind: vendor_reference`). Corrected in 1.20.0: Process, Data, Analytics, User and Thing Integration are *styles*, not domains |
| `iaf-example-organization-controls` | 15 controls kept out of the base for lack of a direct public reference | Example of an **organization pack** (`kind: organization`, priorities `organization`). It shows how an organization adds and owns its own controls |

The `REFERENCE-CONTROLS.md` report shows, for each control, its references (title, section, kind, link) and marks priorities as "proposed by IAF".

The styles: `erp-sync-api`, `event-fanout`, `b2b-file-edi`, `esb-ipaas-migration`, `reference-data-transco`, `agentic-tooling`.

```bash
python -m iaf knowledge-controls --style erp-sync-api
python -m iaf knowledge-search --query "timeout réponse perdue réconciliation" --limit 5
```

### 1.2 Ingesting the organization's knowledge

```bash
# Markdown/HTML export of a Confluence space or of a Git repository of standards/ADRs
python -m iaf knowledge-import --markdown ./export-confluence --source-id org-standards \
  --issuer "Équipe architecture intégration" --classification internal --output ./knowledge

# Confluence REST (token in IAF_CONFLUENCE_TOKEN, never as a parameter)
IAF_CONFLUENCE_TOKEN=… python -m iaf knowledge-import --confluence https://wiki.example.com --space INT \
  --label adr --source-id org-confluence --issuer "Équipe architecture" --output ./knowledge

# Previous IAF reviews
python -m iaf knowledge-import --reviews ~/iaf-root --source-id iaf-reviews --output ./knowledge
```

Front matter recognized in Markdown pages: `title`, `type` (standard, adr, pattern, guide…), `lifecycle` (`proposed`, `declared_approved`, `superseded`, `retired`), `owner`, `version`, `styles`, `facets`, `tags`, `url`. **Nothing is inferred**: a page without `lifecycle` is `unknown`. Each page is pinned by SHA‑256; `INDEX.json` holds the manifest.

### 1.3 Applying reference controls to a review

```bash
python -m iaf evaluate-decision --source gd.pptx --assessment assessment.json --file decision.json \
  --style erp-sync-api --knowledge ./knowledge --calm --output ./revue
```

`REFERENCE-CONTROLS.md` lists, for the declared style, each reference control with `ADDRESSED`, `PARTIALLY_ADDRESSED` or **`CONTROL_NOT_ADDRESSED`**. An unaddressed control means the dossier **does not ask the question** — it is neither a violation nor compliance. A `CONTROL_NOT_ADDRESSED` of priority P0/P1 forces `REVISION_REQUIRED`.

### 1.4 Search by meaning (optional, [ADR-037](decisions/ADR-037.md))

BM25 stays the default and the base. An **embedding index** can complement it: entries are also ranked by the similarity of their embedding to the query's, and the two rankings are fused. Nothing changes unless you ask for it.

**Embedders.** Built in: `private` (the organization's OpenAI-compatible `/embeddings` endpoint), `local-http` (an embeddings server on this computer) and `test-hash` (**tests only**: hashed character trigrams, lexical, declared `semantic: false`). Others come from an installed plugin of the entry-point group `iaf.embedders`, imported only when named with `--embedder`.

```bash
# Private endpoint: internal or restricted knowledge allowed, explicit consent
IAF_EMBED_ENDPOINT=https://llm.interne.example/v1/embeddings IAF_EMBED_API_KEY=… \
  python -m iaf knowledge-embed --knowledge ./knowledge --embedder private --model embed-small --allow-private
# Local model on 127.0.0.1, nothing leaves the computer: Ollama (`ollama pull nomic-embed-text`) ...
IAF_EMBED_LOCAL_URL=http://127.0.0.1:11434/v1/embeddings \
  python -m iaf knowledge-embed --knowledge ./knowledge --embedder local-http --model nomic-embed-text
# ... or llama.cpp: `llama-server -m model.gguf --embeddings --port 8080`
IAF_EMBED_LOCAL_URL=http://127.0.0.1:8080/v1/embeddings \
  python -m iaf knowledge-embed --knowledge ./knowledge --embedder local-http --model local
python -m iaf knowledge-embed --knowledge ./knowledge --check          # FRESH (exit 0) or STALE (exit 1), no call
python -m iaf knowledge-search --knowledge ./knowledge --semantic --query "avoid duplicates" --limit 5
```

The index sits next to the knowledge: `EMBEDDINGS.bin` (float32 little-endian, normalized rows) and `EMBEDDINGS.json` (contract `knowledge-embedding-index/0.1`: embedder, model, transfer, plugin provenance, dimension, SHA-256 of the vectors, SHA-256 of the knowledge manifest, SHA-256 of each embedded text). With no `--knowledge`, `--output` gives its directory (the packaged base alone).

**Where the text goes.** Same rules as the LLM calls:

| Embedder `transfer` | Text allowed | Consent |
|---|---|---|
| `none` (`test-hash`), `loopback` (`local-http`, URL limited to 127.0.0.1 / localhost / ::1, no proxy) | any classification | none: nothing leaves the computer |
| `private` (`IAF_EMBED_ENDPOINT`, HTTPS) | synthetic, public, internal, restricted | `--allow-private` |
| `public` (plugin; undeclared transfer counts as public) | synthetic or public only | `--allow-external` |

The index takes the highest classification of the embedded sources. **The query is `internal` by default** (`--classification`), because it can carry dossier text: with a private endpoint, `knowledge-search --semantic` also needs `--allow-private`. No redirect, timeout 1-120 s (`--embed-timeout`), at most 32 texts of 8,000 characters per request, credentials from the environment only.

**Ranking.** Reciprocal rank fusion: `fused(d) = 1/(60 + bm25_rank(d)) + 1/(60 + vector_rank(d))`, ranks from 1, a term dropped when `d` is absent from that list (each list is cut at `max(3 × limit, 30)`). Each result reports `bm25_rank`, `bm25_score`, `vector_rank`, `cosine`, `fused_score` and `exact_keyword_hit`. An entry holding every query term that BM25 returns within the limit is **never dropped** (`kept_as_exact_keyword_hit` when fusion alone would have pushed it out).

**Staleness.** An entry whose text changed since the index was built is `STALE`; a new entry is `missing`, a removed one `orphan`. Their vectors are never used; BM25 still finds them; the response lists them under `retrieval.index_status`. `--require-fresh` refuses a stale index. The query must use the embedder, model and endpoint host of the index (`EMBED_MISMATCH`).

**Assistance.** `llm-assist-prepare --op challenge --semantic` (same options) retrieves the knowledge with the hybrid ranking; the query is built from the dossier's controls and takes the request classification. `REQUEST.json` records `knowledge_retrieval`; the model still cites only entries present in the request. The Studio loads the packaged base only: build its index with `knowledge-embed --output ./studio-index --embedder …` (no `--knowledge`), then start `iaf app --embedding-index ./studio-index` (`--embedder NAME` for a plugin); the assist panel then shows "Search by meaning" with the embedder, the model and where the query goes; ticking it is the consent for that preparation.

**A local model as a plugin (sentence-transformers).** Not a dependency of IAF; a package of your own declares the entry point:

```toml
[project.entry-points."iaf.embedders"]
st-local = "my_embedders:SentenceTransformerEmbedder"
```

```python
class SentenceTransformerEmbedder:
    transfer = 'none'     # declared, recorded in provenance, not verified by IAF
    semantic = True
    def __init__(self, model=None):
        from sentence_transformers import SentenceTransformer
        self.model = model or 'all-MiniLM-L6-v2'
        self._model = SentenceTransformer(self.model)
    def embed(self, texts):
        return [list(map(float, v)) for v in self._model.encode(texts)]
```

then `python -m iaf knowledge-embed --knowledge ./knowledge --embedder st-local` and `knowledge-search --semantic --embedder st-local`.

**What it is worth.** `evaluation/semantic-retrieval/` holds 20 synthetic paraphrases of packaged entries (`tools/eval_semantic_retrieval.py`). With the **test embedder**, recall@3 is 14 for both BM25 and hybrid and recall@5 goes from 14 to 15, and hybrid loses no case that BM25 finds alone. With 30 controls, hybrid reached 17 at recall@5: two paraphrases (`eip.claim-check`, `eip.aggregator`) leave the top five. That embedder is **lexical** (plural and other word forms, shared word fragments): it is not semantic, and real semantic gains depend on the model. The paraphrases were written by people who know the entries; this is a smoke check, not a benchmark. Similarity ranks candidates for a human; it proves nothing.

---

## 2. Facets and scope (`iaf/facets.py`, `knowledge/facets.json`)

A dictionary of 56 canonical facets (`ack_semantics`, `idempotency_key`, `secret_storage`, `consumer_topology`…) with aliases. Fact attributes, the `design.*` facets of policies and the attributes of technical constraints are mapped to the same identifier. Each review contains a facet report (`CANONICAL`, `ALIAS` → canonical, `UNKNOWN` → suggestions); an unknown facet is not evaluated by the rules that name it.

Unified scope accepted everywhere: `{phase, flow, boundary}` mandatory, `country`, `system`, `environment` optional.

```bash
python -m iaf repin --dir ./inputs --source gd.pptx          # dry-run: lists the fingerprints to recompute
python -m iaf repin --dir ./inputs --source gd.pptx --write  # writes assessment/decision/dependents
```

---

## 3. Alternatives and decision skeleton (`iaf/styles.py`, `iaf/review_outputs.py`)

```bash
python -m iaf alternatives --style event-fanout --brief need.json --output ./alt
python -m iaf decision-skeleton --style erp-sync-api --brief need.json --assessment assessment.json \
  --id decision-orders --title "Alternatives commandes" --output decision.json
```

`alternatives` produces 2 to 3 candidates per style whose benefits and drawbacks **cite knowledge entries**; all ratings are `uncertain`, `proposed_option` is `null`. `decision-skeleton` keeps only the criteria for which **a control in the dossier covers the attribute** (real links); `requirement_ids` and `owner` must be reviewed, and no evidence is linked.

---

## 4. Upstream LLM assistance (`iaf/llm_assist.py`)

| Operation | Input | Output (always `basis: llm_proposal`) | Deterministic verification |
|---|---|---|---|
| `extract` | Indexed PPTX, DOCX or PDF (text, notes, PDF pages with text; no OCR) | Candidate facts + candidate matches | Quotation = exact substring of the indicated unit; attribute known to the dictionary; otherwise rejected (`QUOTE_NOT_FOUND`, `UNKNOWN_FACET`) |
| `challenge` | Validated assessment + style + index (+ declared organizational pack) | Missing controls, ambiguities, candidate contradictions, questions | Each proposal cites entries **present in the request**; `already_controlled` computed; `controls-draft.json` ready to complete |
| `alternatives` | Need + style | Sourced candidates | Existing sources; ratings forced to `uncertain` |

```bash
python -m iaf llm-assist-prepare --op extract --source gd.pptx --style b2b-file-edi --classification internal \
  --redact 'ZOC_[A-Z_]+' --output ./assist-extract           # PROMPT.txt + REQUEST.json, no network call
# → paste the model's JSON response into response.json
python -m iaf llm-assist-import --request ./assist-extract/REQUEST.json --response response.json --output ./assist-extract-out
# or call a private OpenAI-compatible endpoint (internal/restricted data allowed, explicit consent)
IAF_LLM_ENDPOINT=https://llm.interne.example/v1/chat/completions IAF_LLM_API_KEY=… \
  python -m iaf llm-assist-call --request ./assist-extract/REQUEST.json --provider private --model local --allow-private --output ./assist-call
```

Guarantees: closed identifiers, request SHA verified in the response, strict schema, 60 proposals max, no HTTP redirects, keys only through environment variables, `CALL-PROVENANCE.json`. Public providers (`openai`, `anthropic`) remain limited to `synthetic` data.

In the Studio (`/review`, screen 02): "Upstream LLM assistant" prepares the prompt, validates the pasted response and adds to the draft the facts with a verified quotation and the proposed controls (subject, scope and owner still to be completed). Since 1.19.1, the panel shows the dossier's classification, applies the entered redaction patterns (`redact`) to the document text before it is put in the prompt, requires confirmation for a `restricted` document (`acknowledge_restricted`), and the origin of the added items is recorded in the saved dossier (see `review-workbench.md`, "Studio provenance"). Since 1.29, `extract` can also let the model read the visuals (`--visuals embedded|rendered`, "Read visuals with the LLM" in the Studio); see `llm-assisted-review.md`, "Reading visuals with the LLM".

**Framed untrusted data (1.21, T-B05).** The prompt places the request between two markers `<<<IAF-UNTRUSTED-<nonce>` and `IAF-UNTRUSTED-<nonce>>>>`. The nonce is the first 12 characters of the request's fingerprint. A document cannot predict it, and any occurrence of `IAF-UNTRUSTED-` in the data is neutralized before framing. The `iaf/prompt_safety.py` module additionally searches all strings of the request for known injection phrasings, in English and French:
- instructions to ignore;
- role reassignment;
- mention of the system prompt;
- role tags;
- imposed answer ("approved", "no finding");
- secret exfiltration;
- forged marker.

The result is written to `UNTRUSTED-CONTENT-SCAN.json`, next to `PROMPT.txt` (`llm-assist-prepare`, `llm-prepare`), and returned by the `/review` workbench, which shows a warning above the prompt. **This is only a signal**: the request is neither blocked nor modified, and the absence of detection does not prove the content is safe. The underlying protection stays the same: strict-schema response, closed identifiers, re-verified quotations, output always advisory.

Each accepted candidate fact carries `value_check` (`VALUE_IN_QUOTE` / `VALUE_NOT_IN_QUOTE` / `NOT_CHECKED`) and the summary counts `value_not_in_quote`: the quotation may be exact without containing the value proposed by the model (rephrasing, inference). This signal does not invalidate the proposal; it tells the reviewer what to check against the slide. `CALL-PROVENANCE.json` records the host name of `IAF_LLM_ENDPOINT` (without path or parameters) for the `private` provider. Office files containing a `<!DOCTYPE` or `<!ENTITY` declaration are refused before XML parsing.

---

## 5. Declared, deduced, verdict, conditional opinion

Each row of the matrix carries `declared_rating` (author) and `engine_finding` (engine: `EVIDENCE_GAP`, `DIVERGENT_DECLARATIONS`, `SOURCE_UNVERIFIED`, `NONE`). The result contains:

- `declared_conflicts`: unfavorable ratings on a mandatory criterion — **what the author says**;
- `findings`: what the **engine** deduces (gaps, divergences, declared policy violations, policy conflicts, technical tensions, document/policy contradictions, semantic contradictions);
- `open_points`: declared uncertainties, unaddressed reference controls, policies that cannot be evaluated, declarations without a source;
- `verdict`: `MANDATORY_CONFLICT` / `OPEN_POINTS_ONLY` / `NO_FINDING`, and `verdict_basis`: `declared_only`, `deduced_only`, `declared_and_deduced`;
- `conditional_opinion` per option: `BLOCKED_UNTIL_RESOLVED` / `ACCEPTABLE_IF` / `NO_ENGINE_OBJECTION`, with the points to resolve — generated by rules, without score, without ranking.

`status` (`REVISION_REQUIRED` / `HUMAN_REVIEW_REQUIRED`) keeps its historical semantics.

---

## 6. Governance against the document

For the documented candidate, each applicable policy receives `document_support`: `DOCUMENT_SUPPORTS`, `DOCUMENT_CONTRADICTS`, `DOCUMENT_DIVERGENT`, `NO_DOCUMENT_FACT` (suffix `_QUOTE_UNVERIFIED` if a quotation is not verified). A design declaration aligned with the policy but without a documentary fact is marked `declaration_without_source`. The other alternatives, not described by the document, are `OPTION_NOT_DOCUMENTED`.

Composable expectations: `{"all": [...], "any": [...], "not": [...]}`. Obligation conflicts are also detected for incompatible `gte/lte`. Symmetric semantic counter-review: `UNFAVORABLE_VS_DECLARED_ALIGNMENT`, `DECLARED_ALIGNMENT_VS_DOCUMENT`.

---

## 7. Committee outputs

- `ADR-DRAFT.md` follows **MADR 4.0**; *Chosen option* remains "not recorded".
- `--calm` writes `CALM-REVIEW.json` (CALM 1.2: participants → nodes, steps → `connects`, controls/policies/reference controls → `controls`). Offline validation: `python tools/validate_calm.py ./revue/CALM-REVIEW.json`.

---

## 8. External measurement and stopping criterion (`iaf/expert_metrics.py`)

```bash
python -m iaf expert-metrics --result ./revue/result.json --template-for arch-a --output ./fiche-a.json
# the reviewer fills in their findings BEFORE reading the IAF outputs, then matches and judges each IAF item
python -m iaf expert-metrics --result ./revue/result.json --record ./fiche-a.json --record ./fiche-b.json --output ./metrics
```

The software **counts**: contribution (relevant IAF items not raised by the reviewer), recall, precision; only records declared blind and independent enter the summary; `go_no_go` = `GO` from two relevant contributions. It does not grade or authenticate reviewers.

---

## 9. What v1.19 does not do

No OCR (a PDF is read for the text its pages carry, v1.30); no embedding model shipped (optional search by meaning with an index you build, §1.4, ADR-037); no complete bridge between the canonical core and the review chain; no sourced platform profiles; no authentication of approvals; a public LLM never sees internal data.
