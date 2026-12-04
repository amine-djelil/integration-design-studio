# IAF 1.7 — Revue de preuves d'un General Design PowerPoint

[English version](architecture-evidence-review.md) · [Index de la documentation (anglais)](README.md)


## Portée

Cette capacité répond à une limite constatée sur le dossier de revue O2C/EDI :
une présence d'information dans un document n'est pas une preuve de qualité d'architecture.
IAF distingue maintenant **le support source**, **l'affirmation contextualisée**,
**les questions de contrôle** et **la décision de l'architecte**.

Elle n'analyse pas spontanément la sémantique des documents. Les faits et leur périmètre
sont structurés par l'auteur de la revue, dans un contrat JSON fermé. Un texte présent
sur une diapositive ne suffit pas à démontrer l'exactitude de l'affirmation associée.
Les visuels, tableaux où la relation entre libellé et réponse dépend de la disposition,
et captures d'écran ne sont pas déclarés vérifiés automatiquement.

## Commandes reproductibles

Sur un General Design confidentiel, **ne pas envoyer les documents ni les sorties
sur GitHub sans autorisation**. Depuis le dossier de IAF Studio v1.7 :

```bash
# Index de texte local pour rédiger les assertions et relever les citations exactes
python -m iaf evidence-index --source /chemin/GeneralDesign.pptx \
  --classification restricted --output /chemin/prive/index.json

# Évaluation de l'empreinte, des citations, des incohérences et des preuves requises
python -m iaf evidence-review --source /chemin/GeneralDesign.pptx \
  --file /chemin/prive/assessment.json --output /chemin/prive/review-v1
```

Ou sur l'exemple intégralement synthétique inclus dans les sources :

```bash
python -m iaf evidence-review --source examples/evidence/synthetic-orders.pptx \
  --file examples/evidence/synthetic-assessment.json --output ../resultat-synthetique
```

La sortie contient `result.json`, `REVIEW.md`, `ADR-DRAFT.md`. **Aucun PowerPoint
original n'est copié** dans la sortie. Le code de retour vaut 0 pour un traitement
technique réussi, même si la revue est `REVISION_REQUIRED` ; utiliser `status`
du JSON pour connaître l'état documentaire. Aucune issue technique n'enregistre
une approbation.

## Contrat d'entrée et interprétation

Le schéma formel est `iaf/schemas/architecture-assessment.schema.json`.

- `source_sha256` : empreinte SHA-256 du PPTX. La source modifiée est refusée.
- `claims` : chaque affirmation a un objet métier (`subject`), une propriété
  (`attribute`), un périmètre exact (`phase`, `flow`, `boundary`, `country`),
  une valeur déclarée et une ou plusieurs citations (`slide`, `quote`).
- `evidence.kind = text` : IAF vérifie seulement que la citation est présente
  dans le texte des formes PowerPoint de la diapositive indiquée.
- `evidence.kind = visual` : IAF conserve la référence de slide, mais classe la
  preuve `VISUAL_REVIEW_REQUIRED` ; aucune équivalence OCR n'est sous-entendue.
- `controls` : définissent la question, le propriétaire, la priorité, les faits
  requis et les références documentaires. Toute référence comporte ses auteurs,
  un repère, une version, une date de consultation ou `null` si non revue,
  l'interprétation IAF et les limites de réutilisation. Une source conceptuelle
  externe n'est **pas** une politique d'entreprise applicable de plein droit.
- `reconciliations` : rapprochent explicitement des assertions de plusieurs
  slides, même de périmètres différents. Le moteur ne suppose pas leur identité.

`QUOTE_PRESENT` atteste la présence textuelle, pas le lien logique entre la
citation et la valeur de l'assertion. `SAME_SCOPE_CLAIM_DIVERGENCE` détecte
deux **déclarations structurées** de valeurs différentes pour une même clé de
périmètre, pas une contradiction métier définitivement établie.
`SCOPE_RECONCILIATION_REQUIRED` évite de qualifier faussement de contradictoires
deux transports portant sur des segments distincts.

