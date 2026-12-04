# IAF v1.13.0 — vérifications reproductibles

## Périmètre

Le périmètre est **l'assistance à la revue de choix d'architecture**, pas la génération/exécution de flux ni la qualité d'une réponse LLM réelle. Le code du noyau reste indépendant d'un fournisseur et d'un abonnement API.

## Résultats vérifiés

- **509/509 tests logiciels** réussis en 119,709 s, répartis en 23 fichiers `test_*.py`. Comparaison à la base v1.12 (467 tests) : **42 nouveaux tests** dans `test_llm_review.py`.
- `python tools/check.py` : syntaxe Python, espaces, schémas, fixtures distribuées : valides.
- `.github/workflows/check.yml` : chargement YAML réussi, revue LLM de CI **sans appel réseau**.
- `python -m iaf evaluate-decision` sur l'exemple **synthétique** : résultat produit.
- `python -m iaf llm-prepare` : requête/prompt SHA-liés au résultat.
- `python -m iaf llm-import` sur une **réponse fictive écrite pour le test** : un constat rattaché à `sync/idempotency`; références `duplicate-a` / `idempotency`; toujours `NOT_DECIDED` et `NOT_RECORDED` ; l'incohérence des preuves reste visible.
- `python -m iaf demo` : scénario de démonstration valide et rejouable.
- Paquet `1.13.0` : wheel créé hors ligne, installé dans un répertoire propre ; commande `python -m iaf llm-prepare` fonctionnelle via `PYTHONPATH` de l'installation.

## Tests de sécurité et frontières

Les tests couvrent l'absence de consentement réseau implicite, le refus d'envoi des données `internal/restricted`, l'absence de clé API, les fournisseurs ou identifiants invalides, l'interdiction de citations et de couples option/critère inventés, les JSON à champs inconnus ou dupliqués, les demandes périmées, les observations vides/ambiguës, la distinction « citation déclarée / validité sémantique ».

Le transport HTTP OpenAI et Anthropic a été **simulé** en injectant une fonction de réponse ; aucune requête HTTP réelle n'a eu lieu et aucune qualité d'analyse d'un modèle réel n'est attestée. Le champ `store:false` n'est pas une garantie absolue de non-rétention chez un fournisseur : ses modalités contractuelles s'appliquent.

## Rejouer

```sh
python -m unittest discover -s tests -q
python -m unittest discover -s tests -p 'test_llm_review.py' -q
python tools/check.py
python -m iaf evaluate-decision \
 --source examples/evidence/synthetic-orders.pptx \
 --assessment examples/evidence/synthetic-assessment.json \
 --file examples/decision/synthetic-order-decision.json \
 --output /tmp/review-fresh
python -m iaf llm-prepare --result /tmp/review-fresh/result.json \
 --output /tmp/llm-prompt-fresh
```

Le modèle de réponse doit contenir le SHA de **cette** nouvelle requête. Les exemples de vérification sont liés par SHA à une version précise de la sortie et servent de preuve de test, pas de réponses LLM indépendantes.

## Artefacts

- `unittest.log`, `hygiene.log`, `demo-smoke.json` : journaux et résumés.
- `REQUEST-SYNTHETIC.json`, `RESPONSE-SYNTHETIC.json`, `ADVISORY-SYNTHETIC.{json,md}` : essai fictif borné.
- `decision-smoke.json`, `llm-prepare-smoke.json`, `llm-import-smoke.json` : retours CLI.

Le PowerPoint client restreint et les autres documents client ne font partie ni des tests ni de la distribution.
