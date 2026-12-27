[English version](knowledge-and-assist.md)

# Connaissance ingérée, styles, assistance LLM en amont et sorties de comité (v1.19)

[Index documentaire (EN)](README.md) · [Architecture](architecture.fr.md) · [ADR-031](decisions/ADR-031.fr.md) · Audit d’origine : `reviews/IAF-v1.18/02-framework-audit/`

Ce guide couvre ce que la v1.19 ajoute à la chaîne de revue. Principe : **l’outil ingère la connaissance une fois et l’applique à chaque dossier** ; l’architecte valide, le moteur vérifie, le LLM propose.

---

## 1. Connaissance ingérée (`iaf/knowledge.py`)

### 1.1 Sources embarquées

**Principe (1.20.0, D-07).** La base embarquée ne contient que des patterns et des contrôles rattachés à des **références neutres au consensus établi**. Les références d'éditeur, et les règles propres à une organisation, viennent de packs que l'organisation charge elle-même (`--knowledge`). La validation l'impose (`KNOWLEDGE_UNSOURCED`) : un contrôle de la base embarquée doit citer au moins une référence normative de nature `standard`, `reference_book`, `reference_paper` ou `community_guidance`. Il doit fournir un lien HTTPS et une date de vérification, et ne peut citer aucune référence `vendor` ou `organization`. Ses priorités portent `priority_basis: proposed_by_iaf`, et aucune paraphrase ne revendique d'approbation.

| Source | Contenu | Statut |
|---|---|---|
| `eip-hohpe-woolf` | 36 patterns EIP, paraphrasés par IAF (contexte, limites), avec l'URL de chaque pattern sur enterpriseintegrationpatterns.com | `public`, lifecycle `proposed` (paraphrases non relues par les auteurs) |
| `iaf-reference-checklists` | 35 contrôles de référence pour six styles. Chacun cite ses références, avec leur date de vérification : RFC 9110 et 9457, OpenAPI 3.2, AsyncAPI 3.0, CloudEvents, W3C Trace Context, SemVer, ASC X12, ISO 9735 / UN/EDIFACT, OWASP (API 2023, Secrets Management, LLM 2026, Agentic 2026), EIP, *Release It!*, Fowler, Feathers, NIST SP 800-128, DAMA-DMBOK, *Sagas* | `public`, lifecycle `proposed`. Priorités **proposées par IAF**, puisqu'aucune source ne les fixe |

Packs facultatifs fournis dans `examples/knowledge/` (à charger avec `--knowledge examples/knowledge` depuis un clone ; ils sont aussi livrés dans la roue sous `iaf/fixtures/knowledge/`) :

| Pack | Contenu | Pourquoi hors de la base |
|---|---|---|
| `sap-isa-m` | 14 entrées de vocabulaire SAP ISA-M (styles, use cases, phases) | Référentiel d'**éditeur** (`kind: vendor_reference`). Corrigé en 1.20.0 : Process, Data, Analytics, User et Thing Integration sont des *styles*, pas des domaines |
| `iaf-example-organization-controls` | 15 contrôles gardés hors de la base faute de référence publique directe | Exemple de **pack d'organisation** (`kind: organization`, priorités `organization`). Il montre comment une organisation ajoute et assume ses propres contrôles |

Le rapport `REFERENCE-CONTROLS.md` affiche, pour chaque contrôle, ses références (titre, section, nature, lien) et marque les priorités « proposée IAF ».

Les styles : `erp-sync-api`, `event-fanout`, `b2b-file-edi`, `esb-ipaas-migration`, `reference-data-transco`, `agentic-tooling`.

```bash
python -m iaf knowledge-controls --style erp-sync-api
python -m iaf knowledge-search --query "timeout réponse perdue réconciliation" --limit 5
```

### 1.2 Ingérer la connaissance de l’organisation

