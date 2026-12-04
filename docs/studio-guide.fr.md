
[English version](studio-guide.md) · [Index de la documentation (anglais)](README.md)

> **Depuis la v1.23 : un seul outil, deux portes d'entrée** ([ADR-033](decisions/ADR-033.fr.md)).
> - **Concevoir** part d'un besoin : c'est le parcours décrit ci-dessous.
> - **Revoir un design** part du document qu'une équipe présente : c'est l'atelier `/review` ([guide](review-workbench.fr.md)).
>
> La liste **Mes dossiers** réunit les deux. **Soumettre à revue** ouvre une revue préremplie avec le besoin et les alternatives du dossier conçu. Il reste à importer le document présenté et à relier les critères aux contrôles. Inversement, **Repartir en conception**, sur une revue, crée un dossier de conception à partir de son besoin ; ce que la revue ne dit pas devient une inconnue. Chaque passerelle est épinglée à la version source et revérifiée. Aucune décision ne passe d'un dossier à l'autre.

# IAF Studio 1.1.0 — guide utilisateur

## Démarrage en quelques minutes

Extraire le projet, installer Python 3.10 ou supérieur si nécessaire, puis ouvrir
un terminal dans ce dossier et lancer `python -m iaf app --open`.
Sur macOS/Linux : `python3 -m iaf app --open`. Sous Windows : `py -3 -m iaf app --open`.
Les lanceurs fournis évitent de saisir la commande. Leur fonctionnement sur Windows
et macOS n’a pas été testé dans cette livraison ; Linux/Python 3.12 a été exécuté.

Le navigateur ouvre une adresse locale. Si l’ouverture automatique n’est pas
possible, recopier l’URL affichée par le terminal. Garder ce terminal ouvert.
`Ctrl+C` arrête le serveur ; les projets enregistrés restent sur disque.
Le port est libre par défaut ; `--port 8080` permet de le fixer.

Le répertoire par défaut est `IAF-projects` dans votre dossier utilisateur.
`--root /chemin/mes-projets` sélectionne un autre espace. Une autre personne ayant
accès au même compte OS peut accéder à cet espace : ce n’est pas un outil partagé.

## Parcours

1. Explorer d’abord le cas synthétique, ou créer un dossier vierge.
2. Dans Besoin, exprimer le résultat métier, les systèmes, l’objet, l’acceptation,
   le délai et le volume. Proposer un des deux patrons ; le choix reste humain.
3. Dans Garanties, expliciter timeouts, tentatives, corrélation, réconciliation,
   doublons, sécurité, exploitation, capacité et mise en service. Une inconnue peut
   rester vide, mais elle empêche l’approbation si elle est obligatoire.
4. Dans Contrats, fournir le contrat d’entrée et au moins un exemple valide et
   un exemple de rejet attendu. Si une transformation est requise, décrire le mapping,
   son propriétaire, le contrat cible et les sorties attendues des exemples valides.
5. Enregistrer pour préparer le design. L’outil propose les étapes et compare les
   deux patrons ; les critères restent explicitement incertains sans qualification.
6. Dans Design, examiner le chemin, les exigences et les scénarios illustratifs.
7. Dans Revue, corriger les échecs déterministes, justifier chaque arbitrage humain,
   choisir reporter/rejeter/approuver, donner une justification globale puis confirmer.
8. Modifier le besoin et enregistrer crée une nouvelle version et une nouvelle revue.
   L’ancienne décision reste archivée et ne s’applique pas automatiquement à la nouvelle.
9. Exporter le dossier pour revue, archivage ou échange.

Les changements non enregistrés sont signalés. Enregistrer avant de décider ;
le serveur refuse une décision visant une autre revue exacte. L’interface laisse
consulter le dernier design enregistré pendant l’édition du formulaire.

`Draft` signifie que le besoin de base est incomplet. `Blocked` indique au moins
un échec bloquant. `Partial` signale des informations ou arbitrages à compléter.
Les contrôles satisfaits ne deviennent pas une preuve de fonctionnement réel.
La décision est affichée séparément du résultat historique de la validation.

## Documents sources

Le document source facultatif du besoin accepte tous les formats de spécification courants (v1.31), 8 Mio maximum,
la limite d'une source de revue (64 Mio après décompression DOCX). Le type est détecté d'après le **contenu** : un fichier dont l'extension annonce un
autre type est refusé (`DOCUMENT_FORMAT`), de même que les anciens fichiers Office binaires (`.doc`, `.ppt`, `.xls`) et
ceux qui contiennent des macros. Les DTD et entités XML sont refusées, rien n'est exécuté et aucune ressource n'est
récupérée ; aucune OCR n'est effectuée.

