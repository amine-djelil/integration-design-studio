# IAF — Detailed Design (brouillon)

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

## 1. Flux et échanges détaillés

### receive — receive

- Sens déclaré : `partner` → `integration`
- Contrat(s) référencés : `order-json`
- Exigences : `order-acceptance`, `order-identity`
- Mode de communication : synchronous
- Owner : integration-owner
- Acquittement : Acknowledgement semantics unknown; business owner to confirm
- Gestion des erreurs : Source error contract not specified; do not automatically retry unknown results
- Idempotence/réconciliation : Order identity to be reviewed with ERP owner
- Authentification et sécurité : Authentication mechanism pending security review
- Supervision et corrélation : Correlation identifier to be agreed in detailed contract
- Affirmations sourcées : aucune attachée
- Hypothèses du détail : Proposed synchronous request, not an attested partner contract

Les éléments ci-dessus sont des **propositions humaines non validées**.

### invoke — invoke

- Sens déclaré : `integration` → `erp`
- Contrat(s) référencés : `order-json`
- Exigences : `order-identity`, `erp-contract`
- Mode de communication : synchronous
- Owner : erp-owner
- Acquittement : **NOT_SPECIFIED**
- Gestion des erreurs : Distinguish technical failure, functional rejection and ambiguous result
- Idempotence/réconciliation : **NOT_SPECIFIED**
- Authentification et sécurité : Use an approved client identity; exact scheme not specified
- Supervision et corrélation : Trace calls using request correlation key; storage policy to define
- Affirmations sourcées : `api`
- Hypothèses du détail : Backend API exists in synthetic document

Les éléments ci-dessus sont des **propositions humaines non validées**.

## 2. Contrats d’interface

### order-json

- Version déclarée : demo-0.1 ; format : JSON
- Empreinte déclarée : `e291017d1b4095249e21a734e0c69ed9714139ab6af317b7427a0ad4132f3a06` (**fichier non vérifié**)
- Propriétés des données : Order body mapped to synthetic ERP fields, details to validate
- Sémantique des erreurs : Distinguish rejection from unknown outcome; response codes to define
- Compatibilité/versionnement : **NOT_SPECIFIED**
- Plan de vérification : Review field-level schema with ERP owner and sign off
- Responsable : erp-owner

## 3. Éléments transverses et critères

### security

- État : open
- Déclaration : OAuth/secret distribution requires security owner review
- Plan de vérification : Review credential lifecycle
- Exigences liées : erp-contract
- Contrôles liés : service

### reliability

- État : declared
- Déclaration : Potential duplicate and unknown outcome must be managed, mechanism unverified
- Plan de vérification : Review idempotence and recovery design
- Exigences liées : order-identity
- Contrôles liés : idempotency

### observability

- État : declared
- Déclaration : Correlate incoming orders and backend requests
- Plan de vérification : Verify correlation fields in contract
- Exigences liées : order-acceptance
- Contrôles liés : ack

### performance

- État : open
- Déclaration : Peak load and timeout bounds not provided
- Plan de vérification : Collect accepted response SLA and peak distribution
- Exigences liées : order-acceptance
- Contrôles liés : ack

### privacy

- État : not_applicable
- Déclaration : Synthetic case claims no personally identifying fields; needs owner confirmation
- Plan de vérification : Check payload classification and data inventory
- Exigences liées : erp-contract
- Contrôles liés : service

### governance

- État : declared
- Déclaration : ADR and approval remain human responsibilities
- Plan de vérification : Record committee sign-off
- Exigences liées : erp-contract
- Contrôles liés : service

### Critère acceptance

- Question : Does the response mean received or persisted in ERP?
- Réponse proposée : Response semantics remain open; do not infer ERP persistence from HTTP success
- Preuves : EVIDENCE_GAP ; validité sémantique : NOT_VERIFIED
- Vérification : Document and approve acceptance contract
- Contrôles : ack

### Critère idempotency

- Question : How is a repeated business order identified and reconciled?
- Réponse proposée : Business order identity and reconciliation proposed, not verified
- Preuves : DIVERGENT_DECLARATIONS ; validité sémantique : NOT_VERIFIED
- Vérification : Confirm de-duplication key and uncertain result handling
- Contrôles : idempotency

### Critère service

- Question : Are interface contracts and functional errors described?
- Réponse proposée : Use the documented synthetic service identifier, subject to contract approval
- Preuves : DECLARATIONS_SOURCED_INTERPRETATION_REQUIRED ; validité sémantique : NOT_VERIFIED
- Vérification : Obtain full request, response and error schema
- Contrôles : service

## 4. Références externes et provenance

Les références proviennent de la revue existante ; leur applicabilité reste à qualifier.
- Contrôle `ack` : EIP pattern documentation — https://www.enterpriseintegrationpatterns.com/patterns/messaging/RequestReply.html ; auteurs : Gregor Hohpe, Bobby Woolf ; version : Unversioned EIP web page (catalogue v1.6) ; repère : Request-Reply ; consulté : 2026-11-01 ; interprétation : IAF proposal to require a documented architecture argument; not a mandatory external policy. ; limite : Conceptual source only; architecture approval and target-specific constraints remain open.
- Contrôle `idempotency` : EIP pattern documentation — https://www.enterpriseintegrationpatterns.com/patterns/messaging/IdempotentReceiver.html ; auteurs : Gregor Hohpe, Bobby Woolf ; version : Unversioned EIP web page (catalogue v1.6) ; repère : Idempotent Receiver ; consulté : 2026-11-01 ; interprétation : IAF proposal to require a documented architecture argument; not a mandatory external policy. ; limite : Conceptual source only; architecture approval and target-specific constraints remain open.
- Contrôle `service` : EIP pattern documentation — https://www.enterpriseintegrationpatterns.com/patterns/messaging/RequestReply.html ; auteurs : Gregor Hohpe, Bobby Woolf ; version : Unversioned EIP web page (catalogue v1.6) ; repère : Request-Reply ; consulté : 2026-11-01 ; interprétation : IAF proposal to require a documented architecture argument; not a mandatory external policy. ; limite : Conceptual source only; architecture approval and target-specific constraints remain open.

## 5. Points ouverts et conformité

Voir DESIGN-COVERAGE.md. **Aucune approbation, conformité ou plan de déploiement attestés.**
