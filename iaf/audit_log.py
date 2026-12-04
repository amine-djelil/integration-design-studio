"""Local, hash-chained audit log of workspace actions (T-D04).

One JSON object per line in ``<project root>/audit-log.jsonl``. Each entry carries the
SHA-256 of the previous entry, so editing, removing or reordering a line breaks the chain
and :func:`verify` reports the first broken entry.

Limits, stated plainly:

* tamper-evident, not tamper-proof: someone with write access can rewrite the whole file
  and recompute the chain. Anchor the head digest elsewhere (ticket, e-mail, signed note)
  when that matters; ``iaf audit-log verify`` prints it;
* the actor is the local operating-system account, which IAF does not authenticate;
* entries hold identifiers, revisions, classifications and digests only, never document
  text, names or rationales, so the log can be shared without the dossiers it describes.
"""
import contextlib
import datetime
import getpass
import json
import os
from pathlib import Path

from .model import canonical, digest, fail

FILENAME = 'audit-log.jsonl'
SCHEMA = 'iaf-audit-entry/0.1'
GENESIS = '0' * 64
EVENTS = frozenset({
    'project.create', 'project.update', 'project.rerun', 'project.decide', 'project.archive',
    'project.restore', 'project.export',
    'review.create', 'review.archive', 'review.restore', 'review.export', 'review.decide',
    'review.assist_call',
    'review.assist_prepare',   # v1.32.x: a request prepared by the Studio server (hashes and classification only)
    'source.download',   # v1.31: a source document downloaded from a link, with per-download consent
    'dossiers.migrate', 'dossiers.rollback',
    'decision.sign', 'decision.sign_refused', 'decision.verify_failed',  # ADR-036 (SSH-signed decision records)
})
_ALLOWED_DETAIL = (str, int, bool, type(None))
MAX_LINE = 4096


def _actor():
    try:
        return getpass.getuser()[:64]
    except Exception:
        return 'unknown'


@contextlib.contextmanager
def _locked(root):
    handle = open(Path(root) / '.audit-log.lock', 'a+b')
    try:
        if os.name == 'nt':
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == 'nt':
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_UN)
    finally:
        handle.close()


def _last_line(path):
    if not path.is_file() or path.stat().st_size == 0:
        return None
    with open(path, 'rb') as handle:
        handle.seek(0, os.SEEK_END)
        end = handle.tell()
        size = min(end, MAX_LINE * 2)
        handle.seek(end - size)
        tail = handle.read().rstrip(b'\n').split(b'\n')[-1]
    return json.loads(tail.decode('utf-8'))


def _entry_digest(entry):
    return digest({k: v for k, v in entry.items() if k != 'sha256'})


def append(root, event, subject, **details):
    """Append one event. ``details`` must be flat scalars (no document content)."""
    if event not in EVENTS:
        fail('AUDIT_EVENT', 'Unknown audit event: ' + str(event))
    if any(not isinstance(v, _ALLOWED_DETAIL) for v in details.values()):
        fail('AUDIT_EVENT', 'Audit details must be flat scalar values')
    root = Path(root)
    path = root / FILENAME
    with _locked(root):
        last = _last_line(path)
        entry = {'schema': SCHEMA, 'seq': (last['seq'] + 1) if last else 1,
                 'at': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
                 'actor': _actor(), 'actor_authentication': 'LOCAL_OS_ACCOUNT_NOT_AUTHENTICATED',
                 'event': event, 'subject': str(subject), 'details': dict(sorted(details.items())),
                 'prev_sha256': last['sha256'] if last else GENESIS}
        entry['sha256'] = _entry_digest(entry)
        line = canonical(entry)
        line = line if isinstance(line, bytes) else line.encode('utf-8')
        if len(line) > MAX_LINE:
            fail('AUDIT_EVENT', 'Audit entry too large')
        fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            os.write(fd, line + b'\n')
            os.fsync(fd)
        finally:
            os.close(fd)
    return entry


def read(root, *, limit=None):
    path = Path(root) / FILENAME
    if not path.is_file():
        return []
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
    return rows[-limit:] if limit else rows


def verify(root):
    """Check the whole chain. Returns a report; never raises on a broken chain."""
    path = Path(root) / FILENAME
    if not path.is_file():
        return {'status': 'NO_LOG', 'entries': 0, 'head_sha256': None}
    previous, count = GENESIS, 0
    # Invalid bytes are replaced, never ignored: a replaced character changes the entry digest.
    for number, line in enumerate(path.read_bytes().decode('utf-8', errors='replace').split('\n'), 1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            return {'status': 'BROKEN', 'entries': count, 'line': number, 'reason': 'UNREADABLE_LINE'}
        count += 1
        if not isinstance(entry, dict) or entry.get('schema') != SCHEMA:
            return {'status': 'BROKEN', 'entries': count, 'line': number, 'reason': 'UNKNOWN_SCHEMA'}
        if entry.get('seq') != count:
            return {'status': 'BROKEN', 'entries': count, 'line': number, 'reason': 'SEQUENCE_GAP'}
        if entry.get('prev_sha256') != previous:
            return {'status': 'BROKEN', 'entries': count, 'line': number, 'reason': 'CHAIN_MISMATCH'}
        if entry.get('sha256') != _entry_digest(entry):
            return {'status': 'BROKEN', 'entries': count, 'line': number, 'reason': 'ENTRY_MODIFIED'}
        previous = entry['sha256']
    return {'status': 'INTACT', 'entries': count, 'head_sha256': previous if count else None,
            'limit': 'Tamper-evident only: anchor head_sha256 outside this workspace to detect a full rewrite.'}
