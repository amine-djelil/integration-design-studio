# AI-Augmented Integration Architecture Framework (IAF Studio)

**Version 1.19.0 · English documentation · Local-first review, provenance and governance of integration architecture dossiers, backed by ingested knowledge**

[Français — README](README-v1.19.2.md) · [English documentation index](../README.md) · [Quick start](../../START-HERE.md)

IAF is a vendor-agnostic framework and local application for **designing, reviewing, comparing and governing enterprise integration architectures**. It is **not** an integration-flow execution engine and does not claim to deploy integrations to SAP, Workato, MuleSoft, Boomi or other target platforms.

IAF does not design an architecture for you. It confronts a dossier (PowerPoint, DOCX, JSON) with **ingested knowledge** — EIP, ISA-M vocabulary, reference control checklists, your organization's ADRs and standards (Confluence/Git exports), previous reviews — and keeps what the author **declares** apart from what the engine **deduces**. An LLM may read the dossier and **propose** facts, missing controls and sourced alternatives; it never decides.

**New in 1.19:** `--style` applies reference controls and reports `CONTROL_NOT_ADDRESSED` (questions the dossier does not ask); `knowledge-import` (Markdown/Confluence/reviews) and `knowledge-search`; `llm-assist-prepare/-import/-call` (`extract`, `challenge`, `alternatives`, private endpoint allowed for internal data); `repin`, `alternatives`, `decision-skeleton`; declared vs deduced columns, a discriminating verdict, a conditional opinion per option, policies compared to the document, MADR 4.0 ADR and CALM 1.2 export; `expert-metrics` for blind external reviews. See [docs/knowledge-and-assist.md](../knowledge-and-assist.md).

## Get started in the local Studio

**Requirements:** Python 3.10 or later. The base application has no mandatory runtime dependencies, API keys, account or network service.

1. Extract the full archive and open a terminal in its root directory.
2. Start the application:

   ```bash
   python -m iaf app --open
   ```
3. In the browser, open **Atelier de revue avancée** (Advanced Review Workbench).
4. Select **Explorer un cas fictif** (Explore a fictional case) and then **Exécuter la revue** (Run review).
5. Explore the evidence review, alternative comparison, organization governance, risks, HLD, Detailed Design, coverage matrix and draft ADR. Export the review as a ZIP.

The **application interface is currently primarily in French**; this release adds English documentation, not interface localization. The included EDI demo and CI fixtures are entirely synthetic.

See the [full English Review Workbench guide](../review-workbench.md) for the real-dossier workflow, local storage, limits and safeguards.

## What IAF 1.18 actually supports

| Area | Supported behavior | Important boundary |
|---|---|---|
| Local architecture workbench | A unified browser workflow for evidence, decision and design review | Facts, criteria and alternatives are authored by a person |
| PowerPoint evidence | Local PPTX indexing, SHA-256 verification, text citations and declared contradictions | Text embedded in images is not verified as a quotation |
| Alternative evaluation | Requirements, criteria, evidence links, options, declared strengths/risks | No automatic proof that a qualitative rating is correct |
| Contextual rules | General guidance and explicit rules selected according to scope | Unknown applicability remains unknown |
| Organization governance | Versioned policies, constraints, ADRs, declared exceptions and organization isolation | Declared approvals are not independently authenticated |
| Technical warrants | Checks between explicit project requirements and declared design properties | No implicit unit conversion or inferred platform capabilities |
| Resilience and dependencies | Scenario-based robustness review and explicit criterion dependencies | Scenarios are hypotheses, not runtime observations |
| Architecture deliverables | Draft HLD, Detailed Design, decision review, coverage report and ADR | Missing data remains a gap; documents are not automatically approved |
| Optional LLM advisory | Offline import or opt-in API call on synthetic data for bounded review observations | LLM output cannot alter approvals, policy or deterministic findings |
| Git-native checks | Reproducible review artifacts on pull requests | Repository protection and human review require separate setup |

### Basic command examples

Run the local browser application:

```bash
python -m iaf app --open
```

Run an evidence review using the packaged fictional PowerPoint:

```bash
python -m iaf evidence-review \
  --source examples/evidence/synthetic-orders.pptx \
  --file examples/evidence/synthetic-assessment.json \
  --output ../example-evidence-review
```

Evaluate design alternatives and generate design drafts:

```bash
python -m iaf evaluate-decision \
  --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --design-details examples/decision/synthetic-order-design-details.json \
  --output ../example-decision-review
```

