# IAF Studio — Atelier de revue de General Designs

[English version](review-workbench.md) · [Index de la documentation (anglais)](README.md)


## Rôle et limites

L'atelier de revue relie **les moteurs existants** de vérification de sources PowerPoint, comparaison d'alternatives, politiques d'organisation et production documentaire. Il est accessible depuis l'application locale : bouton **Atelier de revue avancée** ou route `/review`.

Il ne produit **aucune architecture à partir du contenu libre** d'un document, ne crée aucune politique, ne requalifie pas silencieusement des versions et ne déclare jamais une conception approuvée. Les faits, critères et choix doivent être exprimés par un auteur ; la vérification porte ensuite sur les citations, références, périmètres, contraintes déclarées et contradictions connues. Les détails HLD/DD sont **rédigés** : les manques restent visibles.

## Démarrage

Depuis l'archive extraite, sans clé API :

```sh
python -m iaf app --root "$HOME/IAF-projects" --open
```

Ouvrir l'**Atelier de revue avancée**. L'application écoute par défaut uniquement `127.0.0.1` et exige un jeton local par session. Le mode `--demo` n'accepte que des sources PPTX synthétiques déjà empaquetées. Ne pas exposer le serveur sur un réseau d'entreprise/public : pas de SSO, gestion des identités ou chiffrement applicatif.

### Parcours de démonstration complet

1. Cliquer sur **Explorer un cas fictif**. Le jeu de données EDI synthétique inclut le PowerPoint, neuf affirmations, trois contrôles, deux alternatives, des règles organisationnelles fictives et les détails de conception.
2. Optionnel : **Indexer les diapositives** pour vérifier l'empreinte et le texte extrait.
3. Parcourir les onglets. Les JSON portent des identifiants et des empreintes ; ils ne doivent pas être modifiés sans requalification des liens.
4. Cliquer **Exécuter la revue**. Consulter la revue, les règles d'organisation, les risques, le HLD, le Detailed Design, la couverture et l'ADR proposé.
5. **Exporter les rapports ZIP**. Par défaut, le PPTX original est **exclu** ; l'export contient toujours des informations du dossier susceptibles d'être classifiées. L'inclusion du PPTX nécessite une confirmation supplémentaire.
6. Pour recharger tous les intrants, exporter en cochant **Inclure aussi le PowerPoint original**, puis **Réimporter un ZIP IAF avec sources**. Le dossier est rechargé *en mémoire*, puis évalué de nouveau sur clic explicite.

### Dossier réel

1. Importer un `.pptx` de taille maximale 8 Mio ; seules les formes contenant du texte sont indexées. Les images, captures et diagrammes non textuels ne deviennent pas des citations vérifiées.
2. Créer une grille vide à partir de l'empreinte et **ajouter un fait et son contrôle** via le formulaire guidé ou importer un JSON `architecture-assessment/0.1`. Pour un contrôle, fournir une référence HTTPS, un auteur, une section, une version, une interprétation et ses limites. Aucun contrôle vide n'est accepté à l'exécution.
3. Pour comparer les alternatives, remplir le **formulaire guidé** de l'étape 03 (1.22), ou importer le JSON `architecture-decision-evaluation/0.1`. Le formulaire couvre six sections :
   1. le dossier : identifiant et titre ;
   2. le besoin : exigences, participants, contrats d'échange (empreinte calculée sur le poste à partir du fichier), étapes et inconnues ;
   3. les critères, chacun relié à des exigences et à des contrôles de la grille ;
   4. au moins deux alternatives, avec leur appréciation par critère ;
   5. les liens de preuve pour chaque couple alternative × critère : seuls sont proposés les faits exigés par les contrôles du critère ;
   6. la question, l'option proposée, les conséquences et les conditions de révision.

   Le formulaire lit et écrit le JSON, qui reste consultable et modifiable. Les champs qu'il n'affiche pas (`brief.constraints`) sont conservés tels quels. Renommer un identifiant met à jour ses références. Une revue documentaire seule reste possible lorsque le dossier est absent.
   Depuis la 1.22, une comparaison d'alternatives fonctionne aussi **sans** policy pack. Jusqu'à la 1.21.0, l'atelier la refusait (`ORG_PAIR`).
4. Pour les politiques d'organisation, joindre ensemble `organization-policy-pack/0.1` et `organization-design-context/0.1` ainsi que leurs sources en texte. Les règles déclarées ne sont pas des autorisations authentifiées.
5. Pour le HLD/DD, fournir un `architecture-design-details/0.1` lié à la version précise de la décision, autrement seul le rapport et l'annexe de conception sont rendus.
**Validation en direct (1.22).** Sous chaque éditeur, une pastille indique s'il est conforme à son contrat et à ses références. En cas d'erreur, elle affiche le code et le chemin du champ fautif, par exemple `$.brief.requirements[0].statement : empty string`. Si l'éditeur dépend d'une autre entrée, elle indique ce qu'il faut d'abord fournir. Une empreinte périmée propose « Recalculer les empreintes ». Sans PowerPoint chargé, seuls la structure et les références sont vérifiées. Avec le PowerPoint, les citations et les entrées dépendantes le sont aussi, une par une : scénarios, dépendances, contraintes techniques, détails de conception et contexte d'organisation. L'erreur est attribuée à l'éditeur fautif. Route : `POST /api/review/validate`, qui n'enregistre rien. *Conforme* ne veut pas dire *approuvé*.

6. Exécuter et relire les **questions ouvertes, divergences de déclarations et arbitrages**. Une version modifiée qui rompt l'empreinte est refusée : revenir à la source et requalifier explicitement les documents.

### Revue issue d'un dossier de conception (1.23)

