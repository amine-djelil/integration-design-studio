# Vérification IAF Studio 1.8.0 — 6 novembre 2026

## Sources et contrat

- Source de la version : tag Git `v1.7.0`, puis commit v1.8.
- Nouveau contrat JSON fermé : `architecture-decision-evaluation/0.1`.
- Entrées synthétiques et documentation en `examples/decision` et `examples/evidence`.
- `python tools/check.py` : OK (syntaxe, espaces, schémas JSON, fixtures embarquées).
- `python -m iaf schemas --output ...` : OK, 30 schémas exportés.

## Test et installation

16 modules `unittest` exécutés localement séparément ; les logs sont présents
sous `logs/`. **337 tests réussis**, dont 24 tests nouveaux pour l'évaluation
de décisions et 313 tests historiques. Les tests ne sont pas remplacés par un
simple comptage de fonctions.

Paquet construit avec `python -m pip wheel --no-deps --no-build-isolation ...` ;
installation dans un environnement Python vierge avec `pip install --no-index
--no-deps`. Vérification de la version `1.8.0`, de la fixture et du schéma
embarqués ; exécution de la CLI depuis `/tmp` : sortie `REVISION_REQUIRED`,
6 lignes de matrice, 5 réserves documentaires, approbation `NOT_RECORDED`.

## Sémantique des preuves

Un test réussi prouve que le **programme suit les règles implémentées**, pas que
les choix techniques d'un dossier client ont reçu une décision favorable.
Dans les cas synthétiques, les contrôles de preuve et les comparaisons sont
reproductibles. Un humain reste responsable de l'interprétation des citations,
contraintes, arbitrages et de la décision finale.

Aucune donnée du dossier confidentiel n'est incluse dans cette livraison.
