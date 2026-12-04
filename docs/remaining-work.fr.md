[English version](remaining-work.md)

# Extensions au-delà de l’édition locale 1.0.0

Mise à jour 1.7 : `evidence-review` vérifie localement les citations PowerPoint,
les divergences entre affirmations contextualisées et la présence des justifications
architecturales attendues. Il ne juge pas seul la pertinence des solutions. Les
priorités produit sont **validité conceptuelle, couverture des exigences, sources,
comparaison d'options et gouvernance humaine**. Le déploiement de flux sur les
plateformes cibles n'est pas un critère de complétude de ce framework.
Voir [architecture-evidence-review.md](architecture-evidence-review.fr.md).

Mise à jour 1.6 : un parcours PR en lecture seule génère des rapports et ADR
à compléter depuis des manifestes synthétiques. Les règles de branche et la
validation humaine doivent être activées séparément dans GitHub. Aucune
publication GitHub, exécution de job distant, approbation d’utilisateur,
agent autonome ni validation d’une cible réelle n’est attestée ici.
Voir [git-native-ci.md](git-native-ci.fr.md).

Mise à jour 1.3 : un [catalogue sourcé](pattern-catalog.fr.md) livre 20 fiches et quatre modèles EIP purs. Restent leur intégration dans la génération de design, un moteur générique de composition et la qualification native. Les fiches microservices et IA sont documentaires.

État 1.0.0 : l’application locale ajoute la collecte par formulaire, les contrats
sur exemples positifs/négatifs, les mappings déclaratifs bornés, les politiques
locales versionnées, les décisions, la comparaison de versions et l’export du dossier.
Voir studio-release.md pour la définition précise de cette livraison. Le tableau
ci-dessous conserve les objectifs de la vision élargie : il n’est pas une promesse
que toutes les topologies et toutes les garanties d’entreprise sont livrées.
Le point « améliorer l’usage quotidien » est réalisé pour le parcours local ;
son adoption terrain et son ergonomie auprès d’autres architectes restent à mesurer.

Mise à jour 0.5.0 : des graphes de comportement limités représentent maintenant
erreurs, délais déclarés, reprises bornées, corrélation, reçu et réconciliation
autour d’une remise. Des traces synthétiques illustrent les chemins ; elles ne
qualifient pas les systèmes. Restent les topologies multi-écritures, fan-out,
sagas, compensation, commits consommateur et preuves runtime. L’extraction
automatique d’un General Design et l’authentification de publication des politiques
restent aussi à réaliser. Voir behavior-workflow.md.

Mise à jour 0.4.0 : un guide part maintenant d’un objectif court et propose les
étapes de deux patrons limités, sans demander la topologie. Les catalogues du kit
sont consommables séparément du profil cible ; cycle de vie déclaré, dates et
conflits déclarés sont contrôlés. Cela couvre une première tranche des P0 ci-dessous,
pas tous les besoins : voir guided-workflow.md et ADR-010. Restent notamment la
qualification des règles métier, l’authentification de leur publication, les
contradictions non déclarées, les topologies riches et les preuves runtime.

La version 0.3.0 réalise un parcours local continu de conception structurée, revue,
décision explicite et révision. Elle ne termine pas la vision globale. Les critères
ci-dessous distinguent les prochains travaux des fonctionnalités déjà livrées.

| Priorité | Travail restant | Critère de sortie |
|---|---|---|
| P0 | Passer d’un besoin initial à des options de topologie | L’utilisateur n’a pas à fournir toutes les étapes ; les hypothèses sont exposées et confirmées |
| P0 | Enrichir les modèles d’intégration | Branches, erreurs, corrélation, délais, reprises, garanties et frontières transactionnelles sont représentables et évaluables |
| P0 | Relier les exigences aux preuves qualifiées | Séparer justification de conception, test, observation et périmètre couvert ; une déclaration de profil ne devient jamais preuve |
| P0 | Gouverner le cycle de vie des règles | Brouillon, approbation par propriétaire, dates, remplacement et expiration sont explicites |
| P0 | Gérer les contradictions entre politiques | Des obligations incompatibles portant des identifiants différents sont signalées avec arbitrage explicite |
| P1 | Qualifier les contraintes des plateformes cibles | Les capacités, limites et patterns pertinents sont sourcés et pris en compte dans les décisions d’architecture |
| P1 | Améliorer l’usage quotidien | Collecte guidée, comparaison de versions et revue des décisions sans manipulation technique des empreintes |
| P1 | Élargir les adaptateurs d’existant | Un second format est normalisé sans ajouter de dépendance technologique au cœur |
| P1 entreprise | Renforcer autorité et collaboration | Identités vérifiables, revues Git et protections de branche effectivement configurées et testées |
| P1 entreprise | Politique de données et distribution | Rétention, confidentialité, sauvegarde, migration de schémas et systèmes supportés sont qualifiés |

L’assistance IA reste une extension facultative. Le parcours déterministe doit
rester utilisable et aucun avis d’agent ne doit contourner les validations ou
l’autorité d’approbation. Le choix d’un LLM, d’une interface graphique ou d’un
compilateur multi-plateforme n’est pas un prérequis pour les prochains P0.

Les nombres de tests montrent des comportements vérifiés, pas une maturité métier
globale. Piloter ensuite des cas représentatifs de besoins neufs et de migrations,
mesurer les informations ressaisies, la qualité des décisions et le temps jusqu’à
un design exploitable. Aucun gain n’est annoncé avant cette mesure.


## Après v1.8 — Maturité de l’évaluation d’architecture

- Élargir le corpus de dossiers anonymisés évalués par plusieurs architectes ;
  distinguer concordance des jugements, omissions et faux positifs.
- Ajouter des relations sémantiques explicitement validées entre exigences,
  contrôles, patterns et critères de choix : des citations vérifiées ne
  remplacent pas le raisonnement d'architecture.
- Qualifier les règles d'applicabilité avec contexte, source, propriétaire,
  version et autorité ; ne pas les déduire des pages de documentation.
- Relier la matrice 1.8 au dossier révisable du Studio et aux ADR approuvés,
  sans rétro-écrire une décision lors de l'analyse documentaire.

## Après v1.9

- Évaluation par **architectes distincts et identifiés hors moteur** sur plusieurs dossiers synthétiques non triviaux et sur des dossiers d'entreprise autorisés : mesure des divergences, faux positifs et coûts de revue.
- Généralisation contrôlée du DSL d'applicabilité (dates de politiques, profils et systèmes) sans magie ni exceptions implicites.
- Amélioration de la compréhension des diagrammes et extraction des assertions, toujours avec revue humaine de la sémantique.
- Preuve de compatibilité sémantique lors de l'évolution des versions des règles et contrats ; interface Studio de qualification contextualisée.

## Après v1.10 — Solidité de la décision

- Le module `decision_stress` passe de la comparaison documentaire au questionnement
  des décisions sous hypothèses explicites ; les critères obligatoires ne sont
  pas compensables par les critères négociables.
- Reste à documenter et faire examiner les hypothèses, les effets et leur
  criticité par au moins deux architectes indépendants réellement identifiés.
- Étendre le modèle à la **propagation gouvernée des dépendances** entre
  exigences et critères et au recalcul des **conditions d'applicabilité** si
  les faits de contexte changent ; la version actuelle ne prétend pas le faire.
- Relier le rapport d'options et scénarios aux vues HLD / Detailed Design et
  aux révisions d'ADR avec intervention humaine authentifiée.
