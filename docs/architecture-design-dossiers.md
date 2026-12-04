# Versioned HLD / Detailed Design — IAF v1.12

[Version française](architecture-design-dossiers.fr.md) · [Documentation index](README.md)

## Purpose

Produce **design drafts to be reviewed**, not executable flows or an automatic certification of conformance. IAF reuses the need, the participants, the steps, the contracts (declared references and fingerprints), the criteria, the alternatives and the references of the review. Missing parameters remain `NOT_SPECIFIED` with an owner to be designated.

The engine **does not write** retry rules, security schemes, timeout values, delivery guarantees or error contracts that the inputs do not provide. A provided field remains `AUTHORED_UNVERIFIED` until human review. Even complete structured coverage does not mean that an architecture is valid.

## Local start, fully synthetic data set

```sh
python -m iaf evaluate-decision \
  --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --stress examples/stress/synthetic-order-stress.json \
  --dependencies examples/decision/synthetic-order-dependencies.json \
  --design-details examples/decision/synthetic-order-design-details.json \
  --output /tmp/iaf-design-dossier-example
```

Additional outputs (in addition to `result.json`, the options review, the risks and the ADR):

- `DESIGN-DOSSIER.json`: deterministic projection, classification, SHA of the source/input/review, coverage and declared elements.
- `HLD-DRAFT.md`: objectives, requirements, logical context, participants, alternatives and limits; Mermaid diagram of **the need's steps only**.
- `DETAILED-DESIGN-DRAFT.md`: steps, contracts, error handling, idempotency, security, observability, cross-cutting controls and attached evidence.
- `DESIGN-COVERAGE.md`: document coverage matrix, unknowns and owners for the board.

The closed schema `architecture-design-details/0.1` is published in `iaf/schemas` and can be exported with `python -m iaf schemas --output /tmp/iaf-schemas`.

## Responsibilities of the `architecture-design-details/0.1` contract

| Field | Source | Validation guarantee |
|---|---|---|
| `decision_request_sha256` | Decision review | Exact fingerprint; stale data rejected |
| `candidate_option_id` | Proposed option | Exact match; never an approval |
| `classification` | Source dossier | A divergent classification is forbidden |
| `components[].participant_id` | `design-brief.participants` | Known and unique reference |
| `exchanges[].step_id`, `contract_id` | `design-brief.steps` | Exchange and contract declared together |
| `contracts[].contract_id` | `design-brief.contracts` | Known reference; **the hash of the target file is not re-verified** |
| `criterion_responses[].criterion_id` | Criteria review | Unique reference and quotations linked to the **same criterion** |
| `cross_cutting[].control_ids` | Controls review | Controls exist and quotations are linked to those controls |
| `source_claim_ids` | Quotations already linked to the chosen option | No out-of-context reference, but **semantic validity not certified** |

For each exchange, the optional fields are `acknowledgement`, `error_handling`, `idempotency`, `security`, `observability`. Their absence surfaces a gap. The six expected cross-cutting themes are: `security`, `reliability`, `observability`, `performance`, `privacy`, `governance`. Each must be qualified as `declared`, `open` or `not_applicable`, with an explanation, an owner and a verification plan. `not_applicable` is a **declaration**, not an approved exemption.

## Security and confidentiality

- PPTX sources do not leave the machine; the example and CI contain only synthetic data.
- `internal` and `restricted` outputs are **refused in a Git repository**. Store these dossiers in an appropriate, protected local directory.
- JSON import rejects duplicate keys; schemas are closed; unknown references and stale fingerprints block the creation of the dossier.
- Labels are escaped in Markdown; graph identifiers are generated, without evaluating arbitrary content.
- The model performs no automatic ranking, does not turn an external recommendation into internal policy and signs no decision.

## Acceptance criteria for this version

The generator must be deterministic, keep the source → decision → detail link, identify what is missing even when the main elements are all present, not confuse "filled in" with "valid", and prevent accidental exposure of restricted sources in CI. Software tests do not replace an independent expert architecture review.

## Explicit limits

The output remains a Markdown/JSON draft and a Mermaid **logical view**; it is neither a physical deployment model nor an automatic capture of the meaning of PowerPoint diagrams. The correctness of the technical mechanisms entered, the contracts and the non-functional requirements must be decided by the architect and the owners. The quality of the judgments will have to be compared with external expert reviews, without inventing their conclusions.
