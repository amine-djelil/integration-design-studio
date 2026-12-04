"""One dossier store for both entry points (ADR-033 step 3, v1.27.0).

Layout of a project root::

    <root>/dossiers/<id>/                 one folder per dossier, design (p-...) or review (r-...)
        dossier.json                      iaf-dossier/0.1: id, kind, created_at (written once)
        decisions/000001.json ...         iaf-dossier-decision/0.1, append-only, hash-chained; optional
                                          iaf-dossier-signature/0.1 attestations in the same chain (ADR-036)
        allowed_signers                   optional, user-managed SSH trust file for this dossier (ADR-036)
        .application.lock                 per-dossier OS lock (never unlinked)
        <kind payload>                    design: project.json, generations/, origin.json
                                          review: metadata.json, inputs/, evidence/, reports/
    <root>/dossiers/_archived/<id>/       archived dossiers, same layout plus archived.json
    <root>/dossiers/.archive-move.lock    root move lock (archive/restore of any dossier)

The kind payload is the one the Studio and the workbench always wrote; it is kept byte for byte
so that replay (ADR-032) and review recomputation are unchanged by the move. What is unified is
the location, the locks, the listing and the decision record.

Legacy layout (before v1.27.0, still readable, never written): ``<root>/p-...``,
``<root>/_archived/p-...``, ``<root>/review-workbench/r-...`` and
``<root>/review-workbench/_archived/r-...``. Any write to a legacy dossier is refused with
``MIGRATION_REQUIRED``; ``iaf migrate-dossiers`` moves them, verified by replay.

Lock order (T-F06): the root move lock first, then the dossier lock, never the reverse.
"""
import contextlib
import datetime
import getpass
import os
from pathlib import Path
import re
import uuid

from .model import FrameworkError, digest, fail, read_json
from .store import atomic_json, waiting_lock

BASE = 'dossiers'
ARCHIVE = '_archived'
MANIFEST = 'dossier.json'
DECISIONS = 'decisions'
LOCK = '.application.lock'
MOVE_LOCK = '.archive-move.lock'
DOSSIER_SCHEMA = 'iaf-dossier/0.1'
DECISION_SCHEMA = 'iaf-dossier-decision/0.1'
SIGNATURE_SCHEMA = 'iaf-dossier-signature/0.1'  # ADR-036: attestation appended to the decision chain
LEGACY_REVIEW_DIR = 'review-workbench'
PATTERNS = {'design': re.compile(r'^p-[0-9a-f]{32}$'), 'review': re.compile(r'^r-[a-f0-9]{24}$')}
# Files the unified store adds beside the kind payload; everything else is the payload.
STORE_FILES = (MANIFEST, DECISIONS)
DECLARED = 'DECLARED_NOT_AUTHENTICATED'
OUTCOMES = ('approve', 'approve_with_exceptions', 'reject', 'defer', 'minutes')
MAX_RECORDS = 1000
MAX_TEXT = 20000


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def kind_of(identifier):
    for kind, pattern in PATTERNS.items():
        if isinstance(identifier, str) and pattern.fullmatch(identifier):
            return kind
    return None


