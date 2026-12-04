COUNTER-REVIEW — IAF Studio v1.32.1
Date : 18 novembre 2026
Source contrôlée : IAF-v1.32.1-counter-review.zip ; SHA-256 complet 295db17b58324ff4d7cbbb6a4eebbbb6a45e162e8283b3f6bdd9457091c70a9e.
Référence analysée : tag Git v1.32.1, comparé à v1.32.0 dans le bundle fourni.
Environnement : Linux, Python local, sans réseau. Tests et mutations synthétiques, code du dépôt laissé inchangé.
Preuves : scripts autonomes sous COUNTER-REPRODUCTIONS.zip ; toutes les commandes sont à exécuter depuis la racine du dépôt restauré avec PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=..
Résumé exécutif — 5 lignes
1. VERDICT : PAS PUBLIABLE en preview partageable : F-01 conserve une fuite Cci reproductible sur un .msg malformé mais accepté, et F-03 accepte une localisation visuelle inexistante.
2. Le correctif traite les repros historiques les plus simples, mais les promesses absolues de suppression du Cci et de correspondance exacte de toutes les localisations sont fausses.
3. tools/check.py réussit, et la campagne indépendante donne 1 330 tests exécutés, OK, 19 ignorés ; ce résultat ne valide pas les propriétés de sécurité absentes des tests.
4. F-07 n'est que partiellement corrigé : le garde-fou détecte davantage d'appels texte, mais laisse passer des alias d'import et des points d'entrée tempfile.
5. Aucun dépôt GitHub n'a été créé, aucune release publiée et aucun push effectué : la condition de publication exige sept correctifs complets et aucun nouveau constat majeur/bloquant.
1. Provenance et commandes de contrôle
La nouvelle archive a été vérifiée avant toute restauration, puis son bundle autonome a été cloné sous /tmp/iaf-v1321-counter/iaf-review. Les tags v1.31.0, v1.31.1, v1.32.0 et v1.32.1 sont présents. Le dernier commit du bundle se présente comme e22c930 (message : v1.32.1 (original commit 1b7535e)). Il ne faut pas confondre le commit reconstruit avec son équivalent historique original.
sha256sum IAF-v1.32.1-counter-review.zip
unzip IAF-v1.32.1-counter-review.zip
 git clone iaf-studio-review.bundle iaf-review
cd iaf-review
git diff --stat v1.32.0..v1.32.1
git diff --check v1.32.0..v1.32.1
PYTHONDONTWRITEBYTECODE=1 python3 tools/check.py
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 -m unittest discover -s tests -q
Diff : 109 fichiers, 3 154 insertions, 197 suppressions. Contrôle source : Source syntax, whitespace, platform-neutral text I/O, schemas and packaged fixtures: valid. Unittest : Ran 1330 tests in 362.205s — OK (skipped=19) ; code de sortie 0. Arbre Git restauré : propre après l'audit (git status --porcelain sans sortie).

