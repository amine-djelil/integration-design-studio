# Assistance LLM optionnelle — IAF Studio v1.13

[English version](llm-assisted-review.md) · [Index de la documentation (anglais)](README.md)


## Ce qui est implémenté

IAF continue de fonctionner entièrement sans modèle. Les moteurs de contrats, d'applicabilité, de cohérence documentaire, de scénarios, de dépendances et les brouillons HLD/DD restent déterministes.

La nouvelle **revue consultative LLM** se greffe après `evaluate-decision` et **ne change jamais** la matrice, le candidat, le verdict, un HLD/DD ou un ADR existants. Elle peut repérer une lacune, un risque ou une piste d'amélioration **pour une alternative et un critère identifiés**. Elle propose une question d'architecte et un moyen de vérification. Cette sortie ne devient pas une règle d'entreprise ni une décision humaine.

1. `llm-prepare` : extrait du résultat une **demande bornée** (critères, évaluations déclarées, références de contrôles/preuves, risques) et génère un prompt versionné. Le document d'origine, les diapositives et les secrets ne sont **pas** directement inclus. La demande peut néanmoins contenir des descriptions internes : examiner le fichier avant tout partage.
2. `llm-import` : accepte la réponse JSON rédigée dans un chat ou outil externe. IAF vérifie le SHA de la demande, la fraîcheur du résultat source, les champs autorisés et **les couples option/critère/identifiants de preuves**. Le rapport `ADVISORY.md` reste marqué `NOT_DECIDED`.
3. `llm-call` : appel explicite aux API OpenAI (Responses) ou Anthropic (Messages), avec clé issue de l'environnement. **Aucune invocation implicite. Les appels externes ne sont acceptés que pour la classification `synthetic` dans cette version**, avec `--allow-external`. Pas de clefs dans les arguments ou les artefacts. Pas de tool use ni de boucle agentique.

## Démarrage hors ligne

```sh
python -m iaf evaluate-decision \
  --source examples/evidence/synthetic-orders.pptx \
  --assessment examples/evidence/synthetic-assessment.json \
  --file examples/decision/synthetic-order-decision.json \
  --output /tmp/iaf-decision

python -m iaf llm-prepare --result /tmp/iaf-decision/result.json \
  --output /tmp/iaf-llm-request
```

Le fichier `/tmp/iaf-llm-request/PROMPT.txt` peut être soumis manuellement à un modèle autorisé. Compléter `RESPONSE-TEMPLATE.json` selon sa réponse, avec les champs stricts par finding : `id`, `option_id`, `criterion_id`, `kind`, `observation`, `claim_ids`, `control_ids`, `assumptions`, `review_question`, `proposed_verification`. Types de constats : `EVIDENCE_GAP`, `ARCHITECTURE_RISK`, `POTENTIAL_ALTERNATIVE_IMPROVEMENT`.

```sh
python -m iaf llm-import \
  --result /tmp/iaf-decision/result.json \
  --request /tmp/iaf-llm-request/REQUEST.json \
  --response /tmp/your-llm-answer.json \
  --output /tmp/iaf-llm-advisory
```

## Appel direct — données fictives uniquement

```sh
# Variante OpenAI : nécessite une clé API distincte du compte ChatGPT
export OPENAI_API_KEY='...'  # éviter les commandes historisées si possible
python -m iaf llm-call --provider openai --model "MODEL_ID" \
  --result /tmp/iaf-decision/result.json \
  --request /tmp/iaf-llm-request/REQUEST.json \
  --allow-external --output /tmp/iaf-llm-api

# Variante Anthropic : ANTHROPIC_API_KEY dans l'environnement
python -m iaf llm-call --provider anthropic --model "MODEL_ID" \
  --result /tmp/iaf-decision/result.json \
  --request /tmp/iaf-llm-request/REQUEST.json \
  --allow-external --output /tmp/iaf-llm-claude
```

Les deux fournisseurs demandent des accès API explicites. Le programme n'utilise pas l'abonnement web ChatGPT ou Claude ; il n'a pas de clé ni de compte intégrés. Les appels réels ne sont **pas validés dans la CI** : les tests HTTP utilisent un transport simulé, sur données fictives. La CI ne fait que `llm-prepare` hors ligne et les tests logiciels de frontière.

## Sécurité et limites

