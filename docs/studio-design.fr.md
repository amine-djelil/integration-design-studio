[English version](studio-design.md)

# Conception globale et détaillée — IAF Studio 1.0.0

## Objectif et périmètre

Rendre exploitable localement le chemin besoin → options → design → contrôles →
arbitrages → décision → révision. L’utilisateur est un architecte disposant d’un
poste de confiance. L’interface et le moteur sont agnostiques de l’entreprise et
de la plateforme ; une réalisation cible est une déclaration à qualifier.
L’IA est désactivée et facultative. Le besoin peut être neuf ou issu d’une migration ;
la comparaison avec l’existant reste une tâche documentée, sans équivalence déduite.

Le périmètre terminé comprend deux patrons avec une remise métier, pas une notation
générale couvrant sagas, compensations et transactions distribuées. Le produit
prépare un dossier de conception exploitable pour la revue ; il n’exécute pas les
intégrations métier.

## Architecture globale

| Couche | Responsabilité | Dépendances |
|---|---|---|
| ui | Formulaire, vues de design, revue, versions, export | API HTTP locale seulement |
| web | Routage, jeton de session, Host/Origin, limites, assets | Pilot, bibliothèque standard |
| pilot | Projet, contrat d’entrée, générations, orchestration | intake, behavior, design, service |
| payloads | Témoins de contrat et mapping borné | model, bibliothèque standard |
| engine | Contrôles applicatifs recalculés depuis l’entrée figée | pilot.findings, contrôles du noyau |
| store / service | Objets versionnés, intégrité, rejeu, autorité locale | Système de fichiers et compte OS |

La fédération est réalisée par import explicite de snapshots et catalogues locaux.
Elle ne requiert pas de registre central ni de connexion à une plateforme. Les
règles génériques restent séparées des règles d’organisation et de technologie.
Les cinq objets canoniques Requirement, Flow, Context, RuleSet et SourceSnapshot
restent distincts des dossiers, analyses, rapports, arbitrages, Runs et décisions.
Voir architecture.md et contracts.md pour les contrats du noyau.

## Contrat d’entrée applicatif

`pilot-input/1.0`, défini par `pilot.INPUT`, est fermé. Il contient : objective,
values, behavior_values, quality, profile, classification, samples, mapping,
mapping_owner, output_contract, policies et source_document. Les inconnues sont
nulles. Les contrôles dérivés du JSON d’entrée sont figés et référencés par empreinte.
Le schéma applicatif n’est pas le schéma de déploiement d’une plateforme.

`values` porte le besoin et le contrat versionné ; `behavior_values` les garanties
de remise ; `quality` les responsabilités et exigences transverses. `profile` est
facultatif, `UNBOUND` par défaut, avec assurance non vérifiée. `policies` contient
au maximum 20 catalogues locaux gouvernés. Le contenu source n’est pas interprété
comme une instruction à exécuter.

Les contraintes de témoins et de mapping sont obligatoires, déterministes et non
contournables par arbitrage. La présence d’un texte de garantie est vérifiable ;
sa pertinence et son effectivité nécessitent une revue humaine et, ensuite, une
qualification réelle. Le moteur ne peut pas démontrer le sens métier d’une phrase.

## API locale

Toutes les routes JSON sauf bootstrap exigent `X-IAF-Token` obtenu au démarrage.
Les POST exigent application/json, un corps de 1 octet à 2 Mio, des clés uniques et
des nombres finis. Aucun CORS n’est ouvert. Les erreurs métier ont un code stable.

| Méthode et route | Fonction |
|---|---|
| GET /api/bootstrap | Version, mode, jeton de session, niveau d’assurance |
| GET /api/example | Cas synthétique prérempli |
| GET /api/projects | Index des projets et état de lecture |
| POST /api/projects | Valider et créer un projet |
| GET /api/projects/{id} | Entrée, design, contrôles, revue, historique |
| POST /api/projects/{id}/revisions | Nouvelle génération, expected_revision obligatoire |
| POST /api/projects/{id}/decision | Décision explicite sur le Run exact |
| POST /api/projects/{id}/trace | Simulation d’une liste d’événements étiquetés |
| GET /api/projects/{id}/export | Archive du dossier et bundle canonique |
| POST /api/document | Extraction TXT/MD/DOCX, sans déduction de faits |

Les routes statiques sont une liste fermée : /, /app.js et /app.css.
Erreurs : 403 session/Host/Origin ; 404 ressource ; 409 version/verrou ; 422
contrat ou précondition ; 400 entrée illisible ou erreur de stockage. Il n’y a
pas d’API de suppression, de shell, d’URL distante à charger ou de code à évaluer.

## Enregistrement et cohérence

Un identifiant aléatoire stable `p-...` identifie le projet. Sous verrou OS :

1. Valider l’entrée, les politiques et les conflits immédiats du besoin.
2. Préparer un répertoire staging isolé ; y écrire l’entrée et les catalogues.
3. Pour une révision, copier le workspace précédent et appeler design.revise.
4. Construire le nouveau dossier et son Run, sans aucune approbation automatique.
5. Déplacer la génération complète sous generations/N.
6. Remplacer atomiquement project.json, point de publication de la version.

Le journal conserve numéro, empreinte d’entrée, document et date. La lecture
vérifie les empreintes d’entrée de tout l’historique, la cohérence du document
courant et son rejeu. Une interruption avant la publication laisse la version
antérieure visible. Les générations non publiées sont conservées sous un autre
nom lors d’une nouvelle tentative. Ce protocole est testé par injection d’une
erreur avant la publication du journal ; il ne constitue pas une garantie de
résistance à toute panne matérielle ou corruption du disque.

Les décisions utilisent la transaction du store courant. Elles conservent acteur
OS, justification, arbitrages, Run exact, chaîne de précédence et assurance.
Une copie du projet conserve ces objets ; une importation de bundle ne transforme
pas une décision d’une autre instance en autorité locale.

## Sécurité et confiance

Écoute normale exclusivement sur 127.0.0.1 ; vérification de Host avec port exact,
Origin cohérent et jeton aléatoire propre au processus. Les réponses sont no-store,
nosniff, frame DENY, avec CSP n’autorisant que les scripts/styles locaux.
Le DOM dynamique utilise textContent, pas de HTML fourni par les dossiers.
Le mode réseau preview exige explicitement le mode démonstration, qui refuse
la création de projets classifiés internal/restricted. Ce mode n’est pas une
solution d’hébergement partagé ou une barrière d’entreprise.

Le compte OS est l’autorité. Un utilisateur ayant accès au disque peut modifier
le programme, les permissions et le journal. Les empreintes détectent des incohérences ;
elles ne remplacent pas une signature, une sauvegarde ou un audit inviolable.
Le serveur standard Python n’est pas conçu pour une exposition publique.
Aucun appel LLM, télémétrie applicative ou chargement de référence distante n’est effectué.

## Extensibilité et réutilisation

La CLI reste accessible pour catalogues techniques, adaptateurs d’observations,
contributions IA consultatives, import/rejeu et CI. Le module providers conserve
l’interface de contribution facultative existante ; Studio n’ajoute pas de client
LLM ni de dépendance fournisseur. Les contrats et décisions sont transférables
comme objets de dossier, avec les limites de confiance de l’instance destinataire.
La réalisation native de flux sur deux plateformes reste à démontrer.

Les standards et méthodes cités dans related-work.md peuvent informer les catalogues
et la revue, sous leurs conditions d’usage. Le dépôt conserve provenance, licence
et décisions d’implémentation. L’application est une réalisation locale de pratiques
connues ; aucune revendication d’originalité n’est créée par cette livraison.
