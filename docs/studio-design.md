[Version française](studio-design.fr.md)

# High-level and detailed design — IAF Studio 1.0.0

## Objective and scope

Make the path need → options → design → controls → arbitrations → decision →
revision usable locally. The user is an architect working on a trusted
workstation. The interface and the engine are agnostic of the enterprise and
of the platform; a target implementation is a declaration to be qualified.
AI is disabled and optional. The need may be new or come from a migration;
comparison with the existing system remains a documented task, with no inferred equivalence.

The completed scope comprises two patterns with business delivery, not a general rating
covering sagas, compensations and distributed transactions. The product
prepares a design dossier usable for review; it does not execute the
business integrations.

## High-level architecture

| Layer | Responsibility | Dependencies |
|---|---|---|
| ui | Form, design views, review, versions, export | Local HTTP API only |
| web | Routing, session token, Host/Origin, limits, assets | Pilot, standard library |
| pilot | Project, input contract, generations, orchestration | intake, behavior, design, service |
| payloads | Contract witnesses and bounded mapping | model, standard library |
| engine | Application controls recomputed from the frozen input | pilot.findings, core controls |
| store / service | Versioned objects, integrity, replay, local authority | File system and OS account |

Federation is achieved through explicit import of local snapshots and catalogues.
It requires no central registry and no connection to a platform. Generic
rules remain separate from organisation and technology rules.
The five canonical objects Requirement, Flow, Context, RuleSet and SourceSnapshot
remain distinct from dossiers, analyses, reports, arbitrations, Runs and decisions.
See architecture.md and contracts.md for the core contracts.

## Application input contract

`pilot-input/1.0`, defined by `pilot.INPUT`, is closed. It contains: objective,
values, behavior_values, quality, profile, classification, samples, mapping,
mapping_owner, output_contract, policies and source_document. Unknowns are
null. Controls derived from the input JSON are frozen and referenced by fingerprint.
The application schema is not a platform’s deployment schema.

`values` carries the need and the versioned contract; `behavior_values` the delivery
guarantees; `quality` the cross-cutting responsibilities and requirements. `profile` is
optional, `UNBOUND` by default, with unverified assurance. `policies` contains
at most 20 governed local catalogues. Source content is not interpreted
as an instruction to execute.

Witness and mapping constraints are mandatory, deterministic and cannot be
bypassed through arbitration. The presence of a guarantee text is verifiable;
its relevance and effectiveness require human review and, subsequently, real
qualification. The engine cannot demonstrate the business meaning of a sentence.

## Local API

All JSON routes except bootstrap require `X-IAF-Token`, obtained at startup.
POSTs require application/json, a body of 1 byte to 2 MiB, unique keys and
finite numbers. No CORS is opened. Business errors have a stable code.

| Method and route | Function |
|---|---|
| GET /api/bootstrap | Version, mode, session token, assurance level |
| GET /api/example | Prefilled synthetic case |
| GET /api/projects | Project index and read status |
| POST /api/projects | Validate and create a project |
| GET /api/projects/{id} | Input, design, controls, review, history |
| POST /api/projects/{id}/revisions | New generation, expected_revision mandatory |
| POST /api/projects/{id}/decision | Explicit decision on the exact Run |
| POST /api/projects/{id}/trace | Simulation of a list of labelled events |
| GET /api/projects/{id}/export | Dossier archive and canonical bundle |
| POST /api/document | TXT/MD/DOCX extraction, without inferring facts |

Static routes are a closed list: /, /app.js and /app.css.
Errors: 403 session/Host/Origin; 404 resource; 409 version/lock; 422
contract or precondition; 400 unreadable input or storage error. There is
no deletion API, no shell, no remote URL to load and no code to evaluate.

## Persistence and consistency

A stable random identifier `p-...` identifies the project. Under an OS lock:

1. Validate the input, the policies and the immediate conflicts of the need.
2. Prepare an isolated staging directory; write the input and the catalogues into it.
3. For a revision, copy the previous workspace and call design.revise.
4. Build the new dossier and its Run, without any automatic approval.
5. Move the complete generation under generations/N.
6. Atomically replace project.json, the publication point of the version.

The journal retains number, input fingerprint, document and date. Reading
verifies the input fingerprints of the whole history, the consistency of the current
document and its replay. An interruption before publication leaves the previous
version visible. Unpublished generations are kept under another
name on a new attempt. This protocol is tested by injecting an
error before the journal is published; it does not constitute a guarantee of
resilience to every hardware failure or disk corruption.

Decisions use the current store’s transaction. They retain OS actor,
rationale, arbitrations, exact Run, precedence chain and assurance.
A copy of the project retains these objects; importing a bundle does not turn
a decision from another instance into local authority.

## Security and trust

Normal listening is exclusively on 127.0.0.1; Host is checked with the exact port,
Origin must be consistent, and a random token specific to the process is required. Responses are no-store,
nosniff, frame DENY, with a CSP allowing only local scripts/styles.
The dynamic DOM uses textContent, never HTML supplied by the dossiers.
Network preview mode explicitly requires demonstration mode, which refuses
the creation of projects classified internal/restricted. This mode is not a
shared hosting solution or an enterprise barrier.

The OS account is the authority. A user with access to the disk can modify
the program, the permissions and the journal. Fingerprints detect inconsistencies;
they do not replace a signature, a backup or a tamper-proof audit.
The standard Python server is not designed for public exposure.
No LLM call, application telemetry or remote reference loading is performed.

## Extensibility and reuse

The CLI remains available for technical catalogues, observation adapters,
advisory AI contributions, import/replay and CI. The providers module retains
the existing optional contribution interface; Studio adds no LLM client
and no vendor dependency. Contracts and decisions are transferable
as dossier objects, within the trust limits of the receiving instance.
Native implementation of flows on two platforms remains to be demonstrated.

The standards and methods cited in related-work.md can inform the catalogues
and the review, under their terms of use. The repository retains provenance, licence
and implementation decisions. The application is a local implementation of known
practices; no claim of originality is created by this release.
