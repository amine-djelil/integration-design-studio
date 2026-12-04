# IAF 1.7 — Evidence review of a General Design PowerPoint

[Version française](architecture-evidence-review.fr.md) · [Documentation index](README.md)

## Scope

This capability addresses a limit observed on the O2C/EDI review dossier:
the presence of information in a document is not evidence of architecture quality.
IAF now distinguishes **the source medium**, **the contextualized claim**,
**the control questions** and **the architect's decision**.

It does not spontaneously analyze the semantics of documents. Facts and their scope
are structured by the review author, in a closed JSON contract. Text present
on a slide is not enough to demonstrate the accuracy of the associated claim.
Visuals, tables where the relation between label and answer depends on the layout,
and screenshots are not declared automatically verified.

## Reproducible commands

On a confidential General Design, **do not send the documents or the outputs
to GitHub without authorization**. From the IAF Studio v1.7 folder:

```bash
# Local text index to write the claims and record the exact quotations
python -m iaf evidence-index --source /chemin/GeneralDesign.pptx \
  --classification restricted --output /chemin/prive/index.json

# Evaluation of the fingerprint, quotations, inconsistencies and required evidence
python -m iaf evidence-review --source /chemin/GeneralDesign.pptx \
  --file /chemin/prive/assessment.json --output /chemin/prive/review-v1
```

Or on the fully synthetic example included in the sources:

```bash
python -m iaf evidence-review --source examples/evidence/synthetic-orders.pptx \
  --file examples/evidence/synthetic-assessment.json --output ../resultat-synthetique
```

The output contains `result.json`, `REVIEW.md`, `ADR-DRAFT.md`. **No original
PowerPoint is copied** into the output. The exit code is 0 for technically
successful processing, even if the review is `REVISION_REQUIRED`; use the `status`
of the JSON to know the documentary state. No technical outcome records
an approval.

## Input contract and interpretation

The formal schema is `iaf/schemas/architecture-assessment.schema.json`.

- `source_sha256`: SHA-256 fingerprint of the PPTX. A modified source is refused.
- `claims`: each claim has a business object (`subject`), a property
  (`attribute`), an exact scope (`phase`, `flow`, `boundary`, `country`),
  a declared value and one or more quotations (`slide`, `quote`).
- `evidence.kind = text`: IAF only checks that the quotation is present
  in the text of the PowerPoint shapes of the indicated slide.
- `evidence.kind = visual`: IAF keeps the slide reference, but classifies the
  evidence as `VISUAL_REVIEW_REQUIRED`; no OCR equivalence is implied.
- `controls`: define the question, the owner, the priority, the required facts
  and the documentary references. Every reference includes its authors,
  a locator, a version, a consultation date or `null` if not reviewed,
  the IAF interpretation and the reuse limits. An external conceptual source
  is **not** an enterprise policy applicable as of right.
- `reconciliations`: explicitly reconcile claims from several
  slides, even with different scopes. The engine does not assume they are identical.

`QUOTE_PRESENT` attests textual presence, not the logical link between the
quotation and the value of the claim. `SAME_SCOPE_CLAIM_DIVERGENCE` detects
two **structured declarations** of different values for the same scope
key, not a definitively established business contradiction.
`SCOPE_RECONCILIATION_REQUIRED` avoids wrongly qualifying as contradictory
two transports concerning distinct segments.

Since 1.19.1, each claim also carries `value_check`: `VALUE_IN_QUOTE`
(the declared value, normalized, is a substring of the quotation),
`VALUE_NOT_IN_QUOTE` or `NOT_CHECKED` (no textual quotation). The result
groups under `quality_signals` the identifiers concerned and the
`near_duplicate_keys` (fact keys that differ only by case, `_`/`-`
or spaces, and therefore escape divergence detection on the exact
key). A value absent from its quotation is not necessarily wrong
(rewording, unit, visual); it must be checked against the slide.

Since 1.21 (T-C03), `VALUE_NOT_IN_QUOTE` **blocks** a fact required by a
control: the fact moves to the `VALUE_NOT_IN_QUOTE` status and the control to
`VALUE_CONFIRMATION_REQUIRED`, which makes the review `REVISION_REQUIRED` for a
P0 or P1 control. The reviewer lifts the block by adding to the claim
`value_confirmation: {"by": "<named reviewer>", "rationale": "<why the slide does carry the
value>"}`. The confirmation is a declaration,
not authenticated; it is listed under `quality_signals.value_confirmed_by_reviewer`
and in the « Valeur absente de la citation » (value absent from the quotation) section of the report. On a
claim that no control requires, and for near-duplicates, the signal
remains informative (`assurance: VALUE_NOT_IN_QUOTE_BLOCKS_REQUIRED_FACTS_UNLESS_CONFIRMED;
NEAR_DUPLICATES_SIGNAL_ONLY`, « Signaux pour le relecteur » (signals for the reviewer) section).

A control results in:

- `EVIDENCE_PRESENT_REVIEW_REQUIRED`: the expected statements are sourced,
  but the architect must still assess whether the mechanism meets the need.
- `EVIDENCE_GAP`: at least one expected fact is not documented in the review.
- `SOURCE_UNVERIFIED`: quotation not found or dependent on a visual reading.
- `CONFLICTING_DECLARATIONS`: incompatible values declared on the same key.
- `VALUE_CONFIRMATION_REQUIRED`: a required fact is quoted, but the quotation does not
  contain the declared value and no reviewer has confirmed it (1.21).

The `REVISION_REQUIRED` result means that priority gaps in
**documentary quality** remain; it does not automatically reject the topology.

## Qualification criteria for this increment

1. Local import of the PPTX, text reading, verified fingerprint and quotation per slide.
2. Explicit failure if the document is modified, the JSON is non-conformant or the output already exists.
3. Contradiction on an identical scope ≠ difference between integration segments.
4. Missing evidence ≠ invalid architecture; quotation present ≠ conformant control.
5. No implicit policy, explicit URL reference, an owner for each question.
6. No architect decision inferred or saved by the automatic review.

Tests: `python -m unittest tests.test_architecture_assessment -v`; the
synthetic case includes negative variations and cross-checks between slides.

## Next steps

1. Structured extraction of **tables** with row/column association and fine-grained
   provenance; controlled retrieval of texts in embedded diagrams.
2. Suggestions of facts and scopes by an **optional** AI model, each
   accompanied by a quotation and a human validation before control.
3. Catalog of versioned architecture rules with applicability by context,
   authority and source, without assuming a company's policies.
4. Link between the evidence review and `design`, the alternatives engine, the ADRs
   and decisions that can be re-evaluated when documents change.
5. Expert evaluation corpus: independent anonymized dossiers, judgment by
   several architects, measurement of useful detections, omissions and false positives.

Sensitive data is not part of the public fixtures. The example
`synthetic-orders.pptx` is fictional and contains no text from the enterprise case.