### Documents pris en charge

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
| E-mail (RFC 5322 / MIME) | `.eml` | `part` 1 (en-têtes), `part` 2 (corps) ; chaque pièce jointe comme un document à part entière (`attachment` + sa propre clé d'unité) | From, To, Cc, Date, Subject (RFC 2047 décodé) comme données du document ; le corps text/plain, sinon le corps text/html via le lecteur HTML ; jeu de caractères déclaré, sinon UTF-8 puis Windows-1252 | Bcc retiré à l'entrée, avant tout stockage (`bcc_removed_at_intake`) : jamais stocké, affiché, exporté ni envoyé ; autres champs d'en-tête (comptés), corps alternatifs, images distantes (jamais récupérées ; les images `cid:` sont des candidates visuelles) ; parties chiffrées (S/MIME, PGP) non lues ; signatures signalées, **non vérifiées** |
| Message Outlook | `.msg` | comme `.eml` | objet, expéditeur, To, Cc (affichage), date (envoi ou remise, UTC) ; corps texte, sinon HTML, sinon RTF compressé rendu en texte (cas courant) ; pièces jointes par valeur et messages incorporés | Bcc retiré à l'entrée, avant tout stockage (`bcc_removed_at_intake`) : jamais stocké, affiché, exporté ni envoyé (Bcc affiché, destinataires Bcc, Bcc des en-têtes de transport, écrasés sur place) ; détail des destinataires, objets OLE et pièces jointes par référence (listés, non lus) ; un corps RTF illisible est `rtf_not_read` ; contenu S/MIME non lu |

**Messages électroniques** (v1.32). Un `.eml` est reconnu à son bloc d'en-têtes (From, et Date, Message-ID ou
MIME-Version), jamais à son nom : un `.eml` sans ces en-têtes, ou un `.txt` qui contient un e-mail, est refusé comme
discordance. Un `.msg` est un fichier composé OLE2 lu par un petit lecteur de la bibliothèque standard aux limites strictes
(chaînes de secteurs vérifiées contre les boucles et les débordements, tailles du répertoire et des flux bornées) ; un
fichier composé sans flux de propriétés Outlook est refusé. Chaque pièce jointe est lue par la même ingestion comme un
sous-document à part entière (son type vérifié sur son contenu), sur deux niveaux au plus (une pièce jointe d'un e-mail
joint), 50 pièces jointes au plus par message, 8 Mio chacune et 30 Mio au total ; les règles anti-bombe ZIP s'appliquent aux
pièces jointes Office. Une pièce jointe illisible est listée avec sa raison (`PICTURE`, `TYPE_MISMATCH`, `DEPTH_LIMIT`,
`SIZE_LIMIT`, `UNSUPPORTED_TYPE`, `OLE_OBJECT`, `BY_REFERENCE`...). Une citation désigne une unité d'une pièce jointe par
son numéro et cette unité : `{"attachment": 2, "page": 3, "kind": "text", "quote": "..."}` (rapport : *pièce jointe 2,
page 3*) ; une pièce jointe d'un e-mail joint est `{"attachment": [2, 1], ...}`.

**Les adresses électroniques sont des données du document.** Les champs d'en-tête et le corps suivent la classification du
dossier comme tout autre contenu de la source (un dossier `synthetic` ne doit pas contenir d'adresses réelles) ; le
chemin LLM garde ses règles de consentement (fournisseurs publics : documents synthétiques uniquement), et les motifs de
masquage d'une requête LLM s'appliquent au texte des en-têtes et du corps comme à toute unité. Une signature n'est jamais
vérifiée : sa présence ne prouve rien sur l'expéditeur.

Le Studio affiche le texte extrait avec l'emplacement de chaque unité (`[sheet 1 — Interfaces]`, `row 2: ...`) et, sous
le champ de fichier, ce qui n'a pas été lu (unités avec des lacunes, lacunes du document entier, contenu actif, décodage
Windows-1252). TXT, Markdown UTF-8 et DOCX répondent exactement comme avant. Comme avant, **rien n'est reporté dans le
besoin** : le fichier demeure une source, ses faits doivent être saisis et confirmés dans le besoin (ou proposés par le
pré-remplissage optionnel ci-dessous et acceptés un par un). Son contenu est
conservé dans les entrées et snapshots du dossier. Ne pas y placer de secrets.

