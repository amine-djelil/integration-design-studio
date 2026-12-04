[English version](provenance-audit.md)

# Audit de provenance et comparaison avec SAP ISA-M

**AI-Augmented Integration Architecture Framework — 31 octobre 2026**  
Addendum aux conclusions de la recherche du 30 octobre 2026. Périmètre : provenance, recouvrements et différenciation vérifiable. Ce document ne remplace pas la revue de marché générale.

## 1. Conclusion et correction des conclusions antérieures

**Les éléments examinés ne permettent pas de qualifier le General Design de plagiat d’ISA-M. Ils ne permettent pas davantage de certifier son originalité.** Une proximité de démarche est établie : expliciter les besoins, contextualiser l’architecture, formaliser les pratiques et organiser les décisions humaines. Une reprise des formulations, schémas, questionnaires ou structures détaillées du General Design original reste à vérifier sur son texte intégral.

Trois corrections sont nécessaires :

- **ISA-M dépasse le choix technologique.** La méthode couvre aussi les blueprints, les bonnes pratiques, les responsabilités, la gouvernance et l’assurance qualité. [S1–S4]
- **Integration Assessment ne couvre pas à lui seul toute la méthode.** SAP indique expressément que la création de guidelines de développement et la checklist qualité présentées dans la méthode ne sont pas prises en charge par cet outil. [S3–S4]
- **Aucun avantage distinctif ne doit être déduit de l’absence d’une fonction dans quelques pages SAP.** « Non établi dans les sources examinées » ne signifie pas « inexistant chez SAP », ni « inédit sur le marché ».

Il faut aussi distinguer deux questions : la provenance des contenus et l’utilité du produit. Une implémentation peut être utile sans inventer une méthode nouvelle ; une différence d’implémentation ne prouve pas une originalité conceptuelle.

## 2. Corpus et limites de preuve

| Élément | Statut | Conséquence pour l’audit |
|---|---|---|
| General Design v1.0 intégral original | Non retrouvé dans les documents et conversations accessibles | Pas de comparaison exhaustive phrase à phrase, diagramme à diagramme ou questionnaire à questionnaire |
| Dossier de reprise du 30 octobre | Consolidation explicite ; pas une copie intégrale de l’original | Établit les décisions de travail retrouvées, pas leur première formulation ni leur antériorité |
| Article public d’Amine Djelil | Version courante consultée le 31 octobre ; date affichée : 28 avril 2026 [S11] | Source directe pour les cinq piliers ; la version courante ne prouve pas le contenu exact publié à cette date |
| Dépôt local, tag v0.1.0 | Conception et implémentation récentes consultables | Preuve des choix réalisés ici ; pas preuve de leur nouveauté ni de la provenance du texte original |
| Documentation officielle SAP | Méthode complète et documentation d’Integration Assessment [S1–S10] | Base de comparaison fonctionnelle ; documentation et produit doivent rester distincts |

La recherche de l’original dans les éléments accessibles n’a fourni que la consolidation. Le dossier Mac évoqué dans les échanges antérieurs n’est pas accessible depuis cet environnement. Aucune version manquante n’a été reconstituée en la présentant comme un original.

La documentation GitHub SAP a été consultée sur la branche main, résolue au commit **147acb7d15af1e4fb86e3093cc3e11d4782d9043** lors de l’audit. Les pages Help Portal et Medium sont des versions courantes. Leur consultation ne constitue pas une archive historique.

L’audit est documentaire et manuel. Il n’inclut ni accès au code interne SAP, ni essai du tenant Integration Assessment, ni détection exhaustive de similitudes sur tous les contenus. Aucune qualification juridique n’en découle.

## 3. Ce que fournit réellement ISA-M

ISA-M propose quatre phases : évaluer la stratégie, concevoir la plateforme hybride, définir les bonnes pratiques et organiser une pratique d’intégration distribuée. La méthode est applicable aux technologies SAP et tierces. Elle prévoit des politiques de choix technologique et des équipes décentralisées encadrées par une pratique commune. [S1–S2]

Les guidelines envisagées couvrent notamment la conception, les qualités d’intégration et le cycle de vie : tests, mises à jour, dépréciation, transport des contenus et supervision. C’est un périmètre méthodologique ; cela ne signifie pas que ces capacités sont toutes exécutées par Integration Assessment. [S3]

Ce dernier structure les applications, technologies, demandes et flux ; guide l’évaluation par questionnaires ; produit des recommandations ; permet une sélection humaine et conserve une décision de technologie. Les demandes ont des états et peuvent être rouvertes. [S5–S7]

SAP documente aussi des versions de contenu standard et un export/import global entre tenants. Ces fonctions sont réelles. Elles ne prouvent toutefois ni une équivalence avec nos contrats intermodules versionnés, ni un transfert sémantique complet vers un autre outil d’architecture. [S8–S9]

