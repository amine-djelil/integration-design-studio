[Version française](evaluation-protocol.fr.md)

# Human comparison protocol — IAF, ISA-M sheet and CALM

Version 0.1 — 1 November 2026. **Protocol prepared; human study not executed.**

## Question and hypotheses

Measure whether IAF improves the preparation and review of an integration dossier
on covered simple cases. Hypotheses to be tested: less re-entry,
more consistent identification of unknowns, decisions better linked to facts.
None of these hypotheses is validated by the software tests.

The comparison concerns three working approaches, not strictly
equivalent products: ISA-M provides a methodology, CALM a language and tooling,
IAF a specialised workflow. Document this asymmetry in any publication.

## Cases and common input

- 01-sync: booking, immediate result, transformation and declared timeout.
- 02-async: stock status, persistence before receipt, deferred result.
- 03-migration: order delivery, unqualified historical observations,
  lost response and reconciliation. Business equivalence remains to be established.

The files evaluation/cases/*.json are all synthetic. Each condition
receives the same need.md, input.json, source documents and fact catalogue.
Do not supply the IAF dossiers or CALM exports already generated to another arm:
they contain the generator’s structuring work and would bias the effort.
The oracles and defects are used to check the outputs, not to guide the participant.

## Conditions

A. IAF Studio 1.1, without LLM, starting from an empty dossier.
B. Sheet written for the study from the documented ISA-M axes, with the usual
editor and the SAP references. This arm is called “ISA-M-inspired sheet”.
It does not measure SAP Integration Assessment. If that tool is available, create
a separate arm and record the version, configuration, rules and access used.
C. CALM 1.2 with configured FINOS editor and CLI, without IAF. Record versions,
standards and patterns. No FINOS CLI validation has been executed in this release.

Installation and onboarding are timed separately from the business work.
Same access to references, same opportunity to ask questions, same time
limit. Record missing facts; do not invent the answers.

## Proposed minimal allocation

Three architects and nine exploratory sessions, without repeating the same case for
one person. This small sample orients a pilot; it does not demonstrate a
generalisable gain. Add sessions and cases before any commercial claim.

| Participant | Session 1: case 01 | Session 2: case 02 | Session 3: case 03 |
|---|---|---|---|
| P1 | IAF | ISA-M sheet | CALM |
| P2 | CALM | IAF | ISA-M sheet |
| P3 | ISA-M sheet | CALM | IAF |

Also alternate the order of the cases when the pilot is repeated. The initial
protocol does not allow learning, case and skill effects to be separated
statistically. Document ISA-M/CALM experience and assistance received.

## Measures to collect

| Measure | Definition |
|---|---|
| Installation / onboarding | Minutes actually observed, dependencies and incidents |
| Preparation | Active time until a dossier is submitted for review; breaks excluded and recorded |
| Re-entries | Same fact re-entered manually in another artefact |
| Clarification questions | Number, subject and relevance according to the assessor |
| Critical errors | False business success, premature acknowledgement, blind re-emission, implicit approval |
| Traceability | Requirements linked to mechanisms, owners and expected verifications |
| Revision | Effort to modify a fact, identify the decisions concerned and redo the review |
| Usability | Difficulties observed and explained assessment by the user |

The execution time of a script replaces none of these measures.

## Independent review of the outputs

Anonymise authors and conditions where possible; normalise presentation
without adding information. Blinding will be imperfect if the formats reveal the tool.
Entrust the review to an architect who did not develop IAF and record any connection.
Two assessors are preferable in order to discuss divergences.

Ten criteria: objective/acceptance; assumptions/unknowns; choices and alternatives;
contracts/mapping; timeout/capacity; duplicates/correlation; unknown effects/recovery;
security/data; operations/cutover; traceability/decisions/revisions.

For each criterion: 0 absent or wrong; 1 vague statement; 2 precise mechanism
with owner, conditions and planned verification. The points give no
runtime attestation: the three cases are fictitious. Attach an example from the dossier
for each score. A critical error remains distinct from the score and cannot be
offset by other points. Distinguish proposed assumption from established guarantee.

## Decision after the pilot

Continue the specialised workflow if the dossiers are judged usable and
the observations show better effort or quality within the scope.
If CALM with a lightweight form delivers the same result with less maintenance,
reorient IAF towards a CALM extension. If the existing methodology and tooling
suffice, reuse those tools and keep only the demonstrated contributions.

The thresholds for an “acceptable gain” must be agreed with the user team
before measurement. No numerical threshold is presented as an already validated need.
Do not count generated tests as evidence of adoption or originality.

## Primary sources

- SAP ISA-M and phases: https://learning.sap.com/courses/sap-process-orchestration-to-sap-integration-suite-migration/understanding-the-sap-integration-solution-advisory-methodology-isa-m-
- Requests / questionnaires: https://help.sap.com/docs/integration-suite/sap-integration-suite/create-business-solution-request-and-interface-request
- Technology qualification: https://help.sap.com/docs/integration-suite/sap-integration-suite/determine-integration-technology
- FINOS CALM: https://calm.finos.org/ and https://github.com/finos/architecture-as-code

Sources consulted on 1 November 2026. The study sheet is written locally;
no proprietary SAP template is redistributed.
