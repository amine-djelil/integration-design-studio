"""Optional SSH signatures on dossier decision records (ADR-036, proposed).

IAF has no identity system: a decision record is declared by the local OS account
(``approval: DECLARED_NOT_AUTHENTICATED``). This module lets a person attach an OpenSSH signature
to a record, with the same mechanism as git SSH commit signing: ``ssh-keygen -Y sign`` with a
namespace, ``ssh-keygen -Y verify`` against an ``allowed_signers`` file that the user manages.
No new runtime dependency: ``ssh-keygen`` is invoked as a subprocess with a timeout; when it is
absent, signing is unavailable and verification reports ``UNVERIFIABLE``.

What a valid signature proves, and nothing more: the holder of the private key whose public key
is listed for ``signer_principal`` in an ``allowed_signers`` file of this root (or of this
dossier) signed exactly these bytes. Whoever can write that file decides who is "allowed"; IAF
does not know who a principal is, nor whether that person has any authority in an organization.

**Signed bytes** (``canonical_bytes``): the record as stored, minus its ``signature`` and
``sha256`` fields, serialised as IAF canonical JSON (UTF-8, keys sorted, separators ``,`` and
``:``, no ASCII escaping, no NaN). They therefore include ``schema``, ``seq``, ``id``, ``dossier``
(id and kind), ``recorded_at``, ``outcome``, ``rationale``, ``minutes``, ``exceptions``,
``actor``, ``approval``, ``target`` (the run or review-result pin), ``previous`` and
``prev_sha256`` (so a signature also commits to the chain before the record). The same bytes are
signed whether the signature is embedded at decision time or added later by a signature record.

**Record contract.** A decision record (``iaf-dossier-decision/0.1``) may carry an optional
``signature`` block ``{scheme: 'ssh-sig', namespace: 'iaf-decision', signer_principal,
public_key_fingerprint, signature}``; it is covered by the record's chain hash. A record signed
later gets an appended attestation record ``iaf-dossier-signature/0.1`` in the same chain, whose
``signs`` names the signed record (``seq``, ``id``, ``sha256``, ``canonical_sha256``).
"""
import base64
import hashlib
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile

from .model import canonical, digest, fail

NAMESPACE = 'iaf-decision'
SCHEME = 'ssh-sig'
SIGNATURE_SCHEMA = 'iaf-dossier-signature/0.1'
ALLOWED_SIGNERS = 'allowed_signers'
BLOCK_KEYS = frozenset({'scheme', 'namespace', 'signer_principal', 'public_key_fingerprint', 'signature'})
PRINCIPAL = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._@+-]{0,127}$')
MAX_SIGNATURE = 16384
MAX_TRUST_FILE = 256 * 1024
TIMEOUT = 20
# Verification results of one signature.
VERIFIED, UNTRUSTED, INVALID, UNVERIFIABLE = 'VERIFIED', 'UNTRUSTED', 'INVALID', 'UNVERIFIABLE'
# Approval status of a dossier's latest verdict.
DECLARED = 'DECLARED_NOT_AUTHENTICATED'
APPROVAL = {VERIFIED: 'SIGNED_VERIFIED', UNTRUSTED: 'SIGNED_UNTRUSTED', INVALID: 'SIGNATURE_INVALID',
            UNVERIFIABLE: 'SIGNATURE_UNVERIFIABLE'}
_CACHE = {}
_CACHE_LIMIT = 4096


def ssh_keygen():
    """Path of ``ssh-keygen`` (``IAF_SSH_KEYGEN`` overrides the lookup), or None when absent."""
    configured = os.environ.get('IAF_SSH_KEYGEN')
    if configured:
        return configured if Path(configured).is_file() and os.access(configured, os.X_OK) else None
    return shutil.which('ssh-keygen')


def tool_status():
    return 'AVAILABLE' if ssh_keygen() else 'UNAVAILABLE'


def canonical_bytes(record):
    """The exact bytes a signature covers (see the module docstring)."""
    return canonical({k: v for k, v in record.items() if k not in ('signature', 'sha256')})


def canonical_sha256(record):
    return hashlib.sha256(canonical_bytes(record)).hexdigest()


def _run(arguments, message, timeout=TIMEOUT):
    tool = ssh_keygen()
    if tool is None:
        return None
    try:
        return subprocess.run([tool, *arguments], input=message, capture_output=True, timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError):
        return None


