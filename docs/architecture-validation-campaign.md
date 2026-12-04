[Version française](architecture-validation-campaign.fr.md)

# Architecture validation campaign — IAF v1.15

## Objective and what this is **not**

Reproduce architectural review controls on **six fully fictional dossiers** with different engineering constraints. All expectations were written and checked by the **maintainer**, not by independent reviewers. The 39/39 benchmark score establishes agreement with those synthetic assertions; it **does not** measure architectural correctness, semantic accuracy or production fitness.

There is no automatic choice of a winner, compliance approval or authentication of enterprise policies. No target-platform integration implementation is needed or assessed.

## Scope and controls

| Case | Architectural question | Important controls |
|---|---|---|
| SAP synchronous orders | What does success mean after a lost response? | Contradictory idempotency declarations; source-bound errors; fictional business identity obligation |
| Eventing / fan-out | How do independent consumers receive an event? | Pub-sub vs sequential call; missing ordering contract; scoped fan-out policy |
| ESB to iPaaS | Who owns functional validation? | Technical mapping vs business rule; missing regression evidence; ownership policy |
| Transcodification | Where is the authoritative code mapping? | Source of truth, approval workflow, execution cache and organization scope |
| AI agent orchestration | Is autonomous ERP write permitted? | Missing authorization, tool boundaries and explicit approval gate |
| B2B EDI | Does MFT at the partner contradict API at the enterprise boundary? | No false conflict across boundaries, missing ACK, secrets storage |

Input consists of six synthetic PPTX decks, pinned JSON assessments and choices, plus a **fictional** organization policy pack containing six scope-guarded mandatory rules and an unenforceable proposed policy. Every case evaluates **both alternatives**. The contracts preserve the exact document/policy SHA-256. Human-authored assessment values remain declarations, not architecture verdicts.

## Run

From the root of the source archive:

```bash
python -m iaf benchmark-architectures \
  --manifest examples/architecture_benchmark/manifest.json \
  --output /tmp/iaf-architecture-benchmark
```

The command creates `result.json`, `BENCHMARK-REPORT.md`, `EXPERT-REVIEW-FORM.md` and a ratings-free `EXPERT-BRIEFS.json`. It exits `0` if all maintainer assertions match, `3` on mismatch, and `4` on an invalid or stale source. It never invokes an external LLM/API. CI uses synthetic data only.

Optional rebuilding of sources requires `python-pptx` as a **developer** dependency and an explicit removal of the fixture output directory before regeneration. Rebuilt archives get new SHA-256 values and require reviewing the expectations before committing.

## Produce a blind review packet

```bash
python tools/make_blind_review_kit.py \
  --manifest examples/architecture_benchmark/manifest.json \
  --output /tmp/iaf-independent-review-blind.zip
```

The blind ZIP contains START-HERE (English and French), the six synthetic source PPTX files,
the fictional organization rules, a requirements/alternatives/context view with **no authored
ratings** and **neutral option labels** (`option-a`, `option-b`, order fixed by SHA-256), the review
form (English and French) and one blank `expert-review-record/0.1` per case and reviewer slot.
It excludes `manifest.json`, benchmark expected values, decision ratings, assessments and IAF
outputs; `tests/test_blind_review_kit.py` unzips it and fails on any of them. The ZIP is
byte-for-byte reproducible (entry dates come from the pinned inputs). The full benchmark ZIP
should not be supplied to blind reviewers. The two-phase procedure, the analysis commands and
the publication rule are in the [expert review protocol](expert-review-protocol.md#part-2--blind-review-of-the-architecture-benchmark).

## Independent review protocol (not yet performed)

1. Give two **distinct** architects the sources, requirements, alternatives and policy pack **without** IAF results or the maintainer's expected answers. Keep responses separate until both are submitted.
2. Each assesses business adequacy, boundaries, data/contract handling, reliability, security, organization applicability and open decisions. Every finding cites the relevant source and states its confidence.
3. Compare their findings; adjudicate disagreements with the relevant domain/organization owners. Preserve missing facts as unknown rather than guessing.
4. Only then calculate issue-detection recall and precision, false positive rates, missed mandatory policies, calibration of uncertainty and review completeness. Report the sample size and non-independence of any reviewer.
5. Repeat after any changes to the engine or policies; pin all source and decision revisions.

## Source boundaries

Public **conceptual guidance** is referenced for design discussions and is **not** automatically organizationally binding. The fictional organization policy pack is clearly labeled and has no real approval authority.

- Enterprise Integration Patterns: [Request-Reply](https://www.enterpriseintegrationpatterns.com/patterns/messaging/RequestReply.html), [Publish-Subscribe](https://www.enterpriseintegrationpatterns.com/patterns/messaging/PublishSubscribeChannel.html), [Content-Based Router](https://www.enterpriseintegrationpatterns.com/patterns/messaging/ContentBasedRouter.html).
- Microsoft Azure Architecture Center: [Asynchronous Request-Reply](https://learn.microsoft.com/en-us/azure/architecture/patterns/async-request-reply), [Queue-Based Load Leveling](https://learn.microsoft.com/en-us/azure/architecture/patterns/queue-based-load-leveling).
- SAP Help Portal: [APIs on SAP Business Accelerator Hub](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2628c891a3a04f05a293c7ca5d23e4b6/1e60f14bdc224c2c975c8fa8bcfd7f3f.html).
- OWASP: [Excessive Agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/), [Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet).

## Restricted real-world pilot (separate, never committed)

The previously supplied restricted client PowerPoint was re-read locally in restricted mode using its existing human-curated evidence assessment. **17/19** citations were text-verified; the remaining two require visual/manual review. The ten architectural control questions produced **nine evidence gaps and one source-unverified** control; no human architecture approval is established. No customer document, extracted quote, or restricted report is included in the public source/fixture archive.

## Product gaps demonstrated by the campaign

- Facts still require curation; the engine does not reliably interpret all slide diagrams or visuals.
- The assessment of options is declared by a human or bounded LLM contribution; IAF doesn't independently establish its architectural soundness.
- The adoption and signature of organizational rules/ADR exceptions are not authenticated.
- The case suite is small and contains only authored negative examples; independent false-negative analysis remains outstanding.

These are **accuracy and governance gaps**, not missing integration executors.
