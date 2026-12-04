# IAF — Revue des preuves du General Design

**Ordres EDI — cas fictif de revue** — REVISION_REQUIRED

Cette analyse contrôle des citations et des affirmations **structurées par un humain**. Elle ne vérifie pas à elle seule leur interprétation métier, ne déclare pas une architecture valide et ne remplace pas une décision d’architecte.

- Classification : **synthetic** — conserver localement si non synthétique
- Source PPTX SHA-256 : `4c9324017d61ea9da6e9d986fa897495f75cd3a30b5829cf75e27211e7cd75bf`
- Entrée d’évaluation SHA-256 : `aadf9d1d8de98477a21f9bba70207fa11f45694998ff094738871639ee0ed17b`
- Slides avec texte lisible : 6
- Décision humaine : **NON ENREGISTRÉE**

## Contrôles d’architecture

| ID | Priorité | État documentaire | Responsable |
|---|---|---|---|
| ack | P0 | EVIDENCE_GAP | architect |
| idempotency | P0 | CONFLICTING_DECLARATIONS | ERP owner |
| service | P1 | EVIDENCE_PRESENT_REVIEW_REQUIRED | API owner |

### ack — Acknowledgement contract

**Question :** What does successful receipt mean?

Preuves requises :
- `orders.acknowledgement` ({'phase': 'TO_BE', 'flow': 'orders', 'boundary': 'erp-inbound', 'country': 'XX'}) — **NOT_DOCUMENTED**
Références (documentation, **non** politiques d’entreprise automatiquement applicables) :
- **EIP pattern documentation** — https://www.enterpriseintegrationpatterns.com/patterns/messaging/RequestReply.html (conceptual-reference)
  - Auteurs : Gregor Hohpe, Bobby Woolf ; repère : Request-Reply ; version : Unversioned EIP web page (catalogue v1.6) ; consultation : 2026-11-01
  - Interprétation IAF : IAF proposal to require a documented architecture argument; not a mandatory external policy. ; limites : Conceptual source only; architecture approval and target-specific constraints remain open.

### idempotency — Idempotency on business identity

**Question :** What key governs upsert?

Preuves requises :
- `orders.idempotency-strategy` ({'phase': 'TO_BE', 'flow': 'orders', 'boundary': 'erp-inbound', 'country': 'XX'}) — **CONFLICTING_DECLARATIONS** ; affirmations : duplicate-a, duplicate-b
Références (documentation, **non** politiques d’entreprise automatiquement applicables) :
- **EIP pattern documentation** — https://www.enterpriseintegrationpatterns.com/patterns/messaging/IdempotentReceiver.html (conceptual-reference)
  - Auteurs : Gregor Hohpe, Bobby Woolf ; repère : Idempotent Receiver ; version : Unversioned EIP web page (catalogue v1.6) ; consultation : 2026-11-01
  - Interprétation IAF : IAF proposal to require a documented architecture argument; not a mandatory external policy. ; limites : Conceptual source only; architecture approval and target-specific constraints remain open.

### service — ERP API contract

**Question :** Which API is specified?

Preuves requises :
- `orders.api-service` ({'phase': 'TO_BE', 'flow': 'orders', 'boundary': 'erp-inbound', 'country': 'XX'}) — **DECLARATION_EVIDENCED** ; affirmations : api
Références (documentation, **non** politiques d’entreprise automatiquement applicables) :
- **EIP pattern documentation** — https://www.enterpriseintegrationpatterns.com/patterns/messaging/RequestReply.html (conceptual-reference)
  - Auteurs : Gregor Hohpe, Bobby Woolf ; repère : Request-Reply ; version : Unversioned EIP web page (catalogue v1.6) ; consultation : 2026-11-01
  - Interprétation IAF : IAF proposal to require a documented architecture argument; not a mandatory external policy. ; limites : Conceptual source only; architecture approval and target-specific constraints remain open.

## Affirmations divergentes sur un périmètre déclaré identique

- **SAME_SCOPE_CLAIM_DIVERGENCE** `orders.idempotency-strategy` : duplicate-a, duplicate-b

## Rapprochements entre slides

- **partner-scope : SCOPE_RECONCILIATION_REQUIRED** — Are both descriptions for the same integration? ; propriétaire : architect ; références : partner-overview, partner-detail
- **mft-leg : SCOPE_RECONCILIATION_REQUIRED** — Which segment uses MFT? ; propriétaire : architect ; références : mft-overview, mft-platform

## Vérification de provenance des affirmations

| Affirmation | Fait revendiqué | Slide | Citation | Vérification |
|---|---|---:|---|---|
| partner-overview | orders.partner | 2 | NORTH partner | QUOTE_PRESENT |
| partner-detail | orders.partner | 3 | Partner SOUTH | QUOTE_PRESENT |
| mft-overview | orders.transport | 2 | File - MFT | QUOTE_PRESENT |
| mft-platform | orders.transport | 4 | MFT (SFTP): No | QUOTE_PRESENT |
| sync-pattern | orders.interaction | 5 | Synchronous with Mapping/Transformation | QUOTE_PRESENT |
| volume | orders.average-volume | 6 | 10,000/day | QUOTE_PRESENT |
| api | orders.api-service | 6 | Z_TEST_SALES_ORDER_API | QUOTE_PRESENT |
| duplicate-a | orders.idempotency-strategy | 6 | EDI 850 | QUOTE_PRESENT |
| duplicate-b | orders.idempotency-strategy | 6 | EDI 850 | QUOTE_PRESENT |

## Décision

**À instruire par un architecte habilité.** Aucun statut documentaire ne vaut approbation.

