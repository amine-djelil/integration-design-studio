[Version française](provenance-audit.fr.md)

# Provenance audit and comparison with SAP ISA-M

**AI-Augmented Integration Architecture Framework — 31 October 2026**  
Addendum to the findings of the research of 30 October 2026. Scope: provenance, overlaps and verifiable differentiation. This document does not replace the general market review.

## 1. Conclusion and correction of earlier findings

**The material examined does not support characterising the General Design as plagiarism of ISA-M. Nor does it support certifying its originality.** A similarity of approach is established: making needs explicit, contextualising the architecture, formalising practices and organising human decisions. Whether wording, diagrams, questionnaires or detailed structures of the original General Design were taken over remains to be checked against its full text.

Three corrections are necessary:

- **ISA-M goes beyond technology selection.** The methodology also covers blueprints, best practices, responsibilities, governance and quality assurance. [S1–S4]
- **Integration Assessment does not on its own cover the whole methodology.** SAP states explicitly that creating development guidelines and the quality checklist presented in the methodology are not supported by this tool. [S3–S4]
- **No distinctive advantage should be inferred from the absence of a feature in a few SAP pages.** “Not established in the sources examined” does not mean “non-existent at SAP”, nor “new to the market”.

Two questions must also be kept apart: the provenance of the content and the usefulness of the product. An implementation can be useful without inventing a new methodology; a difference in implementation does not prove conceptual originality.

## 2. Corpus and limits of evidence

| Item | Status | Consequence for the audit |
|---|---|---|
| Full original General Design v1.0 | Not found in the accessible documents and conversations | No exhaustive sentence-by-sentence, diagram-by-diagram or questionnaire-by-questionnaire comparison |
| Takeover dossier of 30 October | Explicit consolidation; not a full copy of the original | Establishes the working decisions recovered, not their first formulation or their precedence |
| Public article by Amine Djelil | Current version consulted on 31 October; displayed date: 28 April 2026 [S11] | Direct source for the five pillars; the current version does not prove the exact content published on that date |
| Local repository, tag v0.1.0 | Recent design and implementation available for inspection | Evidence of the choices made here; not evidence of their novelty or of the provenance of the original text |
| Official SAP documentation | Full methodology and Integration Assessment documentation [S1–S10] | Basis for functional comparison; documentation and product must be kept distinct |

The search for the original in the accessible material yielded only the consolidation. The Mac folder mentioned in earlier exchanges is not accessible from this environment. No missing version has been reconstructed and presented as an original.

The SAP GitHub documentation was consulted on the main branch, resolved to commit **147acb7d15af1e4fb86e3093cc3e11d4782d9043** at the time of the audit. The Help Portal and Medium pages are current versions. Consulting them does not constitute a historical archive.

The audit is documentary and manual. It includes no access to SAP internal code, no trial of the Integration Assessment tenant, and no exhaustive similarity detection across all content. No legal characterisation follows from it.

## 3. What ISA-M actually provides

ISA-M proposes four phases: assess the strategy, design the hybrid platform, define best practices and organise a distributed integration practice. The methodology applies to SAP and third-party technologies. It provides for technology selection policies and decentralised teams guided by a common practice. [S1–S2]

The envisaged guidelines cover in particular design, integration qualities and lifecycle: testing, updates, deprecation, content transport and monitoring. This is a methodological scope; it does not mean that all these capabilities are executed by Integration Assessment. [S3]

The latter structures applications, technologies, requests and flows; guides assessment through questionnaires; produces recommendations; allows human selection and records a technology decision. Requests have states and can be reopened. [S5–S7]

SAP also documents versions of standard content and a global export/import between tenants. These features are real. They prove neither equivalence with our versioned inter-module contracts nor a complete semantic transfer to another architecture tool. [S8–S9]

## 4. Comparison matrix

**How to read it:** “established” means documented or observable in the corpus, not qualified in production. The differences below are differences of scope or mechanism; none is sufficient to demonstrate an invention.