```bash
# Export Markdown/HTML d'un espace Confluence ou d'un dépôt Git de standards/ADR
python -m iaf knowledge-import --markdown ./export-confluence --source-id org-standards \
  --issuer "Équipe architecture intégration" --classification internal --output ./knowledge

# Confluence REST (jeton dans IAF_CONFLUENCE_TOKEN, jamais en paramètre)
IAF_CONFLUENCE_TOKEN=… python -m iaf knowledge-import --confluence https://wiki.example.com --space INT \
  --label adr --source-id org-confluence --issuer "Équipe architecture" --output ./knowledge

# Revues IAF précédentes
python -m iaf knowledge-import --reviews ~/iaf-root --source-id iaf-reviews --output ./knowledge
```

Front matter reconnu dans les pages Markdown : `title`, `type` (standard, adr, pattern, guide…), `lifecycle` (`proposed`, `declared_approved`, `superseded`, `retired`), `owner`, `version`, `styles`, `facets`, `tags`, `url`. **Rien n’est inféré** : une page sans `lifecycle` est `unknown`. Chaque page est épinglée par SHA‑256 ; `INDEX.json` tient le manifeste.

### 1.3 Appliquer les contrôles de référence à une revue

```bash
python -m iaf evaluate-decision --source gd.pptx --assessment assessment.json --file decision.json \
  --style erp-sync-api --knowledge ./knowledge --calm --output ./revue
```

`REFERENCE-CONTROLS.md` liste, pour le style déclaré, chaque contrôle de référence avec `ADDRESSED`, `PARTIALLY_ADDRESSED` ou **`CONTROL_NOT_ADDRESSED`**. Un contrôle non adressé signifie que le dossier **ne pose pas la question** — ce n’est ni une violation ni une conformité. Un `CONTROL_NOT_ADDRESSED` de priorité P0/P1 force `REVISION_REQUIRED`.

### 1.4 Recherche par le sens (optionnelle, [ADR-037](decisions/ADR-037.fr.md))

BM25 reste le défaut et la base. Un **index d'embeddings** peut le compléter : les entrées sont aussi classées par la similarité de leur embedding avec celui de la requête, et les deux classements sont fusionnés. Rien ne change si vous ne le demandez pas.

