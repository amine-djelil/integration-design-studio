# Overall design of the reference tool

[Version française](architecture.fr.md) · [Documentation index](README.md)

Core design version 0.1 — 31 October 2026.

Extension 1.19 (9 November 2026): response to the independent audit of v1.18. The code consists of **two
subsystems**: (A) the canonical core (`model`, `store`, `engine`, `service`, `design`, `intake`,
`behavior`, `policy`, `pilot`, `patterns`, `composition`, `calm`, Studio `/`) and (B) the review chain
(`architecture_assessment` → `decision_evaluation` → rules, governance, warrants, HLD/DD → `review_workbench`,
Studio `/review`). v1.19 adds to (B) a **knowledge layer** (`knowledge`, `facets`, `styles`),
**upstream LLM assistance** (`llm_assist`), **board outputs** (`review_outputs`: MADR, CALM) and
**external measurement** (`expert_metrics`). The A↔B bridge (recording a review as a store `ArchitectureDecision`,
replay and impact) remains to be done; `calm` (A) and `review_outputs.calm_projection` (B) are two distinct CALM
projections of two distinct models. The uniform federated envelope of the General Design is not adopted
(ADR-001, ADR-031). The five pillars are reduced to two in the positioning: *Knowledge* and
*Governance & Trust*; mapping, transport and orchestration are internal capabilities, not delivered layers.
Application extension 1.0.0: `web` exposes the local interface; `pilot` orchestrates
projects and generations; `payloads` checks the subset of contracts and
mappings. Application controls are recomputed by `engine`, including outside the
interface. See [studio-design.md](studio-design.md) and ADR-012.

Extension 0.5.0: behavior describes two bounded behavior graphs and checks
their declarations; intake generates them without implicit values and design_review
injects the mandatory controls. The traces are purely illustrative.
See behavior-workflow.md and ADR-011.

Extension 0.4.0: intake collects the need and builds the candidate steps of
two patterns; policy consumes explicit governance catalogs, independent
of the target profiles. engine injects their controls into every review of the dossier.
service checks the current dates before a new analysis or approval, while
replay keeps the historical evaluation. See ADR-010 and guided-workflow.md.

Extension 1.23 (ADR-033): **a single architecture dossier, two entry points**. *Design* starts from a need (`pilot`), *Review* starts from a document (`review_workbench`). Both are listed together by `dossiers.index`. A pinned bridge links design to review and review to design; it is re-verified at creation, and its provenance is recorded outside the inputs. Storage remains separate until step 3, which is proposed.

Extension 1.19.2 (ADR-032): equivalence replay. A dossier produced by an earlier
executor remains readable; it is recomputed under its recorded fingerprint and classified
`IDENTICAL`, `IDENTICAL_UNDER_CURRENT_ENGINE` or `CHANGED_UNDER_CURRENT_ENGINE`. Only the
last state forbids a new decision before `Pilot.rerun`. Strict replay remains the
default of `service.replay`, `design.verify_document`, the CLI and CI.

Extension 0.3.0: design_review provides mandatory findings to engine.evaluate,
recomputed from the snapshots; service coordinates the Run and the arbitrations.
The option and mechanism supports are frozen in the dossier. review_forms
prepares questions without approving. See unified-design-review.md and ADR-008/009.

Extension 0.2.0: design_contracts and design propose a design derived from a
need independent of sources, targets and organizations. design_adapters optionally
translates an export into neutral observations; it is not imported by the
core. See design-workflow.md and ADR-007 for the experimental scope and its limits.

Extension 1.1: `calm` projects the design to the CALM 1.2 schema; decisions
and the authority control remain in the IAF dossier. Schema validation is
an optional development tool. See ADR-013 and calm-assessment.md.

Extension 1.2: the `evaluation/lab` lab and the source command `tools/qualify.py`
perform acceptance testing on synthetic HTTP/SQLite fixtures and independent
oracles. They remain separate from the runtime. See ADR-014 and qualification.md.

