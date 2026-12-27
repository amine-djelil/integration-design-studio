# Contracts between modules

[Version française](contracts.fr.md) · [Documentation index](README.md)

Extension 0.5.0: integration-behavior/0.1, behavior-answers/0.1 and
behavior-trace/0.1 are distinct support contracts. The proposal and the design
document move to 0.3 with the nullable behavior, frozen in the dossier sources.
The canonical objects remain at 1.0. See ADR-011 for compatibility and scope.

Extension 0.3.0: design-options/0.1, design-justifications/0.1 and
review-resolutions/0.1; design-document and design-proposal move to 0.2.
The detailed controls now integrate the existing AnalysisResult, ValidationReport,
ArbitrationRequest and Run. The older canonical 1.0 envelopes remain
unchanged. See unified-design-review.md for the compatibility contract.

Since version 0.2.0, the experimental design path adds the support contracts
design-brief/0.1, design-profile/0.1 and source-evidence/0.1. They do not modify
the five canonical objects or the 1.0 envelopes below. The detail is
kept as a structured SourceSnapshot. See design-workflow.md and ADR-007.

## Artifact convention

The five canonical objects are IntegrationRequirement, IntegrationFlow,
ArchitectureContext, AnalysisResult and ArchitectureDecision. The other types
are communication or retention supports, not additional business
objects. Each type has its schema `iaf/schemas/<Type>.schema.json`.

`iaf/schemas/` is generated, not hand-edited: it is exactly the output of
`python -m iaf schemas --output iaf/schemas` (49 schemas: the canonical types plus the
design, review, governance, knowledge and corpus contracts, in canonical JSON).
`tools/check.py` (run in CI) and `tests/test_published_schemas.py` fail when a schema is
generated but not published, published but not generated, or differs byte for byte.

Envelope: schema_version (exactly 1.0), kind, id, revision (positive integer),
created_at (recording timestamp), links, content. References carry
kind, id, revision, sha256 of the complete object as canonical UTF-8 JSON.
A revision is a snapshot of the object, not a per-field version.
Identifiers are limited to 96 safe ASCII characters. No free-form path.

## Bindings

| Operation | Input | Output | Refusal |
|---|---|---|---|
| Import catalogs | catalog/1.0 and UTF-8 texts | SourceSnapshot and RuleSet | missing source, inconsistent owner, rule conflict, outgoing path |
| Assemble dossier | exact references to need/flow/context/sources | IntegrationDossier | wrong type, missing reference or invalid fingerprint |
| Analyze | IntegrationDossier, RuleSet[], optional Provider | AnalysisResult | out-of-contract contribution or foreign quotation |
| Validate | AnalysisResult | ValidationReport | invalid schema/version/link, recomputed control differs |
| Orchestrate | dossier, rules, optional Provider | Run and ArbitrationRequest[] | critical dependency or invalid contract |
| Arbitrate | verified Run, authorized OS account, rationale | ArchitectureDecision | incompatible mode, forbidden exception, missing authority |
| Replay | Run and dependency closure | deterministic comparison | different executor fingerprint, altered results |
| Export/import | roots and self-contained closure | bundle/1.0 | checksum, revision conflict, missing link, inaccessible additional content |
| Analyze impact | decisions, dependencies, current heads | list of signals | invalid artifact integrity |

Dossier, result and arbitration request remain three physically distinct contracts.
An analysis can produce zero arbitration requests: the absence of a request is
not the absence of a mandatory contract. Schema validation precedes their use.

## Results and modes

PASS: deterministic predicate satisfied on the declarations. FAIL: predicate not
satisfied. NOT_APPLICABLE: applicability condition explicitly false.
NOT_EVALUATED: missing context, human operation expected or assistance absent.
ADVISORY: assistant proposal received; it replaces no control.

Blocked: at least one non-waivable mandatory failure, or a contract/integrity error.
Partial: mandatory obligation not evaluated, mandatory opinion to arbitrate, or waivable failure.
Continue: no unresolved obligation. An absent optional assistance
does not prevent Continue. Continue is never an architecture decision. A decision can explicitly resolve
the human-method arbitrations of a Partial result, without modifying that result or creating
an exception. Deterministic failures cannot be resolved this way.

Contract errors fail without publishing a usable Run. Functional
failures produce a Blocked or Partial Run, in order to keep the findings.
Controls and write errors are not left to the discretion of an assistant.

## Rules

Extension 0.4: rule-bundle/1.1 adds the contains condition for membership of
a list. rule-bundle/1.0 keeps the previous equality contract. intake/0.1,
guided-answers/0.1, governed-catalog/0.1 and governed-snapshot/0.1 are separate support
contracts; see ADR-010. The canonical envelope remains 1.0; the RuleSet
content explicitly accepts both versions of rule-bundle.

