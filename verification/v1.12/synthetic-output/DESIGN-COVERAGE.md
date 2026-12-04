# IAF — Couverture du dossier de conception

**DRAFT — HUMAN_REVIEW_REQUIRED.** Aucun choix technique ou jugement de conformité n’a été inféré.
Une déclaration reprise ici ne vaut ni preuve de faisabilité ni validation de son sens.

- Classification : `synthetic`
- Candidat proposé (non approuvé) : `sync`
- Revue source : `1be5de063aa9d1c563715320b84db7686ed5ca94ae32e7c3ffcb19c239f7b81c`
- Source SHA-256 : `4c9324017d61ea9da6e9d986fa897495f75cd3a30b5829cf75e27211e7cd75bf`
- Détails saisis SHA-256 : `5127ba0221913d8ad867c07be373410f0fc074a999b99367d05af407579f0f27`
- Statut de la revue : **REVISION_REQUIRED**
- État du dossier : **NEEDS_DESIGN_DETAIL**
- Architecture approuvée : **NON**

## Couverture déclarative (pas un score de validité architecturale)

| Domaine | Détails fournis | Éléments attendus |
|---|---:|---:|
| participants | 3 | 3 |
| exchanges | 2 | 2 |
| contracts | 1 | 1 |
| criteria | 3 | 3 |
| cross_cutting | 6 | 6 |

## Traçabilité exigences → conception → critères → contrôles → preuves

| Exigence | Étapes déclarées | Critères | Contrôles | État des preuves (option candidate) |
|---|---|---|---|---|
| order-acceptance | receive | acceptance | ack | acceptance=EVIDENCE_GAP |
| order-identity | receive, invoke | idempotency | idempotency | idempotency=DIVERGENT_DECLARATIONS |
| erp-contract | invoke | service | service | service=DECLARATIONS_SOURCED_INTERPRETATION_REQUIRED |

## Réserves issues de la revue de décision

Statut de la revue : **REVISION_REQUIRED** ; réserves : 5.
La couverture documentaire ne clôt pas les conflits et écarts de preuve déjà constatés.

## Points non spécifiés et responsables

| Section | Objet | Élément à compléter | Owner | Justification |
|---|---|---|---|---|
| DD/contract | order-json | compatibility | erp-owner | Contract semantics not documented |
| DD/exchange | invoke | acknowledgement | erp-owner | Operational property not specified |
| DD/exchange | invoke | idempotency | erp-owner | Operational property not specified |
| HLD/cross-cutting | security | open_design_point | security-owner | OAuth/secret distribution requires security owner review |
| HLD/cross-cutting | performance | open_design_point | business-owner | Peak load and timeout bounds not provided |

## Règles de lecture

- `documented` signifie **déclaré**, pas validé par expertise.
- `NOT_SPECIFIED` implique une question à instruire, pas nécessairement une non-conformité.
- L’option reste **proposée** ; tous les arbitrages exigent une décision humaine.
- Les citations textuelles démontrent la présence d’énoncés, pas leur vérité métier.
