# Vérification v1.19.3

- `unittest-738.log` : **738 cas exécutés, 738 réussis** (CPython 3.13).
- `ci-replay.txt` : 22 étapes des cinq jobs CI rejouées localement, toutes réussies.
- `list-benchmark.txt` : temps de `Pilot.list()` avant et après le cache (T-A03).
- `wheel-smoke.json` : roue 1.19.3 installée hors arbre, démos rejouées, cache de liste actif au second appel.
- `studio-upgrade-e2e.json`, `review-e2e.json` : non-régression des parcours Studio `/` après mise à jour du moteur et de l'atelier `/review`.
