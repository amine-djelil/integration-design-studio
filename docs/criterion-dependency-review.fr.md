[English version](criterion-dependency-review.md)

# Critères interdépendants — v1.11

La relation `prerequisite_id → dependent_id` est **déclarée par un architecte**, non inférée par IA. Si un scénario explicite réévalue le premier critère, IAF marque les critères dépendants directs et transitifs comme **REASSESSMENT_REQUIRED_NOT_EVALUATED**. Aucune note, conformité ou preuve n'est propagée ; aucun classement d'options n'est réalisé.

Le contrat `criterion-dependencies/0.1` contient `decision_request_sha256`, `classification`, `edges` avec `prerequisite_id`, `dependent_id`, `reason`, `owner`. Sont refusés : SHA obsolète, classification discordante, doublons, boucle, cycle, références inconnues, plus de 120 dépendances. La revue doit rester attachée aux entrées versionnées.

Exemple autonome :

```bash
python -m iaf evaluate-decision \
  --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --stress examples/stress/synthetic-order-stress.json \
  --dependencies examples/decision/synthetic-order-dependencies.json \
  --output /tmp/iaf-v111-review
```

Livrables : `result.json`, `DECISION-REVIEW.md`, `STRESS-REVIEW.md`, `DEPENDENCY-REVIEW.md`, `ARCHITECTURE-DESIGN-ANNEX.md` et `ADR-DRAFT.md`.

L'annexe de conception relie exigences, critères, références de contrôles, lacunes et plans de vérification. **Ce n'est pas un HLD ou un Detailed Design approuvé ni un générateur de configuration technique.** Les hypothèses et les responsables sont déclarés, non authentifiés.

La détection de dépendances non déclarées, l'analyse sémantique autonome, l'impact chiffré, l'avis expert indépendant et les sections de conception détaillées restent hors de ce périmètre. Les données confidentielles ne doivent pas être copiées vers les exemples ou la CI.