Dans le Studio, **Soumettre à revue** ouvre l'atelier avec un dossier d'alternatives prérempli. Il contient le besoin et les alternatives de la révision courante, épinglés par SHA-256. Les liens entre critères et contrôles, les liens de preuve et la grille restent à construire à partir du document réellement présenté.

À l'exécution, l'épingle est revérifiée. La revue enregistre alors trois informations :
- si le besoin et les alternatives sont repris tels quels ou modifiés ;
- si le dossier de conception a évolué depuis ;
- le lien vers ce dossier.

Sur une revue qui contient un dossier d'alternatives, **Repartir en conception** crée un dossier de conception à partir de son besoin ; les manques deviennent des inconnues. Routes : `GET /api/projects/{id}/review-seed`, `GET /api/review/cases/{id}/design-seed`, `POST /api/projects/from-review`, `GET /api/dossiers`, `GET /api/dossiers/archived`.

### Contrats locaux et stockage

Les API locales dédiées sont : `GET /api/review/example`, `GET /api/review/cases`, `GET /api/review/cases/{id}`, `GET /api/review/cases/{id}/export`, `POST /api/review/preview`, `POST /api/review/import`, `POST /api/review/cases`, et depuis la 1.19 : `POST /api/review/repin`, `POST /api/review/assist/prepare`, `POST /api/review/assist/import`, `POST /api/review/skeleton`, `GET /api/review/styles`, et depuis la 1.22 `POST /api/review/validate`. Toutes, sauf la page statique, exigent le jeton local. Le corps JSON du chemin review est limité à 16 Mio ; les PPTX individuels à 8 Mio ; les JSON à 2 Mio ; les sources organisationnelles à 30 fichiers / 1 Mio de texte. Aucun appel LLM n'est émis.