Les scripts conservés sous /tmp ont été écrits ou adaptés pour cette contre-revue. Les scripts du répertoire verification/ et les résultats publiés dans le dépôt n'ont pas servi d'oracle. Les anciennes reproductions de notre audit v1.32.0 ont été relancées à titre comparatif ; les nouvelles variantes indépendantes sont fournies avec le présent rapport. Le contrôle documentaire est limité aux affirmations examinées ci-dessous ; il ne s'agit pas d'une certification formelle de tous les formats MIME/CFB.
2. État des sept corrections F-01 à F-07
Constat	Verdict	Preuve indépendante et conséquence
F-01 — Cci dans les fichiers et exports	PARTIELLEMENT CORRIGÉ	Les cas EML avec bCc, espaces avant :, champs pliés, CRLF/LF mélangés, mots encodés RFC 2047 et pièces jointes base64 irrégulières sont expurgés ; le ZIP Design ne contient pas le canari dans ces cas (01_bcc_variants.py). Mais un .msg synthétique avec PR_TRANSPORT_MESSAGE_HEADERS contenant des séparateurs CR seuls conserve le Cci, et Pilot.create() l'exporte (01_msg_cr_only.py) : voir CR-01. L'ancien repro simple affiche BCC_in_export_input_source_base64_decoded False.
F-02 — provenance forgée	CORRIGÉ sur les cas reproduits	L'ancien faux dossier est refusé avec PROVENANCE_DOCUMENT_MISMATCH. Un request_sha256 arbitraire sur le bon document est refusé avec PROVENANCE_REQUEST_MISMATCH. Une réponse collée n'est pas attestée : response_assurance=pasted-response-not-verified, décision humaine explicitement declared-by-the-user-in-this-tool-not-authenticated dans answer-provenance.json ; la notice de DESIGN.md explique ces limites en langage naturel (02_pasted_provenance.py). Les fichiers llm-prepared restent des enregistrements de confiance locale, pas des preuves cryptographiquement authentifiées contre un acteur ayant les droits d'écriture sur le répertoire serveur.
F-03 — vérification d'emplacements exacts	PARTIELLEMENT CORRIGÉ	Les emplacements texte inexistants ({ "attachment": 2 } sans page), mauvais types (true, "2", liste vide), clé supplémentaire et chemin imbriqué non indexé sont refusés ; l'ancien scénario de repli échoue. Mais une transcription visuelle slide: 999 absente du document ODP est acceptée avec quotations_rechecked=AGAINST_DOSSIER_DOCUMENT malgré image_check=NOT_RECHECKED_NOT_AN_EMBEDDED_IMAGE (03_visual_location.py) : voir CR-02.
F-04 — classification avant appel LLM	CORRIGÉ sur la frontière de requête testée	Sans enregistrement de préparation : ASSIST_NOT_PREPARED; après préparation : classification liée à l'enregistrement ; si on altère la classification de la requête : CLASSIFICATION_MISMATCH (04_classification_replay.py). Limite voulue et documentée : hors dossier enregistré, la classification au moment de la préparation reste déclarative, sans inspection du caractère confidentiel du contenu ; la CLI conserve également cette confiance déclarative. Aucun appel au réseau n'a été effectué.
F-05 — chaînes CFB tronquées	CORRIGÉ pour l'ancienne faille	Le mutant de flux non vide dont le secteur de départ est ENDOFCHAIN provoque désormais un FrameworkError DOCUMENT_TYPE, et non une acceptation silencieuse (iaf-audit-cfb-short.py). Un fuzzing déterministe borné sur 180 mutants d'un .msg synthétique a produit 86 rejets structurés, 94 acceptations et aucune exception non structurée, avec moins de 3 ms par mutant (05_cfb_fuzz.py). Ce résultat ne prouve pas la sûreté de tous les fichiers CFB malformés.
F-06 — LZFu/MELA incohérents	CORRIGÉ pour l'ancienne faille	Une taille RTF déclarée supérieure au texte décodé renvoie désormais None, y compris la reproduction LZFu initiale ; code avec vérification de taille exacte et de CRC MELA. Aucun déni de service ni CRC contourné confirmé dans les échantillons examinés (iaf-audit-lzfu.py).
F-07 — garde-fou Windows	PARTIELLEMENT CORRIGÉ	tools/text_io_guard.py détecte maintenant os.fdopen, io.open, codecs.open et subprocess.run(..., text=True) avec import direct ; mais ne détecte pas from subprocess import run, import subprocess as sp, import os as filesystem; filesystem.fdopen(...), ni tempfile.NamedTemporaryFile(mode='w') sans encodage (07_windows_guard_aliases.py) : voir CR-03. Le test _utf8_pipes simule un flux cp1252, sans démontrer le comportement sur un vrai Windows.


