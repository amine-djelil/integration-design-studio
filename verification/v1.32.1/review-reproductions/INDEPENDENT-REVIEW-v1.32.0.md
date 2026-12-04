# CODEX-REVIEW — Audit indépendant IAF Studio v1.31.1 / v1.32.0

**Date :** 15 novembre 2026
**Périmètre :** modifications apportées entre les tags `v1.31.0` (référence), `v1.31.1` (Windows) et `v1.32.0` (courriels + préremplissage LLM + fusion).
**Exécution :** lecture seule du dépôt, aucun réseau, aucun commit, aucun push, données de test exclusivement synthétiques.
**Statuts :** **CONFIRMÉ** = comportement reproduit dans cette revue ; **PLAUSIBLE** = risque explicite, sans reproduction complète. Les niveaux de sévérité s'entendent **pour la preview annoncée**, surtout lorsque des dossiers peuvent être importés, exportés ou partagés.

## Synthèse exécutive — cinq lignes

1. **VERDICT : PAS PUBLIABLE en preview partageable dans l'état**, avant correction de l'export contenant les Cci et des défauts de contrôle de provenance ; un pilote local sur jeux fictifs reste possible.
2. Le dépôt restauré correspond aux trois tags attendus ; `tools/check.py` réussit, et la suite complète exécute **1 287 tests : OK, 19 ignorés**, indépendamment des journaux du dépôt.
3. **CONFIRMÉ :** le Cci n'apparaît ni dans les unités affichées ni dans le prompt testé, mais les **octets du message original sont conservés dans le ZIP exporté**, avec le Cci.
4. **CONFIRMÉ :** une attribution de préremplissage forgée côté client peut être conservée, et une localisation de pièce jointe inexistante peut être annoncée comme revérifiée contre le mauvais texte.
5. **CONFIRMÉ :** certaines structures MSG/RTF malformées sont acceptées silencieusement ; la garantie Windows repose encore sur une simulation incomplète, et la qualité du raisonnement architectural n'est pas l'objet de ces tests.

## 1. Méthode et traçabilité indépendante

Le bundle joint a été extrait hors du dépôt de travail et cloné vers `iaf-review/`. Les SHA des commits diffèrent des originaux, mais leurs messages portent la référence d'origine et les **tags** identifient les arbres audités :

| Tag | Commit restauré | SHA de l'arbre Git |
|---|---|---|
| `v1.31.0` | `984c47a` | `ea8c1986bfeb09f9caaccfae07056cab4699d035` |
| `v1.31.1` | `a5103fc` | `f746daa1218b512a1602e95ee534b7d6236958c7` |
| `v1.32.0` | `90d2f36` | `30c14ca3eab7586ed3a6faf83f593e7780c39ab2` |

Commandes exécutées depuis `iaf-review/` :

```sh
git diff --stat v1.31.0..v1.32.0
git diff v1.31.0..v1.31.1
git diff v1.31.1..v1.32.0
git show v1.31.1
git show v1.32.0
PYTHONDONTWRITEBYTECODE=1 python3 tools/check.py
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 -m unittest discover -s tests -q
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 tools/build_document_fixtures.py --check
node --check iaf/ui/prefill.js
node --check iaf/ui/i18n.js
git status --porcelain
```

Résultats observés : **159 fichiers modifiés, +8 639/−329 lignes** au total ; premier changement **101 fichiers, +2 972/−218** ; second **83 fichiers, +5 685/−129**. Le contrôle source/schémas/fixtures passe, les fixtures documentaires sont reproductibles, la syntaxe des deux JS examinés passe et l'arbre Git reste **propre**. Tests : `Ran 1287 tests in 321.153s — OK (skipped=19)`. La commande exacte utilise `-q` pour réduire l'affichage sans modifier la sélection des tests.

L'audit a inspecté les changements et les chemins sensibles du code (`iaf/email_documents.py`, `iaf/cfb.py`, `iaf/documents.py`, `iaf/prefill.py`, `iaf/llm_assist.py`, `iaf/assist_call.py`, `iaf/pilot.py`, `iaf/ui/prefill.js`, `.gitattributes`, `tools/check.py`, les tests et les documents). Les reproductions suivantes **ne s'appuient pas** sur les journaux `verification/` comme preuves. Les scripts PoC autonomes sont disponibles dans le kit joint `CODEX-REPRODUCTIONS.zip` ; ils se lancent à partir de la racine du dépôt restauré avec `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 /tmp/<script>.py` (ou depuis le répertoire extrait du kit).

