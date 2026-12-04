# IAF — contexte de reprise minimal v1.13

**But** : valider la qualité de **conceptions d'architecture d'intégration** (besoin → alternatives → critères → règles sourcées → preuve → arbitrage → HLD/DD). Ne pas fabriquer de flux exécutables ; décision humaine obligatoire. Modèle agnostique ESB/iPaaS/LLM, IA facultative.

**État** : v1.12 livrée (467 tests) ; v1.13 ajoute une revue LLM **consultative** après `evaluate-decision`. La v1.13 ne change pas l'algorithme de conformité, HLD ou ADR. `llm-prepare` construit un contexte borné et une demande SHA-pinnée, `llm-import` vérifie l'import d'une réponse, `llm-call` propose OpenAI Responses / Anthropic Messages **uniquement sur données synthétiques** et avec consentement explicite. Seuls les IDs d'alternative, critère et preuve de la matrice sont autorisés ; statut `NOT_DECIDED`. Les appels externes n'ont pas été testés en réel.

**Démarrage** : `python -m iaf evaluate-decision --source examples/evidence/synthetic-orders.pptx --assessment examples/evidence/synthetic-assessment.json --file examples/decision/synthetic-order-decision.json --output /tmp/iaf-review` puis `python -m iaf llm-prepare --result /tmp/iaf-review/result.json --output /tmp/iaf-prompt`. Lire `docs/llm-assisted-review.md` et `docs/decisions/ADR-025.md`.

**Priorités suivantes** : revue experte comparée, extraction des diagrammes et propositions d'alternatives assistées mais séparées des assertions de preuve ; intégration UI au Studio ; adaptation des fournisseurs via gateway interne approuvée pour documents non synthétiques.

**Confidentialité** : aucune donnée client dans le code ni dans la CI ; pas de transfert externe de documents internes/restreints. Distinguer tests logiciels, cohérence documentaire et validation architecturale humaine.
