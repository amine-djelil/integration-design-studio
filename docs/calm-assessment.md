[Version française](calm-assessment.fr.md)

# CALM reuse study and case results — version 1.1

## Design conclusion

Reusing CALM as an exchange view is feasible on the three cases covered. This
delivery produces a projection that can be validated by the official 1.2 schemas and keeps
the IAF dossier as the source of the review. It does not yet demonstrate that a foundation
entirely based on CALM would be more or less costly, nor that IAF is unique or superior.
No migration of the core is justified by schema validations alone.

The contribution to be tested is the collection and review specific to integration, with
explicit controls of unknowns and uncertain effects. Versioned schemas,
patterns, metadata, controls and Git/CI tooling already exist in CALM.

## Exchange implemented

| IAF element | CALM 1.2 projection | Limit |
|---|---|---|
| Logical participant | node system | Neither a deployed resource nor a qualified capability |
| Step | relationship connects | An internal transformation is a logical self-relationship |
| Single-order dependencies | flow and transitions | Partial order kept in metadata, no total order invented |
| Requirements and responsibilities | metadata.iaf | No automatically executable CALM control |
| Contracts | Identifier, version, fingerprint in metadata | Complete payload schemas in the IAF bundle |
| Options / mechanisms / unknowns | Metadata | A consumer may ignore them |
| Behavior | Metadata | No CALM simulator or execution artifact generated |
| Migration observations | Metadata | Declarations kept, equivalence not established |
| Decisions / history | Separate IAF bundle | No authority transferred to CALM |

The calm-projection.json report accompanies each file. The export is not
a round trip and does not replace an ArchitectureDecision. No HTTP,
AMQP or other protocol is invented if the input does not declare it.

## Verification and reuse

The FINOS 1.2 schemas are kept unmodified under third_party/calm-1.2,
with LICENSE, NOTICE and PROVENANCE.json: architecture-as-code repository, commit
3678be543fc3855d0ad5086709b13694e77e5d18. The Git blob fingerprints are verified
before validation. The current version of the repository redirects schema work
to finos/calm-schema; pinning a release avoids depending on files moving
on main. No draft schema is used implicitly.

The optional tool tools/validate_calm.py uses python-jsonschema 4.25.1 and
local references. It validates the JSON against the official CALM schemas; it does not
constitute an execution of the official CLI nor a qualification of CALM Studio
or Hub. Verification of the identifiers and links of our projection is separate.
A schema validation proves neither a correct architecture nor business behavior.

## Three cases: what is verified

The inputs, expected traces and injected defects are versioned under evaluation/cases.
The executed logs are delivered in verification/evaluation/.

- Synchronous: reservation creation, transformation, declared budget and lost response.
- Asynchronous: stock status, persistence before receipt and deferred result.
- Migration: fictitious observations kept, inconclusive reconciliation in HOLD,
  match and conflict distinguished, retry only under a confirmed no-effect assumption.

Each dossier remains Partial before human judgment. The defects prevent approval.
No real positive decision is created; the negative attempts use
exclusively synthetic dossiers. The traces receive labeled events,
without ERP or broker calls or real delays. The order of stock revisions, real
duplicates and source/target equivalence remain to be qualified.

## Defect discovered

The synchronous case with transformation failed on v1: the SLO justifications
cited transform, which did not declare this coverage. v1.1 fixes the
generation and verifies the creation of this dossier. This result shows a gap in
the coverage of earlier demonstrations; the 227 tests were not sufficient to
establish that all declared uses were operational.

## Limits still observed

- Human arbitrations are numerous: the review effort may cancel out the collection gain.
- The Studio source document is kept text, not a semantic extraction.
  The detailed migration example separately uses the design API with normalized observations.
- The CALM projection preserves many details in metadata: semantic
  interoperability remains weak as long as no other tool exploits them.
- No observation of time savings, perceived quality, adoption, maintenance cost
  or in-session comparison with ISA-M / CALM.

The practical decision is to test the human protocol before broadening the patterns.
The projection module and the fixtures are reusable if the direction becomes
a CALM extension. Human metrics are deliberately NOT_RUN and
market benefits NOT_PROVEN in the results.

## Reproduce

```bash
python tools/evaluate_cases.py --output ../evaluation-iaf
python -m pip install '.[validation]'
python tools/validate_calm.py ../evaluation-iaf/01-sync/architecture.calm.json ../evaluation-iaf/02-async/architecture.calm.json ../evaluation-iaf/03-migration/architecture.calm.json ../evaluation-iaf/03-migration/migration.calm.json
```

The first call is deterministic for functional results, not for technical
identifiers, dates and durations. The business values of the three cases are
not universal rules. The human protocol is in evaluation-protocol.md.

Sources: https://calm.finos.org/core-concepts/flows/ ; https://calm.finos.org/core-concepts/patterns/ ;
https://github.com/finos/architecture-as-code/commit/0fc4649a3d68bc6418150b66f67430843c858fd1 ;
exact schemas and licenses in third_party/calm-1.2/PROVENANCE.json.