## 2. Constats classés par gravité

| ID / état | Sévérité | Fichier:ligne | Constat en une phrase | Scénario d'échec et preuve reproductible | Correction suggérée |
|---|---|---|---|---|---|
| **F-01 CONFIRMÉ** | **Bloquant** pour un export partageable | `iaf/email_documents.py:299-315`, `iaf/pilot.py:370-385, 843-849` | Le Cci est exclu des unités/du prompt, **mais le mail brut contenant le Cci est exporté** dans `input.json` sous `source_document.content_base64`. | Créer un `.eml` avec `Bcc: secret-bcc@example.invalid`, créer un Design, exporter le ZIP puis décoder `input.json` ; voir `/tmp/iaf-audit-bcc.py`. Sortie : `BCC_in_text_units False`, `BCC_in_prompt False`, `BCC_in_export_input_source_base64_decoded True`. | Séparer **export intégral privé** et **export expurgé partageable** ; retirer/expurger les en-têtes sensibles de la source brute dans ce dernier et signaler explicitement le mode d'export. Protéger la source complète par des droits et une politique de conservation. |
| **F-02 CONFIRMÉ** | **Majeur** | `iaf/prefill.py:299-354, 373-405`, `iaf/pilot.py:380-385` | Un client peut déclarer une provenance « acceptée » avec empreintes arbitraires et citation inexistante si le document annoncé n'est pas celui conservé. | `/tmp/iaf-audit-forged.py` : `call_id=null`, trois SHA hexadécimaux forgés et citation fictive ; `Pilot.create()` réussit, export contient la citation, et `human_decision` vaut `ACCEPTED_ONE_BY_ONE_BY_THE_ARCHITECT`. Le rapport mentionne toutefois honnêtement `assurance=declared-not-authenticated` et `NOT_RECHECKED_OTHER_DOCUMENT`. | Lier les sessions de préremplissage à des **enregistrements serveur** (request/response/document hash) ; interdire la qualification « citation vérifiée » sans document correspondant, séparer attribution déclarative et décision authentifiée, ou rendre l'état impossible à confondre avec une validation probante. |
| **F-03 CONFIRMÉ** | **Majeur** | `iaf/prefill.py:378-400`, surtout **`387`** | Une localisation de pièce jointe inexistante est remplacée par son premier numéro et une citation du **corps** est annoncée comme revérifiée pour la **pièce jointe**. | `/tmp/iaf-audit-location.py` : `location={"attachment": 2}` absente de `units['by_location']`, mais `next(iter(location.values()))=2` pointe vers le corps ; `Pilot.create()` réussit et `quotations_rechecked=AGAINST_DOSSIER_DOCUMENT`. Les emplacements de la véritable pièce jointe incluent la page. | **Supprimer le fallback** sur une valeur de `location` ; imposer une correspondance canonique exacte de l'objet `{attachment, page}` ou du chemin `[2,1]` ; refuser une référence non indexée. Conserver la logique `part` pour les mails et la correspondance exacte adaptée aux documents non-mails. |
| **F-04 CONFIRMÉ** (défaut de frontière de confiance) | **Majeur** | `iaf/assist_call.py:92-110`, `iaf/llm_assist.py:846-862` | Le serveur limite bien les fournisseurs publics à l'étiquette `synthetic`, mais **l'étiquette dans la requête est contrôlée par l'appelant**, sans lien vérifié au contenu. | `/tmp/iaf-audit-classification.py` : faux contenu explicitement synthétique mais marqué comme sensible, classé `synthetic`, `allow_external=True`, et transport **mock**. Sortie : `SECRET_CONTAINED_IN_PROVIDER_PAYLOAD True` et endpoint préparé `https://api.openai.com/v1/responses`. **Aucun appel réseau réel.** | Lier classification, empreinte et source à une session serveur et aux consentements correspondants ; pour la preview démonstrative, n'autoriser les fournisseurs publics que sur des documents de démonstration identifiés et épinglés ; journaliser toute déclassification explicite. Ne pas considérer la seule chaîne `synthetic` comme une garantie de confidentialité. |
| **F-05 CONFIRMÉ** | **Majeur** | `iaf/cfb.py:152-158, 182-192` | Un flux CFB non vide dont le secteur de départ est `ENDOFCHAIN` renvoie silencieusement zéro octet, sans confronter le résultat à la taille déclarée. | `/tmp/iaf-audit-cfb-short.py` : sur la fixture synthétique `.msg`, remplacer l'entrée de départ du flux `Subject` par `0xFFFFFFFE` en conservant `size=68`. `documents.read()` accepte le `.msg` et **perd le sujet**, sans lacune de parsing correspondante ; fichier `/tmp/iaf-cfb-inconsistent-start.msg`. | Exiger `start==ENDOFCHAIN` **uniquement** pour `size==0`; vérifier **exactement** la taille décodable des flux MiniFAT/FAT, y compris les sentinelles ; ajouter ce mutant aux tests négatifs. |
| **F-06 CONFIRMÉ** | **Mineur à majeur** selon la confiance accordée au texte RTF | `iaf/cfb.py:212-256`, surtout `220-221`, `241-242` | Le décompresseur RTF accepte des en-têtes annonçant plus d'octets non compressés que le résultat et retourne un texte partiel au lieu d'échouer. | `/tmp/iaf-audit-lzfu.py` : LZFu avec **CRC valide du payload**, `raw_size` falsifiée à 527 au lieu de 27 : `RETURNED_BYTES 27`, rendu `A design note.` ; `/tmp/iaf-lzfu-inconsistent-size.rtf.bin`. La branche `MELA` retourne elle aussi un payload tronqué sans vérifier l'égalité de taille. | Refuser si le nombre d'octets décodés n'est pas **exactement** `raw_size`; clarifier si la variante MELA exige une vérification de CRC selon la spécification ; garder le plafond de taille existant. **Aucune bombe de décompression n'a été reproduite.** |
| **F-07 CONFIRMÉ** (couverture du garde-fou) | **Mineur** | `tools/check.py:11-36` | Le contrôle de portabilité détecte `io.open` et `codecs.open` mal paramétrés, mais ignore `os.fdopen(...,'w')` et `subprocess.run(text=True)` sans encodage, tout en signalant un `.open('r')` non lié aux fichiers. | `/tmp/iaf-audit-windows-guard.py` exécute la fonction AST sur cinq sources synthétiques : zéro erreur pour `os.fdopen` et `subprocess text=True`, détection pour `io.open`/`codecs.open`, faux positif sur un objet applicatif `.open`. | Étendre le contrôle aux autres points d'entrée texte et au décodage de sorties de sous-processus ; distinguer les méthodes par leur callee plutôt que par le seul nom, et ajouter des tests du garde-fou lui-même. |

