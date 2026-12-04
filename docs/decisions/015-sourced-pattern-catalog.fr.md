[English version](015-sourced-pattern-catalog.md)

# ADR 015 — Catalogue sourcé et modèles bornés

Statut : décision technique du projet, 2026-11-01. Cette décision ne vaut pas
approbation métier d’un design.

## Contexte

Le catalogue doit accueillir EIP, microservices et IA sans confondre un concept
publié, une adaptation IAF et une implémentation qualifiée.

## Décision

Introduire des contrats de support `pattern-library/0.1` et `pattern-definition/0.1`
fermés et validés. Une source décrit auteur, titre, URL HTTPS, section, version
ou absence de version, date de consultation, interprétation et limites de réutilisation.
Toute règle dérivée porte le statut d’adaptation IAF et une revue requise.
Les objets canoniques dossier, résultat et arbitrage restent inchangés.

Livrer 20 fiches et quatre modèles Python purs : routeur par contenu,
enrichisseur, découpeur et agrégateur. Leurs tests sont synthétiques et bornés.
Les 16 autres fiches sont documentaires. Aucun pattern du catalogue n’est ajouté
au sélecteur de design Studio dans cette livraison.

L’export des connaissances n’active aucun ruleset. Les 26 politiques dérivées
sont exportées séparément à l’état draft et ne sont chargées que sur demande
explicite. Leur propriétaire doit les qualifier selon son contexte.

## Conséquences

La source primaire ne prouve ni l’implémentation, ni une revue humaine, ni une
qualification native. Un modèle testé ne constitue pas un connecteur distribué.
Le laboratoire compose explicitement quatre fonctions ; il n’est pas un moteur
générique de graphes. Aucun appel LLM, service externe ou déploiement n’est ajouté.
Les licences des publications restent distinctes de celle du code IAF ; aucun
schéma, texte intégral ou code des éditeurs n’est incorporé.

Pour ajouter un pattern : créer une fiche versionnée, contrôler ses sources,
proposer les règles, puis apporter des preuves avant de relever sa maturité.
