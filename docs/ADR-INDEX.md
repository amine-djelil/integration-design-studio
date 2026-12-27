# IAF Architecture Decision Records — overview

[Version française (README du projet)](../README.fr.md) · [Documentation index](README.md) · [Reference architecture](architecture.md)

This is an **English navigation and topic summary** of the ADRs; each ADR is at the linked path, with its French original alongside as `.fr.md`. An ADR here records an IAF **framework/implementation choice**, not approval of any enterprise integration design. Check each ADR for full rationale, precise scope, lifecycle and alternatives.

| ADR | Topic | Record |
|---|---|---|
| 001 | Explicit contracts between modules | [ADR-001](decisions/ADR-001.md) |
| 002 | Local Python application and Git-based storage | [ADR-002](decisions/ADR-002.md) |
| 003 | Separate historical decisions from current applicability | [ADR-003](decisions/ADR-003.md) |
| 004 | Federated catalogues and declarative rules | [ADR-004](decisions/ADR-004.md) |
| 005 | Governance and levels of assurance | [ADR-005](decisions/ADR-005.md) |
| 006 | Optional AI and qualified deterministic replay | [ADR-006](decisions/ADR-006.md) |
| 007 | Technology-neutral design intake | [ADR-007](decisions/ADR-007.md) |
| 008 | One connected design/review chain | [ADR-008](decisions/ADR-008.md) |
| 009 | Explicit contextual rule applicability | [ADR-009](decisions/ADR-009.md) |
| 010 | Guided requirements intake and independent governed catalogues | [ADR-010](decisions/ADR-010.md) |
| 011 | Declared behaviors and illustrative traces | [ADR-011](decisions/ADR-011.md) |
| 012 | Local Studio and project generation | [ADR-012](decisions/012-local-studio.md) |
| 013 | CALM projection and case-based assessment | [ADR-013](decisions/013-calm-projection-and-case-evaluation.md) |
| 014 | Bounded automated qualification and local evidence | [ADR-014](decisions/014-bounded-qualification.md) |
| 015 | Sourced pattern catalogue and bounded templates | [ADR-015](decisions/015-sourced-pattern-catalog.md) |
| 016 | Linear declarative EIP composition | [ADR-016](decisions/016-bounded-declarative-composition.md) |
| 017 | Versioned supplementary Studio composition review | [ADR-017](decisions/017-studio-composition-review.md) |
| 018 | Git-native architecture review without delegated approval | [ADR-018](decisions/ADR-018.md) |
| 019 | Validate documentary provenance before judging architecture | [ADR-019](decisions/ADR-019.md) |
| 020 | Compare alternatives without equating quotations to verdicts | [ADR-020](decisions/ADR-020.md) |
| 021 | Establish rule applicability before using it for architecture review | [ADR-021](decisions/ADR-021.md) |
| 022 | Stress-test decisions with explicitly authored scenarios | [ADR-022](decisions/ADR-022.md) |
| 023 | Explicit dependencies between review criteria | [ADR-023](decisions/ADR-023.md) |
| 024 | Produce HLD/Detailed Design from pinned reviews | [ADR-024](decisions/ADR-024.md) |
| 025 | Bounded, advisory LLM support for architecture decisions | [ADR-025](decisions/ADR-025.md) |
| 026 | Organization decisions constrain architectural candidates | [ADR-026](decisions/ADR-026.md) |
| 027 | Architecture benchmark without self-certification | [ADR-027](decisions/ADR-027.md) |
| 028 | Explicit challenge of declared alternative ratings | [ADR-028](decisions/ADR-028.md) |
| 029 | Bounded technical-property checks separated from expert judgment | [ADR-029](decisions/ADR-029.md) |
| 030 | Local Advanced Review Workbench | [ADR-030](decisions/ADR-030.md) |
| 031 | Knowledge ingestion, upstream LLM assistance, declared vs deduced (v1.19) | [ADR-031](decisions/ADR-031.md) |
| 032 | Reading dossiers after an engine change: equivalence replay (v1.19.2, proposed) | [ADR-032](decisions/ADR-032.md) |
| 033 | One architecture dossier, two entry points: design or review (v1.23: steps 1-2 done, step 3 proposed) | [ADR-033](decisions/ADR-033.md) |
| 034 | Kernel engine with injected finding sources and opt-in entry-point plugins (v1.27, proposed) | [ADR-034](decisions/ADR-034.md) |
| 035 | Studio pattern catalogue beyond two delivery patterns (proposed) | [ADR-035](decisions/ADR-035.md) |
| 036 | Signed approvals with SSH signatures (optional `ssh-keygen -Y` signatures on decision records, proposed) | [ADR-036](decisions/ADR-036.md) |
| 037 | Optional embedding retrieval (hybrid BM25 + embeddings by reciprocal rank fusion, opt-in, proposed) | [ADR-037](decisions/ADR-037.md) |
| 038 | Interface inventory read from PowerPoint tables (columns and reference system confirmed by the user, accepted) | [ADR-038](decisions/ADR-038.md) |
| 039 | Pre-analysis written from confirmed PowerPoint tables (one section per subject, no verdict, proposed) | [ADR-039](decisions/ADR-039.md) |
| 040 | Organization rules applied to the interface inventory (declarative, outside the repository, proposed) | [ADR-040](decisions/ADR-040.md) |

**Authority boundary:** these records document decisions about IAF itself. They do not authenticate a customer's policies or act as a substitute for an organization's approval board.
