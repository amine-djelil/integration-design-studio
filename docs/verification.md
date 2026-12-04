[Version française](verification.fr.md)

# Verification of version 1.0.0

The Studio delivery adds tests for the subset of contracts and mappings,
the project service, the HTTP API, decision blocking, backups and
interrupted saves. See [studio-release.md](studio-release.md).
The delivery logs are provided in verification/ of the archive.
The sections below keep the explanations of the core verifications.

# Version verification

## Version 0.5.0

206 tests passed locally on Python 3.12/Linux, including 36 behavior tests.
The five demonstrations demo, design-demo, review-demo, guide-demo and behavior-demo
were run. The last one verifies sixteen invariants and produces eleven traces
of synthetic scenarios, without ERP calls, payload validation or time measurement.
Syntax, fixtures and schemas were checked. The wheel was built
and installed offline, then the guide-demo and behavior-demo demonstrations
were run from the installed package, outside the source folder.

The evidence is in evidence/behavior-v0.5. It also covers replay and
transfer of the new artifacts, preservation of the need and behavior when
the target changes, blocking of an inconsistent budget, the distinction between technical
receipt and business outcome, lost responses and bounded retries. No
real approval or platform or LLM execution is attested. Remote CI
and Windows/macOS systems are not qualified in this session.

## Version 0.3.0

142 tests passed locally on Python 3.12/Linux. Syntax, whitespace,
schema and fixture checks: passed. Demonstrations demo, design-demo and
review-demo run; their summaries and the test output are in
evidence/review-v0.3. The last exercise verifies twelve invariants of the unified
path, including refusal to approve an incomplete dossier, the impossibility of
bypassing its controls with a minimal rule set, the preservation of
historical documents and re-examination after an option change.

The tests also cover empty, stale or modified forms, consistency
of the canonical context with the frozen profile, missing context selectors,
mechanism references, incomplete comparison criteria and the
CLI path revision → form → demonstration decision → status.

All decisions executed in these exercises carry the
demonstration assurance. No real business approval, no platform execution
and no LLM call. CI is updated but not run on GitHub in this
session. The Windows and macOS platforms are not qualified here.

The historical evidence below describes its original version, not the
current number of tests. See remaining-work.md for capabilities not delivered.

## Version 0.1.0

Completion date: 31 October 2026. The detailed evidence is in `evidence/`.
This version is complete for the local design/review scope specified here;
it does not claim to complete the production vision of the article.

## Handover dossier criteria

| Requirement | Implementation | Evidence |
|---|---|---|
| Five canonical objects | Distinct schemas and revisions | ContractTests and StoreTests |
| Three exchanges between layers | Dossier, result, arbitration | tests of types and boundaries |
| Mandatory contract/version/link | Refusal before consumption | unknown_content, schema_version, hidden_reference, missing_reference |
| Immutable history | New revision and old content preserved | new_revision_preserves_old_bytes |
| No inheritance of approval | Comparison of exact revisions | new_flow_revision_is_not_covered |
| Contextualized rules | Explicit conditions and unknowns | nonpublic, unknown_applicability, financial_profile |
| Federated sources and rules | Two distinct owners, snapshots | successful_federation and source_update |
| Conflict without implicit arbitration | Refusal of contradictory identifiers | conflicting_independent_rules |
| Meaningful analysis | Source, declared authentication, idempotency, retry and decimals | complete_without_ai and negative cases |
| Optional AI | NoAI and advisory import | ProviderTests and mandatory_assisted_rule |
| Non-bypassable controls | Recomputation of results, refusal of illegitimate opinion | validation_recomputes, provider_cannot_override |
| Ordinary human arbitration | Resolutions distinct from exceptions | human_arbitration_can_be_resolved_without_exception |
| Limited exceptions | Explicitly listed waivable rules | nonwaivable, exceptions_incomplete |
| Authority and justification | Local account, role, rationale | unauthorized_actor, rationale_required, revoked_local_role |
| Indirect impact | Graph Run → analyses/rules/sources | indirect_source_impact, new_rule_revision |
| Deterministic replay | Snapshots and executor fingerprint | replay_pinned_inputs, engine_change |
| Dossier transfer | Self-contained bundle and atomic import | BundleTests and installed demonstration |
| Reports | View of facts, results, arbitrations and decisions | report_exposes_limits |
| Command line | Real path in a subprocess, paths with spaces | CliTests |
| Distributable project | Wheel built and installed outside the source folder | installed-package.json and install.txt |

## Observed results

85 tests pass locally on Python 3.12/Linux. Syntax and
consistency check of fixtures and schemas: passed. Seven demonstration scenarios pass:
nominal Continue; Blocked without authentication; Continue after correction;
Partial with unknown context; Partial before resolution of the human question;
Continue with a simulated assistant opinion; Continue in a second declared
platform context. A demonstration decision resolves the human question without
modifying the historical assessment or treating it as an exception.

Running the installed package reproduces these modes and has the same functional
fingerprint as the source. Bundles are re-imported and all Runs replayed.
A change to a source flags a decision through an indirect dependency without modifying it.

## Scope of the evidence

None of these tests is an observation of a Workato job, a Camel route or a
remote model call. Platform contexts and assistant contributions
are synthetic. The demonstrated portability concerns the dossier and its contracts,
not native deployment of flows. The delivered decisions are marked demonstration.
The local authority tests do not qualify an enterprise identity federation.
The GitHub workflow is provided; its remote execution and branch protections
are not attested. Windows and macOS are not tested in this session.

## Changes needed before enterprise use

Plug in a verifiable identity and rights, qualify platform profiles
on real accounts, have rules approved by their owners, define retention and
confidentiality of snapshots, and establish a schema migration protocol.
These topics are explicitly outside the qualified scope of this local version.
