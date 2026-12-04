# Procédure integration-review version 1

Utiliser pour préparer une revue d’architecture d’intégration à partir d’un dossier figé.

1. Lire docs/architecture.md et docs/contracts.md. Vérifier les références du Run et
   obtenir le rapport CLI ; ne pas reconstituer des versions à partir de souvenirs.
2. Distinguer besoin métier, hypothèse, règle applicable et capacité de plateforme.
3. Réaliser les contrôles obligatoires avec `python -m iaf ... run`. Conserver son
   code de sortie et le rapport même si le mode est Partial ou Blocked.
4. Examiner les dépendances manquantes et les compromis sans inventer de faits.
5. Produire, si une règle assisted existe, une contribution conforme au contrat
   retourné par `guidance`. Citer exclusivement les SourceSnapshot du dossier.
6. Indiquer fournisseur/modèle réellement utilisés et prompt_version
   `integration-review/1`. Si l’information est inconnue, l’indiquer explicitement.
7. Laisser les demandes d’arbitrage à l’architecte. Ne jamais exécuter la commande
   decision pour approuver un dossier réel, même pour faire passer une CI.

Sortie : observations consultatives sourcées, incertitudes et questions. Une citation
prouve la provenance déclarée, pas la justesse du raisonnement. Une absence de
source bloque une affirmation factuelle ; ne pas inventer une citation de remplacement.
