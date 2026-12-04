[English version](contextual-rule-qualification.md)

# IAF v1.9 — Qualification contextuelle des règles d'architecture

## Objectif

Déterminer **si une question d'architecture est pertinente dans le contexte déclaré**, sans confondre « applicable », « conforme » et « approuvé ». Le moteur ne choisit pas de pattern et ne fabrique pas de règles d'entreprise à partir de recommandations publiques. Entrées indépendantes du cloud, de l'iPaaS et du LLM.

Deux contrats versionnés sont ajoutés : `contextual-rulebook/0.1` et `contextual-design-context/0.1`. Les sources de chaque règle comprennent un URL HTTPS, l'auteur, la version, la date de consultation, le repère, une interprétation et ses limites. La présence de ces métadonnées ne garantit **pas** que la source soit toujours à jour ou qu'elle ait été validée par l'organisation.

Une règle a un `authority` (`external_guidance`, `organization_policy`, `platform_profile`) et un `governance_status` **déclaratif**. Il est interdit de transformer de la guidance externe en politique interne simplement en changeant son statut. Une politique `declared_adopted` reste à authentifier : le moteur ne gère pas l'autorisation des approbateurs.

L'applicabilité est calculée via une expression explicite `all` / `any` de comparaisons bornées `eq`, `in`, `gte`, `lte`. La sémantique est ternaire : `APPLICABLE`, `NOT_APPLICABLE`, `UNDETERMINED`. Une condition manquante ne vaut **jamais** `False`, même si une autre condition fausse peut suffire à conclure `NOT_APPLICABLE`.

Les faits de contexte sont attachés à une alternative et au SHA-256 du dossier de décision. Ils portent une `basis` (`assumption`, `human_declaration`, `document_claim`) et un auteur. Un fait tiré du document doit pointer vers une affirmation **de même propriété, valeur et périmètre exact** ; sa citation est revérifiée sur le PowerPoint par le moteur v1.8. Une citation présente ne vaut pas confirmation sémantique.

## Exemple synthétique : ordres ERP

```bash
python -m iaf evaluate-decision \
  --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --rulebook examples/contextual/synthetic-rulebook.json \
  --context examples/contextual/synthetic-order-context.json \
  --output ../v19-architecture-review
```

Résultats : `result.json`, `DECISION-REVIEW.md`, `CONTEXTUAL-RULES.md`, `ADR-DRAFT.md`. Le candidat reste proposé par un humain. Le statut `REVISION_REQUIRED` signifie que des éléments documentaires ou des qualifications manquent ; **ce n'est pas un refus automatique de l'architecture**.

## Limites importantes

- Pas d'extraction autonome du sens métier des diagrammes, ni de preuve de conformité plateforme.
- Les faits restent des assertions rédigées par un auteur ; une citation n'en valide que la présence littérale.
- Les guides de Microsoft, OWASP, NIST et EIP sont des **sources publiques de questions et de patterns**, pas des politiques d'entreprise.
- Aucun score de validité ou classement automatique, aucune génération de flux cible. Le propriétaire d'architecture tranche les arbitrages.
- Les entrées `internal` / `restricted` sont exclues du checkout Git comme les revues précédentes. Les exemples CI sont intégralement fictifs.

Voir `docs/expert-review-protocol.md` pour le corpus de qualification.
