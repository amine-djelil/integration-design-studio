# IAF Studio v1.11.0 — Revue des dépendances de critères

Livraison du 6 novembre 2026. Basée sur le commit v1.10 `293b3de`.

## Réalisé
- `criterion-dependencies/0.1` : graphe de liens **explicitement saisis**, bornés et attachés au SHA de la décision.
- Contrôles déterministes : cycle, référence manquante, doublon, classification, empreinte de décision, graphe trop grand.
- Impacts transitifs d'un scénario vers d'autres critères, marqués `REASSESSMENT_REQUIRED_NOT_EVALUATED`. Pas de notation propagée et pas d'approbation automatique.
- CLI `evaluate-decision --dependencies ...`, export de schéma, `DEPENDENCY-REVIEW.md`, annexe `ARCHITECTURE-DESIGN-ANNEX.md` (brouillon HLD/Detail Design ; ne génère pas une architecture validée).
- Exemple synthétique, tests de non-régression et ADR-023.

## Reprise rapide
`python -m iaf evaluate-decision --source examples/evidence/synthetic-orders.pptx --assessment examples/evidence/synthetic-assessment.json --file examples/decision/synthetic-order-decision.json --stress examples/stress/synthetic-order-stress.json --dependencies examples/decision/synthetic-order-dependencies.json --output /tmp/iaf-v111-review`

La branche de développement est locale ; aucune publication GitHub distante. Ne jamais ajouter les PowerPoint internes au dépôt de démonstration.
