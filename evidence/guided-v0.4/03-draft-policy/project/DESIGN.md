# Proposed design

> **Scope of this document.** IAF checks the consistency and traceability of declarations (quotations, fingerprints, declared criteria and rules). It makes no architecture judgement: ratings are the author's and no approval follows from them.

Synthetic order creation

Route an order to an ERP with duplicate protection.

Status: PROPOSED_REQUIRES_REVIEW. No approval or platform execution.

## Candidate realisation

| Step | Kind | Source | Destination | Candidate |
|---|---|---|---|---|
| receive | receive | source | integration | To be qualified |
| enqueue | emit | integration | channel | To be qualified |
| consume | receive | channel | integration | To be qualified |
| deliver | invoke | integration | target | To be qualified |

## Retained dependencies

- receive before enqueue
- enqueue before consume
- consume before deliver

## Architectural options

How should the data be routed and the business result returned?

Proposed candidate, not approved: durable-async

### Request-response exchange

Receive, validate and call the recipient within one interaction.

Benefits: Immediate result possible

Drawbacks: Coupling to the delays and availability of the recipient

Assumptions: Capabilities of the systems and the target to be qualified; no runtime guarantee attested

- response: uncertain — Confirm how the result is returned and whether this is acceptable to the business.
- resilience: uncertain — Depends on acknowledgements, persistence, retries and the duplicate-protection mechanism.
- capacity: uncertain — Requirements collected; sizing and measurements still needed.

### Durable asynchronous delivery

Receive, place in a durable channel, then process and notify the result.

Benefits: Availability decoupling possible

Drawbacks: Deferred business result; storage, correlation and operations required

Assumptions: Capabilities of the systems and the target to be qualified; no runtime guarantee attested

- response: uncertain — Confirm how the result is returned and whether this is acceptable to the business.
- resilience: uncertain — Depends on acknowledgements, persistence, retries and the duplicate-protection mechanism.
- capacity: uncertain — Requirements collected; sizing and measurements still needed.

Consequences: The choice remains a proposal subject to review of assumptions and guarantees.

Revisit when: Change of delay, volume, availability, contract or recipient guarantee.

## Requirement justification

- delivery — owner: architect
  Mechanism: Proposed path receive → enqueue → consume → deliver; contracts and guarantees to be qualified.
  Assumptions: Systems and capabilities not verified
  Planned verification: Nominal, rejection, unavailability and lost-response tests, to be defined then executed.
- idempotency — owner: Fictional ERP owner
  Mechanism: Assumption to be qualified: atomic ERP register by order_id and revision with content comparison.
  Assumptions: Mechanism declared by the requester, not tested
  Planned verification: Create then lose the response; replay and verify a single creation; reject the same identity with different content.
- deadline-ms — owner: architect
  Mechanism: Proposal: size and instrument the complete path; no measurement result provided.
  Assumptions: Target limits and resources to be qualified
  Planned verification: Do not exceed 30000 milliseconds end to end according to a documented representative protocol.
- peak-per-minute — owner: architect
  Mechanism: Proposal: size and instrument the complete path; no measurement result provided.
  Assumptions: Target limits and resources to be qualified
  Planned verification: Support at least 120 messages per minute at peak according to a documented representative protocol.

## Controls and arbitrations

- coverage-delivery: PASS — Declared design coverage only, not runtime acceptance
- coverage-idempotency: PASS — Declared design coverage only, not runtime acceptance
- coverage-deadline-ms: PASS — Declared design coverage only, not runtime acceptance
- coverage-peak-per-minute: PASS — Declared design coverage only, not runtime acceptance
- capability-idempotency: NOT_EVALUATED — Reconcile requirement with target capability and qualify binding
- binding-receive: NOT_EVALUATED — Candidate binding requires platform qualification
- binding-enqueue: NOT_EVALUATED — Candidate binding requires platform qualification
- binding-consume: NOT_EVALUATED — Candidate binding requires platform qualification
- binding-deliver: NOT_EVALUATED — Candidate binding requires platform qualification
- Qualify data validation, errors, timeouts, retries, security and evidence on the target. Owner: architect
- Qualify persistence before acknowledgement, correlation, return of the result, retries and reconciliation. Owner: architect

