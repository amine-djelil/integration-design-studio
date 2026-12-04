[English version](qualification.md)

# Recette automatisée du périmètre supporté — édition 1.2

## Ce que « couverture complète » signifie ici

Le périmètre de recette est défini avant le verdict : 18 besoins synthétiques,
deux patrons, deux protocoles HTTP de laboratoire, les contrats et mappings du
catalogue, les huit scénarios de remise plus rejeu, gouvernance locale, révisions,
rejeu d’objets, projection CALM et huit patrons refusés. Chaque exigence du registre
qualification/coverage-matrix.json doit avoir une preuve PASS. Un contrôle absent
ou échoué interdit le verdict de recette. Cette couverture ne signifie pas
« tous les logiciels, besoins, plateformes et pannes possibles ».

Un second périmètre, fini, est exploré exhaustivement : alphabet de 13 événements,
deux patrons et budgets de 1 à 5 tentatives. Tous les préfixes légaux et toutes les
extensions illégales sont contrôlés. Les chemins de résultat inconnu ne doivent
jamais devenir succès ou réémission aveugle. L’oracle n’importe pas le graphe de
l’implémentation. Ses hypothèses sont visibles dans evaluation/lab/behavior_oracle.py.

## Trois niveaux de preuve

| Niveau | Exécution | Ce que cela établit |
|---|---|---|
| Design | Moteur IAF, défauts bloqués, politiques, révisions et rejeu | Cohérence calculable des dossiers et limites du contrat |
| Modèle | Oracle indépendant + exploration exhaustive bornée | Concordance du simulateur sur ce domaine fini |
| Réalisation de laboratoire | HTTP effectif, SQLite, deux enveloppes et clients | Effets, rejets et reprise observés dans cette réalisation de test |

Le laboratoire n’est pas le moteur d’exécution des intégrations IAF. Il réalise
explicitement les hypothèses des cas, sans prétendre générer une recipe Workato
ou exécuter Boomi, SAP ou MuleSoft. L’équivalence des deux protocoles porte sur les
données écrites, pas sur l’équivalence fonctionnelle de deux produits.

## Cas

Le catalogue couvre réservation synchrone avec transformation, stock asynchrone,
migration de commande, client imbriqué, facture à lignes, paiement borné, date
calendaire, horodatage zoné, Unicode, booléen, prix décimal, enum/const, nomenclature,
liste vide, null explicite, référence à motif, attribut optionnel et annulation.
Les tableaux sont copiés ; aucune agrégation ou boucle métier n’est inventée.
Les identités métier sont explicites dans les fixtures, distinctes d’un event_id.

## Scénarios HTTP par cas et protocole

1. Nominal : comparaison du payload effectivement écrit avec l’oracle attendu.
2. Erreur 503 avec absence d’effet explicitement garantie par le protocole de test,
   puis succès : deux tentatives, un effet.
3. Budget épuisé sur erreurs sans effet : HOLD, budget de tentatives du cas respecté, zéro effet.
4. Commit effectué puis connexion coupée : un POST, rapprochement, un effet.
5. Erreur 500 avec effet : rapprochement, aucun renvoi aveugle.
6. Commit puis réponse perdue et lecture de rapprochement indisponible : HOLD avec
   un effet existant, pas de deuxième POST.
7. Rejet permanent 400 : un POST, zéro effet, pas de retry.
8. Payload invalide : rejet avant appel, zéro POST et zéro effet.
9. Rejeu de même identité et contenu : deux POST, un seul effet.

Deux essais complémentaires envoient chacun 20 requêtes concurrentes de même
identité, suivies d’un contenu en conflit. L’unicité transactionnelle conserve
l’effet original. Ces résultats décrivent le destinataire SQLite du laboratoire.

En asynchrone, le worker committe l’outbox avant le reçu, puis relit les données
via une nouvelle connexion SQLite. Cela prouve la persistance et la réouverture
locale, pas une résistance à toutes les pannes matérielles ni un crash distribué.
Le laboratoire ne mesure pas les temporisations, le SLA ou le coût d’une plateforme.

## Contrats et oracles

Le test différentiel applique des variantes de types, bornes, champs obligatoires,
propriétés supplémentaires, listes, enums, constantes et formats au validateur IAF
et à python-jsonschema. La dépendance de référence date-time est obligatoire pour
ces essais ; une absence de validateur fait échouer la recette, jamais PASS implicite.
Le domaine exclut les divergences intentionnelles déjà publiées du sous-ensemble
IAF, telles que entier 1.0 versus integer et les variantes de casse RFC3339.
Les mots-clés hors sous-ensemble restent refusés, pas considérés comme validés.

Dix fautes explicites sont injectées : acceptation systématique des payloads,
rejet systématique, mapping vide, données écrites altérées, succès sans envoi,
reçu prématuré et corruption de quatre résultats de comportement. Toutes doivent
être détectées. Ce contrôle évite un banc de test qui déclarerait toujours PASS.

## Révisions et gouvernance

Chaque cas subit une décision de démonstration puis une modification ; le Run
change, aucune décision courante n’est héritée, les deux Runs sont exportés,
réimportés et rejoués. Ce sont des fixtures d’autorité fictive, pas 18 approbations métier.
Les scénarios de politiques vérifient brouillon, déclaration approuvée, expiration,
autre organisation, organisation inconnue et conflit déclaré. Aucun SSO ou droit
réel d’entreprise n’est présumé. Les tests unitaires restent complémentaires.

## Réaliser la recette

```bash
python -m pip install '.[qualification]'
python tools/qualify.py --output ../recette-iaf
python tools/seed_cases.py --output ../exemples-iaf
python -m iaf app --root ../exemples-iaf --demo --open
```

Le répertoire de sortie doit être nouveau. Ne pas exécuter avec python -O.
La galerie contient uniquement des dossiers synthétiques éditables, sans décision.
La livraison inclut les résultats déjà exécutés. Les lanceurs Explorer-les-cas
créent automatiquement une galerie de 18 dossiers dans IAF-exemples-1.2 du
dossier utilisateur, avec l’autorité OS locale de ce poste ; ils ne réutilisent
pas le compte de la machine de test. Les décisions sont initialement vides.
Un répertoire existant incomplet n’est jamais écrasé : choisir un nouveau nom
avec la commande seed_cases en cas d’interruption de la première préparation.

## Ce que valide le propriétaire

Le formulaire RECETTE_A_VALIDER.md porte sur l’acceptation de ce périmètre logiciel.
Il permet d’examiner les résultats, la couverture et les exclusions, sans refaire
les tests à la main. La validation d’un dossier réel consiste ensuite à confirmer
les faits et les arbitrages du besoin réel, avec les preuves pertinentes pour la
cible retenue. Un résultat de laboratoire ne signe pas ces décisions.

Cette recette mesure le logiciel, pas la qualité de son analyse d'architecture. Cette qualité
n'est mesurée que par des architectes externes indépendants, selon le
[protocole de revue experte](expert-review-protocol.fr.md#partie-2--revue-en-aveugle-du-benchmark-darchitecture) ;
aucune revue de ce type n'a encore été reçue.

La couverture des lignes et branches est mesurée et livrée séparément. Une ligne
exécutée ne prouve pas une assertion juste ; une matrice d’exigences complète ne
prouve pas que tous les branches du programme ou tous les besoins ont été testés.
Ces deux mesures restent affichées avec leur dénominateur réel.
