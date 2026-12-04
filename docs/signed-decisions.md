[Version française](signed-decisions.fr.md)

# Signed decision records (SSH signatures, optional)

Decision records of a dossier (`iaf-dossier-decision/0.1`, append-only, SHA-256 chained, see
[ADR-033](decisions/ADR-033.md)) are declarations by the local OS account:
`approval: DECLARED_NOT_AUTHENTICATED`. IAF has no identity system. The hash chain detects an edit,
but anyone with write access can rewrite a record and recompute every hash.

You can add an **OpenSSH signature** to a record, so that it can be verified. This is the same
mechanism as git SSH commit signing: `ssh-keygen -Y sign` with a namespace, then
`ssh-keygen -Y verify` against an `allowed_signers` file that you manage. See
[ADR-036](decisions/ADR-036.md) (proposed).

## What a signature proves, and what it does not

A verified signature proves one thing: **whoever signed holds the private key whose public key is
listed for that principal in an `allowed_signers` file of this root or dossier**, and the signed
record has not changed since.

It does **not** prove:

- who the person is: a principal (`alice@example`) is a label written in a file;
- organizational authority (a mandate, a role, a board approval);
- that the `allowed_signers` file itself is legitimate. Whoever can write it decides who is "allowed".

Keep the trust file under the same control as the dossiers (version control, review of changes),
or keep a copy elsewhere and compare its SHA-256 (exports state it).

## Requirements

- The OpenSSH client (`ssh-keygen`, OpenSSH 8.2 or later; `-Y check-novalidate` and `-Y verify` are used).
  IAF looks it up on the `PATH`; `IAF_SSH_KEYGEN=/path/to/ssh-keygen` overrides the lookup.
- When `ssh-keygen` is absent, **signing is unavailable** (`SIGNING_UNAVAILABLE`) and existing
  signatures are reported **`UNVERIFIABLE`**. Nothing is blocked in that case: IAF cannot tell
  whether they are valid. Structural problems (wrong namespace, fingerprint that does not match the
  embedded key) are still reported `SIGNATURE_INVALID`.
- No new Python dependency: `ssh-keygen` runs as a subprocess with a timeout.

## Create the trust file

`<root>/allowed_signers` (all dossiers of the root) and, optionally,
`<root>/dossiers/<id>/allowed_signers` (one dossier). The format is the OpenSSH one
(`man ssh-keygen`, section ALLOWED SIGNERS). Restrict each key to the `iaf-decision` namespace:

```sh
# a dedicated key (recommended), or an existing one
ssh-keygen -t ed25519 -C you@example -f ~/.ssh/iaf_decisions
# one line per principal and key
printf '%s namespaces="iaf-decision" %s\n' you@example "$(cut -d' ' -f1,2 ~/.ssh/iaf_decisions.pub)" >> ~/IAF-projects/allowed_signers
```

A key listed without `namespaces="iaf-decision"` is accepted for every namespace; one listed for
another namespace (for example `git`) is not trusted for decisions.

## Sign

The web application **never handles private keys**. Under each unsigned record, the Studio decision
view and the review decision panel show the exact command and the SHA-256 of the bytes to sign:

```sh
iaf decision-sign --root ~/IAF-projects --dossier p-... --record 1 --key ~/.ssh/id_ed25519 --principal you@example
```

- `--record N` (or `latest`): signs an existing record. The record stays byte for byte as written; an
  attestation record `iaf-dossier-signature/0.1` is appended to the chain. Several people can sign
  the same record (co-signature); the same key and principal twice is refused (`SIGNATURE_DUPLICATE`).
- Sign at decision time: `iaf decision-record --root R --dossier ID --outcome approve --rationale "..."
  --sign-key ~/.ssh/id_ed25519 --principal you@example --yes`. The record carries an embedded
  `signature` block. Review dossiers accept `--minutes`, `--exception` and `--expected-records`;
  design dossiers record against the current run (`--resolutions-file` for human resolutions).