### Détails et limites des constats

**F-01 — Cci.** Il faut distinguer explicitement la **présence d'un original confidentiel dans un export intégral** de l'affichage du Cci en clair ou de son envoi au LLM. Le test ne démontre **aucun envoi au fournisseur**. L'absence d'un export expurgé et la possibilité de partager le ZIP avec des tiers créent néanmoins le risque de divulgation ; le README du parseur « Bcc is never read nor shown » ne décrit pas ce canal de sortie.

**F-02 — attribution.** Le format indique lui-même `declared-not-authenticated` ; il serait donc faux de conclure qu'IAF fabrique une **signature cryptographique** ou qu'il authentifie réellement l'architecte. La faiblesse se situe dans **l'acceptation et la redistribution d'une affirmation client** (quote, hash et acceptation déclarée) dépourvue d'origine vérifiable.

**F-03 — localisation.** Il s'agit d'une incohérence plus directe : un statut *« vérifié contre le document »* est produit alors que **l'unité référencée n'existe pas**. Cela peut contaminer la matrice de preuve et les revues aval.

**F-04 — consentement.** `allow_external` est bien exigé et le chemin « restricted » est refusé pour un provider public lorsqu'il est correctement étiqueté. Le test montre un **contournement de la classification par fausse étiquette**, pas un contournement de l'exigence de consentement explicite, et ne contient aucune donnée réelle.

**F-05/F-06 — parseurs.** Ce sont des **défauts de validation/intégrité** sur données malformées, pas des exécutions de code, des corruptions mémoire ou des bombes établies. Les limites de taille et la détection de cycles FAT restent présentes. Les entrées synthétiques ci-dessus démontrent une **acceptation silencieuse** malgré des déclarations incohérentes.

