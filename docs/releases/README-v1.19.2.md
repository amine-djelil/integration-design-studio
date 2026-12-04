# AI Augmented Integration Architecture Framework

[English version](README-v1.19.2.en.md) · [English documentation index](../README.md)


**IAF Studio 1.19.2 — revue, provenance et gouvernance des dossiers d’architecture d’intégration, adossées à des connaissances ingérées.**
Une application locale livrée dans Git, utilisable sans compte ni clé API. Elle **ne conçoit pas** une
architecture à votre place : elle confronte un dossier (PowerPoint, DOCX, JSON) à des **connaissances ingérées**
— EIP, vocabulaire ISA-M, listes de contrôles de référence, ADR et standards de votre organisation (Confluence/Git),
revues précédentes — et sépare explicitement ce que l’auteur **déclare** de ce que le moteur **déduit**.
Un LLM peut lire le dossier et **proposer** faits, contrôles manquants et alternatives sourcées ; il ne décide rien.

### Nouveau en v1.19 — connaissance ingérée, LLM en amont, verdict discriminant

- `--style <erp-sync-api|event-fanout|b2b-file-edi|esb-ipaas-migration|reference-data-transco|agentic-tooling>` applique les
  **contrôles de référence** du style et signale **`CONTROL_NOT_ADDRESSED`** : les questions que le dossier ne pose pas.
- `iaf knowledge-import --markdown <export Confluence/Git>` / `--confluence <url> --space <KEY>` / `--reviews <root>` ; `iaf knowledge-search`.
- `iaf llm-assist-prepare --op extract|challenge|alternatives` puis `llm-assist-import` ou `llm-assist-call --provider private --allow-private` :
  propositions bornées (citations vérifiées mot pour mot, sources obligatoires), jamais des faits.
- `iaf repin` recalcule la chaîne d’empreintes ; `iaf alternatives` et `iaf decision-skeleton` produisent des candidats sourcés non notés.
- Chaque revue affiche **déclaré / déduit**, un **verdict** (`MANDATORY_CONFLICT`, `OPEN_POINTS_ONLY`, `NO_FINDING`), un **avis conditionnel par option**,
  la comparaison des politiques **au document**, un **ADR MADR 4.0** et une projection **CALM 1.2**.
- `iaf expert-metrics` compte l’apport, le rappel et la précision mesurés par des relecteurs externes aveugles — le critère d’arrêt du produit.

Guide : [docs/knowledge-and-assist.md](../knowledge-and-assist.md) · Audit d’origine et feuille de route : `reviews/IAF-v1.18/02-framework-audit/`.

### Nouveau en v1.18 — Atelier de revue accessible dans le Studio

