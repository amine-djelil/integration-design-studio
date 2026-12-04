# Conception globale de l’outil de référence

[English version](architecture.md) · [Index de la documentation (anglais)](README.md)


Version de conception du noyau 0.1 — 31 octobre 2026.

Extension 1.19 (9 novembre 2026) : réponse à l’audit indépendant de la v1.18. Le code se compose de **deux
sous-systèmes** : (A) le noyau canonique (`model`, `store`, `engine`, `service`, `design`, `intake`,
`behavior`, `policy`, `pilot`, `patterns`, `composition`, `calm`, Studio `/`) et (B) la chaîne de revue
(`architecture_assessment` → `decision_evaluation` → règles, gouvernance, garanties, HLD/DD → `review_workbench`,
Studio `/review`). La v1.19 ajoute à (B) une **couche de connaissance** (`knowledge`, `facets`, `styles`),
une **assistance LLM en amont** (`llm_assist`), des **sorties de comité** (`review_outputs` : MADR, CALM) et la
**mesure externe** (`expert_metrics`). La passerelle A↔B (enregistrer une revue comme `ArchitectureDecision` du
store, rejeu et impact) reste à faire ; `calm` (A) et `review_outputs.calm_projection` (B) sont deux projections
CALM distinctes de deux modèles distincts. L’enveloppe fédérée uniforme du General Design n’est pas retenue
(ADR-001, ADR-031). Les cinq piliers sont ramenés à deux dans le positionnement : *Knowledge* et
*Governance & Trust* ; mapping, transport et orchestration sont des capacités internes, non des couches livrées.
Extension application 1.0.0 : `web` expose l’interface locale ; `pilot` orchestre
les projets et générations ; `payloads` vérifie le sous-ensemble de contrats et
mappings. Les contrôles applicatifs sont recalculés par `engine`, y compris hors
interface. Voir [studio-design.md](studio-design.fr.md) et ADR-012.

Extension 0.5.0 : behavior décrit deux graphes de comportement limités et contrôle
leurs déclarations ; intake les génère sans valeurs implicites et design_review
injecte les contrôles obligatoires. Les traces sont purement illustratives.
Voir behavior-workflow.md et ADR-011.

Extension 0.4.0 : intake collecte le besoin et construit les étapes candidates de
deux patrons ; policy consomme des catalogues de gouvernance explicites, indépendants
des profils cibles. engine injecte leurs contrôles dans toute revue du dossier.
service vérifie les dates courantes avant nouvelle analyse ou approbation, tandis
que le rejeu conserve l’évaluation historique. Voir ADR-010 et guided-workflow.md.

Extension 1.23 (ADR-033) : **un seul dossier d'architecture, deux portes d'entrée**. *Concevoir* part d'un besoin (`pilot`), *Revoir* part d'un document (`review_workbench`). Les deux sont listés ensemble par `dossiers.index`. Une passerelle épinglée relie la conception à la revue et la revue à la conception ; elle est revérifiée à la création, et sa provenance est enregistrée hors des entrées. Les stockages restent séparés jusqu'à l'étape 3, qui est proposée.

Extension 1.19.2 (ADR-032) : rejeu par équivalence. Un dossier produit par un exécuteur
antérieur reste lisible ; il est recalculé sous son empreinte enregistrée et classé
`IDENTICAL`, `IDENTICAL_UNDER_CURRENT_ENGINE` ou `CHANGED_UNDER_CURRENT_ENGINE`. Seul ce
dernier état interdit une nouvelle décision avant `Pilot.rerun`. Le rejeu strict reste le
défaut de `service.replay`, `design.verify_document`, de la CLI et de la CI.

Extension 0.3.0 : design_review fournit des constats obligatoires à engine.evaluate,
recalculés depuis les snapshots ; service coordonne le Run et les arbitrages.
Les supports d’options et mécanismes sont figés dans le dossier. review_forms
prépare des questions sans approuver. Voir unified-design-review.md et ADR-008/009.

Extension 0.2.0 : design_contracts et design proposent une conception issue d’un
besoin indépendant des sources, cibles et organisations. design_adapters traduit
facultativement un export en observations neutres ; il n’est pas importé par le
cœur. Voir design-workflow.md et ADR-007 pour le périmètre expérimental et ses limites.

Extension 1.1 : `calm` projette le design vers le schéma CALM 1.2 ; les décisions
et le contrôle d’autorité restent dans le dossier IAF. La validation de schéma est
un outil facultatif de développement. Voir ADR-013 et calm-assessment.md.

Extension 1.2 : le laboratoire `evaluation/lab` et la commande source `tools/qualify.py`
réalisent la recette sur des fixtures synthétiques HTTP/SQLite et des oracles
indépendants. Ils restent séparés du runtime. Voir ADR-014 et qualification.md.

