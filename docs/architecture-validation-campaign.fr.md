[English version](architecture-validation-campaign.md)

# Campagne de validation d'architecture — IAF v1.15

## Objectif et ce que ce n'est **pas**

Reproduire des contrôles de revue d'architecture sur **six dossiers entièrement fictifs** aux contraintes d'ingénierie différentes. Toutes les attentes ont été rédigées et vérifiées par le **mainteneur**, pas par des relecteurs indépendants. Le score de 39/39 du benchmark établit la concordance avec ces assertions synthétiques ; il **ne mesure pas** la justesse architecturale, l'exactitude sémantique ni l'aptitude à la production.

Il n'y a ni choix automatique d'un gagnant, ni approbation de conformité, ni authentification de politiques d'entreprise. Aucune implémentation d'intégration sur une plateforme cible n'est nécessaire ni évaluée.

## Périmètre et contrôles

| Cas | Question d'architecture | Contrôles importants |
|---|---|---|
| Commandes SAP synchrones | Que signifie un succès après une réponse perdue ? | Déclarations d'idempotence contradictoires ; erreurs rattachées à la source ; obligation fictive d'identité métier |
| Événementiel / fan-out | Comment des consommateurs indépendants reçoivent-ils un événement ? | Pub-sub vs appel séquentiel ; contrat d'ordonnancement manquant ; politique de fan-out à périmètre défini |
| ESB vers iPaaS | Qui est responsable de la validation fonctionnelle ? | Mapping technique vs règle métier ; preuve de non-régression manquante ; politique de responsabilité |
| Transcodification | Où se trouve la table de correspondance de référence ? | Source de vérité, workflow d'approbation, cache d'exécution et périmètre organisationnel |
| Orchestration d'agents IA | L'écriture autonome dans l'ERP est-elle permise ? | Autorisation manquante, frontières des outils et point d'approbation explicite |
| EDI B2B | Le MFT côté partenaire contredit-il l'API à la frontière de l'entreprise ? | Pas de faux conflit entre frontières, ACK manquant, stockage des secrets |

L'entrée comprend six présentations PPTX synthétiques, des grilles d'évaluation et des choix JSON épinglés, ainsi qu'un pack de politiques d'organisation **fictif** contenant six règles obligatoires bornées par leur périmètre et une politique proposée non applicable. Chaque cas évalue **les deux alternatives**. Les contrats conservent l'empreinte SHA-256 exacte du document et des politiques. Les valeurs d'évaluation rédigées par un humain restent des déclarations, pas des verdicts d'architecture.

## Exécution

Depuis la racine de l'archive source :

```bash
python -m iaf benchmark-architectures \
  --manifest examples/architecture_benchmark/manifest.json \
  --output /tmp/iaf-architecture-benchmark
```

La commande crée `result.json`, `BENCHMARK-REPORT.md`, `EXPERT-REVIEW-FORM.md` et un `EXPERT-BRIEFS.json` sans appréciations. Elle se termine avec `0` si toutes les assertions du mainteneur concordent, `3` en cas d'écart et `4` si une source est invalide ou périmée. Elle n'appelle jamais de LLM/API externe. La CI n'utilise que des données synthétiques.

La reconstruction facultative des sources nécessite `python-pptx` comme dépendance de **développement** et la suppression explicite du répertoire de sortie des fixtures avant régénération. Les archives reconstruites reçoivent de nouvelles valeurs SHA-256 et imposent de revoir les attentes avant commit.

## Produire un paquet de revue en aveugle

```bash
python tools/make_blind_review_kit.py \
  --manifest examples/architecture_benchmark/manifest.json \
  --output /tmp/iaf-independent-review-blind.zip
```

