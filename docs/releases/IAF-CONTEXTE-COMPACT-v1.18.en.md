# IAF — Compact handoff context, v1.18 (2026-11-07)

[Français](IAF-CONTEXTE-COMPACT-v1.18.md)

**Purpose:** vendor-independent enterprise integration architecture design and review, not execution of flows. General practices, organizational policy and project requirements remain distinct. Evidence and explicit human decisions are mandatory.

**State:** v1.18 extends v1.17 with an Advanced Review Workbench under `/review`. It imports PPTX and versioned JSON for authored facts, criteria, alternatives, organization rules and HLD/DD details, then invokes the existing evidence/decision engines. Cases are saved and exported locally. A guided form helps authors enter referenced facts and controls. No semantic autonomous fact extraction or in-workbench LLM generation is included.

**Launch:** `python -m iaf app --open` → Advanced Review Workbench → fictional case → Run review. See `docs/review-workbench.en.md` and ADR-030.

**Security:** loopback plus session token; classification, sources and hashes validated; original PPTX excluded from export unless explicitly included; online demo limited to packaged fictional sources. Keep real enterprise policies and restricted customer documents out of public archives and Git.

**Next:** evaluate usability on authorized real dossiers, collect independent expert judgments, simplify editing alternatives and qualifying evidence. Do not use target-platform flow execution as a product-completeness criterion.
