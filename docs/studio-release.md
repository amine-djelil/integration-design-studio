[Version française](studio-release.fr.md)

# Extension 1.2 — broadened automated acceptance testing

The catalog grows to 18 cases; a separate lab runs the HTTP scenarios,
the SQLite effects, the contract checks and the bounded exhaustive exploration.
The scope, criteria and exclusions are in [qualification.md](qualification.md).
The delivered acceptance dossier keeps the evidence and the code coverage
measurement. The owner can validate this scope without replaying the tests by hand.
The canonical contracts and the two runtime patterns remain unchanged.
The following sections keep the history of previous versions.

---

# IAF Studio 1.1.0 extension — CALM and case-based evaluation

Adds the CALM 1.2 projection to the export and the CLI, the pinned FINOS schemas
for development validation, three synthetic cases and a human protocol.
The synchronous case with transformation fixes a generation defect discovered
during the evaluation. The results of this edition are in verification/ of
the 1.1 archive; the historical results below describe the 1.0 delivery.

The projection inherits no authority; payload schemas, historical objects
and decisions remain in the IAF dossier. No FINOS CLI or UI is qualified.
See [calm-assessment.md](calm-assessment.md) and [evaluation-protocol.md](evaluation-protocol.md).
Old Runs require their old executor. Use a separate projects
directory in 1.1; this edition's launchers do so by default.

---

# IAF Studio 1.0.0 — scope and delivery criteria

Local edition, 1 November 2026. This delivery is an operational design
and review tool for two integration patterns. Completeness applies
to the path below; it is not equivalent to coverage of every integration
architecture, nor to an enterprise qualification.

## Local path criteria

| Criterion | Delivered verification |
|---|---|
| Start without an account or an LLM provider | app command; package installed without runtime dependency; local assets included |
| Create and find several dossiers | Tests of the service and the HTTP protocol; list in the browser |
| Start from an agnostic need | Form and generation of two patterns; optional target profile |
| Keep unknowns | Drafts, NOT_EVALUATED controls and refusal of approval |
| Produce options and a design | Steps, dependencies, requirements, mechanisms, behavior and target candidate |
| Check contracts and transformations | Positive/negative witnesses, expected outputs, bounded mapping, refusal of schemas outside the subset |
| Integrate versioned local policies | Governance contracts, scopes, dates, declared conflicts, blocking drafts |
| Separate control and judgment | Non-bypassable deterministic obligations; distinct human arbitrations |
| Record an explicit decision | Exact Run, justification, confirmation, OS actor; demonstration without real approval |
| Revise without inheriting an approval | New generation, log, comparison and historical decisions |
| Preserve the published version on failure | Injection of an interruption before publication and new attempt |
| Export and transfer the dossier | ZIP, Markdown, printable HTML, canonical objects, import and replay |
| Back up/restore an editable project | Full copy on disk, read and new revision after restore |
| Prevent out-of-context browser access | Host/Origin/token, CSP, body size/type; refusal of non-synthetic projects in demonstration |

## Delivery evidence

The suite contains **227 automated tests**, including core regressions and
the new tests of contracts, application service and HTTP protocol.
The exact results are in `verification/tests.txt` of the delivery archive.
Five CLI demonstrations are run: core, design, review, guide and behavior.
The wheel package is built, installed outside the repository without network dependency and
subjected to a complete HTTP path, export and replay of its two Runs. Its engine
fingerprint is compared with that of the source.

The browser verification covers creating a fictitious case, a wrong contract
witness, blocking of the approval, its correction, the **demonstration**
decision, revision without inheritance and triggering the export. The ZIP content is
verified through the HTTP API and the installed package. Retrieving the Blob
download through the remote browser automation did not succeed; it is not
attested in this environment. These operations are
not approvals of a real dossier. The simulator scenarios use
events labeled by the caller, with no ERP or middleware executed.

Environment run: Linux, Python 3.12, remote Chromium browser for
interface verification. The CI workflow provides Linux/Windows
and Python 3.10/3.12 matrices; no remote GitHub execution is attested here.
The macOS and Windows launchers are provided but are not qualified on those OSes.

## Limits that change usage

- Two patterns, one business handoff; no sagas, rich fan-out, compensation or
  execution of distributed transactions.
- Limited local contracts and mapping; no generator of Workato/Boomi recipes,
  of MuleSoft/SAP deployment or of general OpenAPI/AsyncAPI contracts.
- Cross-cutting requirements are declarations with human review. Real security,
  availability, capacity and costs are not measured.
- The proven portability concerns objects, decisions and their replay with the same
  engine. The functional equivalence of a migration remains to be established on the targets.
- OS identity and local integrity; no SSO, authenticated separation of duties,
  tamper-proof audit, shared service, automated purge/retention or application encryption.
- No automatic semantic extraction of the General Design, no PDF/OCR, no AI
  assistant integrated into the interface. AI contributions from the CLI remain optional.
- Copies of generations and backups require disk space. The storage
  model is suited to a local pilot, not qualified for thousands of dossiers.
- The code is delivered in a local Git repository. The current license reserves the
  publication decision to the owner; no GitHub publication or open source license
  is declared by this delivery.

These limits are documented in the application and the guide. A professional
adoption must first measure preparation time and the quality of
reviews on a few authorized cases, then qualify the target implementations and the
desired governance. No quantified gain or originality advantage is claimed.