Depuis la 1.19.1, chaque affirmation porte aussi `value_check` : `VALUE_IN_QUOTE`
(la valeur déclarée, normalisée, est une sous-chaîne de la citation),
`VALUE_NOT_IN_QUOTE` ou `NOT_CHECKED` (pas de citation textuelle). Le résultat
regroupe sous `quality_signals` les identifiants concernés et les
`near_duplicate_keys` (clés de fait qui ne diffèrent que par la casse, `_`/`-`
ou les espaces, et qui échappent donc à la détection de divergence sur clé
exacte). Une valeur absente de sa citation n'est pas fausse pour autant
(reformulation, unité, visuel) ; elle doit être confrontée à la slide.

Depuis la 1.21 (T-C03), `VALUE_NOT_IN_QUOTE` **bloque** un fait exigé par un
contrôle : le fait passe au statut `VALUE_NOT_IN_QUOTE` et le contrôle à
`VALUE_CONFIRMATION_REQUIRED`, ce qui rend la revue `REVISION_REQUIRED` pour un
contrôle P0 ou P1. Le relecteur lève le blocage en ajoutant à l'affirmation
`value_confirmation: {"by": "<relecteur nommé>", "rationale": "<pourquoi la
valeur est bien portée par la slide>"}`. La confirmation est une déclaration,
non authentifiée ; elle est listée sous `quality_signals.value_confirmed_by_reviewer`
et dans la section « Valeur absente de la citation » du rapport. Sur une
affirmation qu'aucun contrôle n'exige, et pour les quasi-doublons, le signal
reste informatif (`assurance: VALUE_NOT_IN_QUOTE_BLOCKS_REQUIRED_FACTS_UNLESS_CONFIRMED;
NEAR_DUPLICATES_SIGNAL_ONLY`, section « Signaux pour le relecteur »).

Un contrôle aboutit à :

- `EVIDENCE_PRESENT_REVIEW_REQUIRED` : les déclarations attendues sont sourcées,
  mais l'architecte doit encore évaluer si le mécanisme répond au besoin.
- `EVIDENCE_GAP` : au moins un fait attendu n'est pas documenté dans la revue.
- `SOURCE_UNVERIFIED` : citation introuvable ou dépendant d'une lecture visuelle.
- `CONFLICTING_DECLARATIONS` : valeurs incompatibles déclarées sur la même clé.
- `VALUE_CONFIRMATION_REQUIRED` : un fait exigé est cité, mais la citation ne
  contient pas la valeur déclarée et aucun relecteur ne l'a confirmée (1.21).

Le résultat `REVISION_REQUIRED` signifie qu'il reste des écarts prioritaires de
**qualité documentaire** ; il ne rejette pas automatiquement la topologie.

## Critères de qualification de cette tranche

1. Import local du PPTX, lecture de texte, empreinte vérifiée et citation par slide.
2. Échec explicite si document modifié, JSON non conforme ou sortie déjà existante.
3. Contradiction sur périmètre identique ≠ différence entre segments d'intégration.
4. Preuve absente ≠ architecture invalide ; citation présente ≠ contrôle conforme.
5. Aucune politique implicite, référence URL explicite, propriétaire de chaque question.
6. Aucune décision d'architecte inférée ou sauvegardée par la revue automatique.

Tests : `python -m unittest tests.test_architecture_assessment -v` ; le cas
synthétique inclut des variations négatives et des confrontations entre slides.

## Étapes suivantes

1. Extraction structurée de **tables** avec association ligne/colonne et provenance
   fine ; récupération contrôlée de textes dans les schémas incorporés.
2. Suggestions de faits et de périmètres par modèle IA **optionnel**, chacune
   assortie d'une citation et d'une validation humaine avant contrôle.
3. Catalogue de règles d'architecture versionnées avec applicabilité par contexte,
   autorité et source, sans supposer les policies d'une entreprise.
4. Lien entre la revue de preuves et `design`, le moteur d'alternatives, les ADR
   et les décisions réévaluables lors d'une modification de documents.
5. Corpus d'évaluation expert : dossiers anonymisés indépendants, jugement de
   plusieurs architectes, mesure des détections utiles, omissions et faux positifs.

Les données sensibles ne font pas partie des fixtures publiques. L'exemple
`synthetic-orders.pptx` est fictif et ne contient aucun texte du cas d'entreprise.
