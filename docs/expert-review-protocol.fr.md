[English version](expert-review-protocol.md)

# IAF — Protocole de revue experte

Cette page a deux parties : l'évaluation des **règles contextuelles** par des architectes (depuis la v1.9)
et la **revue en aveugle du benchmark d'architecture** par des architectes externes (kit, procédure
d'analyse et règle de publication, depuis la v1.27). Aucune n'a encore été menée avec de vrais relecteurs.

# Partie 1 — Évaluation des règles contextuelles par architectes (v1.9)

## Deux mesures séparées

1. **Non-régression logicielle** : exemples synthétiques annotés à la main, sans intervention indépendante. IAF compare les états `APPLICABLE`, `NOT_APPLICABLE`, `UNDETERMINED`. Un accord mesure uniquement la stabilité de la logique par rapport aux attentes du jeu d'essai.
2. **Évaluation experte** : deux architectes distincts examinent individuellement l'applicabilité de chaque règle à chaque contexte, citent les contraintes et argumentent leurs réponses **avant** de voir le verdict du moteur. Le rapport rapproche ensuite les avis et les divergences. IAF ne peut ni authentifier les personnes ni prouver leur indépendance ; la procédure de gouvernance doit le faire.

## Créer le paquet à faire relire

```bash
python -m iaf evaluate-rule-corpus \
  --rulebook examples/contextual/synthetic-rulebook.json \
  --cases examples/contextual/synthetic-corpus.json \
  --output ../v19-corpus-review
```

Le rapport donne les **9 cas / 54 couples** du jeu fictif. `EXPERT-REVIEW-FORM.md` et `EXPERT-LABELS-TEMPLATE.json` servent de formulaire et de modèle de saisie. Le formulaire en lecture seule pour les personnes chargées de donner un avis ; son existence ne signifie pas qu'un expert a répondu.

Si des avis sont reçus, les enregistrer séparément dans un fichier `contextual-expert-labels/0.1`, lié par `corpus_sha256`, puis passer `--labels <fichier>`. Chacun inclut `case_id`, `rule_id`, `reviewer_id`, `reviewed_on`, `applicability` et une `rationale` non vide. Le rapport décrit les couples à moins de deux avis, les consensus déclarés et les désaccords non résolus. Il ne présente **aucun** résultat comme une approbation d'architecture.

## Méthode recommandée

- Garder les énoncés des cas neutres ; présenter aux évaluateurs le besoin, les contraintes et la documentation source, pas la sortie du moteur.
- Éviter qu'une même personne contrôle à la fois les cas, les attentes synthétiques et les avis experts.
- Collecter au moins deux avis par couple règle/cas, séparer le jugement d'**applicabilité** du jugement de **conformité**.
- Examiner les faux positifs (« règle appliquée hors contexte »), faux négatifs et états `UNDETERMINED` avant d'élargir le catalogue.
- Geler les versions du moteur, du corpus, des règles et des sources ; revoir les résultats si une condition de contexte change.
- Conserver les dossiers clients et les avis nominaux dans un espace autorisé, hors du dépôt public.

## Ce qui est démontré dans cette livraison

Les tests Python et les attentes du corpus synthétique passent. **Aucun avis indépendant réel n'est inclus** ; il serait incorrect de revendiquer une validation experte à ce stade.

# Partie 2 — Revue en aveugle du benchmark d'architecture

Objectif (lot 7 de remédiation, constat T-C11) : faire revoir à l'aveugle **au moins trois cas synthétiques
communs** de `examples/architecture_benchmark` par **au moins deux architectes externes**, puis publier
concordance, omissions et faux positifs. **Aucune affirmation sur la qualité d'analyse d'IAF n'est communiquée avant.**

## Construire et envoyer le kit

```bash
PYTHONPATH=. python tools/make_blind_review_kit.py \
  --manifest examples/architecture_benchmark/manifest.json \
  --output ../iaf-blind-review-kit.zip \
  --deadline "2026-12-15" --contact "Votre nom <vous@example.org>"   # facultatifs ; sinon des espaces réservés
```