Attention à la terminologie : « corrigé sur les cas reproduits » ne signifie ni preuve de sûreté exhaustive ni conformité d'un traitement de données réel. Les constats partiels constituent des écarts effectifs au contrat de sécurité ou de provenance revendiqué, pas seulement des tests manquants.
3. Nouveaux constats — sévérité décroissante
ID / État	Sévérité	Fichier:ligne	Constat en une phrase	Scénario concret / preuve reproductible	Correction proposée
CR-01 — CONFIRMÉ	BLOQUANT pour la preview partageable	iaf/email_documents.py:368-394 (_transport_scrub, surtout 380), iaf/pilot.py:147-161, 385-405	Un en-tête Cci présent dans le flux de transport d'un Outlook .msg avec fins de ligne CR seules échappe au nettoyage et reste dans le ZIP exporté.	01_msg_cr_only.py construit sans donnée réelle un MSG avec Bcc: CR_ONLY_BCC_SECRET_7319 en UTF-16LE. Sortie : BCC_REMOVED_FLAG False, SANITIZED_BCC_PRESENT True, PROJECT_CREATED True EXPORT_BCC_PRESENT True.	Parser les séparateurs de lignes CRLF, LF et CR dans les en-têtes de transport, ou refuser systématiquement un en-tête dont le séparateur ne peut être traité avec certitude. Ajouter un canari end-to-end ciblant ce format.
CR-02 — CONFIRMÉ	MAJEUR (intégrité de preuve)	iaf/prefill.py:391-419, 431-449	Le chemin visuel de unit_for accepte un numéro de diapositive positif sans vérifier qu'il existe dans l'index ; une provenance peut ensuite annoncer la revérification du document.	03_visual_location.py crée un dossier avec un ODP synthétique dont les unités sont [1,3], mais une réponse acceptée cite {"slide":999,"image":"img-test","image_sha256":"000…"}. Sortie : unit_for_unindexed_image 999, ACCEPTED True, quotations_rechecked AGAINST_DOSSIER_DOCUMENT, et image_check NOT_RECHECKED_NOT_AN_EMBEDDED_IMAGE. Une confirmation humaine est déclarée, mais ni l'emplacement ni l'image ne sont réellement vérifiés.	Exiger l'existence de l'unité citée et le lien entre image, empreinte et emplacement ; pour un rendu que l'on ne peut pas reconstruire, conserver un statut non vérifié, sans quotations_rechecked=AGAINST_DOSSIER_DOCUMENT.
CR-03 — CONFIRMÉ	MINEUR (portabilité)	tools/text_io_guard.py:36-73	Le garde-fou reste contournable par alias d'import et omissions du module tempfile.	07_windows_guard_aliases.py : subprocess.run(..., text=True) direct est signalé, alors que from subprocess import run; run(...,text=True) et import subprocess as sp; sp.run(...,text=True) retournent errors=[] ; idem pour import os as filesystem et tempfile.NamedTemporaryFile(mode='w').	Suivre les alias importés dans l'AST ; couvrir les fabriques de fichiers temporaires texte et leurs paramètres ; maintenir des tests négatifs avec alias.


