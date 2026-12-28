# IAF Studio — revue traçable des dossiers d'architecture d'intégration

[English version](README.md) · [Index de la documentation (anglais)](docs/README.md) · [Démarrer en 5 étapes](COMMENCER-ICI.md) · [Historique des versions](CHANGELOG.md)

**Version 1.33.1.** Application locale en Python (3.10 ou plus), sans dépendance d'exécution, sans compte et sans clé d'API.

## À quoi sert IAF

IAF aide un architecte à **préparer, relire et tracer** un dossier d'architecture d'intégration avant un comité. Formats lus : PowerPoint, Word, PDF, Excel, OpenDocument (texte, présentation, tableur), Markdown, texte, HTML et e-mails (`.eml`, `.msg`, pièces jointes comprises ; le Cci est retiré à l'import, ou le mail est refusé). Il sert à :

- **vérifier les preuves** : chaque affirmation cite une slide, la citation est retrouvée mot pour mot et le document est épinglé par empreinte SHA-256 ;
- **repérer ce qui manque ou se contredit** : faits non sourcés, déclarations divergentes sur un même périmètre, contrôles de référence que le dossier ne pose pas (`CONTROL_NOT_ADDRESSED`), règles de l'organisation non adressées ;
- **contrôler les listes d'interfaces d'un deck PowerPoint**, sans LLM, une fois la lecture de ses tableaux confirmée par vous, et en tirer un brouillon de préanalyse (expérimental) ([guide](docs/review-workbench.fr.md)) ;
- **comparer des alternatives** sur des critères explicites, en séparant ce que l'auteur **déclare** de ce que le moteur **déduit** ;
- **produire les livrables de comité** : HLD et Detailed Design en brouillon, ADR au format MADR 4.0, projection CALM 1.2 ;
- **garder la trace** des versions, des décisions humaines, de leurs justifications et de ce qui doit être revu quand une source change.

## Ce que IAF ne fait pas

- **Il ne juge pas une architecture.** IAF vérifie la cohérence et la traçabilité des déclarations. Une appréciation `favorable` vient de l'auteur. Une appréciation fausse mais bien sourcée passe sans alerte. Un statut `NO_FINDING` signifie « rien de détecté », pas « architecture validée ».
- **Il n'approuve rien.** Toute décision est saisie et justifiée par une personne. Elle n'est jamais déduite d'un contrôle réussi.
- **Il n'exécute pas d'intégration.** IAF ne déploie rien sur SAP, Workato, MuleSoft ou Boomi et ne prouve pas l'équivalence d'une migration.
- **Il n'appelle aucun LLM par défaut.** L'assistant de l'atelier prépare un prompt que vous copiez dans l'outil de votre choix. Les propositions du modèle sont vérifiées (citation exacte, sources existantes), puis ajoutées comme déclarations à qualifier, avec leur origine consignée. Un appel direct n'existe qu'en ligne de commande, vers un point d'accès privé, avec un consentement explicite.
- **Il n'a pas été validé par des experts indépendants.** Les tests (plus de 1 300) attestent que le logiciel fait ce que son auteur attendait sur des cas synthétiques. Ils ne disent rien de la justesse d'une recommandation (voir [Limites](#limites)).

## Installation

```bash
git clone https://github.com/amine-djelil/integration-design-studio.git && cd integration-design-studio
python3 -m iaf app --open            # aucune installation requise
```

Sous Windows : `py -3 -m iaf app --open`, ou les lanceurs `Demarrer-Windows.bat` / `Demarrer-macOS.command`. Pour disposer de la commande `iaf` : `python3 -m pip install .`.

## Trois façons de l'utiliser

| Parcours | Pour | Point d'entrée | Guide |
|---|---|---|---|
| **Atelier de revue** (`/review`) | Relire un dossier existant : PPTX, faits cités, contrôles, alternatives, règles de l'organisation, HLD/DD, ADR | Studio → **Atelier de revue avancée** → **Explorer un cas fictif** → **Exécuter la revue** | [review-workbench.fr.md](docs/review-workbench.fr.md) |
| **Studio de conception** (`/`) | Construire un besoin pas à pas, comparer deux patrons, enregistrer des versions et des décisions | Studio → **Explorer un cas synthétique** | [studio-guide.fr.md](docs/studio-guide.fr.md) |
| **Ligne de commande et CI** | Rejouer une revue dans un pipeline, ingérer de la connaissance, préparer un prompt d'assistance | `python3 -m iaf --help` | ci-dessous |

Exemples en ligne de commande, tous sur données synthétiques fournies :

```bash
# Revue d'un dossier avec contrôles de référence d'un style d'intégration
python3 -m iaf evaluate-decision --style erp-sync-api --calm \
  --source examples/architecture_benchmark/cases/sap-synchronous-order/source.pptx \
  --assessment examples/architecture_benchmark/cases/sap-synchronous-order/assessment.json \
  --file examples/architecture_benchmark/cases/sap-synchronous-order/decision.json --output ../revue-sap

# Ingestion de vos standards (export Markdown/HTML de Confluence ou de Git), puis recherche
python3 -m iaf knowledge-import --help
python3 -m iaf knowledge-search --help

# Préparation d'un prompt d'assistance (aucun appel réseau)
python3 -m iaf llm-assist-prepare --op challenge --style b2b-file-edi --classification synthetic \
  --assessment examples/evidence/synthetic-assessment.json --output ../assist
```

Codes de sortie : `0` réussite, `2` résultat partiel, `3` blocage fonctionnel, `4` entrée, contrat ou intégrité invalide. En CI, tout code non nul arrête le pipeline.

## Où sont vos données

- Projets du Studio et revues de l'atelier : `~/IAF-projects` (option `--root` pour un autre emplacement). Fichiers en clair, protégés par les droits de votre compte : **pas de chiffrement applicatif**.
- Le serveur écoute uniquement sur `127.0.0.1`, avec un jeton de session. **Aucun appel réseau sortant** n'est fait par défaut. Trois fonctions optionnelles peuvent en faire, seulement si vous les activez : l'import d'un document par lien (`iaf app --allow-downloads`, avec un consentement à chaque téléchargement), l'import de pages Confluence (`knowledge-import --confluence`) et l'appel d'un point d'accès LLM privé (`IAF_LLM_ENDPOINT`, en ligne de commande).
- Ne placez pas de dossier `internal` ou `restricted` dans un dépôt Git public. Les exports ZIP de l'atelier excluent le PowerPoint original, sauf demande explicite.
- Après une mise à jour d'IAF, vos dossiers restent lisibles. Si le nouveau moteur calcule un résultat différent, le Studio le signale et propose un rejeu traçable ([ADR-032](docs/decisions/ADR-032.fr.md)).

## Limites

- **Validation** : aucune revue experte indépendante n'a encore été menée. `iaf expert-metrics` et le [protocole de revue aveugle](docs/expert-review-protocol.fr.md) servent à la conduire. Le critère d'arrêt est d'au moins deux apports pertinents.
- **Connaissance embarquée** : 35 contrôles de référence, chacun rattaché à une référence neutre vérifiée (normes IETF, W3C, NIST, OpenAPI, CNCF, ASC X12, ISO 9735 ; OWASP ; ouvrages de référence). Leurs priorités sont proposées par IAF : aucune source ne les fixe. Les références d'éditeur (SAP ISA-M) et vos propres règles se chargent en packs complémentaires ([détail](docs/knowledge-and-assist.fr.md)).
- **Langues** : l'interface démarre en anglais, avec le français en option (menu de langue, ou `iaf app --lang fr`). Documentation partiellement bilingue.
- **Plateformes** : la matrice CI GitHub couvre Ubuntu et Windows avec Python 3.10 et 3.12, Ubuntu avec 3.14 et 3.15, et macOS avec 3.15. Les tests d'interface (jsdom) ne tournent que sur Ubuntu et macOS.
- **Pas de** SSO d'entreprise, de multi-utilisateur, de sauvegarde distante ni de qualification à l'exécution. Voir [travaux restants](docs/remaining-work.fr.md).

## Licence

Licence Apache 2.0 : voir [LICENSE](LICENSE) et [NOTICE](NOTICE). Copyright 2026 Amine Djelil.

## Pour aller plus loin

- Comprendre le produit : [architecture](docs/architecture.fr.md) · [contrats](docs/contracts.fr.md) · [décisions (ADR)](docs/decisions/) · [gouvernance](GOVERNANCE.fr.md)
- Fonctions détaillées : [connaissance et assistance LLM](docs/knowledge-and-assist.fr.md) · [revue des preuves](docs/architecture-evidence-review.fr.md) · [évaluation des alternatives](docs/architecture-decision-evaluation.fr.md) · [règles de l'organisation](docs/organization-governance.fr.md) · [garanties techniques](docs/technical-warrants.fr.md) · [CI Git](docs/git-native-ci.fr.md)
- Vérification : [matrice](docs/verification.fr.md) et journaux de rejeu dans `verification/`
- Historique : [CHANGELOG](CHANGELOG.md), notes de version et anciens README dans [docs/releases/](docs/releases/)
- Contribuer : [CONTRIBUTING.fr.md](CONTRIBUTING.fr.md)

Les règles et cas d'exemple sont synthétiques. Ce ne sont ni des règles d'une entreprise réelle, ni des recommandations universelles.