- **Classification** : `internal` et `restricted` ne quittent pas IAF vers les API externes. L'import manuel est possible mais sa diffusion hors de l'organisation doit relever d'une politique explicitement autorisée.
- **Provenance** : l'import valide la référence des IDs à la matrice d'origine. Une référence exacte n'implique **pas** que l'interprétation du LLM soit juste ou qu'elle décrive une situation technique effective.
- **Replay** : le SHA des entrées et de la réponse conserve la traçabilité. Le rejeu de l'analyse déterministe ne demande jamais de régénération LLM ; une nouvelle sortie doit être importée comme nouvelle contribution.
- **Assurance** : pas de score de confiance artificiel, d'auto-approval, d'invention de textes de politique, de publication Git de contenus internes, d'exécution de processus ou de modification automatique du HLD.
- **Portée** : il s'agit d'un premier assistant de **revue d'alternatives existantes**. La génération de nouvelles alternatives et les recommandations autonomes restent à concevoir et à qualifier par des architectes ; la lecture des schémas et des images est une voie de proposition de l'`extract` de `llm-assist` (voir *Lecture des visuels par le LLM* ci-dessous), jamais un fait vérifié.
- **Exfiltration** : le filtrage par classification est un garde-fou mais ne prouve pas qu'un document mal classé ne contient pas de données sensibles. L'utilisateur doit relire le prompt de données fictives avant l'appel. Les coûts et les usages de données suivent les contrats de l'API choisie.

## Adaptateurs de fournisseurs, budget de sortie et troncature (v1.27)

`llm-call` (`iaf/llm_review.py`) et `llm-assist call` (`iaf/llm_assist.py`) partagent une seule couche de transport :

- **Un adaptateur par format de fournisseur**, dans un petit registre (`ADAPTERS`, `register_adapter`) : `openai` (Responses API), `anthropic` (Messages API) et `private` (chat completions compatible OpenAI sur `IAF_LLM_ENDPOINT`). Un adaptateur ne fait que construire la requête (`build_request`), lire le texte (`parse_text`) et donner la raison d'arrêt (`stop_reason`). Ajouter un fournisseur revient à ajouter une classe d'adaptateur ; les appelants ne changent pas. Les adaptateurs publics doivent déclarer un endpoint `https://` fixe.
- **Les garde-fous restent hors des adaptateurs** et s'appliquent à tous les fournisseurs : `--allow-external` explicite (fournisseurs publics) ou `--allow-private` (endpoint privé), classification `synthetic` uniquement pour les fournisseurs publics, identifiants lus dans l'environnement seulement, endpoints fixes, pas de redirection, timeouts bornés, limites de taille requête/réponse et revalidation complète de la réponse contre la requête épinglée. Les tests injectent une fonction `send` ; aucun test n'accède au réseau.
- **Budget de sortie dérivé de la borne de réponse**, et non un nombre fixe : `llm-call` demande `256 + MAX_FINDINGS × 350` tokens (10 756 pour 30 findings ; auparavant 1 800, trop peu pour 30 findings) ; `llm-assist` utilise un budget par opération (`extract`/`challenge` : 60 éléments, `alternatives` : 6). La valeur est plafonnée à 16 384 tokens, en dessous de ce que la borne de réponse de 96 Kio peut contenir. Pour un modèle au plafond plus bas, passez `--max-output-tokens N` (256–16 384) à `llm-call` ou `llm-assist-call`, ou `max_output_tokens` depuis Python ; une valeur hors bornes est refusée (`LLM_LIMIT`) avant tout appel. `CALL-PROVENANCE.json` consigne le budget envoyé (`max_output_tokens`) et s'il a été `requested` (demandé) ou `derived` (dérivé) (`max_output_tokens_source`). `--timeout` accepte des secondes décimales sur les deux commandes.
- **Un drapeau de consentement par type de fournisseur** (`llm-assist-call`) : `--allow-external` va avec `openai`/`anthropic`, `--allow-private` avec `private`. L'autre drapeau est refusé (`ASSIST_INPUT`, code 4) au lieu d'être ignoré en silence.
- **Troncature explicite** : la raison d'arrêt est contrôlée **avant** toute lecture du texte. OpenAI `status: incomplete` avec `incomplete_details.reason: max_output_tokens`, Anthropic `stop_reason: max_tokens` et privé `finish_reason: length` échouent avec **`LLM_TRUNCATED`** ; le JSON tronqué n'est jamais analysé (il apparaissait auparavant comme un `INVALID_JSON` trompeur). Toute autre raison d'arrêt non finale (filtre de contenu, refus, …) échoue avec `LLM_REMOTE_INCOMPLETE`, la raison du fournisseur étant assainie dans le message.

