# Governance

[Version française](GOVERNANCE.fr.md) · [Documentation index](docs/README.md)

The project starts as private. No public remote repository has been created or published.
Delegated technical choices are recorded in the ADRs; they are not
approvals of business integrations. The example rules belong to the fictional
owner `synthetic-example`.

## Local authority

`workspace.json` gives the architect role to the OS account that initializes the workspace.
The local owner can adjust this list. The decision command does not accept
a free-form actor name: it uses the current account and checks the role.
This local assurance is neither an enterprise identity nor a signature.

## Decisions

Since 0.3.0, detailed design dossiers also feed this workflow.
The options and mechanisms are frozen in the dossier; a declarative coverage
is not enough for approval. Resolution forms are bound to the exact Run
and do not lift the deterministic controls. Projects classified synthetic use
the demonstration mode. See docs/unified-design-review.md for revisions and limits.

Approval requires a valid Run, the deterministic obligations satisfied and a rationale.
Requests with the human method are resolved explicitly with `--resolve RULE=REASON`.
They are not treated as exceptions; the historical Partial result remains intact.
An exception requires the exact list of unresolved mandatory rules, all of which
must allow exceptions. The result remains Partial; the exception is carried by the decision, not
by falsifying the result. No assistant may give a real approval
on behalf of an architect. Rejection and deferral are also explicit decisions.

A successor must reference the earlier decision. A new revision of a
flow, a source or a rule does not receive implicit approval. An impact
signal does not revoke a decision; the architect examines and records what follows.
Imported decisions require local ratification to have local authority.

## Contributions and changes

Any contract change requires a decision and producer/consumer tests.
A new rule cites its owner and its origin; translating a text into a
predicate requires validation by that owner before real use.
Assistance procedures have no authority over mandatory controls.
The project is published under the Apache License 2.0 (see LICENSE and NOTICE).