Observation complémentaire non érigée en faille de sécurité : un fichier CFB synthétique tronqué de 1, 15, 127 ou 256 octets en fin de fichier est encore accepté par le lecteur (05_cfb_fuzz.py). Le dernier secteur est parfois partiellement manquant mais peut ne contenir que du bourrage inutilisé ; aucune perte de donnée utile n'a été démontrée. La documentation qui revendique le refus de tout CFB malformé devrait préciser cette tolérance, ou le parser devrait exiger des secteurs complets.
4. Sécurité, confidentialité et essais négatifs
Email / Cci
- Positifs vérifiés : casse mixte bCc, espace/tabulation avant deux-points, en-tête plié, CRLF + LF, valeur RFC 2047 et pièce jointe EML base64 à longueurs de lignes irrégulières. Tous retirent le canari et sont idempotents dans les cas vérifiés (01_bcc_variants.py).
- Échec confirmé : .msg avec PR_TRANSPORT_MESSAGE_HEADERS séparé par CR seulement. Le Cci demeure dans la source, dans l'enregistrement Design et dans l'export ZIP, même si les vues ordinaires ne l'affichent pas (01_msg_cr_only.py).
- Cas négatif refusé : .eml à séparateurs CR seuls est classé contenu non conforme à l'extension et refusé par Pilot.create (01_eml_cr_only.py) ; ne pas confondre ce rejet avec le cas .msg accepté.
- Aucun transfert externe, téléchargement distant, document client ou appel LLM réel n'a été utilisé. Les cas .msg avec propriétés nommées arbitraires et certains schémas MIME hostiles ne font pas l'objet d'une garantie exhaustive après cette revue.
Préremplissage / provenance / classification
- Les anciens request_sha256 et document_sha256 inventés ne permettent plus d'obtenir les attestations précédentes. Un vrai document du dossier et une requête liée à celui-ci sont exigés.
- Une réponse collée peut porter un response_sha256 déclaré mais arbitraire, à condition d'être expressément étiquetée pasted-response-not-verified ; le rapport exporté explique en langage naturel « declared, not authenticated » et « a pasted model response cannot be verified ». Cela n'est pas présenté comme une authentification du LLM ou de l'architecte.
- La faiblesse CR-02 concerne la localisation visuelle, pas la validation de la présence d'une citation textuelle classique dans un e-mail.
- L'enregistrement llm-prepared fait autorité pour l'appel serveur ; sans lui, le transport mock n'est pas déclenché. La classification demeure déclarative au moment de la préparation hors dossier lié, ce que la documentation indique. Un fichier d'enregistrement local n'est pas une preuve cryptographique contre quelqu'un disposant déjà des droits d'écriture sur le stockage serveur.
CFB / RTF / Windows
- Les 180 mutations bornées du MSG synthétique n'ont produit aucune exception hors FrameworkError ; durée maximale observée : environ 0,003 seconde par mutant. Les 94 mutants acceptés ne signifient pas qu'ils sont tous bien formés ; plusieurs sont des mutations de bourrage ou d'octets inactifs.
- L'ancien mutant F-05 est refusé, le mutant de taille LZFu est refusé ; un fuzzing exhaustif par propriétés de protocole et sous véritable Windows n'a pas été exécuté.
- La simulation cp1252/CRLF n'émule ni os.sep, ni les noms réservés, ni les verrous/`os.replace` sur fichiers ouverts, ni les consoles Windows natives. Les résultats CI Windows revendiqués dans le dépôt ne sont pas une preuve indépendante ici.
5. Suite de tests et tests ignorés
Résultat réellement obtenu : PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 -m unittest discover -s tests -q → Ran 1330 tests in 362.205s, OK (skipped=19), exit code 0. Contrôle source : tools/check.py exit code 0. Diff : git diff --check sans erreur. Répertoire Git : pas de fichier suivi modifié.