| Dimension | ISA-M / Integration Assessment | Current project | Defensible conclusion |
|---|---|---|---|
| Lifecycle | Strategy, architecture, practices and quality; the methodology mentions development and operations [S1–S4] | Local chain of design, analysis, validation, decision and reassessment | Strong methodological overlap; the local tool does not perform the full production lifecycle |
| Technology neutrality | ISA-M concepts are agnostic; third-party technologies configurable in the tool [S1, S5] | Core distinct from platform profiles and organisation rules | Vendor agnosticism is not a sufficient differentiator |
| Human governance | Architect responsibilities, technology decisions and quality assurance [S1, S4, S7] | Analysis separated from approval; explicit arbitrations and exceptions | Common objective; rights and procedures must be compared precisely |
| Information model | Requests, interfaces, application context, flows and technology decision [S6] | Requirement, Flow, Context, AnalysisResult, ArchitectureDecision | Real overlap; five objects are not evidence of originality |
| Five pillars | The four SAP phases structure an adoption approach [S1] | Knowledge, Intelligent Mapping, Adaptive Transport, Agentic Flow Orchestration, Governance & Trust [S11] | The SAP phases and the article’s layers serve different purposes; no one-to-one alignment established |
| Federation | Decentralised teams guided by a common practice [S1] | Catalogues from distinct owners imported as snapshots; core/profiles/rules separated | Distributed organisation is already known; our technical federation is not enterprise identity federation |
| Versioned contracts | Versions of standard content documented [S9] | Explicit schemas; object revisions distinct from schema versions | Two levels not to be confused; no detailed equivalence established |
| Transfer | Export/import of all content between tenants, at current version [S8] | Dossier bundle, dependencies and evidence, local import and replay | No exclusivity on export; native transfer between iPaaS not demonstrated |
| Auditability and impact | Documented technology decisions; administered content [S7, S9] | Retained revisions, exact links, transitive impacts, history | Operational difference to be assessed; no general absence of audit at SAP is claimed |
| Optional AI | The sources examined do not make an LLM a precondition for using the approach | Execution without AI; advisory import of contributions; replaceable interface | Not depending mandatorily on an LLM is not exclusive |
| Extensibility | Adaptable technologies, questionnaires and content [S5] | Declarative rules and profiles; versioned procedures; closed schemas | Extensibility present on both sides, with distinct limits |
| Git and openness | Public documentation repository; CC BY 4.0 licence for that repository [S10] | Code and documentation in local Git; no open licence chosen | Public docs repository ≠ product source code; local Git ≠ open-source project |

### What the current code proves, and what it does not

The v0.1.0 verifications document 85 local tests and seven synthetic scenarios. They support the functioning of controls, references, impact and dossier transfer within the tested scope. They establish neither scientific innovation, nor superiority over SAP, nor a productivity gain for a real user.

The article also describes production capabilities and graduated autonomy. The delivered tool performs design and review; it does not deploy an adaptive transport layer or an agentic transaction orchestrator. The delivered Markdown procedures are not installed skills. Real models and platforms have not been executed.

## 5. Provenance register

| Project item | Origin documented today | Attribution / action |
|---|---|---|
| Five pillars | Public article by the author [S11] | Cite the article as the accessible formulation; preserve its existing references |
| Five objects, three exchange families, optional AI, human governance | Decisions recovered in the takeover dossier | Do not assign them an invention date or an unproven ISA-M origin |
| ADR-001 “Contract-first communication between architectural layers” | Conceptual title recovered in the consolidation | Distinguish this intent from the JSON structures chosen recently |
| UTF-8 JSON, kind/id/revision/sha256 references, closed schemas | Recent design choices of the repository, recorded in the ADRs | Do not present them as the original normative text of the General Design |
| Python CLI, engine, storage, export/import and replay | Implementation carried out in this session | Implementation contribution; not evidence of invention of the techniques used |
| ISA-M, ADR, EIP, OpenAPI/AsyncAPI, PROV | References examined in the comparative study | State their exact role; a comparison quotation ≠ historical source of each decision |
| SAP questionnaires, illustrations or templates | No import performed in this audit | Any future reuse must name the artefact, its version, provenance, licence and adaptations |