**Embedders.** Fournis : `private` (l'endpoint `/embeddings` OpenAI-compatible de l'organisation), `local-http` (un serveur d'embeddings sur cet ordinateur) et `test-hash` (**tests uniquement** : trigrammes de caractères hachés, lexical, déclaré `semantic: false`). Les autres viennent d'un plugin installé du groupe de points d'entrée `iaf.embedders`, importé seulement s'il est nommé avec `--embedder`.

```bash
# Endpoint privé : connaissance interne ou restreinte autorisée, consentement explicite
IAF_EMBED_ENDPOINT=https://llm.interne.example/v1/embeddings IAF_EMBED_API_KEY=… \
  python -m iaf knowledge-embed --knowledge ./knowledge --embedder private --model embed-small --allow-private
# Modèle local sur 127.0.0.1, rien ne quitte l'ordinateur : Ollama (`ollama pull nomic-embed-text`) ...
IAF_EMBED_LOCAL_URL=http://127.0.0.1:11434/v1/embeddings \
  python -m iaf knowledge-embed --knowledge ./knowledge --embedder local-http --model nomic-embed-text
# ... ou llama.cpp : `llama-server -m model.gguf --embeddings --port 8080`
IAF_EMBED_LOCAL_URL=http://127.0.0.1:8080/v1/embeddings \
  python -m iaf knowledge-embed --knowledge ./knowledge --embedder local-http --model local
python -m iaf knowledge-embed --knowledge ./knowledge --check          # FRESH (code 0) ou STALE (code 1), sans appel
python -m iaf knowledge-search --knowledge ./knowledge --semantic --query "éviter les doublons" --limit 5
```

L'index est rangé à côté de la connaissance : `EMBEDDINGS.bin` (float32 little-endian, lignes normalisées) et `EMBEDDINGS.json` (contrat `knowledge-embedding-index/0.1` : embedder, modèle, transfert, provenance du plugin, dimension, SHA-256 des vecteurs, SHA-256 du manifeste de connaissance, SHA-256 de chaque texte embarqué). Sans `--knowledge`, `--output` donne son répertoire (la base embarquée seule).

**Où va le texte.** Mêmes règles que pour les appels LLM :

| `transfer` de l'embedder | Texte autorisé | Consentement |
|---|---|---|
| `none` (`test-hash`), `loopback` (`local-http`, URL limitée à 127.0.0.1 / localhost / ::1, sans proxy) | toute classification | aucun : rien ne quitte l'ordinateur |
| `private` (`IAF_EMBED_ENDPOINT`, HTTPS) | synthetic, public, internal, restricted | `--allow-private` |
| `public` (plugin ; un transfert non déclaré compte comme public) | synthetic ou public seulement | `--allow-external` |

L'index prend la classification la plus haute des sources embarquées. **La requête est `internal` par défaut** (`--classification`), car elle peut contenir du texte de dossier : avec un endpoint privé, `knowledge-search --semantic` exige aussi `--allow-private`. Pas de redirection, délai 1-120 s (`--embed-timeout`), au plus 32 textes de 8 000 caractères par requête, identifiants uniquement depuis l'environnement.

**Classement.** Fusion des rangs réciproques : `fused(d) = 1/(60 + rang_bm25(d)) + 1/(60 + rang_vecteur(d))`, rangs à partir de 1, terme omis quand `d` est absent de la liste (chaque liste est coupée à `max(3 × limite, 30)`). Chaque résultat indique `bm25_rank`, `bm25_score`, `vector_rank`, `cosine`, `fused_score` et `exact_keyword_hit`. Une entrée qui contient tous les termes de la requête et que BM25 renvoie dans la limite n'est **jamais écartée** (`kept_as_exact_keyword_hit` quand la fusion seule l'aurait évincée).

**Péremption.** Une entrée dont le texte a changé depuis la construction de l'index est `STALE` ; une nouvelle entrée est `missing`, une entrée supprimée `orphan`. Leurs vecteurs ne sont jamais utilisés ; BM25 les trouve toujours ; la réponse les liste sous `retrieval.index_status`. `--require-fresh` refuse un index périmé. La requête doit utiliser l'embedder, le modèle et l'hôte d'endpoint de l'index (`EMBED_MISMATCH`).

**Assistance.** `llm-assist-prepare --op challenge --semantic` (mêmes options) retrouve la connaissance avec le classement hybride ; la requête est construite à partir des contrôles du dossier et prend la classification de la demande. `REQUEST.json` consigne `knowledge_retrieval` ; le modèle ne cite toujours que des entrées présentes dans la demande. Le Studio ne charge que la base embarquée : construisez son index avec `knowledge-embed --output ./studio-index --embedder …` (sans `--knowledge`), puis lancez `iaf app --embedding-index ./studio-index` (`--embedder NOM` pour un plugin) ; le panneau d'assistance affiche alors « Recherche par le sens » avec l'embedder, le modèle et la destination de la requête ; cocher la case vaut consentement pour cette préparation.

**Un modèle local en plugin (sentence-transformers).** Ce n'est pas une dépendance d'IAF ; un paquet à vous déclare le point d'entrée :

```toml
[project.entry-points."iaf.embedders"]
st-local = "my_embedders:SentenceTransformerEmbedder"
```

```python
class SentenceTransformerEmbedder:
    transfer = 'none'     # déclaré, consigné dans la provenance, non vérifié par IAF
    semantic = True
    def __init__(self, model=None):
        from sentence_transformers import SentenceTransformer
        self.model = model or 'all-MiniLM-L6-v2'
        self._model = SentenceTransformer(self.model)
    def embed(self, texts):
        return [list(map(float, v)) for v in self._model.encode(texts)]
```