## Limits

Coverage is declarative. Platform candidates remain to be qualified. Source observations do not automatically become requirements. The dossier generates neither importable recipes nor evidence of equivalence.


## Proposed behaviour

Pattern: durable-async

| Declaration | Value |
|---|---|
| timeout_ms | To be qualified |
| max_attempts | To be qualified |
| retry_delay_ms | To be qualified |
| correlation_key | To be qualified |
| correlation_owner | To be qualified |
| reconciliation_owner | To be qualified |
| reconciliation_strategy | To be qualified |
| success_definition | To be qualified |
| receipt_boundary | To be qualified |
| durability_mechanism | To be qualified |

| State | Event or condition | Next |
|---|---|---|
| VALIDATE | valid | PERSIST |
| VALIDATE | invalid | REJECTED |
| DELIVER | business_success | COMPLETED |
| DELIVER | permanent_rejection | REJECTED |
| DELIVER | response_lost or unknown effect | RECONCILE |
| DELIVER | temporary failure with no effect | RETRY_WAIT |
| RECONCILE | matching record | COMPLETED |
| RECONCILE | conflict or inconclusive result | HOLD |
| RECONCILE | authoritatively confirmed no effect | RETRY_WAIT |
| RETRY_WAIT | budget available | DELIVER |
| RETRY_WAIT | budget exhausted or unspecified | HOLD |
| PERSIST | persisted | DELIVER |
| PERSIST | persistence_failed | HOLD |

The technical receipt and business success are distinct. A simulation validates neither the payloads nor the guarantees of a real system. Reconciliation events must be qualified: a mere "not found" result does not prove an absence of effect.

# Review dossier — Synthetic order creation

> **Scope of this document.** IAF checks the consistency and traceability of declarations (quotations, fingerprints, declared criteria and rules). It makes no architecture judgement: ratings are the author's and no approval follows from them.

Processing status: **Blocked**. This status is not a human approval.

Pinned executor: `018ba8425e37ef2b32ffb0c8b697707a26be22218f159215cb18c860d30398c8`.

## Examined references

| Role | Exact reference | Fingerprint |
|---|---|---|
| requirement | IntegrationRequirement/synthetic-order@1 | `8e14760309398ec4cdbad6e0ce3ada0c819d2fa29d9155f5de7b5cb4a85b8cb7` |
| flow | IntegrationFlow/synthetic-order@1 | `969afba4f53b4fea466e831b07d32c2a0c5d6ce9b2ba8d60909bf9eafb5e3fe0` |
| context | ArchitectureContext/synthetic-order@1 | `e298c62c7d77a1a5f9abd3c5f0734feae209f54478fc91f02047e1d2203b8ffe` |

## Controls and analyses

