# IAF 1.8 — Évaluation des alternatives avec preuves et exigences

[English version](architecture-decision-evaluation.md) · [Index de la documentation (anglais)](README.md)


## Finalité

Relier **une exigence → un critère de conception → une question de contrôle →
une affirmation contextualisée → une alternative**. Les documents et leur
présence sont vérifiés séparément de leur interprétation architecturale.
L'outil ne calcule pas un score de « validité » et ne choisit pas une solution
à la place du responsable d'architecture.

Le moteur réutilise sans conversion silencieuse les contrats existants :
`design-brief/0.1`, `design-options/0.1` et `architecture-assessment/0.1`.
Le contrat fermé ajouté est `architecture-decision-evaluation/0.1` ;
export JSON Schema : `iaf/schemas/architecture-decision-evaluation.schema.json`.

## Exécution locale — exemple entièrement synthétique

```bash
python -m iaf evaluate-decision \
  --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --output ../decision-test
```

Produits : `result.json`, `DECISION-REVIEW.md`, `ADR-DRAFT.md`.
`ADR-DRAFT.md` ne contient **jamais** d'approbation. Code retour 0 = commande
techniquement réussie ; statut métier dans `result.json` :
`REVISION_REQUIRED` ou `HUMAN_REVIEW_REQUIRED`.

## Contrats et interprétation

- `assessment_sha256` épingle **l'entrée** de revue documentaire ; le moteur
  relit lui-même le PowerPoint original, revérifie son empreinte et ses citations.
  Modifier la source ou la revue exige une nouvelle qualification explicite.
- `brief` contient les exigences, critères d'acceptation et participants du design.
- `options` contient la comparaison commune de toutes les alternatives ; les
  appréciations `favorable/unfavorable/uncertain` sont **déclarées**, pas calculées.
- `criterion_links` relie chaque critère à ses exigences et aux contrôles du
  dossier ; doublons et références inconnues sont rejetés.
- `evidence_bindings` relie chaque couple option/critère aux affirmations
  explicitement contextualisées. La comparaison refuse une citation provenant
  d'un autre sujet, d'une autre propriété ou d'un autre périmètre exact.
- Les justifications manquantes dans **n'importe quelle** alternative,
  les contrôles P0/P1 absents de la comparaison et les exigences non reliées
  restent visibles et maintiennent la revue en état `REVISION_REQUIRED`.
- Le rapport reprend les **références, leur rôle et leurs limites** du contrôle
  documentaire ; une guidance générale n'est pas présumée politique interne.

`EVIDENCE_GAP`, `SOURCE_UNVERIFIED`, `DIVERGENT_DECLARATIONS`,
`JUSTIFICATION_MISSING` et `CONTROL_EVIDENCE_GAP` ont des sens distincts.
`DECLARATIONS_SOURCED_INTERPRETATION_REQUIRED` signifie : les déclarations
citées existent dans le document ; cela **ne** qualifie **pas** leur pertinence.
Un `unfavorable` sur un critère `mandatory` donne
`POTENTIAL_MANDATORY_CONFLICT` à instruire, sans rejeter automatiquement le pattern.

**Aucun score pondéré ni classement automatique** : même deux appréciations
identiques ne prouvent pas l'équivalence des options. Seul l'architecte peut
interpréter les compromis, risques, sources, hypothèses et règles applicables.

## Confidentialité

Les exemples livrés sont synthétiques. La source originale PowerPoint reste
locale, jamais copiée dans le résultat. Les rapports `internal` et `restricted`
sont refusés lorsqu'on tente de les écrire dans un checkout Git ; ils doivent
être stockés hors d'un dossier versionné. La CI ne traite que les fixtures
synthétiques et n'émet aucune donnée d'un dossier client.

## Vérification et limites

```bash
python -m unittest tests.test_decision_evaluation -v
python -m iaf schemas --output ../schemas-v18
```

L'évaluation est déterministe, reproductible, attentive aux empreintes,
aux références et aux périmètres. Le **raisonnement architectural argumenté**,
l'interprétation de visuels et la qualification de règles d'entreprise restent
à consolider par une revue experte. L'IA facultative n'est pas requise.