def _read_string(blob, offset):
    if offset + 4 > len(blob):
        raise ValueError('truncated')
    size = int.from_bytes(blob[offset:offset + 4], 'big')
    end = offset + 4 + size
    if end > len(blob):
        raise ValueError('truncated')
    return blob[offset + 4:end], end


def parse_armor(armored):
    """``{key_type, fingerprint, namespace, hash}`` of an armored SSHSIG, or raise ValueError."""
    if not isinstance(armored, str) or len(armored) > MAX_SIGNATURE:
        raise ValueError('not an armored signature')
    lines = [line.strip() for line in armored.strip().splitlines()]
    if len(lines) < 3 or lines[0] != '-----BEGIN SSH SIGNATURE-----' or lines[-1] != '-----END SSH SIGNATURE-----':
        raise ValueError('not an armored SSH signature')
    blob = base64.b64decode(''.join(lines[1:-1]), validate=True)
    if blob[:6] != b'SSHSIG' or int.from_bytes(blob[6:10], 'big') != 1:
        raise ValueError('not an SSHSIG version 1 blob')
    public_key, offset = _read_string(blob, 10)
    namespace, offset = _read_string(blob, offset)
    _, offset = _read_string(blob, offset)  # reserved
    hash_name, offset = _read_string(blob, offset)
    _, offset = _read_string(blob, offset)  # signature
    key_type, _ = _read_string(public_key, 0)
    return {'key_type': key_type.decode('ascii', 'replace'),
            'fingerprint': 'SHA256:' + base64.b64encode(hashlib.sha256(public_key).digest()).decode('ascii').rstrip('='),
            'namespace': namespace.decode('utf-8', 'replace'), 'hash': hash_name.decode('ascii', 'replace')}


def check_principal(principal):
    if not isinstance(principal, str) or not PRINCIPAL.fullmatch(principal):
        fail('SIGNATURE_PRINCIPAL', 'The principal is an identifier such as you@example (letters, digits, . _ @ + -; '
             'no spaces or commas), as written in the allowed_signers file')
    return principal


def sign(message, key, principal):
    """Sign ``message`` with ``ssh-keygen -Y sign`` and return the record's ``signature`` block.

    ``key`` is a private key file, or a public key file whose private key is held by ssh-agent.
    The new signature is checked (``-Y check-novalidate``) before it is returned."""
    check_principal(principal)
    if ssh_keygen() is None:
        fail('SIGNING_UNAVAILABLE', 'ssh-keygen (OpenSSH) was not found on this computer: signing is unavailable. '
             'Install the OpenSSH client, or set IAF_SSH_KEYGEN to its path')
    key = Path(os.path.expanduser(str(key)))
    if not key.is_file():
        fail('SIGNING_KEY', 'Signing key file not found: ' + str(key))
    with tempfile.TemporaryDirectory(prefix='iaf-sign-') as folder:
        data = Path(folder) / 'record.json'
        data.write_bytes(message)
        result = _run(['-Y', 'sign', '-q', '-f', str(key), '-n', NAMESPACE, str(data)], b'')
        target = Path(folder) / 'record.json.sig'
        if result is None or result.returncode != 0 or not target.is_file():
            detail = (result.stderr.decode('utf-8', 'replace').strip()[:300] if result is not None else 'timeout or execution error')
            fail('SIGNING_FAILED', 'ssh-keygen -Y sign failed: ' + detail)
        armored = target.read_text(encoding='ascii')
    try:
        parsed = parse_armor(armored)
    except ValueError as exc:
        fail('SIGNING_FAILED', 'ssh-keygen produced an unreadable signature: ' + str(exc))
    block = {'scheme': SCHEME, 'namespace': NAMESPACE, 'signer_principal': principal,
             'public_key_fingerprint': parsed['fingerprint'], 'signature': armored}
    if _check(message, armored) is not True:
        fail('SIGNING_FAILED', 'The new signature does not verify')
    return block


def signer(key, principal):
    """A callable for :func:`iaf.dossier_store.append_decision` (``signer=``)."""
    check_principal(principal)
    return lambda message: sign(message, key, principal)


def _check(message, armored):
    """True / False from ``-Y check-novalidate``; None if it could not run."""
    with tempfile.TemporaryDirectory(prefix='iaf-verify-') as folder:
        sig = Path(folder) / 'record.sig'
        sig.write_text(armored, encoding='ascii', newline='\n')
        result = _run(['-Y', 'check-novalidate', '-n', NAMESPACE, '-s', str(sig)], message)
    if result is None:
        return None
    return result.returncode == 0


