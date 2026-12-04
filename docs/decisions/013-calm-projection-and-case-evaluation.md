[Version française](013-calm-projection-and-case-evaluation.fr.md)

# ADR-013 — CALM projection and case-based evaluation

Status: implementation choice delegated on 1 November 2026. No business approval.

## Decision

Keep the IAF review core and add a one-way projection to
CALM 1.2. Logical participants become system nodes, steps become connects
relationships, and a single dependency order becomes a flow. An
internal transformation may produce a relationship to the same participant;
it does not represent a network call. No protocol, deployment or technology
is inferred. A partial order does not become an invented sequence.

Requirements, contract identifiers, mechanisms, options, behaviors,
unknowns and observations remain in IAF metadata. Keeping them there does not
confer any IAF control semantics on CALM consumers. Complete payload
schemas, the canonical history and the authority of decisions remain in
the IAF dossier. The CALM format is neither a new approval engine nor an
execution artifact. No reverse import or round trip is promised.

Add the CALM files and a loss report to the existing export, as well as a
separate CLI command requiring a verified document and explicit authorization
to export internal/restricted sources. The canonical contracts remain unchanged.
Full validation against the FINOS schemas is an optional development tool
based on python-jsonschema, with local references and pinned schemas.
The application runtime remains free of external dependencies and network access.

## Evaluation

Three cases and their oracles are kept separate from the implementation:
synchronous with transformation and deadline, durable asynchronous, migration with lost
response. They test the dossiers, the illustrative traces and the rejection of explicit
defects. No real positive opinion or productivity gain is produced.
The migration case keeps the observations through the core design API; the Studio
source text does not constitute a semantic extraction.

The first case revealed a pre-existing defect: a transform step carried
only delivery, while the deadline/volume/response justifications cited it.
Generation now declares these requirements along the whole path, including
transform; their satisfaction remains a human arbitration. A test reproduces this case.

## Compatibility

The executor fingerprint changes in 1.1. Old Runs require the executor that
created them. No decision is migrated silently. Use a separate projects
directory for 1.1 trials and keep the 1.0 delivery for its dossiers.
The productivity comparison and the independent review remain NOT_RUN.
