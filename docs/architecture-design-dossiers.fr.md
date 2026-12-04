# HLD / Detailed Design versionnés — IAF v1.12

[English version](architecture-design-dossiers.md) · [Index de la documentation (anglais)](README.md)


## Finalité

Produire **des brouillons de conception à revoir**, pas des flux exécutables ni une certification automatique de conformité. IAF réutilise le besoin, les participants, les étapes, les contrats (références et empreintes déclarées), les critères, les alternatives et les références de la revue. Les paramètres manquants restent des `NOT_SPECIFIED` avec responsable à désigner.

Le moteur **ne rédige pas** des règles de retry, schémas de sécurité, valeurs de timeout, garanties de livraison ou contrats d'erreur que les entrées ne fournissent pas. Un champ fourni reste `AUTHORED_UNVERIFIED` jusqu'à revue humaine. Même une couverture structurée complète ne signifie pas qu'une architecture est valide.

## Démarrage local, jeu entièrement synthétique

```sh
python -m iaf evaluate-decision \
  --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --stress examples/stress/synthetic-order-stress.json \
  --dependencies examples/decision/synthetic-order-dependencies.json \
  --design-details examples/decision/synthetic-order-design-details.json \
  --output /tmp/iaf-design-dossier-example
```

Productions supplémentaires (en plus de `result.json`, de la revue des options, des risques et de l'ADR) :

- `DESIGN-DOSSIER.json` : projection déterministe, classification, SHA du source/entrée/revue, couverture et éléments déclarés.
- `HLD-DRAFT.md` : objectifs, exigences, contexte logique, participants, alternatives et limites ; diagramme Mermaid des **seules étapes du besoin**.
- `DETAILED-DESIGN-DRAFT.md` : étapes, contrats, traitement des erreurs, idempotence, sécurité, observabilité, contrôles transverses et preuves rattachées.
- `DESIGN-COVERAGE.md` : matrice de couverture documentaire, inconnues et responsables pour comité.

Le schéma fermé `architecture-design-details/0.1` est publié dans `iaf/schemas` et exportable avec `python -m iaf schemas --output /tmp/iaf-schemas`.

## Responsabilités du contrat `architecture-design-details/0.1`

| Champ | Source | Garantie de validation |
|---|---|---|
| `decision_request_sha256` | Revue de décision | Empreinte exacte ; rejet des données périmées |
| `candidate_option_id` | Option proposée | Correspondance exacte ; jamais une approbation |
| `classification` | Dossier source | Interdiction d'une classification divergente |
| `components[].participant_id` | `design-brief.participants` | Référence connue et unique |
| `exchanges[].step_id`, `contract_id` | `design-brief.steps` | Échange et contrat déclarés ensemble |
| `contracts[].contract_id` | `design-brief.contracts` | Référence connue ; **le hash du fichier cible n'est pas revérifié** |
| `criterion_responses[].criterion_id` | Revue des critères | Référence unique et citations liées au **même critère** |
| `cross_cutting[].control_ids` | Revue des contrôles | Existence des contrôles et citations liées à ces contrôles |
| `source_claim_ids` | Citations déjà reliées à l'option choisie | Pas de référence hors contexte, mais **validité sémantique non certifiée** |

Pour chaque échange, les champs optionnels sont `acknowledgement`, `error_handling`, `idempotency`, `security`, `observability`. Leur absence fait apparaître une lacune. Les six thèmes transverses attendus sont : `security`, `reliability`, `observability`, `performance`, `privacy`, `governance`. Il faut qualifier chacun par `declared`, `open` ou `not_applicable`, avec explication, responsable et plan de vérification. `not_applicable` est une **déclaration**, non une exemption approuvée.

## Sécurité et confidentialité

- Les sources PPTX ne quittent pas la machine ; l'exemple et la CI contiennent exclusivement des données de synthèse.
- Les sorties `internal` et `restricted` sont **refusées dans un dépôt Git**. Stocker ces dossiers dans un répertoire local approprié et protégé.
- L'import JSON refuse les clés dupliquées ; les schémas sont fermés ; les références non connues et les empreintes périmées bloquent la création du dossier.
- Les libellés sont échappés en Markdown ; les identifiants du graphe sont générés, sans évaluer de contenu arbitraire.
- Le modèle ne réalise pas de ranking automatique, ne transforme pas une recommandation externe en politique interne et ne signe aucune décision.

## Critères d'acceptation de cette version

Le générateur doit être déterministe, conserver le lien source → décision → détail, identifier ce qui manque même quand les éléments principaux sont tous présents, ne pas confondre « renseigné » et « valide », et empêcher l'exposition accidentelle des sources restreintes dans la CI. Les tests logiciels ne remplacent pas une revue architecturale experte indépendante.

## Limites explicites

La production reste un brouillon Markdown/JSON et une **vue logique** Mermaid ; il ne s'agit ni d'une modélisation de déploiement physique ni de la capture automatique du sens des diagrammes PowerPoint. La justesse des mécanismes techniques saisis, des contrats et des exigences non fonctionnelles doit être décidée par l'architecte et les owners. La qualité des jugements devra être comparée à des revues expertes externes, sans inventer leurs conclusions.
