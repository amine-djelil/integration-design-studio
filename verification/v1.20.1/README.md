# Vérification v1.20.1

- `unittest-753.log` : **753 cas exécutés, 753 réussis** (CPython 3.13 ; même total sur CPython 3.10 en trois lots 171 + 403 + 179).
- `ci-replay.txt` : 22 étapes des cinq jobs CI rejouées localement, toutes réussies.
- `archive-e2e.json` : archivage puis restauration depuis le Studio `/` et l'atelier `/review` (jsdom contre un serveur local réel).
- `review-e2e.json`, `wheel-smoke.json` : non-régression de l'atelier et de la roue 1.20.1.