**Importer depuis un lien** (sur option) : lorsque l'application est démarrée avec `iaf app --allow-downloads`, le
besoin propose aussi une URL https (ou une page Confluence, voir `review-workbench.fr.md`, *Autres formats de document
et import depuis un lien*). Chaque téléchargement exige son propre consentement, qui nomme l'hôte et la classification
du dossier ; le document est épinglé par son SHA-256 et la génération du dossier conserve `source-download.json` (URL,
heure, hôte, consentement).

## Pré-remplir le besoin depuis un document (v1.32)

Après l'import d'un document, le besoin propose **Proposer des réponses avec le LLM**. L'architecte reste l'auteur du
besoin : l'outil ne remplit jamais une réponse en silence.

1. **Préparer** (sans réseau) : le Studio construit une requête `prefill` bornée à partir de l'index du document (unités
   avec leur clé d'emplacement, comme l'`extract` de l'atelier de revue), avec la liste fermée des questions auxquelles
   elle peut répondre et leurs valeurs autorisées : objectif, systèmes émetteur et récepteur, objet métier, critère de
   succès, résultat immédiat, transformation, délai, pic, idempotence, les cinq questions de patron (`fan_out`,
   `batch_files`, `multi_step`, `compensation_possible`, `system_composition`) et les contrôles de référence des patrons
   du catalogue (`pattern_facts`). Le contrat et le patron proposé ne sont jamais demandés. Le document est encadré
   entre des délimiteurs à nonce et balayé à la recherche de formulations d'injection (simple signal). Copiez le prompt
   dans un outil LLM autorisé pour la classification et collez sa réponse JSON, ou, lorsque l'application tourne avec
   `iaf app --allow-llm-calls`, laissez le serveur local appeler le modèle : le fournisseur et l'hôte qui reçoivent la
   requête sont affichés, chaque appel exige son propre consentement, les fournisseurs publics n'acceptent que des
   documents synthétiques (mêmes garde-fous que `llm-assist-call`).
2. **Vérifier** : la réponse doit être épinglée à la requête. Chaque proposition affiche la question, la valeur
   proposée, la citation avec son emplacement (`section 1`, `page 2`...), l'état de la citation et la confiance. Une
   citation qui n'est pas une sous-chaîne exacte d'une unité citée est `QUOTE_NOT_FOUND` ; une proposition pour une
   question inconnue ou avec une valeur hors des valeurs autorisées est refusée et listée ; une question sans
   proposition reste inconnue (jamais de valeur par défaut).
3. **Décider, une par une** : **Accepter** remplit le champ (marqué *depuis le document, acceptée*), **Modifier**
   accepte une valeur corrigée, **Rejeter** laisse la réponse inchangée et est consigné. Une proposition
   `QUOTE_NOT_FOUND` ne peut être acceptée qu'après avoir coché un passage outre explicite, qui est enregistré. Un
   contrôle de référence d'un patron s'accepte une fois ce patron choisi. Modifier à la main une réponse acceptée retire
   sa marque et son attribution.
4. **Enregistrer** comme d'habitude : rien n'est enregistré avant. L'entrée porte alors `answer_provenance` (nom et
   SHA-256 du document, SHA-256 de la requête et de la réponse, identifiant d'appel, chaque réponse acceptée ou modifiée
   avec sa citation, son emplacement, son état, sa confiance et son passage outre, et les propositions rejetées). Le
   serveur vérifie que chaque réponse attribuée porte toujours sa valeur acceptée et (v1.32.x, revue F-02/F-03) refuse
   une session qui ne nomme pas le document enregistré avec le dossier (`PROVENANCE_DOCUMENT_MISMATCH`), dont la requête
   n'est pas celle que ce serveur construit ou a préparée pour ce document (`PROVENANCE_REQUEST_MISMATCH`), ou dont
   l'emplacement n'est pas exactement une unité de l'index du document (`PROVENANCE_LOCATION_UNKNOWN` ; une unité de
   courriel est citée par son emplacement complet, par ex. `{"attachment": [2, 1], "page": 3}`, un autre document par
   son type d'unité et son numéro). Chaque citation marquée comme trouvée est revérifiée à cet emplacement. Un appel
   côté serveur est lu dans le magasin du serveur (`llm-calls/<id>`, mêmes SHA-256 de requête et de réponse :
   `response_assurance: server-call-record-matched`) ; une réponse collée ne peut pas être vérifiée et est enregistrée
   comme `pasted-response-not-verified`. Les décisions sont déclarées par l'utilisateur dans cet outil, non
   authentifiées (`human_decision_assurance`). Importer un autre document retire la provenance du précédent (les
   réponses restent, comme saisies à la main). La génération conserve `answer-provenance.json`, exporté avec le dossier
   et résumé dans `DESIGN.md`. Un dossier qui n'utilise pas le pré-remplissage est inchangé.