Les dossiers sont sauvegardés sous `<root>/dossiers/r-...` (depuis la v1.27.0 ; `<root>/review-workbench/r-...` avant, en lecture seule jusqu'à la migration : voir [Migrer les dossiers](studio-guide.fr.md#migrer-les-dossiers-v1270)) en données d'entrée, preuves, rapports et métadonnées. Les dossiers sont créés via staging puis publication atomique. La racine ne doit pas se trouver dans un dépôt Git lorsqu'un dossier `internal` ou `restricted` est traité. Ne pas écrire de secrets dans les documents. Les fichiers sont sous les droits du compte OS, **sans chiffrement applicatif**.

### Provenance Studio (1.19.1)

Le Studio n'est pas l'auteur du dossier ; ce qu'il recalcule ou insère à la place de l'auteur est consigné :

- **Recalcul d'empreintes.** Le bouton « Recalculer les empreintes chaînées (repin) » appelle `POST /api/review/repin`, qui recalcule `assessment_sha256`, `decision_sha256` et les pins dépendants **sans jamais recalculer `assessment.source_sha256`** quand le PowerPoint chargé diffère de celui que la grille épingle (`REPIN_SOURCE_MISMATCH`). Le Studio demande alors une confirmation explicite et renvoie la requête avec `allow_source_repin: true` ; le recalcul est consigné comme les autres.
- **Éléments issus d'un modèle de langage.** Les faits et contrôles ajoutés depuis le panneau « Assistant LLM en amont » sont mémorisés (`kind`, `id`, `operation`, `request_sha256`).
- **Enregistrement.** `POST /api/review/cases` accepte `studio_provenance` (`repin_changes`, `llm_applied`, 500 éléments au plus ; un identifiant absent du dossier est refusé : `REVIEW_PROVENANCE`). Les métadonnées portent `pin_mode` (`AUTHOR_PINNED` ou `STUDIO_REPINNED`), `repinned_fields`, `llm_applied_items`, `llm_applied_claim_ids`, `llm_applied_control_ids` ; le dossier contient `inputs/studio-provenance.json` (`studio-provenance/0.1`) et une section « Provenance Studio » dans `evidence/REVIEW.md` et `reports/DECISION-REVIEW.md`. L'écran de résultats affiche « Empreintes » et « Éléments issus du LLM ».
- **Classification et caviardage.** Le panneau affiche la classification de la grille ; les motifs saisis dans « Motifs à caviarder » sont appliqués au texte du document avant sa mise dans le prompt (`redact`, ≤ 20 expressions régulières) ; un document `restricted` exige une confirmation (`acknowledge_restricted`, sinon `ASSIST_RESTRICTED`). Les instructions du prompt et la table des facettes ne sont pas caviardées : seuls les textes du document le sont.

Un dossier `STUDIO_REPINNED` n'est pas invalide : il signifie que l'auteur n'a pas fourni lui-même les empreintes et que la chaîne de SHA-256 a été recalculée sur l'état édité dans le Studio. Les sous-dossiers d'alternatives, de contexte et de garanties doivent toujours être validés par l'architecte.

L'import ZIP rejette chemins traversants, liens symboliques, doublons, tailles excessives et absence du PowerPoint original. Il ne requalifie pas l'archive : le rejeu valide de nouveau les sources et références.

### Ce que l'ingestion PPTX lit et ce qu'elle ne lit pas

L'ingestion ne lit que le XML PowerPoint : pas de rendu, pas d'OCR, pas de macro, aucune ressource externe. Deck de test : `examples/realistic_deck/` (33 diapositives fictives, un piège par diapositive, voir son README).

**Lu (texte de preuve, les citations y sont vérifiées) :** le texte de toutes les formes de la diapositive, y compris les formes groupées et les groupes imbriqués, les tableaux (cellule par cellule, ligne par ligne, cellules fusionnées une fois), les formes automatiques et leurs libellés, le **texte** des liens hypertexte, les valeurs en cache des champs (par exemple un numéro de diapositive, éventuellement périmé) et les diapositives masquées. Les segments d'un même paragraphe sont joints (un mot mis en forme en deux parties reste un mot) ; un saut de ligne compte comme une espace ; le texte est normalisé NFKC et mis en minuscules, accents, CJK et emoji sont conservés. Les diapositives sont numérotées comme PowerPoint les affiche (ordre de la liste de diapositives de la présentation), pas selon le nom interne des parties. Une citation trouvée sur une diapositive masquée est `QUOTE_PRESENT` et sa preuve porte `on_hidden_slide: true` (affiché `QUOTE_PRESENT (diapositive masquée)` dans `REVIEW.md`, v1.31) : elle peut décrire une option abandonnée.

**Lu depuis le cache de données du graphique (texte de preuve, une unité distincte par graphique) :** les graphiques. Une partie graphique PowerPoint ou Word (`ppt/charts/chartN.xml`, `word/charts/chartN.xml`) stocke une copie en cache de ce que le graphique affiche ; `iaf/chart_data.py` lit le type de graphique, le titre, les titres d'axes, les noms de séries, les catégories et les valeurs uniquement depuis ce cache (`c:strCache`, `c:numCache`, littéraux). Les types de graphiques Office 2016 (cascade, compartimentage, rayons de soleil, entonnoir, histogramme/Pareto, boîte à moustaches) sont stockés dans une partie `chartex` (`ppt/charts/chartExN.xml`, aussi en DOCX) et sont lus de la même façon depuis son cache `cx:chartData` (`cx:strDim` / `cx:numDim` avec `cx:lvl` / `cx:pt` ; catégories hiérarchiques lues de l'extérieur vers l'intérieur, `North / Leaf`), avec les mêmes statuts et limites ; le type de graphique est le `layoutId` de la série (v1.31). **Valeurs (v1.31) :** une valeur de graphique est en cache brute (`0.25` pour une cellule affichée `25%`). Quand le code de format de la série (ou du point) fait partie du sous-ensemble pris en charge, le texte affiché suit la valeur brute entre parenthèses : `Q1=0.25 (25%)`. Une citation est vérifiée sur ce texte de graphique : elle peut donc reprendre **soit** la valeur brute (`Q1=0.25`), **soit** la valeur affichée (`25%`), mais pas un mélange absent du texte (`Q1=25%` est `QUOTE_NOT_FOUND`). Sous-ensemble pris en charge (`chart_data.format_number`) : `General` ; les espaces réservés de chiffres `0` et `#`, une virgule décimale, le séparateur de milliers `,` et la division par 1 000 par virgules finales ; `%` ; les littéraux (`"texte"`, `\x`, `_x` lu comme une espace, `$ - + ( ) / : ! ^ & ' ~ { } < > =`, l'espace et les symboles non ASCII comme `€`) ; les balises monétaires `[$€-407]` ; les balises de couleur ignorées ; jusqu'à quatre sections `;` (positif ; négatif ; zéro ; texte). L'arrondi s'éloigne de zéro à mi-chemin et les séparateurs sont les `,` et `.` invariants dans lesquels les codes de format sont stockés (Office les affiche selon la langue du lecteur, `25 %` ou `10 000` en français). Tout autre format (dates, heures, fractions, scientifique, `?`, `@`, conditions) garde la seule valeur brute. Un graphique dont le texte affiché est égal au cache (par exemple des entiers en `General`) est inchangé. Le classeur incorporé n'est jamais ouvert ; un graphique dont les données ne sont pas en cache n'est pas reconstitué et reste une lacune au statut `CHART_CACHE_MISSING` (ou `CHART_PART_MISSING`, `CHART_UNREADABLE`, `CHART_TOO_LARGE_NOT_READ`). Chaque graphique lu devient un texte `chart: <titre> | axis: <titre d'axe> | <série>: <catégorie>=<valeur>; ...` : dans l'index de document il est ajouté à sa diapositive (ou section DOCX) sous `[chart]` ; dans la revue de preuves une citation est `QUOTE_PRESENT` si elle se trouve entièrement dans le texte des formes de la diapositive ou entièrement dans le texte d'un graphique (la preuve porte alors `found_in: chart`, affiché `QUOTE_PRESENT (données de graphique)` dans `REVIEW.md`). L'aperçu ajoute `charts: [texte]` à la diapositive, `evidence-index` une liste `charts`, et les deux index `chart_data: READ_FROM_CACHE` ; tout cela est absent pour un deck sans graphique. Lire une valeur en cache prouve ce que le graphique affiche, pas qu'elle est juste ou à jour.

**Lu mais pas preuve :** les notes de l'orateur. Elles entrent dans l'index de document pour l'assistant LLM (sous `[notes]`, rattachées à leur propre diapositive) et figurent dans les lacunes ; une citation prise dans les notes est `QUOTE_NOT_FOUND` dans la revue de preuves.

**Non lu (jamais inventé ; signalé comme lacune) :** le texte dans les images (captures de schémas), le texte alternatif des images, les graphiques sans cache de données lisible (`chart`, avec leur statut, classiques ou `chartex`), les diagrammes SmartArt, les objets incorporés, les médias, et le texte que les masques ou dispositions portent hors espaces réservés (pieds de page, bandeaux). Le texte d'invite des dispositions (« Cliquez pour ajouter un titre ») n'est jamais du contenu. Une affirmation qui dépend de ces contenus utilise une preuve `visual` (`VISUAL_REVIEW_REQUIRED`) et une vérification humaine. Pour faire lire ces visuels, utilisez la voie LLM ci-dessous (*Lire ce que l'ingestion ne lit pas*) : le modèle propose, un humain confirme.

**Extrait mais probablement invisible (avertissements, v1.31) :** le texte ci-dessous est **toujours extrait et citable** (jamais supprimé), mais personne regardant la diapositive ne le verra probablement ; `iaf/slide_visibility.py` le signale donc : `text_off_slide` (le cadre de la forme, à travers les décalages et échelles de ses groupes, est entièrement hors de la zone de la diapositive `p:sldSz` ; une forme en partie sur la diapositive, un espace réservé sans position propre et la rotation ne sont pas évalués), `text_hidden_shape` (la forme ou l'un de ses groupes porte `cNvPr hidden="1"`), `text_invisible_color` (un segment en `a:noFill`, une couleur d'`alpha` 0, ou un remplissage uni explicite égal au fond derrière lui : le remplissage uni de la forme, sinon le fond de la diapositive pris dans `p:bg` de la diapositive, de la disposition ou du masque ; les couleurs de thème sont résolues par la table de correspondance des couleurs et le thème quand celui-ci est dans le paquet ; un dégradé ou une image, des modificateurs de couleur comme `lumMod`, les styles de tableau et de forme, ou un segment sans couleur explicite ne peuvent pas être résolus et ne sont **jamais** signalés) et `text_tiny_font` (une taille explicite inférieure à 2 pt après l'échelle `normAutofit` du corps de texte). Seul le texte des formes et des tableaux est vérifié. `slide_inventory` ajoute `text_warnings: [{kind, shape, text}]` à la diapositive, `inventory_gaps` une ligne (avec `text_warnings`), l'aperçu `text_warnings: {kind: count}` (badge pointillé *texte probablement invisible* et paragraphe de l'encadré récapitulatif), et `REVIEW.md` une section **Texte probablement invisible sur la diapositive** (diapositive, avertissement, forme, texte) qui nomme les affirmations dont la citation se trouve dans ce texte. Tout cela est absent quand aucun texte n'est signalé : le deck réaliste signale ses diapositives 24 (zone hors diapositive) et 25 (blanc sur blanc) ; les decks du benchmark et de démonstration ne signalent rien.

**Où les lacunes apparaissent :** `POST /api/review/preview` ajoute `hidden: true` et `not_extracted: {type: nombre}` aux diapositives concernées (absents pour un deck purement textuel ; l'aperçu de l'atelier les affiche en badges par diapositive et dans un encadré récapitulatif) ; `document-index` et `evidence-index` ajoutent `hidden_slides`, `not_extracted`, `master_or_layout_text` et, pour l'index de document, `truncated_units` ; `evidence/REVIEW.md` se termine par une section **Contenu de la source non lu par l'ingestion** qui liste ces diapositives et les affirmations citant une diapositive masquée. Un deck purement textuel ne produit pas cette section : ses rapports sont inchangés.

**Lire ce que l'ingestion ne lit pas (v1.29) :** l'ingestion n'interprète toujours aucune image. L'assistant LLM amont peut lire les visuels à sa place : à l'étape 02, *Lire les visuels avec le LLM* (aucun / images incorporées / diapositives rendues, ce dernier seulement si LibreOffice est trouvé sur l'ordinateur) prépare une requête d'extraction qui liste les images, leur nombre et leur taille totale, et propose chaque fichier image au téléchargement, à joindre à l'outil LLM avec le prompt (la page elle-même ne fait aucun appel réseau). La règle de classification est affichée à côté de l'option : outils publics pour les documents synthétiques uniquement, sinon un point d'accès privé autorisé pour la classification, et le masquage ne s'applique pas aux images (avec des motifs de masquage sur un document non synthétique, la page demande une confirmation explicite). Les affirmations lues par le modèle dans une image sont listées à part avec le statut `LLM_TRANSCRIBED_REVIEW_REQUIRED` et une action **Confirmer la transcription** ; *Ajouter les propositions vérifiées* ne les ajoute jamais. Une affirmation confirmée entre dans le brouillon avec une preuve `visual` (`VISUAL_REVIEW_REQUIRED` dans la revue de preuves) et son origine, avec le SHA-256 de l'image, est consignée dans la provenance Studio. Ligne de commande et contrat : `llm-assisted-review.fr.md`, *Lecture des visuels par le LLM*.

**Limites (refus `PPTX_SOURCE`) :** source ≤ 30 Mio (8 Mio dans le Studio), ≤ 3 000 membres d'archive, ≤ 80 Mio de XML déclaré, ≤ 8 Mio par diapositive, ≤ 500 diapositives, aucune DTD/entité dans une partie lue, une liste de diapositives pointant vers une partie absente ou répétée est refusée. Les notes de plus de 2 Mio ne sont pas lues et sont signalées `TOO_LARGE_NOT_READ` ; les parties graphiques de plus de 2 Mio, de plus de 100 séries ou de plus de 5 000 points par série ne sont pas lues et sont signalées `CHART_TOO_LARGE_NOT_READ` ; plus de 200 graphiques dans un document est refusé. Troncature d'affichage : 5 000 caractères par diapositive dans l'aperçu, 6 000 par unité dans l'index de document (signalée) ; les vérifications de preuves utilisent toujours le texte complet.

### Inventaire des interfaces (ADR-038)

Avec une source PowerPoint, l’étape 01 affiche un panneau **Inventaire des interfaces**. Il contrôle les tableaux qui listent des interfaces, sans aucun LLM.

1. **Lire les tableaux.** IAF affiche chaque tableau et propose son usage, ses lignes d’en-tête et le rôle de chaque colonne. Les tableaux d’une slide masquée sont proposés comme ignorés. Une colonne qui ne fait que numéroter les lignes (« # », « N° », ou 1, 2, 3) n’est pas proposée comme identifiant quand une autre colonne porte le nom ou le code de l’interface.
2. **Confirmer.** Corrigez la proposition si besoin, cochez toutes les graphies du système de référence, puis choisissez les champs obligatoires et le nombre d’interfaces annoncé. Un avertissement nomme deux tableaux aux en-têtes différents, sans identifiant commun, alors qu’ils citent les mêmes systèmes : soit une liste continue, soit la colonne identifiant est fausse et rien ne sera comparé. Il ne bloque rien ; la ligne de commande le donne aussi, dans `warnings`.
3. **Contrôler.** Le panneau liste les constats avec leur slide et leur ligne, ce qui n’a pas pu être contrôlé et pourquoi, et les interfaces lues. Le résultat se télécharge en JSON (`interface-inventory/0.1`).

Un constat est une observation à confirmer : il ne crée aucun fait et ne change aucun verdict. L’inventaire n’est pas enregistré avec la revue. La page appelle `POST /api/review/interfaces` ; les mêmes contrôles s’utilisent sans la page avec `iaf.pptx_tables.read_tables` et `iaf.interface_inventory` (`propose`, `inventory`).

### Préanalyse (ADR-039)

Après les contrôles, le même panneau rédige un brouillon : identité, besoin fonctionnel, flux métier, flux techniques, remarques
par sévérité. Donnez l’ID de demande, cochez les phrases à citer, ajoutez les points ouverts, puis **Rédiger la préanalyse**. Le
document se télécharge en Markdown ou en HTML imprimable, et la confirmation en JSON. Chaque valeur vient du deck (slide citée) ou de la
confirmation ; le reste est marqué « à préciser » ou « à compléter par l’architecte ». Quand un champ n’a pas de colonne et que des
colonnes n’ont pas été reconnues, le brouillon les nomme (« colonne non reconnue : Endpoint ») au lieu de « à préciser ». Aucun verdict
n’est proposé.

Pour plusieurs decks, utilisez la ligne de commande. Le premier appel écrit un fichier de confirmation par deck et s’arrête (code 2). Relisez-les, puis acceptez deck par deck :

```sh
python -m iaf --lang fr preanalysis --classification internal --output ~/brouillons/juin --source a.pptx --source b.pptx
python -m iaf --lang fr preanalysis --classification internal --output ~/brouillons/juin --source a.pptx --source b.pptx \
  --accept "a.pptx=ERP" --accept "b.pptx=ERP" --accept "b.pptx=ERP (S4)" --need "a.pptx=4"
```

- `--accept DECK=SYSTÈME` confirme la lecture et désigne le système de référence ; répétez-le pour plusieurs graphies, ou laissez le nom vide pour aucun.
- `--need DECK=NUMÉRO` cite un texte numéroté dans le fichier de confirmation (`read.texts`).
- Pour corriger une lecture, utilisez le panneau, téléchargez la confirmation et placez-la dans le dossier de sortie sous le nom `<deck>.confirmation.json`.
- `--reuse FICHIER` propose la lecture confirmée pour un deck aux mêmes en-têtes. Elle reste à accepter.
- `--settings FICHIER` change les sévérités : `{"schema": "preanalysis-settings/0.1", "severities": {"DIRECTION_MISMATCH": "condition"}}`. Valeurs : `blocker`, `condition`, `architecture`, `pending` (par défaut), `settled`, `documentary`, `disagreement`.
- La commande écrit aussi l'inventaire de chaque deck (`<deck>.inventory.json`), que lit [la mesure](measure-preanalysis.fr.md).
- `--rules FICHIER` applique [les règles de votre organisation](interface-rules.fr.md).
- Le dossier de sortie doit être hors de tout dépôt Git, sauf avec `--classification synthetic`.

### Sources PDF (v1.30)

L'étape 01 accepte aussi un **PDF** (`.pdf`, 8 Mio dans le Studio, 30 Mio en ligne de commande). Le nom et le contenu doivent concorder (en-tête `%PDF-` ; un fichier renommé est refusé, `REVIEW_SOURCE`). Les pages sont les unités : l'aperçu liste des **pages** au lieu de diapositives (`POST /api/review/preview` répond `type: pdf`, `pages: [{number, text, truncated, not_extracted?, no_text?, likely_scanned?}]`, `pages_without_text`), les citations sont vérifiées comme sous-chaînes exactes du texte normalisé de la page (même NFKC + casefold que pour les diapositives), et les affirmations citent la page : `{"page": N, "kind": "text", "quote": "..."}` ou `{"page": N, "kind": "visual"}` (une clé `slide` sur un PDF, ou `page` sur un PPTX, donne `INVALID_PAGE` / `INVALID_SLIDE`). Le formulaire guidé écrit `page` quand la source est un PDF. La revue stocke `inputs/source.pdf`, se rejoue octet pour octet et s'exporte/se réimporte comme une revue PowerPoint.

**Lecteur.** `iaf/pdf_text.py`, bibliothèque standard seule (aucune nouvelle dépendance ; voir *Pourquoi un lecteur maison* ci-dessous). Il lit l'arbre des pages, les flux de contenu et les XObjects formulaires (FlateDecode, LZW, ASCIIHex, ASCII85, RunLength, prédicteurs PNG), les objets des flux d'objets, les opérateurs de texte `Tj`/`TJ`/`'`/`"`, et décode les caractères par la CMap `ToUnicode` de la police ou, pour les polices simples, WinAnsi/MacRoman/Standard avec les noms de glyphes de `/Differences`. Un opérateur de positionnement ou un grand écart `TJ` sépare les mots : le texte d'un tableau se lit cellule par cellule, ligne par ligne. Il n'exécute jamais rien : JavaScript, fichiers incorporés, actions de lancement, formulaires et annotations ne sont pas traités et leur présence est signalée (`active_content`).

**Non lu (signalé, jamais deviné) :** pages sans texte extractible (le plus souvent des pages **numérisées** ; pas d'OCR), images (`picture`, `inline_image`), dessins vectoriels (`vector_drawing`), glyphes d'une police impossible à rapporter à des caractères (`undecoded_glyphs`, par exemple une police composite sans `ToUnicode`) et flux de contenu au filtre non géré (`unreadable_stream`). L'aperçu les affiche en badges par page et dans un encadré, l'index de document liste `pages_without_text` et `not_extracted`, et `evidence/REVIEW.md` se termine par **Contenu de la source non lu par l'ingestion** (page, texte extrait, probablement numérisée, non extrait) et nomme les affirmations citant une page sans texte. La lecture des visuels fonctionne aussi sur un PDF : *images incorporées* envoie les images dessinées sur chaque page (JPEG tel que stocké ; images Flate 8 bits gris/RVB réemballées sans perte en PNG ; autres encodages `FORMAT_NOT_SENDABLE`), *rendues* ajoute un PNG, produit par un LibreOffice local, de chaque page portant images ou dessins, ou sans texte ; les images sont situées par `page`.

**Limites (refus) :** PDF chiffré refusé (`PDF_ENCRYPTED`) ; au plus 300 pages, 50 000 objets, profondeur d'imbrication 40, 16 Mio par flux décodé et 128 Mio décodés au total (garde contre les bombes de décompression), sinon `PDF_LIMIT` ; taille `DOCUMENT_LIMIT` ; pas un PDF `DOCUMENT_TYPE`.

**Pourquoi un lecteur maison.** IAF n'utilise que la bibliothèque standard à l'exécution. L'ingestion a besoin exactement du texte que porte déjà un PDF texte courant, page par page, et doit signaler le reste comme non lu ; un lecteur borné de ce sous-ensemble tient dans un module, avec des limites et des refus explicites, et garde la revue reproductible sans analyseur tiers dont la sortie pourrait changer d'une version à l'autre. Ses limites sont dites : il ne remet pas le texte en page par coordonnées (l'ordre des mots est celui du flux de contenu), ne décode ni les procédures de glyphes Type 3 ni les polices CID sans `ToUnicode`, et ne fait pas d'OCR. Le jeu synthétique `iaf/fixtures/pdf/` (construit par `tools/build_pdf_fixture.py`, voir son README) fixe ce qu'il doit lire et ne pas lire.

### Autres formats de document et import depuis un lien (v1.31)

L'étape 01 accepte tous les formats de spécification courants, par une ingestion unique (`iaf/documents.py`,
bibliothèque standard seulement) : Word, PDF, PowerPoint, Markdown, texte brut, HTML (exports wiki et Confluence),
texte, présentation et classeur OpenDocument, et Excel. Le type est détecté d'après le contenu (en-tête PDF, membres
ZIP, `mimetype` ODF, décodage du texte) et doit concorder avec l'extension : un fichier renommé est refusé
(`REVIEW_SOURCE`, `... does not match its name`). PPTX et PDF gardent leurs propres lecteurs et réponses, inchangés ;
les autres types partagent un même modèle d'unités :

| Format | Extensions | Unités (clé de preuve) | Lu | Non lu (signalé) |
|---|---|---|---|---|
| PowerPoint | `.pptx` | diapositive (`slide`) | texte des formes, groupes et tableaux ; caches de données des graphiques | images, graphiques non lus, SmartArt, objets incorporés, notes, masques |
| PDF | `.pdf` | page (`page`) | texte des pages (polices décodées) | pages numérisées (aucune OCR), images, dessins, glyphes non décodables ; contenu actif listé |
| Word | `.docx` | section entre titres (`section`) | texte des paragraphes et tableaux ; caches des graphiques | images, dessins, SmartArt, objets incorporés, en-têtes/pieds de page, notes de bas de page, commentaires |
| Texte OpenDocument | `.odt` | section entre titres (`section`) | paragraphes, listes, tableaux, zones de texte | images, objets, notes de bas de page, commentaires, texte masqué, en-têtes/pieds |
| Présentation OpenDocument | `.odp` | diapositive (`slide`) | zones de texte, formes, tableaux | diapositives masquées, notes de l'orateur, images, objets |
| Excel | `.xlsx` | feuille (`sheet`, éventuellement `row` ou `cell`) | valeurs des cellules telles qu'enregistrées (chaînes partagées ou en ligne, nombres non formatés, un format de date ou d'heure ajoutant la forme ISO : `45611 (2024-11-15)`, système de dates 1900 ou 1904 ; résultats de formules en cache, booléens) ; caches des graphiques | feuilles, lignes et colonnes masquées ; formules sans valeur en cache ; commentaires, images, texte des formes ; macros, connexions de données, liens externes signalés |
| Classeur OpenDocument | `.ods` | feuille (`sheet`, éventuellement `row` ou `cell`) | texte ou valeur enregistrée des cellules | feuilles, lignes et colonnes masquées ; formules sans valeur ; images, objets, commentaires |
| Markdown | `.md`, `.markdown` | section entre titres (`section`) | texte sans balisage (marques de titre, emphase, cibles de liens, filets de tableau retirés ; code clôturé conservé) | images, objets HTML incorporés ; scripts signalés |
| HTML (wiki, export Confluence) | `.html`, `.htm` | section entre `h1`-`h6` (`section`) | texte et tableaux (cellules jointes par ` \| `), entités décodées | scripts, styles, cadres, objets, SVG, canvas, médias, éléments masqués ; aucune ressource n'est récupérée ; gestionnaires d'événements et URL de script signalés |
| Texte brut | `.txt` | bloc de paragraphes (`block`) | tout | — (encodage : BOM, puis UTF-8, puis Windows-1252, signalé) |
| E-mail (RFC 5322 / MIME) | `.eml` | `part` 1 (en-têtes), `part` 2 (corps) ; pièces jointes comme documents à part entière (`attachment` + leur clé d'unité) | From, To, Cc, Date, Subject (RFC 2047 décodé) comme données du document ; corps text/plain, sinon text/html via le lecteur HTML | Bcc retiré à l'entrée, avant tout stockage (`bcc_removed_at_intake`) : jamais stocké, affiché, exporté ni envoyé ; autres champs d'en-tête, corps alternatifs, images distantes (jamais récupérées) ; parties chiffrées non lues ; signatures **non vérifiées** |
| Message Outlook | `.msg` | comme `.eml` | objet, expéditeur, To, Cc, date ; corps texte, sinon HTML, sinon RTF compressé rendu en texte (cas courant) ; pièces jointes, messages incorporés | Bcc retiré à l'entrée, avant tout stockage (`bcc_removed_at_intake`) : jamais stocké, affiché, exporté ni envoyé (Bcc affiché, destinataires Bcc, Bcc des en-têtes de transport, écrasés sur place) ; détail des destinataires, objets OLE, pièces jointes par référence ; `rtf_not_read` ; contenu S/MIME |

- **Aperçu** (`POST /api/review/preview`) : `type`, `unit_kind`, `units: [{number, kind, title?, text, truncated,
  not_extracted?, hidden?, no_text?, rows?, row_count?, charts?}]`, plus `document_gaps`, `active_content` et
  `encoding` quand ils s'appliquent. La page affiche les unités par type (*Feuille 1 — Interfaces*, *Section 2 — Error
  handling*), leurs badges de lacunes, les lignes d'une feuille telles que le tableur les numérote, et un encadré de
  ce qui n'a pas été lu.
- **Preuves** : chaque affirmation cite exactement une clé d'emplacement, celle de son type : `slide`, `page`,
  `section`, `block` ou `sheet` ; une citation de feuille peut se restreindre à une ligne (`{"sheet": 1, "row": 2}`) ou
  à une cellule (`{"sheet": 1, "cell": "D2"}`). La citation est vérifiée comme sous-chaîne exacte du texte normalisé de
  cette unité (ligne, cellule), ou d'un texte de graphique de l'unité. Les cellules d'une ligne sont jointes par ` | ` :
  une citation contenue dans une cellule correspond telle quelle. Une unité inexistante donne `INVALID_SECTION`,
  `INVALID_BLOCK` ou `INVALID_SHEET` ; une ligne ou une cellule sans valeur lisible (vide ou masquée) donne
  `INVALID_ROW` / `INVALID_CELL`. Une section DOCX citée avec `slide` (la clé des brouillons `llm-assist`) est acceptée.
  Le schéma (`iaf/schemas/architecture-assessment.schema.json`) liste toutes les formes.
- **Messages électroniques** (v1.32, `.eml`, `.msg`) : l'aperçu ajoute `email` (From, To, Cc, Date, Subject comme
  données ; le Bcc est retiré à l'entrée, avant tout stockage : il n'est jamais stocké, affiché, exporté ni envoyé), `signature: NOT_VERIFIED` quand le message est signé, et `attachments: [{number, name,
  media_type, bytes, status, reason?, type?, unit_kind?, preview?}]`, chaque pièce jointe lue avec ses propres unités et
  lacunes (`preview`) ou listée avec la raison pour laquelle elle n'a pas été lue. La page affiche les champs d'en-tête,
  les parties 1 et 2, puis chaque pièce jointe avec ses unités. Une affirmation cite une unité d'une pièce jointe avec
  `{"attachment": 2, "page": 3}` (une pièce jointe d'un e-mail joint : `"attachment": [2, 1]`) ; l'assistant de saisie a
  un champ *Pièce jointe* pour cela. Une pièce jointe inexistante donne `INVALID_ATTACHMENT` ; une citation dans une
  pièce jointe non lue donne `QUOTE_NOT_FOUND`. Un `.eml` est reconnu à ses en-têtes, jamais à son nom ; un `.msg` à ses
  flux de propriétés Outlook. Limites : deux niveaux de pièces jointes, 50 pièces jointes par message, 8 Mio chacune,
  30 Mio au total ; un MIME sans ses délimiteurs et les fichiers composés mal formés sont refusés (`DOCUMENT_TYPE`). Les
  adresses électroniques sont des données du document : elles suivent la classification de la revue, les règles de
  consentement LLM s'appliquent, les motifs de masquage s'appliquent au texte des en-têtes et du corps. Les signatures ne
  sont jamais vérifiées.
- **Rapport** : `evidence/REVIEW.md` nomme le type de la source et son nombre d'unités, cite les emplacements sous la
  forme `feuille 1, ligne 2` et se termine par **Contenu de la source non lu par l'ingestion** (unités, lacunes du
  document entier, contenu actif, décodage Windows-1252). La revue conserve `inputs/source.<type>`, se rejoue à
  l'octet près et s'exporte/se réimporte.