class Layout:
    """Where dossiers of one project root live, in the unified store and in the legacy layout."""

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.base = self.root / BASE

    def _check(self, identifier, kind):
        if kind_of(identifier) != kind:
            fail('NOT_FOUND', 'Unknown dossier')
        return identifier

    def active(self, identifier, kind):
        return self.base / self._check(identifier, kind)

    def archived(self, identifier, kind):
        return self.base / ARCHIVE / self._check(identifier, kind)

    def legacy_active(self, identifier, kind):
        self._check(identifier, kind)
        return self.root / identifier if kind == 'design' else self.root / LEGACY_REVIEW_DIR / identifier

    def legacy_archived(self, identifier, kind):
        self._check(identifier, kind)
        return (self.root / ARCHIVE / identifier if kind == 'design'
                else self.root / LEGACY_REVIEW_DIR / ARCHIVE / identifier)

    def locate(self, identifier, kind):
        """``(path, legacy)``: the unified store wins; otherwise a legacy folder; otherwise the
        (missing) unified path, so that callers report NOT_FOUND consistently."""
        new = self.active(identifier, kind)
        if new.is_dir() and not new.is_symlink():
            return new, False
        old = self.legacy_active(identifier, kind)
        if old.is_dir() and not old.is_symlink():
            return old, True
        return new, False

    def locate_archived(self, identifier, kind):
        new = self.archived(identifier, kind)
        if new.is_dir() and not new.is_symlink():
            return new, False
        old = self.legacy_archived(identifier, kind)
        if old.is_dir() and not old.is_symlink():
            return old, True
        return new, False

    def _scan(self, folders, kind, marker):
        seen, rows = set(), []
        for folder, legacy in folders:
            if not folder.is_dir():
                continue
            for item in sorted(folder.iterdir()):
                if item.name in seen or item.is_symlink() or not item.is_dir() or kind_of(item.name) != kind:
                    continue
                if marker and not (item / marker).is_file():
                    continue
                seen.add(item.name)
                rows.append((item, legacy))
        return rows

    def iter_active(self, kind, marker=None):
        legacy = self.root if kind == 'design' else self.root / LEGACY_REVIEW_DIR
        return self._scan([(self.base, False), (legacy, True)], kind, marker)

    def iter_archived(self, kind):
        legacy = self.root / ARCHIVE if kind == 'design' else self.root / LEGACY_REVIEW_DIR / ARCHIVE
        return self._scan([(self.base / ARCHIVE, False), (legacy, True)], kind, None)

    def legacy_inventory(self):
        """Every legacy dossier folder: ``[{id, kind, state, path}]`` (state: active|archived)."""
        rows = []
        for kind, marker in (('design', 'project.json'), ('review', 'metadata.json')):
            for item, legacy in self.iter_active(kind, marker):
                if legacy:
                    rows.append({'id': item.name, 'kind': kind, 'state': 'active', 'path': item})
            for item, legacy in self.iter_archived(kind):
                if legacy:
                    rows.append({'id': item.name, 'kind': kind, 'state': 'archived', 'path': item})
        return rows

    def migration_status(self):
        rows = self.legacy_inventory()
        counts = {'design': sum(r['kind'] == 'design' for r in rows), 'review': sum(r['kind'] == 'review' for r in rows)}
        return {'available': bool(rows), 'legacy': counts,
                'command': 'iaf migrate-dossiers --root <root> --dry-run, then --apply'}

    def moving(self):
        """Root move lock: serialises the archive/restore folder moves of every dossier."""
        self.base.mkdir(mode=0o700, parents=True, exist_ok=True)
        return waiting_lock(self.base / MOVE_LOCK)


def writable(path, legacy):
    if legacy:
        fail('MIGRATION_REQUIRED', 'This dossier is stored in the pre-1.27 layout and is read-only: '
             'run `iaf migrate-dossiers --root <root> --apply` (it is verified by replay and reversible)')
    return path


def write_manifest(path, identifier, kind, created_at=None):
    target = path / MANIFEST
    if not target.is_file():
        atomic_json(target, {'schema': DOSSIER_SCHEMA, 'id': identifier, 'kind': kind,
                             'created_at': created_at or now()})


@contextlib.contextmanager
def dossier_lock(path, *, busy_code, busy_message, missing_message, archiving=False):
    """Non-blocking OS lock on one dossier. A concurrent writer gets ``busy_code`` (HTTP 409).

    Under the lock the dossier must still be in place and not be marked for archiving: archive()
    writes ``archived.json`` under this lock, then moves the folder once it is released."""
    target = path / LOCK
    try:
        handle = open(target, 'a+b')
    except (FileNotFoundError, NotADirectoryError):
        fail('NOT_FOUND', missing_message)  # moved by a concurrent archive
    with handle:
        try:
            if os.name == 'nt':
                import msvcrt
                handle.seek(0)
                handle.write(b'0')
                handle.flush()
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            fail(busy_code, busy_message)
        try:
            if not archiving and (path / 'archived.json').exists():
                fail('NOT_FOUND', missing_message)
            if not path.is_dir():
                fail('NOT_FOUND', missing_message)
            yield
        finally:
            if os.name == 'nt':
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_UN)


# ------------------------------------------------------------------ decision records

def _record_digest(record):
    return digest({k: v for k, v in record.items() if k != 'sha256'})