La ligne de commande offre la même opération : `iaf llm-assist-prepare --op prefill --source DOC --output DIR`
(`--redact`, `--visuals embedded|rendered`, `--source-url` comme pour `extract`), puis `llm-assist-import` ou
`llm-assist-call` ; l'import écrit `PROPOSALS.json`, `PROPOSALS.md` et `prefill-review.json`, où chaque proposition est
`PENDING`. Les propositions lues dans des images sont `LLM_TRANSCRIBED_REVIEW_REQUIRED` et exigent une confirmation de
transcription enregistrée.

## Contrats pris en charge

Il s’agit d’un sous-ensemble fermé, pas d’une implémentation générale de JSON Schema.
Chaque nœud exige un unique `type` : object, array, string, integer, number, boolean ou null.

| Type | Contraintes prises en charge |
|---|---|
| Tous | enum non vide, const ; annotations textuelles $schema, $id, title, description |
| object | properties, required (champs déclarés), additionalProperties booléen |
| array | items unique obligatoire, minItems, maxItems |
| string | minLength, maxLength, pattern restreint, format date ou date-time |
| integer / number | minimum, maximum |

Les contraintes affectées au mauvais type et les mots-clés inconnus sont refusés.
`$ref`, anyOf, oneOf, allOf, tuples et schémas distants ne sont pas résolus.
Profondeur maximale 24. Les expressions régulières sont limitées à 120 caractères,
sans groupes, alternatives, références arrière ni plusieurs quantificateurs.
Date : YYYY-MM-DD ; date-time : YYYY-MM-DDTHH:MM:SS avec fraction facultative et
zone Z ou ±HH:MM. Ce sous-ensemble ne prend pas en charge les secondes intercalaires.
L’égalité enum/const utilise la représentation JSON canonique du moteur : 1 et 1.0
sont distingués, de même que true et 1. Ne pas assimiler ce comportement au standard complet.

Exemples de payloads :

```json
[
  {"label":"Valide","payload":{"id":"A-1"},"expected_valid":true,"expected_output":null},
  {"label":"Identité absente","payload":{},"expected_valid":false,"expected_output":null}
]
```

Un témoin ne prouve que le résultat de cet exemple. Il ne prouve pas l’exhaustivité
métier, la compatibilité entre versions ou la conformité d’une plateforme.

## Mapping déclaratif

Exemple : `[{"source":"order.id","target":"erp.code","op":"uppercase"}]`.
Les opérations sont copy, uppercase et lowercase ; les chemins traversent des
champs d’objet. Pas de scripts, boucles, jointures ou expressions exécutables.
Les cibles en conflit et les sources absentes sont refusées. Maximum 200 règles et
100 témoins de contrat. Une sortie attendue est nécessaire pour chaque témoin valide
lorsque la transformation est requise. L’outil ne génère pas de mapping natif iPaaS.

## Règles de l’organisation

Dans Garanties, ouvrir « Politiques locales versionnées ». Saisir une liste de
catalogues `{id, version, owner, rules}`. Les règles respectent le contrat `RULE`
de `iaf/policy.py` ; les fichiers de `iaf/fixtures/governance` fournissent des exemples
**brouillons** à adapter, sans présumer qu’ils sont obligatoires pour votre organisation.
Le moteur traite le périmètre generic/organization/technology, les dates, les conflits
déclarés et la revue humaine. Une cible ou organisation non précisée n’est pas un
moyen d’éviter une règle dont l’applicabilité reste inconnue.

La publication reste déclarative : `validated_by` et `approval_pr` ne prouvent
aucune identité authentifiée. Faire approuver les règles par leurs propriétaires
dans votre processus Git. Pour les catalogues techniques de RuleSets déterministes,
utiliser le parcours CLI documenté dans guided-workflow.md ; l’interface ne fournit
pas d’éditeur universel de prédicats.