| Rule | Version | Method | Result | Obligation | Justification |
|---|---|---|---|---|---|
| design-review-objective | 0.3.0 | human | NOT_EVALUATED | mandatory | Explicit human arbitration required: Confirm objective, scope and acceptance criteria for this exact dossier. |
| iaf-design-be57ce87adfcbce88b220bbb | 0.3.0 | deterministic | PASS | mandatory | coverage-delivery: Declared design coverage only, not runtime acceptance |
| iaf-design-01ee56950b401e7b0858af37 | 0.3.0 | deterministic | PASS | mandatory | coverage-idempotency: Declared design coverage only, not runtime acceptance |
| iaf-design-e615b95e4a8f8ca899e14805 | 0.3.0 | deterministic | PASS | mandatory | coverage-deadline-ms: Declared design coverage only, not runtime acceptance |
| iaf-design-a95b953b3ad52543fab74d3d | 0.3.0 | deterministic | PASS | mandatory | coverage-peak-per-minute: Declared design coverage only, not runtime acceptance |
| iaf-design-cfd92c0afc186b3b89a6397c | 0.3.0 | human | NOT_EVALUATED | mandatory | capability-idempotency: Reconcile requirement with target capability and qualify binding |
| iaf-design-8eb8391cf361ffcc810b4fc1 | 0.3.0 | human | NOT_EVALUATED | mandatory | binding-receive: Candidate binding requires platform qualification |
| iaf-design-e1681f5c42d323051467cf0e | 0.3.0 | human | NOT_EVALUATED | mandatory | binding-enqueue: Candidate binding requires platform qualification |
| iaf-design-e3b93bd8cffb12b3a02f604e | 0.3.0 | human | NOT_EVALUATED | mandatory | binding-consume: Candidate binding requires platform qualification |
| iaf-design-9a1623d41b796535a8a538ce | 0.3.0 | human | NOT_EVALUATED | mandatory | binding-deliver: Candidate binding requires platform qualification |
| iaf-design-aaf5f7d14370c3f667a5f2c1 | 0.3.0 | deterministic | PASS | mandatory | mechanism-delivery: A structured mechanism, owner and verification plan are required; a coverage link is insufficient. |
| iaf-design-88d60d0df23de22372173589 | 0.3.0 | human | NOT_EVALUATED | mandatory | satisfaction-delivery: Review acceptance criterion: A valid order is created only once with its business identity. Mechanism: Proposed path receive → enqueue → consume → deliver; contracts and guarantees to be qualified. Owner: architect Verification: Nominal, rejection, unavailability and lost-response tests, to be defined then executed. |
| iaf-design-4bb968cb1242c38d76be0d13 | 0.3.0 | deterministic | PASS | mandatory | mechanism-idempotency: A structured mechanism, owner and verification plan are required; a coverage link is insufficient. |
| iaf-design-4d1e25128045687d198d0e7f | 0.3.0 | human | NOT_EVALUATED | mandatory | satisfaction-idempotency: Review acceptance criterion: The expected business behaviour is made explicit with an owner and a verification scenario; no universal duplicate-protection guarantee is assumed. Mechanism: Assumption to be qualified: atomic ERP register by order_id and revision with content comparison. Owner: Fictional ERP owner Verification: Create then lose the response; replay and verify a single creation; reject the same identity with different content. |
| iaf-design-770af72c446383a66644fe3a | 0.3.0 | deterministic | PASS | mandatory | mechanism-deadline-ms: A structured mechanism, owner and verification plan are required; a coverage link is insufficient. |
| iaf-design-7f48b3dc9bdf48c8eefa8528 | 0.3.0 | human | NOT_EVALUATED | mandatory | satisfaction-deadline-ms: Review acceptance criterion: Do not exceed 30000 milliseconds end to end according to a documented representative protocol. Mechanism: Proposal: size and instrument the complete path; no measurement result provided. Owner: architect Verification: Do not exceed 30000 milliseconds end to end according to a documented representative protocol. |
| iaf-design-738977621af3a3cf9cff7786 | 0.3.0 | deterministic | PASS | mandatory | mechanism-peak-per-minute: A structured mechanism, owner and verification plan are required; a coverage link is insufficient. |
| iaf-design-b12151cf51ecb2ca8e4ce162 | 0.3.0 | human | NOT_EVALUATED | mandatory | satisfaction-peak-per-minute: Review acceptance criterion: Support at least 120 messages per minute at peak according to a documented representative protocol. Mechanism: Proposal: size and instrument the complete path; no measurement result provided. Owner: architect Verification: Support at least 120 messages per minute at peak according to a documented representative protocol. |
| iaf-design-275c712676ada13c04d7c959 | 0.3.0 | deterministic | PASS | mandatory | option-selected: An explicit candidate must be proposed before design approval. |
| iaf-design-c2c909df416e42076196f142 | 0.3.0 | human | NOT_EVALUATED | mandatory | option-review: Review proposed option durable-async for: How should the data be routed and the business result returned? Consequences: The choice remains a proposal subject to review of assumptions and guarantees. Revisit when: Change of delay, volume, availability, contract or recipient guarantee. |
| iaf-design-d963ab10a41592bdc6d70712 | 0.3.0 | human | NOT_EVALUATED | mandatory | question-qualify-execution: Qualify data validation, errors, timeouts, retries, security and evidence on the target. Owner: architect |
| iaf-design-f7dcc701e93e66a9c8700e63 | 0.3.0 | human | NOT_EVALUATED | mandatory | question-async-result: Qualify persistence before acknowledgement, correlation, return of the result, retries and reconciliation. Owner: architect |
| iaf-design-7fcf2fdb04b913a0fb8e617f | 0.5.0 | deterministic | NOT_EVALUATED | mandatory | behavior-declared-timeout_ms: Declared maximum delay for one delivery attempt, in milliseconds? A declaration does not prove that it is applied. |
| iaf-design-ff44026f2da8904759a5cbd3 | 0.5.0 | deterministic | NOT_EVALUATED | mandatory | behavior-declared-max_attempts: Maximum total number of attempts, first delivery included? A declaration does not prove that it is applied. |
| iaf-design-e3db9161e3f90c74cb42c539 | 0.5.0 | deterministic | NOT_EVALUATED | mandatory | behavior-declared-correlation_key: Which identity links request, processing and business result? A declaration does not prove that it is applied. |
| iaf-design-6c57a54750ab696115f5439a | 0.5.0 | deterministic | NOT_EVALUATED | mandatory | behavior-declared-correlation_owner: Who guarantees the propagation of this identity? A declaration does not prove that it is applied. |
| iaf-design-f4b5e9ec0fd2bf4290f1e5ea | 0.5.0 | deterministic | NOT_EVALUATED | mandatory | behavior-declared-reconciliation_owner: Who handles a lost response after a potential write? A declaration does not prove that it is applied. |
| iaf-design-aabd17bc10d472b934d3ee7a | 0.5.0 | deterministic | NOT_EVALUATED | mandatory | behavior-declared-reconciliation_strategy: How are success, confirmed absence of effect, conflict and unknown result distinguished? A declaration does not prove that it is applied. |
| iaf-design-e464f5d534d47b24f13f0114 | 0.5.0 | deterministic | NOT_EVALUATED | mandatory | behavior-declared-success_definition: Which observable signal means business success, beyond a technical receipt? A declaration does not prove that it is applied. |
| iaf-design-13052143a1a454a182ed4517 | 0.5.0 | deterministic | NOT_EVALUATED | mandatory | behavior-declared-receipt_boundary: When is the acceptance receipt sent to the producer: after_durable_persist or after_business_success? This receipt is not a consumer offset commit. A declaration does not prove that it is applied. |
| iaf-design-de0824965f7dc3b68b7a7ef3 | 0.5.0 | deterministic | NOT_EVALUATED | mandatory | behavior-declared-retry_delay_ms: Declared fixed delay between attempts, in milliseconds? A declaration does not prove that it is applied. |
| iaf-design-211491e386f0d30d5ec24b0c | 0.5.0 | deterministic | NOT_EVALUATED | mandatory | behavior-declared-durability_mechanism: For the asynchronous option, which mechanism is proposed to persist before acknowledgement? A declaration does not prove that it is applied. |
| iaf-design-14f4a463297a17d8f5f5cc1f | 0.5.0 | deterministic | NOT_EVALUATED | mandatory | behavior-receipt-boundary: This bounded pattern expects after_durable_persist; another protocol requires another model. |
| iaf-design-740230d2e9a0bd620932291a | 0.5.0 | human | NOT_EVALUATED | mandatory | behavior-retry-budget: Qualify the end-to-end delay and the attempt budget. |
| iaf-design-e077b2ecbf8d47bf86c29804 | 0.5.0 | human | NOT_EVALUATED | mandatory | behavior-semantics-review: Review the guarantees of persistence, business success, correlation and reconciliation. A lost response or an unknown effect leads to reconciliation, not to a blind resend. Durations are design declarations; no runtime measurement provided. |
| iaf-policy-5f3fdc7b2a0156ed6771dd66 | 0.1.0 | deterministic | FAIL | mandatory | GOV-001: Declared lifecycle and context checked as of 2026-11-10; authenticated publication is not established. |
| iaf-policy-c8d0e2ebe40e1d892a9f1c0c | 0.1.0 | human | NOT_EVALUATED | optional | GOV-001: Separate rule proposal from rule publication. Review applicability and evidence: Review by a distinct person and server-side permission check |
| iaf-policy-acd0a0a222a50f63ae9949bf | 0.1.0 | deterministic | FAIL | mandatory | GOV-002: Declared lifecycle and context checked as of 2026-11-10; authenticated publication is not established. |
| iaf-policy-52e523e82188556eaaa847df | 0.1.0 | human | NOT_EVALUATED | optional | GOV-002: Control catalogue changes. Review applicability and evidence: PR, review decision and published commit |
| iaf-policy-89dcfd7f62dd09acb408bfb6 | 0.1.0 | deterministic | FAIL | mandatory | SEC-001: Declared lifecycle and context checked as of 2026-11-10; authenticated publication is not established. |
| iaf-policy-2df46bff7276de51ab07e079 | 0.1.0 | human | NOT_EVALUATED | optional | SEC-001: Justify least privilege. Review applicability and evidence: Access matrix and denial tests |
| iaf-policy-c071669b59c9ada6ae65fc5f | 0.1.0 | deterministic | FAIL | mandatory | SEC-002: Declared lifecycle and context checked as of 2026-11-10; authenticated publication is not established. |
| iaf-policy-45af75c29b44ab25c99317e4 | 0.1.0 | human | NOT_EVALUATED | optional | SEC-002: Protect data in transit according to risk. Review applicability and evidence: Classification, trust boundaries and verified configuration |
| iaf-policy-a7ccc6c3c2bf89cfff43d848 | 0.1.0 | deterministic | FAIL | mandatory | SEC-003: Declared lifecycle and context checked as of 2026-11-10; authenticated publication is not established. |
| iaf-policy-ba53b48da75243c4623a98ba | 0.1.0 | human | NOT_EVALUATED | optional | SEC-003: Define auditable events. Review applicability and evidence: Selected events, responsibilities and justification |
| iaf-policy-d5338fd85edb857c5734da70 | 0.1.0 | deterministic | FAIL | mandatory | SEC-004: Declared lifecycle and context checked as of 2026-11-10; authenticated publication is not established. |
| iaf-policy-59957337fe3aa62741419748 | 0.1.0 | human | NOT_EVALUATED | optional | SEC-004: Define the content of audit records. Review applicability and evidence: Audit record fields, handling of sensitive data and scenarios |
| iaf-policy-031abe1d0418e1dbcbde1f79 | 0.1.0 | deterministic | FAIL | mandatory | SEC-005: Declared lifecycle and context checked as of 2026-11-10; authenticated publication is not established. |
| iaf-policy-61aedcefa3b3e8b1bcc20b72 | 0.1.0 | human | NOT_EVALUATED | optional | SEC-005: Validate inputs at the relevant boundaries. Review applicability and evidence: Contract, validation checks and rejection scenarios |
| iaf-policy-aa3443f0b70d25e61188988f | 0.1.0 | deterministic | FAIL | mandatory | SEC-006: Declared lifecycle and context checked as of 2026-11-10; authenticated publication is not established. |
| iaf-policy-1a0bac9f79aa156fcfc96bd9 | 0.1.0 | human | NOT_EVALUATED | optional | SEC-006: Analyse risks across all layers. Review applicability and evidence: Risk analysis, measures and residual risks |

