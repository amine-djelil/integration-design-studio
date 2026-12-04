[Version française](design-workflow.fr.md)

# Designing from a technology-independent need

This document describes step 0.2.0. Since 0.3.0, the detailed controls are linked
to the review workflow and decisions can target the exact design. The sections
below stating that this link is still to be made are historical; the current
instructions and limits are in unified-design-review.md.

This version 0.2.0 adds an experimental design proposal path.
The main input is the need, not a legacy ESB configuration. A migration
can enrich the dossier through an adapter, without imposing its concepts on the model.
No organization's internal tooling or organization rules are modified or copied.

## One-command trial

From the extracted root, Python 3.10 or later, with no installation or API key:

```bash
python -m iaf design-demo --output ../essai-design
```

The output folder must be new. The command creates three variants of the same
synthetic need: an illustrative Workato view, an illustrative Boomi view and
a view enriched with synthetic observations. Read RESULTATS.md and summary.json,
then the DESIGN.md of each variant. The JSON files allow comparing the exact
data. The trial includes eleven verified invariants and an export/re-import of the dossier.

The Workato and Boomi names identify design views. The implementation
labels are not vendor specifications, capabilities remain
unknown and no importable recipe or process is produced. No tenant
access or LLM call. Preservation of intent is demonstrated on this example,
not execution compatibility, nor a measured productivity gain.

## Producing your first design

Copy examples/design/need.json and replace its data. The need describes:

- objective, requirements and acceptance criteria;
- participating systems and roles;
- versioned references to contracts, with fingerprint;
- intentional steps and partial order, without recipe or half-flow;
- constraints and open questions, with owner.

The example contract order-contract.json is educational, not an SAP contract.
Its fingerprint is computed on the canonical UTF-8 JSON, without whitespace, keys sorted,
not on the indented file. In general the tool keeps the declared fingerprint of an
external contract; it does not download its content to establish its validity.

```bash
python -m iaf design --need examples/design/need.json --profile examples/design/workato.json --classification synthetic --output ../mon-design
python -m iaf design-verify --file ../mon-design/design.json
```

The design command returns 2 for a Partial proposal and 3 if a control
blocks. This does not mean a write failure. design-verify returns 0 if the
recomputation from the frozen inputs is identical; it does not validate the business.
The default classification is internal. Use synthetic only for
genuinely synthetic data. The bundle contains the sources in clear text.

## Adding existing assets through an optional adapter

The core expects only the neutral format source-evidence/0.1. Another tool
can produce this contract directly, whatever its technology.

The first adapter (migration-plan) reads a target-design.json export produced by a legacy ESB
migration tool. It does not read legacy ESB repositories directly, does not rerun any migration and accepts only
the supported export form 1.0. This bridge was also tried locally
on a synthetic build plan from such a tool; both operations were
retained. This does not qualify all exports or all legacy ESB behaviors.

```bash
python -m iaf source-import --adapter migration-plan --file examples/design/migration-plan.synthetic.json --output ../observations.json
python -m iaf design --need examples/design/need.json --observations ../observations.json --profile examples/design/workato.json --classification synthetic --output ../design-migration
```

The adapter keeps the complete export, its fingerprint and the observed operations.
The need remains mandatory: the tool does not invent the business objective from the
code. A reconciliation question is added. No oracle has established
equivalence. The published fixture is hand-written and explicitly synthetic.

## Separation of responsibilities

| Element | Location | Dependency |
|---|---|---|
| Need and common contract | design_contracts.py | No vendor or organization |
| Proposal and controls | design.py | Common model and existing storage |
| Migration-plan export adapter | design_adapters.py | Specific migration-plan export format |
| Candidate implementation | Explicit JSON profile | Chosen target |
| Organization policy | organization_rules of the profile | Explicitly selected organization |

The business constraints of the need are not implicit organization rules.
The profile's policies are kept, but not evaluated automatically without
an appropriate evaluator. They remain NOT_EVALUATED. The provided profiles have
none. Dependencies support acyclic graphs; loops must
be qualified and are not silently flattened.

## Decisions and integrity

Each proposal keeps the need unchanged, the profile and the observations.
The decision_basis_sha256 covers these inputs and the executor's fingerprint. A
new target creates a new review basis, without inheriting an approval.
States, unknowns and results remain distinct. No supported state declared
by a profile produces execution evidence.

The workspace contains the canonical 1.0 objects and the pinned structured
snapshots. design-verify verifies transitive integrity, lineage to the dossier,
the archived proposal and the recomputed result. A change of executor can
invalidate replay: keep the project version used.

There is not yet an approval command for the experimental design nor a
conversion of its findings to AnalysisResult and ArbitrationRequest. The old
review workflow is kept for its 1.0 objects; it does not approve the bindings
proposed here. The next increment must link these detailed findings to that workflow,
then qualify real technology profiles on their evidence.