## Référence et périmètre

Cette implémentation réalise le périmètre de conception et de revue consolidé dans
`Dossier_reprise_framework_2026-10-30.docx` (sections 3, 5 à 11). Le texte intégral
original du General Design n’est pas disponible : ce dépôt ne prétend pas le reproduire.
Les décisions d’implémentation nouvelles sont identifiées dans `decisions/`.
L’outil prépare et gouverne les dossiers ; les plateformes exécutent les flux métier.

## Modules et responsabilités

| Module | Entrées | Sorties | Responsabilité |
|---|---|---|---|
| Noyau `model` | Objets et références | Contrats, empreintes | Cinq objets canoniques et types de support distincts |
| Stockage `store` | Artefacts validés | Révisions immuables | Écriture atomique sous verrou, intégrité, graphe de dépendances |
| Connaissances `catalog` | Catalogues locaux explicites | Sources et règles figées | Fédération par import de snapshots sourcés, sans exécuter du code externe |
| Règles `engine` | Contexte et règles | Sélection applicable | Prédicats déclaratifs fermés, traitement explicite des inconnues |
| Traitements `engine` | Dossier et sources | AnalysisResult | Constats significatifs, sources et règles citées |
| Validation `engine` | Dossier, règles, analyse | ValidationReport | Contrats, références et contrôles déterministes recalculés |
| IA `providers` | Contrat de contribution | Constats consultatifs | Absente par défaut, import de sorties explicites via interface remplaçable |
| Pilotage `service` | Références et options | Run | Coordonne sans approuver ; Continue, Partial ou Blocked |
| Gouvernance `service` | Bilan et arbitrages | ArchitectureDecision | Décision explicite, rôle local autorisé, justification et historique |
| Présentation `cli`, `report` | Commandes, Run | JSON et Markdown | CLI, rapports et codes de sortie exploitables en CI |

Déploiement : application modulaire Python locale, pas de microservices.

## Contrats des liaisons

Les trois familles d’échange sont séparées :
1. `IntegrationDossier` relie Requirement, Flow, Context et snapshots de sources.
2. `AnalysisResult` porte les constats et leurs références de règles et preuves.
3. `ArbitrationRequest` porte question, options et rôle attendu. Il ne vaut pas décision.

`ValidationReport` et `Run` sont des artefacts de support, pas de nouveaux objets
canoniques métier. Aucun module ne reçoit une enveloppe uniforme qui remplacerait
ces contrats distincts. Chaque liaison est décrite dans `contracts.md`.

## Correspondance avec les piliers

Knowledge Layer (v1.19) : sources ingérées et sourcées (`knowledge-source/0.1`), index local, dictionnaire de
facettes, contrôles de référence par style **appliqués** à chaque revue ; snapshots fédérés et provenance. Intelligent Mapping Layer :
contrôles déclaratifs de spécification de mapping et interface d’assistance ; aucune
conversion générale XSLT. Adaptive Transport Layer : analyse de propriétés déclarées
(idempotence, retry) ; aucune modification runtime. Agentic Flow Orchestration Layer :
pilotage du dossier et frontière IA ; pas d’agent autonome exécutant des transactions.
Governance & Trust Layer : validations, arbitrages, décisions et impact historique.
Ces limites sont des limites de version, pas une réduction de la vision de l’article.

## Invariants

- L’analyse et les décisions référencent des révisions exactes et leurs empreintes.
- Une révision nouvelle n’hérite d’aucune approbation antérieure.
- Les contrôles sont recalculés par l’exécuteur, jamais crus sur déclaration d’un LLM.
- Une référence invalide bloque ; une donnée inconnue ne devient pas conforme.
- Une règle obligatoire non vérifiable produit Partial, jamais une approbation implicite.
- Les règles non dérogeables en échec bloquent l’approbation.
- L’impact traverse les dépendances indirectes sans réécrire le passé.
- La reproductibilité déterministe exige la même empreinte d’exécuteur.

Extension 1.5 : pilot rattache une composition complémentaire à son snapshot et ses contrôles moteur ; web/UI et export réutilisent cette entrée figée. Voir ADR 017.

Extension 1.6 : `git_review` consomme un manifeste synthétique versionné dans
`reviews/<id>/manifest.json`, vérifie les contrats réels par empreinte canonique,
réutilise `design.build` et `verify_document`, puis facultativement `composition.run`.
Les rapports et ADR sont des sorties de contrôle, non des `ArchitectureDecision`.
Aucune branche ou identité GitHub n'est une autorité de décision sans règles de
protection et revue humaine externe. Voir `git-native-ci.md` et ADR-018.
