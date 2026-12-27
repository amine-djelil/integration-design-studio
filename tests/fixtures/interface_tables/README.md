# Interface inventory decks (synthetic)

Three fictional decks for [ADR-038](../../../docs/decisions/ADR-038.md), built by `tools/build_interface_decks.py`, and a
fourth, `gd-like-deck.pptx`, supplied as it is by the maintainer.
Every company, system and interface is invented. No real dossier may be added here, even anonymized.

| Deck | What it holds |
|---|---|
| `req-0001-en.pptx` | English headers, one struck row, a backup list on a later slide |
| `req-0002-fr.pptx` | French headers, a merged title above the table, a header on two rows, cells merged over three rows, a list over two slides, a partly struck cell, a hidden slide, a table that is not a list of interfaces |
| `req-0003-en.pptx` | Counter-case: thousands separators, a value to be specified, two spellings of the reference system, one interface on two rows, a glossary that looks like a list, a flow name before the identifier |
| `gd-like-deck.pptx` | Shaped like an ordinary general design: a `#` column before the interface name, an "API / Topic" column, a detail table keyed by the name, two tables that are not lists |

Each `*.expected.json` holds what the user confirms and the findings expected, written by hand **before** the
code that finds them. `at` lists the cited rows as `[slide, table, row]`, counted from 1, or as `[slide]` for the announced number. `raises_nothing` names the interfaces
that must have no finding.

`tests/deck_variants.py` generates 768 more decks on the fly (nothing is stored): one list with the same eight defects,
presented in many ways. `PYTHONPATH=. python tests/deck_variants.py` prints the findings missed, the false alerts, and how
often the proposed reading is right, on the headers used to adjust the reader and on headers that never were.
