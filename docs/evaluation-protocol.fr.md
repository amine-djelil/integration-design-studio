[English version](evaluation-protocol.md)

# Protocole de comparaison humaine — IAF, fiche ISA-M et CALM

Version 0.1 — 1 novembre 2026. **Protocole préparé ; étude humaine non exécutée.**

## Question et hypothèses

Mesurer si IAF améliore la préparation et la revue d’un dossier d’intégration
sur des cas simples couverts. Hypothèses à éprouver : moins de ressaisie,
identification plus régulière des inconnues, décisions mieux reliées aux faits.
Aucune de ces hypothèses n’est validée par les tests logiciels.

La comparaison porte sur trois approches de travail, pas sur des produits
strictement équivalents : ISA-M fournit une méthode, CALM un langage et un outillage,
IAF un parcours spécialisé. Documenter cette asymétrie dans toute publication.

## Cas et entrée commune

- 01-sync : réservation, résultat immédiat, transformation et délai déclaré.
- 02-async : état de stock, persistance avant reçu, résultat différé.
- 03-migration : remise de commande, observations historiques non qualifiées,
  réponse perdue et rapprochement. L’équivalence métier reste à établir.

Les fichiers evaluation/cases/*.json sont tous synthétiques. Chaque condition
reçoit le même need.md, input.json, documents sources et catalogue de faits.
Ne pas fournir les dossiers IAF ou les exports CALM déjà générés à un autre bras :
ils contiennent le travail de structuration du générateur et biaiseraient l’effort.
Les oracles et défauts servent à contrôler les sorties, pas à guider le participant.

## Conditions

A. IAF Studio 1.1, sans LLM, depuis un dossier vierge.
B. Fiche rédigée pour l’étude à partir des axes documentés ISA-M, avec l’éditeur
habituel et les références SAP. Ce bras s’appelle « fiche inspirée ISA-M ».
Il ne mesure pas SAP Integration Assessment. Si cet outil est disponible, créer
un bras séparé et consigner version, configuration, règles et accès utilisés.
C. CALM 1.2 avec éditeur et CLI FINOS configurés, sans IAF. Consigner versions,
standards et patterns. Aucune validation CLI FINOS n’a été exécutée dans cette livraison.

L’installation et la prise en main sont chronométrées séparément du travail métier.
Même accès aux références, même possibilité de poser des questions, même limite
de temps. Consigner les faits manquants ; ne pas inventer les réponses.

## Répartition minimale proposée

Trois architectes et neuf sessions exploratoires, sans répéter le même cas pour
une personne. Ce petit échantillon oriente un pilote ; il ne démontre pas un gain
généralisable. Ajouter des sessions et des cas avant une affirmation commerciale.

| Participant | Session 1 : cas 01 | Session 2 : cas 02 | Session 3 : cas 03 |
|---|---|---|---|
| P1 | IAF | Fiche ISA-M | CALM |
| P2 | CALM | IAF | Fiche ISA-M |
| P3 | Fiche ISA-M | CALM | IAF |

Alterner également l’ordre des cas lors d’une répétition du pilote. Le protocole
initial ne permet pas de séparer statistiquement tous les effets d’apprentissage,
de cas et de compétence. Documenter expérience ISA-M/CALM et assistance reçue.

## Mesures à recueillir

| Mesure | Définition |
|---|---|
| Installation / prise en main | Minutes réellement observées, dépendances et incidents |
| Préparation | Temps actif jusqu’à un dossier soumis à revue ; pauses exclues et enregistrées |
| Ressaisies | Même fait ressaisi manuellement dans un autre artefact |
| Questions de clarification | Nombre, sujet et pertinence selon l’évaluateur |
| Erreurs critiques | Faux succès métier, acquittement prématuré, réémission aveugle, approbation implicite |
| Traçabilité | Exigences reliées aux mécanismes, responsables et vérifications attendues |
| Révision | Effort pour modifier un fait, identifier les décisions concernées et refaire la revue |
| Utilisabilité | Difficultés observées et appréciation expliquée par l’utilisateur |

Le temps d’exécution d’un script ne remplace aucune de ces mesures.

## Revue indépendante des sorties

Anonymiser auteurs et conditions lorsque possible ; normaliser la présentation
sans ajouter d’information. L’aveugle sera imparfait si les formats révèlent l’outil.
Confier la revue à un architecte qui n’a pas développé IAF et consigner tout lien.
Deux évaluateurs sont préférables pour discuter les divergences.

Dix critères : objectif/acceptation ; hypothèses/inconnues ; choix et alternatives ;
contrats/mapping ; délai/capacité ; doublons/corrélation ; effets inconnus/reprise ;
sécurité/données ; exploitation/bascule ; traçabilité/décisions/révisions.

Pour chaque critère : 0 absent ou faux ; 1 déclaration vague ; 2 mécanisme précis
avec responsable, conditions et vérification prévue. Les points ne donnent aucune
attestation runtime : les trois cas sont fictifs. Joindre un exemple du dossier
pour chaque score. Une erreur critique reste distincte du score et ne peut être
compensée par d’autres points. Distinguer hypothèse proposée et garantie établie.

## Décision après le pilote

Poursuivre le parcours spécialisé si les dossiers sont jugés exploitables et que
les observations montrent un effort ou une qualité meilleurs dans le périmètre.
Si CALM avec un formulaire léger offre le même résultat avec moins de maintenance,
réorienter IAF vers une extension CALM. Si la méthode et l’outillage existants
suffisent, réutiliser ces outils et conserver seulement les apports démontrés.

Les seuils de « gain acceptable » doivent être convenus avant mesure avec l’équipe
utilisatrice. Aucun seuil numérique n’est présenté comme un besoin déjà validé.
Ne pas compter les tests générés comme une preuve d’adoption ou d’originalité.

## Sources primaires

- SAP ISA-M et phases : https://learning.sap.com/courses/sap-process-orchestration-to-sap-integration-suite-migration/understanding-the-sap-integration-solution-advisory-methodology-isa-m-
- Demandes / questionnaires : https://help.sap.com/docs/integration-suite/sap-integration-suite/create-business-solution-request-and-interface-request
- Qualification technologique : https://help.sap.com/docs/integration-suite/sap-integration-suite/determine-integration-technology
- FINOS CALM : https://calm.finos.org/ et https://github.com/finos/architecture-as-code

Sources consultées le 1 novembre 2026. La fiche de l’étude est rédigée localement ;
aucun modèle propriétaire SAP n’est redistribué.
