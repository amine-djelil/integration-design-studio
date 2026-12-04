[Version française](implementation.fr.md)

# Detailed implementation

## Core and storage

`model.py` defines the contracts and the canonical JSON (sorted keys, UTF-8, no NaN or
duplicate keys). `store.py` enforces append-only revisions, declaration of
nested references, reads by fingerprint and transitive closure.
A local transaction places an O_EXCL lock; each object is written to a temporary file,
fsynced then renamed. A normal failure rolls back the files created in the transaction.
An abrupt stop may leave a lock or orphan objects: readers
only use complete graphs; `verify` detects inconsistencies. Inspect
the process before removing an abandoned lock. No automatic recovery
that could steal the lock of a live process.

## Federation and selection

`catalog.py` loads only explicitly designated local catalogs.
Their files are confined to the catalog directory, including after resolution
of symbolic links. Texts are limited to 4 MiB. Origin, owner,
classification and version are kept; a declared version number does not replace
the fingerprint. Rules reference the sources of their own catalog.
A change to a source therefore also changes the revision of the RuleSet that depends on it.

## Analysis and validation

`engine.py` builds a view of the dossier and applies the rules according to context.
Mapping, transport and orchestration rules can use the fields of the
model; no arbitrary code is loaded. The analysis produces findings, then
validation recomputes the results and refuses any divergence. Human
and assisted rules remain unevaluated or advisory. The system does not equate a
quotation with proof of correctness nor an authentication field with a secure deployment.

## Orchestration and governance

`service.py` coordinates producers and consumers. Arbitration requests
are derived from unresolved obligations. Replay verifies that no request has
been deleted or modified. A decision command requires justification and role. Normal arbitration
resolutions are distinct from exceptions to a rule.
A simple approval requires Continue or the explicit resolution of all the
human obligations of a Partial assessment, with a justification specific to each arbitration.
A human resolution cannot bypass a deterministic failure. An approval with exceptions requires
the exact list of unresolved obligations and their waivable nature.
Rejection and deferral are possible on a valid Run, including Blocked.

An existing decision is not edited; create a new identifier with `--previous`.
A decision cannot have two implicit successors. Impact examines
the Run's dependencies, not the old decisions linked for preservation.
The signals are conservative: a modified rule may affect a dossier even if
its final conclusion would remain identical. The human arbitrates this relevance.

## Assistance interface

`providers.py` exposes a Protocol contribute(dossier)->provider JSON. NoAI and
FileProvider are provided. A network adapter could implement it later,
but no provider call has been developed or qualified. The versioned procedures
are available through `guidance`. These are project instructions, not installed personal
skills. They never replace the controls executed by the CLI.

## Deployment limits

local_os assurance: getpass and list of reviewers in workspace.json. Suitable
for a trusted workstation; a local administrator can modify the environment,
the code and the files. No SSO, signature, multi-tenant ACL or cryptographically
attested GitHub approval. The available log is that of the artifacts and of Git,
not an immutable audit of denied access. Imports require their provenance check.

The reference is tested locally on Python 3.12/Linux. The provided CI workflow
targets Linux/Windows, Python 3.10 and 3.12; these remote executions are not attested
before being run on a host. No Workato, Boomi or MuleSoft account is used.
