# Review dossier — Synthetic ERP delivery

> **Scope of this document.** IAF checks the consistency and traceability of declarations (quotations, fingerprints, declared criteria and rules). It makes no architecture judgement: ratings are the author's and no approval follows from them.

Processing status: **Continue**. This status is not a human approval.

Pinned executor: `018ba8425e37ef2b32ffb0c8b697707a26be22218f159215cb18c860d30398c8`.

## Examined references

| Role | Exact reference | Fingerprint |
|---|---|---|
| requirement | IntegrationRequirement/order-delivery@1 | `b6c1b8757f0e2eb0023df7df7657b107445aaf4066807c48750e3af4ad5fcc72` |
| flow | IntegrationFlow/order-delivery@1 | `2c2740361c686c4f5f8f8775273ce09d3fc23f9bcbba8b556ab1c266fbef87d8` |
| context | ArchitectureContext/workato-design@1 | `a79ac8a8c1a6caf43b13ca0e9064389df15f736157078f51a066d04b03ce3802` |

## Controls and analyses

| Rule | Version | Method | Result | Obligation | Justification |
|---|---|---|---|---|---|
| example-advice | 1.0 | assisted | NOT_EVALUATED | optional | Optional AI contribution unavailable; no model result invented |
| example-auth | 1.0 | deterministic | PASS | mandatory | Public exposure requires an authentication declaration in this profile: PASS |
| example-decimal | 1.0 | deterministic | PASS | mandatory | Financial mapping specifies decimal strategy: PASS |
| example-human | 1.0 | human | NOT_APPLICABLE | mandatory | Applicability condition is false |
| example-idempotency | 1.0 | deterministic | PASS | mandatory | Event delivery declares where idempotency is owned: PASS |
| example-platform-null-policy | 1.0 | deterministic | NOT_APPLICABLE | mandatory | Applicability condition is false |
| example-retry | 1.0 | deterministic | PASS | mandatory | This synthetic transport profile does not retry 4xx: PASS |
| example-source | 1.0 | deterministic | PASS | mandatory | Synthetic dossier must cite a source: PASS |

Deterministic coverage: 5/6 rules applicable or of unknown applicability.

Declared AI: none; model: none. Contributions remain advisory.

## Pinned sources

| Source | Declared version | Origin | Classification |
|---|---|---|---|
| SourceSnapshot/example-design@1 | 1 | synthetic://order-delivery/specification | synthetic |
| SourceSnapshot/synthetic-platform-profile@1 | 1 | synthetic://platform-team/camel-profile | synthetic |

## Expected arbitrations

No unresolved mandatory arbitration detected; no approval inferred.

## Decisions recorded for this run

- demo-initial: approve; declared actor: root; assurance: demonstration; DEMONSTRATION ONLY — synthetic approval to exercise immutable history

Controls apply to the declarations of the dossier, not to an observed deployment.
Reference integrity is checked; it does not prove the authenticity of the sources.
