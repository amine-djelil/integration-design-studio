[Version française](015-sourced-pattern-catalog.fr.md)

# ADR 015 — Sourced catalog and bounded models

Status: project technical decision, 2026-11-01. This decision does not constitute
business approval of a design.

## Context

The catalog must accommodate EIP, microservices and AI without confusing a published
concept, an IAF adaptation and a qualified implementation.

## Decision

Introduce closed, validated support contracts `pattern-library/0.1` and `pattern-definition/0.1`.
A source describes author, title, HTTPS URL, section, version
or absence of version, consultation date, interpretation and reuse limits.
Every derived rule carries the IAF adaptation status and a required review.
The canonical dossier, result and arbitration objects remain unchanged.

Deliver 20 pattern sheets and four pure Python models: content-based router,
enricher, splitter and aggregator. Their tests are synthetic and bounded.
The other 16 sheets are documentary. No catalog pattern is added
to the Studio design selector in this delivery.

The knowledge export activates no ruleset. The 26 derived policies
are exported separately in draft state and are loaded only on explicit
request. Their owner must qualify them according to their context.

## Consequences

The primary source proves neither the implementation, nor a human review, nor a
native qualification. A tested model does not constitute a distributed connector.
The laboratory explicitly composes four functions; it is not a generic
graph engine. No LLM call, external service or deployment is added.
The licenses of the publications remain distinct from that of the IAF code; no
schema, full text or code from the publishers is incorporated.

To add a pattern: create a versioned sheet, check its sources,
propose the rules, then provide evidence before raising its maturity.
