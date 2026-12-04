[Version française](expert-review-protocol.fr.md)

# IAF — Expert review protocol

This page has two parts: the assessment of **contextual rules** by architects (since v1.9), and
the **blind review of the architecture benchmark** by external architects (kit, analysis runbook and
publication rule, since v1.27). Neither has been carried out with real reviewers yet.

# Part 1 — Architect assessment of contextual rules (v1.9)

## Two separate measures

1. **Software non-regression**: hand-annotated synthetic examples, with no independent involvement. IAF compares the states `APPLICABLE`, `NOT_APPLICABLE`, `UNDETERMINED`. Agreement only measures the stability of the logic against the test set’s expectations.
2. **Expert assessment**: two distinct architects individually examine the applicability of each rule to each context, cite the constraints and argue their answers **before** seeing the engine’s verdict. The report then reconciles the opinions and divergences. IAF can neither authenticate the people nor prove their independence; the governance procedure must do so.

## Create the package to be reviewed

```bash
python -m iaf evaluate-rule-corpus \
  --rulebook examples/contextual/synthetic-rulebook.json \
  --cases examples/contextual/synthetic-corpus.json \
  --output ../v19-corpus-review
```

The report gives the **9 cases / 54 pairs** of the fictitious set. `EXPERT-REVIEW-FORM.md` and `EXPERT-LABELS-TEMPLATE.json` serve as form and data-entry template. The form is read-only for the people asked to give an opinion; its existence does not mean that an expert has answered.

If opinions are received, record them separately in a `contextual-expert-labels/0.1` file, linked by `corpus_sha256`, then pass `--labels <file>`. Each one includes `case_id`, `rule_id`, `reviewer_id`, `reviewed_on`, `applicability` and a non-empty `rationale`. The report describes the pairs with fewer than two opinions, the declared consensus and the unresolved disagreements. It presents **no** result as an architecture approval.

## Recommended method

- Keep the case statements neutral; present the assessors with the need, the constraints and the source documentation, not the engine’s output.
- Avoid having the same person control the cases, the synthetic expectations and the expert opinions at the same time.
- Collect at least two opinions per rule/case pair; separate the **applicability** judgement from the **compliance** judgement.
- Examine false positives (“rule applied out of context”), false negatives and `UNDETERMINED` states before widening the catalogue.
- Freeze the versions of the engine, corpus, rules and sources; review the results if a context condition changes.
- Keep customer dossiers and named opinions in an authorised space, outside the public repository.

## What is demonstrated in this release

The Python tests and the synthetic corpus expectations pass. **No real independent opinion is included**; it would be incorrect to claim expert validation at this stage.

# Part 2 — Blind review of the architecture benchmark

Goal (remediation lot 7, finding T-C11): have **at least two external architects** review **at least
three common synthetic cases** of `examples/architecture_benchmark` blind, then publish concordance,
omissions and false positives. **No claim about IAF analysis quality is communicated before that.**

## Build and send the kit

```bash
PYTHONPATH=. python tools/make_blind_review_kit.py \
  --manifest examples/architecture_benchmark/manifest.json \
  --output ../iaf-blind-review-kit.zip \
  --deadline "2026-12-15" --contact "Your name <you@example.org>"   # both optional; placeholders otherwise
```

The ZIP is reproducible byte for byte (same inputs and parameters, same SHA-256). It contains
`START-HERE.md` and `START-HERE.fr.md` (time per case, what to return, confidentiality, attribution,
deadline), `EXPERT-BRIEFS.json` (requirements, steps, unknowns, question, alternatives with neutral
labels `option-a`/`option-b`, scope and design facts), the six synthetic PPTX sources, the fictional
policy pack, `EXPERT-REVIEW-FORM.md` (and `.fr.md`), `returns/R1..R3/<case>.record.json` (blank
`expert-review-record/0.1`, one per case and reviewer slot) and `SHA256SUMS.txt`.

It contains no benchmark expectation, score, assessment, decision rating, authored option id or IAF
output: `tests/test_blind_review_kit.py` unzips it (including the PPTX parts) and fails on any
expected value, selector, rationale, non-source input pin, IAF result digest or IAF item.

Send the same ZIP to each reviewer with a distinct slot (`R1`, `R2`, `R3`). Keep the
correspondence slot → person outside the repository.

## Two phases, so that nobody sees IAF output before judging

| Phase | Reviewer does | Reviewer returns |
|---|---|---|
| A — blind | reviews each case from the material only: verdict per option, preferred option, findings with severity and evidence | the filled form (Markdown) and `returns/<slot>/<case>.record.json` (JSON) |
| B — matching | after every phase-A record is received and fingerprinted, receives one matching sheet per case listing the IAF items; marks which items match each finding and whether each item is relevant | the pinned record with `matched_iaf_items` and `iaf_item_judgements` filled; nothing else may change |

Phase B starts **only when all phase-A records are in** (or the deadline has passed), so that a
reviewer who has seen IAF output cannot influence one who has not. A phase-A record arriving later
is counted only if the reviewer confirms they saw no IAF output; say so in the report.

## After the reviews come back

Work outside the repository; records carry reviewers' declarations.

