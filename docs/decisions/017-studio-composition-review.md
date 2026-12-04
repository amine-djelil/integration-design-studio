[Version française](017-studio-composition-review.fr.md)

# ADR 017 — Versioned complementary composition in Studio

Technical decision, 2026-11-01; no business design approval.

Add an optional composition field to the pilot input 1.0, without changing the
canonical objects. Preserve design, witness and oracle in the SourceSnapshot already
linked to the dossier. Recompute the result within the engine's mandatory controls.
A deviation from the oracle is blocking and not eligible for exception; a contract error rejects
publication of the revision. The change follows the existing review cycle.

Export the elements and references with the dossier; display them in a Studio
tab. Keep the synthetic scope and the complementary status explicit:
the composition is not yet the primary topology nor its CALM projection.
No approval is created by loading the example or by a passing test.

Reuse the catalog sources and the adaptations described in ADR 015/016.
See [the walkthrough and its limits](../studio-composition.md).
