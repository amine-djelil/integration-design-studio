# IAF Studio documentation — index

[Version française (README du projet)](../README.fr.md) · [Project README](../README.md) · [Quick start](../START-HERE.md)

This index provides an **English reading path for IAF Studio 1.26.0**, while preserving the original French documentation and exact JSON/schema/CLI names. The source distribution includes French historical research, ADRs and legacy verification logs. Those historical primary records are preserved and are **not represented as fully translated** by this index.

## Start and operate

| Topic | English documentation | French source |
|---|---|---|
| Overview, capabilities and limitations | [README](../README.md) | [README](../README.fr.md) |
| Five-minute start | [Quick start](../START-HERE.md) | [Démarrer](../COMMENCER-ICI.md) |
| Read-first instructions | [Read first (v1.18, historical)](releases/LIRE-EN-PREMIER.en.md) | [Lire en premier (v1.18, historique)](releases/LIRE-EN-PREMIER.md) |
| Existing Studio workflow | [Studio guide](studio-guide.md) | [Guide Studio](studio-guide.fr.md) |
| Review workbench, interface inventory and pre-analysis | [Review workbench guide](review-workbench.md) | [Atelier de revue](review-workbench.fr.md) |
| Rules of your organization on the interfaces | [Interface rules](interface-rules.md) | [Règles sur les interfaces](interface-rules.fr.md) |
| Measure the pre-analysis on your own decks | [Measure](measure-preanalysis.md) | [Mesurer](measure-preanalysis.fr.md) |
| Signed decision records (SSH signatures, optional) | [Signed decisions](signed-decisions.md) | [Décisions signées](signed-decisions.fr.md) |
| Knowledge ingestion, styles, upstream LLM assistance, verdict, MADR/CALM, expert metrics (v1.19) | [Knowledge & assist guide](knowledge-and-assist.md) | [Guide](knowledge-and-assist.fr.md) |
| PowerPoint evidence review | [Document evidence](architecture-evidence-review.md) | [Revue de preuves](architecture-evidence-review.fr.md) |

## Architecture, contracts and decisions

| Topic | English documentation | French source |
|---|---|---|
| Reference architecture and pillars | [Architecture overview](architecture.md) | [Architecture](architecture.fr.md) |
| Canonical model and module contracts | [Contracts](contracts.md) | [Contrats](contracts.fr.md) |
| Evaluating architecture alternatives | [Decision evaluation](architecture-decision-evaluation.md) | [Évaluation](architecture-decision-evaluation.fr.md) |
| HLD, Detailed Design and coverage | [Design dossiers](architecture-design-dossiers.md) | [HLD / Detailed Design](architecture-design-dossiers.fr.md) |
| Organization policies and ADRs | [Organization governance](organization-governance.md) | [Gouvernance de l'organisation](organization-governance.fr.md) |
| Technical design requirements | [Technical warrants](technical-warrants.md) | [Garanties techniques](technical-warrants.fr.md) |
| Historical design decisions | [ADR index and decision summaries](ADR-INDEX.md) | [ADR files](decisions/ADR-030.fr.md) |

## Automation and AI

| Topic | English documentation | French source |
|---|---|---|
| Optional LLM-assisted review | [LLM advisory](llm-assisted-review.md) | [Assistance LLM](llm-assisted-review.fr.md) |
| Git-native review and CI | [Git-native CI](git-native-ci.md) | [Revue Git](git-native-ci.fr.md) |
| Synthetic architecture validation | [Campaign guide](architecture-validation-campaign.md) | [Campagne](architecture-validation-campaign.fr.md) |
| Rating-challenge method | [Rating challenges](semantic-rating-challenges.md) | [Contestation des appréciations](semantic-rating-challenges.fr.md) |

## Governance and release

| Topic | English documentation | French source |
|---|---|---|
| Project authority and decision process | [Governance](../GOVERNANCE.md) | [Gouvernance](../GOVERNANCE.fr.md) |
| Contribution rules | [Contributing](../CONTRIBUTING.md) | [Contribuer](../CONTRIBUTING.fr.md) |
| Version 1.18 release overview | [Release notes](releases/IAF-v1.18.0-RELEASE.en.md) | [Livraison](releases/IAF-v1.18.0-RELEASE.md) |
| Compact handoff context | [Compact state](STATE-COMPACT.md) | [Contexte compact](STATE-COMPACT.fr.md) |

## Other material preserved in the distribution

The original French documentation remains authoritative for **historical, version-specific** investigations (CALM comparisons, audit of provenance, model evolution, older behavior workflows, qualification protocols and past release verifications). English functional guides above are **faithful operational counterparts**, not word-for-word translations of every archived record. Some reference material was already in English.

If a field, CLI flag, interpretation, security restriction or schema description appears ambiguous, use the **actual contract in `iaf/schemas/`** and the current software's help as the machine-readable authority. An English summary must never relax controls in the underlying French source or executable contract.

## Principle to remember

**A software check passing is not an architecture approval.** Evidence presence, architectural suitability, organization authority and human approval are separate claims. IAF evaluates architecture design; it does not execute target business-integration flows.
