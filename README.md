# IAF Studio — traceable review of integration architecture dossiers

[Version française](README.fr.md) · [Documentation index](docs/README.md) · [Start in 5 steps](START-HERE.md) · [Version history](CHANGELOG.md)

**Version 1.33.1.** A local Python application (3.10 or later), with no runtime dependency, no account and no API key.

## What IAF is for

IAF helps an architect **prepare, review and trace** an integration architecture dossier before an architecture board. Formats read: PowerPoint, Word, PDF, Excel, OpenDocument (text, presentation, spreadsheet), Markdown, text, HTML and emails (`.eml`, `.msg`, attachments included; the Bcc is removed at intake, or the email is refused). It helps to:

- **check the evidence**: each claim cites a slide, the quotation is matched word for word and the document is pinned by SHA-256 fingerprint;
- **flag what is missing or contradictory**: unsourced facts, divergent statements on the same scope, reference controls the dossier does not address (`CONTROL_NOT_ADDRESSED`), organization rules left unaddressed;
- **check the interface lists of a PowerPoint deck**, without LLM, once you have confirmed how its tables are read, and draft a pre-analysis from them (experimental) ([guide](docs/review-workbench.md));
- **compare alternatives** on explicit criteria, keeping what the author **declares** apart from what the engine **deduces**;
- **produce board deliverables**: draft HLD and Detailed Design, ADR in MADR 4.0 format, CALM 1.2 projection;
- **keep the record** of versions, human decisions, their rationale and what must be reviewed again when a source changes.

## What IAF does not do

- **It does not judge an architecture.** IAF checks the consistency and traceability of statements. A `favorable` rating comes from the author. A wrong but well-sourced rating passes without any alert. A `NO_FINDING` status means "nothing detected", not "architecture validated".
- **It approves nothing.** Every decision is recorded and justified by a person. It is never inferred from a passing check.
- **It does not run integrations.** IAF deploys nothing to SAP, Workato, MuleSoft or Boomi and does not prove the equivalence of a migration.
- **It calls no LLM by default.** The workbench assistant prepares a prompt that you copy into the tool of your choice. The model's proposals are verified (exact quotation, existing sources), then added as statements to qualify, with their origin recorded. A direct call exists only on the command line, to a private endpoint, with explicit consent.
- **It has not been validated by independent experts.** The tests (more than 1,300) show that the software does what its author expected on synthetic cases. They say nothing about whether a recommendation is right (see [Limits](#limits)).

## Installation

```bash
git clone https://github.com/amine-djelil/integration-design-studio.git && cd integration-design-studio
python3 -m iaf app --open            # no installation required
```

On Windows: `py -3 -m iaf app --open`, or the `Demarrer-Windows.bat` / `Demarrer-macOS.command` launchers. To get the `iaf` command: `python3 -m pip install .`.

## Three ways to use it

| Path | For | Entry point | Guide |
|---|---|---|---|
| **Review workbench** (`/review`) | Reviewing an existing dossier: PPTX, quoted facts, controls, alternatives, organization rules, HLD/DD, ADR | Home → **Review a design** → **Explore a fictional case** → **Run the review** | [review-workbench.md](docs/review-workbench.md) |
| **Design studio** (`/`) | Building a need step by step, comparing two patterns, recording versions and decisions | Studio → **Explore a synthetic case** | [studio-guide.md](docs/studio-guide.md) |
| **Command line and CI** | Replaying a review in a pipeline, ingesting knowledge, preparing an assistance prompt | `python3 -m iaf --help` | below |

Command-line examples, all on the synthetic data provided:

```bash
# Review of a dossier with the reference controls of an integration style
python3 -m iaf evaluate-decision --style erp-sync-api --calm \
  --source examples/architecture_benchmark/cases/sap-synchronous-order/source.pptx \
  --assessment examples/architecture_benchmark/cases/sap-synchronous-order/assessment.json \
  --file examples/architecture_benchmark/cases/sap-synchronous-order/decision.json --output ../revue-sap

# Ingestion of your standards (Markdown/HTML export from Confluence or Git), then search
python3 -m iaf knowledge-import --help
python3 -m iaf knowledge-search --help

# Preparation of an assistance prompt (no network call)
python3 -m iaf llm-assist-prepare --op challenge --style b2b-file-edi --classification synthetic \
  --assessment examples/evidence/synthetic-assessment.json --output ../assist
```

Exit codes: `0` success, `2` partial result, `3` functional block, `4` invalid input, contract or integrity. In CI, any non-zero code stops the pipeline.

## Where your data lives

- Studio projects and workbench reviews: `~/IAF-projects` (option `--root` for another location). Plain-text files, protected by your account's permissions: **no application-level encryption**.
- The server listens only on `127.0.0.1`, with a session token. The application makes **no outbound network call** by default. Three optional features can, only once you enable them: importing a document from a link (`iaf app --allow-downloads`, with a consent for each download), importing Confluence pages (`knowledge-import --confluence`), and calling a private LLM endpoint (`IAF_LLM_ENDPOINT`, command line).
- Do not put an `internal` or `restricted` dossier in a public Git repository. Workbench ZIP exports leave out the original PowerPoint unless explicitly requested.
- After an IAF update, your dossiers remain readable. If the new engine computes a different result, the Studio reports it and offers a traceable rerun ([ADR-032](docs/decisions/ADR-032.md)).

## Limits

- **Validation**: no independent expert review has been conducted yet. `iaf expert-metrics` and the [blind review protocol](docs/expert-review-protocol.md) exist to conduct one. The stopping criterion is at least two relevant contributions.
- **Embedded knowledge**: 35 reference controls, each linked to a verified neutral reference (IETF, W3C, NIST, OpenAPI, CNCF, ASC X12, ISO 9735 standards; OWASP; reference books). Their priorities are proposed by IAF: no source sets them. Vendor references (SAP ISA-M) and your own rules load as additional packs ([details](docs/knowledge-and-assist.md)).
- **Languages**: the interface starts in English, with French as an option (language menu, or `iaf app --lang fr`). Documentation partially bilingual.
- **Platforms**: the GitHub CI matrix covers Ubuntu and Windows with Python 3.10 and 3.12, Ubuntu with 3.14 and 3.15, and macOS with 3.15. The interface tests (jsdom) run on Ubuntu and macOS only.
- **No** enterprise SSO, multi-user support, remote backup or runtime qualification. See [remaining work](docs/remaining-work.md).

## License

Apache License 2.0: see [LICENSE](LICENSE) and [NOTICE](NOTICE). Copyright 2026 Amine Djelil.

## Further reading

- Understanding the product: [architecture](docs/architecture.md) · [contracts](docs/contracts.md) · [decisions (ADR)](docs/decisions/) · [governance](GOVERNANCE.md)
- Detailed features: [knowledge and LLM assistance](docs/knowledge-and-assist.md) · [evidence review](docs/architecture-evidence-review.md) · [alternatives evaluation](docs/architecture-decision-evaluation.md) · [organization rules](docs/organization-governance.md) · [technical warrants](docs/technical-warrants.md) · [Git CI](docs/git-native-ci.md)
- Verification: [matrix](docs/verification.md) and replay logs in `verification/`
- History: [CHANGELOG](CHANGELOG.md), release notes and earlier READMEs in [docs/releases/](docs/releases/)
- Contributing: [CONTRIBUTING.md](CONTRIBUTING.md)

The example rules and cases are synthetic. They are neither the rules of a real company nor universal recommendations.