## Export, Git et sauvegarde

L’export ZIP contient DESIGN.md, DESIGN.html imprimable en PDF par votre navigateur,
la projection architecture.calm.json et son bilan calm-projection.json,
le bundle canonique de tous les Runs et décisions du workspace, les résultats locaux
des tests de contrat, l’entrée courante et le journal des versions. Les snapshots
historiques sont conservés dans le bundle. Les traces exploratoires de l’interface
ne sont pas enregistrées comme preuves ; la CLI behavior-trace permet de les reproduire.

Le bundle permet import et rejeu strict par la CLI avec **la même version du moteur** ;
`iaf replay --allow-engine-change` accepte une version plus récente qui recalcule le résultat
à l’identique (ADR-032).
Voir `python -m iaf --help` et docs/unified-design-review.md. Il ne recrée pas à lui
seul un projet éditable dans Studio. Pour sauvegarder/restaurer un projet éditable,
arrêter l’application puis copier l’intégralité de son répertoire `dossiers/p-...` (v1.27.0 ; dans `<racine>/dossiers/` pour le restaurer), ou tout
le répertoire `IAF-projects`, vers un emplacement maîtrisé. Relancer avec le même
`--root` ; le projet apparaît dans la liste. La restauration par copie puis lecture
est vérifiée dans les tests de livraison. Aucun import ZIP applicatif n’est exposé.

Git est facultatif pour utiliser l’interface. Pour versionner les dossiers, utiliser
un dépôt **privé** adapté à leur classification ; configurer votre politique de
revue et sauvegarde. Le code de l’application est séparé des données utilisateur.
Aucune publication ni protection de branche distante n’est installée automatiquement.

## Erreurs et récupération

- Conflit de version : recharger le projet ; une autre session a enregistré avant vous.
- Projet occupé : une écriture est en cours ; attendre sa fin. Le verrou applicatif OS
  est libéré même si le processus s’arrête.
- Empreinte incohérente : conserver les fichiers, restaurer une sauvegarde vérifiée ;
  ne pas éditer le journal pour effacer l’erreur. Depuis la 1.19.2, la liste affiche le
  code de l’erreur à côté de `IntegrityError`.
- Après une mise à jour d’IAF (ADR-032) : les dossiers restent lisibles et exportables.
  L’onglet Revue indique l’état de rejeu. « Recalculé à l’identique » : vous pouvez
  décider. « Le moteur courant calcule un résultat différent » : le résultat archivé reste
  affiché, mais une nouvelle décision exige « Rejouer avec le moteur courant ». Ce bouton
  crée une nouvelle version avec les mêmes données ; les versions et décisions antérieures
  sont conservées. Une décision dont le résultat n’est plus reproduit est signalée et ne
  s’applique plus.
- Archiver un dossier (1.20.1) : bouton « Archiver » de l’en-tête du dossier. Le dossier
  quitte la liste et part dans `_archived/`, sans rien supprimer ; « Dossiers archivés »,
  sous la liste, permet de le restaurer. L’atelier `/review` offre la même action pour les
  revues enregistrées.
- Journal d’audit (1.21) : chaque création, mise à jour, rejeu, décision, archivage,
  restauration et export réussis ajoute une ligne à `audit-log.jsonl`, à la racine des
  projets. Le fichier ne contient que des identifiants, des révisions, des classifications et des empreintes,
  chaînés par SHA-256. `python -m iaf audit-log verify --root <racine>` signale une ligne
  modifiée, retirée ou déplacée et affiche l’empreinte de tête, à consigner ailleurs pour
  détecter une réécriture complète. L’acteur indiqué est le compte système local, non
  authentifié.
- Un arrêt brutal pendant une écriture ne bloque plus l’espace de travail : le verrou est
  désormais tenu par le système et libéré à la mort du processus.
- Liste des dossiers (1.19.3) : chaque ligne est conservée dans `list-cache.json` et
  recalculée dès qu’un fichier du dossier, la version du moteur ou le mode du serveur change.
  L’ouverture d’un dossier le revérifie toujours entièrement. Ce fichier peut être supprimé
  sans risque ; il est reconstruit au prochain affichage.
- Enregistrement interrompu : la dernière génération publiée reste lisible. Une
  nouvelle tentative prépare une génération différente ; les répertoires staging-
  et unpublished- restent disponibles pour investigation.