- **Jamais fait** : aucune macro, aucun script ni aucune formule n'est exécuté, aucune image ni ressource liée n'est
  récupérée, aucune OCR. Les feuilles et diapositives masquées ne sont pas lues (leurs citations sont
  `QUOTE_NOT_FOUND`). Les limites échouent fermées : 8 Mio dans le Studio (30 Mio en ligne de commande), au plus 3000
  membres de paquet, un taux de compression supérieur à 200 est refusé comme bombe ZIP, 300 000 cellules non vides,
  8 Mio de texte (`DOCUMENT_LIMIT`).
- Les fixtures synthétiques `iaf/fixtures/documents/` (construites par `tools/build_document_fixtures.py`, voir leur
  README) fixent ce que chaque format doit et ne doit pas produire, avec une évaluation par format.

**Importer depuis un lien** (sur option, dans les deux entrées). Désactivé par défaut : IAF ne fait aucun appel réseau.
Avec **`iaf app --allow-downloads`**, l'étape 01 (et le besoin du Studio) affiche *Importer depuis un lien* :

- une **URL https**, récupérée sans aucun identifiant ni cookie ; ou une **page Confluence** (identifiant ou URL de
  page) du site configuré sur le serveur (`IAF_CONFLUENCE_URL`), lue avec le jeton porteur de l'environnement du serveur
  (`IAF_CONFLUENCE_TOKEN`, comme `knowledge-import --confluence`). La page ne fournit ni ne voit jamais le jeton, et ne
  peut pas l'envoyer à un autre hôte.