def trust_root_of(path):
    """The project root of a dossier folder (unified or legacy layout), or None (e.g. a staging copy)."""
    path = Path(path)
    parent = path.parent
    if parent.name == BASE:
        return parent.parent
    if parent.name == ARCHIVE and parent.parent.name in (BASE, LEGACY_REVIEW_DIR):
        return parent.parent.parent
    if parent.name == LEGACY_REVIEW_DIR:
        return parent.parent
    if kind_of(path.name) == 'design':  # pre-1.27 design layout: <root>/p-..., <root>/_archived/p-...
        return parent.parent if parent.name == ARCHIVE else parent
    return None


def _signature_record_ok(record, records):
    """Structure of an ``iaf-dossier-signature/0.1`` record: it names an earlier decision record exactly."""
    from .decision_signing import canonical_sha256
    signs = record.get('signs')
    if not isinstance(signs, dict) or set(signs) != {'seq', 'id', 'sha256', 'canonical_sha256'} or 'signature' not in record:
        return False
    target = next((r for r in records if r.get('seq') == signs['seq']), None)
    return (target is not None and target.get('schema') == DECISION_SCHEMA and target['id'] == signs['id']
            and target['sha256'] == signs['sha256'] and canonical_sha256(target) == signs['canonical_sha256']
            and record.get('dossier') == target.get('dossier'))


def decision_chain(path, trust_root=None):
    """Verify the decision records of a dossier without raising, oldest first.

    Returns ``(records, chain)``: ``records`` is the verified prefix of the chain (every record up
    to the first one that is missing, modified or reordered) and ``chain`` states the result:
    ``status`` is ``EMPTY``, ``INTACT`` or ``BROKEN`` (``broken_at`` names the first bad record).
    Readers that display a dossier use it to say the chain is broken; writers use
    :func:`read_decisions`, which refuses a broken chain.

    ADR-036: ``signatures`` reports the SSH signatures of the prefix (verified against the
    dossier's and the root's ``allowed_signers``; ``trust_root`` defaults to the folder's project
    root). A signature that does not verify breaks the chain at its record (``cause:
    SIGNATURE_INVALID``), exactly like a modified record (``cause: HASH_CHAIN``)."""
    folder = path / DECISIONS
    files = sorted(folder.glob('*.json')) if folder.is_dir() else []
    records, previous, problem = [], None, None
    for number, file in enumerate(files, 1):
        if file.name != '%06d.json' % number:
            problem = (number, 'Decision records are not numbered contiguously')
            break
        try:
            record = read_json(file)
        except (FrameworkError, OSError, ValueError):
            record = None
        if (not isinstance(record, dict) or record.get('schema') not in (DECISION_SCHEMA, SIGNATURE_SCHEMA)
                or record.get('seq') != number
                or record.get('sha256') != _record_digest(record)
                or record.get('prev_sha256') != (previous['sha256'] if previous else None)
                or record.get('previous') != (previous['id'] if previous else None)
                or (record['schema'] == SIGNATURE_SCHEMA and not _signature_record_ok(record, records))):
            problem = (number, 'Decision record ' + str(number) + ' was modified or reordered', 'HASH_CHAIN')
            break
        records.append(record)
        previous = record
    # ADR-036: signatures are verified on the hash-verified prefix; an invalid one is a break.
    from .decision_signing import verify_records
    root = trust_root if trust_root is not None else trust_root_of(path)
    results, invalid, signatures = verify_records(records, path, root, Path(path).name)
    if invalid is not None:
        records = [r for r in records if r['seq'] < invalid]
        problem = (invalid, 'Decision record ' + str(invalid) + ' carries an SSH signature that does not verify '
                   'against the record (SIGNATURE_INVALID)', 'SIGNATURE_INVALID')
    chain = {'status': 'BROKEN' if problem else ('INTACT' if records else 'EMPTY'),
             'verified': len(records), 'files': len(files),
             'broken_at': problem[0] if problem else None, 'message': problem[1] if problem else None,
             'cause': problem[2] if problem else None,
             'algorithm': 'sha256', 'authentication': 'NONE_LOCAL_OS_ACCOUNT', 'signatures': signatures}
    return records, chain


def read_decisions(path, trust_root=None):
    """Verified decision records of a dossier, oldest first. A broken chain is an integrity error;
    a write refused because of an invalid signature is also written to the audit log."""
    records, chain = decision_chain(path, trust_root)
    if chain['status'] == 'BROKEN':
        if chain['cause'] == 'SIGNATURE_INVALID':
            audit_signature_failure(trust_root if trust_root is not None else trust_root_of(path), Path(path).name,
                                    chain, 'write_refused')
        fail('DOSSIER_INTEGRITY', chain['message'])
    return records


