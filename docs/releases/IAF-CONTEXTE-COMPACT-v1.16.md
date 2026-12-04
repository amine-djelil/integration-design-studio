# Reprise rapide IAF v1.16

But : outil neutre pour concevoir, évaluer et documenter les architectures d'intégration ; **pas** générateur de flux exécutables. Règles générales distinctes des contraintes/ADR propres à l'organisation ; données sourcées, aucune approbation automatique.

Base v1.15 : 6 cas synthétiques, 39 attentes mainteneur, benchmark et kit expert aveugle ; aucun avis externe recueilli.

Ajout v1.16 : `semantic_challenges.py` + `semantic_benchmark.py`. La correspondance règle obligatoire → critère obligatoire est écrite par un humain et liée par SHA-256 à la décision et au référentiel d'organisation. Une note favorable malgré un écart déclaré, des citations contradictoires ou des preuves manquantes provoque une **alerte de revue**, pas un verdict technique. Option CLI `evaluate-decision --semantic-bridge` ; `benchmark-semantic` injecte six notes favorables fictives incorrectes et vérifie six critères témoins. Aucun LLM requis.

Commandes et détails : `docs/semantic-rating-challenges.md` et `docs/STATE-COMPACT.md`. Reste à faire : revue experte indépendante, mesure des faux positifs/omissions, authentification des politiques réelles, enrichissement des liens de preuves. Ne jamais prétendre que des tests logiciels prouvent la justesse universelle d'une architecture.
