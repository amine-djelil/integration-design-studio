[Version française](pattern-composition.fr.md)

# Declarative EIP composition — 1.4.0

This extension makes it possible to describe a bounded chain in a versionable JSON
file, verify its structure and run a synthetic witness through it.
It is available through the CLI; the Studio selection and form remain unchanged.
It does not yet turn a free-form need into a composition and does not export
this composition to the canonical dossier, CALM or a platform.

```bash
python -m iaf compose --file iaf/fixtures/composition/design.json --output ../design-verifie
python -m iaf compose --file iaf/fixtures/composition/design.json --witness iaf/fixtures/composition/input.json --output ../design-avec-temoin
```

Each command requires a new directory. `design.json` keeps the description
and `result.json` the references and results. Without a witness, only the structural
control is attested. With a witness, the result includes the fingerprints of the design,
the catalog, the engine, the input and the passages between steps. The files
can be versioned in Git; no commit or business arbitration is automatic.

## Contract and semantics

`pattern-composition/0.1` contains id, version, classification synthetic and steps.
Each step contains a unique id, pattern, exact version, input_contract,
output_contract and config. Unknown objects and parameters are refused.
The contract validator is the closed subset of `iaf.payloads`, not
a general JSON Schema validator.

The first step splits an object into fragments. The intermediate steps
transform the payloads with enrichment or routing. The last one aggregates
the fragments into a list of payloads. There must be 2 to 20 steps, a single splitter
and a single aggregator. Correlation metadata is preserved.
The router writes its destination in the explicit target field and refuses
to overwrite an existing field. Enrichment uses embedded local
data and a declared owner.

Two adjacent contracts must be identical after canonicalization. This is
a conservative control: different but compatible contracts are also
refused. It proves neither assignability nor that all possible messages
will comply with the contracts. Each input and output of the witness is validated at
the actual passage. Permissive contracts offer limited assurance.

Aggregation is in memory, on a single group, with sequential reception
at logical tick zero. This command therefore does not simulate network delays,
retries, out-of-order arrivals or persistence. The 1.3 lab
remains the separate control of permutations, duplicates, conflicts and delays.

## Sources and adaptations

The primary definitions are those of Gregor Hohpe and Bobby Woolf:
[Splitter](https://www.enterpriseintegrationpatterns.com/patterns/messaging/Sequencer.html),
[Content Enricher](https://www.enterpriseintegrationpatterns.com/patterns/messaging/DataEnricher.html),
[Content-Based Router](https://www.enterpriseintegrationpatterns.com/patterns/messaging/ContentBasedRouter.html),
[Aggregator](https://www.enterpriseintegrationpatterns.com/patterns/messaging/Aggregator.html).
Unversioned pages, sections of the same name, consulted on 2026-11-01 for the
1.3 catalog; no new consultation or copy of the pages in this step.
The detailed metadata, limits and authors are also included in each result.

The JSON format, the conservative equality of contracts, the bounds, the synthetic
classification, the linear topology and the addition of a destination field are
**IAF adaptations**. The sources do not prescribe these choices. Their reuse
presumes no license to copy the authors' illustrations or texts.

## Verification and next steps

Twelve tests target the output oracle, determinism, preservation of
inputs, contracts, versions, identities, topologies, unknown configurations,
the absence of overwriting and routing errors. The overall acceptance test and the test
of the installed package are attached to the delivery. No new code
coverage or human validation is deduced from these trials.

Before business use: define a non-synthetic design, its review
cycle and its attachment to the canonical dossier. Integration into the form,
branches, sagas, outbox, AI agents and native adapters are
not delivered by this extension. Approval remains an explicit human action.

Local acceptance test of this delivery (Python 3.12, 2026-11-01): **271 tests PASS**
in 74.093 seconds; core demonstration PASS; EIP lab PASS; composition
CLI from source and installed wheel PASS; local HTTP path of the wheel PASS.
The CI matrix is configured but its remote execution has not been observed.
