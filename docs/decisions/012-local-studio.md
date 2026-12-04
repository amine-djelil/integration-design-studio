[Version française](012-local-studio.fr.md)

# ADR-012 — Local application and project generations

Status: accepted for the local edition 1.0.0 — 1 November 2026.

## Context

The engine works as a CLI, but collection, review and revisions require
too many files and technical references. The user wants a simple tool
that remains a Git project, agnostic of organizations and platforms.

## Decision

Provide a local browser interface in HTML/CSS/JavaScript, served by the
Python standard library. The application calls the same contracts and the same
decision service as the CLI. No SaaS or LLM service is imposed.

Each save prepares an isolated generation. The new generation is
published by atomic replacement of the project journal, after the dossier has been produced.
The previous storage remains available in case of an error before publication. The application
lock is an OS lock released when the process terminates. Core
writes use their existing transaction.

The mandatory application controls are injected into the engine and recomputed
from the frozen input; the browser cannot remove them. The examples
verify the contracts and the local mapping only. An approval requires an
explicit action, an overall justification and the resolution of each human point.

## Consequences and limits

The process and the OS account form the trust boundary. No SSO,
tamper-proof audit, multi-user control or Internet-exposed service is
provided. The network preview mode accepts synthetic projects exclusively.
Generations copy the workspace to isolate revisions: this simple choice
consumes more disk space, to be measured before large volumes.
The application does not reuse SAP proprietary code or documents and does not
claim to invent the architecture approach. Prior methods remain
referenced in related-work.md.