- *Vérifier le lien* affiche, sans appel réseau, l'**hôte**, la **classification** et si un identifiant est envoyé ;
  *Télécharger* exige un consentement explicite pour ce téléchargement (`consent: {host, classification, confirmed}`),
  effacé ensuite.
- https uniquement, aucun identifiant dans l'URL, redirections suivies sur le même hôte seulement (au plus 3 ; une
  redirection vers un autre hôte est refusée avec sa cible, à importer explicitement), limite de 8 Mio, délai de 30 s ;
  le type de média annoncé doit concorder avec le type détecté sur le contenu (`LINK_TYPE`).
- Les octets sont épinglés par **SHA-256** ; `<root>/downloads/<id>/DOWNLOAD-PROVENANCE.json` consigne l'URL, l'heure,
  l'hôte, le consentement et le type détecté, et le journal d'audit reçoit un événement `source.download`
  (`DOWNLOADED`, ou `FAILED` avec son code). Une revue créée à partir de lui nomme le téléchargement
  (`source_download`) ; le serveur vérifie l'enregistrement contre les octets de la source et la classification de
  l'évaluation, le copie dans `inputs/source-download.json` et le liste dans les métadonnées. Un dossier de conception
  le conserve dans `generations/<n>/source-download.json`.
- Routes : `GET /api/links` (`enabled`, hôte Confluence configuré), `POST /api/links/plan` (sans réseau),
  `POST /api/links/fetch` (`LINKS_DISABLED` sauf activation). Refusé sur un serveur synthétique seulement.
