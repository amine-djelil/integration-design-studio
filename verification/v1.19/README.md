# Vérification v1.19 — rejeu indépendant

Rejeu de la version 1.19.0 (arbre de travail, ensuite commit `da0735d`) par l'audit technique indépendant
(`reviews/IAF-v1.18/01-technical-audit/IAF_V1.19_DELTA_REVIEW.md`).

- `unittest-711.log` : **711 cas exécutés, 711 réussis** (CPython 3.13 ; même total sur CPython 3.10 en trois lots).
- `ci-replay.log` : les 16 étapes du job principal de `.github/workflows/check.yml` rejouées localement, toutes réussies.
- `environment.json` : détail, dont l'écart entre les chiffres du CHANGELOG (655 → 707) et le décompte `unittest` (659 → 711).

Ces journaux attestent la régression logicielle, pas la pertinence des contrôles de référence ni des paraphrases
de patterns embarquées (constat D-07 du delta, à la main du mainteneur).
