# IAF v1.17 — Checking declared technical warrants

[Version française](technical-warrants.fr.md) · [Documentation index](README.md)

## Why

A favorable judgment can be inconsistent with a **project requirement** even when there is no organization policy. The `architecture-technical-warrants/0.1` control compares an expected value and a property of the candidate architecture **explicitly encoded by a human** and linked to the decision and to an existing requirement.

This control produces neither an executable architecture nor an autonomous semantic judgment. It makes no LLM call and infers no new value from free text.

## Model and guarantees

Each control declares: an existing option and criterion, a requirement identifier linked to the criterion, attribute, unit, operator, expected value, scope `{system, flow, environment}`, observed or unknown value, optional identifiers of already authorized quotations, owner and rationale.

- **Equal scopes**: compare the declared value without implicit unit conversion.
- **Different scopes**: `DIFFERENT_SCOPE_NOT_COMPARED`, never an invented gap.
- **Unknown value**: `UNRESOLVED_DESIGN_FACT`; do not convert it to `false`.
- **Incompatible values**: `DECLARED_REQUIREMENT_TENSION`. If the rating was favorable, add `FAVORABLE_WITH_DECLARED_TECHNICAL_TENSION`.
- **Compatible values**: `NO_DECLARED_TENSION`, **not** `COMPLIANT`.
- **Evidence**: every quotation is checked as linked to the option and the criterion; a quotation being present proves neither the interpretation nor the actual measurement. No quotation: `DECLARED_ONLY_OR_EVIDENCE_UNVERIFIED`.
- **Integrity and security**: the control references the exact fingerprints of the decision request and of the source review; strict inputs, capped sizes and mandatory classification. Internal/restricted dossiers are not written under Git.

The v1.17 units are labels, booleans or non-negative integers (`count`, `ms`, `seconds`, `messages_per_second`). No automatic conversion and no assumption about their business equivalence.

## CLI

Synthetic example:

```bash
python -m iaf evaluate-decision \
  --source examples/architecture_benchmark/cases/event-fanout/source.pptx \
  --assessment examples/architecture_benchmark/cases/event-fanout/assessment.json \
  --file examples/technical_warrants/cases/event-fanout/decision.json \
  --technical-warrants examples/technical_warrants/cases/event-fanout/warrants.json \
  --output /tmp/iaf-tech-review
```

Produces `TECHNICAL-WARRANTS.md` and a `technical_warrants` section in `result.json` and `DECISION-REVIEW.md`. If `--design-details` is provided, the HLD/DD/coverage matrix also restate the declared warrants and their gaps for the candidate option.

```bash
python -m iaf benchmark-technical \
  --corpus examples/technical_warrants/manifest.json \
  --benchmark examples/architecture_benchmark/manifest.json \
  --output /tmp/iaf-tech-benchmark
```

The corpus is **maintainer-authored** and frozen by fingerprint: 6 deliberately inconsistent favorable ratings and 6 compatible controls covering SAP, pub/sub, ESB→iPaaS, transcoding, AI agent and EDI. None of these figures is an architectural accuracy rate.

## Collecting external opinions

The benchmark exports `EXPERT-REVIEW-TEMPLATE.json`, **blank**. Reviewers must first receive the needs, candidate models, sources and constraints, without seeing the benchmark, its annotations or the IAF reports (the v1.15 blind kit can be used).

Each judgment links `{case_id, check_id, reviewer_id, reviewed_on, judgment, rationale}` to the corpus version (`corpus_sha256`). Two concordant, determinate opinions allow **only a comparison with self-declared consensus**; disagreements, absences or indeterminate states are reported separately. The engine cannot authenticate the identities or the independence of the reviewers.

When real opinions are available, provide the file in an authorized private directory:

```bash
python -m iaf benchmark-technical \
  --corpus examples/technical_warrants/manifest.json \
  --benchmark examples/architecture_benchmark/manifest.json \
  --reviews /chemin-prive/avis-experts.json \
  --output /chemin-prive/iaf-comparaison
```

The `EXPERT-COMPARISON.md` report counts agreements, disagreements, insufficiently reviewed points and the comparison matrix **only if real opinions are provided**. An organization protocol must authenticate the people and guarantee their independence. **No external opinion is provided with v1.17.**

## Reuse limits

- A project requirement encoded with an invented threshold remains an assumption; the link to a `requirement_id` does not authenticate the threshold value.
- A declared design measurement is neither a performance measurement nor proof that an integration works.
- An absence of conflict is not a positive validation of the architecture.
- The relevance of operators and attributes remains the responsibility of the architects.
- Do not confuse testing the comparison rule with an independent evaluation of the design reasoning.