puis `python -m iaf knowledge-embed --knowledge ./knowledge --embedder st-local` et `knowledge-search --semantic --embedder st-local`.

**Ce que cela vaut.** `evaluation/semantic-retrieval/` contient 20 paraphrases synthétiques d'entrées embarquées (`tools/eval_semantic_retrieval.py`). Avec l'**embedder de test**, le rappel@3 est de 14 pour BM25 comme pour l'hybride et le rappel@5 passe de 14 à 15, sans cas trouvé par BM25 seul que l'hybride perde. Avec 30 contrôles, l'hybride atteignait 17 au rappel@5 : deux paraphrases (`eip.claim-check`, `eip.aggregator`) sortent des cinq premiers. Cet embedder est **lexical** (pluriels et autres formes d’un mot, fragments de mots communs) : il n'est pas sémantique, et les gains sémantiques réels dépendent du modèle. Les paraphrases ont été écrites par des personnes qui connaissent les entrées : c'est une vérification de fumée, pas un benchmark. La similarité classe des candidats pour un humain ; elle ne prouve rien.

---

## 2. Facettes et périmètre (`iaf/facets.py`, `knowledge/facets.json`)

Un dictionnaire de 56 facettes canoniques (`ack_semantics`, `idempotency_key`, `secret_storage`, `consumer_topology`…) avec alias. Les attributs des faits, les facettes `design.*` des politiques et les attributs des contraintes techniques sont ramenés au même identifiant. Chaque revue contient un rapport de facettes (`CANONICAL`, `ALIAS` → canonique, `UNKNOWN` → suggestions) ; une facette inconnue n’est pas évaluée par les règles qui la nomment.

Périmètre unifié accepté partout : `{phase, flow, boundary}` obligatoires, `country`, `system`, `environment` optionnels.

```bash
python -m iaf repin --dir ./inputs --source gd.pptx          # dry-run : liste les empreintes à recalculer
python -m iaf repin --dir ./inputs --source gd.pptx --write  # écrit assessment/decision/dépendants
```

---

## 3. Alternatives et squelette de décision (`iaf/styles.py`, `iaf/review_outputs.py`)

```bash
python -m iaf alternatives --style event-fanout --brief need.json --output ./alt
python -m iaf decision-skeleton --style erp-sync-api --brief need.json --assessment assessment.json \
  --id decision-orders --title "Alternatives commandes" --output decision.json
```

`alternatives` produit 2 à 3 candidats par style dont bénéfices et inconvénients **citent des entrées de connaissance** ; toutes les appréciations sont `uncertain`, `proposed_option` est `null`. `decision-skeleton` ne garde que les critères dont un **contrôle du dossier couvre l’attribut** (liens réels) ; `requirement_ids` et `owner` sont à revoir, aucune preuve n’est liée.

---

## 4. Assistance LLM en amont (`iaf/llm_assist.py`)

| Opération | Entrée | Sortie (toujours `basis: llm_proposal`) | Vérification déterministe |
|---|---|---|---|
| `extract` | PPTX, DOCX ou PDF indexé (texte, notes, pages PDF portant du texte ; pas d’OCR) | Faits candidats + rapprochements candidats | Citation = sous‑chaîne exacte de l’unité indiquée ; attribut connu du dictionnaire ; sinon rejeté (`QUOTE_NOT_FOUND`, `UNKNOWN_FACET`) |
| `challenge` | Grille validée + style + index (+ pack organisationnel déclaré) | Contrôles manquants, ambiguïtés, contradictions candidates, questions | Chaque proposition cite des entrées **présentes dans la requête** ; `already_controlled` calculé ; `controls-draft.json` prêt à compléter |
| `alternatives` | Besoin + style | Candidats sourcés | Sources existantes ; appréciations forcées à `uncertain` |

