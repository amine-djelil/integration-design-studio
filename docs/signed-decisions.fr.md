[English version](signed-decisions.md)

# Enregistrements de décision signés (signatures SSH, facultatives)

Les enregistrements de décision d'un dossier (`iaf-dossier-decision/0.1`, en ajout seul, chaînés
par SHA-256, voir [ADR-033](decisions/ADR-033.fr.md)) sont des déclarations du compte local :
`approval: DECLARED_NOT_AUTHENTICATED`. IAF n'a pas de système d'identité. La chaîne d'empreintes
détecte une modification, mais quiconque peut écrire dans le dossier peut réécrire un enregistrement
et recalculer toutes les empreintes.

Vous pouvez ajouter une **signature OpenSSH** à un enregistrement pour qu'il soit vérifiable. C'est
le même mécanisme que la signature SSH des commits git : `ssh-keygen -Y sign` avec un espace de noms,
puis `ssh-keygen -Y verify` contre un fichier `allowed_signers` que vous gérez. Voir
[ADR-036](decisions/ADR-036.fr.md) (proposé).

## Ce qu'une signature prouve, et ce qu'elle ne prouve pas

Une signature vérifiée prouve une seule chose : **la personne qui a signé détient la clé privée dont
la clé publique est inscrite pour ce principal dans un fichier `allowed_signers` de cette racine ou
de ce dossier**, et l'enregistrement signé n'a pas changé depuis.

Elle ne prouve **pas** :

- qui est la personne : un principal (`alice@example`) est une étiquette écrite dans un fichier ;
- une autorité dans l'organisation (mandat, rôle, approbation d'un comité) ;
- que le fichier `allowed_signers` lui-même est légitime. Qui peut l'écrire décide qui est « autorisé ».

