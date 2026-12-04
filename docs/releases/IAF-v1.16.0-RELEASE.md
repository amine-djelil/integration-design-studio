# IAF Studio v1.16.0 — Limited semantic rating cross-checks

**Goal:** improve trust in architecture reviews without inventing technical validity or organization authority.

New `iaf/semantic_challenges.py` checks favorably rated criteria against explicitly mapped, applicable mandatory organization obligations; highlights incomplete evidence, unknown applicability and missing mappings. `architecture-semantic-bridge/0.1` is SHA-pinned to the decision and organization pack. The `evaluate-decision --semantic-bridge` opt-in writes `SEMANTIC-CHALLENGES.md` and the machine-readable result.

New `iaf/semantic_benchmark.py` and `benchmark-semantic` execute maintainer-authored rating inversions on **six fictional domains**, with a separate unrelated criterion in each case. The test is deliberately not an independent semantic accuracy metric. Versioned documentation and ADR-028 explain the scope and safeguards.

**Backwards compatibility:** without `--semantic-bridge`, v1.15 decision outputs are unchanged. No API provider, workflow deployment or target-platform execution is needed. The human design decision remains unrecorded.

**Validation:** see `verification/v1.16/` in the release archive for the executed test log, benchmark reports, wheel installation check and source verification. No confidential source documents are packaged.
