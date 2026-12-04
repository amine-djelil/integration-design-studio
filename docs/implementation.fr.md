[English version](implementation.md)

# Implémentation détaillée

## Noyau et stockage

`model.py` définit les contrats et le JSON canonique (clés triées, UTF-8, sans NaN ni
clés dupliquées). `store.py` impose les révisions append-only, la déclaration des
références imbriquées, les lectures par empreinte et la fermeture transitive.
Une transaction locale pose un verrou O_EXCL ; chaque objet est écrit en temporaire,
fsync puis renommé. Un échec normal annule les fichiers créés dans la transaction.
Un arrêt brutal peut laisser un verrou ou des objets orphelins : les lecteurs
n’exploitent que des graphes complets ; `verify` détecte les incohérences. Inspecter
le processus avant de retirer un verrou abandonné. Pas de récupération automatique
qui pourrait voler le verrou d’un processus vivant.

## Fédération et sélection

`catalog.py` charge uniquement des catalogues locaux explicitement désignés.
Leurs fichiers sont bornés au répertoire du catalogue, y compris après résolution
des liens symboliques. Les textes sont limités à 4 MiB. Origine, propriétaire,
classification et version sont conservés ; un numéro de version déclaré ne remplace
pas l’empreinte. Les règles référencent les sources de leur propre catalogue.
Une évolution de source change donc aussi la révision du RuleSet qui en dépend.

## Analyse et validation

`engine.py` construit une vue du dossier et applique les règles selon le contexte.
Les règles de mapping, transport et orchestration peuvent employer les champs du
modèle ; aucun code arbitraire n’est chargé. L’analyse produit des constats, puis
la validation recalcule les résultats et refuse toute divergence. Les règles human
et assisted restent non évaluées ou consultatives. Le système n’assimile pas une
citation à une preuve de justesse ni un champ d’authentification à un déploiement sécurisé.

## Pilotage et gouvernance

`service.py` coordonne les producteurs et consommateurs. Les demandes d’arbitrage
sont dérivées des obligations non résolues. Le rejeu vérifie qu’aucune demande n’a
été supprimée ou modifiée. Une commande de décision exige justification et rôle. Les résolutions normales
d’arbitrage sont distinctes des exceptions à une règle.
Une approbation simple nécessite Continue ou la résolution explicite de toutes les
obligations human d’un bilan Partial, avec une justification propre à chaque arbitrage.
Une résolution humaine ne peut pas contourner un échec déterministe. Une approbation avec exceptions exige
la liste exacte des obligations non résolues et leur caractère dérogeable.
Rejet et report sont possibles sur un Run valide, y compris Blocked.

Une décision existante ne s’édite pas ; créer un nouvel identifiant avec `--previous`.
Il ne peut y avoir deux successeurs implicites à une décision. L’impact examine
les dépendances du Run, pas les anciennes décisions liées pour conservation.
Les signaux sont conservateurs : une règle modifiée peut toucher un dossier même si
sa conclusion finale resterait identique. L’humain arbitre cette pertinence.

## Interface d’assistance

`providers.py` expose un Protocol contribute(dossier)->provider JSON. NoAI et
FileProvider sont fournis. Un adaptateur réseau pourrait l’implémenter ultérieurement,
mais aucun appel fournisseur n’a été développé ni qualifié. Les procédures versionnées
sont disponibles via `guidance`. Ce sont des instructions du projet, pas des skills
personnels installés. Elles ne remplacent jamais les contrôles exécutés par la CLI.

## Limites de déploiement

Assurance local_os : getpass et liste de réviseurs dans workspace.json. Convient
à un poste de confiance ; un administrateur local peut modifier l’environnement,
le code et les fichiers. Pas de SSO, signature, ACL multi-tenant ni approbation GitHub
cryptographiquement attestée. Le journal disponible est celui des artefacts et de Git,
pas un audit immuable des accès refusés. Les imports nécessitent leur contrôle de provenance.

La référence est testée localement sur Python 3.12/Linux. Le workflow CI fourni
cible Linux/Windows, Python 3.10 et 3.12 ; ces exécutions distantes ne sont pas attestées
avant lancement sur un hébergeur. Aucun compte Workato, Boomi ou MuleSoft n’est utilisé.