def audit_signature_failure(root, identifier, chain, context):
    """``decision.verify_failed`` in the root's audit log (identifiers and digests only)."""
    if root is None or not Path(root).is_dir():
        return
    from .audit_log import append
    row = next((r for r in chain['signatures']['results'] if r['seq'] == chain['broken_at']), {})
    try:
        append(root, 'decision.verify_failed', identifier, context=context, seq=chain['broken_at'],
               reason=row.get('reason'), public_key_fingerprint=row.get('fingerprint'))
    except FrameworkError:
        pass


def blocked_approval(chain):
    """The approval a reader shows behind a broken chain: nothing is declared from it."""
    status = 'SIGNATURE_INVALID' if chain.get('cause') == 'SIGNATURE_INVALID' else 'CHAIN_BROKEN'
    return {**approval_summary([]), 'status': status}


def check_text(value, label, required=False, limit=MAX_TEXT):
    if value is None and not required:
        return None
    if not isinstance(value, str) or (required and not value.strip()) or len(value) > limit:
        fail('DECISION_INVALID', label + ' must be text of at most ' + str(limit) + ' characters'
             + (' and is required' if required else ''))
    return value.strip() or None


def _actor():
    try:
        return getpass.getuser()[:64]
    except Exception:
        return 'unknown'


def append_decision(path, identifier, kind, *, outcome, rationale, target, minutes=None, exceptions=(),
                    expected_records=None, recorded_at=None, migrated_from=None, signer=None):
    """Append one ``iaf-dossier-decision/0.1`` record. Call under the dossier lock.

    The record is a declaration by the local OS account: IAF authenticates nobody and approves
    nothing (``approval: DECLARED_NOT_AUTHENTICATED``). Each record supersedes the previous one.
    ``signer`` (ADR-036, optional): a callable that receives the record's canonical bytes and
    returns its ``signature`` block (``iaf.decision_signing.signer``); the block is covered by
    the record's chain hash."""
    if outcome not in OUTCOMES:
        fail('DECISION_INVALID', 'Unknown outcome')
    rationale = check_text(rationale, 'Rationale', required=outcome != 'minutes')
    minutes = check_text(minutes, 'Minutes', required=outcome == 'minutes')
    if not isinstance(exceptions, (list, tuple)) or len(exceptions) > 200 or any(
            not isinstance(x, str) or not x.strip() or len(x) > 500 for x in exceptions):
        fail('DECISION_INVALID', 'Exceptions must be a list of short texts')
    exceptions = sorted({x.strip() for x in exceptions})
    if outcome == 'approve_with_exceptions' and not exceptions:
        fail('EXCEPTIONS_INCOMPLETE', 'List the exceptions or conditions of this approval')
    if outcome != 'approve_with_exceptions' and exceptions and kind == 'review':
        fail('DECISION_INVALID', 'Exceptions belong to an approval with exceptions')
    records = read_decisions(path)
    if expected_records is not None and (type(expected_records) is not int or expected_records != len(records)):
        fail('REVIEW_STALE' if kind == 'review' else 'PROJECT_STALE',
             'A decision was recorded meanwhile; reload the dossier before recording yours')
    if len(records) >= MAX_RECORDS:
        fail('DECISION_LIMIT', 'Too many decision records for one dossier')
    previous = records[-1] if records else None
    actor = _actor()
    record = {'schema': DECISION_SCHEMA, 'seq': len(records) + 1, 'id': 'dd-' + uuid.uuid4().hex[:20],
              'dossier': {'id': identifier, 'kind': kind}, 'recorded_at': recorded_at or now(),
              'outcome': outcome, 'rationale': rationale, 'minutes': minutes, 'exceptions': exceptions,
              'actor': {'account': actor, 'authentication': 'LOCAL_OS_ACCOUNT_NOT_AUTHENTICATED'},
              'approval': DECLARED, 'target': target,
              'previous': previous['id'] if previous else None,
              'prev_sha256': previous['sha256'] if previous else None}
    if migrated_from is not None:
        record['migrated_from'] = migrated_from
    if signer is not None:
        from .decision_signing import canonical_bytes
        record['signature'] = signer(canonical_bytes(record))
    return _write_record(path, record)


