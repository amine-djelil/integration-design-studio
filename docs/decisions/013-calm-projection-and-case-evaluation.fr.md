[English version](013-calm-projection-and-case-evaluation.md)

# ADR-013 — Projection CALM et évaluation par cas

Statut : choix d’implémentation délégué le 1 novembre 2026. Aucune approbation métier.

## Décision

Conserver le noyau de revue IAF et ajouter une projection unidirectionnelle vers
CALM 1.2. Les participants logiques deviennent des nodes system, les étapes des
relationships connects, et un ordre de dépendances unique devient un flow. Une
transformation interne peut produire une relation vers le même participant ;
elle ne représente pas un appel réseau. Aucun protocole, déploiement ni technologie
n’est déduit. Un ordre partiel ne devient pas une séquence inventée.

Les exigences, identifiants de contrats, mécanismes, options, comportements,
inconnues et observations restent en métadonnées IAF. Cette conservation ne
confère aucune sémantique de contrôle IAF aux consommateurs CALM. Les schémas de
payload complets, l’historique canonique et l’autorité des décisions restent dans
le dossier IAF. Le format CALM n’est ni un nouveau moteur d’approbation ni un
artefact d’exécution. Aucun import inverse ou aller-retour n’est promis.

Ajouter les fichiers CALM et un bilan des pertes à l’export existant, ainsi qu’une
commande CLI distincte exigeant un document vérifié et l’autorisation explicite
d’exporter des sources internal/restricted. Les contrats canoniques restent inchangés.
La validation complète contre les schémas FINOS est un outil de développement
facultatif fondé sur python-jsonschema, avec références locales et schémas épinglés.
Le runtime applicatif reste sans dépendance externe et sans accès réseau.

## Évaluation

Trois cas et leurs oracles sont conservés séparément de l’implémentation :
synchrone avec transformation et délai, asynchrone durable, migration avec réponse
perdue. Ils testent les dossiers, les traces illustratives et le refus de défauts
explicites. Aucun avis positif réel ni gain de productivité n’est produit.
Le cas migration conserve les observations via l’API de design du noyau ; le texte
source de Studio ne constitue pas une extraction sémantique.

Le premier cas a révélé un défaut préexistant : une étape transform ne portait
que delivery, tandis que les justifications de délai/volume/réponse la citaient.
La génération déclare désormais ces exigences sur tout le chemin, y compris
transform ; la satisfaction reste un arbitrage humain. Un test reproduit ce cas.

## Compatibilité

L’empreinte d’exécuteur change en 1.1. Les anciens Runs exigent l’exécuteur qui les
a créés. Aucune décision n’est migrée silencieusement. Utiliser un répertoire de
projets distinct pour les essais 1.1 et conserver la livraison 1.0 pour ses dossiers.
La comparaison de productivité et la revue indépendante restent NOT_RUN.
