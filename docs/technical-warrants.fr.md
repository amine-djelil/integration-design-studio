# IAF v1.17 — Contrôle des garanties techniques déclarées

[English version](technical-warrants.md) · [Index de la documentation (anglais)](README.md)


## Pourquoi

Un jugement favorable peut être incohérent avec une **exigence projet** même en l'absence de politique d'organisation. Le contrôle `architecture-technical-warrants/0.1` compare une valeur attendue et une propriété de l'architecture candidate **encodées explicitement par un humain** et reliées à la décision et à une exigence existante.

Ce contrôle ne produit ni architecture exécutable ni jugement sémantique autonome. Il n'effectue aucun appel au LLM et n'infère aucune nouvelle valeur depuis le texte libre.

## Modèle et garanties

Chaque contrôle déclare : option et critère existants, identifiant d'exigence lié au critère, attribut, unité, opérateur, valeur attendue, périmètre `{system, flow, environment}`, valeur observée ou inconnue, éventuels identifiants de citations déjà autorisées, propriétaire et justification.

- **Périmètres égaux** : comparer la valeur déclarée sans conversion d'unité implicite.
- **Périmètres différents** : `DIFFERENT_SCOPE_NOT_COMPARED`, jamais un écart inventé.
- **Valeur inconnue** : `UNRESOLVED_DESIGN_FACT`; ne pas la convertir en `false`.
- **Valeurs incompatibles** : `DECLARED_REQUIREMENT_TENSION`. Si l'appréciation était favorable, ajouter `FAVORABLE_WITH_DECLARED_TECHNICAL_TENSION`.
- **Valeurs compatibles** : `NO_DECLARED_TENSION`, **pas** `COMPLIANT`.
- **Preuves** : toute citation est vérifiée comme liée à l'option et au critère ; une citation présente ne prouve ni l'interprétation ni la mesure réelle. Absence de citation : `DECLARED_ONLY_OR_EVIDENCE_UNVERIFIED`.
- **Intégrité et sécurité** : le contrôle référence les empreintes exactes de la requête de décision et de la revue source ; entrées strictes, tailles plafonnées et classification obligatoire. Les dossiers internes/restreints ne sont pas écrits sous Git.

Les unités v1.17 sont des libellés, booléens ou entiers non négatifs (`count`, `ms`, `seconds`, `messages_per_second`). Aucune conversion automatique ni supposition sur leur équivalence métier.

## CLI

Exemple synthétique :

```bash
python -m iaf evaluate-decision \
  --source examples/architecture_benchmark/cases/event-fanout/source.pptx \
  --assessment examples/architecture_benchmark/cases/event-fanout/assessment.json \
  --file examples/technical_warrants/cases/event-fanout/decision.json \
  --technical-warrants examples/technical_warrants/cases/event-fanout/warrants.json \
  --output /tmp/iaf-tech-review
```

Produit `TECHNICAL-WARRANTS.md` et une section `technical_warrants` dans `result.json` et `DECISION-REVIEW.md`. Si `--design-details` est fourni, les HLD/DD/matrice de couverture rappellent aussi les garanties déclarées et leurs lacunes pour l'option candidate.

```bash
python -m iaf benchmark-technical \
  --corpus examples/technical_warrants/manifest.json \
  --benchmark examples/architecture_benchmark/manifest.json \
  --output /tmp/iaf-tech-benchmark
```

Le corpus est **mainteneur-rédigé** et figé par empreinte : 6 appréciations favorables volontairement incohérentes et 6 témoins compatibles couvrant SAP, pub/sub, ESB→iPaaS, transcodification, agent IA et EDI. Aucun de ces chiffres n'est un taux de justesse architecturale.

## Recueil d'avis externes

Le benchmark exporte `EXPERT-REVIEW-TEMPLATE.json`, **vierge**. Les relecteurs doivent d'abord recevoir les besoins, modèles candidats, sources et contraintes, sans voir le benchmark, ses annotations ni les rapports d'IAF (le kit aveugle v1.15 est utilisable).

Chaque jugement relie `{case_id, check_id, reviewer_id, reviewed_on, judgment, rationale}` à la version de corpus (`corpus_sha256`). Deux avis concordants et déterminés permettent **uniquement une comparaison aux consensus auto-déclarés** ; les désaccords, absences ou états indéterminés sont rapportés à part. Le moteur ne peut pas authentifier les identités ni l'indépendance des relecteurs.

Quand de vrais avis sont disponibles, fournir le fichier dans un répertoire privé autorisé :

```bash
python -m iaf benchmark-technical \
  --corpus examples/technical_warrants/manifest.json \
  --benchmark examples/architecture_benchmark/manifest.json \
  --reviews /chemin-prive/avis-experts.json \
  --output /chemin-prive/iaf-comparaison
```

Le rapport `EXPERT-COMPARISON.md` compte les accords, désaccords, points insuffisamment revus et la matrice de comparaison **uniquement si des avis réels sont fournis**. Un protocole d'organisation doit authentifier les personnes et garantir leur indépendance. **Aucun avis externe n'est fourni avec la v1.17.**

## Limites de réutilisation

- Une exigence projet encodée avec un seuil inventé reste une hypothèse ; le lien à un `requirement_id` n'authentifie pas la valeur du seuil.
- Une mesure de design déclarée n'est pas une mesure de performance, ni une preuve de fonctionnement d'une intégration.
- Une absence de conflit ne constitue pas une validation positive de l'architecture.
- La pertinence des opérateurs et des attributs reste sous la responsabilité des architectes.
- Ne pas confondre le test de la règle de comparaison avec une évaluation indépendante du raisonnement de conception.
