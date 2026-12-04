[Version française](014-bounded-qualification.fr.md)

# ADR-014 — Bounded automated acceptance testing and local evidence

Status: implementation delegated on 1 November 2026; user acceptance not signed.

## Decision

Replace the qualification limited to three examples with a catalog of 18 synthetic
needs, with different contracts, mappings and expected outputs. Keep
two supported patterns; do not count different business names as
new topologies. Unsupported topologies remain explicitly rejected.

Add a test laboratory separate from the IAF runtime. It performs actual loopback HTTP
calls to a transactional SQLite destination, with two
test protocols. It verifies content actually written, duplicates, concurrency,
rejections, temporary errors, writes followed by a lost response, reconciliation and
persistence before receipt. The laboratory's mechanisms implement fictitious
assumptions; they are neither platform adapters nor a design compiler.
No production deadline, real broker or real ERP is qualified.

Add a behavior oracle independent of the simulator's table. For
both patterns, budgets 1 to 5 and the closed alphabet of 13 events, explore
every legal prefix and every illegal next event. This finite domain is
exhaustive; arbitrary budgets, rich topologies and distributed-system
failures do not become covered by extrapolation.

Compare contract variants with python-jsonschema with formats installed,
verify revisions and replays, contextualized policies, CALM schemas and
rejection of out-of-contract topologies. Ten explicit faults are injected into the
tested components: detecting them verifies that the controls do not always pass.
This number does not constitute an exhaustive mutation score of the program.

## Authority

The tests replace repetitive human verification of computable facts.
Software acceptance is distinct from validation of the need, of a business
rule and from production authorization. A user acceptance form
remains blank, bound to the exact results. No human signature is simulated.
The positive decisions needed for the revision tests are exclusively
synthetic/demonstration and carry no real authority.

## Compatibility

Version 1.2 keeps the canonical contracts. Use separate projects,
because old Runs remain bound to their exact executor version. The laboratory
and its dependencies are optional; the local application remains free of runtime
dependencies. The report shows the measured code coverage without equating it with
proof of exhaustiveness over all integration needs.