## 3. Vérifications positives et scénarios non reproduits

| Domaine | Contrôle réellement exécuté | Résultat / interprétation |
|---|---|---|
| **Masquage avant LLM** | `/tmp/iaf-audit-redaction.py` : `.eml` synthétique classé `restricted` avec règles de redaction sur `From`, `Subject` et corps | **CONFIRMÉ :** les trois chaînes sensibles sont remplacées dans le texte préparé, Cci est absent et trois marqueurs `[REDACTED]` apparaissent. Cela ne prouve pas l'exhaustivité des règles de masquage, notamment pour des pièces jointes complexes. |
| **MIME sans boundary** | `/tmp/iaf-audit-mime-positive.py` : multipart synthétique sans boundary | **CONFIRMÉ :** rejet `DOCUMENT_TYPE` ; pas de faille constatée sur ce cas. |
| **Nom de pièce jointe malveillant** | Même script : `../../../../secrets.txt` | **CONFIRMÉ :** le nom est réduit à `secrets.txt` ; pas de traversée de chemin constatée. |
| **Ressources distantes HTML** | Même script : HTML `img src=https://example.invalid/test.png` | **CONFIRMÉ :** une candidate visuelle `external=True` est signalée ; aucun téléchargement n'a été lancé. |
| **FAT / MiniFAT / répertoire** | Lecture du code `iaf/cfb.py:63-89, 137-149, 163-180` et tests du dépôt | Détection explicite des secteurs hors plage et des cycles ; **aucun contournement de boucle n'a été reproduit**. Cela ne constitue pas un fuzzing exhaustif. |
| **MIME imbriqué et tailles** | Lecture des limites `MAX_DEPTH=2`, `MAX_ATTACHMENTS=50`, `MAX_ATTACHMENT_TOTAL=30 MiB`, `MAX_MIME_PARTS=500`, `MAX_MIME_NESTING=30`, tests existants | Des garde-fous existent. **Pas de preuve indépendante d'absence de déni de service** sur tous les cas pathologiques ; ajouter fuzzing avec budget temps/mémoire. |
| **Préremplissage hostile** | `prefill.validate` / `check_provenance`, tests ciblés `tests/test_prefill.py` | Question inconnue, doublons et valeur hors contrat sont traités comme refus ; les deux cas **F-02/F-03** restent exploitables au stade persistance. |
| **JS et provenance UI** | `node --check iaf/ui/prefill.js`, inspection de DOM (`textContent`, écouteurs accept/edit/reject), recherche de `innerHTML` | Syntaxe correcte, aucun `innerHTML` dans le module. **Rejeu navigateur des boutons/modifications non effectué** en l'absence de jsdom ; ne pas annoncer une garantie complète. |
| **Documents non-mails** | Suite `unittest` complète | Pas de régression signalée par les tests ; **une preuve exhaustive de compatibilité** (parité sémantique de tous les formats) n'est pas établie. |
| **Entrées source / empreintes** | `tools/check.py`, `tools/build_document_fixtures.py --check`, tests | Validés sur Linux pour le checkout courant ; la preuve d'un comportement Windows natif est absente. |

## 4. Windows v1.31.1 — portée exacte des garanties

**Vérifié** : `.gitattributes` contient `* -text` mais réactive explicitement `text eol=lf` pour `*.py`, `*.json`, `*.md`, `*.yml`, `*.toml`; les deux diffs ont été examinés, les appels textes modifiés indiquent habituellement `encoding='utf-8'` et, en écriture, `newline='\n'`. Les changements `Path.relative_to(root).as_posix()` dans `iaf/knowledge.py` et `tools/qualify.py` stabilisent la forme des clés indépendamment des séparateurs locaux. Les tests Windows **émulés** sont documentés dans `verification/v1.31.1/` mais n'ont **pas** été acceptés comme preuve autonome.

**Non démontré ici / PLAUSIBLE** :

