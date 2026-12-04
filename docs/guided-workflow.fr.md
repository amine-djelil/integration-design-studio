[English version](guided-workflow.md)

# Du besoin court au design proposé — 0.4.0

Python 3.10 ou supérieur, bibliothèque standard, aucun compte ou service requis.
Les commandes se lancent depuis le dossier extrait du projet. Un répertoire de
sortie doit être nouveau : les dossiers précédents ne sont jamais écrasés.

## Essayer sans préparer de données

```bash
python -m iaf guide-demo --output ../essai-guide
```

Lire ../essai-guide/RESULTATS.md. Le cas 01 montre les questions, le cas 02 un design
proposé avec inconnues, le cas 03 le blocage attendu de règles brouillons.
La démonstration vérifie douze invariants, exporte/réimporte les preuves et change
la cible sans changer le besoin. Aucune décision n’est créée par ce parcours.

## Utiliser son propre besoin

```bash
python -m iaf guide --objective "Acheminer une commande vers mon ERP" --interactive --output ../mon-besoin
```

Le questionnaire demande uniquement les réponses manquantes. Entrée ou ? laisse
une inconnue. Les booléens acceptent oui/non ; les volumes et délais sont des
entiers strictement positifs, dans les unités annoncées. Le contrat est chargé
depuis un fichier JSON local contenant sa spécification ; le guide demande son
identifiant, sa version et son format. Il conserve son contenu et calcule son
empreinte, sans prétendre valider tout dialecte de schéma.

Le guide prépare deux pistes : requête-réponse et remise asynchrone durable.
Il ne sélectionne pas la bonne architecture à votre place. Une réponse métier
immédiate est incompatible avec la piste purement asynchrone fournie ; un accusé
de réception n’est pas assimilé à un résultat métier.

Après choix d’une piste, systèmes, objet métier, critère de succès et contrat,
le guide produit les étapes candidates sans demander de décrire la topologie.
Les données manquantes restent des questions de revue. Sans profil, la cible reste
UNBOUND et ses capacités non qualifiées. Les seuils sont conservés exactement ;
le guide ne crée aucune mesure de performance ni garantie anti-doublon.

Les fichiers sont intake.json, answers.json, questions.json et GUIDE.md, puis
need.json, options.json, justifications.json et project/DESIGN.md quand les
informations minimales sont présentes. Un dossier incomplet peut avoir des sorties
valides avec code 2 (Partial), ou 3 (Blocked) ; ce n’est pas un succès d’approbation.

Reprendre une collecte sans toucher aux empreintes :

```bash
python -m iaf guide --file ../mon-besoin/intake.json --answers ../mon-besoin/answers.json --interactive --output ../mon-besoin-complete
```

Cette commande reprend la collecte dans un nouveau projet. Pour conserver
l’historique d’un design existant, utiliser ensuite design-revise avec les
entrées structurées produites, selon unified-design-review.md. Le guide n’est
pas encore une interface de révision interactive de bout en bout.

Sans terminal interactif : omettre --interactive, renseigner answers.json et
relancer avec --file et --answers. L’empreinte du formulaire est créée automatiquement.

## Ajouter les politiques indépendamment de la cible

```bash
python -m iaf guide --file examples/guided/intake.json --answers examples/guided/answers.json --classification synthetic --catalog examples/governance/generic-catalog.json --output ../essai-politique
```

Le catalogue livré contient les brouillons du kit fourni : le résultat Blocked
est attendu. Aucun brouillon n’a été approuvé dans cette livraison.
--catalog est répétable ; design et design-revise l’acceptent également.
Omettre --catalog à la révision conserve les catalogues précédemment figés.
En fournir remplace explicitement les catalogues précédents. Ne pas supprimer
une politique requise sans l’arbitrage de l’organisation ; le poste local ne
fournit pas de politique centrale inviolable.

Une règle approuvée déclarée exige sources vérifiées déclarées, références de
revue et intervalle valid_from/expires_on inclusif (YYYY-MM-DD). Les dates sont
revérifiées pour une nouvelle analyse ou approbation. Le rejeu historique garde
sa date figée. Réimporter le catalogue pour actualiser son snapshot ; aucun dépôt
de politiques distant n’est consulté automatiquement. Les vérifications portent
sur les champs et les dates, pas sur l’identité réelle de l’approbateur.

Les conflits déclarés entre deux règles applicables bloquent. Une référence de
conflit non chargée ou un contexte absent reste non évalué. Les contradictions
non déclarées entre textes ne sont pas détectées automatiquement. Les règles
du kit sont de revue humaine ; elles ne deviennent pas des tests runtime.

## Limites

Le guide ne traite pas encore librement documents Word, diagrammes ou dépôts.
Il ne couvre pas toutes les topologies : fan-out, saga, fichiers, traitements par
lots, branches et compensations demandent un autre patron et une qualification.
Les plans d’erreurs, de sécurité et d’exploitation restent des questions à détailler,
pas un modèle d’exécution exhaustif. Les profils sont illustratifs. Aucun SSO,
signature de publication, import plateforme ou déploiement n’est réalisé.
