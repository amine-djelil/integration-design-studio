# Vérification v1.20.0

- `unittest-745.log` : **745 cas exécutés, 745 réussis** (CPython 3.13 ; même total sur CPython 3.10 en trois lots 171 + 403 + 171).
- `ci-replay.txt` : 22 étapes des cinq jobs CI rejouées localement, toutes réussies.
- `wheel-smoke.json` : roue 1.20.0 installée hors arbre ; 30 contrôles embarqués, 44 avec les packs d'exemple ; ISA-M absent par défaut.
- `review-e2e.json` : non-régression de l'atelier `/review`.
- `reference-verification.md` : vérification en ligne de chaque référence citée.
