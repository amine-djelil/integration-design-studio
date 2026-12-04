[Version française](contextual-rule-qualification.fr.md)

# IAF v1.9 — Contextual qualification of architecture rules

## Objective

Determine **whether an architecture question is relevant in the declared context**, without confusing "applicable", "compliant" and "approved". The engine does not choose a pattern and does not fabricate enterprise rules from public recommendations. Inputs are independent of the cloud, the iPaaS and the LLM.

Two versioned contracts are added: `contextual-rulebook/0.1` and `contextual-design-context/0.1`. The sources of each rule include an HTTPS URL, the author, the version, the consultation date, the locator, an interpretation and its limits. The presence of this metadata does **not** guarantee that the source is still up to date or that it has been validated by the organization.

A rule has an `authority` (`external_guidance`, `organization_policy`, `platform_profile`) and a **declarative** `governance_status`. It is forbidden to turn external guidance into internal policy simply by changing its status. A `declared_adopted` policy remains to be authenticated: the engine does not manage the authorization of approvers.

Applicability is computed through an explicit `all` / `any` expression of bounded comparisons `eq`, `in`, `gte`, `lte`. The semantics are ternary: `APPLICABLE`, `NOT_APPLICABLE`, `UNDETERMINED`. A missing condition **never** counts as `False`, even if another false condition may suffice to conclude `NOT_APPLICABLE`.

Context facts are attached to an alternative and to the SHA-256 of the decision dossier. They carry a `basis` (`assumption`, `human_declaration`, `document_claim`) and an author. A fact taken from the document must point to a claim **with the same property, value and exact scope**; its quotation is re-verified against the PowerPoint by the v1.8 engine. A quotation being present does not amount to semantic confirmation.

## Synthetic example: ERP orders

```bash
python -m iaf evaluate-decision \
  --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --rulebook examples/contextual/synthetic-rulebook.json \
  --context examples/contextual/synthetic-order-context.json \
  --output ../v19-architecture-review
```

Results: `result.json`, `DECISION-REVIEW.md`, `CONTEXTUAL-RULES.md`, `ADR-DRAFT.md`. The candidate remains proposed by a human. The `REVISION_REQUIRED` status means that documentary elements or qualifications are missing; **it is not an automatic rejection of the architecture**.

## Important limits

- No autonomous extraction of the business meaning of diagrams, nor proof of platform compliance.
- Facts remain assertions written by an author; a quotation only validates their literal presence.
- The Microsoft, OWASP, NIST and EIP guides are **public sources of questions and patterns**, not enterprise policies.
- No validity score or automatic ranking, no generation of target flows. The architecture owner decides the arbitrations.
- `internal` / `restricted` inputs are excluded from the Git checkout like the previous reviews. The CI examples are entirely fictitious.

See `docs/expert-review-protocol.md` for the qualification corpus.