## Lecture des visuels par le LLM (v1.29, `llm-assist-prepare --op extract --visuals`)

L'ingestion déterministe ne lit que le texte des formes et signale images, graphiques, SmartArt, groupes et objets incorporés comme **non lus**. Conformément à la décision du chantier 2 (*le LLM lit et propose, l'humain valide, le moteur déterministe vérifie*), la lecture de ces visuels revient à l'opération LLM `extract`, pour les deux formats gérés (PPTX et DOCX). IAF lui-même ne fait jamais d'OCR ni d'interprétation d'image.

```sh
python -m iaf llm-assist-prepare --op extract --source gd.pptx --classification synthetic \
  --visuals rendered --output ./assist-visual        # REQUEST.json + PROMPT.txt + VISUALS/*.png, aucun appel réseau
python -m iaf llm-assist-call --request ./assist-visual/REQUEST.json --provider anthropic --model <modèle> \
  --allow-external --output ./assist-visual-call     # envoie le prompt ET les images épinglées
```

- **`--visuals none|embedded|rendered`** (défaut `none` : requête, prompt et fichiers identiques octet pour octet à la v1.28). `embedded` collecte les images stockées dans le paquet (`ppt/media`, `word/media`) référencées depuis une diapositive ou le corps du DOCX, avec leur emplacement (numéro de diapositive ; pour un DOCX, le numéro de section délimitée par les titres, celui de l'index de texte), texte de remplacement, taille et dimensions en pixels. `rendered` ajoute un rendu PNG, par un LibreOffice local (`soffice`), de chaque diapositive portant images, graphiques, SmartArt, objets incorporés, groupes ou connecteurs, et de chaque page DOCX portant images ou dessins vectoriels (emplacement `page`). Le rendu s'exécute en sous-processus avec timeout, dans un répertoire temporaire avec un profil jetable, sur une copie assainie dont les relations externes sont retirées ; LibreOffice est un outil facultatif de la machine, pas une dépendance. Sans `soffice`, seules les images incorporées sont collectées et `visuals.render.status` vaut `SOFFICE_NOT_AVAILABLE`.
- **Formats et limites** (refus, jamais de rééchantillonnage) : PNG, JPEG et GIF sont envoyables, détectés d'après les octets ; EMF, WMF, SVG, TIFF, BMP et autres sont listés sous `visuals.not_sent` avec `FORMAT_NOT_SENDABLE` (une diapositive ou page rendue les montre). Au plus 40 images, 4 Mio chacune, 24 Mio au total ; au-delà `IMAGE_LIMIT`, `IMAGE_TOO_LARGE` ou `TOTAL_LIMIT`. Les images liées en externe ne sont jamais récupérées (`EXTERNAL_LINK_NOT_FETCHED`).
- **Requête** : `visuals` liste chaque image par `id` (`img-001`, `slide-010`, `page-003`), emplacement(s), `sha256`, type, octets et texte de remplacement, ainsi que ce qui n'a pas été envoyé et pourquoi ; `prompt_version` devient `architecture-llm-assist-visual/1`. Les octets sont écrits dans `VISUALS/` à côté de `REQUEST.json` ; `llm-assist-call` les relit et refuse tout fichier dont le SHA-256, la taille ou le type diffère (`VISUAL_PIN`) ou qui manque (`VISUAL_MISSING`).
- **Parties de contenu par fournisseur** : OpenAI Responses `input_image` avec une URL data, Anthropic Messages bloc `image` en base64, chat privé compatible OpenAI `image_url` avec une URL data ; chaque image est précédée d'une partie texte donnant son id et son emplacement. Tous les garde-fous existants s'appliquent sans changement (drapeaux de consentement, fournisseurs publics réservés au synthétique, endpoint privé pour internal/restricted, endpoints fixes, pas de redirection, limites de taille, revalidation complète de la réponse). `CALL-PROVENANCE.json` ajoute `images: {count, bytes, sha256: [...]}`.
- **Le masquage ne s'applique pas aux images.** `--redact` masque toujours le texte (et les textes de remplacement), mais les pixels partent non masqués : `--visuals` avec `--redact` sur un document `internal`/`restricted` est refusé (`ASSIST_VISUAL_REDACTION`) sauf si `--allow-unredacted-visuals` le reconnaît explicitement (consigné dans `visuals.unredacted_images_acknowledged`).
- **Contrat de réponse** : les affirmations lues dans une image vont dans `visual_claims` (`id, subject, attribute, scope, value, image, unit, transcription, confidence`). `image` doit être une image envoyée avec cette requête et `unit` l'un de ses emplacements (sinon `ASSIST_SCOPE`) ; une `transcription` vide ou absente donne `ASSIST_CONTRACT`. Une transcription ne peut pas être vérifiée comme sous-chaîne exacte : la proposition porte le statut explicite **`LLM_TRANSCRIBED_REVIEW_REQUIRED`**, `basis: llm_proposal`, une preuve `{kind: visual_llm, image, image_sha256, slide|section|page, transcription}` et un signal de valeur (`VALUE_IN_TRANSCRIPTION` / `VALUE_NOT_IN_TRANSCRIPTION`).
- **Adoption** : les affirmations visuelles n'entrent jamais dans `claims-draft.json` ; `llm-assist-import`/`llm-assist-call` les écrivent dans `visual-claims-to-confirm.json`. Un relecteur confirme chaque transcription face à l'image dans l'atelier de revue ; l'affirmation entre alors dans l'évaluation avec la preuve `visual` existante (`{slide, kind: visual}`), que la revue de preuves signale `VISUAL_REVIEW_REQUIRED`, et la provenance Studio consigne la requête et le SHA-256 de l'image.

## Sources PDF (v1.30)

`llm-assist-prepare --op extract --source conception.pdf` indexe un PDF par page (`iaf/pdf_text.py`, bibliothèque standard seule) : l'index de document a `type: pdf`, `unit_kind: page`, une unité par page **portant du texte extractible**, `pages`, `pages_without_text` (le plus souvent des pages numérisées ; pas d'OCR) et des lignes `not_extracted`. Les affirmations extraites citent `{"page": N}`, et une citation n'est `QUOTE_PRESENT` que sur le texte exact de cette page. `--visuals embedded|rendered` fonctionne de même, avec des images situées par `page` (images dessinées sur les pages ; avec LibreOffice, un rendu de chaque page portant images ou dessins, ou sans texte). Les PDF chiffrés sont refusés (`PDF_ENCRYPTED`) ; les limites de taille, de pages, d'objets, d'imbrication et de décompression refusent (`PDF_LIMIT`). Détails et raisons d'un lecteur maison : `review-workbench.fr.md`, *Sources PDF*.