Les 19 ignorés s'expliquent par la configuration de cet environnement, d'après les tests et conditions d'exécution :
- 6 tests navigateur nécessitant JSDOM_PATH et Node/jsdom ; la variable n'est pas configurée ici.
- 12 tests de signatures et vérifications utilisant ssh-keygen, exécutable absent de cet environnement.
- 1 test de comparaison à une empreinte de deck épinglée à une version spécifique de la toolchain (la reproduction déterministe peut s'exécuter, mais le pin exact n'est pas comparable quand les versions diffèrent).
Ce décompte est celui observé dans ce runner ; ne pas reprendre les nombres de skips (7 ou 11) d'autres runners comme s'ils étaient ceux de ce contrôle. Les tests ignorés ne sont pas des tests passés.
6. Contrôle des affirmations de documentation
Source et affirmation	Statut	Vérification
CHANGELOG.md v1.32.1 : les sept constats sont corrigés	FAUX au sens de la garantie annoncée	CR-01 subsiste sur une entrée MSG acceptée ; CR-02 conserve une localisation visuelle invalide ; CR-03 confirme des trous dans le garde-fou.
iaf/email_documents.py et CHANGELOG.md : Bcc retiré avant tout stockage et export, ou refus s'il ne peut pas être retiré	FAUX sans restriction au corpus de test	01_msg_cr_only.py reproduit un export contenant le canari Cci.
CHANGELOG.md F-02 : document et requête liés, réponse collée non vérifiée	VÉRIFIÉ pour les cas construits	Faux hash de requête refusé ; pasted-response-not-verified et declared-by-the-user-in-this-tool-not-authenticated dans la provenance exportée.
CHANGELOG.md F-03 : correspondance exacte de chaque emplacement	FAUX pour les transcriptions visuelles	03_visual_location.py : slide 999 absent, accepté.
CHANGELOG.md F-04 : requête non préparée et classification modifiée refusées par le serveur	VÉRIFIÉ dans le test sans réseau	04_classification_replay.py : ASSIST_NOT_PREPARED et CLASSIFICATION_MISMATCH.
CHANGELOG.md F-05 et F-06 : tailles et chaînes vérifiées pour les anciennes variantes	VÉRIFIÉ sur les reproductions ciblées	Ancienne entrée F-05 refusée ; anciennes incohérences LZFu/MELA refusées. Exhaustivité non démontrée.
CHANGELOG.md F-07 : contrôle os.fdopen, io.open, codecs.open, Path.open, subprocess	VÉRIFIÉ pour noms directs ; INCOMPLET pour les alias	07_windows_guard_aliases.py.
verification/v1.32.1/README.md : tests 1330 OK	VÉRIFIÉ indépendamment sur ce runner	1330 tests, aucun échec ; 19 ignorés ici.
verification/v1.32.1/README.md : 23/23 tâches CI, runs Windows émulés et 16 parcours navigateur	INVÉRIFIABLE dans cette session	Les logs/fichiers du dépôt ne sont pas des preuves indépendantes ; aucun Windows natif, jsdom ni GitHub Actions n'a été lancé ici.
docs/studio-guide*.md, docs/review-workbench*.md, docs/llm-assisted-review*.md : modèle consultatif, classification déclarative, consentement par appel	Globalement cohérent avec les chemins vérifiés	Les avertissements de classification sont présents et les appels serveur non préparés sont refusés. Ne pas confondre avec une détection des documents confidentiels.


7. Publication
État : NON PUBLIÉ.
Condition imposée	Résultat
F-01 à F-07 tous CORRIGÉS	NON — F-01, F-03 et F-07 sont partiellement corrigés
Aucun nouveau constat confirmé bloquant ou majeur	NON — CR-01 bloquant et CR-02 majeur
tools/check.py et tests passent	OUI — 1330 tests OK, 19 ignorés


Décision : publication interdite selon les critères du demandeur. Aucun dépôt public integration-design-studio créé ; aucun commit initial, tag, push ou GitHub Release généré. URL de dépôt : aucune. URL de release : aucune. SHA du commit de publication : aucun. Statut GitHub Actions : non applicable, aucun premier run.

La condition préalable n'étant pas remplie, les étapes de licence Apache-2.0, README et nettoyage de l'arbre public n'ont pas été engagées. La vérification approfondie de secrets et chemins personnels dans un arbre public final serait requise après correction et avant toute publication ; elle n'a pas été présentée comme accomplie.
8. Recommandations de correction ciblées
1. Ajouter au scrubbing de transport .msg les fins de ligne CR seules (avec fail-closed sur variantes inconnues), puis tester tous les chemins stockage/export et double import.
2. Pour les transcriptions visuelles, vérifier l'existence de la page/diapositive et le rattachement à l'image réellement présente ; distinguer revue humaine déclarée et vérification automatique de la preuve.
3. Ajouter une résolution des alias d'import au garde-fou Windows et des tests tempfile/subprocess, sans considérer cet AST comme une preuve de portabilité Windows native.
4. Rejouer la campagne complète sur une version figée, puis seulement réexaminer la publication publique et le test GitHub Actions windows-latest 3.10/3.12.
Périmètre de preuve : les scripts joints ont été exécutés localement avec des contenus synthétiques, sans requête réseau. Les scénarios non reproduits ne sont pas présentés comme des vulnérabilités avérées. Le rapport n'a fait l'objet d'aucune modification du dépôt sous audit.