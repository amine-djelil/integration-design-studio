# IAF review engine capabilities and assurance boundaries

[Documentation index](README.md) · [Project overview](../README.md)

This guide summarizes the **current operational purpose** of the review engines. It is not a complete transcription of historic research and qualification records; those remain in the original documents linked at the bottom.

## Evidence and source validation

- PPTX byte-integrity and slide-text quotation checks; structured claims with exact scope.
- Reconciliation of declared contradictions without treating different flow segments as automatically inconsistent.
- Evidence gaps and visual-only assertions remain unresolved.
- A documented quote or published guideline does **not** prove technical adequacy.

English guide: [Evidence review](architecture-evidence-review.md).

## Interface tables of a PowerPoint deck

- Tables are read cell by cell; the user confirms the reading before any check. Findings are observations to confirm and change no verdict.
- The pre-analysis writes a draft from the confirmed tables: every value cites its slide or comes from the confirmation. It proposes no verdict.
- A rule of the organization that cannot be evaluated is reported as such, never as respected.

Guides: [Review workbench](review-workbench.md), [Interface rules](interface-rules.md), [Measure](measure-preanalysis.md).

## Candidate comparison and design quality

- Requirements and candidate alternatives are linked through common criteria, controls and claims.
- Stress-review hypotheses can re-evaluate **all affected candidates**, rather than only the preferred candidate.
- Declared criterion dependencies propagate direct and indirect **review impact**, not fabricated certainty or numeric scores.
- Technical-warrant checks compare explicit project constraints to explicit candidate properties. A compatible declared value is not a measured result.
- Qualitative ratings remain authored and require expert examination; the semantic-challenge module can flag some contradictions with explicitly linked constraints.

English guides: [Decision evaluation](architecture-decision-evaluation.md), [Technical warrants](technical-warrants.md), [HLD/DD](architecture-design-dossiers.md). Detailed guides: [Stress review](architecture-stress-review.md), [Criterion dependencies](criterion-dependency-review.md), [Semantic challenges](semantic-rating-challenges.md).

## Rule applicability and organizational authority

- General architecture guidance is distinct from enterprise policy and project constraints.
- Rule applicability has `APPLICABLE`, `NOT_APPLICABLE` and `UNDETERMINED` outcomes.
- Organization pack rules carry scope, lifecycle, owner, classification, source snapshots and declared adoption state.
- Missing source authority or a declared exception does not imply a valid approval.
- An applicable mandatory conflict must remain visible for human review.

English guide: [Organization governance](organization-governance.md). Additional guide: [Rule qualification](contextual-rule-qualification.md).

## EIP, microservices, API and agentic design knowledge

The pattern catalogue contains sourced integration patterns and bounded demonstration models. The built-in EIP composition witness supports a small **linear synthetic subset**; references to microservices and agentic patterns are not proof of general engine/runtime support. IAF is a design and review framework, **not** a target integration execution runtime.

Original reference documents: [Pattern catalogue](pattern-catalog.md), [Composition](pattern-composition.md), [Pattern sources](pattern-sources.md) and [Verification](pattern-verification.md).

## Synthetic qualification and independent evaluation

The packaged benchmark covers six synthetic domains: synchronous SAP API, event fan-out, ESB→iPaaS migration, transcodification governance, agentic authority and B2B EDI. Earlier campaigns report expectation matches on tests written for the benchmark. This must not be presented as **independent expert agreement**.

A blind expert-review kit and schemas exist so real independent architects may review cases without being shown the maintainer's expected answers. As of this release, the repository does **not** claim a collected independent validation corpus.

Original English campaign: [Architecture validation campaign](architecture-validation-campaign.md). Qualification background: [Qualification protocol](qualification.md), [Expert review protocol](expert-review-protocol.md).

## Generated outputs and their status

A workbench review can produce `result.json`, `REVIEW.md`, `DECISION-REVIEW.md`, organization-policy findings, stress/technical reports, `HLD-DRAFT.md`, `DETAILED-DESIGN-DRAFT.md`, `DESIGN-COVERAGE.md` and `ADR-DRAFT.md` as applicable to the supplied inputs. **Draft** means the architect must review and approve a design separately.

A successful process exit or regression-test suite proves that the implemented code ran as expected on tested cases, **not** that the proposed architecture meets all business, technical and organizational requirements.