## Autres formats de document (v1.31)

`document-index` et `llm-assist-prepare --op extract --source <fichier>` indexent tous les formats de l'ingestion
(`iaf/documents.py`) : Markdown, texte brut et HTML, texte, présentation et classeur OpenDocument, et Excel, en plus de
PPTX, DOCX et PDF (dont les index sont inchangés). L'index d'un nouveau type porte `unit_kind` (`section`, `block`,
`slide` ou `sheet`), une unité par unité contenant du texte (les feuilles et diapositives masquées ne sont pas des
unités), et les `not_extracted`, `document_not_extracted`, `active_content` et `encoding` qui s'appliquent. Les
affirmations extraites citent l'unité avec cette clé (`{"sheet": 1}`, `{"section": 3}`) ; la citation doit être une
sous-chaîne exacte du texte de l'unité, comme pour les diapositives et les pages. `--visuals embedded` envoie les images
stockées dans les paquets ODT, ODP, ODS et XLSX, localisées par leur unité ; les images de Markdown et de HTML sont des
liens et ne sont jamais récupérées (`EXTERNAL_LINK_NOT_FETCHED`) ; `rendered` ne fait aucun rendu pour ces types
(`NOT_SUPPORTED_FOR_TYPE`). La source peut aussi être téléchargée avec un consentement explicite :
`--source-url <URL https>` ou `--confluence-page <identifiant>` avec `--allow-download` (voir `review-workbench.fr.md`,
*Autres formats de document et import depuis un lien*) ; l'index consigne alors `source_download` (URL, hôte, heure,
SHA-256).

## Opérations d'assistance (`llm-assist-prepare --op`)

