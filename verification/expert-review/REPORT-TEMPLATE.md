# IAF — External blind review of the synthetic architecture benchmark: report

> **Rule.** No claim about IAF analysis quality — in this report, the README, release notes, slides or
> posts — before **at least two independent blind reviews on at least three common cases** are in, i.e.
> before `CAMPAIGN-METRICS.json` shows `"publication_gate": "PUBLISHABLE"`. Until then this report may
> only describe the campaign status ("N reviews received, not yet publishable").
> Protocol: [docs/expert-review-protocol.md](../../docs/expert-review-protocol.md#part-2--blind-review-of-the-architecture-benchmark).

Copy this file to `verification/expert-review/REPORT-<YYYY-MM-DD>.md` and replace every `<...>`.
Publish only what every reviewer agreed to (attribution `ANONYMOUS` → reviewer slot only).

## 1. Status

| Item | Value |
|---|---|
| Publication gate (`CAMPAIGN-METRICS.json` → `summary.publication_gate`) | `<PUBLISHABLE / NOT_PUBLISHABLE>` |
| Distinct blind independent reviewers | `<n>` |
| Cases with two or more blind independent reviews | `<n>` of 6 |
| Phase-B records missing | `<n>` |
| Period (kit sent → last phase-B record) | `<date> → <date>` |

If the gate is `NOT_PUBLISHABLE`, stop here: publish sections 1 and 2 only.

## 2. What was reviewed, by whom, how

| Item | Value |
|---|---|
| Cases | 6 synthetic cases of `examples/architecture_benchmark`, written by the IAF maintainer (not independent) |
| Kit | `iaf-blind-review-kit.zip`, SHA-256 `<sha256>`; built with IAF `<version>` |
| IAF version analysed (`BLIND-RECEIPT.json` → `iaf_version`) | `<version>` |
| IAF result digests per case | `<from BLIND-RECEIPT.json>` |
| Procedure | phase A blind (no IAF output), receipt with SHA-256, then phase B matching; tampering checks passed |
| Late or transcribed phase-A records | `<none / list, with the reviewer's confirmation>` |

| Reviewer slot | Attribution | Role / experience (as declared) | Cases reviewed | Minutes (total) |
|---|---|---|---|---|
| R1 | `<ANONYMOUS / name>` | `<...>` | `<case ids>` | `<n>` |
| R2 | `<...>` | `<...>` | `<...>` | `<n>` |

Independence and identity are **declared**, not authenticated. State any link between a reviewer and the maintainer.

## 3. Concordance per case (from `CAMPAIGN-METRICS.md`)

| Case | Reviewer | Recall | Precision | Relevant not raised | Omissions | False positives |
|---|---|---|---|---|---|---|
| `<case>` | R1 | `<x>` | `<x>` | `<n>` | `<n>` | `<n>` |

Mean recall `<x>`, mean precision `<x>` (blind independent records only; small synthetic sample).

## 4. Omissions — reviewer findings no IAF item matched

List **every** omission, blocking and major first.

| Case | Reviewer | Severity | Finding (as written by the reviewer) |
|---|---|---|---|
| `<case>` | `<R1>` | `<blocking>` | `<...>` |

## 5. False positives — IAF items judged not relevant

| Case | IAF item | Judged not relevant by | All reviewers agree |
|---|---|---|---|
| `<case>` | `<item key>` | `<R1, R2>` | `<yes / no>` |

## 6. Agreement between reviewers

| Reviewers | Cases | Relevance pairs | Relevance agreement | Relevance kappa | Verdict pairs | Verdict agreement | Verdict kappa |
|---|---|---|---|---|---|---|---|
| R1 / R2 | `<n>` | `<n>` | `<x>` | `<x / None>` | `<n>` | `<x>` | `<x / None>` |

Disagreements worth reading (verdicts or relevance), with each reviewer's rationale: `<...>`

## 7. Limits (keep all of them)

- Six small synthetic cases written by the maintainer; results do not generalise to real dossiers.
- Matches and relevance are human judgements made after seeing IAF output (phase B); only phase A is blind.
- Reviewer identity and independence are declared, not authenticated.
- IAF gives no verdict per option; verdict agreement is between reviewers only.
- Kappa is undefined when both reviewers use a single label; small samples make it unstable.

## 8. What changes in IAF because of this review

| Finding | Action | Issue / commit |
|---|---|---|
| `<omission or false positive>` | `<rule, knowledge source or engine change; or "no change, because ...">` | `<ref>` |

## 9. Allowed wording (only when the gate is `PUBLISHABLE`)

"On <n> synthetic cases reviewed blind by <k> external architects, IAF items matched <x> of the reviewers'
findings (mean recall) and <y> of IAF items were judged relevant (mean precision); <o> reviewer findings
were missed and <f> IAF items were judged not relevant. Details and limits: <link>."

Never write "validated", "accurate" or "approved by experts".
