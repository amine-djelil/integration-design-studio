[Version française](criterion-dependency-review.fr.md)

# Interdependent criteria — v1.11

The relationship `prerequisite_id → dependent_id` is **declared by an architect**, not inferred by AI. If an explicit scenario re-evaluates the first criterion, IAF marks the direct and transitive dependent criteria as **REASSESSMENT_REQUIRED_NOT_EVALUATED**. No rating, compliance or evidence is propagated; no ranking of options is performed.

The `criterion-dependencies/0.1` contract contains `decision_request_sha256`, `classification`, `edges` with `prerequisite_id`, `dependent_id`, `reason`, `owner`. The following are refused: stale SHA, mismatched classification, duplicates, loop, cycle, unknown references, more than 120 dependencies. The review must remain attached to the versioned inputs.

Standalone example:

```bash
python -m iaf evaluate-decision \
  --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --stress examples/stress/synthetic-order-stress.json \
  --dependencies examples/decision/synthetic-order-dependencies.json \
  --output /tmp/iaf-v111-review
```

Deliverables: `result.json`, `DECISION-REVIEW.md`, `STRESS-REVIEW.md`, `DEPENDENCY-REVIEW.md`, `ARCHITECTURE-DESIGN-ANNEX.md` and `ADR-DRAFT.md`.

The design annex links requirements, criteria, control references, gaps and verification plans. **It is not an approved HLD or Detailed Design nor a technical configuration generator.** Assumptions and owners are declared, not authenticated.

Detection of undeclared dependencies, autonomous semantic analysis, quantified impact, independent expert opinion and detailed design sections remain outside this scope. Confidential data must not be copied into the examples or the CI.
