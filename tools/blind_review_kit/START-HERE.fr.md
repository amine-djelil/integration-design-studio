# Revue d'architecture indépendante — à lire en premier

[English version: START-HERE.md — la version anglaise fait foi]

Merci de votre participation. Ce dossier demande **votre propre jugement** d'architecte
d'intégration sur $cases cas de conception courts. Tout ce qu'il contient est **synthétique**.

## En une minute

| | |
|---|---|
| Quoi | $cases décisions de conception d'intégration fictives (deux options chacune) et un référentiel de règles fictif |
| Votre temps | environ $minutes_per_case minutes par cas, environ $total_hours heures pour les $cases ; plus environ 10 minutes par cas ensuite (étape B) |
| Minimum | si vous manquez de temps, traitez d'abord ces $min_cases cas, dans cet ordre : $min_case_list |
| Échéance | $deadline |
| Retour à | $contact |
| Votre emplacement de relecteur | indiqué dans votre invitation : $slot_list |

## Règles qui garantissent une revue à l'aveugle

1. **Ne consultez ni ne demandez aucune sortie IAF sur ces cas avant d'avoir envoyé votre revue.**
   IAF est l'outil mesuré. Ses résultats, les réponses attendues et les scores sont volontairement absents.
2. **Travaillez seul.** Ne discutez pas des cas avec les autres relecteurs avant que tous aient rendu leur revue.
3. **Jugez uniquement sur pièces.** S'il manque une information, dites-le (statut `UNKNOWN`, section 4
   du formulaire) plutôt que de supposer. Une information manquante est aussi un constat.
4. Après votre envoi (étape A), vous recevrez une **fiche de correspondance** par cas avec les éléments IAF
   (étape B). Vous indiquerez seulement quels éléments IAF correspondent à vos constats et lesquels sont du bruit.
   Vos réponses de l'étape A restent figées.

## Contenu du dossier

| Fichier | Usage |
|---|---|
| `START-HERE.md`, `START-HERE.fr.md` | cette page |
| `EXPERT-BRIEFS.json` | par cas : exigences, étapes, inconnues, question de décision, options, faits de périmètre et faits de conception par option |
| `cases/<cas>/source.pptx` | les diapositives sources synthétiques (faits de conception déclarés ; elles peuvent contenir des erreurs volontaires) |
| `organization-pack.json`, `sources/fictional-policy-register.md` | les règles fictives de l'organisation (condition de périmètre, attendu, sévérité, cycle de vie) |
| `EXPERT-REVIEW-FORM.md` (`.fr.md`) | le formulaire à remplir, une section par cas |
| `returns/<emplacement>/<cas>.record.json` | la fiche machine à remplir, une par cas pour votre emplacement |
| `SHA256SUMS.txt` | empreintes de tous les fichiers |

Les cas :

$case_table

Les libellés d'options (`option-a`, `option-b`) sont neutres. Leur ordre est fixé par une empreinte et ne signifie rien.

## Comment revoir un cas

1. Dans `EXPERT-BRIEFS.json`, trouvez le cas. Lisez `brief` (exigences, étapes, inconnues), `question`,
   `alternatives` et `organization_context` (faits de périmètre et faits de conception par option).
2. Ouvrez `cases/<cas>/source.pptx` (deux diapositives).
3. Vérifiez les règles fictives de `organization-pack.json` : lesquelles s'appliquent à ce cas, vu ses faits
   de périmètre ? Chaque option les respecte-t-elle ? Attention au cycle de vie (une règle proposée n'est pas en vigueur).
4. Remplissez la section du cas : un verdict par option (`ACCEPT`, `REVISION`, `REJECT` ou `UNKNOWN`),
   votre option préférée (ou aucune) et les constats que vous feriez en revue de conception réelle, chacun avec sa preuve.

## Ce qu'il faut renvoyer

Pour chaque cas revu, dans un seul e-mail ou un seul ZIP :

1. **Le formulaire** `EXPERT-REVIEW-FORM.md` (ou `.fr.md`) rempli (un fichier pour tous les cas ; renommez-le `REVIEW-<emplacement>.md`).
2. **La fiche** `returns/<emplacement>/<cas>.record.json` remplie. Guide des champs :

| Champ | Contenu |
|---|---|
| `reviewer_role` | votre rôle et vos années d'expérience en architecture d'intégration |
| `organization` | votre organisation, ou `anonymous` |
| `attribution` | `ANONYMOUS` (par défaut) ou `NAMED` ; ajoutez `"display_name": "..."` seulement si `NAMED` |
| `reviewed_on` | la date de fin, `AAAA-MM-JJ` |
| `independence_declared` | `true` seulement si tout est vrai : vous n'avez écrit ni ces cas, ni leurs réponses attendues, ni IAF ; vous n'avez vu aucune sortie IAF sur ces cas ; personne ne vous a soufflé les réponses |
| `reviewed_before_iaf_outputs` | laisser `true` |
| `review_minutes` | minutes passées sur ce cas |
| `option_verdicts` | une entrée par option : `status` et une `rationale` d'une ligne |
| `preferred_option` | `option-a`, `option-b` ou `none` |
| `findings` | une entrée par constat : `id` (`f1`, `f2`...), `option_id` (`option-a`, `option-b` ou `both`), `severity` (`blocking`, `major`, `minor`), `statement`, `evidence` (ligne de diapositive, id de règle ou champ du brief) |
| `result_sha256`, `matched_iaf_items`, `iaf_item_judgements` | ne pas modifier ; ils servent à l'étape B |

Chaque `TO_FILL` et `YYYY-MM-DD` doit être remplacé ; une fiche qui en contient encore vous est renvoyée.
Les valeurs de champs (`ACCEPT`, `blocking`...) restent en anglais. Si vous préférez ne pas éditer de JSON,
envoyez seulement le formulaire Markdown : le mainteneur le retranscrit et vous envoie le JSON à confirmer avant tout comptage.

## Confidentialité, consentement et attribution

- **Tout est synthétique.** Aucune entreprise, aucun système, aucune personne, aucun contrat ni aucune règle réels.
  Les règles sont fictives et n'ont aucune autorité. Vous pouvez conserver et partager ce dossier.
- **Usage de vos réponses.** Elles servent à mesurer où IAF rejoint des architectes indépendants, ce qu'il
  manque (omissions) et ce qu'il signale que les architectes jugent non pertinent (faux positifs).
- **Attribution.** Les résultats sont publiés par emplacement (`R1`, `R2`...) et en agrégé. Vous n'êtes nommé
  que si vous mettez `attribution` à `NAMED`. Vous pouvez retirer votre revue à tout moment avant publication.
- **Aucune affirmation avant les preuves.** Aucune affirmation sur la qualité d'analyse d'IAF n'est publiée
  avant d'avoir reçu au moins deux revues indépendantes sur au moins trois cas communs.

## Questions

Écrivez à $contact. Si un cas est ambigu, répondez sur pièces et notez l'ambiguïté en section 4 du
formulaire ; si vous êtes bloqué, demandez. Toute précision est envoyée à tous les relecteurs, pour que chacun travaille sur le même matériau.

Référence du dossier (SHA-256 du manifeste) : `$manifest_sha`
