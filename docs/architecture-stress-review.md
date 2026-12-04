[Version française](architecture-stress-review.fr.md)

# v1.10 — Assessing the robustness of an architecture decision

**Scope:** quality of an integration design and of its trade-offs. The
`iaf.decision_stress` module neither builds nor executes flows. It receives a
**set of hypothetical scenarios, explicitly filled in** by a
review preparer; it does not infer their effects from a PowerPoint.

## Method and sources — distinguishing inspiration from implementation

- **Methodological reference source:** Carnegie Mellon University,
  Software Engineering Institute, *Architecture Tradeoff Analysis Method®
  Collection* (description of the method, steps 5–9, quality attribute
  scenarios, sensitivity points and tradeoff points),
  <https://www.sei.cmu.edu/library/architecture-tradeoff-analysis-method-collection/>.
  Consulted on **6 November 2026**. **IAF interpretation:** qualitative
  scenarios make it possible to probe the robustness of competing choices.
  **Limit:** IAF carries out neither the complete ATAM process nor its collaborative
  prioritisation with identified stakeholders; it does not use
  the terms “confirmed ATAM point” or “quantified risk”.
- **Complementary source:** Microsoft, *What is the Azure Well-Architected
  Framework?*, <https://learn.microsoft.com/en-us/azure/well-architected/what-is-well-architected-framework>,
  consulted on 6 November 2026. **Interpretation:** trade-offs are
  contextual to business objectives and quality dimensions. **Limit:**
  this framework describes Azure workloads and does **not** become an
  enterprise policy or a universal obligation.
- **Source of the examples’ ratings:** authors of the synthetic fixtures;
  `favorable`, `unfavorable` or `uncertain` states not verified by an independent
  architecture team. There is no automatic business answer.

## Input contract

`architecture-stress-cases/0.1` (schema can be generated with `python -m iaf schemas`)
contains: `id`, `classification`, `decision_request_sha256`, `scenarios[]`.
Each scenario comprises:

- `id`, `title`, `trigger`, `owner` and non-empty `hypotheses`;
- `affected_criterion_ids`: dossier criteria actually impacted according to
  the scenario’s author;
- `effects[]`: **one rating and one justification for each
  alternative × impacted criterion pair**. A forgotten option, even a non-preferred one,
  invalidates the whole review.

A different fingerprint, a divergent classification level, an unknown
identifier, a duplicate, a missing cell or an undeclared field is rejected.
The constraints limit the dossier to 20 scenarios, each with at most 30 criteria.

## Reproducible trial and outputs

```bash
python -m iaf evaluate-decision \
  --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --stress examples/stress/synthetic-order-stress.json \
  --output ../scenario-review

python -m tools.check_stress_corpus \
  --corpus examples/stress/synthetic-architecture-corpus.json \
  --output ../stress-oracles.json
```

The review folder contains `DECISION-REVIEW.md`, `STRESS-REVIEW.md`,
`ADR-DRAFT.md`, `result.json`. The report describes potential conflicts
on `mandatory` criteria, unknowns and documentary status; it distinguishes
conflicts **already declared in the baseline** from those **introduced by hypothesis**.
Sensitivities list the state changes between baseline and scenario.
Opposing trade-offs only concern two **negotiable** criteria and
**two alternatives** carrying opposite `favorable` / `unfavorable` declarations.
The `uncertain` state is not used as an intermediate value.

`review_tasks` links the risk or gap to the scenario, the alternative, the
criterion, the originating requirement, the control, the **declared** owner and
the review question. Exposure per alternative is an **inventory of
scenarios, never a score**. `HUMAN_SCENARIO_REVIEW_REQUIRED` is not a
compliance verdict. A return code `0` indicates **technical** success of
the generation, and does not qualify the architecture.

The corpus of 4 cases (EDI/ERP, stock/events, file transfer, agent with
business write) contains **20 written expectations**. A `MATCH` means
that the software reproduces the test expectations, **not** that the architecture is
approved by two distinct experts.

## Explicitly displayed non-coverage

The v1.9 contextual rules are **not** recomputed if the scenario
changes their input variables. Dependencies between criteria are not
inferred. The document’s claims are not reinterpreted within the
scenario, the effects remaining hypothetical. New
scenarios, evidence or observations must be produced and a new review obtained before
concluding on an architecture. Studio keeps its existing form;
the new tool is available through CLI/CI in this version.

## Confidentiality and authority

CI uses only the fictitious fixtures; `internal` and
`restricted` dossiers stay out of Git repositories. No identity is authenticated
by the `owner` field. External recommendations are not internal
policies, and a tool can record a human decision only through
the intended governance mechanism, distinct from this assessment.
