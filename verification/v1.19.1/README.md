# Vérification v1.19.1 — patch correctif de l'audit

- `unittest-722.log` : **722 cas exécutés, 722 réussis** (CPython 3.13 ; même total sur CPython 3.10 en trois lots 171 + 291 + 260 ; 11 nouveaux cas dans `tests/test_studio_provenance.py`).
- `ci-replay.txt` : 22 étapes couvrant les cinq jobs de `.github/workflows/check.yml`, rejouées localement, toutes réussies.
- `wheel-smoke.json` : roue 1.19.1 construite, installée hors de l'arbre source, démos et contre-épreuves sémantiques rejouées.
- `studio-e2e.json` : parcours de bout en bout de la page `/review` piloté par jsdom contre un serveur local réel (données synthétiques) ;
  chaque clé correspond à un constat de la revue du delta (D-02 à D-05).

Ces journaux attestent que le patch ne casse rien et que les comportements ajoutés sont observables ; ils ne disent rien de la
justesse d'une architecture examinée avec l'outil.
