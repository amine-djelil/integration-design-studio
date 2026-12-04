# Procédure orchestration-review version 1

Utiliser pour examiner l’enchaînement d’appels, messages et activités humaines.

1. Identifier étapes, entrées/sorties, contrats, dépendances et propriétaire de chaque effet.
2. Distinguer fan-out, consommateurs indépendants et orchestration multi-appels.
3. Examiner erreurs partielles, compensations, corrélation et reprise.
4. Identifier toute décision métier et son autorité ; ne pas la déléguer implicitement
   à un moteur de transport ou à un agent.
5. Vérifier les preuves de versions et la cohérence des frontières entre modules.
6. Fournir une contribution consultative sous une règle assisted existante, avec
   prompt_version `orchestration-review/1`, sans approuver ni exécuter de transaction.