def _verify_against(message, armored, principal, trust_file):
    with tempfile.TemporaryDirectory(prefix='iaf-verify-') as folder:
        sig = Path(folder) / 'record.sig'
        sig.write_text(armored, encoding='ascii', newline='\n')
        result = _run(['-Y', 'verify', '-f', str(trust_file), '-I', principal, '-n', NAMESPACE, '-s', str(sig)], message)
    return result is not None and result.returncode == 0


def trust_files(dossier_path, root):
    """``[(scope, path, bytes)]``: the dossier's then the root's ``allowed_signers``, when present."""
    rows = []
    for scope, folder in (('dossier', dossier_path), ('root', root)):
        if folder is None:
            continue
        file = Path(folder) / ALLOWED_SIGNERS
        if file.is_file() and not file.is_symlink() and file.stat().st_size <= MAX_TRUST_FILE:
            rows.append((scope, file, file.read_bytes()))
    return rows


def trust_summary(files):
    """What an export or a page says about the trust files: scope, SHA-256 and entry count."""
    out = []
    for scope, _, data in files:
        entries = [line for line in data.decode('utf-8', 'replace').splitlines() if line.strip() and not line.lstrip().startswith('#')]
        out.append({'scope': scope, 'file': ALLOWED_SIGNERS, 'sha256': hashlib.sha256(data).hexdigest(), 'entries': len(entries)})
    return out


def verify(message, block, files):
    """Verify one ``signature`` block over ``message`` against the trust ``files``.

    Returns ``{status, principal, fingerprint, key_type, trusted_by, reason}`` where status is
    VERIFIED (valid and the principal's key is listed), UNTRUSTED (valid, not listed),
    INVALID (malformed, wrong namespace, fingerprint mismatch or not matching the bytes) or
    UNVERIFIABLE (ssh-keygen unavailable)."""
    principal = block.get('signer_principal') if isinstance(block, dict) else None
    fingerprint = block.get('public_key_fingerprint') if isinstance(block, dict) else None
    out = {'principal': principal if isinstance(principal, str) else None,
           'fingerprint': fingerprint if isinstance(fingerprint, str) else None,
           'key_type': None, 'trusted_by': None}
    if (not isinstance(block, dict) or set(block) != BLOCK_KEYS or block['scheme'] != SCHEME
            or block['namespace'] != NAMESPACE or not isinstance(principal, str) or not PRINCIPAL.fullmatch(principal)):
        return {**out, 'status': INVALID, 'reason': 'MALFORMED_SIGNATURE_BLOCK'}
    try:
        parsed = parse_armor(block['signature'])
    except (ValueError, TypeError):
        return {**out, 'status': INVALID, 'reason': 'UNREADABLE_SIGNATURE'}
    out['key_type'] = parsed['key_type']
    if parsed['namespace'] != NAMESPACE:
        return {**out, 'status': INVALID, 'reason': 'NAMESPACE_MISMATCH'}
    if parsed['fingerprint'] != fingerprint:
        return {**out, 'status': INVALID, 'reason': 'FINGERPRINT_MISMATCH'}
    key = digest({'m': hashlib.sha256(message).hexdigest(), 'b': block,
                  't': [(scope, hashlib.sha256(data).hexdigest()) for scope, _, data in files], 'tool': ssh_keygen()})
    if key in _CACHE:
        return {**out, **_CACHE[key]}
    checked = _check(message, block['signature'])
    if checked is None:
        return {**out, 'status': UNVERIFIABLE, 'reason': 'SSH_KEYGEN_UNAVAILABLE'}
    if checked is False:
        result = {'status': INVALID, 'reason': 'SIGNATURE_DOES_NOT_MATCH_RECORD'}
    else:
        result = {'status': UNTRUSTED, 'reason': 'SIGNER_NOT_IN_ALLOWED_SIGNERS' if files else 'NO_ALLOWED_SIGNERS_FILE'}
        for scope, file, _ in files:
            if _verify_against(message, block['signature'], principal, file):
                result = {'status': VERIFIED, 'reason': None, 'trusted_by': scope}
                break
    if len(_CACHE) >= _CACHE_LIMIT:
        _CACHE.clear()
    _CACHE[key] = result
    return {**out, **result}


def shell_quote(text):
    """Quote a path for the user's shell: POSIX single quotes, or Windows double quotes (cmd and PowerShell)."""
    if os.name == 'nt':
        return '"' + text + '"' if any(c in text for c in ' \t&()^|<>%!;,=\'') else text
    return shlex.quote(text)