Deterministic coverage: 17/51 rules applicable or of unknown applicability.

Declared AI: none; model: none. Contributions remain advisory.

## Pinned sources

| Source | Declared version | Origin | Classification |
|---|---|---|---|
| SourceSnapshot/guided-60bd109e9ddde753aad332ca@1 | 0.1 | urn:iaf:guided-input | synthetic |
| SourceSnapshot/policy-0c361e0ef28178b40c9ef1d9@1 | 0.1 | urn:iaf:governed-catalog | internal |
| SourceSnapshot/synthetic-order-behavior-e6299367@1 | 0.1 | urn:iaf:integration-behavior | synthetic |
| SourceSnapshot/synthetic-order-brief-e6299367@1 | 0.1 | urn:iaf:design-brief | synthetic |
| SourceSnapshot/synthetic-order-design-e6299367@1 | 0.1 | urn:iaf:design-proposal | synthetic |
| SourceSnapshot/synthetic-order-mechanisms-e6299367@1 | 0.1 | urn:iaf:design-justifications | synthetic |
| SourceSnapshot/synthetic-order-options-e6299367@1 | 0.1 | urn:iaf:design-options | synthetic |
| SourceSnapshot/unbound-target@1 | 0.1 | urn:iaf:design-profile | synthetic |

## Expected arbitrations