- `* -text` interdit l'autoconversion pour les fichiers sans règle spécifique (`.txt`, `.html`, `.js`, etc.), mais permet de committer de nouveaux fichiers avec des fins de ligne non normalisées ; la promesse « chaque fichier est byte-for-byte comme committé » mérite une précision pour les exceptions `text eol=lf`.
- L'émulation `sitecustomize` ne reproduit pas **`os.sep='\\'`**, la sémantique Windows de `os.replace` lorsque la cible est ouverte, les chemins très longs, la casse, les restrictions de noms, le verrouillage interprocessus `msvcrt`, ni les différences de partage de fichiers. Les modules `iaf/store.py`, `iaf/pilot.py` et les écritures atomiques restent à exercer sur un **véritable** Windows.
- Une migration de stockage contenant des clés historiquement écrites avec `\\` pourrait modifier les clés/hachages si elle réutilise directement des index précédents ; **aucune incompatibilité réelle d'index stocké n'a été reproduite**. Conserver un test de lecture d'un index créé sur Windows antérieur.
- Le script AST du garde-fou a des angles morts **CONFIRMÉS** (F-07), de sorte que son succès ne signifie pas « toutes les opérations texte sont portables ».

## 5. Fusion, fixtures, tests et skips

**Fusion** : le dépôt fourni contient un historique linéaire avec les trois tags et des commits reconstruits ; les références complètes aux deux branches **avant la fusion** ne sont pas présentes. J'ai inspecté les fichiers de conflits signalés (`iaf/llm_assist.py`, `iaf/ui/i18n.js`, `iaf/ui/index.html`) et les nouveaux parcours, mais **ne peux pas certifier qu'aucune fonctionnalité de l'une ou l'autre des branches d'origine a été perdue**. Le succès des tests, la version cohérente (`iaf/__init__.py` et `pyproject.toml` : `1.32.0`) et l'absence de marqueurs de conflit sont des indices, pas une preuve d'équivalence de fusion.

**Fixtures** : la régénération `tools/build_document_fixtures.py --check` passe ; le contrôle global `tools/check.py` vérifie les schémas et les copies empaquetées. Certaines assertions sont comparatives contre des fixtures/golden files maintenues par la même source que le code ; **cela ne constitue pas un oracle indépendant**. La présente revue a introduit des mutations manuelles et des falsifications de provenance précisément pour sortir de ce cercle.

**19 tests ignorés sur l'environnement de cette revue** :

- **6** tests navigateur dépendants de `jsdom` / `JSDOM_PATH`, non disponible ici, incluant les parcours UI prefill, formulaires et visuels.
- **12** tests liés à `ssh-keygen` (signatures / empreintes), exécutable absent de cet environnement.
- **1** contrôle de hash épinglé dans le constructeur de deck : `python-pptx 1.0.2` est présent, mais `xlsxwriter 3.2.9` diffère de la version de référence `3.3.1`. La reproductibilité entre deux exécutions a été exercée ; la comparaison au hash de référence a été ignorée.

La note historique v1.32 indique `skipped=11` sous Python 3.10 ; **ce n'est pas un démenti** du résultat ci-dessus car les dépendances et la version Python diffèrent. Aucun des 19 skips ne doit être transformé en test réussi.

## 6. Vérification des affirmations de documentation

| Affirmation / source | Verdict indépendant |
|---|---|
| `CHANGELOG.md` 1.32 : ingestion `.eml/.msg`, unités d'en-tête et corps | **VÉRIFIÉ** sur les fixtures et code, les tests passent ; `.msg` malformés peuvent toutefois perdre silencieusement des champs (F-05). |
| `CHANGELOG.md:5` : « **Bcc is never read or shown** » | **TROP GÉNÉRAL** : vrai pour les unités affichées et prompts testés ; **faux si compris comme absence totale de Cci dans les exports**, puisqu'il subsiste dans la source originale `input.json` (F-01). |
| `CHANGELOG.md` : redaction avant assistance LLM | **VÉRIFIÉ SUR LE CAS TESTÉ** : header/corps expurgés selon les motifs fournis. Pas de preuve de couverture universelle. |
| `CHANGELOG.md` : questions fermées de préremplissage (43), acceptation humaine requise dans l'UI | **VÉRIFIÉ PARTIELLEMENT** : contrat fermé et boutons UI, mais persistance d'une *provenance déclarée forgée* possible (F-02). |
| `verification/v1.32.0/README.md` : localisation citée puis revérifiée avec index des unités | **INFIRMÉ POUR CERTAINES LOCALISATIONS** : fallback à `next(iter(location.values()))` valide l'unité du corps au lieu d'une pièce jointe (F-03). |
| `verification/v1.32.0/README.md` : 1 287 tests OK | **VÉRIFIÉ INDÉPENDAMMENT** : 1 287, OK ; **19 skips dans cet environnement**, contre 11 rapportés dans l'ancien environnement. |
| `verification/v1.32.0/README.md` : 16 parcours jsdom, 9 tests UI spécifiques, wheel installée | **NON VÉRIFIABLE ICI** sans jsdom/environnement exact ni installation séparée ; ne pas considérer les journaux intégrés comme preuve. |
| `CHANGELOG.md` 1.31.1 : compatibilité Windows corrigée | **PLAUSIBLE, NON PROUVÉE SUR WINDOWS NATIF** : tests Linux et garde-fou passent, mais la simulation cp1252/CRLF ne couvre pas les APIs de fichiers Windows (F-07 et §4). |
| `docs/studio-guide*.md`, `docs/review-workbench*.md` : garanties de validation documentaire / décision humaine | **À NUANCER** lorsque l'entrée JSON peut être forgée : une preuve peut être conservée sans vérification du document/call (F-02) ou avec localisation inexacte (F-03). |
| Code UI `iaf/ui/prefill.js` : absence de `innerHTML` | **VÉRIFIÉ** pour ce module ; **comportements interactifs non rejoués sous jsdom** dans cet environnement. |

