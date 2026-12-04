[English version](design-workflow.md)

# Concevoir à partir d’un besoin indépendant de la technologie

Ce document décrit l’étape 0.2.0. Depuis 0.3.0, les contrôles détaillés sont reliés
au workflow de revue et les décisions peuvent viser le design exact. Les sections
ci-dessous disant que ce lien reste à faire sont historiques ; le mode d’emploi
courant et les limites sont dans unified-design-review.md.

Cette version 0.2.0 ajoute un parcours expérimental de proposition de design.
L’entrée principale est le besoin, pas une configuration d’ESB existant. Une migration
peut enrichir le dossier par un adaptateur, sans imposer ses concepts au modèle.
Aucun outillage interne ni aucune règle d’une organisation ne sont modifiés ou copiés.

## Essai en une commande

Depuis la racine extraite, Python 3.10 ou supérieur, sans installation ni clé API :

```bash
python -m iaf design-demo --output ../essai-design
```

Le dossier de sortie doit être nouveau. La commande crée trois variantes du même
besoin synthétique : une vue Workato illustrative, une vue Boomi illustrative et
une vue enrichie d’observations synthétiques. Lire RESULTATS.md et summary.json,
puis le DESIGN.md de chaque variante. Les JSON permettent de comparer les données
exactes. L’essai comporte onze invariants vérifiés et un export/réimport du dossier.

Les noms Workato et Boomi identifient des vues de conception. Les libellés de
réalisation ne sont pas des spécifications fournisseur, les capacités restent
inconnues et aucune recette ou processus importable n’est produit. Aucun accès
tenant ni appel LLM. Une conservation d’intention est démontrée sur cet exemple,
pas une compatibilité d’exécution, ni un gain de productivité mesuré.

## Produire son premier design

Copier examples/design/need.json et remplacer ses données. Le besoin décrit :

- objectif, exigences et critères d’acceptation ;
- systèmes participants et rôles ;
- références versionnées aux contrats, avec empreinte ;
- étapes intentionnelles et ordre partiel, sans recette ni half-flow ;
- contraintes et questions ouvertes, avec responsable.

Le contrat d’exemple order-contract.json est pédagogique, pas un contrat SAP.
Son empreinte est calculée sur le JSON canonique UTF-8, sans espaces, clés triées,
pas sur le fichier indenté. En général l’outil conserve l’empreinte déclarée d’un
contrat externe ; il ne télécharge pas son contenu pour en établir la validité.

```bash
python -m iaf design --need examples/design/need.json --profile examples/design/workato.json --classification synthetic --output ../mon-design
python -m iaf design-verify --file ../mon-design/design.json
```

La commande design retourne 2 pour une proposition Partial et 3 si un contrôle
bloque. Cela ne signifie pas un échec d’écriture. design-verify retourne 0 si le
recalcul depuis les entrées figées est identique ; il ne valide pas le métier.
La classification par défaut est internal. N’utiliser synthetic que pour des
données réellement synthétiques. Le bundle contient les sources en clair.

## Ajouter un existant par un adaptateur facultatif

Le cœur attend uniquement le format neutre source-evidence/0.1. Un autre outil
peut produire ce contrat directement, quelle que soit sa technologie.

Le premier adaptateur (migration-plan) lit un export target-design.json produit par un outil de
migration d’ESB existant. Il ne lit pas directement les dépôts de l’ESB, ne relance aucune migration et n’accepte que
la forme d’export 1.0 prise en charge. Ce pont a également été essayé localement
sur un plan de build synthétique issu d’un tel outil ; les deux opérations ont été
retenues. Cela ne qualifie pas tous les exports ou tous les comportements de l’ESB existant.

```bash
python -m iaf source-import --adapter migration-plan --file examples/design/migration-plan.synthetic.json --output ../observations.json
python -m iaf design --need examples/design/need.json --observations ../observations.json --profile examples/design/workato.json --classification synthetic --output ../design-migration
```

L’adaptateur conserve l’export complet, son empreinte et les opérations observées.
Le besoin reste obligatoire : l’outil n’invente pas l’objectif métier à partir du
code. Une question de réconciliation est ajoutée. Aucun oracle n’a établi
l’équivalence. La fixture publiée est rédigée à la main et explicitement synthétique.

## Séparation des responsabilités

| Élément | Emplacement | Dépendance |
|---|---|---|
| Besoin et contrat commun | design_contracts.py | Aucun fournisseur ou organisation |
| Proposition et contrôles | design.py | Modèle commun et stockage existant |
| Adaptateur d’export de plan de migration | design_adapters.py | Format d’export migration-plan précis |
| Réalisation candidate | Profil JSON explicite | Cible choisie |
| Politique d’organisation | organization_rules du profil | Organisation explicitement sélectionnée |

Les contraintes métier du besoin ne sont pas des règles d’organisation implicites.
Les policies du profil sont conservées, mais pas évaluées automatiquement sans
évaluateur approprié. Elles restent NOT_EVALUATED. Les profils fournis n’en ont
aucune. Les dépendances supportent les graphes sans cycle ; les boucles doivent
être qualifiées et ne sont pas aplaties silencieusement.

## Décisions et intégrité

Chaque proposition conserve le besoin inchangé, le profil et les observations.
Le decision_basis_sha256 couvre ces entrées et l’empreinte de l’exécuteur. Une
nouvelle cible crée une nouvelle base de revue, sans hériter d’une approbation.
Les états, inconnues et résultats restent distincts. Aucun état supported déclaré
par un profil ne produit une preuve d’exécution.

Le workspace contient les objets canoniques 1.0 et les snapshots structurés
épinglés. design-verify vérifie l’intégrité transitive, la filiation au dossier,
la proposition archivée et le résultat recalculé. Un changement d’exécuteur peut
invalider le rejeu : conserver la version du projet utilisée.

Il n’existe pas encore de commande d’approbation du design expérimental ni de
conversion de ses constats vers AnalysisResult et ArbitrationRequest. L’ancien
workflow de revue est conservé pour ses objets 1.0 ; il n’approuve pas les bindings
proposés ici. Le prochain incrément doit relier ces constats détaillés à ce workflow,
puis qualifier de vrais profils technologiques sur leurs preuves.