```bash
python -m iaf llm-assist-prepare --op extract --source gd.pptx --style b2b-file-edi --classification internal \
  --redact 'ZOC_[A-Z_]+' --output ./assist-extract           # PROMPT.txt + REQUEST.json, aucun appel réseau
# → coller la réponse JSON du modèle dans response.json
python -m iaf llm-assist-import --request ./assist-extract/REQUEST.json --response response.json --output ./assist-extract-out
# ou appeler un endpoint privé OpenAI-compatible (données internal/restricted autorisées, consentement explicite)
IAF_LLM_ENDPOINT=https://llm.interne.example/v1/chat/completions IAF_LLM_API_KEY=… \
  python -m iaf llm-assist-call --request ./assist-extract/REQUEST.json --provider private --model local --allow-private --output ./assist-call
```

Garanties : identifiants fermés, SHA de requête vérifié dans la réponse, schéma strict, 60 propositions max, pas de redirection HTTP, clés uniquement par variables d’environnement, `CALL-PROVENANCE.json`. Les fournisseurs publics (`openai`, `anthropic`) restent limités aux données `synthetic`.

Dans le Studio (`/review`, écran 02) : « Assistant LLM en amont » prépare le prompt, valide la réponse collée et ajoute au brouillon les faits à citation vérifiée et les contrôles proposés (sujet, périmètre et responsable restant à compléter). Depuis la 1.19.1, le panneau affiche la classification du dossier, applique les motifs de caviardage saisis (`redact`) au texte du document avant sa mise dans le prompt, exige une confirmation pour un document `restricted` (`acknowledge_restricted`), et l'origine des éléments ajoutés est consignée dans le dossier enregistré (voir `review-workbench.md`, « Provenance Studio »). Depuis la 1.29, `extract` peut aussi faire lire les visuels par le modèle (`--visuals embedded|rendered`, « Lire les visuels avec le LLM » dans le Studio) ; voir `llm-assisted-review.fr.md`, « Lecture des visuels par le LLM ».

**Données non fiables encadrées (1.21, T-B05).** Le prompt place la requête entre deux marqueurs `<<<IAF-UNTRUSTED-<nonce>` et `IAF-UNTRUSTED-<nonce>>>>`. Le nonce correspond aux 12 premiers caractères de l'empreinte de la requête. Un document ne peut pas le prévoir, et toute occurrence de `IAF-UNTRUSTED-` dans les données est neutralisée avant l'encadrement. Le module `iaf/prompt_safety.py` recherche en plus, dans toutes les chaînes de la requête, des tournures d'injection connues, en anglais et en français :
- consignes à ignorer ;
- réattribution de rôle ;
- mention du prompt système ;
- balises de rôle ;
- réponse imposée (« approuvé », « aucun constat ») ;
- exfiltration de secrets ;
- marqueur falsifié.

Le résultat est écrit dans `UNTRUSTED-CONTENT-SCAN.json`, à côté de `PROMPT.txt` (`llm-assist-prepare`, `llm-prepare`), et renvoyé par l'atelier `/review`, qui affiche un avertissement au-dessus du prompt. **Ce n'est qu'un signal** : la requête n'est ni bloquée ni modifiée, et l'absence de détection ne prouve pas que le contenu est sûr. La protection de fond reste la même : réponse au schéma strict, identifiants fermés, citations revérifiées, sortie toujours consultative.

Chaque fait candidat accepté porte `value_check` (`VALUE_IN_QUOTE` / `VALUE_NOT_IN_QUOTE` / `NOT_CHECKED`) et le résumé compte `value_not_in_quote` : la citation peut être exacte sans contenir la valeur proposée par le modèle (reformulation, inférence). Ce signal n'invalide pas la proposition ; il indique au relecteur ce qu'il doit confronter à la slide. `CALL-PROVENANCE.json` enregistre le nom d'hôte de `IAF_LLM_ENDPOINT` (sans chemin ni paramètres) pour le fournisseur `private`. Les fichiers Office contenant une déclaration `<!DOCTYPE` ou `<!ENTITY` sont refusés avant analyse XML.

