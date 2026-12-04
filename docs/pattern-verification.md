[Version française](pattern-verification.fr.md)

# Catalogue acceptance testing — 1.3.0

Local execution, Python 3.12, 2026-11-01. The evidence files are attached to the
delivery package under `verification/v1.3-final`.

| Control executed | Result |
|---|---|
| Global regression | 259 tests PASS in 75.478 seconds |
| Python syntax, whitespace, schemas, fixtures, JavaScript syntax | PASS |
| Library and export | 20 sheets validated and imported, 0 ruleset activated |
| Derived policies | 26 draft recommendations, opt-in |
| EIP models | 23 controls PASS |
| Explicit composition of four models | 1 scenario PASS, explicit oracle |
| Incorrect provenance | 7 cases rejected |
| Wheel installed outside the repository | Local HTTP workflow creation/synthetic review/revision/export/reread PASS |
| Browser UI | 20 cards, microservices filter 4 cards, primary links, closing PASS |

The laboratory report contains the fingerprints of the catalogue and of the models’
code. The wheel test records the path of the installed module and the engine
fingerprint. The old 1.2 evidence concerns its own version and is not counted
as additional trials of this release. No new code coverage
measurement was performed for 1.3. The cross-platform CI matrix is
configured; its remote execution has not been observed here.

The controls do not prove the correctness of a business design, review by an
independent architect, a distributed transaction, equivalence between platforms
or the quality of an AI agent. The acceptance data and decisions are synthetic.