- `--key` is a private key file, or a public key file whose private key is held by `ssh-agent`.
- Close the application or make sure nobody records a decision on the dossier meanwhile: signing
  takes the dossier lock (`DOSSIER_BUSY` otherwise).

## Verify

Verification runs wherever records are read: the Studio decision view, the review decision panel,
every write (refused behind an invalid signature), `iaf migrate-dossiers` (before and after), replay
of a design dossier, and exports. `iaf decision-verify --root R [--dossier ID]` verifies every
dossier and exits 1 if one fails.

| Approval status of the latest verdict | Meaning | Effect |
|---|---|---|
| `DECLARED_NOT_AUTHENTICATED` | unsigned | as before |
| `SIGNED_VERIFIED` | valid signature, principal and key listed in the dossier's or the root's `allowed_signers` | `signers` names the principals |
| `SIGNED_UNTRUSTED` | valid signature, signer not listed | shown as such |
| `SIGNATURE_UNVERIFIABLE` | `ssh-keygen` absent | shown as such, nothing blocked |
| `SIGNATURE_INVALID` | the signature does not match the record (record or signature changed after signing), malformed block, wrong namespace or fingerprint | **like a broken chain**: read-only display with an alert, only the records before it shown, every write and the design export refused (`DOSSIER_INTEGRITY`) |

To check a signature yourself, independently of IAF:

```sh
iaf decision-canonical --root R --dossier ID --record 1 --output record.bin
# copy the armored "signature" of the record into record.sig, then
ssh-keygen -Y verify -f R/allowed_signers -I you@example -n iaf-decision -s record.sig < record.bin
```

## Signed bytes, precisely

The signature covers the record **as stored, minus its `signature` and `sha256` fields**, serialised
as IAF canonical JSON: UTF-8, keys sorted, separators `,` and `:` without spaces, no ASCII escaping,
no NaN (`iaf.model.canonical`). This includes `schema`, `seq`, `id`, `dossier` (id and kind),
`recorded_at`, `outcome`, `rationale`, `minutes`, `exceptions`, `actor`, `approval`, `target` (the
run and version of a design, or the result fingerprints of a review), `previous` and
`prev_sha256`: a signature therefore also commits to the chain before the record. The bytes are
the same whether the signature is embedded or added later. The SSH namespace is `iaf-decision`.

## Record contract

- `iaf-dossier-decision/0.1` gains an optional `signature` block
  `{scheme: "ssh-sig", namespace: "iaf-decision", signer_principal, public_key_fingerprint ("SHA256:..."), signature (armored)}`,
  covered by the record's `sha256`. Records without it are unchanged and stay valid; the schema
  version is not bumped (an optional field; earlier versions verify such a record as before).
- `iaf-dossier-signature/0.1` (new record type in the same chain): `seq`, `id` (`ds-...`), `dossier`,
  `recorded_at`, `signs {seq, id, sha256, canonical_sha256}` (must match an earlier decision record
  exactly), `signature`, `actor`, `previous`, `prev_sha256`, `sha256`. IAF 1.29 and earlier do not
  know this record type and report the chain BROKEN at it (they fail closed).
- Payloads: `decision_chain.cause` (`HASH_CHAIN` or `SIGNATURE_INVALID`) and
  `decision_chain.signatures` (`status`, `tool`, `allowed_signers` with scope, SHA-256 and entry
  count, `results` per signature, `unsigned` with `canonical_sha256` and `command`);
  `approval.signers`.
- Exports: `decision-signatures.json` (`iaf-decision-signatures/0.1`): chain status, verification as
  seen by the exporting computer, every armored signature, and the SHA-256 of each `allowed_signers`
  file used. A recipient re-verifies; nothing in it is to be trusted as such.

## Audit log

`decision.sign` (record, signed record, key fingerprint, verification status),
`decision.sign_refused` (error code) and `decision.verify_failed` (write refused, or
`iaf decision-verify`, with the reason and key fingerprint). Principals are not written to the log
(identifiers and digests only).
