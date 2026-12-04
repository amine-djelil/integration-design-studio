# IAF — Revue assistée par LLM (consultative)

Statut : **NOT_DECIDED** — **NOT_RECORDED**. Aucun contrôle déterministe, ADR ou HLD n’est modifié.

SHA décision : `523c7f219be7ede1a100044e81466d9eee76a0e5112a08f577fffc2debd710b6`
SHA demande : `23fd6cc8a987541783663eeebeddc99aa4ffbd34d45fdf1e5be754305bc2fdcb`

## Observations à qualifier

### synthetic-review-01 — sync/idempotency
Type : ARCHITECTURE_RISK · Preuves : UNVERIFIED_OR_MISSING_EVIDENCE
Observation : A retry after a lost ERP reply may produce an ambiguous business outcome. This is a hypothesis.
Citations déclarées : duplicate-a
Contrôles liés : idempotency
Hypothèses : A response can be lost after the ERP commits
Question : Which owner validates the business idempotency key and reconciliation procedure?
Vérification proposée : Check ERP upsert and status-query contracts with the owner.

