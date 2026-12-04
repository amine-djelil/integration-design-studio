# IAF Studio 1.18.0 — English release overview

[Français](IAF-v1.18.0-RELEASE.md) · [User guide](README-v1.19.2.en.md)

**Release focus:** one local browser-based review workbench, reusing the existing versioned design, documentary evidence, alternative evaluation, organization governance and HLD/Detailed Design engines.

## Delivered

- A dedicated **Advanced Review Workbench** (`/review`) accessible from the local Studio.
- A guided form for facts, quotes and evidence controls, with advanced JSON inputs where required.
- Local PowerPoint text indexing; SHA-256 and citation checks; explicit scope and provenance links.
- Comparison of authored architecture alternatives, organization-scoped policy checks, risk and decision review.
- Draft HLD, Detailed Design, coverage matrix and ADR outputs.
- Local review persistence, ZIP export and ZIP reimport with source revalidation.
- A fictional EDI example allowing a complete walkthrough without enterprise data.
- Local session-token protections, strict input-size constraints and safe import-path handling.

## Recorded release verification

The delivered 1.18.0 release reported **659 successful software tests out of 659** and an isolated package installation. The synthetic end-to-end run generated review, risk, HLD, Detailed Design, coverage and ADR artifacts. These checks validate the implemented workflow; they do not establish independent correctness of every architectural judgment or authenticate human approvals.

## Boundaries

The input requirements, facts, alternatives and policy statements must be authored or reviewed explicitly. The interface does not automatically derive a full architecture from free-form text, does not use the LLM on opening the workbench, and does not create enterprise approvals. Local service is loopback-only by default; no enterprise SSO or application-level encryption is present.

No real customer document is part of the distribution. The source archive includes Git history; no external GitHub repository was modified by this delivery.

## Run

```bash
python -m iaf app --open
```

Select **Atelier de revue avancée** → **Explorer un cas fictif** → **Exécuter la revue**. Full details: [English workbench guide](../review-workbench.md).

This English documentation is a localization add-on to the existing 1.18.0 code, not a new runtime release.