- Verrou du noyau `.iaf.lock` après une interruption pendant une décision : arrêter
  tous les processus IAF, sauvegarder le projet, vérifier qu’aucune écriture n’est
  active, puis retirer uniquement ce verrou résiduel. Relancer et vérifier le dossier.
  Ne pas modifier les objets canoniques pour « réparer » une validation.
- Espace disque : les générations recopiées privilégient l’isolation. Surveiller
  l’espace et sauvegarder ; aucun service de quota ou purge automatique n’est fourni.

L’édition locale ne chiffre pas les fichiers. Utiliser les protections et sauvegardes
OS de votre poste. Les migrations automatiques entre futurs **schémas** ne sont pas
promises ; conserver la version de l’application avec les dossiers archivés. Un changement
de **code** sans changement de schéma est couvert par le rejeu par équivalence (ADR-032).

## Projection CALM 1.2 (édition 1.1)

L’export inclut une vue logique CALM, sans transférer l’autorité des décisions.
Le bilan de projection précise les détails conservés seulement en métadonnées.
Pour un document de design CLI déjà vérifié :

```bash
python -m iaf calm-export --file /chemin/design.json --output /nouveau/calme
```

Les sources internal/restricted demandent --include-restricted. L’export ne réalise
pas une validation complète de schéma ; l’outil facultatif tools/validate_calm.py
la réalise hors runtime. Voir calm-assessment.md. Le noyau et l’application ne
requièrent toujours aucune dépendance externe.

## Catalogue sourcé (édition 1.3)

La barre latérale ouvre 24 fiches avec filtres, sources et règles IAF proposées.
La consultation préserve le formulaire en cours. Les quatre modèles EIP sont
accessibles au laboratoire Python ; les fiches microservices et agents sont
documentaires. Depuis l’ADR-035, quatre d’entre elles (`studio.*`) sont aussi proposées et
évaluées par le parcours de conception, à côté de ses deux patterns de livraison (voir
« Patterns candidats au-delà des deux patterns de livraison »).
Voir [usage, bibliographie et limites](pattern-catalog.fr.md).

## Composition EIP (édition 1.5)

Voir [le parcours complet](studio-composition.fr.md) : édition, contrôle, revue, versions et export d’une composition complémentaire synthétique.

## Statuts et amorces de topologie (v1.27)

### Ce que signifie le statut

Le badge à côté du titre du dossier, et le panneau « Ce que signifie ce statut » de l’onglet
Revue, expliquent le statut calculé par le moteur. Les statuts eux-mêmes ne changent pas.

| Statut | Signification |
| --- | --- |
| `Draft` | Aucune revue calculée : il manque un champ essentiel (système émetteur, système récepteur, objet métier, critère de succès, contrat, option proposée). Le panneau indique lesquels. |
| `Partial` | Les contrôles déterministes ont tourné ; il reste des points obligatoires que seul un humain peut juger, ou qui manquent d’information. |
| `Continue` | Chaque contrôle obligatoire est satisfait ou non applicable, et aucun point obligatoire n’est en attente. |
| `Blocked` | Un contrôle obligatoire non dérogeable échoue : corrigez les déclarations ou les exemples et enregistrez de nouveau. |

**Partial est l’issue normale d’une conception saine.** Toute proposition de conception du
Studio porte des points humains obligatoires (par exemple la revue de l’objectif et de chaque
contrôle de conception que seul un responsable peut confirmer). IAF ne les tranche jamais
lui-même : une conception du Studio n’atteint donc pas `Continue` seule. « Continue »
exigerait : aucun contrôle non dérogeable en échec, aucun contrôle déterministe obligatoire
ouvert, aucun point humain obligatoire ouvert. Le panneau affiche cette liste avec les
nombres de points ouverts, et liste les points humains à traiter dans votre décision. Votre
décision enregistrée y répond pour cette version exacte ; elle ne change pas le statut
moteur et reste une déclaration, pas une approbation authentifiée.

### Amorces de topologie

L’accueil propose des amorces pour quatre topologies que le formulaire à deux systèmes ne
sait pas dessiner seul : diffusion publish/subscribe, transfert de fichiers (B2B/EDI par lots),
saga avec compensation, et couches API-led (experience/process/system). Elles viennent du
catalogue versionné `iaf/brief_catalog/starter-briefs.json` (`brief-catalog/0.1`), servi sur
`/api/brief-catalog` et validé par `iaf/starter_briefs.py` : chaque entrée est un
`design-brief/0.1` accepté par `design_contracts.check_brief` (exigences, participants,
contrats, étapes, dépendances, contraintes, inconnues).

