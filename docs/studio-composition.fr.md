[English version](studio-composition.md)

# Composition EIP dans Studio — 1.5.0

## Parcours livré

Ouvrir un cas synthétique puis l’onglet **Composition EIP**. Charger l’exemple
pour obtenir la chaîne découpage → enrichissement → routage → agrégation.
Les trois champs JSON éditables contiennent le design avec ses contrats, le témoin
et le résultat attendu. Le bouton de retrait vide ces champs ; enregistrer rend
le retrait effectif dans une nouvelle version.

Enregistrer recalcule les modèles, compare la sortie à l’attendu et affiche les
résultats et sources par étape. Une erreur structurelle ou d’exécution refuse
l’enregistrement et conserve la version publiée. Un résultat différent de l’oracle
est conservé comme constat FAIL non dérogeable et bloque l’approbation.
Le projet peut être rechargé ; chaque changement de composition crée une nouvelle
base de revue sans héritage d’approbation.

Le contrôle est recalculé côté moteur depuis le SourceSnapshot de l’entrée pilote,
pas seulement depuis l’interface. Le champ facultatif `composition` est inclus
avec le reste de l’entrée dans le snapshot du dossier. Il contient `design`,
`witness` et `expected_output`. Les anciens inputs sans ce champ restent valides.
Les objets canoniques ne changent pas.

L’export contient le design, le témoin, l’attendu et le résultat sous `composition/`,
le résumé dans DESIGN.md/HTML, et l’entrée figée dans le bundle canonique.
Les références détaillées et empreintes du résultat permettent un rejeu avec le
même exécuteur. Une empreinte n’authentifie ni publication ni identité humaine.

## Limites visibles

La composition est une **partie complémentaire du dossier**, explicitement séparée
de la topologie primaire requête–réponse ou asynchrone durable. Elle n’est pas
fusionnée au graphe primaire ni à la projection CALM. L’onglet permet l’édition
JSON assistée par un exemple, pas un éditeur graphique de graphes ou une synthèse
automatique à partir d’un besoin libre.

Seuls les dossiers synthetic sont acceptés pour cette tranche. Le témoin n’est pas
un essai de plateforme, une mesure de temps ni une validation métier. Le contrôle
ne démontre que cet exemple sous les contrats déclarés. Les autres contrôles de
revue restent applicables. Il n’y a aucun appel LLM ou connecteur natif.

## Sources et décisions

Les sources primaires, auteurs, versions ou mentions non versionnées et limites
sont décrits dans [la composition](pattern-composition.fr.md) et
[la bibliographie](pattern-sources.fr.md), puis inclus dans chaque résultat.
Le rattachement au snapshot, l’oracle bloquant et le statut complémentaire sont
des **adaptations IAF**, pas des prescriptions des auteurs EIP. Les sources ont
été consultées pour le catalogue du 2026-11-01, sans nouvelle vérification distante
au cours de cette extension. Aucun texte intégral ou illustration n’est repris.
Voir ADR 017.

## Recette de livraison

Python 3.12, 2026-11-01 : **276 tests PASS** en 84,791 secondes. Contrôles
syntaxiques, fixtures, démonstration noyau et laboratoire EIP PASS. Le wheel
installé hors dépôt passe le cycle local création/export/révision/blocage et le
smoke HTTP Studio existant. Le navigateur affiche un exemple conforme en version 1,
un écart bloquant en version 2 puis la correction en version 3, avec références.
Aucune décision réelle n’a été créée pendant cette recette. Aucune nouvelle
mesure de couverture de code ni exécution de la matrice CI distante n’est attestée.
Les preuves sont jointes sous verification/v1.5-final.