The article already cites several external influences and mentions its preparation with Claude. This documents a synthesis approach; it does not exempt each reference from being checked and does not amount to scientific validation of its claims. [S11]

The phrase “based on ISA-M” must not be added retrospectively as an established fact. It could describe a future methodological alignment, provided that alignment is decided and its scope documented precisely.

## 6. What to reuse and how to integrate it

1. **Need qualification:** use ISA-M domains, styles and use cases as a starting vocabulary where relevant. Maintain an explicit mapping to Requirement and Context; avoid claiming conformance on the mere similarity of names. [S1, S5]
2. **Guidelines and quality:** examine the SAP development and checklist templates before writing equivalent questionnaires. Separate each question from its automatable control, its expected evidence and its owner. [S3–S4]
3. **Existing decisions:** prefer an explicit link to, or import of, an Integration Assessment decision over double entry. The mapping will need to identify information loss, version and validation owner. No connector is implemented at this stage. [S6–S7]
4. **Technical contracts:** examine OpenAPI for HTTP APIs, AsyncAPI for event-driven interactions and ADR for decision rationale. The dossier’s business schemas do not replace these contracts and are not declared compliant with these standards. [S12–S14]
5. **Provenance:** retain source, version, role of the reference, adaptations and rationale for a choice. PROV can guide a future exchange model; the current internal graph is not a certified implementation of PROV. [S15]

The LICENSE file of the SAP documentation repository states CC BY 4.0. This finding does not automatically extend to the Integration Assessment software or to every template accessible through another channel. For any concrete reuse, check the terms of the artefact concerned and retain the applicable notices. The local project remains private, with no open licence chosen. [S10]

## 7. Recommendations for the General Design v1.0

**Proposed positioning, to be adopted as a description of the observable scope:**

> An integration architecture framework, accompanied by a reference tool in Git, that links needs, context, knowledge, analyses and decisions through explicit contracts, deterministic controls and human governance. AI assistance is optional. Dossier transferability is tested locally; transferability of implementations between platforms remains to be qualified.

This positioning claims neither the invention of these principles nor the replacement of ISA-M. The potential value lies in their coherent and inspectable implementation. Its user value remains to be measured.

The next evolutions should follow this order:

- **P0 — Provenance:** retain the original when it becomes available, its fingerprint and its versions; then compare texts, tables, diagrams, examples and questionnaires with the identified sources. Without it, the verdict on the General Design remains open.
- **P0 — Specification:** separate framework invariants, platform adaptations, organisation rules and tool requirements. Keep the distinction between the five-pillar vision and the executed scope.
- **P1 — Reuse:** establish a mapping from ISA-M to the dossier objects on a real case, without modifying the core to mechanically reproduce a vendor taxonomy.
- **P1 — Value:** compare a review of the same dossier using current practice and using the tool. Measure time, relevant findings, false positives, documented exceptions and reassessment cost.
- **P1 — Transfer:** check on two real platforms which knowledge, decisions and constraints remain usable; document what requires manual adaptation.
- **P2 — Publication:** prepare attributions and an explicit licence before distribution. Being free of charge and publishing the code are not evidence of originality.

**Recommended decision today:** preserve the work and reduce the claims. Do not abandon the project on grounds of unestablished plagiarism; do not invest in a universal framework on the sole promise of originality. The next investment justification must come from a comparative use case and better-established provenance.

## 8. Corrections made to the repository

This audit is added to the documentation and referenced in the README. The positioning is corrected to reflect the four phases of ISA-M and to distinguish methodology from tool. The general claim that no text whatsoever was taken over is withdrawn, since the full original cannot be checked.

