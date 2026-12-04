[English version](studio-release.md)

# Extension 1.2 — recette automatisée élargie

Le catalogue passe à 18 cas ; un laboratoire séparé réalise les scénarios HTTP,
les effets SQLite, les contrôles de contrat et l’exploration exhaustive bornée.
Le périmètre, les critères et les exclusions sont dans [qualification.md](qualification.fr.md).
Le dossier de recette livré conserve les preuves et la mesure de couverture du
code. Le propriétaire peut valider ce périmètre sans rejouer les tests à la main.
Les contrats canoniques et les deux patrons du runtime restent inchangés.
Les sections suivantes conservent l’historique des versions précédentes.

---

# Extension IAF Studio 1.1.0 — CALM et évaluation par cas

Ajoute la projection CALM 1.2 à l’export et à la CLI, les schémas FINOS épinglés
pour validation de développement, trois cas synthétiques et un protocole humain.
Le cas synchrone avec transformation corrige un défaut de génération découvert
pendant l’évaluation. Les résultats de cette édition sont dans verification/ de
l’archive 1.1 ; les résultats historiques ci-dessous décrivent la livraison 1.0.

La projection n’hérite d’aucune autorité ; les schémas payload, objets historiques
et décisions restent dans le dossier IAF. Aucune CLI ou UI FINOS n’est qualifiée.
Voir [calm-assessment.md](calm-assessment.fr.md) et [evaluation-protocol.md](evaluation-protocol.fr.md).
Les anciens Runs nécessitent leur ancien exécuteur. Utiliser un répertoire de
projets distinct en 1.1 ; les lanceurs de cette édition le font par défaut.

---

# IAF Studio 1.0.0 — périmètre et critères de livraison

Édition locale, 1 novembre 2026. Cette livraison est un outil opérationnel de
conception et de revue pour deux patrons d’intégration. La complétude s’applique
au parcours ci-dessous ; elle n’équivaut pas à la couverture de toute architecture
d’intégration, ni à une qualification d’entreprise.

## Critères du parcours local

| Critère | Vérification livrée |
|---|---|
| Démarrer sans compte ni fournisseur de LLM | Commande app ; paquet installé sans dépendance runtime ; assets locaux inclus |
| Créer et retrouver plusieurs dossiers | Tests du service et du protocole HTTP ; liste dans le navigateur |
| Partir d’un besoin agnostique | Formulaire et génération de deux patrons ; profil cible facultatif |
| Conserver les inconnues | Brouillons, contrôles NOT_EVALUATED et refus d’approbation |
| Produire des options et un design | Étapes, dépendances, exigences, mécanismes, comportement et candidat cible |
| Contrôler les contrats et transformations | Témoins positifs/négatifs, sorties attendues, mapping borné, refus des schémas hors sous-ensemble |
| Intégrer des politiques locales versionnées | Contrats de gouvernance, périmètres, dates, conflits déclarés, brouillons bloquants |
| Séparer contrôle et jugement | Obligations déterministes non contournables ; arbitrages humains distincts |
| Enregistrer une décision explicite | Run exact, justification, confirmation, acteur OS ; démonstration sans approbation réelle |
| Réviser sans hériter d’une approbation | Nouvelle génération, journal, comparaison et décisions historiques |
| Préserver la version publiée en cas d’échec | Injection d’une interruption avant publication et nouvelle tentative |
| Exporter et transférer le dossier | ZIP, Markdown, HTML imprimable, objets canoniques, import et rejeu |
| Sauvegarder/restaurer un projet éditable | Copie complète sur disque, lecture et nouvelle révision après restauration |
| Prévenir les accès navigateur hors contexte | Host/Origin/jeton, CSP, taille/type de corps ; refus des projets non synthétiques en démonstration |

## Preuves de la livraison

La suite comporte **227 tests automatisés**, incluant les régressions du noyau et
les nouveaux tests de contrats, service applicatif et protocole HTTP.
Les résultats exacts sont dans `verification/tests.txt` de l’archive de livraison.
Cinq démonstrations CLI sont exécutées : noyau, design, revue, guide et comportement.
Le paquet wheel est construit, installé hors du dépôt sans dépendance réseau et
soumis à un parcours HTTP complet, export et rejeu de ses deux Runs. Son empreinte
de moteur est comparée à celle de la source.

La vérification navigateur porte sur la création d’un cas fictif, un témoin de
contrat erroné, le blocage de l’approbation, sa correction, la décision de
**démonstration**, la révision sans héritage et le déclenchement de l’export. Le contenu ZIP est
vérifié par l’API HTTP et le paquet installé. La récupération du téléchargement
Blob par l’automatisation du navigateur distant n’a pas abouti ; elle n’est pas
attestée dans cet environnement. Ces opérations ne sont
pas des approbations d’un dossier réel. Les scénarios du simulateur utilisent des
événements étiquetés par l’appelant, sans ERP ou middleware exécuté.

Environnement exécuté : Linux, Python 3.12, navigateur Chromium distant pour la
vérification de l’interface. Le workflow CI fournit des matrices Linux/Windows
et Python 3.10/3.12 ; aucune exécution GitHub distante n’est attestée ici.
Les lanceurs macOS et Windows sont fournis mais ne sont pas qualifiés sur ces OS.

## Limites qui changent l’usage

- Deux patrons, une remise métier ; pas de sagas, fan-out riche, compensation ou
  exécution de transactions distribuées.
- Contrats et mapping locaux limités ; aucun générateur de recettes Workato/Boomi,
  de déploiement MuleSoft/SAP ou de contrat OpenAPI/AsyncAPI général.
- Les exigences transverses sont des déclarations avec revue humaine. La sécurité,
  la disponibilité, la capacité et les coûts réels ne sont pas mesurés.
- La portabilité prouvée concerne les objets, décisions et leur rejeu avec le même
  moteur. L’équivalence fonctionnelle d’une migration reste à établir sur les cibles.
- Identité OS et intégrité locale ; pas de SSO, séparation des fonctions authentifiée,
  audit inviolable, service partagé, purge/rétention automatisée ou chiffrement applicatif.
- Pas d’extraction sémantique automatique du General Design, de PDF/OCR ou d’assistant
  IA intégré à l’interface. Les contributions IA de la CLI restent facultatives.
- Les copies de générations et sauvegardes nécessitent de l’espace disque. Le modèle
  de stockage est adapté à un pilote local, pas qualifié pour des milliers de dossiers.
- Le code est livré dans un dépôt Git local. La licence actuelle réserve la décision
  de publication au propriétaire ; aucune publication GitHub ni licence open source
  n’est déclarée par cette livraison.

Ces limites sont documentées dans l’application et le guide. Une adoption
professionnelle doit d’abord mesurer le temps de préparation et la qualité des
revues sur quelques cas autorisés, puis qualifier les réalisations cibles et la
gouvernance voulue. Aucun gain quantifié ou avantage d’originalité n’est revendiqué.
