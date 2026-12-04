# Validation locale — IAF Studio 1.7.0

## Résultat

- **313 tests réussis sur 313** : modules exécutés séparément avec `python -m unittest -v tests.test_...`.
- `test_boundaries` nécessite `PYTHONPATH=tests:.` dans ce mode isolé (son import historique
  est configuré pour `unittest discover -s tests`).
- L'exécution globale `unittest discover -s tests` a dépassé la limite de temps de la session.
  Le statut 312/312 repose sur les quinze sorties complètes **individuelles**, pas sur
  une exécution globale achevée. Les nombres par module figurent dans `test-summary.json`.
- `tools/check.py` : contrôle syntaxe, espaces, fixtures et schémas terminé sans erreur.
- Exemple fictif PowerPoint : preuve absente, incohérence de déclarations, rapprochement
  de périmètres et provenance détectés sans approbation automatique.
- Étude d'un document restreint : 19 assertions humaines, 17 citations textuelles
  retrouvées et 2 justificatifs visuels explicitement non vérifiés ; 10 contrôles.
  **Les sources, identités et les rapports de ce dossier ne sont PAS inclus dans le produit.**

## Sens de la vérification

Le moteur prouve l'intégrité de la source, la présence des citations et la cohérence
sur des clés de périmètre explicitement déclarées. Il ne peut pas décider seul si
une affirmation humaine correspond à la sémantique de la diapositive ou si le
pattern sélectionné satisfait l'ensemble des exigences métier et non fonctionnelles.
La revue reste un support d'arbitrage documenté.

## Commandes

```bash
python tools/check.py
python -m unittest discover -s tests -v  # alternative : modules séparés
python -m iaf evidence-review --file examples/evidence/synthetic-assessment.json \
  --source examples/evidence/synthetic-orders.pptx --output ../revue-1.7
python -m iaf evidence-index --source examples/evidence/synthetic-orders.pptx \
  --classification synthetic --output ../index-1.7.json
```
