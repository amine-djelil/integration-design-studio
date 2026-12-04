# IAF v1.14 — Revue des politiques et décisions de l'organisation

[English version](organization-governance.md) · [Index de la documentation (anglais)](README.md)

**Finalité.** Examiner chaque architecture d'intégration proposée au regard des **règles, standards, contraintes obligatoires, ADR approuvés et dérogations déclarées d'une organisation donnée**. Cette revue complète (sans jamais la remplacer) l'évaluation technique et celle propre au projet. Elle n'exécute aucun flux d'intégration et n'approuve aucune architecture.

## Contrats et frontières

- `organization-policy-pack/0.1` : identifiant d'organisation versionné, classification, propriétaire, instantanés des sources référencées et catalogue des règles (`policy`, `standard`, `constraint`, `adr`) et des dérogations. Une règle possède un identifiant et une version immuables, des prédicats de périmètre, une attente technique, une période de validité, un cycle de vie, une sévérité, un propriétaire et un enregistrement d'approbation *déclaré par la source*.
- `organization-design-context/0.1` : identifiant d'organisation explicite, date de revue, SHA-256 de la demande de décision **exacte**, faits de contexte et faits de conception de **chaque alternative**. L'identifiant d'organisation est réservé, ne peut pas être injecté depuis un fait projet et doit correspondre au pack.
- Les références de source peuvent comporter un `snapshot_path` relatif au dossier du pack de politiques (ou à `--org-source-root`). Les fichiers sont lus localement et comparés par SHA-256. `SHA256_MATCH_ONLY` prouve l'intégrité des octets, **pas** l'autorité réelle, l'adoption ni la justesse de l'interprétation de la source. Une source sans instantané local reste `SNAPSHOT_NOT_VERIFIED`.
- Les faits de contexte et chaque alternative d'architecture sont épinglés par version et doivent être rédigés explicitement. Seuls les faits documentaires dont l'attribut, la valeur **et le périmètre** sont exacts peuvent hériter de la présence d'une citation. Une citation reste une interprétation non vérifiée.
- **Aucun service externe** n'est appelé pour la gouvernance. Un pack appartient à sa propre organisation, séparé du moteur générique et de la configuration LLM. Ne jamais versionner de politiques ou de projets internes réels dans des répertoires de fixtures publics.

## Une évaluation, pas une décision automatique

Chaque règle est examinée indépendamment pour son **cycle de vie** (`PROPOSED`, `SUPERSEDED`, `ACTIVE_DECLARED`, `EXPIRED`, etc.), son **applicabilité** (`APPLICABLE`, `NOT_APPLICABLE`, `UNDETERMINED`) et l'**alignement de la conception déclarée**. Un périmètre inconnu n'est pas traité comme une non-applicabilité. Les règles non applicables, expirées et proposées ne deviennent pas des obligations actives.

Les écarts obligatoires donnent `POTENTIAL_VIOLATION_REVIEW_REQUIRED` au lieu d'étiquettes de conformité définitives. Les faits manquants donnent `NOT_EVALUATED` ; une concordance déclarée produit `DECLARED_ALIGNMENT_NOT_APPROVAL`. Des règles obligatoires contradictoires applicables simultanément sont renvoyées à leurs propriétaires ; le moteur ne choisit pas silencieusement un ordre de priorité. Une dérogation déclarée est affichée mais **ne lève jamais automatiquement** une violation. Aucun résultat positif n'est une approbation ; IAF n'authentifie pas l'autorité de décision indiquée.

**Revue des dérogations (v1.21, T-C09).** `exception_review` liste chaque dérogation déclarée pour chaque option qu'elle vise, avec `lifecycle`, `applicability`, `effective_until`, `days_remaining`, `expires_within_30_days` et un statut `coverage` :

- `COVERS_DECLARED_GAP` : en vigueur et applicable à un écart obligatoire (violation potentielle, non évalué ou périmètre indéterminé). L'écart reste compté dans `mandatory_attention`.
- `NO_GAP_TO_COVER` : en vigueur et applicable, mais l'option ne présente aucun écart sur cette règle. Elle est probablement obsolète ou mal ciblée.
- `NOT_IN_FORCE` : pas encore en vigueur, expirée ou encore proposée.
- `OUT_OF_SCOPE` ou `SCOPE_UNDETERMINED` : ses prédicats `applies_when` ne correspondent pas ou ne peuvent pas être évalués.

Chaque ligne de la matrice porte aussi `exception_coverage` (`GAP_COVERED_BY_DECLARED_EXCEPTION` ou `NONE`). Le résumé ajoute quatre compteurs : `gaps_with_declared_exception`, `exceptions_expiring_within_30_days`, `exceptions_without_gap` et `exceptions_not_in_force`. `ORGANIZATION-GOVERNANCE.md` comporte une section « Dérogations déclarées ». L'alerte d'expiration ne concerne que les dérogations qui couvrent un écart.

## Exécuter l'exemple entièrement synthétique

```bash
python -m iaf evaluate-decision \
  --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --org-pack examples/organization/synthetic-organization-pack.json \
  --org-context examples/organization/synthetic-organization-context.json \
  --design-details examples/decision/synthetic-order-design-details.json \
  --output /tmp/iaf-org-review
```

Lire `ORGANIZATION-GOVERNANCE.md`, `DECISION-REVIEW.md`, `HLD-DRAFT.md`, `DETAILED-DESIGN-DRAFT.md` et `DESIGN-COVERAGE.md`. `result.json` contient la même évaluation épinglée sur la source et la décision. `python -m iaf schemas --output /tmp/iaf-schemas` exporte les deux contrats JSON. Rejouer les mêmes entrées avec la même date de revue produit la même sortie.

**L'exemple est entièrement fictif.** Une organisation réelle doit fournir ses *propres* politiques et décisions faisant autorité, ses propriétaires, ses enregistrements d'approbation et ses instantanés locaux. L'applicabilité et les faits exigent toujours une qualification experte ; les approbations restent des actes humains externes. Sans pack d'organisation, les HLD/DD indiquent explicitement `NOT_EVALUATED` au lieu de laisser supposer une conformité.

## Comment cela parvient au LLM

En v1.14, `llm-prepare --result ...` inclut dans le prompt **consultatif** les constats bornés de politique d'organisation, lorsqu'ils existent. Le prompt est épinglé par empreinte. Il ne confère aucune autorité au modèle et ne lui permet pas de lever des contraintes. Les API de modèles en direct restent sur option explicite et limitées aux données synthétiques. Les politiques humaines ou d'organisation et les documents restreints ne doivent pas être envoyés à un modèle externe sans passerelle privée autorisée séparément et sans contrôles des données.

## Limites délibérées

- Le pack est rédigé et chargé localement. Il n'authentifie **pas** le SSO de l'organisation, des certificats, des relecteurs ni des signatures ; les enregistrements d'approbation sont des déclarations.
- Le moteur compare des propriétés scalaires explicites et des prédicats de périmètre ; il ne déduit pas de propriétés techniques implicites à partir des diagrammes et ne prouve pas la justesse de l'architecture dans son ensemble.
- La complétude du catalogue de règles, la qualité sémantique des ADR, l'autorisation des dérogations et l'exactitude des propriétaires doivent être vérifiées par l'organisation.
- Aucune politique inventée, propre à une plateforme ou à une organisation, n'est embarquée dans le framework ; aucune exécution sur un iPaaS n'est requise pour cette revue d'architecture.
