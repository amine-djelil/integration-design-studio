# Vérification v1.19.2 — dossiers lisibles après mise à jour du moteur (T-A01)

- `unittest-730.log` : **730 cas exécutés, 730 réussis** (CPython 3.13 ; même total sur CPython 3.10 en trois lots 171 + 299 + 260), dont les 8 cas de `tests/test_engine_upgrade.py`.
- `ci-replay.txt` : 22 étapes des cinq jobs de `.github/workflows/check.yml`, rejouées localement, toutes réussies.
- `wheel-smoke.json` : roue 1.19.2 installée hors arbre ; création d'un projet Studio et démos rejouées.
- `studio-upgrade-e2e.json` : la page `/` pilotée par jsdom contre un serveur lancé depuis une **copie modifiée** du paquet,
  après création du projet par l'arbre d'origine. Scénario 1 : un commentaire ajouté à `demo.py` (reproduction de l'audit)
  → dossier lisible, « recalculé à l'identique », décision possible. Scénario 2 : un libellé de constat modifié →
  dossier lisible, « résultat différent », formulaire de décision masqué, rejeu → version 2 cohérente.
- `review-e2e.json` : non-régression de l'atelier `/review` (scénarios de la 1.19.1).

Ce que ces journaux ne prouvent pas : la distinction entre une archive altérée et un moteur qui calcule autrement
quand l'empreinte a changé (limite documentée dans ADR-032), ni le comportement sous Windows et Python 3.12.