Le ZIP est reproductible à l'octet près (mêmes entrées et paramètres, même SHA-256). Il contient
`START-HERE.md` et `START-HERE.fr.md` (temps par cas, quoi renvoyer, confidentialité, attribution,
échéance), `EXPERT-BRIEFS.json` (exigences, étapes, inconnues, question, alternatives aux libellés neutres
`option-a`/`option-b`, faits de périmètre et de conception), les six PPTX sources synthétiques, le référentiel
de règles fictif, `EXPERT-REVIEW-FORM.md` (et `.fr.md`), `returns/R1..R3/<cas>.record.json` (fiche
`expert-review-record/0.1` vierge, une par cas et par emplacement de relecteur) et `SHA256SUMS.txt`.

Il ne contient aucune attente du benchmark, aucun score, aucune évaluation, aucune appréciation de décision,
aucun identifiant d'option d'origine ni aucune sortie IAF : `tests/test_blind_review_kit.py` le décompresse
(y compris les parties des PPTX) et échoue sur toute valeur attendue, tout sélecteur, toute justification,
toute empreinte d'entrée hors source, toute empreinte de résultat IAF ou tout élément IAF.

Envoyez le même ZIP à chaque relecteur avec un emplacement distinct (`R1`, `R2`, `R3`). Gardez la
correspondance emplacement → personne hors du dépôt.

## Deux phases, pour que personne ne voie une sortie IAF avant de juger

| Phase | Le relecteur | Il renvoie |
|---|---|---|
| A — aveugle | revoit chaque cas sur pièces : verdict par option, option préférée, constats avec sévérité et preuve | le formulaire rempli (Markdown) et `returns/<emplacement>/<cas>.record.json` (JSON) |
| B — correspondance | une fois toutes les fiches A reçues et empreintées, reçoit une fiche de correspondance par cas listant les éléments IAF ; indique quels éléments correspondent à chaque constat et si chaque élément est pertinent | la fiche épinglée avec `matched_iaf_items` et `iaf_item_judgements` remplis ; rien d'autre ne doit changer |

La phase B ne commence **qu'une fois toutes les fiches A reçues** (ou l'échéance passée), pour qu'un relecteur
ayant vu une sortie IAF ne puisse pas influencer un autre qui ne l'a pas vue. Une fiche A arrivée plus tard
n'est comptée que si le relecteur confirme n'avoir vu aucune sortie IAF ; le dire dans le rapport.

## Après le retour des revues

Travaillez hors du dépôt ; les fiches portent des déclarations de relecteurs.

1. **Classer ce qui est reçu.** Un dossier par emplacement : `received/R1/<cas>.record.json`, ... Si un relecteur
   n'a envoyé que le formulaire Markdown, retranscrivez-le dans sa fiche vierge et faites-la-lui confirmer.
   Chaque `TO_FILL` et `YYYY-MM-DD` doit être remplacé.
2. **Accusé de réception, exécution IAF, matériel de phase B.**

   ```bash
   PYTHONPATH=. python tools/analyze_expert_reviews.py prepare \
     --manifest examples/architecture_benchmark/manifest.json \
     --submissions ../review/received --output ../review/work
   ```

   La commande refuse toute fiche qui référence des éléments IAF, est épinglée à un résultat IAF, contient
   encore un espace réservé ou nomme une option inconnue. Elle écrit `work/BLIND-RECEIPT.json` (SHA-256 de chaque
   fiche aveugle, version IAF, empreinte du résultat IAF par cas : envoyez à chaque relecteur ses empreintes en
   accusé de réception), `work/iaf/<cas>/result.json`, `work/OPTION-KEY.json` (libellé neutre → identifiant d'option
   d'origine ; ne jamais l'envoyer avant la clôture de la phase A) et, par relecteur, `work/phase-b/<emplacement>/<cas>.record.json`
   (épinglée) et `<cas>.MATCHING-SHEET.md`.
3. **N'envoyez à chaque relecteur que `work/phase-b/<emplacement>/`.** Il remplit `matched_iaf_items` par constat et
   une entrée `iaf_item_judgements` par élément IAF (`relevant` true/false, court commentaire).