Le ZIP en aveugle contient START-HERE (anglais et français), les six fichiers PPTX sources synthétiques,
les règles d'organisation fictives, une vue exigences/alternatives/contexte **sans appréciations rédigées**
et avec des **libellés d'options neutres** (`option-a`, `option-b`, ordre fixé par SHA-256), le formulaire
de revue (anglais et français) et une fiche `expert-review-record/0.1` vierge par cas et par emplacement de relecteur.
Il exclut `manifest.json`, les valeurs attendues du benchmark, les appréciations de décision, les évaluations
et les sorties IAF ; `tests/test_blind_review_kit.py` le décompresse et échoue sur chacun d'eux. Le ZIP est
reproductible à l'octet près (dates des entrées tirées des entrées épinglées). Le ZIP complet du benchmark
ne doit pas être remis aux relecteurs en aveugle. La procédure en deux phases, les commandes d'analyse et la
règle de publication sont dans le [protocole de revue experte](expert-review-protocol.fr.md#partie-2--revue-en-aveugle-du-benchmark-darchitecture).

## Protocole de revue indépendante (pas encore réalisé)

1. Remettre à deux architectes **distincts** les sources, exigences, alternatives et le pack de politiques, **sans** les résultats IAF ni les réponses attendues du mainteneur. Garder les réponses séparées jusqu'à ce que les deux soient remises.
2. Chacun évalue l'adéquation métier, les frontières, le traitement des données et contrats, la fiabilité, la sécurité, l'applicabilité organisationnelle et les décisions ouvertes. Chaque constat cite la source pertinente et indique son niveau de confiance.
3. Comparer leurs constats ; arbitrer les désaccords avec les responsables de domaine ou d'organisation concernés. Conserver les faits manquants comme inconnus plutôt que de les deviner.
4. Seulement ensuite, calculer le rappel et la précision de détection, les taux de faux positifs, les politiques obligatoires manquées, la calibration de l'incertitude et la complétude de la revue. Indiquer la taille de l'échantillon et toute non-indépendance d'un relecteur.
5. Recommencer après tout changement du moteur ou des politiques ; épingler toutes les révisions des sources et des décisions.

## Limites des sources

Des **orientations conceptuelles** publiques sont citées pour les discussions de conception et ne sont **pas** automatiquement contraignantes pour l'organisation. Le pack de politiques d'organisation fictif est clairement étiqueté et n'a aucune autorité d'approbation réelle.

- Enterprise Integration Patterns : [Request-Reply](https://www.enterpriseintegrationpatterns.com/patterns/messaging/RequestReply.html), [Publish-Subscribe](https://www.enterpriseintegrationpatterns.com/patterns/messaging/PublishSubscribeChannel.html), [Content-Based Router](https://www.enterpriseintegrationpatterns.com/patterns/messaging/ContentBasedRouter.html).
- Microsoft Azure Architecture Center : [Asynchronous Request-Reply](https://learn.microsoft.com/en-us/azure/architecture/patterns/async-request-reply), [Queue-Based Load Leveling](https://learn.microsoft.com/en-us/azure/architecture/patterns/queue-based-load-leveling).
- SAP Help Portal : [APIs on SAP Business Accelerator Hub](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2628c891a3a04f05a293c7ca5d23e4b6/1e60f14bdc224c2c975c8fa8bcfd7f3f.html).
- OWASP : [Excessive Agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/), [Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet).

## Pilote réel restreint (séparé, jamais commité)

Le PowerPoint client restreint fourni précédemment a été relu localement en mode restreint à l'aide de sa grille d'évaluation des preuves existante, curée par un humain. **17/19** citations ont été vérifiées dans le texte ; les deux restantes demandent une revue visuelle/manuelle. Les dix questions de contrôle d'architecture ont produit **neuf lacunes de preuve et un contrôle à source non vérifiée** ; aucune approbation d'architecture humaine n'est établie. Aucun document client, aucune citation extraite ni aucun rapport restreint n'est inclus dans l'archive publique des sources et fixtures.

## Lacunes produit mises en évidence par la campagne

- Les faits demandent encore une curation ; le moteur n'interprète pas de manière fiable tous les diagrammes et visuels des slides.
- L'évaluation des options est déclarée par un humain ou par une contribution LLM bornée ; IAF n'établit pas de manière indépendante sa solidité architecturale.
- L'adoption et la signature des règles d'organisation et des dérogations d'ADR ne sont pas authentifiées.
- La suite de cas est petite et ne contient que des exemples négatifs rédigés ; une analyse indépendante des faux négatifs reste à faire.

Ce sont des **lacunes d'exactitude et de gouvernance**, pas des exécuteurs d'intégration manquants.
