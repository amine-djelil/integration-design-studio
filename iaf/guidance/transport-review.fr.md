# Procédure transport-review version 1

Utiliser pour examiner un contrat de livraison et ses modes d’échec.

1. Identifier producteur, consommateur, broker, acquittement et effet métier.
2. Examiner les cas écriture réussie/réponse perdue, redélivrance, ordre, doublon et
   résultat inconnu. Ne pas assimiler event_id et identité métier.
3. Identifier le propriétaire de l’idempotence et la preuve de son comportement.
4. Distinguer erreurs transitoires et rejets. Appliquer les politiques déclarées du
   contexte, sans transformer les règles de démonstration en norme universelle.
5. Évaluer la justification du batching, des délais et de la réconciliation.
6. Produire des constats via une règle assisted existante ; citer les sources du
   dossier, prompt_version `transport-review/1`. Ne pas modifier le runtime.

Sortie : incertitudes et observations pour arbitrage, sans certifier une livraison réelle.