## 4. Matrice de comparaison

**Lecture :** « établi » signifie documenté ou observable dans le corpus, pas qualifié en production. Les différences ci-dessous sont des différences de périmètre ou de mécanisme ; aucune ne suffit à démontrer une invention.

| Dimension | ISA-M / Integration Assessment | Projet actuel | Conclusion défendable |
|---|---|---|---|
| Cycle de vie | Stratégie, architecture, pratiques et qualité ; la méthode évoque développement et exploitation [S1–S4] | Chaîne locale de conception, analyse, validation, décision et réévaluation | Fort recouvrement méthodologique ; l’outil local ne réalise pas le cycle de production complet |
| Neutralité technologique | Concepts ISA-M agnostiques ; technologies tierces configurables dans l’outil [S1, S5] | Noyau distinct des profils de plateforme et règles d’organisation | L’agnosticisme fournisseur n’est pas une différenciation suffisante |
| Gouvernance humaine | Responsabilités d’architectes, décisions de technologie et assurance qualité [S1, S4, S7] | Analyse séparée de l’approbation ; arbitrages et dérogations explicites | Objectif commun ; comparer précisément les droits et procédures |
| Modèle d’information | Demandes, interfaces, contexte applicatif, flux et décision de technologie [S6] | Requirement, Flow, Context, AnalysisResult, ArchitectureDecision | Recouvrement réel ; cinq objets ne constituent pas une preuve d’originalité |
| Cinq piliers | Les quatre phases SAP structurent une démarche d’adoption [S1] | Knowledge, Intelligent Mapping, Adaptive Transport, Agentic Flow Orchestration, Governance & Trust [S11] | Les phases SAP et les couches de l’article ont des fonctions différentes ; aucun alignement un-à-un établi |
| Fédération | Équipes décentralisées encadrées par une pratique commune [S1] | Catalogues de propriétaires distincts importés en snapshots ; noyau/profils/règles séparés | Organisation distribuée déjà connue ; notre fédération technique n’est pas une fédération d’identité d’entreprise |
| Contrats versionnés | Versions de contenu standard documentées [S9] | Schémas explicites ; révisions d’objets distinctes des versions de schéma | Deux niveaux à ne pas confondre ; absence d’équivalence détaillée établie |
| Transfert | Export/import de l’ensemble du contenu entre tenants, à version courante [S8] | Bundle de dossier, dépendances et preuves, import et rejeu local | Pas d’exclusivité sur l’export ; transfert natif entre iPaaS non démontré |
| Auditabilité et impact | Décisions de technologie documentées ; contenu administré [S7, S9] | Révisions conservées, liens exacts, impacts transitifs, historique | Différence opérationnelle à évaluer ; aucune absence générale d’audit SAP affirmée |
| IA facultative | Les sources examinées ne font pas du LLM une condition d’usage de la démarche | Exécution sans IA ; import consultatif de contribution ; interface remplaçable | L’absence de dépendance obligatoire à un LLM n’est pas exclusive |
| Extensibilité | Technologies, questionnaires et contenus adaptables [S5] | Règles déclaratives et profils ; procédures versionnées ; schémas fermés | Extensibilité présente des deux côtés, avec des limites distinctes |
| Git et ouverture | Dépôt public de documentation ; licence CC BY 4.0 de ce dépôt [S10] | Code et documentation en Git local ; aucune licence ouverte choisie | Dépôt public de docs ≠ code source du produit ; Git local ≠ projet open source |

### Ce que le code actuel prouve, et ce qu’il ne prouve pas

Les vérifications de v0.1.0 documentent 85 tests locaux et sept scénarios synthétiques. Elles étayent le fonctionnement des contrôles, des références, de l’impact et du transfert de dossier dans le périmètre testé. Elles n’établissent ni une innovation scientifique, ni une supériorité sur SAP, ni un gain de productivité chez un utilisateur réel.

L’article décrit également des capacités de production et une autonomie graduée. L’outil livré réalise de la conception et de la revue ; il ne déploie pas une couche de transport adaptative ni un orchestrateur agentique de transactions. Les procédures Markdown livrées ne sont pas des skills installés. Les modèles et plateformes réels n’ont pas été exécutés.

## 5. Registre de provenance