---

## 5. Déclaré, déduit, verdict, avis conditionnel

Chaque ligne de la matrice porte `declared_rating` (auteur) et `engine_finding` (moteur : `EVIDENCE_GAP`, `DIVERGENT_DECLARATIONS`, `SOURCE_UNVERIFIED`, `NONE`). Le résultat contient :

- `declared_conflicts` : appréciations défavorables sur critère obligatoire — **ce que l’auteur dit** ;
- `findings` : ce que le **moteur** déduit (lacunes, divergences, violations déclarées de politiques, conflits de politiques, tensions techniques, contradictions document/politique, contradictions sémantiques) ;
- `open_points` : incertitudes déclarées, contrôles de référence non adressés, politiques non évaluables, déclarations sans source ;
- `verdict` : `MANDATORY_CONFLICT` / `OPEN_POINTS_ONLY` / `NO_FINDING`, et `verdict_basis` : `declared_only`, `deduced_only`, `declared_and_deduced` ;
- `conditional_opinion` par option : `BLOCKED_UNTIL_RESOLVED` / `ACCEPTABLE_IF` / `NO_ENGINE_OBJECTION`, avec les points à lever — généré par règles, sans score, sans classement.

`status` (`REVISION_REQUIRED` / `HUMAN_REVIEW_REQUIRED`) garde sa sémantique historique.

---

## 6. Gouvernance contre le document

Pour le candidat documenté, chaque politique applicable reçoit `document_support` : `DOCUMENT_SUPPORTS`, `DOCUMENT_CONTRADICTS`, `DOCUMENT_DIVERGENT`, `NO_DOCUMENT_FACT` (suffixe `_QUOTE_UNVERIFIED` si une citation n’est pas vérifiée). Une déclaration de design alignée sur la politique mais sans fait documentaire est marquée `declaration_without_source`. Les autres alternatives, non décrites par le document, sont `OPTION_NOT_DOCUMENTED`.

Attendus composables : `{"all": [...], "any": [...], "not": [...]}`. Conflits d’obligations détectés aussi pour `gte/lte` incompatibles. Contre‑revue sémantique symétrique : `UNFAVORABLE_VS_DECLARED_ALIGNMENT`, `DECLARED_ALIGNMENT_VS_DOCUMENT`.

---

## 7. Sorties de comité

- `ADR-DRAFT.md` suit **MADR 4.0** ; *Chosen option* reste « not recorded ».
- `--calm` écrit `CALM-REVIEW.json` (CALM 1.2 : participants → nœuds, étapes → `connects`, contrôles/politiques/contrôles de référence → `controls`). Validation hors ligne : `python tools/validate_calm.py ./revue/CALM-REVIEW.json`.

---

## 8. Mesure externe et critère d’arrêt (`iaf/expert_metrics.py`)

```bash
python -m iaf expert-metrics --result ./revue/result.json --template-for arch-a --output ./fiche-a.json
# le relecteur remplit ses constats AVANT de lire les sorties IAF, puis apparie et juge chaque item IAF
python -m iaf expert-metrics --result ./revue/result.json --record ./fiche-a.json --record ./fiche-b.json --output ./metrics
```

Le logiciel **compte** : apport (items IAF pertinents non relevés par le relecteur), rappel, précision ; seules les fiches déclarées aveugles et indépendantes entrent dans le résumé ; `go_no_go` = `GO` à partir de deux apports pertinents. Il ne note pas et n’authentifie pas les relecteurs.

---

## 9. Ce que la v1.19 ne fait pas

Pas d’OCR (un PDF est lu pour le texte que portent ses pages, v1.30) ; pas de modèle d’embedding fourni (recherche optionnelle par le sens avec un index que vous construisez, §1.4, ADR-037) ; pas de passerelle complète entre le noyau canonique et la chaîne de revue ; pas de profils de plateformes sourcés ; pas d’authentification des approbations ; un LLM public ne voit jamais de données internes.
