# Gouvernance

[English version](GOVERNANCE.md) · [Index de la documentation (anglais)](docs/README.md)


Le projet démarre en privé. Aucun dépôt distant public n’a été créé ni publié.
Les choix techniques délégués sont enregistrés dans les ADR ; ils ne sont pas des
approbations d’intégrations métier. Les règles exemples appartiennent au propriétaire
fictif `synthetic-example`.

## Autorité locale

`workspace.json` donne au compte OS qui initialise le dossier le rôle architect.
Le propriétaire local peut ajuster cette liste. La commande de décision n’accepte
pas un nom d’acteur libre : elle utilise le compte courant et vérifie le rôle.
Cette assurance locale n’est ni une identité d’entreprise ni une signature.

## Décisions

Depuis 0.3.0, les dossiers de design détaillés alimentent aussi ce workflow.
Les options et mécanismes sont figés dans le dossier ; une couverture déclarative
ne suffit pas à l’approbation. Les formulaires de résolutions sont liés au Run exact
et ne lèvent pas les contrôles déterministes. Les projets classés synthetic utilisent
le mode demonstration. Voir docs/unified-design-review.md pour les révisions et les limites.

L’approbation exige un Run valide, les obligations déterministes satisfaites et une justification.
Les demandes de méthode human sont résolues explicitement avec `--resolve RULE=RAISON`.
Elles ne sont pas assimilées à des exceptions ; le bilan Partial historique reste intact.
Une exception exige la liste exacte des règles obligatoires non résolues, toutes
dérogeables. Le bilan reste Partial ; l’exception est portée par la décision, pas
par une falsification du résultat. Aucun assistant ne doit donner une approbation
réelle au nom d’un architecte. Rejet et report sont également des décisions explicites.

Un successeur doit référencer la décision antérieure. Une nouvelle révision d’un
flux, d’une source ou d’une règle ne reçoit pas d’approbation implicite. Un signal
d’impact ne révoque pas une décision ; l’architecte examine et enregistre la suite.
Les décisions importées exigent une ratification locale pour faire autorité localement.

## Contributions et évolutions

Toute modification de contrat exige une décision et des tests producteur/consommateur.
Une règle nouvelle cite son owner et son origine ; la traduction d’un texte en
prédicat nécessite une validation par ce propriétaire avant usage réel.
Les procédures d’assistance n’ont pas autorité sur les contrôles obligatoires.
Le projet est publié sous licence Apache 2.0 (voir LICENSE et NOTICE).