- **Conception :** « Partir de cette amorce » ouvre un nouveau dossier avec l’objectif, l’objet
  métier, le critère de succès et, quand la topologie l’implique, les réponses « résultat
  immédiat » et « transformation ». Les systèmes restent vides (avec une indication) et donc
  visibles comme inconnues. Un panneau « Amorce » montre la structure complète, les questions
  à traiter, les références citées, les limites et le brief en JSON.
- **Revue :** dans l’atelier de revue, « Amorce de topologie » (sous « Générer un squelette de
  dossier d’alternatives ») copie le même brief dans l’entrée du squelette. Le style de revue le
  plus proche est suggéré ; vous le déclarez vous-même. La saga n’a pas de style correspondant.

Limites, assumées :

- Une amorce structure le besoin ; ce n’est ni une conception, ni une recommandation, ni une
  approbation.
- Une amorce mène à son pattern du catalogue (voir la section suivante), que le Studio
  propose parmi ses candidats ; l’amorce ne le choisit jamais. Le formulaire du Studio garde
  un système émetteur et un système récepteur ; les autres abonnés ou participants sont
  regroupés en un participant de la topologie du pattern et détaillés dans le panneau d’amorce
  et le brief de revue.
- Le panneau d’amorce n’est pas enregistré dans le dossier ; seuls les champs du formulaire le sont.
- Les empreintes de contrat des briefs d’amorce sont provisoires (64 zéros) tant que vous
  n’avez pas fourni vos contrats. `design-brief/0.1` n’a pas d’étape de compensation : les
  compensations de la saga sont déclarées en contraintes et en inconnues.
- Les références sont citées par titre, URL et section uniquement (Enterprise Integration
  Patterns, Microsoft Learn Azure Architecture Center, microservices.io, Salesforce Trailhead
  pour l’API-led connectivity, X12) ; aucune affirmation d’une source n’est reproduite ni
  certifiée. Le contenu du catalogue est en anglais dans les deux langues de l’interface.

## Patterns candidats au-delà des deux patterns de livraison (ADR-035)

En plus de la requête-réponse et de la livraison asynchrone durable, le Studio propose et
évalue quatre patterns sourcés du catalogue : **diffusion par publication/abonnement**,
**transfert de fichiers (lot B2B/EDI)**, **saga avec compensation** et **couches API-led**
(expérience, processus, système). Leurs définitions sont dans le catalogue de patterns
(`iaf/pattern_catalog/patterns.json`, entrées `studio.*`, servi sur `/api/patterns`), avec
préconditions, limites, sources citées et les contrôles de référence que la revue vérifie.

**1. Répondre aux questions qui orientent le pattern.** Dans « Exprimer le besoin », sous
« Questions qui orientent le patron » : plusieurs consommateurs indépendants, fichiers ou lots,
transaction sur plusieurs services, étapes compensables, résultat composé à partir de plusieurs
systèmes de référence. Laissez « À qualifier » si vous ne savez pas. La réponse existante
« Résultat métier immédiat » compte aussi.

**2. Lire les candidats.** « Patrons candidats pour ce besoin » liste les six candidats, chacun
avec un verdict et ses raisons :

| Verdict | Signification |
|---|---|
| Convient au besoin | au moins une réponse le soutient et aucune ne le contredit |
| Ne convient pas | une réponse le contredit ; la raison est affichée (par exemple une saga dont les étapes ne peuvent pas être compensées) |
| À qualifier | les réponses décisives sont inconnues ; elles sont listées |

Les mots de l’objectif (par exemple « fichiers EDI ») ne font que suggérer la question
correspondante ; ils n’y répondent jamais. Chaque candidat du catalogue montre ses
préconditions, ses limites, ses sources et le nombre de contrôles de référence que la revue
vérifiera.

**3. Choisir.** « Choisir ce patron » (ou le bouton radio) est votre décision ; rien n’est
choisi à votre place. Pour un pattern du catalogue, « Contrôles de référence du patron choisi »
liste ses contrôles (par exemple clé d’ordre, idempotence des abonnés, messages en échec,
rétention et rejeu, versionnement de l’événement pour la publication/abonnement ; réception
durable, intégrité des fichiers, fichiers en double, accusés partenaire pour le transfert de
fichiers ; compensations, point de non-retour, étapes idempotentes, compensation en échec pour
la saga ; responsable et versionnement par couche, isolation des systèmes de référence, budget
de délai par couche pour l’API-led). Déclarez ce que vous savez.