4. **Analyser.**

   ```bash
   PYTHONPATH=. python tools/analyze_expert_reviews.py analyze \
     --manifest examples/architecture_benchmark/manifest.json \
     --workdir ../review/work --completed ../review/completed --output ../review/report
   ```

   La commande revérifie l'accusé de réception (fiche aveugle modifiée ensuite → `EXPERT_TAMPERED`), réexécute IAF et
   refuse un résultat différent (`EXPERT_STALE` : analyser avec la version IAF indiquée dans l'accusé), refuse une fiche
   de phase B dont les constats, verdicts ou déclarations ont changé (`EXPERT_TAMPERED`), puis écrit
   `CAMPAIGN-METRICS.json`, `CAMPAIGN-METRICS.md` et `EXPERT-METRICS-<cas>.md`.
5. **Remplir** [`verification/expert-review/REPORT-TEMPLATE.md`](../verification/expert-review/REPORT-TEMPLATE.md)
   à partir de `CAMPAIGN-METRICS.md`.

Les mêmes résultats IAF et métriques par cas s'obtiennent avec la CLI publique (ce que font `prepare` et `analyze` ;
la suite de tests vérifie que les empreintes de résultat sont identiques) :

```bash
B=examples/architecture_benchmark; C=$B/cases/sap-synchronous-order
python -m iaf evaluate-decision --source $C/source.pptx --assessment $C/assessment.json --file $C/decision.json \
  --org-pack $B/organization-pack.json --org-context $C/organization-context.json --org-source-root $B \
  --style erp-sync-api --output ../review/cli/sap-synchronous-order
python -m iaf expert-metrics --result ../review/cli/sap-synchronous-order/result.json \
  --record ../review/completed/R1/sap-synchronous-order.record.json \
  --record ../review/completed/R2/sap-synchronous-order.record.json --output ../review/metrics/sap-synchronous-order
```

| Cas | `--style` |
|---|---|
| `sap-synchronous-order` | `erp-sync-api` |
| `event-fanout` | `event-fanout` |
| `esb-to-ipaas` | `esb-ipaas-migration` |
| `transco-governance` | `reference-data-transco` |
| `agentic-erp-write` | `agentic-tooling` |
| `edi-cross-boundary` | `b2b-file-edi` |

## Ce qui est mesuré

Tous les comptes viennent de jugements humains saisis en phase B ; le logiciel compte, il ne note pas.
Seules les fiches déclarées aveugles **et** indépendantes entrent dans les chiffres.

| Mesure | Définition |
|---|---|
| Concordance — rappel | constats du relecteur rapprochés d'au moins un élément IAF / constats du relecteur |
| Concordance — précision | éléments IAF jugés pertinents / éléments IAF jugés |
| Omission | un constat du relecteur qu'aucun élément IAF ne rejoint (listé avec sa sévérité) |
| Faux positif | un élément IAF jugé non pertinent par un relecteur (signalé quand tous les relecteurs du cas sont d'accord) |
| Pertinent non soulevé | éléments IAF jugés pertinents qui ne rejoignent aucun constat du relecteur |
| Accord entre relecteurs | pourcentage d'accord et kappa de Cohen entre deux relecteurs, sur la pertinence des éléments IAF jugés par les deux et sur leurs verdicts d'options (cumulés sur les cas) ; même option préférée par cas. Le kappa vaut `None` quand il est indéfini (aucune paire, ou un seul libellé utilisé par les deux) |

IAF ne donne pas de verdict par option (`architectural_validity` reste `NOT_DECIDED`) : l'accord de verdicts est
donc entre relecteurs seulement. Chaque contrôle de référence non traité figure une seule fois parmi les éléments
IAF, sous la forme `reference:<identifiant>` (avant la v1.28.1, il figurait aussi comme point ouvert).

## Règle de publication

`CAMPAIGN-METRICS` porte `publication_gate` : `PUBLISHABLE` seulement quand **au moins deux relecteurs distincts,
chacun déclaré aveugle et indépendant, ont revu les trois mêmes cas ou plus** ; sinon `NOT_PUBLISHABLE`. D'ici là,
ne publiez rien qui se lise comme une mesure de la qualité d'analyse d'IAF (aucun rappel, aucune précision, aucun
« concorde avec les experts » dans le README, des diapositives, des billets ou des notes de version). Même publiable,
indiquez la taille de l'échantillon, le caractère synthétique des cas, leur auteur, l'attribution choisie par chaque
relecteur (`ANONYMOUS` → emplacement seulement), chaque omission, chaque faux positif et les désaccords entre relecteurs.