The engine, contracts, ADRs and licence are not modified. The v0.1.0 tag and the previous archive are retained. The conclusions of this addendum prevail over contradictory shortcuts in earlier exchanges; the initial report remains a dated document, supplemented by this audit.

## References

Sources consulted on 31 October 2026. The descriptions above are syntheses and comparisons, except for the explicitly proposed positioning.

- **S1 — SAP, The Phases of the SAP Integration Solution Advisory Methodology.** https://help.sap.com/docs/sap-btp-guidance-framework/sap-integration-solution-advisory-methodology/phases-of-sap-integration-solution-advisory-methodology
- **S2 — SAP, Integration Architecture Guide — SAP Integration Solution Advisory Methodology.** https://help.sap.com/docs/sap-btp-guidance-framework/integration-architecture-guide/sap-integration-solution-advisory-methodology?locale=en-US
- **S3 — SAP, Create Tailored Development Guidelines.** https://help.sap.com/docs/sap-btp-guidance-framework/sap-integration-solution-advisory-methodology/create-tailored-development-guidelines?locale=en-US
- **S4 — SAP, Ensure Integration Quality Assurance.** https://help.sap.com/docs/sap-btp-guidance-framework/sap-integration-solution-advisory-methodology/ensure-integration-quality-assurance
- **S5 — SAP, Integration Assessment Process.** https://github.com/SAP-docs/btp-integration-suite/blob/147acb7d15af1e4fb86e3093cc3e11d4782d9043/docs/ISuite_Integration_Assessment/integration-assessment-process-5769fcd.md
- **S6 — SAP, Integration Assessment APIs.** https://github.com/SAP-docs/btp-integration-suite/blob/147acb7d15af1e4fb86e3093cc3e11d4782d9043/docs/ISuite_Integration_Assessment/integration-assessment-apis-47847b5.md
- **S7 — SAP, Create a Business Solution Request and Interface Request.** https://github.com/SAP-docs/btp-integration-suite/blob/147acb7d15af1e4fb86e3093cc3e11d4782d9043/docs/ISuite_Integration_Assessment/create-a-business-solution-request-and-interface-request-f3d983a.md
- **S8 — SAP, Export and Import Content.** https://github.com/SAP-docs/btp-integration-suite/blob/147acb7d15af1e4fb86e3093cc3e11d4782d9043/docs/ISuite_Integration_Assessment/export-and-import-content-9236110.md
- **S9 — SAP, Update Content Maintained by SAP.** https://github.com/SAP-docs/btp-integration-suite/blob/147acb7d15af1e4fb86e3093cc3e11d4782d9043/docs/ISuite_Integration_Assessment/update-content-maintained-by-sap-06581f4.md
- **S10 — SAP-docs, btp-integration-suite, LICENSE.** https://github.com/SAP-docs/btp-integration-suite/blob/147acb7d15af1e4fb86e3093cc3e11d4782d9043/LICENSE
- **S11 — Amine Djelil, AI Won’t Fix Your Integration Mess. Architecture Will.** Current version; displayed date: 28 April 2026. https://medium.com/@amine.djelil/ai-wont-fix-your-integration-mess-architecture-will-570a52e2cd1e
- **S12 — OpenAPI Initiative, official specification.** https://spec.openapis.org/
- **S13 — AsyncAPI Initiative, official specification.** https://www.asyncapi.com/docs/reference/specification/latest
- **S14 — ADR community, resources on Architecture Decision Records.** https://adr.github.io/
- **S15 — W3C, PROV Overview.** https://www.w3.org/TR/prov-overview/

Internal sources: Dossier_reprise_framework_2026-10-30.docx; local repository at commit 5cba6938b6d64a0d0764dca1a3a78104a4f08771 before this addendum; docs/architecture.md, docs/contracts.md, docs/decisions/, docs/verification.md and evidence/. These internal sources document our work; they do not constitute independent validation.