## 7. Ordre de remédiation avant une preview partageable

1. **Confidentialité export** : introduire un mode partageable expurgé, tester par canaris (`Bcc`, adresses et autres en-têtes sensibles) sur chaque surface : ZIP, `input.json`, `answer-provenance.json`, rapports, journal et prompts. Faire échouer la CI si le canari apparaît dans un artefact supposé partageable.
2. **Provenance côté serveur** : dériver les identifiants de session, empreintes et validations d'une source conservée et des réponses effectivement vérifiées ; séparer décisions déclarées / authentifiées ; interdire le statut *QUOTE_PRESENT* sur une source absente.
3. **Références strictes** : supprimer le fallback d'emplacement en `prefill.generation_record`, y compris pour les chemins d'attachements imbriqués ; ajouter un test attestant qu'une citation du corps ne valide jamais une pièce jointe.
4. **Classification/consentement** : contrôler au serveur un lien entre source, empreinte, classification et consentement avant toute tentative de transport public ; maintenir une preview **synthetic-only** établie sur jeu de fixtures.
5. **Parseurs d'entrée** : refuser les tailles CFB/RTF incohérentes et enrichir le corpus de mutants FAT/MiniFAT/MIME et RTF avec bornes de ressources ; maintenir les tests négatifs en CI.
6. **Vérification multiplateforme** : exécuter CI sur Windows natif, enrichir `tools/check.py` et ses tests, puis vérifier la compatibilité des chemins/index anciens.
7. **Rejeu UI et fusion** : refaire les parcours jsdom (accept, édition, rejet, override et rechargement), puis comparer réellement les deux arbres de branches source si leurs commits initiaux sont fournis.

**Verdict motivé :** les 1 287 tests constituent une base technique réelle ; plusieurs garde-fous positifs fonctionnent. Mais **les invariants de confidentialité d'un export partageable et de provenance vérifiable ne tiennent pas** dans des scénarios courts et reproductibles. **Ne pas publier comme preview multi-utilisateur/partageable avant correctifs F-01 à F-04 et F-05.** Une exploration **locale sur données fictives**, explicitement non certifiée, reste envisageable avec la v1.32.

---

### Reproduction depuis le kit de preuves

Depuis la racine d'un clone `v1.32.0`, extraire le kit dans un répertoire temporaire, puis :

```sh
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=.
python3 /tmp/iaf-audit-bcc.py
python3 /tmp/iaf-audit-forged.py
python3 /tmp/iaf-audit-location.py
python3 /tmp/iaf-audit-classification.py      # transport mock : aucun réseau
python3 /tmp/iaf-audit-cfb-short.py
python3 /tmp/iaf-audit-lzfu.py
python3 /tmp/iaf-audit-redaction.py
python3 /tmp/iaf-audit-mime-positive.py
python3 /tmp/iaf-audit-windows-guard.py
```

Les fichiers binaires de test créés par ces scripts (`/tmp/iaf-*.eml`, `/tmp/iaf-*.msg`, `/tmp/iaf-*.rtf.bin`) sont synthétiques. Il n'est nécessaire d'utiliser ni identifiant API réel, ni internet, ni données utilisateur, ni documents d'entreprise.