**4. Enregistrer et lire la revue.** Le dossier porte les six candidats (critère `need-fit`
ajouté à la réponse, la résilience et la capacité) et la topologie du pattern choisi. La revue
ajoute :

| Contrôle | Méthode | Résultat |
|---|---|---|
| `pattern-fit` | déterministe | PASS si le besoin soutient le choix, FAIL si une réponse le contredit (le dossier est Blocked), NOT_EVALUATED si les réponses décisives sont inconnues |
| `pattern-structure` | déterministe | topologie attendue (diffusion depuis le canal, stockage durable et accusé au partenaire, plusieurs participants et résultat enregistré, trois couches d’API sans appel direct au système de référence) |
| `pattern-controls` | déterministe | n/N contrôles de référence déclarés |
| `pattern-review` | humain | revoir le pattern au regard de ses préconditions, limites et sources |

Chaque contrôle non déclaré est un point humain ouvert (`question-fact-…`) ; chaque contrôle
déclaré est un point humain à revoir. Une déclaration n’est pas une preuve.

**Depuis une amorce.** « Partir de cette amorce » fixe aussi les réponses qu’implique sa
topologie (par exemple « plusieurs consommateurs indépendants : Oui » pour la
publication/abonnement). Le pattern correspondant apparaît alors « Convient au besoin », et
vous le choisissez.

Limites : un besoin qui ne répond à aucune de ces questions et garde un pattern de livraison
donne exactement le résultat antérieur. Les signaux d’adéquation sont peu nombreux, explicites,
et ne remplacent pas votre jugement. Les patterns publication/abonnement et transfert de
fichiers utilisent le modèle de comportement asynchrone durable, l’API-led la
requête-réponse, et la saga l’un ou l’autre selon la réponse sur le résultat immédiat. Rien
n’est exécuté sur une plateforme.

## Migrer les dossiers (v1.27.0)

Depuis la v1.27.0, les dossiers de conception et de revue sont dans un seul stockage,
`<racine>/dossiers/<id>/` (les archivés dans `<racine>/dossiers/_archived/<id>/`), et partagent un seul
enregistrement de décision (`iaf-dossier-decision/0.1`, déclaré par le compte local, non authentifié ;
ADR-033 étape 3). Les dossiers enregistrés par une version antérieure (`<racine>/p-...`,
`<racine>/_archived/p-...`, `<racine>/review-workbench/r-...`) restent lisibles mais sont **en lecture
seule** jusqu’à la migration : l’accueil le signale et toute modification est refusée avec
`MIGRATION_REQUIRED`. Les liens `/#project=p-...` et `/review#case=r-...` fonctionnent avant et après.

1. Arrêter l’application (`Ctrl+C`).
2. `python -m iaf migrate-dossiers --root <racine> --dry-run` — vérifie chaque dossier dans une copie
   temporaire et n’écrit rien. Chaque dossier doit être `VERIFIED`.
3. `python -m iaf migrate-dossiers --root <racine> --apply` — sauvegarde les anciens répertoires
   (`dossier-migration/<run>/backup.tar` avec un manifeste SHA-256), rejoue chaque dossier avant
   (conceptions révision par révision, ADR-032 ; revues recalculées depuis leurs entrées), les copie,
   rejoue les copies et les compare octet par octet, puis les déplace. Tout écart interrompt la
   migration et laisse les anciens répertoires intacts. `MIGRATION-REPORT.json` liste chaque dossier
   avec ses empreintes avant/après ; le journal d’audit trace `dossiers.migrate`.
4. Relancer l’application avec le même `--root`.

`--rollback` restaure la dernière migration depuis sa sauvegarde, à condition que les dossiers migrés
n’aient pas changé depuis (sinon `ROLLBACK_DIVERGED`, rien n’est restauré). Les deux commandes peuvent
être relancées sans risque. `--skip ID` laisse un dossier dans l’ancienne organisation (toujours en
lecture seule), par exemple un dossier dont le rejeu échoue. Une revue enregistrée avant la v1.27.0 peut
afficher `IDENTICAL_LEGACY_SCOPE_ORDER` : son rapport de preuves imprimait les périmètres des faits dans
un autre ordre de clés, rien d’autre ne diffère.
