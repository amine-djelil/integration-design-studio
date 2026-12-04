[English version](pattern-composition.md)

# Composition EIP déclarative — 1.4.0

Cette extension permet de décrire une chaîne bornée dans un fichier JSON
versionnable, de vérifier sa structure et de faire passer un témoin synthétique.
Elle est accessible en CLI ; la sélection et le formulaire Studio restent inchangés.
Elle ne transforme pas encore un besoin libre en composition et n’exporte pas
cette composition dans le dossier canonique, CALM ou une plateforme.

```bash
python -m iaf compose --file iaf/fixtures/composition/design.json --output ../design-verifie
python -m iaf compose --file iaf/fixtures/composition/design.json --witness iaf/fixtures/composition/input.json --output ../design-avec-temoin
```

Chaque commande exige un nouveau répertoire. `design.json` conserve la description
et `result.json` les références et résultats. Sans témoin, seul le contrôle
structurel est attesté. Avec témoin, le résultat comprend les empreintes du design,
du catalogue, du moteur, de l’entrée et des passages entre étapes. Les fichiers
peuvent être versionnés dans Git ; aucun commit ni arbitrage métier n’est automatique.

## Contrat et sémantique

`pattern-composition/0.1` contient id, version, classification synthetic et steps.
Chaque étape contient id unique, pattern, version exacte, input_contract,
output_contract et config. Les objets et paramètres inconnus sont refusés.
Le validateur de contrats est le sous-ensemble fermé de `iaf.payloads`, pas
un validateur JSON Schema général.

La première étape découpe un objet en fragments. Les étapes intermédiaires
transforment les payloads avec enrichissement ou routage. La dernière agrège
les fragments en une liste de payloads. Il faut 2 à 20 étapes, un seul découpeur
et un seul agrégateur. Les métadonnées de corrélation sont préservées.
Le routeur écrit sa destination dans le champ explicite target et refuse
l’écrasement d’un champ existant. L’enrichissement utilise des données locales
embarquées et un propriétaire déclaré.

Deux contrats adjacents doivent être identiques après canonicalisation. C’est
un contrôle conservateur : des contrats différents mais compatibles sont aussi
refusés. Il ne prouve pas l’assignabilité ni que tous les messages possibles
respecteront les contrats. Chaque entrée et sortie du témoin est validée au
passage effectif. Les contrats permissifs offrent une assurance limitée.

L’agrégation est en mémoire, sur un seul groupe, avec réception séquentielle
au tick logique zéro. Cette commande ne simule donc pas les délais réseau,
les reprises, les arrivées désordonnées ou la persistance. Le laboratoire 1.3
reste le contrôle séparé des permutations, doublons, conflits et délais.

## Sources et adaptations

Les définitions primaires sont celles de Gregor Hohpe et Bobby Woolf :
[Splitter](https://www.enterpriseintegrationpatterns.com/patterns/messaging/Sequencer.html),
[Content Enricher](https://www.enterpriseintegrationpatterns.com/patterns/messaging/DataEnricher.html),
[Content-Based Router](https://www.enterpriseintegrationpatterns.com/patterns/messaging/ContentBasedRouter.html),
[Aggregator](https://www.enterpriseintegrationpatterns.com/patterns/messaging/Aggregator.html).
Pages non versionnées, sections homonymes, consultées le 2026-11-01 pour le
catalogue 1.3 ; pas de nouvelle consultation ni de copie des pages dans cette étape.
Les métadonnées détaillées, limites et auteurs sont aussi inclus dans chaque résultat.

Le format JSON, l’égalité conservatrice des contrats, les bornes, la classification
synthetic, la topologie linéaire et l’ajout d’un champ destination sont des
**adaptations IAF**. Les sources ne prescrivent pas ces choix. Leur réutilisation
ne présume aucune licence de copie des illustrations ou textes des auteurs.

## Vérification et suite

Douze tests ciblent l’oracle de sortie, le déterminisme, la préservation des
entrées, les contrats, versions, identités, topologies, configurations inconnues,
l’absence d’écrasement et les erreurs de routage. La recette globale et le test
du paquet installé sont joints à la livraison. Aucune nouvelle couverture de
code ni validation humaine n’est déduite de ces essais.

Avant une utilisation métier : définir un design non synthétique, son cycle de
revue et son rattachement au dossier canonique. L’intégration au formulaire,
les branches, les sagas, l’outbox, les agents IA et les adaptateurs natifs ne sont
pas livrés par cette extension. L’approbation reste une action humaine explicite.

Recette locale de cette livraison (Python 3.12, 2026-11-01) : **271 tests PASS**
en 74,093 secondes ; démonstration noyau PASS ; laboratoire EIP PASS ; composition
CLI source et wheel installé PASS ; parcours HTTP local du wheel PASS.
La matrice CI est configurée mais son exécution distante n’a pas été observée.
