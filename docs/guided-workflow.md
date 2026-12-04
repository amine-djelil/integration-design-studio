[Version française](guided-workflow.fr.md)

# From a short need to a proposed design — 0.4.0

Python 3.10 or later, standard library, no account or service required.
Commands are run from the project’s extracted folder. An output
directory must be new: previous folders are never overwritten.

## Try it without preparing data

```bash
python -m iaf guide-demo --output ../essai-guide
```

Read ../essai-guide/RESULTATS.md. Case 01 shows the questions, case 02 a proposed
design with unknowns, case 03 the expected blocking caused by draft rules.
The demonstration checks twelve invariants, exports/reimports the evidence and changes
the target without changing the need. No decision is created by this workflow.

## Use your own need

```bash
python -m iaf guide --objective "Acheminer une commande vers mon ERP" --interactive --output ../mon-besoin
```

The questionnaire asks only for the missing answers. Enter or ? leaves
an unknown. Booleans accept oui/non; volumes and timeouts are
strictly positive integers, in the stated units. The contract is loaded
from a local JSON file containing its specification; the guide asks for its
identifier, version and format. It retains its content and computes its
fingerprint, without claiming to validate every schema dialect.

The guide prepares two tracks: request-response and durable asynchronous delivery.
It does not select the right architecture for you. An immediate business
response is incompatible with the purely asynchronous track provided; an
acknowledgement of receipt is not treated as a business result.

Once a track, systems, business object, success criterion and contract have been chosen,
the guide produces the candidate steps without asking you to describe the topology.
Missing data remain review questions. Without a profile, the target remains
UNBOUND and its capabilities unqualified. Thresholds are retained exactly;
the guide creates no performance measurement and no duplicate-prevention guarantee.

The files are intake.json, answers.json, questions.json and GUIDE.md, then
need.json, options.json, justifications.json and project/DESIGN.md when the
minimum information is present. An incomplete dossier can have valid outputs
with code 2 (Partial), or 3 (Blocked); this is not an approval success.

Resume a collection without touching the fingerprints:

```bash
python -m iaf guide --file ../mon-besoin/intake.json --answers ../mon-besoin/answers.json --interactive --output ../mon-besoin-complete
```

This command resumes the collection in a new project. To retain
the history of an existing design, then use design-revise with the
structured inputs produced, as described in unified-design-review.md. The guide is
not yet an end-to-end interactive revision interface.

Without an interactive terminal: omit --interactive, fill in answers.json and
rerun with --file and --answers. The form’s fingerprint is created automatically.

## Add policies independently of the target

```bash
python -m iaf guide --file examples/guided/intake.json --answers examples/guided/answers.json --classification synthetic --catalog examples/governance/generic-catalog.json --output ../essai-politique
```

The delivered catalogue contains the drafts of the supplied kit: the Blocked result
is expected. No draft has been approved in this release.
--catalog is repeatable; design and design-revise also accept it.
Omitting --catalog on revision retains the previously frozen catalogues.
Supplying it explicitly replaces the previous catalogues. Do not remove
a required policy without the organisation’s arbitration; the local workstation does not
provide a tamper-proof central policy.

A declared approved rule requires declared verified sources, review
references and an inclusive valid_from/expires_on interval (YYYY-MM-DD). The dates are
rechecked for a new analysis or approval. Historical replay keeps
its frozen date. Reimport the catalogue to refresh its snapshot; no remote
policy repository is consulted automatically. The checks concern
the fields and the dates, not the real identity of the approver.

Declared conflicts between two applicable rules block. A conflict
reference that is not loaded or a missing context remains unevaluated. Undeclared
contradictions between texts are not detected automatically. The kit’s rules
are for human review; they do not become runtime tests.

## Limits

The guide does not yet freely process Word documents, diagrams or repositories.
It does not cover all topologies: fan-out, saga, files, batch
processing, branches and compensations require another pattern and qualification.
Error, security and operations plans remain questions to be detailed,
not an exhaustive execution model. The profiles are illustrative. No SSO,
publication signature, platform import or deployment is performed.