1. **File what you received.** One folder per slot: `received/R1/<case>.record.json`, ... If a
   reviewer sent only the Markdown form, transcribe it into their blank record and have them confirm
   it before going on. Each record must have every `TO_FILL` and `YYYY-MM-DD` replaced.
2. **Receipt, IAF run, phase-B material.**

   ```bash
   PYTHONPATH=. python tools/analyze_expert_reviews.py prepare \
     --manifest examples/architecture_benchmark/manifest.json \
     --submissions ../review/received --output ../review/work
   ```

   This refuses any record that references IAF items, is pinned to an IAF result, still holds a
   placeholder or names an unknown option. It writes `work/BLIND-RECEIPT.json` (SHA-256 of each
   blind record, IAF version, IAF result digest per case: send each reviewer their hashes as
   acknowledgement), `work/iaf/<case>/result.json`, `work/OPTION-KEY.json` (neutral label → authored
   option id; never send it before phase A is closed) and, per reviewer, `work/phase-b/<slot>/<case>.record.json`
   (pinned) and `<case>.MATCHING-SHEET.md`.
3. **Send each reviewer only `work/phase-b/<slot>/`.** They fill `matched_iaf_items` per finding and one
   `iaf_item_judgements` entry per IAF item (`relevant` true/false, short comment).
4. **Analyse.**

   ```bash
   PYTHONPATH=. python tools/analyze_expert_reviews.py analyze \
     --manifest examples/architecture_benchmark/manifest.json \
     --workdir ../review/work --completed ../review/completed --output ../review/report
   ```

   It re-checks the blind receipt (a blind file edited afterwards → `EXPERT_TAMPERED`), re-runs IAF and
   refuses a different result (`EXPERT_STALE`: analyse with the IAF version named in the receipt), refuses
   a phase-B record whose findings, verdicts or declarations changed (`EXPERT_TAMPERED`), then writes
   `CAMPAIGN-METRICS.json`, `CAMPAIGN-METRICS.md` and `EXPERT-METRICS-<case>.md`.
5. **Fill** [`verification/expert-review/REPORT-TEMPLATE.md`](../verification/expert-review/REPORT-TEMPLATE.md)
   from `CAMPAIGN-METRICS.md`.

The same IAF results and per-case metrics can be produced with the public CLI (what `prepare` and
`analyze` do; the test suite checks that the result digests are identical):

```bash
B=examples/architecture_benchmark; C=$B/cases/sap-synchronous-order
python -m iaf evaluate-decision --source $C/source.pptx --assessment $C/assessment.json --file $C/decision.json \
  --org-pack $B/organization-pack.json --org-context $C/organization-context.json --org-source-root $B \
  --style erp-sync-api --output ../review/cli/sap-synchronous-order
python -m iaf expert-metrics --result ../review/cli/sap-synchronous-order/result.json \
  --record ../review/completed/R1/sap-synchronous-order.record.json \
  --record ../review/completed/R2/sap-synchronous-order.record.json --output ../review/metrics/sap-synchronous-order
```

| Case | `--style` |
|---|---|
| `sap-synchronous-order` | `erp-sync-api` |
| `event-fanout` | `event-fanout` |
| `esb-to-ipaas` | `esb-ipaas-migration` |
| `transco-governance` | `reference-data-transco` |
| `agentic-erp-write` | `agentic-tooling` |
| `edi-cross-boundary` | `b2b-file-edi` |

## What is measured

All counts come from human judgements recorded in phase B; the software counts, it does not grade.
Only records declared blind **and** independent enter the figures.

| Measure | Definition |
|---|---|
| Concordance — recall | reviewer findings matched by at least one IAF item / reviewer findings |
| Concordance — precision | IAF items judged relevant / IAF items judged |
| Omission | a reviewer finding that no IAF item matches (listed with its severity) |
| False positive | an IAF item a reviewer judged not relevant (flagged when all reviewers of the case agree) |
| Relevant not raised | IAF items judged relevant that match none of the reviewer's findings |
| Inter-reviewer agreement | percent agreement and Cohen's kappa between two reviewers, on the relevance of the IAF items both judged and on their option verdicts (pooled across cases); same preferred option per case. Kappa is reported as `None` when it is undefined (no pairs, or both reviewers used one single label) |

IAF gives no verdict per option (`architectural_validity` stays `NOT_DECIDED`), so verdict agreement
is between reviewers only. Each reference control that is not addressed is listed once among the IAF
items, as `reference:<control id>` (before v1.28.1 it also appeared as an open point).

## Publication rule

`CAMPAIGN-METRICS` carries `publication_gate`: `PUBLISHABLE` only when **at least two distinct
reviewers, each declared blind and independent, have reviewed the same three cases or more**;
otherwise `NOT_PUBLISHABLE`. Until then, publish nothing that reads as a measure of IAF analysis quality
(no recall, precision or "agrees with experts" statement in README, slides, posts or release notes).
Even when publishable, report the sample size, the synthetic nature of the cases, who authored them,
reviewer attribution as each reviewer chose (`ANONYMOUS` → slot only), every omission and every false
positive, and the disagreements between reviewers.