## Reference and scope

This implementation delivers the design and review scope consolidated in
`Dossier_reprise_framework_2026-10-30.docx` (sections 3, 5 to 11). The full original
text of the General Design is not available: this repository does not claim to reproduce it.
New implementation decisions are identified in `decisions/`.
The tool prepares and governs dossiers; the platforms execute the business flows.

## Modules and responsibilities

| Module | Inputs | Outputs | Responsibility |
|---|---|---|---|
| Core `model` | Objects and references | Contracts, fingerprints | Five canonical objects and distinct support types |
| Storage `store` | Validated artifacts | Immutable revisions | Atomic write under lock, integrity, dependency graph |
| Knowledge `catalog` | Explicit local catalogs | Frozen sources and rules | Federation by import of sourced snapshots, without executing external code |
| Rules `engine` | Context and rules | Applicable selection | Closed declarative predicates, explicit handling of unknowns |
| Processing `engine` | Dossier and sources | AnalysisResult | Significant findings, quoted sources and rules |
| Validation `engine` | Dossier, rules, analysis | ValidationReport | Contracts, references and recomputed deterministic controls |
| AI `providers` | Contribution contract | Advisory findings | Absent by default, import of explicit outputs via a replaceable interface |
| Orchestration `service` | References and options | Run | Coordinates without approving; Continue, Partial or Blocked |
| Governance `service` | Result and arbitrations | ArchitectureDecision | Explicit decision, authorized local role, rationale and history |
| Presentation `cli`, `report` | Commands, Run | JSON and Markdown | CLI, reports and exit codes usable in CI |

Deployment: a local modular Python application, not microservices.

## Binding contracts

The three families of exchange are separate:
1. `IntegrationDossier` links Requirement, Flow, Context and source snapshots.
2. `AnalysisResult` carries the findings and their references to rules and evidence.
3. `ArbitrationRequest` carries a question, options and the expected role. It is not a decision.

`ValidationReport` and `Run` are support artifacts, not new canonical business
objects. No module receives a uniform envelope that would replace
these distinct contracts. Each binding is described in `contracts.md`.

## Mapping to the pillars

Knowledge Layer (v1.19): ingested and sourced sources (`knowledge-source/0.1`), local index, facet
dictionary, reference controls per style **applied** to each review; federated snapshots and provenance. Intelligent Mapping Layer:
declarative controls of mapping specifications and assistance interface; no
general XSLT conversion. Adaptive Transport Layer: analysis of declared properties
(idempotency, retry); no runtime modification. Agentic Flow Orchestration Layer:
orchestration of the dossier and AI boundary; no autonomous agent executing transactions.
Governance & Trust Layer: validations, arbitrations, decisions and historical impact.
These limits are limits of the version, not a reduction of the article's vision.

## Invariants

- The analysis and the decisions reference exact revisions and their fingerprints.
- A new revision inherits no earlier approval.
- Controls are recomputed by the executor, never taken on an LLM's word.
- An invalid reference blocks; unknown data does not become conformant.
- A mandatory rule that cannot be verified produces Partial, never an implicit approval.
- Failing non-waivable rules block approval.
- Impact traverses indirect dependencies without rewriting the past.
- Deterministic reproducibility requires the same executor fingerprint.

Extension 1.5: pilot attaches a supplementary composition to its snapshot and its engine controls; web/UI and export reuse this frozen input. See ADR 017.

Extension 1.6: `git_review` consumes a versioned synthetic manifest in
`reviews/<id>/manifest.json`, verifies the real contracts by canonical fingerprint,
reuses `design.build` and `verify_document`, then optionally `composition.run`.
Reports and ADRs are control outputs, not `ArchitectureDecision`s.
No GitHub branch or identity is a decision authority without protection
rules and an external human review. See `git-native-ci.md` and ADR-018.
