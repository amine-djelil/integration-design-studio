# Review dossier — Arbitrage attendu

> **Scope of this document.** IAF checks the consistency and traceability of declarations (quotations, fingerprints, declared criteria and rules). It makes no architecture judgement: ratings are the author's and no approval follows from them.

Processing status: **Partial**. This status is not a human approval.

Pinned executor: `018ba8425e37ef2b32ffb0c8b697707a26be22218f159215cb18c860d30398c8`.

## Examined references

| Role | Exact reference | Fingerprint |
|---|---|---|
| requirement | IntegrationRequirement/order-delivery@1 | `b6c1b8757f0e2eb0023df7df7657b107445aaf4066807c48750e3af4ad5fcc72` |
| flow | IntegrationFlow/order-delivery@3 | `2acf618a912d219cf2f4780368f69854bdec0a47b1ee7e230235f4a5df9de0e9` |
| context | ArchitectureContext/regulated@1 | `0651b80ffb8bfd0cd3e9aa1af70222fa8ab42598710134da1d6962f49cb9786a` |

## Controls and analyses

| Rule | Version | Method | Result | Obligation | Justification |
|---|---|---|---|---|---|
| example-advice | 1.0 | assisted | NOT_EVALUATED | optional | Optional AI contribution unavailable; no model result invented |
| example-auth | 1.0 | deterministic | PASS | mandatory | Public exposure requires an authentication declaration in this profile: PASS |
| example-decimal | 1.0 | deterministic | PASS | mandatory | Financial mapping specifies decimal strategy: PASS |
| example-human | 1.0 | human | NOT_EVALUATED | mandatory | Explicit human arbitration required: Synthetic regulated context needs a human architecture judgment |
| example-idempotency | 1.0 | deterministic | PASS | mandatory | Event delivery declares where idempotency is owned: PASS |
| example-platform-null-policy | 1.0 | deterministic | NOT_APPLICABLE | mandatory | Applicability condition is false |
| example-retry | 1.0 | deterministic | PASS | mandatory | This synthetic transport profile does not retry 4xx: PASS |
| example-source | 1.0 | deterministic | PASS | mandatory | Synthetic dossier must cite a source: PASS |

Deterministic coverage: 5/7 rules applicable or of unknown applicability.

Declared AI: none; model: none. Contributions remain advisory.

## Pinned sources

| Source | Declared version | Origin | Classification |
|---|---|---|---|
| SourceSnapshot/example-design@1 | 1 | synthetic://order-delivery/specification | synthetic |
| SourceSnapshot/synthetic-platform-profile@1 | 1 | synthetic://platform-team/camel-profile | synthetic |

## Expected arbitrations

- example-human: Resolve example-human for this exact dossier revision; role: architect

## Decisions recorded for this run

- demo-human-resolved: approve; declared actor: root; assurance: demonstration; DEMONSTRATION ONLY — ordinary human arbitration is distinct from a waiver
  - Resolved arbitration example-human: Synthetic explicit assessment of the regulated scenario

Controls apply to the declarations of the dossier, not to an observed deployment.
Reference integrity is checked; it does not prove the authenticity of the sources.
