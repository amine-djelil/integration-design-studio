# Vérification v1.21.0

- `unittest-797.log` : **797 cas exécutés, 797 réussis** (CPython 3.13).
- `unittest-797-py310.log` : les mêmes 797 cas sous CPython 3.10.20, réussis, dont 4 ignorés faute de `jsonschema` récent (T-F04).
- `ci-replay.txt` : rejeu local des **23 étapes** des cinq jobs CI, toutes réussies. Le relevé de la v1.20.1 en annonçait 22 : il omettait le job `benchmark-technical`.
- `review-e2e.json` : non-régression de l'atelier `/review` (jsdom contre un serveur local réel). Nouvelle vérification `prompt_fenced` : la requête est lue entre les marqueurs `IAF-UNTRUSTED-<nonce>`, et aucune alerte d'injection n'apparaît sur la démonstration.
- `archive-e2e.json` : archivage puis restauration depuis le Studio et l'atelier.
- `upgrade-e2e-*.json` : rejeu après mise à jour du moteur, pour les deux scénarios (résultat identique, résultat différent).
- `wheel-smoke.json` : la roue 1.21.0 s'installe dans un environnement vierge, ses démonstrations s'exécutent et `iaf audit-log verify` répond.
- Concurrence : `ConcurrentPilotTests` exécuté 60 fois de suite après correction, 60 succès sur 60. Avant correction, la course archivage/mise à jour échouait environ une fois sur 40 à 60.