Démarrer `python -m iaf app --open`, puis choisir **Atelier de revue avancée**.
Cet atelier relie l'indexation locale PPTX, la vérification de citations, la
comparaison des alternatives, les règles d'organisation, les rapports de risques,
les HLD/DD et les ADR. Une démo EDI **entièrement synthétique** est incluse.
Les sources, critères et options sont déclarés par l'architecte et restent
consultatifs ; aucune architecture n'est validée automatiquement. Les revues sont
sauvegardées localement et exportables, avec option explicite pour inclure le
PowerPoint original. Lire le [guide de l'atelier](../review-workbench.md).

### v1.15 — Architecture evaluation campaign (synthetic)

Run six pinned, fictional architecture dossiers through document evidence checks,
alternative comparisons and organization-scoped constraints:

```sh
python -m iaf benchmark-architectures --manifest examples/architecture_benchmark/manifest.json --output /tmp/iaf-architecture-benchmark
```

The output includes a regression report and a separate **blind expert review form**.
The maintainer-authored expectations cannot establish independent architectural accuracy.
See `docs/architecture-validation-campaign.md`. No enterprise source is packaged.


Nouveau en **v1.13** : assistance LLM optionnelle pour **examiner les alternatives et
formuler des questions**, sans modifier les contrôles ni les décisions. Mode manuel
`llm-prepare`/`llm-import` et appels explicites aux API OpenAI ou Anthropic
**uniquement sur données synthétiques**, avec `--allow-external`.
Toute contribution reste consultative et ses citations sont contrôlées par périmètre.
Voir [le protocole IA et les commandes](../llm-assisted-review.md).

```bash
python -m iaf llm-prepare --result /tmp/iaf-design-review/result.json \
  --output /tmp/iaf-llm-prompt
```

Nouveau en **v1.12** : les décisions évaluées peuvent être transformées en **dossiers
HLD et Detailed Design en brouillon**, avec graphe logique, revue des contrats,
qualités, sécurité, opérations et lacunes explicitement assignées. L'entrée
additionnelle est un contrat JSON **rédigé** et figé par empreinte, non une
invitation à inventer les éléments absents. Les schémas et la CI utilisent des
cas synthétiques. Lire [le guide HLD/DD](../architecture-design-dossiers.md).

```bash
python -m iaf evaluate-decision \
  --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --design-details examples/decision/synthetic-order-design-details.json \
  --output /tmp/iaf-design-review
```

Nouveau en 1.8 : **évaluation argumentée des alternatives** depuis un
besoin, une revue PowerPoint sourcée et des critères communs. Le moteur vérifie
le chaînage exigences → critères → contrôles → preuves → options, détecte les
preuves hors périmètre et les contrôles oubliés, et génère une matrice de
compromis ainsi qu'un ADR proposé. Voir [la documentation](../architecture-decision-evaluation.md)
et le [contexte compact de reprise](../STATE-COMPACT.md).

```bash
python -m iaf evaluate-decision --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json --output ../choix-architecture
```

Nouveau en 1.7 : **revue documentaire de General Designs PowerPoint en local**.
IAF vérifie l'empreinte des slides, la présence de citations, les divergences
entre déclarations correctement contextualisées, les exigences de preuve et
les questions d'arbitrage. Une référence de pattern ou une citation présente
ne vaut pas validation métier. Aucun document restreint n'est publié sur Git.
Voir [le mode d'emploi](../architecture-evidence-review.md).

```bash
python -m iaf evidence-review --source examples/evidence/synthetic-orders.pptx \
  --file examples/evidence/synthetic-assessment.json --output ../premiere-revue
```

Nouveau en 1.6 : la revue d’architecture depuis Git peut s’exécuter sur une pull request,
indépendamment du navigateur : manifeste versionné, contrats vérifiés par empreinte,
rejeu du design, témoin EIP facultatif, références sourcées, rapport Markdown et
brouillon ADR. **Le statut REVIEW_REQUIRED n’est jamais une approbation humaine.**
Quatre dossiers synthétiques accompagnent cette édition (EIP, ERP, saga microservices,
agentique). Lire [la CI et ses limites](../git-native-ci.md).

```bash
python tools/git_review.py --output ../iaf-pr-reviews
```

Nouveau en 1.5 : la [composition EIP complémentaire](../studio-composition.md)
est éditable dans Studio, versionnée avec l’entrée du dossier, contrôlée par le
moteur et incluse dans l’export. Son témoin reste synthétique et sa topologie
n’est pas fusionnée au design primaire ou à CALM.

Nouveau en 1.4 : [composition EIP déclarative](../pattern-composition.md) en CLI,
avec contrats par étape, références figées dans le résultat et témoin synthétique.
Cette tranche est indépendante du formulaire Studio et ne constitue pas un
moteur distribué ou un nouveau parcours de génération depuis un besoin libre.

Nouveau en 1.3 : **Catalogue sourcé** accessible dans la barre latérale : 20 fiches
(EIP, microservices, workflows et agents IA), 26 règles IAF proposées, et quatre
modèles EIP de laboratoire. Les références, adaptations et preuves sont séparées.
Les fiches ne deviennent pas automatiquement des designs exécutables ni des politiques.
Lire [le catalogue et ses limites](../pattern-catalog.md) et [la bibliographie](../pattern-sources.md).

Nouveau en 1.2 : **18 cas métiers**, laboratoire HTTP/SQLite avec deux protocoles,
contrôles différentiels de contrats et exploration exhaustive bornée du comportement.
Le dossier de recette lie chaque critère à des preuves exécutées et sépare la
couverture des exigences de la couverture du code. Lire [la qualification](../qualification.md).
Le formulaire de recette utilisateur reste vierge jusqu’à votre validation.

Nouveau en 1.1 : l’export du dossier inclut une projection **CALM 1.2** et un bilan
explicite de ce qui est traduit. Trois cas synthétiques et un protocole de revue
indépendante sont fournis. Lire [l’étude et les résultats](../calm-assessment.md).
Les performances humaines et la supériorité sur l’existant ne sont pas mesurées.
Un défaut de couverture de la transformation avec SLO découvert par ces cas est corrigé.

Pour conserver les dossiers 1.0 avec leur exécuteur exact, lancer cette édition dans
un espace distinct : `python -m iaf app --root ~/IAF-projects-1.7 --open`.
Aucune migration automatique des anciennes décisions n’est effectuée.


## v1.10 — Analyse de robustesse des choix d’architecture

Sur une matrice d'alternatives déjà étayée, IAF réévalue **chaque alternative**
sur **chaque critère touché** par un scénario hypothétique explicite. Il
sépare conflits obligatoires préexistants et nouvellement déclarés, signale
les sensibilités et les compromis opposés sur critères négociables, et prépare
les questions d'arbitrage avec **exigence, contrôle, propriétaire et preuve**.
Pas de score, de classement ou de décision implicite ; une hypothèse reste
une hypothèse, même lorsque le rapport est déterministe.

```bash
python -m iaf evaluate-decision \
  --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --stress examples/stress/synthetic-order-stress.json \
  --output ../v110-scenario-review
python -m tools.check_stress_corpus \
  --corpus examples/stress/synthetic-architecture-corpus.json \
  --output ../v110-synthetic-corpus-report.json
```

Voir [la revue de robustesse](../architecture-stress-review.md), la
[référence méthodologique](https://www.sei.cmu.edu/library/architecture-tradeoff-analysis-method-collection/)
et le [contexte compact](../STATE-COMPACT.md). Les quatre cas du corpus
(ERP/EDI, évènementiel versus bulk, transfert fichier versus API, orchestration
agentique) sont fictifs, avec **20 attentes manuscrites** de test logiciel.

## v1.9 — Contextualisation sourcée des règles et validation du raisonnement

IAF vérifie désormais **qu'une règle est pertinente pour le contexte de chaque alternative** avant de poser une question de conception. Les trois états sont `APPLICABLE`, `NOT_APPLICABLE`, `UNDETERMINED`. Le dossier garde les références, limites, hypothèses et liens vers les citations d'origine, sans validation automatique d'architecture.

```bash
python -m iaf evaluate-decision \
  --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --rulebook examples/contextual/synthetic-rulebook.json \
  --context examples/contextual/synthetic-order-context.json \
  --output ../v19-decision-review
python -m iaf evaluate-rule-corpus \
  --rulebook examples/contextual/synthetic-rulebook.json \
  --cases examples/contextual/synthetic-corpus.json \
  --output ../v19-synthetic-corpus
```

Guide : [`docs/contextual-rule-qualification.md`](../contextual-rule-qualification.md). Protocole de revue experte : [`docs/expert-review-protocol.md`](../expert-review-protocol.md). Les tests du corpus sont **synthétiques**, pas des jugements d'architectes indépendants. Aucun flux cible exécutable n'est demandé ni généré.

## Ouvrir l’application

Prérequis : Python 3.10 ou supérieur. Depuis ce dossier extrait :

```bash
python -m iaf app --open
```

Sur macOS/Linux, utiliser `python3`. Sous Windows, `py -3` convient également.
Les lanceurs `Demarrer-Windows.bat` et `Demarrer-macOS.command` font la même chose.
Laisser le terminal ouvert. Le serveur écoute uniquement sur `127.0.0.1`, sur un
port libre. Les projets sont enregistrés dans `~/IAF-projects` ; aucun appel réseau
sortant n’est réalisé. Pour un espace distinct : `--root /chemin/mes-projets`.

Commencer par **Explorer un cas synthétique**, enregistrer, puis parcourir Design,
Revue et Versions. Le cas fictif ne constitue jamais une approbation réelle.
Le [guide utilisateur](../studio-guide.md) décrit les contrats, mappings,
politiques, exports, sauvegardes et erreurs. La [conception de l’application](../studio-design.md)
explique l’architecture et les limites d’assurance.

Cette version termine le périmètre local défini dans les
[critères de livraison](../studio-release.md). Elle couvre deux patrons :
requête–réponse et remise asynchrone durable. Elle ne fournit pas de déploiement natif,
de preuve d’équivalence d’une migration, de SSO d’entreprise ou de qualification runtime.
Les [extensions restant à développer](../remaining-work.md) sont distinguées des
fonctions livrées. Aucune originalité de méthode ni supériorité sur ISA-M n’est déduite
par le fait d’avoir produit cette implémentation.

## Démarrer immédiatement

Nouveau : comportements de défaillance, corrélation, reçu d’acceptation, reprises
bornées et réconciliation sont décrits et évalués dans le design guidé :

```bash
python -m iaf behavior-demo --output ../essai-comportements
```

Lire [le parcours des comportements](../behavior-workflow.md). Les traces sont
synthétiques : aucun appel de plateforme, aucune mesure de SLA ni approbation.

Nouveau : partir d’un besoin court, choisir entre deux pistes et préparer le design
sans écrire les étapes techniques. Les politiques sont chargées séparément de la cible.

```bash
python -m iaf guide-demo --output ../essai-guide
python -m iaf guide --objective "Acheminer une commande vers mon ERP" --interactive --output ../mon-besoin
```

Voir [le guide 0.4](../guided-workflow.md) pour les réponses, catalogues,
codes de sortie et limites. Le catalogue livré contient des brouillons, son
chargement bloque une approbation. L’outil ne vérifie pas l’identité réelle des
approbateurs de politiques et ne fournit aucune preuve d’exécution plateforme.

La conception détaillée, les contrôles, les arbitrages et les décisions utilisent
désormais le même parcours. Essayer une revue et des révisions entièrement synthétiques :

```bash
python -m iaf review-demo --output ../essai-revue
```

Lire [le parcours unifié](../unified-design-review.md). Une exigence non couverte
bloque aussi une revue ordinaire ; une simple liaison à une étape ne suffit plus
pour rendre le design approuvable. Les options et mécanismes doivent être documentés
et revus. Les décisions de démonstration restent sans valeur d’approbation réelle.
Les [travaux restants](../remaining-work.md) précisent les limites du produit.

Nouveau : un besoin agnostique des technologies et organisations, deux vues cibles
illustratives et un apport facultatif d’observations sur l’existant :

```bash
python -m iaf design-demo --output ../essai-design
```

Lire [le parcours de design](../design-workflow.md). L’essai prouve une conservation
des données de conception sur un exemple synthétique, sans exécution Workato ou
Boomi, sans approbation humaine et sans règles d’organisation implicites.

Python 3.10 ou supérieur. Aucune dépendance runtime et aucune clé API.
Depuis le dossier du projet extrait, sous Linux, macOS ou Windows :

```bash
python -m iaf --help
python -m iaf demo --output ../ma-premiere-demo
```

Sous certains systèmes, utiliser `python3` au lieu de `python`.
Le répertoire de sortie doit être nouveau. La démonstration ne contacte aucun service.
Elle produit sept rapports Markdown, des artefacts JSON, les impacts, un bundle
portable et sa réimportation vérifiée. Toutes ses décisions portent l’assurance
`demonstration` : elles ne constituent pas des approbations humaines réelles.

Pour installer une commande `iaf` dans un environnement Python :

```bash
python -m pip install .
iaf --help
```

L’exécution directe par `python -m iaf` est la voie sans téléchargement.
L’installation par pip peut télécharger son outillage de construction ; dans un
environnement équipé de setuptools et wheel, employer
`python -m pip install --no-deps --no-build-isolation .` pour éviter cela.

## Ce que fait la version

- Cinq objets canoniques et trois contrats d’échange distincts, schémas fermés.
- Révisions immuables et références exactes avec empreintes.
- Catalogues de connaissances et règles fédérés, sources archivées localement.
- Règles conditionnelles, contrôles de déclaration de mapping et transport,
  résultats PASS/FAIL/NOT_APPLICABLE/NOT_EVALUATED/ADVISORY.
- Modes Continue/Partial/Blocked, contrôles obligatoires et arbitrages non contournables
  par une contribution IA.
- Décisions motivées, exceptions bornées, historique et recherche d’impact transitive.
- Export/import autonome, rejeu déterministe et rapports pour revue.
- Assistance facultative via fichier JSON, interface Provider et procédures versionnées.
- Tests automatisés, commandes utilisables en CI et workflow GitHub fourni.

## Exemple manuel complet

Créer un workspace privé local, initialisé avec le compte OS courant comme architecte :

```bash
python -m iaf --workspace ../mon-dossier init --git
python -m iaf --workspace ../mon-dossier put --kind IntegrationRequirement --id besoin --file examples/requirement.json
python -m iaf --workspace ../mon-dossier put --kind IntegrationFlow --id livraison --file examples/flow.json
python -m iaf --workspace ../mon-dossier put --kind ArchitectureContext --id contexte --file examples/context.json
python -m iaf --workspace ../mon-dossier catalog examples/catalog/catalog.json
python -m iaf --workspace ../mon-dossier dossier --id livraison --name LivraisonERP --requirement IntegrationRequirement/besoin@1 --flow IntegrationFlow/livraison@1 --context ArchitectureContext/contexte@1 --source SourceSnapshot/example-design@1
python -m iaf --workspace ../mon-dossier run --dossier IntegrationDossier/livraison@1 --ruleset RuleSet/synthetic-policy@1
```

La dernière commande affiche un token `Run/run-...@1`. Employer **le token réellement
retourné**, sans recopier des points de suspension, dans les commandes suivantes :

```text
python -m iaf --workspace ../mon-dossier replay --run TOKEN_RETOURNE
python -m iaf --workspace ../mon-dossier report --run TOKEN_RETOURNE --output ../revue.md
python -m iaf --workspace ../mon-dossier export --root TOKEN_RETOURNE --output ../dossier-portable.json
```

La commande `run` n’approuve rien. Pour un dossier réel, l’architecte autorisé lit le
rapport puis exécute lui-même la commande `decision` avec le token, un nouvel
identifiant, l’outcome et sa justification. Ne pas confier cette action à un assistant.
Pour corriger un flux, modifier le fichier de contenu puis rappeler `put` avec le
même identifiant : nouvelle révision. Constituer un nouveau dossier qui pointe vers
cette révision. Les anciennes décisions restent liées aux anciennes versions.

```bash
python -m iaf --workspace ../mon-dossier impact
python -m iaf --workspace ../mon-dossier verify
python -m iaf guidance --name integration-review
```

## Commandes et codes de sortie

`init`, `put`, `catalog`, `dossier`, `analyze`, `validate`, `run`, `decision`, `impact`,
`replay`, `export`, `import`, `report`, `verify`, `show`, `list`, `schemas`, `guidance`, `demo`.
Toutes les commandes ont `--help`. JSON sur stdout ; erreurs structurées sur stderr.
0 : opération réussie ou Continue. 2 : Partial. 3 : Blocked fonctionnel.
4 : contrat/intégrité/autorisation/entrée invalide. 2 est aussi le code d’argparse
pour une syntaxe CLI invalide ; seules les commandes run/validate utilisent 2 pour
un état Partial structuré. En CI, tout code non nul empêche le passage.

## Architecture avant implémentation

Lire dans cet ordre :
1. [Conception globale](../architecture.md)
2. [Contrats des interfaces](../contracts.md)
3. [Décisions ADR](../decisions)
4. [Implémentation détaillée](../implementation.md)
5. [Gouvernance](../../GOVERNANCE.md)
6. [Limites et antériorités](../related-work.md)
7. [Matrice de vérification](../verification.md)
8. [Audit de provenance et comparaison ISA-M](../provenance-audit.md)

Les versions des schémas sont distinctes des révisions des objets. Git conserve
l’évolution des fichiers ; l’outil conserve les liens sémantiques entre révisions.
Les règles d’exemple sont synthétiques et ne sont pas les règles d’une organisation réelle ni des
recommandations universelles sur les intégrations.

## Vérifier le projet

```bash
python -m unittest discover -s tests -v
python tools/check.py
```

Le workflow CI est livré, mais son exécution distante reste à constater sur un dépôt GitHub dédié. La validation humaine reste externe au moteur et nécessite des protections de branche configurées sur le dépôt.
Les règles métier, le périmètre des adaptateurs et les habilitations réelles doivent
être qualifiés avant usage en entreprise. La présence d’une déclaration dans un dossier
ne prouve pas son application sur une plateforme. Aucun job Workato ou appel LLM réel
n’est attesté par cette version.

## Organization-specific policies and ADRs (v1.14)

Use `evaluate-decision --org-pack PACK.json --org-context CONTEXT.json` to confront every design alternative with a separately governed organization policy catalogue. The resulting `ORGANIZATION-GOVERNANCE.md` and HLD/DD sections show lifecycle, applicability, potential conflicts and unverified exceptions. See [documentation](../organization-governance.md) and the synthetic example in `examples/organization/`. **No policy approval is inferred.**

## v1.16 — Limited semantic rating challenges

`evaluate-decision` accepts an optional `--semantic-bridge` when an organization pack/context is supplied. It produces a review of possible disagreements between declared favorable ratings, pinned documentary evidence and *declared* applicable organizational obligations. This is not an automatic semantic correctness evaluator. See [semantic rating challenges](../semantic-rating-challenges.md). Six synthetic seeded mutations can be replayed with `benchmark-semantic`.


## v1.17 — Contrôle des garanties techniques déclarées

La commande `evaluate-decision --technical-warrants <file.json>` compare des conditions
techniques **encodées par un humain**, avec unité, périmètre et référence explicite
à une exigence de projet ; aucun pack de politiques organisationnelles n'est requis.
`benchmark-technical` vérifie 6 contradictions injectées et 6 témoins fictifs,
sans prétendre connaître la réalité technique. Un export d'avis experts vierge
permet de comparer les jugements seulement après collecte externe. Voir
[documentation des contrôles techniques](../technical-warrants.md) et ADR-029.