| Opération | Entrée | Sortie (propositions, jamais des faits) | Acceptation |
|---|---|---|---|
| `extract` | un document indexé (`--source`) | assertions candidates citant une unité et une citation exacte ; `claims-draft.json` ne garde que les citations vérifiées | le relecteur adopte les assertions dans l'atelier de revue |
| `challenge` | une évaluation validée | contrôles manquants, ambiguïtés, questions citant des entrées de connaissance de l'entrée ; `controls-draft.json` | un architecte adopte les contrôles |
| `alternatives` | un brief de conception et un style | 2 à 6 options candidates citant des entrées de connaissance, toutes les évaluations `uncertain` ; `options-draft.json` | un architecte les qualifie |
| `prefill` (v1.32) | un document indexé (`--source`) | réponses proposées aux questions guidées de l'entrée Concevoir, chacune citant des unités et une citation ; propositions refusées (question inconnue, valeur non autorisée) listées ; `prefill-review.json` où chaque proposition est `PENDING` | l'architecte accepte, modifie ou rejette chacune dans le Studio ; `QUOTE_NOT_FOUND` seulement avec un passage outre enregistré ; les questions sans réponse restent inconnues (voir `studio-guide.fr.md`, *Pré-remplir le besoin depuis un document*) |

`--visuals embedded|rendered` s'applique à `extract` et `prefill` ; les assertions ou réponses lues dans des images sont
`LLM_TRANSCRIBED_REVIEW_REQUIRED`. `llm-assist-call` et l'appel côté serveur du Studio appliquent les mêmes garde-fous à
toutes les opérations.

## Appel côté serveur depuis l'atelier de revue (v1.30, `iaf app --allow-llm-calls`)

Désactivé par défaut. Avec l'option, `POST /api/review/assist/call` envoie une requête préparée par l'atelier via `llm_assist.remote_response`, la fonction de `llm-assist-call` : les garde-fous sont identiques.

