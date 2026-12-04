# IAF Studio v1.13.0 — Assistance LLM facultative et contrôlée

## Livré

- Le cœur déterministe reste inchangé : aucune décision automatique, ni modification silencieuse des HLD/DD/ADR.
- `llm-prepare` crée une requête SHA-pinnée et un prompt versionné depuis le résultat `evaluate-decision`, sans inclure le PPTX d'origine.
- `llm-import` importe les observations d'un modèle ou d'un chat après validation stricte des couples alternative/critère, des citations et du SHA de la demande et de la décision.
- `llm-call` propose des adaptateurs OpenAI Responses / Anthropic Messages avec clé API d'environnement, requête explicite et classification `synthetic` uniquement ; pas de compte API intégré ni de réseau lors des tests.
- Rendu `ADVISORY.md` + `ADVISORY.json` marqués non approuvés ; provenance de l'appel, du modèle et de la réponse pour les appels API.
- ADR-025, procédure d'utilisation et CI de préparation **hors ligne**.

## Tests

Voir `verification/v1.13/VERIFICATION.md` et les logs. Les tests ciblés utilisent une réponse HTTP simulée et des fixtures fictives. Aucun résultat ne démontre la qualité de la génération d'un modèle réel ni la validité d'une architecture.

## Limitations

- Les prompts de v1.13 résument la matrice de décision, pas les diagrammes ni l'intégralité des sources. Les citations sont des références déclarées et ne constituent pas une validation de l'interprétation du LLM.
- Les données `internal/restricted` ne peuvent pas être envoyées aux API externes via `llm-call` ; un proxy approuvé et une politique de classification seront nécessaires pour un usage entreprise.
- Les adaptations ne créent pas de nouvelles alternatives validées ni de règles obligatoires ; elles ne modifient pas la conception HLD/DD, réservée à la révision humaine.
- Aucun appel API externe n'a été exécuté dans cette livraison ; les contrats des fournisseurs devront être vérifiés sur le compte de l'utilisateur.