Run the six-case synthetic architecture benchmark:

```bash
python -m iaf benchmark-architectures \
  --manifest examples/architecture_benchmark/manifest.json \
  --output ../example-architecture-benchmark
```

Export the JSON contracts:

```bash
python -m iaf schemas --output ../iaf-json-schemas
```

These commands are intended for the root of the extracted archive. All example inputs are fictional.

## Working with a real General Design

1. Review handling rules, classification, permitted storage and sources. Use a private local directory rather than a Git repository for restricted material.
2. Import a PPTX of at most **8 MiB** into the Review Workbench. Only actual text shapes are indexed.
3. Add reviewed facts and source quotes, their scopes and the controls to apply using the guided form or JSON contract `architecture-assessment/0.1`.
4. Add requirements and candidate alternatives with `architecture-decision-evaluation/0.1` when comparing options.
5. Provide your organization's **own** `organization-policy-pack/0.1` and `organization-design-context/0.1` when organizational rules are in scope. Do not treat example policies as real approvals.
6. Add `architecture-design-details/0.1` for richer HLD/Detailed Design output.
7. Run the review, resolve evidence gaps and source conflicts, and request the authorized architect's decision.

An existing quote proves only that the words appear in the source; it does not validate the interpretation. A passing software check does **not** certify the architectural choice.

## Optional LLM assistance

IAF runs entirely without an LLM. Its optional assistant can flag missing evidence, potential architecture risks and review questions about **existing alternatives**. Use `llm-prepare` and `llm-import` offline, or explicitly call OpenAI/Anthropic APIs **for synthetic data only** using the separately authorized API credentials and `--allow-external`.

The Workbench in version 1.18 does **not** automatically extract semantic requirements from diagrams or invoke a live model. Review any generated prompt before sharing it; an external call is never implicit.

See [Optional LLM-assisted review](../llm-assisted-review.md).

## Architecture and governance principles

- The generic core is independent of any vendor, enterprise policy and LLM provider.
- General best practices, organization-specific obligations and project requirements are different sources of authority.
- Every fact, rule, assessment and decision must maintain scope, provenance and version when provided by its contract.
- Unknown data is not treated as compliant. Contradictions, unverified claims and obsolete decisions stay visible.
- An exception declaration does not itself approve an exception. Human authority and approval must be validated outside the local prototype.
- LLM suggestions are advisory and cannot supersede deterministic controls or human decisions.
- No runtime execution of target integration flows is required to establish the purpose of this architecture-review framework.

See the [architecture overview](../architecture.md), [contracts guide](../contracts.md) and [organization governance](../organization-governance.md).

## Security and handling boundaries

The application binds to `127.0.0.1` by default and uses a local session token. It is not a hardened, multi-user, enterprise SSO service: **do not expose it publicly or on an enterprise network**. Files are protected by OS permissions, not application-level encryption.

The workbench enforces input size and import-path constraints. PPTX originals are excluded from review ZIP exports by default; an export may still contain confidential design content. Do not place real organization policies, confidential files, credentials or proprietary contracts in public test fixtures or Git repositories.

## Verification and maturity

For the packaged v1.18.0 release, the recorded validation reported **659/659 software tests**, an isolated package installation and an end-to-end synthetic workbench scenario. These are software and fixture results, **not** independent expert validation of all architecture recommendations. No real target integration flows were executed or required.

The tool is suitable for a **supervised pilot**. Independent architectural assessments, advanced automatic document understanding, organization-grade authenticated approvals and fully autonomous candidate generation remain outside the validated scope.

## Documentation map

- [Quick start](../../START-HERE.md)
- [Studio guide](../studio-guide.md)
- [Advanced Review Workbench](../review-workbench.md)
- [Architectural model](../architecture.md)
- [Contracts and schemas](../contracts.md)
- [Alternative evaluation](../architecture-decision-evaluation.md)
- [HLD and Detailed Design](../architecture-design-dossiers.md)
- [Organization governance](../organization-governance.md)
- [LLM assistance](../llm-assisted-review.md)
- [Git-native CI](../git-native-ci.md)
- [English documentation index](../README.md)
- [Governance](../../GOVERNANCE.md) · [Contributing](../../CONTRIBUTING.md) · [Release notes](IAF-v1.18.0-RELEASE.en.md)

The pre-existing French documentation, historical ADRs and verification records remain preserved. English documentation describes the same released 1.18.0 behavior; it does not create new product features.