| Élément du projet | Origine documentée aujourd’hui | Attribution / action |
|---|---|---|
| Cinq piliers | Article public de l’auteur [S11] | Citer l’article comme formulation accessible ; préserver ses références existantes |
| Cinq objets, trois familles d’échanges, IA optionnelle, gouvernance humaine | Décisions retrouvées dans le dossier de reprise | Ne pas leur attribuer une date d’invention ou une origine ISA-M non prouvée |
| ADR-001 « Contract-first communication between architectural layers » | Intitulé conceptuel retrouvé dans la consolidation | Distinguer cette intention des structures JSON choisies récemment |
| JSON UTF-8, références kind/id/revision/sha256, schémas fermés | Choix de conception récents du dépôt, consignés dans les ADR | Ne pas les présenter comme le texte normatif original du General Design |
| CLI Python, moteur, stockage, export/import et rejeu | Implémentation réalisée dans cette session | Contribution d’implémentation ; pas preuve d’invention des techniques employées |
| ISA-M, ADR, EIP, OpenAPI/AsyncAPI, PROV | Références examinées dans l’étude comparative | Indiquer leur rôle exact ; citation de comparaison ≠ source historique de chaque décision |
| Questionnaires, illustrations ou templates SAP | Aucun import réalisé dans cet audit | Toute réutilisation future doit nommer l’artefact, sa version, sa provenance, sa licence et les adaptations |

L’article cite déjà plusieurs influences externes et mentionne sa préparation avec Claude. Cela documente une démarche de synthèse ; cela ne dispense pas de contrôler chaque référence et ne vaut pas validation scientifique de ses affirmations. [S11]

La formule « fondé sur ISA-M » ne doit pas être ajoutée rétrospectivement comme un fait établi. Elle pourrait décrire un futur alignement méthodologique, à condition de le décider et d’en documenter précisément le périmètre.

## 6. Que réutiliser et comment l’intégrer

1. **Qualification des besoins :** utiliser les domaines, styles et use cases ISA-M comme vocabulaire de départ lorsque pertinents. Maintenir une correspondance explicite avec Requirement et Context ; éviter de prétendre à une conformité sur la seule similarité des noms. [S1, S5]
2. **Guidelines et qualité :** examiner les templates de développement et de checklist SAP avant de rédiger des questionnaires équivalents. Séparer chaque question de son contrôle automatisable, de ses preuves attendues et de son propriétaire. [S3–S4]
3. **Décisions existantes :** privilégier une liaison ou un import explicite d’une décision Integration Assessment plutôt qu’une double saisie. Le mapping devra identifier pertes d’information, version et responsable de validation. Aucun connecteur n’est implémenté à ce stade. [S6–S7]
4. **Contrats techniques :** examiner OpenAPI pour les API HTTP, AsyncAPI pour les interactions événementielles et ADR pour la justification des décisions. Les schémas métier du dossier ne remplacent pas ces contrats et ne sont pas déclarés conformes à ces standards. [S12–S14]
5. **Provenance :** conserver source, version, rôle de la référence, adaptations et justification d’un choix. PROV peut guider un futur modèle d’échange ; le graphe interne actuel n’est pas une implémentation certifiée de PROV. [S15]

Le fichier LICENSE du dépôt documentaire SAP porte CC BY 4.0. Cette constatation ne s’étend pas automatiquement au logiciel Integration Assessment ni à chaque template accessible par un autre canal. Pour une reprise concrète, vérifier les conditions de l’artefact concerné et conserver les mentions applicables. Le projet local reste privé et sans licence ouverte choisie. [S10]

## 7. Recommandations pour le General Design v1.0

**Positionnement proposé, à retenir comme description du périmètre observable :**

> Un framework d’architecture d’intégration, accompagné d’un outil de référence dans Git, qui relie besoins, contexte, connaissances, analyses et décisions au moyen de contrats explicites, de contrôles déterministes et d’une gouvernance humaine. L’assistance IA est facultative. La transférabilité du dossier est testée localement ; celle des implémentations entre plateformes reste à qualifier.

Ce positionnement n’affirme ni invention de ces principes, ni remplacement d’ISA-M. L’intérêt potentiel réside dans leur mise en œuvre cohérente et inspectable. Sa valeur utilisateur reste à mesurer.

Les prochaines évolutions devraient suivre cet ordre :

- **P0 — Provenance :** conserver l’original lorsqu’il sera disponible, son empreinte et ses versions ; comparer alors textes, tableaux, diagrammes, exemples et questionnaires aux sources identifiées. Sans lui, le verdict sur le General Design demeure ouvert.
- **P0 — Spécification :** séparer invariants du framework, adaptations de plateforme, règles d’organisation et exigences de l’outil. Conserver la distinction entre vision à cinq piliers et périmètre exécuté.
- **P1 — Réutilisation :** établir un mapping ISA-M vers les objets du dossier sur un cas réel, sans modifier le noyau pour reproduire mécaniquement une taxonomie fournisseur.
- **P1 — Valeur :** comparer une revue du même dossier avec la pratique actuelle et avec l’outil. Mesurer temps, constats pertinents, faux positifs, exceptions documentées et coût de réévaluation.
- **P1 — Transfert :** vérifier sur deux plateformes réelles quelles connaissances, décisions et contraintes restent exploitables ; documenter ce qui nécessite une adaptation manuelle.
- **P2 — Publication :** préparer les attributions et une licence explicite avant diffusion. La gratuité et la publication du code ne constituent pas des preuves d’originalité.

