# IAF — High Level Design (brouillon)

**DRAFT — HUMAN_REVIEW_REQUIRED.** Aucun choix technique ou jugement de conformité n’a été inféré.
Une déclaration reprise ici ne vaut ni preuve de faisabilité ni validation de son sens.

- Classification : `synthetic`
- Candidat proposé (non approuvé) : `sync`
- Revue source : `1be5de063aa9d1c563715320b84db7686ed5ca94ae32e7c3ffcb19c239f7b81c`
- Source SHA-256 : `4c9324017d61ea9da6e9d986fa897495f75cd3a30b5829cf75e27211e7cd75bf`
- Détails saisis SHA-256 : `5127ba0221913d8ad867c07be373410f0fc074a999b99367d05af407579f0f27`
- Statut de la revue : **REVISION_REQUIRED**
- État du dossier : **NEEDS_DESIGN_DETAIL**
- Architecture approuvée : **NON**

## 1. Objectif, périmètre et besoins

Compare two ways to integrate partner orders with a synthetic ERP using sourced requirements.

| Exigence | Énoncé | Critère d’acceptation déclaré |
|---|---|---|
| order-acceptance | Make receipt versus ERP processing state explicit | A documented acknowledgment contract exists |
| order-identity | Avoid an ambiguous duplicate business order | Business identity and reconciliation are specified |
| erp-contract | Use an agreed ERP endpoint | The ERP contract and errors have a responsible owner |

## 2. Vue logique déclarée

```mermaid
flowchart LR
  n0["Synthetic Partner"]
  n1["Integration Mediation"]
  n2["Mock ERP"]
  n0 -->|"receive / receive"| n1
  n1 -->|"invoke / invoke"| n2
```

Le diagramme ci-dessus reflète les étapes du besoin, **pas** un protocole validé.

| Participant | Rôle déclaré | Responsabilité / frontière / propriétaire |
|---|---|---|
| partner | External order sender | Submit purchase orders / External sender / partner-owner |
| integration | Mediation layer | Receive orders and call ERP API / Mediation domain / integration-owner |
| erp | ERP order service | Accept or reject sales order operations / Mock ERP trust boundary / erp-owner |

## 3. Alternatives et choix proposé

Candidat proposé : **sync** — décision non approuvée.

### sync — Synchronous API mediation

Proposed baseline pending timeout and semantics qualification.

Bénéfices déclarés : Direct request-response interaction
Inconvénients déclarés : Caller is coupled to ERP response time
Hypothèses : Partner accepts a synchronous response

### durable — Durable asynchronous handoff

Alternative to examine only if business can accept deferred ERP processing.

Bénéfices déclarés : Reception and ERP processing can be decoupled
Inconvénients déclarés : Status management and reconciliation become explicit design responsibilities
Hypothèses : The sender accepts an asynchronous status contract

## 4. Qualités et exigences non fonctionnelles

| Critère | Importance | Réponse proposée | État des preuves | Owner |
|---|---|---|---|---|
| acceptance | mandatory | Response semantics remain open; do not infer ERP persistence from HTTP success | EVIDENCE_GAP | business-owner |
| idempotency | mandatory | Business order identity and reconciliation proposed, not verified | DIVERGENT_DECLARATIONS | erp-owner |
| service | mandatory | Use the documented synthetic service identifier, subject to contract approval | DECLARATIONS_SOURCED_INTERPRETATION_REQUIRED | sap-owner |

## 5. Sécurité, fiabilité, exploitation et autres sujets transverses

| Domaine | Applicabilité déclarée | Proposition | Owner |
|---|---|---|---|
| security | open | OAuth/secret distribution requires security owner review | security-owner |
| reliability | declared | Potential duplicate and unknown outcome must be managed, mechanism unverified | erp-owner |
| observability | declared | Correlate incoming orders and backend requests | integration-owner |
| performance | open | Peak load and timeout bounds not provided | business-owner |
| privacy | not_applicable | Synthetic case claims no personally identifying fields; needs owner confirmation | privacy-owner |
| governance | declared | ADR and approval remain human responsibilities | architect |

## 6. Contraintes, hypothèses et inconnues

- Inconnue `ack-semantics` : Does the partner expect ERP confirmation or only reliable reception? — business-owner

## 7. Risques, scénarios et arbitrage

- `sync/acceptance` — EVIDENCE_GAP (owner : business-owner)
- `sync/idempotency` — DIVERGENT_DECLARATIONS (owner : erp-owner)
- `durable/acceptance` — EVIDENCE_GAP (owner : business-owner)
- `durable/idempotency` — DIVERGENT_DECLARATIONS (owner : erp-owner)
- `durable/service` — DECLARED_UNCERTAINTY (owner : sap-owner)
- Scénarios de robustesse : voir STRESS-REVIEW.md ; hypothèses, non incidents démontrés.
- Graphe de dépendances : voir DEPENDENCY-REVIEW.md ; impacts à réévaluer.

## 8. Décision et limites

**ADR : PROPOSED.** Voir ADR-DRAFT.md ; aucune validation humaine enregistrée.
Contrats et mesures non certifiés par leur seule présence dans ce dossier.
Voir DESIGN-COVERAGE.md pour les lacunes.
