[Version française](studio-composition.fr.md)

# EIP composition in Studio — 1.5.0

## Delivered path

Open a synthetic case then the **EIP Composition** tab. Load the example
to get the chain split → enrich → route → aggregate.
The three editable JSON fields contain the design with its contracts, the witness
and the expected result. The remove button empties these fields; saving makes
the removal effective in a new version.

Saving recomputes the models, compares the output with the expected result and shows the
results and sources per step. A structural or execution error refuses
the save and keeps the published version. A result different from the oracle
is kept as a non-waivable FAIL finding and blocks approval.
The project can be reloaded; each composition change creates a new
review basis without inheriting an approval.

The control is recomputed on the engine side from the SourceSnapshot of the pilot input,
not only from the interface. The optional `composition` field is included
with the rest of the input in the dossier snapshot. It contains `design`,
`witness` and `expected_output`. Old inputs without this field remain valid.
The canonical objects do not change.

The export contains the design, the witness, the expected result and the result under `composition/`,
the summary in DESIGN.md/HTML, and the frozen input in the canonical bundle.
The detailed references and fingerprints of the result allow replay with the
same executor. A fingerprint authenticates neither publication nor human identity.

## Visible limits

The composition is a **complementary part of the dossier**, explicitly separate
from the primary request–reply or durable asynchronous topology. It is not
merged into the primary graph or the CALM projection. The tab allows JSON
editing assisted by an example, not a graphical graph editor or automatic
synthesis from a free-form need.

Only synthetic dossiers are accepted for this slice. The witness is not
a platform trial, a time measurement or a business validation. The control
only demonstrates this example under the declared contracts. The other review
controls remain applicable. There is no LLM call or native connector.

## Sources and decisions

The primary sources, authors, versions or unversioned mentions and limits
are described in [the composition](pattern-composition.md) and
[the bibliography](pattern-sources.md), then included in each result.
The attachment to the snapshot, the blocking oracle and the complementary status are
**IAF adaptations**, not prescriptions of the EIP authors. The sources were
consulted for the 2026-11-01 catalog, without new remote verification
during this extension. No full text or illustration is reproduced.
See ADR 017.

## Delivery acceptance test

Python 3.12, 2026-11-01: **276 tests PASS** in 84.791 seconds. Syntax checks,
fixtures, core demonstration and EIP lab PASS. The wheel
installed outside the repository passes the local create/export/revise/block cycle and the
existing Studio HTTP smoke test. The browser shows a compliant example in version 1,
a blocking deviation in version 2 then the correction in version 3, with references.
No real decision was created during this acceptance test. No new
code coverage measurement or execution of the remote CI matrix is attested.
The evidence is attached under verification/v1.5-final.
