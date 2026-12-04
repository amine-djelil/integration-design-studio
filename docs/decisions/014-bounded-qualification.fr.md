[English version](014-bounded-qualification.md)

# ADR-014 — Recette automatisée bornée et preuves locales

Statut : implémentation déléguée le 1 novembre 2026 ; recette utilisateur non signée.

## Décision

Remplacer la qualification limitée à trois exemples par un catalogue de 18 besoins
synthétiques, avec contrats, mappings et sorties attendues différents. Conserver
deux patrons supportés ; ne pas compter des noms métier différents comme de
nouvelles topologies. Les topologies non supportées restent explicitement refusées.

Ajouter un laboratoire de test séparé du runtime IAF. Il réalise des appels HTTP
loopback effectifs vers une destination SQLite transactionnelle, avec deux
protocoles de test. Il vérifie contenu réellement écrit, doublons, concurrence,
rejets, erreurs temporaires, écritures suivies de réponse perdue, rapprochement et
persistance avant reçu. Les mécanismes du laboratoire réalisent des hypothèses
fictives ; ils ne sont pas des adaptateurs de plateformes ni un compilateur de design.
Aucun délai de production, broker ou ERP réel n’est qualifié.

Ajouter un oracle de comportement indépendant de la table du simulateur. Pour
les deux patrons, les budgets 1 à 5 et l’alphabet fermé de 13 événements, explorer
chaque préfixe légal et chaque événement suivant illégal. Ce domaine fini est
exhaustif ; les budgets arbitraires, les topologies riches et les pannes de
systèmes distribués ne deviennent pas couverts par extrapolation.

Comparer les variantes de contrats à python-jsonschema avec formats installés,
vérifier les révisions et rejeux, politiques contextualisées, schémas CALM et
refus de topologies hors contrat. Dix fautes explicites sont injectées dans les
composants testés : leur détection vérifie que les contrôles ne passent pas toujours.
Ce nombre ne constitue pas un score de mutation exhaustif du programme.

## Autorité

Les tests remplacent les vérifications humaines répétitives de faits calculables.
La recette du logiciel est distincte de la validation du besoin, d’une règle
métier et de l’autorisation de production. Un formulaire de recette utilisateur
reste vierge, lié aux résultats exacts. Aucune signature humaine n’est simulée.
Les décisions positives nécessaires aux tests de révision sont exclusivement
synthetic/demonstration et sans effet d’autorité réelle.

## Compatibilité

La version 1.2 conserve les contrats canoniques. Utiliser des projets distincts,
car les anciens Runs restent liés à leur version exacte d’exécuteur. Le laboratoire
et ses dépendances sont facultatifs ; l’application locale reste sans dépendance
runtime. Le rapport expose la couverture de code mesurée sans l’assimiler à une
preuve d’exhaustivité de tous les besoins d’intégration.
