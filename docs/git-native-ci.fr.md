# IAF 1.6 — Revues d'architecture Git-native

[English version](git-native-ci.md) · [Index de la documentation (anglais)](README.md)


## Objectif et assurance

Cette édition ajoute un chemin **dossier versionné → contrôles CI → rapport →
revue humaine**. Elle ne transforme pas un passage de tests en décision.
L'interface Studio reste facultative. Le moteur IAF reste agnostique des
plateformes et sans dépendance runtime. Les données livrées sont synthétiques.

Le job `git-native-review` vérifie les manifestes `reviews/<id>/manifest.json`,
les empreintes SHA-256 du contenu canonique des contrats, la présence des
manifestes dans chaque dossier, les profils, les
règles de validation du moteur, le rejeu déterministe et éventuellement un
witness de composition EIP. Il génère `REPORT.md`, `summary.json`, puis par
dossier `result.json`, `REVIEW.md`, `ADR-DRAFT.md` et les pièces de preuve.
La proposition de design est isolée des décisions humaines.

## Lancer depuis Git (sans Studio ni LLM)

Prérequis Python >= 3.10. Depuis la racine du projet, choisir un répertoire de
sortie **qui n'existe pas** et ne contient aucune donnée confidentielle :

```bash
python tools/check.py
python -m unittest discover -s tests -v
python tools/git_review.py --output ../mes-revues
```

Pour ne rejouer qu'un dossier :

```bash
python tools/git_review.py --manifest reviews/erp-order/manifest.json --output ../revue-erp
```

Le code de sortie de `tools/git_review.py` vaut 0 si tous les dossiers sont prêts
pour revue humaine, 1 si au moins un dossier est bloqué ou qu'une erreur de
parcours survient. **0 n'est ni une approbation ni une autorisation de déploiement.**
Le rapport consolide les statuts, les contrôles et les inconnues. Chaque dossier
est vérifié avec des fichiers versionnés et le moteur local, sans appels réseau.

## Exemple de manifeste versionné

```json
{
  "schema": "iaf-git-review/0.1",
  "id": "erp-order",
  "title": "Commande ERP — synthétique",
  "classification": "synthetic",
  "reviewer_role": "integration-architect",
  "inputs": {
    "need": "examples/design/need.json",
    "profile": "examples/design/workato.json",
    "options": "examples/design/options.json",
    "justifications": "examples/design/justifications.json"
  },
  "contracts": {"order": "examples/design/order-contract.json"},
  "patterns": ["eip.idempotent-receiver", "microservices.transactional-outbox"]
}
```

Les paths sont relatifs à la racine Git : chemins absolus, traversal et liens
symboliques sont refusés. Toutes les références doivent être des fichiers JSON
présents dans le dépôt, de taille maximale 2 MiB par entrée. Chaque ID de
contrat du besoin doit être relié à un fichier concret ; le SHA-256 canonique
est contrôlé. Les champs additionnels du manifeste sont interdits. Le champ
`composition` facultatif référence `design` et `witness` ; il évalue uniquement
les quatre modèles EIP linéaires bornés, pas un moteur de médiation réel.

## Utilisation sur GitHub

Le workflow `.github/workflows/check.yml` définit un job séparé
`git-native-review`, déclenché sur `pull_request`, `push` et manuellement.
Il a uniquement `contents: read` et ne prend ni secret, ni token fournisseur, ni
permissions d'écriture PR. Le rapport synthétique est publié dans **Checks →
Summary** du run ; l'ensemble des preuves est archivé comme artefact du run
`iaf-git-reviews` avec une rétention de 14 jours. Si un dossier est bloqué, le
job échoue et un dépôt configuré pour exiger ce check interdit la fusion.
Le pipeline existant `check` (matrice de plateformes/Python, tests et démos)
continue de tourner indépendamment.

**À configurer par l'administrateur du dépôt cible** : créer un ruleset / une
protection de `main` exigeant une pull request, au moins une revue humaine
indépendante et le status check `git-native-review` (ainsi que les contrôles
`check` pertinents). Pour des propriétaires de code désignés, ajouter un
`.github/CODEOWNERS` utilisant uniquement des comptes/équipes réellement
habilités, puis exiger une revue par code owner. Aucun CODEOWNERS fictif n'est
fourni ici. Vérifier la règle avec une PR contenant un changement de contrat
et un contrôle en échec. La CI seule ne garantit pas le blocage de fusion sans
protection active dans GitHub.

Documentation GitHub :
- https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets
- https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners
- https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands

## Quatre dossiers synthétiques (pas quatre garanties de production)

| Dossier | Vérification effective | Non réalisé |
|---|---|---|
| `eip-composition` | Design, contrats, témoin Splitter → Enricher → Router → Aggregator | Exécution middleware |
| `erp-order` | Besoin, contrat, options/justifications, sources de patterns | Appel ERP, idempotence réelle |
| `microservices-saga` | Design, contrat, références sourcées du pattern | Compensation, transaction distribuée |
| `agentic-incident` | Design, contrat, références sourcées et question d'autorité | LLM, agents, tool calls, approbation authentifiée |

Les patterns microservices et agentiques sont des fiches **reference-only**.
Le catalogue distingue source consultée et interprétation IAF ; il ne prouve
pas conformité, exécution native ni originalité. Les propositions ne sont pas
qualifiées par des mesures d'acceptation métier. `REVIEW_REQUIRED` est un
résultat normal et **le reviewer doit encore examiner les inconnues**.

## Sécurité et limites

Ne pas placer de données de production, credentials, secrets, documents internes
ou données personnelles dans les manifests/artefacts Git. Les pièces jointes
GitHub héritent de la visibilité du dépôt et du workflow, pas d'une nouvelle
classification IAF. La taille, la rétention, l'accès externe, les runners et
la politique de révision doivent être qualifiés avant emploi en entreprise.

La CI ne signe pas les documents, ne contrôle pas une identité de reviewer, ne
pousse pas d'ADR approuvé ni de commentaire automatique dans la PR, n'exécute
pas les plateformes, ne mesure ni SLA ni équivalence migration, et ne recalcule
pas les références bibliographiques depuis Internet. L'approbation et le
rattachement aux révisions exactes nécessitent des protections de dépôt et une
politique d'architecture indépendantes. Toute exception doit être décidée par
un humain habilité, hors du job de contrôle.