Gardez ce fichier sous le même contrôle que les dossiers (gestion de versions, revue des
modifications), ou conservez-en une copie ailleurs et comparez son SHA-256 (les exports l'indiquent).

## Prérequis

- Le client OpenSSH (`ssh-keygen`, OpenSSH 8.2 ou plus récent ; `-Y check-novalidate` et `-Y verify`
  sont utilisés). IAF le cherche dans le `PATH` ; `IAF_SSH_KEYGEN=/chemin/vers/ssh-keygen` remplace
  cette recherche.
- Sans `ssh-keygen`, **la signature est indisponible** (`SIGNING_UNAVAILABLE`) et les signatures
  existantes sont **`UNVERIFIABLE`**. Rien n'est bloqué dans ce cas : IAF ne peut pas savoir si elles
  sont valides. Les problèmes de structure (espace de noms incorrect, empreinte différente de la clé
  incluse) restent signalés `SIGNATURE_INVALID`.
- Aucune nouvelle dépendance Python : `ssh-keygen` est lancé comme sous-processus avec un délai maximal.

## Créer le fichier de confiance

`<racine>/allowed_signers` (tous les dossiers de la racine) et, facultativement,
`<racine>/dossiers/<id>/allowed_signers` (un seul dossier). Le format est celui d'OpenSSH
(`man ssh-keygen`, section ALLOWED SIGNERS). Limitez chaque clé à l'espace de noms `iaf-decision` :

```sh
# une clé dédiée (recommandé), ou une clé existante
ssh-keygen -t ed25519 -C vous@example -f ~/.ssh/iaf_decisions
# une ligne par principal et par clé
printf '%s namespaces="iaf-decision" %s\n' vous@example "$(cut -d' ' -f1,2 ~/.ssh/iaf_decisions.pub)" >> ~/IAF-projects/allowed_signers
```

Une clé inscrite sans `namespaces="iaf-decision"` est acceptée pour tous les espaces de noms ; une
clé inscrite pour un autre espace (par exemple `git`) n'est pas reconnue pour les décisions.

## Signer

L'application web **ne manipule jamais de clé privée**. Sous chaque enregistrement non signé, la vue
des décisions du Studio et le panneau de décision de la revue affichent la commande exacte et le
SHA-256 des octets à signer :

```sh
iaf decision-sign --root ~/IAF-projects --dossier p-... --record 1 --key ~/.ssh/id_ed25519 --principal vous@example
```

- `--record N` (ou `latest`) : signe un enregistrement existant. Il reste identique octet pour octet ;
  un enregistrement d'attestation `iaf-dossier-signature/0.1` est ajouté à la chaîne. Plusieurs
  personnes peuvent signer le même enregistrement (cosignature) ; la même clé et le même principal deux
  fois sont refusés (`SIGNATURE_DUPLICATE`).
- Signer au moment de la décision : `iaf decision-record --root R --dossier ID --outcome approve
  --rationale "..." --sign-key ~/.ssh/id_ed25519 --principal vous@example --yes`. L'enregistrement
  porte un bloc `signature` intégré. Les dossiers de revue acceptent `--minutes`, `--exception` et
  `--expected-records` ; les dossiers de conception enregistrent sur l'exécution courante
  (`--resolutions-file` pour les résolutions humaines).
- `--key` est un fichier de clé privée, ou un fichier de clé publique dont la clé privée est tenue
  par `ssh-agent`.
- Fermez l'application ou assurez-vous que personne n'enregistre de décision sur le dossier
  pendant ce temps : la signature prend le verrou du dossier (sinon `DOSSIER_BUSY`).

## Vérifier

La vérification a lieu partout où les enregistrements sont lus : vue des décisions du Studio,
panneau de décision de la revue, chaque écriture (refusée derrière une signature invalide),
`iaf migrate-dossiers` (avant et après), rejeu d'un dossier de conception et exports.
`iaf decision-verify --root R [--dossier ID]` vérifie tous les dossiers et sort en code 1 si l'un
échoue.

| Statut d'approbation du dernier verdict | Signification | Effet |
|---|---|---|
| `DECLARED_NOT_AUTHENTICATED` | non signé | comme avant |
| `SIGNED_VERIFIED` | signature valide, principal et clé inscrits dans le `allowed_signers` du dossier ou de la racine | `signers` nomme les principaux |
| `SIGNED_UNTRUSTED` | signature valide, signataire non inscrit | affiché tel quel |
| `SIGNATURE_UNVERIFIABLE` | `ssh-keygen` absent | affiché tel quel, rien n'est bloqué |
| `SIGNATURE_INVALID` | la signature ne correspond pas à l'enregistrement (enregistrement ou signature modifié après la signature), bloc mal formé, espace de noms ou empreinte incorrects | **comme une chaîne rompue** : affichage en lecture seule avec alerte, seuls les enregistrements précédents affichés, toute écriture et l'export de conception refusés (`DOSSIER_INTEGRITY`) |

Pour vérifier une signature vous-même, indépendamment d'IAF :

```sh
iaf decision-canonical --root R --dossier ID --record 1 --output record.bin
# copiez la "signature" armurée de l'enregistrement dans record.sig, puis
ssh-keygen -Y verify -f R/allowed_signers -I vous@example -n iaf-decision -s record.sig < record.bin
```

## Octets signés, précisément

La signature couvre l'enregistrement **tel qu'il est stocké, sans ses champs `signature` et
`sha256`**, sérialisé en JSON canonique IAF : UTF-8, clés triées, séparateurs `,` et `:` sans
espace, sans échappement ASCII, sans NaN (`iaf.model.canonical`). Cela inclut `schema`, `seq`, `id`,
`dossier` (identifiant et type), `recorded_at`, `outcome`, `rationale`, `minutes`, `exceptions`,
`actor`, `approval`, `target` (exécution et version d'une conception, ou empreintes du résultat
d'une revue), `previous` et `prev_sha256` : une signature engage donc aussi la chaîne qui précède
l'enregistrement. Les octets sont les mêmes que la signature soit intégrée ou ajoutée plus tard.
L'espace de noms SSH est `iaf-decision`.

## Contrat des enregistrements

- `iaf-dossier-decision/0.1` reçoit un bloc facultatif `signature`
  `{scheme: "ssh-sig", namespace: "iaf-decision", signer_principal, public_key_fingerprint ("SHA256:..."), signature (armurée)}`,
  couvert par le `sha256` de l'enregistrement. Les enregistrements sans ce bloc sont inchangés et
  restent valides ; la version du schéma n'est pas incrémentée (champ facultatif ; les versions
  antérieures vérifient un tel enregistrement comme avant).
- `iaf-dossier-signature/0.1` (nouveau type d'enregistrement dans la même chaîne) : `seq`, `id`
  (`ds-...`), `dossier`, `recorded_at`, `signs {seq, id, sha256, canonical_sha256}` (doit
  correspondre exactement à un enregistrement de décision antérieur), `signature`, `actor`,
  `previous`, `prev_sha256`, `sha256`. IAF 1.29 et antérieur ne connaissent pas ce type et
  signalent la chaîne rompue à cet endroit (ils échouent de façon sûre).
- Contenus renvoyés : `decision_chain.cause` (`HASH_CHAIN` ou `SIGNATURE_INVALID`) et
  `decision_chain.signatures` (`status`, `tool`, `allowed_signers` avec portée, SHA-256 et nombre
  d'entrées, `results` par signature, `unsigned` avec `canonical_sha256` et `command`) ;
  `approval.signers`.
- Exports : `decision-signatures.json` (`iaf-decision-signatures/0.1`) : état de la chaîne,
  vérification vue par l'ordinateur qui exporte, chaque signature armurée et le SHA-256 de chaque
  fichier `allowed_signers` utilisé. Le destinataire revérifie ; rien n'y est à croire tel quel.

## Journal d'audit

`decision.sign` (enregistrement, enregistrement signé, empreinte de la clé, résultat de la
vérification), `decision.sign_refused` (code d'erreur) et `decision.verify_failed` (écriture refusée
ou `iaf decision-verify`, avec la raison et l'empreinte de la clé). Les principaux ne sont pas écrits
dans le journal (identifiants et empreintes uniquement).
