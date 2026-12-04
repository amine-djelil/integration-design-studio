# IAF v1.12 — Rapport de vérification

- Date : 6 novembre 2026.
- Commande : `python -m unittest discover -s tests -q`.
- **Résultat : 467 tests sur 467 réussis**, 22 modules, `Ran 467 tests in 117.221s / OK` (voir `ALL-TESTS.log`).
- 34 nouveaux tests `test_design_dossier.py` : contrat, versions et SHA, références inter-objets, citations liées, Markdown, pertes de données, stabilité et compatibilité de CLI.
- Vérification de syntaxe, blancs, schémas et parité examples/fixtures : `python tools/check.py` → valid.
- Export de schémas : `python -m iaf schemas --output /tmp/...` → `architecture-design-details.schema.json` présent.
- Scénario intégral (uniquement fictif) : `evaluate-decision` avec `--stress`, `--dependencies` et `--design-details` : quatre nouveaux livrables générés. Le dossier signale 5 informations à compléter et n'approuve aucune architecture.
- Un lancement initial parallèle des tests a subi des collisions d'empreinte pendant la modification des sources. Les modules concernés ont été rejoués isolément, puis **la suite complète unique, séquentielle, a réussi**. Le chiffre de 467 est celui de cette dernière suite, non l'agrégation des essais partiels.
- Aucun document client inclus ; les échantillons sont synthétiques.

## Reproduire

```bash
python tools/check.py
python -m unittest discover -s tests -q
python -m iaf evaluate-decision --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --stress examples/stress/synthetic-order-stress.json \
  --dependencies examples/decision/synthetic-order-dependencies.json \
  --design-details examples/decision/synthetic-order-design-details.json \
  --output /tmp/iaf-v112-review
```

La complétude documentaire et l'exactitude logicielle ne démontrent pas la validité de décisions d'architecture ; les auteurs et reviewers doivent les arbitrer.

## Installation isolée du paquet

- `python -m pip wheel --no-deps --no-build-isolation . -w /tmp/wheels` → `integration_architecture_framework-1.12.0-py3-none-any.whl`.
- `python -m venv /tmp/iaf-venv` puis `pip install --no-index --no-deps <wheel>` : installation réussie.
- Depuis `/tmp`, `python -m iaf --version` → `1.12.0`, suivie de `evaluate-decision --design-details` : HLD, DD, couverture et JSON générés, 5 points ouverts, aucune approbation.
