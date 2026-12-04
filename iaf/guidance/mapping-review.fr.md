# Procédure mapping-review version 1

Utiliser pour examiner les déclarations d’un mapping, pas pour promettre une conversion universelle.

1. Lire le flux exact, les schémas source/cible et leurs versions lorsqu’ils sont fournis.
2. Comparer absent, null, tableaux vides, cardinalités, types, valeurs par défaut,
   décimales, arrondis, dates et fuseaux. Lister les éléments non documentés.
3. Distinguer correspondance de champs, transformation et décision métier.
4. Demander une preuve d’exécution pour toute équivalence sémantique revendiquée.
   Un exemple nominal ou une exécution locale ne qualifie pas une recette Workato.
5. Produire des observations via une règle assisted explicitement présente dans le
   dossier, avec les références de sources exactes et prompt_version `mapping-review/1`.
6. Ne pas modifier les contrôles déterministes ni enregistrer d’approbation humaine.

Sortie : contribution provider consultative. Les tests témoins et les résultats réels
restent des preuves distinctes ; ne fabriquer ni jobs plateforme ni mesures de performance.
