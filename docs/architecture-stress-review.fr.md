[English version](architecture-stress-review.md)

# v1.10 — Évaluer la robustesse d’une décision d’architecture

**Périmètre :** qualité d’une conception d’intégration et de ses arbitrages. Le
module `iaf.decision_stress` ne construit ni n'exécute de flux. Il reçoit un
**ensemble de scénarios hypothétiques, explicitement renseignés** par un
préparateur de revue ; il n’en infère pas les effets à partir d’un PowerPoint.

## Méthode et sources — distinguer inspiration et implémentation

- **Source de référence méthodologique :** Carnegie Mellon University,
  Software Engineering Institute, *Architecture Tradeoff Analysis Method®
  Collection* (description de la méthode, étapes 5–9, scénarios d’attributs
  qualité, points de sensibilité et de compromis),
  <https://www.sei.cmu.edu/library/architecture-tradeoff-analysis-method-collection/>.
  Consultée le **6 novembre 2026**. **Interprétation IAF :** les scénarios
  qualitatifs permettent d'interroger la robustesse de choix concurrents.
  **Limite :** IAF ne déroule ni la démarche ATAM complète ni sa priorité
  collaborative avec des parties prenantes identifiées ; il n’utilise pas
  les termes « point ATAM confirmé » ou « risque quantifié ».
- **Source complémentaire :** Microsoft, *What is the Azure Well-Architected
  Framework?*, <https://learn.microsoft.com/en-us/azure/well-architected/what-is-well-architected-framework>,
  consultée le 6 novembre 2026. **Interprétation :** les compromis sont
  contextuels aux objectifs métier et dimensions de qualité. **Limite :**
  ce référentiel décrit des charges Azure et **ne** devient pas une
  politique de l’entreprise ni une obligation universelle.
- **Source des appréciations des exemples :** auteurs des fixtures synthétiques,
  états `favorable`, `unfavorable` ou `uncertain` non vérifiés par une équipe
  d'architecture indépendante. Il n’existe pas de réponse métier automatique.

## Contrat d’entrée

`architecture-stress-cases/0.1` (schéma générable avec `python -m iaf schemas`)
contient : `id`, `classification`, `decision_request_sha256`, `scenarios[]`.
Chaque scénario comprend :

- `id`, `title`, `trigger`, `owner` et des `hypotheses` non vides ;
- `affected_criterion_ids` : critères du dossier réellement impactés selon
  l’auteur du scénario ;
- `effects[]` : **une appréciation et une justification pour chaque couple
  alternative × critère impacté**. Une option oubliée, même non préférée,
  invalide toute la revue.

Une empreinte différente, un niveau de classification divergent, un identifiant
inconnu, un doublon, une cellule manquante ou un champ non déclaré est rejeté.
Les contraintes bornent le dossier à 20 scénarios, chacun au plus 30 critères.

## Essai reproductible et sorties

```bash
python -m iaf evaluate-decision \
  --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --stress examples/stress/synthetic-order-stress.json \
  --output ../scenario-review

python -m tools.check_stress_corpus \
  --corpus examples/stress/synthetic-architecture-corpus.json \
  --output ../stress-oracles.json
```

Le dossier de revue contient `DECISION-REVIEW.md`, `STRESS-REVIEW.md`,
`ADR-DRAFT.md`, `result.json`. Le rapport décrit les conflits potentiels
sur critères `mandatory`, les inconnues et l’état documentaire ; distingue
les conflits **déjà déclarés en baseline** de ceux **introduits par hypothèse**.
Les sensibilités listent les changements d’état entre baseline et scénario.
Les compromis opposés ne concernent que deux critères **négociables** et
**deux alternatives** portant des déclarations opposées `favorable` / `unfavorable`.
L’état `uncertain` ne sert pas de valeur intermédiaire.

`review_tasks` relie le risque ou la lacune au scénario, à l'alternative, au
critère, à l'exigence d'origine, au contrôle, au propriétaire **déclaré** et à
la question de revue. L'exposition par alternative est un **inventaire de
scénarios, jamais un score**. `HUMAN_SCENARIO_REVIEW_REQUIRED` n'est pas un
verdict de conformité. Un code retour `0` indique la réussite **technique** de
la génération, et ne qualifie pas l'architecture.

Le corpus de 4 cas (EDI/ERP, stock/événements, transfert fichier, agent avec
écriture métier) contient **20 attentes rédactionnelles**. Un `MATCH` signifie
que le logiciel reproduit les attentes de test, **pas** que l’architecture est
approuvée par deux experts distincts.

## Non-couverture explicitement affichée

Les règles contextuelles de v1.9 ne sont **pas** recalculées si le scénario
change leurs variables d'entrée. Les dépendances entre critères ne sont pas
inférées. Les affirmations du document ne sont pas réinterprétées dans le
scénario, les effets restant hypothétiques. Il faut produire de nouveaux
scénarios, preuves ou observations et obtenir une nouvelle revue avant de
conclure sur une architecture. Le Studio conserve son formulaire existant ;
le nouvel outil est accessible par CLI/CI dans cette version.

## Confidentialité et autorité

La CI n'utilise que les fixtures fictives ; les dossiers `internal` et
`restricted` restent hors des dépôts Git. Aucune identité n'est authentifiée
par le champ `owner`. Les recommandations externes ne sont pas des politiques
internes, et un outil ne peut enregistrer une décision humaine qu'au travers
du mécanisme de gouvernance prévu, distinct de cette évaluation.