- Ligne de commande : `--source-url <URL https>` ou `--confluence-page <identifiant ou URL>` avec
  **`--allow-download`** sur `evidence-review`, `document-index` et `llm-assist-prepare` (l'enregistrement va à côté
  de la sortie et de son dossier `downloads/` ; sans `--allow-download`, la commande s'arrête avant toute requête,
  `LINK_CONSENT`).

### Appeler le modèle depuis le serveur local (v1.30, sur option)

Par défaut rien ne change : l'étape 02 prépare un prompt et la page ne fait aucun appel réseau. Quand la personne qui démarre l'application passe **`iaf app --allow-llm-calls`**, le panneau d'assistance propose aussi **Appeler le modèle maintenant** : le serveur local envoie la requête préparée avec exactement les garde-fous de `iaf llm-assist-call` (voir `llm-assisted-review.fr.md`, *Appel côté serveur depuis l'atelier de revue*).

- L'encadré liste les fournisseurs connus du serveur (`openai`, `anthropic` : points d'accès publics fixes, documents synthétiques uniquement ; `private` : le point d'accès de `IAF_LLM_ENDPOINT`, interne ou restreint autorisé), chacun avec son **hôte** et s'il est configuré. Les identifiants sont lus dans l'environnement du serveur (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `IAF_LLM_API_KEY`) ; la page n'en envoie ni n'en voit jamais.
- Avant l'envoi, il indique **ce qui partira et où** : hôte et fournisseur, classification, taille du prompt, nombre et octets des images (non masquées). Un fournisseur public avec un document interne ou restreint est signalé et le bouton reste désactivé.
- Le bouton exige un identifiant de modèle et un **consentement explicite pour cet appel** (`allow_external` pour un fournisseur public, `allow_private` pour le point d'accès privé ; les images d'une requête préparée avec *images non masquées* demandent à nouveau cette confirmation). Le consentement est effacé après chaque appel.
- La réponse passe par la même validation qu'une réponse collée : les propositions sont affichées, *Ajouter les propositions vérifiées* et *Confirmer la transcription* restent les seules entrées dans le brouillon. Rien ne devient un fait sans elles.
- Chaque appel est consigné sous `<racine>/llm-calls/<id-appel>/` (`CALL-PROVENANCE.json`, `AI-RESPONSE.json`) et dans le journal d'audit (`review.assist_call`, résultat `RESPONSE_VALIDATED`, ou `FAILED` avec le code d'erreur quand la requête était partie). Une revue créée ensuite nomme ses appels (`llm_calls`) ; le serveur copie leur provenance dans `inputs/llm-call-provenance.json`, les liste dans les métadonnées (`llm_call_ids`) et dans l'annexe de provenance Studio des rapports.
- Routes : `GET /api/review/assist/call-options` (`{enabled: false}` sauf activation), `POST /api/review/assist/call` (`LLM_CALLS_DISABLED` sauf activation). Refusé sur une prévisualisation réseau.

## Tests de la tranche

```sh
python -m unittest tests.test_review_workbench tests.test_web -v
python -m unittest discover -s tests -p 'test_*.py' -q
```

La CLI historique demeure disponible et inchangée. Le Studio existant (`/`) conserve son parcours besoin → garanties → contrats → design → décision ; l'atelier de revue constitue un second parcours intégrant les outils avancés. **Aucune approbation humaine ou validité technique de l'architecture n'est inférée de la réussite des contrôles logiciels.**
