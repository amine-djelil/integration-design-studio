# IAF — Compact restart, 1.33.1 (2026-12-27)

[Version française](STATE-COMPACT.fr.md) · [Documentation index](README.md)

**Purpose**: an integration architecture assistant, not a flow engine. Vendor-independent architecture, general rules separate from each organization's policies, explicit evidence and human decision.

**Version**: 1.33.1, see the [changelog](../CHANGELOG.md). New since 1.32.7, the first public preview: seven migration controls, the interface inventory (ADR-038), the pre-analysis (ADR-039, proposed, experimental), the rules of an organization on the inventory (ADR-040, proposed, experimental) and the measure on real decks.

**Two entry points**: `python -m iaf app --open` for the Studio (design a flow) and the [review workbench](review-workbench.md) (review a document); `python -m iaf --help` for the command line. The interface starts in English, French is an option.

**From a PowerPoint**: read the tables, confirm, check, write the pre-analysis. No LLM. The optional LLM assistant is separate, and every proposal it makes needs a review ([knowledge and LLM assistance](knowledge-and-assist.md)).

**Security**: loopback and session token; no outbound call by default; classifications, sources and fingerprints controlled; PPTX excluded from the export by default. No real dossier in the repository, even anonymized.

**Next**: ratify ADR-039 and ADR-040, then [measure the pre-analysis](measure-preanalysis.md) on real decks, outside the repository. An independent expert review is still to be done.