- design-review-objective: Resolve design-review-objective for this exact dossier revision; role: architect
- iaf-design-cfd92c0afc186b3b89a6397c: capability-idempotency: Reconcile requirement with target capability and qualify binding; role: architect
- iaf-design-8eb8391cf361ffcc810b4fc1: binding-receive: Candidate binding requires platform qualification; role: architect
- iaf-design-e1681f5c42d323051467cf0e: binding-enqueue: Candidate binding requires platform qualification; role: architect
- iaf-design-e3b93bd8cffb12b3a02f604e: binding-consume: Candidate binding requires platform qualification; role: architect
- iaf-design-9a1623d41b796535a8a538ce: binding-deliver: Candidate binding requires platform qualification; role: architect
- iaf-design-88d60d0df23de22372173589: satisfaction-delivery: Review acceptance criterion: A valid order is created only once with its business identity. Mechanism: Proposed path receive → enqueue → consume → deliver; contracts and guarantees to be qualified. Owner: architect Verification: Nominal, rejection, unavailability and lost-response tests, to be defined then executed.; role: architect
- iaf-design-4d1e25128045687d198d0e7f: satisfaction-idempotency: Review acceptance criterion: The expected business behaviour is made explicit with an owner and a verification scenario; no universal duplicate-protection guarantee is assumed. Mechanism: Assumption to be qualified: atomic ERP register by order_id and revision with content comparison. Owner: Fictional ERP owner Verification: Create then lose the response; replay and verify a single creation; reject the same identity with different content.; role: architect
- iaf-design-7f48b3dc9bdf48c8eefa8528: satisfaction-deadline-ms: Review acceptance criterion: Do not exceed 30000 milliseconds end to end according to a documented representative protocol. Mechanism: Proposal: size and instrument the complete path; no measurement result provided. Owner: architect Verification: Do not exceed 30000 milliseconds end to end according to a documented representative protocol.; role: architect
- iaf-design-b12151cf51ecb2ca8e4ce162: satisfaction-peak-per-minute: Review acceptance criterion: Support at least 120 messages per minute at peak according to a documented representative protocol. Mechanism: Proposal: size and instrument the complete path; no measurement result provided. Owner: architect Verification: Support at least 120 messages per minute at peak according to a documented representative protocol.; role: architect
- iaf-design-c2c909df416e42076196f142: option-review: Review proposed option durable-async for: How should the data be routed and the business result returned? Consequences: The choice remains a proposal subject to review of assumptions and guarantees. Revisit when: Change of delay, volume, availability, contract or recipient guarantee.; role: architect
- iaf-design-d963ab10a41592bdc6d70712: question-qualify-execution: Qualify data validation, errors, timeouts, retries, security and evidence on the target. Owner: architect; role: architect
- iaf-design-f7dcc701e93e66a9c8700e63: question-async-result: Qualify persistence before acknowledgement, correlation, return of the result, retries and reconciliation. Owner: architect; role: architect
- iaf-design-7fcf2fdb04b913a0fb8e617f: behavior-declared-timeout_ms: Declared maximum delay for one delivery attempt, in milliseconds? A declaration does not prove that it is applied.; role: architect
- iaf-design-ff44026f2da8904759a5cbd3: behavior-declared-max_attempts: Maximum total number of attempts, first delivery included? A declaration does not prove that it is applied.; role: architect
- iaf-design-e3db9161e3f90c74cb42c539: behavior-declared-correlation_key: Which identity links request, processing and business result? A declaration does not prove that it is applied.; role: architect
- iaf-design-6c57a54750ab696115f5439a: behavior-declared-correlation_owner: Who guarantees the propagation of this identity? A declaration does not prove that it is applied.; role: architect
- iaf-design-f4b5e9ec0fd2bf4290f1e5ea: behavior-declared-reconciliation_owner: Who handles a lost response after a potential write? A declaration does not prove that it is applied.; role: architect
- iaf-design-aabd17bc10d472b934d3ee7a: behavior-declared-reconciliation_strategy: How are success, confirmed absence of effect, conflict and unknown result distinguished? A declaration does not prove that it is applied.; role: architect
- iaf-design-e464f5d534d47b24f13f0114: behavior-declared-success_definition: Which observable signal means business success, beyond a technical receipt? A declaration does not prove that it is applied.; role: architect
- iaf-design-13052143a1a454a182ed4517: behavior-declared-receipt_boundary: When is the acceptance receipt sent to the producer: after_durable_persist or after_business_success? This receipt is not a consumer offset commit. A declaration does not prove that it is applied.; role: architect
- iaf-design-de0824965f7dc3b68b7a7ef3: behavior-declared-retry_delay_ms: Declared fixed delay between attempts, in milliseconds? A declaration does not prove that it is applied.; role: architect
- iaf-design-211491e386f0d30d5ec24b0c: behavior-declared-durability_mechanism: For the asynchronous option, which mechanism is proposed to persist before acknowledgement? A declaration does not prove that it is applied.; role: architect
- iaf-design-14f4a463297a17d8f5f5cc1f: behavior-receipt-boundary: This bounded pattern expects after_durable_persist; another protocol requires another model.; role: architect
- iaf-design-740230d2e9a0bd620932291a: behavior-retry-budget: Qualify the end-to-end delay and the attempt budget.; role: architect
- iaf-design-e077b2ecbf8d47bf86c29804: behavior-semantics-review: Review the guarantees of persistence, business success, correlation and reconciliation. A lost response or an unknown effect leads to reconciliation, not to a blind resend. Durations are design declarations; no runtime measurement provided.; role: architect
- iaf-policy-5f3fdc7b2a0156ed6771dd66: Resolve iaf-policy-5f3fdc7b2a0156ed6771dd66 for this exact dossier revision; role: architect
- iaf-policy-acd0a0a222a50f63ae9949bf: Resolve iaf-policy-acd0a0a222a50f63ae9949bf for this exact dossier revision; role: architect
- iaf-policy-89dcfd7f62dd09acb408bfb6: Resolve iaf-policy-89dcfd7f62dd09acb408bfb6 for this exact dossier revision; role: architect
- iaf-policy-c071669b59c9ada6ae65fc5f: Resolve iaf-policy-c071669b59c9ada6ae65fc5f for this exact dossier revision; role: architect
- iaf-policy-a7ccc6c3c2bf89cfff43d848: Resolve iaf-policy-a7ccc6c3c2bf89cfff43d848 for this exact dossier revision; role: architect
- iaf-policy-d5338fd85edb857c5734da70: Resolve iaf-policy-d5338fd85edb857c5734da70 for this exact dossier revision; role: architect
- iaf-policy-031abe1d0418e1dbcbde1f79: Resolve iaf-policy-031abe1d0418e1dbcbde1f79 for this exact dossier revision; role: architect
- iaf-policy-aa3443f0b70d25e61188988f: Resolve iaf-policy-aa3443f0b70d25e61188988f for this exact dossier revision; role: architect

## Decisions recorded for this run

No decision recorded. The dossier awaits a human review.

Controls apply to the declarations of the dossier, not to an observed deployment.
Reference integrity is checked; it does not prove the authenticity of the sources.