def sign_command(root, identifier, seq):
    """The exact CLI command the page shows for an unsigned record (the web app never signs)."""
    return ('iaf decision-sign --root ' + shell_quote(str(root) if root else '<root>') + ' --dossier ' + identifier
            + ' --record ' + str(seq) + ' --key ~/.ssh/id_ed25519 --principal you@example')


def verify_records(records, dossier_path, root, identifier=None):
    """Signature verification of a hash-verified chain prefix (both record types).

    Returns ``(results, first_invalid_seq, report)``. ``report`` is what readers display:
    ``status`` (NONE, VERIFIED, UNTRUSTED, UNVERIFIABLE or INVALID: the worst result), ``tool``,
    ``allowed_signers`` (scope, SHA-256, entries), ``results`` (one per signature) and
    ``unsigned`` (decision records without any signature, with the canonical SHA-256 to sign and
    the exact command)."""
    files = trust_files(dossier_path, root)
    by_seq = {r['seq']: r for r in records}
    results, invalid = [], None
    signed = set()
    for record in records:
        if record.get('schema') == SIGNATURE_SCHEMA:
            target = by_seq.get((record.get('signs') or {}).get('seq'))
            message = canonical_bytes(target) if target else b''
            row = verify(message, record.get('signature'), files)
            row.update({'seq': record['seq'], 'signs': target['seq'] if target else None, 'embedded': False})
        elif 'signature' in record:
            row = verify(canonical_bytes(record), record['signature'], files)
            row.update({'seq': record['seq'], 'signs': record['seq'], 'embedded': True})
        else:
            continue
        results.append(row)
        if row['status'] == INVALID and invalid is None:
            invalid = row['seq']
        elif row['status'] != INVALID:
            signed.add(row['signs'])
    statuses = {r['status'] for r in results}
    worst = next((s for s in (INVALID, UNVERIFIABLE, UNTRUSTED, VERIFIED) if s in statuses), 'NONE')
    unsigned = [{'seq': r['seq'], 'id': r['id'], 'canonical_sha256': canonical_sha256(r),
                 'command': sign_command(root, identifier or (r.get('dossier') or {}).get('id', '<id>'), r['seq'])}
                for r in records if r.get('schema') != SIGNATURE_SCHEMA and r['seq'] not in signed
                and (invalid is None or r['seq'] < invalid)]
    report = {'status': worst, 'tool': tool_status(), 'namespace': NAMESPACE, 'scheme': SCHEME,
              'allowed_signers': trust_summary(files), 'results': results, 'unsigned': unsigned,
              'proves': 'KEY_POSSESSION_LISTED_IN_USER_MANAGED_ALLOWED_SIGNERS_NOT_ORGANIZATIONAL_AUTHORITY'}
    return results, invalid, report


def approval_status(record, results):
    """Approval status of one decision record from the signature results that concern it."""
    mine = {r['status'] for r in results if r.get('signs') == record['seq']}
    for status in (INVALID, VERIFIED, UNTRUSTED, UNVERIFIABLE):
        if status in mine:
            return APPROVAL[status]
    return DECLARED


EXPORT_SCHEMA = 'iaf-decision-signatures/0.1'


def export_provenance(chain, records=()):
    """``decision-signatures.json`` of an export: the chain and signature verification as seen by
    the exporting computer, each signature (armored, as recorded) and the SHA-256 of every
    ``allowed_signers`` file used. A recipient re-verifies with ssh-keygen; nothing here is trusted."""
    signatures = chain.get('signatures') or {}
    blocks = []
    for record in records:
        if 'signature' in record:
            blocks.append({'seq': record['seq'], 'record': record['id'], 'schema': record['schema'],
                           'signs': (record.get('signs') or {}).get('seq', record['seq']), 'signature': record['signature']})
    return {'schema': EXPORT_SCHEMA,
            'chain': {k: chain.get(k) for k in ('status', 'cause', 'broken_at', 'verified', 'files')},
            'status': signatures.get('status', 'NONE'), 'tool_at_export': signatures.get('tool', tool_status()),
            'scheme': SCHEME, 'namespace': NAMESPACE, 'allowed_signers': signatures.get('allowed_signers', []),
            'results': signatures.get('results', []), 'signatures': blocks,
            'signed_bytes': 'IAF canonical JSON of the decision record without its signature and sha256 fields',
            'proves': signatures.get('proves', 'KEY_POSSESSION_LISTED_IN_USER_MANAGED_ALLOWED_SIGNERS_NOT_ORGANIZATIONAL_AUTHORITY')}
