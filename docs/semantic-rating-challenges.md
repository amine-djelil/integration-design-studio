[Version française](semantic-rating-challenges.fr.md)

# v1.16 — Counter-review of declared architectural ratings

## Purpose

IAF validates a **limited kind of internal consistency**, not the meaning of any arbitrary architectural claim. In v1.15, a maintainer could replace an `unfavorable` or `uncertain` assessment by `favorable` without necessarily changing the independent organization-governance finding. v1.16 identifies the resulting *potential disagreement* when a reviewer explicitly maps the applicable organization policy to the relevant mandatory decision criterion.

The inputs and the corresponding authority levels remain separate:

- **Source documents and evidence:** SHA-256 and quote-presence only; quotes do not prove their interpretation.
- **Project facts / alternative ratings:** declared, not independently assessed.
- **Organization policies:** versioned, scoped, integrity-checked snapshots; their actual adoption and approvers are not authenticated.
- **Policy-to-criterion bridge:** human-authored, pinned to the exact decision and policy pack, **not** a machine-inferred semantic relationship.
- **Assessment result:** warnings, unknowns and review questions; never an architecture approval, score or winner.

## Contract and statuses

`architecture-semantic-bridge/0.1` contains `decision_sha256`, `organization_pack_sha256`, `classification`, `review_status: HUMAN_MAPPING_NOT_AUTHENTICATED`, and mappings `{policy_id, criterion_ids, owner, rationale}`. Only existing policies and criteria are accepted. Mandatory organization policies may only map to **mandatory** criteria. The bridge is stale if either referenced input changes.

The review emits:

| Signal | Meaning |
|---|---|
| `FAVORABLE_VS_DECLARED_MANDATORY_VIOLATION` | A favorable rating for the mapped criterion disagrees with an applicable mandatory policy's *declared* violation; requires review, not automatic rejection |
| `FAVORABLE_WITH_DIVERGENT_DECLARATIONS` | Document claims relevant to the favorable rating conflict |
| `FAVORABLE_WITH_INSUFFICIENT_EVIDENCE` | Evidentiary link missing, out of scope or unverified |
| `FAVORABLE_WITH_UNRESOLVED_MANDATORY_POLICY` | Policy evaluation cannot yet establish applicability or satisfaction |
| `FAVORABLE_WITH_UNVERIFIED_POLICY_SOURCE` | Policy snapshot was not fully SHA-verified |
| `UNMAPPED_MANDATORY_OBLIGATION` | A potentially applicable obligation is not connected to a reviewed criterion |

**Absence of a signal does not validate a rating.** `architectural_validity` remains `NOT_DECIDED`, `independent_semantic_accuracy` remains `NOT_MEASURED`. The existing decision assessment and candidate are unchanged.

## Commands

From the project root, run the synthetic-only, maintainer-authored mutation corpus:

```bash
python -m iaf benchmark-semantic \
  --corpus examples/semantic_challenges/manifest.json \
  --benchmark examples/architecture_benchmark/manifest.json \
  --output /tmp/iaf-semantic-benchmark
```

For an individual **synthetic** case, run `evaluate-decision` with the source, assessment, decision and organization pack/context plus `--semantic-bridge examples/semantic_challenges/cases/event-fanout.json`. This writes `SEMANTIC-CHALLENGES.md` and `result.json`. The CLI never calls any LLM/API.

`python -m iaf schemas --output /tmp/iaf-v116-schemas` exports the strict contracts.

## Evaluation design and limitations

The six cases are reused from the pinned v1.15 corpus: SAP/ERP, pub-sub, ESB migration, transcoding, agent permissions, and EDI/security. Each mutation changes **only one declared rating** to `favorable`; the test harness recomputes the derived SHA pins for the deliberately changed *synthetic* decision and context. A different, unrelated criterion serves as a control. The benchmark then asks whether the declared policy-rating conflict is raised and whether the unrelated criterion is left alone.

These are **maintainer-authored, seeded counterexamples**. Detection of all seeded cases proves only the stated consistency mechanism works on the supplied inputs. It says nothing about semantic understanding of novel requirements, real acceptance criteria, the correctness of mappings, policy authority, exhaustive coverage or independent architectural accuracy. Collection of blind expert evaluations remains a separate, outstanding activity.

No confidential EDI or customer document is included. Do not reuse these fictional policy IDs as real organization decisions.
