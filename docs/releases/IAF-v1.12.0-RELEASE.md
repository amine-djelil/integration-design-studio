# IAF Studio v1.12.0 — Dossiers HLD et Detailed Design

## Objet

Passer de l'annexe de revue v1.11 à un **dossier d'architecture de travail**, divisé en HLD, Detailed Design, couverture des informations et projection JSON réutilisable. IAF ne construit pas des flux exécutables et ne valide pas automatiquement une solution technique.

## Développé

- Contrat JSON fermé `architecture-design-details/0.1` et schéma exportable, avec SHA de décision, option candidate, classe de confidentialité, composants et frontières, échanges, contrats, critères et contrôles transverses.
- Références croisées explicites ; refus des participants, étapes, contrats, exigences, contrôles et citations non liés ou obsolètes.
- `evaluate-decision --design-details ...` produit `HLD-DRAFT.md`, `DETAILED-DESIGN-DRAFT.md`, `DESIGN-COVERAGE.md`, `DESIGN-DOSSIER.json`. L'ancienne commande reste utilisable sans option supplémentaire.
- Diagramme Mermaid **du chemin déclaré seulement**, alternatives, risques, axes de qualité, propriétaires et points à arbitrer. Aucun mécanisme technique inventé.
- Validation des champs manquants et de la qualification des six thèmes : sécurité, fiabilité, observabilité, performances, confidentialité et gouvernance.
- Validation de la provenance et protection des dossiers non synthétiques contre une sortie dans un checkout Git ; démonstration CI entièrement fictive.
- Correction de l'écart entre version du paquet et version affichée par la CLI ; récupération d'une fixture v1.11 oubliée dans le paquet source.

## Exécution rapide

```bash
python -m iaf evaluate-decision \
  --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --stress examples/stress/synthetic-order-stress.json \
  --dependencies examples/decision/synthetic-order-dependencies.json \
  --design-details examples/decision/synthetic-order-design-details.json \
  --output /tmp/iaf-v112-review
```

## Limites

Statut toujours `NOT_DECIDED` pour la validité et `NOT_RECORDED` pour la décision ; les empreintes de contrats sont **déclarées**, non vérifiées sur des fichiers de contrat externes. Les documents HLD/DD sont des brouillons Markdown et JSON, pas des documents contractualisés ni un déploiement physique. L'interface Studio graphique n'a pas été enrichie sur cette tranche. Aucun projet réel n'est inclus dans la distribution.

## Tests

Voir `verification/v1.12/VERIFICATION.md` pour la non-régression, les tests ciblés, la validation d'intégrité et les commandes réexécutables.

## Résultat de validation final

**467/467 tests réussis**, 22 modules, 34 nouveaux tests. Le scénario synthétique produit trois rapports Markdown et un dossier JSON, avec **5 lacunes documentaires** signalées. Les dossiers antérieurs restent compatibles sans `--design-details`. Le rapport de tests fait foi dans `verification/v1.12/VERIFICATION.md`.

**Installation isolée :** paquet Python `1.12.0` construit et installé sans dépendance réseau ; revue HLD/DD produite depuis `/tmp` avec le même dossier synthétique.
