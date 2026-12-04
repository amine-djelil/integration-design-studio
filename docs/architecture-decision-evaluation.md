# IAF 1.8 — Evaluating alternatives with evidence and requirements

[Version française](architecture-decision-evaluation.fr.md) · [Documentation index](README.md)

## Purpose

Link **a requirement → a design criterion → a control question →
a contextualized claim → an alternative**. Documents and their
presence are verified separately from their architectural interpretation.
The tool does not compute a "validity" score and does not choose a solution
in place of the architecture owner.

The engine reuses the existing contracts without silent conversion:
`design-brief/0.1`, `design-options/0.1` and `architecture-assessment/0.1`.
The closed contract added is `architecture-decision-evaluation/0.1`;
JSON Schema export: `iaf/schemas/architecture-decision-evaluation.schema.json`.

## Local run — fully synthetic example

```bash
python -m iaf evaluate-decision \
  --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --output ../decision-test
```

Outputs: `result.json`, `DECISION-REVIEW.md`, `ADR-DRAFT.md`.
`ADR-DRAFT.md` **never** contains an approval. Exit code 0 = command
technically successful; the business status is in `result.json`:
`REVISION_REQUIRED` or `HUMAN_REVIEW_REQUIRED`.

## Contracts and interpretation

- `assessment_sha256` pins **the input** of the document review; the engine
  itself rereads the original PowerPoint and re-verifies its fingerprint and quotations.
  Changing the source or the review requires a new explicit qualification.
- `brief` contains the requirements, acceptance criteria and participants of the design.
- `options` contains the common comparison of all alternatives; the
  `favorable/unfavorable/uncertain` ratings are **declared**, not computed.
- `criterion_links` links each criterion to its requirements and to the controls of the
  dossier; duplicates and unknown references are rejected.
- `evidence_bindings` links each option/criterion pair to the explicitly
  contextualized claims. The comparison rejects a quotation coming
  from another subject, another property or another exact scope.
- Missing justifications in **any** alternative,
  P0/P1 controls absent from the comparison and unlinked requirements
  remain visible and keep the review in the `REVISION_REQUIRED` state.
- The report carries over the **references, their role and their limits** from the document
  control; general guidance is not presumed to be internal policy.

`EVIDENCE_GAP`, `SOURCE_UNVERIFIED`, `DIVERGENT_DECLARATIONS`,
`JUSTIFICATION_MISSING` and `CONTROL_EVIDENCE_GAP` have distinct meanings.
`DECLARATIONS_SOURCED_INTERPRETATION_REQUIRED` means: the quoted statements
exist in the document; this does **not** qualify their relevance.
An `unfavorable` on a `mandatory` criterion gives
`POTENTIAL_MANDATORY_CONFLICT` to investigate, without automatically rejecting the pattern.

**No weighted score and no automatic ranking**: even two identical
ratings do not prove that the options are equivalent. Only the architect can
interpret the trade-offs, risks, sources, assumptions and applicable rules.

## Confidentiality

The examples provided are synthetic. The original PowerPoint source remains
local and is never copied into the result. `internal` and `restricted` reports
are refused when you try to write them into a Git checkout; they must
be stored outside a versioned folder. CI processes only the synthetic
fixtures and emits no data from a client dossier.

## Verification and limits

```bash
python -m unittest tests.test_decision_evaluation -v
python -m iaf schemas --output ../schemas-v18
```

The evaluation is deterministic, reproducible, and attentive to fingerprints,
references and scopes. **Argued architectural reasoning**,
the interpretation of visuals and the qualification of enterprise rules remain
to be consolidated by an expert review. The optional AI is not required.