- **Corps** (forme fermée) : `request` (telle que préparée), `provider` (`openai` | `anthropic` | `private`), `model`, `allow_external`, `allow_private`, `allow_unredacted_visuals`, `images` (`[{id, content_base64}]`, les images épinglées d'une requête visuelle, dans le même ordre), `timeout` facultatif (1–120 s, 60 par défaut) et `max_output_tokens`. Aucun champ pour une clé, une URL ou un en-tête : identifiants et point d'accès privé viennent uniquement de l'environnement du serveur (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `IAF_LLM_ENDPOINT`, `IAF_LLM_API_KEY`).
- **Consentement par appel**, comme en ligne de commande : `allow_external` pour un fournisseur public, `allow_private` pour le point d'accès privé, l'autre est refusé (`ASSIST_INPUT`) ; une requête dont la préparation a reconnu des images non masquées exige aussi `allow_unredacted_visuals` (`ASSIST_VISUAL_REDACTION`). Les fournisseurs publics restent réservés au synthétique (`LLM_CLASSIFICATION`), la prévisualisation synthétique refuse tout le reste (`REVIEW_DEMO_ONLY`).
- **Bornes** : borne du prompt, borne de réponse de 96 Kio, pas de redirection, raison d'arrêt vérifiée avant l'analyse, réponse épinglée au SHA de la requête et revalidée ; chaque image revérifiée contre son SHA-256, sa taille et son type (`VISUAL_PIN`, `VISUAL_MISSING`). Les traces d'appels classifiés ne sont jamais écrites dans un dépôt Git (`LLM_RESTRICTED_GIT`).
- **Résultat** : la réponse de `POST /api/review/assist/import` (propositions, Markdown, brouillon de contrôles) plus `response`, `call_id` et `call_provenance`. Rien n'est appliqué : les actions humaines de l'atelier sont inchangées.
- **Provenance** : `<racine>/llm-calls/<id-appel>/CALL-PROVENANCE.json` (la trace de `llm-assist-call` plus `call_id`, `channel: STUDIO_SERVER`, `endpoint_host`, `consent_recorded`, `called_at`) et `AI-RESPONSE.json` ; événement d'audit `review.assist_call` (identifiants et empreintes seulement). Une revue créée avec `llm_calls: [id-appel, ...]` stocke ces traces dans `inputs/llm-call-provenance.json` ; un identifiant inconnu est refusé (`REVIEW_LLM_CALL`).
- **Classification liée par le serveur** (v1.32.x, revue F-04) : le serveur n'appelle un modèle qu'avec une requête qu'il a lui-même préparée. `POST /api/review/assist/prepare` enregistre `<root>/llm-prepared/<request-sha256>.json` (opération, classification, SHA-256 du document, aucun contenu) et un événement d'audit `review.assist_prepare` ; l'appel prend sa classification dans cet enregistrement, jamais dans le corps de la requête. Une requête non préparée par ce serveur est refusée (`ASSIST_NOT_PREPARED`) ; une requête dont la classification a été modifiée après la préparation est refusée (`CLASSIFICATION_MISMATCH`). Quand le Studio édite un dossier enregistré, la préparation le nomme (`project`) et sa classification **enregistrée** doit être celle de la requête (`CLASSIFICATION_MISMATCH`). La classification d'un dossier enregistré n'est jamais modifiée sur place, ni à la hausse ni à la baisse (`PROJECT_CLASSIFICATION`) : créer un nouveau dossier, journalisé avec sa classification (`project.create`). `CALL-PROVENANCE.json` enregistre `classification_basis` (`DECLARED_BY_THE_USER_AT_PREPARATION` ou `STORED_DOSSIER_CLASSIFICATION`) et `prepared_request: RECORDED_BY_THIS_SERVER`.
- **Ce qu'est la classification, et ce qu'elle n'est pas** : la classification (`synthetic`, `internal`, `restricted`) est **déclarée par l'utilisateur**. IAF ne détecte pas, et ne peut pas détecter, un contenu confidentiel dans un document : un document mal classé est envoyé tel que déclaré. Les garde-fous rendent seulement la déclaration explicite, cohérente et tracée (même valeur de la préparation à l'appel, valeur enregistrée d'un dossier, journal d'audit). **Les fournisseurs publics sont réservés aux documents synthétiques ou de démonstration** ; les documents internes et restreints vont vers un point d'accès privé autorisé (`--allow-private`). En ligne de commande, `llm-assist-call` garde la classification écrite dans `REQUEST.json` et le dit : son résultat et `CALL-PROVENANCE.json` portent `classification_basis: DECLARED_BY_THE_USER_NOT_DETECTED` et une `classification_note`.
- `GET /api/review/assist/call-options` indique à la page les fournisseurs configurés et leurs hôtes, jamais un identifiant secret.

Les tests utilisent un transport injecté (`iaf.web.server(..., llm_send=...)`, `assist_call.call(..., send=...)`) ; aucun test n'atteint le réseau.

## Relation avec le statut `ADVISORY` du noyau

Le noyau d'analyse (`iaf/engine.py`) a sa propre frontière consultative : une règle de ruleset en `method: assisted` passe en `ADVISORY` quand une contribution de fournisseur (`provider/1.0` : `rule_id`, `message`, références `evidence` épinglées dans le dossier) est fournie avec `--assistant-output` (`iaf/providers.py`, `FileProvider`). `ADVISORY` sur une règle obligatoire laisse l'analyse en `Partial` ; elle ne la rend jamais `Continue`.

**Décision (v1.27) : la revue LLM et l'assistance LLM ne sont volontairement pas branchées sur cette frontière.** Leurs sorties n'ont ni la même forme ni le même objet : `llm-call`/`llm-import` produisent des findings sur des *paires de la matrice de décision* (option × critère) d'un résultat `evaluate-decision`, et `llm-assist` produit des *propositions* (claims, contrôles, options candidates) qu'un humain doit adopter avant qu'elles n'entrent dans un dossier. Aucune ne vise un `rule_id` de ruleset ni ne cite de références du store du dossier : un branchement devrait inventer le lien. Le statut `ADVISORY` du noyau est donc **réservé** aux règles `assisted` alimentées par un fichier `provider/1.0` explicite et validé par schéma (comme dans la démo). Un pont futur demanderait son propre contrat (quelle règle `assisted`, quelles preuves épinglées) et sort du périmètre.

## Références du protocole de transport

- OpenAI, *Responses API — Create a response*, https://platform.openai.com/docs/api-reference/responses/create (API de génération de texte, pas une preuve de justesse des analyses IAF ; consultation 2026-11-06).
- Anthropic, *Messages API*, https://platform.claude.com/docs/en/api/messages, `POST /v1/messages` (API de génération, pas une règle d'architecture ; consultation 2026-11-06).

Le prompt et le schéma de contribution `architecture-llm-response/0.1` sont des **adaptations IAF**, et non des normes proposées par ces fournisseurs.
