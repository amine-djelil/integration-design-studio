# IAF v1.14 — Organization Policy & Decision Review

[Version française](organization-governance.fr.md) · [Documentation index](README.md)

**Purpose.** Review every proposed integration architecture against the **applicable rules, standards, mandatory constraints, approved ADRs and declared exceptions of a particular organization**. This supplements (never replaces) technical and project-level evaluation. It neither executes integration flows nor approves architecture.

## Contracts and boundaries

- `organization-policy-pack/0.1`: versioned organization ID, classification, owner, referenced source snapshots and the catalogue of rules (`policy`, `standard`, `constraint`, `adr`) and exceptions. A rule has an immutable ID/version, scope predicates, technical expectation, effective period, lifecycle, severity, owner and approval record *declared by the source*.
- `organization-design-context/0.1`: explicit organization ID, date of review, SHA-256 of the **exact** decision request, contextual facts and the design facts of **every alternative**. The organization ID is reserved, cannot be injected from a project fact and must match the pack.
- Source references can include a `snapshot_path` relative to the policy pack folder (or `--org-source-root`). Files are read locally and compared by SHA-256. `SHA256_MATCH_ONLY` proves byte integrity, **not** genuine authority, adoption or correctness of source interpretation. A source without a local snapshot remains `SNAPSHOT_NOT_VERIFIED`.
- Context facts and each architecture alternative are version-pinned and must be explicitly authored. Only document facts with exact attribute, value **and scope** can inherit citation presence. A quotation remains an unverified interpretation.
- **No external service** is called for governance. A pack belongs to its own organization, separate from the generic engine and from LLM configuration. Never commit real internal policies or projects to public fixture directories.

## Evaluation, not an automatic decision

Each rule is checked independently for **lifecycle** (`PROPOSED`, `SUPERSEDED`, `ACTIVE_DECLARED`, `EXPIRED`, etc.), **applicability** (`APPLICABLE`, `NOT_APPLICABLE`, `UNDETERMINED`) and **stated design alignment**. Unknown scope is not treated as non-applicability. Non-applicable, expired and proposed rules do not become active obligations.

Mandatory mismatches result in `POTENTIAL_VIOLATION_REVIEW_REQUIRED` instead of definitive compliance labels. Missing facts cause `NOT_EVALUATED`; a declared match produces `DECLARED_ALIGNMENT_NOT_APPROVAL`. Conflicting simultaneously applicable mandatory rules are referred to their owners; the engine does not silently choose a precedence order. A declared exception is displayed but **never automatically waives** a violation. No positive result is an approval; IAF does not authenticate the listed decision authority.

**Exception review (v1.21, T-C09).** `exception_review` lists every declared exception for every option it targets, with `lifecycle`, `applicability`, `effective_until`, `days_remaining`, `expires_within_30_days` and a `coverage` status:

- `COVERS_DECLARED_GAP`: in force and applicable to a mandatory gap (potential violation, not evaluated or scope undetermined). The gap is still counted in `mandatory_attention`.
- `NO_GAP_TO_COVER`: in force and applicable, but the option has no gap on that rule. It is probably obsolete or mis-targeted.
- `NOT_IN_FORCE`: not yet effective, expired or still proposed.
- `OUT_OF_SCOPE` or `SCOPE_UNDETERMINED`: its `applies_when` predicates do not match, or cannot be evaluated.

Each matrix row also carries `exception_coverage` (`GAP_COVERED_BY_DECLARED_EXCEPTION` or `NONE`). The summary adds four counts: `gaps_with_declared_exception`, `exceptions_expiring_within_30_days`, `exceptions_without_gap` and `exceptions_not_in_force`. `ORGANIZATION-GOVERNANCE.md` has a « Dérogations déclarées » section. An expiry warning applies only to exceptions that cover a gap.

## Run the fully synthetic example

```bash
python -m iaf evaluate-decision \
  --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --org-pack examples/organization/synthetic-organization-pack.json \
  --org-context examples/organization/synthetic-organization-context.json \
  --design-details examples/decision/synthetic-order-design-details.json \
  --output /tmp/iaf-org-review
```

Read `ORGANIZATION-GOVERNANCE.md`, `DECISION-REVIEW.md`, `HLD-DRAFT.md`, `DETAILED-DESIGN-DRAFT.md` and `DESIGN-COVERAGE.md`. `result.json` includes the same source- and decision-pinned evaluation. `python -m iaf schemas --output /tmp/iaf-schemas` exports both JSON contracts. Repeating the same inputs and review date produces the same output.

**The sample is entirely fictional.** A real organization must provide its *own* authoritative policies and decisions, owners, approval records and local snapshots. Applicability and facts still require expert qualification; approvals remain external human acts. When no organizational pack is supplied, HLD/DD explicitly say `NOT_EVALUATED`, rather than implying compliance.

## How this reaches the LLM

In v1.14, `llm-prepare --result ...` includes bounded organization-policy findings in the **advisory** prompt, when present. The prompt is fingerprinted. It neither grants authority to the model nor permits it to waive constraints. Live model APIs remain opt-in and synthetic-only. Human/organizational policies and restricted documents must not be sent to an external model without a separately authorized private gateway and data controls.

## Deliberate limitations

- The pack is authored/loaded locally. It does **not** authenticate organizational SSO, certificates, reviewers or signatures; approval records are declarations.
- The engine compares explicit scalar properties and scope predicates; it does not derive implied technical properties from diagrams or prove whole-architecture correctness.
- The completeness of the rule catalogue, semantic quality of ADRs, authorization of exceptions and correctness of owners must be verified by the organization.
- No invented platform-specific or organization-specific policy is embedded in the framework; no execution on an iPaaS is required for this architectural review.