def _write_record(path, record):
    record['sha256'] = _record_digest(record)
    folder = path / DECISIONS
    folder.mkdir(mode=0o700, exist_ok=True)
    file = folder / ('%06d.json' % record['seq'])
    if file.exists():
        fail('REVISION_CONFLICT', 'Refusing to overwrite a decision record')
    atomic_json(file, record)
    return record


def append_signature(path, identifier, kind, *, seq, signer, trust_root=None):
    """Append one ``iaf-dossier-signature/0.1`` record signing decision record ``seq``, which
    stays byte for byte as written. Call under the dossier lock. Returns ``(record, verification)``."""
    from .decision_signing import canonical_bytes, canonical_sha256, verify, trust_files
    records = read_decisions(path, trust_root)
    target = next((r for r in records if r['seq'] == seq), None) if type(seq) is int else None
    if target is None or target.get('schema') != DECISION_SCHEMA:
        fail('NOT_FOUND', 'Unknown decision record: ' + str(seq))
    if target['dossier'] != {'id': identifier, 'kind': kind}:
        fail('DOSSIER_INTEGRITY', 'Decision record does not belong to this dossier')
    if len(records) >= MAX_RECORDS:
        fail('DECISION_LIMIT', 'Too many decision records for one dossier')
    block = signer(canonical_bytes(target))
    existing = [target.get('signature')] + [r.get('signature') for r in records
                                            if r.get('schema') == SIGNATURE_SCHEMA and r['signs']['seq'] == seq]
    if any(isinstance(b, dict) and b.get('public_key_fingerprint') == block['public_key_fingerprint']
           and b.get('signer_principal') == block['signer_principal'] for b in existing):
        fail('SIGNATURE_DUPLICATE', 'This record is already signed with this key and principal')
    previous = records[-1]
    record = {'schema': SIGNATURE_SCHEMA, 'seq': len(records) + 1, 'id': 'ds-' + uuid.uuid4().hex[:20],
              'dossier': {'id': identifier, 'kind': kind}, 'recorded_at': now(),
              'signs': {'seq': target['seq'], 'id': target['id'], 'sha256': target['sha256'],
                        'canonical_sha256': canonical_sha256(target)},
              'signature': block,
              'actor': {'account': _actor(), 'authentication': 'LOCAL_OS_ACCOUNT_NOT_AUTHENTICATED'},
              'previous': previous['id'], 'prev_sha256': previous['sha256']}
    record = _write_record(path, record)
    root = trust_root if trust_root is not None else trust_root_of(path)
    return record, verify(canonical_bytes(target), block, trust_files(path, root))


def approval_summary(records, chain=None):
    """What the dossier currently carries, stated as a declaration.

    ADR-036: with the ``chain`` of :func:`decision_chain`, the status of the latest verdict is
    SIGNED_VERIFIED (a valid signature by a principal listed in an allowed_signers file),
    SIGNED_UNTRUSTED (valid, not listed), SIGNATURE_UNVERIFIABLE (ssh-keygen absent) or
    DECLARED_NOT_AUTHENTICATED (unsigned). A signature proves possession of a listed key, not
    organizational authority; ``signers`` names the principals as written in that file."""
    from .decision_signing import approval_status
    decisions = [r for r in records if r.get('schema', DECISION_SCHEMA) == DECISION_SCHEMA]
    verdicts = [r for r in decisions if r['outcome'] != 'minutes']
    latest = verdicts[-1] if verdicts else None
    results = ((chain or {}).get('signatures') or {}).get('results') or []
    status = (approval_status(latest, results) if latest else 'NOT_RECORDED')
    signers = sorted({r['principal'] for r in results if latest and r.get('signs') == latest['seq']
                      and r['status'] == 'VERIFIED'})
    return {'status': status,
            'latest_outcome': latest['outcome'] if latest else None,
            'declared_approval': bool(latest) and latest['outcome'] in ('approve', 'approve_with_exceptions'),
            'latest_record': latest['id'] if latest else None,
            'records': len(decisions), 'signers': signers,
            'authentication': 'SSH_SIGNATURE_KEY_POSSESSION' if status == 'SIGNED_VERIFIED' else 'NONE_LOCAL_OS_ACCOUNT'}