Catalogs contain closed declarative rules. `applies` conditions:
conjunction of equalities on JSON paths. An absent value gives UNKNOWN; a
false condition is enough to make the rule not applicable. Predicates: present,
nonempty, equals, in, min_count (lists and objects only: a string gives NOT_EVALUATED). No eval, SQL, Python import or external script.

`mandatory` controls passing; `severity` controls presentation. A failing optional
rule does not become an implicit obligation. `waivable` allows
an explicit architect exception, not an automatic repair of the result.
Rule identifiers must be unambiguous across the dossier; no
silent generic/technology/organization precedence.

## Compatibility and replay

This version accepts only schema_version 1.0. Another version is refused,
not implicitly converted. Content changes create revisions.
An incompatible schema change requires a future explicit migration.
Unknown fields are refused. The embedded validator supports only the
keywords used by the published schemas; it is not a general JSON Schema validator.

Replay compares the functional content and the fingerprint of the Python sources and of the
schemas, without producing new timestamps or decisions. Snapshots must
be present and intact. Archived AI outputs are reread, not regenerated.
A quoted source can be wrong; the system establishes its declared provenance, not its truth.

## Import and assurance

The bundle contains the selected sources in plain text. The CLI export requires an explicit
option for internal/restricted snapshots. No export is a public share.
Imported decisions keep the identifier of the originating instance. They are
not deemed approved by the roles of the new workstation. A ratification creates a
new decision linked to the old one. A fingerprint is not a signature.

## Pattern catalog (support, v1.3)

`pattern-library/0.1` and `pattern-definition/0.1` are validated by `iaf.patterns`.
They link each rule to its sources and separate documentary reference from bounded model.
`pattern-lab-report/0.1` and `pattern-lab-composition/0.1` document the synthetic
results of the lab; they replace no canonical contract and no human arbitration.
Derived policies remain draft and opt-in. See [the catalog](pattern-catalog.md).

## EIP composition (support, v1.4)

`pattern-composition/0.1` describes a synthetic linear chain.
`composition-design-check/0.1` attests the structural control;
`composition-witness-result/0.1` records the traces and fingerprints of an example.
These results are not arbitrations and are not yet attached to the canonical dossier.
See [the precise scope](pattern-composition.md).

## Interface inventory (support, ADR-038)

`interface-inventory/0.1` lists the interfaces read from the tables of a PowerPoint deck, with what the user
confirmed (tables, header rows, column roles, reference system, required fields, announced number), the findings
and the checks not evaluated. It is bound to the SHA-256 of the source. Its findings are observations to confirm:
they create no fact, change no verdict and are not attached to a dossier.
See [ADR-038](decisions/ADR-038.md).

## Pre-analysis (support, ADR-039)

`preanalysis-confirmation/0.1` is what the user confirms for one deck: the reading of the tables (the confirmation of
`interface-inventory/0.1`), the request ID, the quotations of the functional need and the open points. `read` repeats what
IAF showed; it is never trusted when the document is written. `TO_CONFIRM` files give no document.
`preanalysis-settings/0.1` gives the severity of each type of remark. The document itself (Markdown, HTML) is a draft, not a
contract. See [ADR-039](decisions/ADR-039.md).

## Interface rules (support, ADR-040)

`interface-rules/0.1` holds the declarative rules of an organization, applied to the interfaces of a deck by the pre-analysis.
It is not the organization policy pack, which evaluates a design decision. See [how to write one](interface-rules.md) and
[ADR-040](decisions/ADR-040.md).

## Pilot composition (v1.5)

The optional `composition` extension of `pilot-input/1.0` binds design, witness and
expected_output to the frozen input. The engine recomputes the comparison with the oracle;
a gap is a mandatory, non-waivable finding. The synthetic classification
is required. The canonical contracts remain unchanged. See studio-composition.md.

## Git-native review (support v1.6)

`iaf-git-review/0.1` is a manifest to orchestrate the CI path; it does not
modify the five canonical objects. It contains a dossier identity,
a `synthetic` classification, the relative paths to the need, the profile,
the archived contracts and the sourced patterns, with optional design inputs.
The referenced contracts are matched by canonical SHA-256 against the fingerprints of the
need. The `iaf-git-review-result/0.1` result, then the aggregated report
`iaf-git-review-summary/0.1`, carry `BLOCKED` or `REVIEW_REQUIRED`.
`REVIEW_REQUIRED` must never become `APPROVED` simply by passing CI.
The ADR draft is not an `ArchitectureDecision`. See `git-native-ci.md`.