**Décision recommandée aujourd’hui :** préserver le travail et réduire les affirmations. Ne pas abandonner le projet au motif d’un plagiat non établi ; ne pas investir dans un framework universel sur la seule promesse d’originalité. La prochaine justification d’investissement doit venir d’un cas d’usage comparatif et d’une provenance mieux établie.

## 8. Corrections apportées au dépôt

Cet audit est ajouté à la documentation et référencé dans le README. Le positionnement est corrigé pour refléter les quatre phases d’ISA-M et distinguer méthode et outil. L’affirmation générale d’absence de toute reprise textuelle est retirée, faute de pouvoir vérifier l’original intégral.

Le moteur, les contrats, les ADR et la licence ne sont pas modifiés. Le tag v0.1.0 et l’archive précédente sont conservés. Les conclusions de cet addendum prévalent sur les raccourcis contradictoires des échanges antérieurs ; le rapport initial reste un document daté, complété par cet audit.

## Références

Sources consultées le 31 octobre 2026. Les descriptions ci-dessus sont des synthèses et comparaisons, sauf le positionnement explicitement proposé.

- **S1 — SAP, The Phases of the SAP Integration Solution Advisory Methodology.** https://help.sap.com/docs/sap-btp-guidance-framework/sap-integration-solution-advisory-methodology/phases-of-sap-integration-solution-advisory-methodology
- **S2 — SAP, Integration Architecture Guide — SAP Integration Solution Advisory Methodology.** https://help.sap.com/docs/sap-btp-guidance-framework/integration-architecture-guide/sap-integration-solution-advisory-methodology?locale=en-US
- **S3 — SAP, Create Tailored Development Guidelines.** https://help.sap.com/docs/sap-btp-guidance-framework/sap-integration-solution-advisory-methodology/create-tailored-development-guidelines?locale=en-US
- **S4 — SAP, Ensure Integration Quality Assurance.** https://help.sap.com/docs/sap-btp-guidance-framework/sap-integration-solution-advisory-methodology/ensure-integration-quality-assurance
- **S5 — SAP, Integration Assessment Process.** https://github.com/SAP-docs/btp-integration-suite/blob/147acb7d15af1e4fb86e3093cc3e11d4782d9043/docs/ISuite_Integration_Assessment/integration-assessment-process-5769fcd.md
- **S6 — SAP, Integration Assessment APIs.** https://github.com/SAP-docs/btp-integration-suite/blob/147acb7d15af1e4fb86e3093cc3e11d4782d9043/docs/ISuite_Integration_Assessment/integration-assessment-apis-47847b5.md
- **S7 — SAP, Create a Business Solution Request and Interface Request.** https://github.com/SAP-docs/btp-integration-suite/blob/147acb7d15af1e4fb86e3093cc3e11d4782d9043/docs/ISuite_Integration_Assessment/create-a-business-solution-request-and-interface-request-f3d983a.md
- **S8 — SAP, Export and Import Content.** https://github.com/SAP-docs/btp-integration-suite/blob/147acb7d15af1e4fb86e3093cc3e11d4782d9043/docs/ISuite_Integration_Assessment/export-and-import-content-9236110.md
- **S9 — SAP, Update Content Maintained by SAP.** https://github.com/SAP-docs/btp-integration-suite/blob/147acb7d15af1e4fb86e3093cc3e11d4782d9043/docs/ISuite_Integration_Assessment/update-content-maintained-by-sap-06581f4.md
- **S10 — SAP-docs, btp-integration-suite, LICENSE.** https://github.com/SAP-docs/btp-integration-suite/blob/147acb7d15af1e4fb86e3093cc3e11d4782d9043/LICENSE
- **S11 — Amine Djelil, AI Won’t Fix Your Integration Mess. Architecture Will.** Version courante ; date affichée : 28 avril 2026. https://medium.com/@amine.djelil/ai-wont-fix-your-integration-mess-architecture-will-570a52e2cd1e
- **S12 — OpenAPI Initiative, spécification officielle.** https://spec.openapis.org/
- **S13 — AsyncAPI Initiative, spécification officielle.** https://www.asyncapi.com/docs/reference/specification/latest
- **S14 — ADR community, ressources sur les Architecture Decision Records.** https://adr.github.io/
- **S15 — W3C, PROV Overview.** https://www.w3.org/TR/prov-overview/

Sources internes : Dossier_reprise_framework_2026-10-30.docx ; dépôt local au commit 5cba6938b6d64a0d0764dca1a3a78104a4f08771 avant cet addendum ; docs/architecture.md, docs/contracts.md, docs/decisions/, docs/verification.md et evidence/. Ces sources internes documentent notre travail ; elles ne constituent pas une validation indépendante.

