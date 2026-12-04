# IAF — Compact restart v1.18 (2026-11-07)

[Version française](STATE-COMPACT.fr.md) · [Documentation index](README.md)

**Purpose**: an integration architecture assistant, not a flow engine. Vendor-independent architecture, general rules separate from each organization's policies, explicit evidence and human decision.

**Version**: v1.18 after v1.17 (642 tests previously reported). New `/review` in the local server: imports PowerPoint and JSON for facts, alternatives, rules and HLD/DD; calls `architecture_assessment` and `decision_evaluation` without rewriting the engines; persists and exports locally. A form lets you add sourced facts and controls manually. Built-in fictional EDI case. **No automatic semantic extraction of facts and no LLM proposal in the Studio.**

**Launch**: `python -m iaf app --open` → **Review a design** → **Explore a fictional case** → **Run the review**. Guide: `docs/review-workbench.md`; ADR-030.

**Security**: loopback + session token; classifications, sources and fingerprints controlled; PPTX excluded from the export by default; network demonstration limited to the embedded fictional PPTX files. Do not publish client data or present the declared policies as approved.

**Next**: measure ergonomic use on authorized real dossiers, check the quality of choices with independent reviewers, simplify the editing of alternatives and the qualification of evidence. No execution test of target flows is requested.
