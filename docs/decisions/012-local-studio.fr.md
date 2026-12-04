[English version](012-local-studio.md)

# ADR-012 — Application locale et générations de projet

Statut : accepté pour l’édition locale 1.0.0 — 1 novembre 2026.

## Contexte

Le moteur fonctionne en CLI mais la collecte, la revue et les révisions nécessitent
trop de fichiers et de références techniques. L’utilisateur veut un outil simple
qui reste un projet Git, agnostique des organisations et plateformes.

## Décision

Fournir une interface navigateur locale en HTML/CSS/JavaScript, servie par la
bibliothèque standard Python. L’application appelle les mêmes contrats et le même
service de décision que la CLI. Aucun service SaaS ou LLM n’est imposé.

Chaque enregistrement prépare une génération isolée. La nouvelle génération est
publiée par remplacement atomique du journal de projet, après production du dossier.
Le stockage précédent reste disponible en cas d’erreur avant publication. Le verrou
applicatif est un verrou OS libéré lorsque le processus se termine. Les écritures
du noyau utilisent leur transaction existante.

Les contrôles applicatifs obligatoires sont injectés dans le moteur et recalculés
à partir de l’entrée figée ; le navigateur ne peut pas les supprimer. Les exemples
vérifient les contrats et le mapping local uniquement. Une approbation exige une
action explicite, une justification globale et la résolution de chaque point humain.

## Conséquences et limites

Le processus et le compte OS constituent la frontière de confiance. Aucun SSO,
audit inviolable, contrôle multiutilisateur ou service exposé sur Internet n’est
fourni. Le mode preview réseau accepte exclusivement des projets synthétiques.
Les générations recopient le workspace pour isoler les révisions : ce choix simple
consomme davantage de disque, à mesurer avant des volumes importants.
L’application ne réutilise pas du code ou des documents propriétaires SAP et ne
prétend pas inventer la démarche d’architecture. Les méthodes antérieures restent
référencées dans related-work.md.
