"""``iaf migrate-dossiers``: move pre-1.27 dossiers into the unified store, losslessly (ADR-033 step 3).

Procedure of ``--apply`` (under the root move lock, so no archive/restore runs meanwhile):

1. **Backup.** Every legacy dossier folder goes into ``dossier-migration/<run>/backup.tar`` with a
   SHA-256 manifest of every file; the archive is re-read and checked against the manifest.
2. **Replay before.** Every dossier is verified in place: a design is replayed revision by revision
   with ADR-032 equivalence (tampering under the same engine raises); a review is recomputed from
   its own inputs and its result fingerprint must be identical.
3. **Copy** into ``dossier-migration/<run>/staging``; the store files are added (``dossier.json``,
   and the ``iaf-dossier-decision/0.1`` records of every canonical design decision).
4. **Replay after** on the copies, then comparison: same replay fingerprint, and the kind payload
   is byte-for-byte the same file set (lock files and the list cache excepted). Decision records
   already present stay byte-identical and their SSH signatures (ADR-036) verify identically
   against the root's ``allowed_signers`` before and after.
5. **Commit**: each copy is renamed into ``dossiers/`` and its legacy folder removed. Any failure
   in steps 1-4 aborts with every legacy folder untouched.

``MIGRATION-REPORT.json`` lists every dossier with its before/after fingerprints. ``--dry-run``
does steps 2-4 in a temporary directory outside the root and writes nothing. ``--rollback``
restores the last applied run from its backup. Both are idempotent.
"""
import datetime
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import tarfile
import tempfile

from .model import FrameworkError, canonical, digest, fail, read_json
from .store import Store, atomic_json


def safe_extract(archive, destination):
    """Extract a backup archive with the 'data' filter where Python has it (3.12, and 3.10.12 / 3.11.4 or later).
    Older builds (the last Windows installer of 3.10 is 3.10.11) get the same checks by hand: regular files and
    folders only, relative paths without '..', nothing that leaves the destination."""
    if hasattr(tarfile, 'data_filter'):
        archive.extractall(destination, filter='data')
        return
    base = Path(destination).resolve()
    members = archive.getmembers()
    for member in members:
        parts = Path(member.name).parts
        if not (member.isfile() or member.isdir()) or member.name.startswith(('/', '\\')) or '..' in parts \
                or (parts and ':' in parts[0]) or not str((base / member.name).resolve()).startswith(str(base)):
            fail('ROLLBACK_INVALID', 'Backup archive member refused: ' + member.name)
        member.mode &= 0o755  # as the 'data' filter: no set-id bits, no group or other write
        if member.isdir():
            member.mode |= 0o700  # the owner can always enter and fill the folders it extracts
    archive.extractall(destination, members=members)

REPORT_SCHEMA = 'iaf-dossier-migration-report/0.1'
WORK_DIR = 'dossier-migration'
STATE = 'state.json'
IGNORED = ('list-cache.json',)


def _sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def _ignored(relative):
    name = relative.rsplit('/', 1)[-1]
    return name.endswith('.lock') or name in IGNORED


def tree_manifest(folder, *, payload_only=False):
    """``{relative path: sha256}`` of every file (lock files and the list cache excepted). With
    ``payload_only`` the files added by the unified store are left out too."""
    from .dossier_store import STORE_FILES
    rows = {}
    for directory, dirs, files in os.walk(folder):
        dirs.sort()
        for name in sorted(files + [d for d in dirs if os.path.islink(os.path.join(directory, d))]):
            full = os.path.join(directory, name)
            relative = os.path.relpath(full, folder).replace(os.sep, '/')
            if os.path.islink(full):
                fail('MIGRATION_UNSAFE', 'Symbolic link inside a dossier: ' + relative)
            if _ignored(relative) or (payload_only and relative.split('/', 1)[0] in STORE_FILES):
                continue
            rows[relative] = _sha(full)
    return rows


# ------------------------------------------------------------------ replay

def replay(path, kind, identifier):
    """Verification of one dossier folder; returns ``{fingerprint, replay_state, ...}`` or raises."""
    if kind == 'design':
        from .design import inspect_document
        from .pilot import Pilot
        record = Pilot(path.parent, demonstration=False).read(path, identifier)
        revisions = []
        for entry in record['history']:
            row = {'revision': entry['revision'], 'input_sha256': entry['input_sha256'], 'document': entry['document']}
            if entry['document']:
                checked = inspect_document(path / entry['document'])
                # Every artifact of the revision's store, referenced or not by its latest run (copies
                # of earlier revisions included), must be consistent with the links pointing to it.
                store = Store((path / entry['document']).parent / 'workspace')
                artifacts = store.closure(store.all_refs())
                row.update({'replay': checked['replay'], 'recorded_engine': checked['recorded_engine'],
                            'run': checked.get('run'), 'artifacts': len(artifacts)})
            revisions.append(row)
        states = [r['replay'] for r in revisions if 'replay' in r]
        stable = {k: v for k, v in record.items() if k not in ('dossier_decisions', 'approval', 'decision_records', 'decision_chain',
                                                             'missing_decision_records', 'storage')}
        archived = read_json(path / 'archived.json') if (path / 'archived.json').is_file() else None
        worst = ('CHANGED_UNDER_CURRENT_ENGINE' if 'CHANGED_UNDER_CURRENT_ENGINE' in states else
                 'IDENTICAL_UNDER_CURRENT_ENGINE' if 'IDENTICAL_UNDER_CURRENT_ENGINE' in states else
                 'IDENTICAL' if states else 'DRAFT')
        return {'fingerprint': digest({'kind': kind, 'record': stable, 'revisions': revisions, 'archived': archived}),
                'replay_state': worst, 'revisions': len(revisions),
                'canonical_decisions': len(record.get('decision_history') or [])}
    from .review_workbench import REPRODUCED, replay_review
    result = replay_review(path)
    meta = read_json(path / 'metadata.json')
    if meta.get('id') != identifier:
        fail('DOSSIER_INTEGRITY', 'Review metadata identity differs from its folder')
    if result['state'] not in REPRODUCED:
        fail('REVIEW_' + result['state'], 'The review is not reproduced from its inputs (' + result['state'] + ')')
    archived = read_json(path / 'archived.json') if (path / 'archived.json').is_file() else None
    return {'fingerprint': digest({'kind': kind, 'result_sha256': result['stored_sha256'], 'metadata': meta,
                                   'archived': archived}),
            'replay_state': result['state'], 'result_sha256': result['stored_sha256'], 'report_language': result['language']}


def decision_files(path):
    """``{name: sha256}`` of a dossier's decision record files (they must stay byte-identical)."""
    folder = Path(path) / 'decisions'
    return {f.name: _sha(f) for f in sorted(folder.glob('*.json'))} if folder.is_dir() else {}


def signature_state(path, root):
    """ADR-036: the decision chain and its SSH signatures, verified against the real root's
    ``allowed_signers`` (also for a staging copy). Raises DOSSIER_INTEGRITY on a broken chain."""
    from .dossier_store import decision_chain
    _, chain = decision_chain(path, root)
    if chain['status'] == 'BROKEN':
        fail('DOSSIER_INTEGRITY', chain['message'])
    signatures = chain['signatures']
    return {'chain': chain['status'], 'status': signatures['status'], 'tool': signatures['tool'],
            'results': [{'seq': r['seq'], 'signs': r['signs'], 'status': r['status'], 'fingerprint': r['fingerprint']}
                        for r in signatures['results']],
            'allowed_signers': signatures['allowed_signers']}


def _verify(path, kind, identifier, root=None):
    manifest = tree_manifest(path, payload_only=True)
    try:
        replayed = replay(path, kind, identifier)
        replayed['signatures'] = signature_state(path, root)
        return {'status': 'VERIFIED', **replayed, 'payload_sha256': digest(manifest), 'files': len(manifest)}, manifest
    except FrameworkError as exc:
        return {'status': 'REPLAY_FAILED', 'error': {'code': exc.code, 'message': str(exc)[:300]},
                'payload_sha256': digest(manifest), 'files': len(manifest)}, manifest
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {'status': 'REPLAY_FAILED', 'error': {'code': 'READ_ERROR', 'message': type(exc).__name__},
                'payload_sha256': digest(manifest), 'files': len(manifest)}, manifest


def _created_at(path, kind):
    try:
        if kind == 'design':
            history = read_json(path / 'project.json')['history']
            return history[0].get('saved_at') if history else None
        return read_json(path / 'metadata.json').get('created_at')
    except (FrameworkError, OSError, KeyError, IndexError, TypeError):
        return None


def _prepare_copy(source, target, kind, identifier):
    """Copy a legacy folder and add the unified store files. Returns the number of records added."""
    from .dossier_store import write_manifest
    from .pilot import Pilot
    shutil.copytree(source, target, symlinks=True, ignore=lambda d, names: [n for n in names if n.endswith('.lock')])
    write_manifest(target, identifier, kind, _created_at(source, kind))
    if kind == 'design':
        return len(Pilot(target.parent, demonstration=False).backfill_records(target, identifier))
    return 0


def _compare(entries, staging, root=None):
    """Replay after on the staging copies and compare with before. Mutates entries; returns ok.
    ADR-036: the decision record files already present are byte-identical in the copy and their
    signatures verify the same way before and after."""
    ok = True
    for entry in entries:
        if entry['before']['status'] != 'VERIFIED':
            ok = False
            continue
        copy = staging / entry['state'] / entry['id']
        try:
            entry['decision_records_added'] = _prepare_copy(entry['path'], copy, entry['kind'], entry['id'])
        except FrameworkError as exc:
            entry['after'] = {'status': 'COPY_FAILED', 'error': {'code': exc.code, 'message': str(exc)[:300]}}
            entry['status'] = 'ABORTED'
            ok = False
            continue
        after, manifest = _verify(copy, entry['kind'], entry['id'], root)
        entry['after'] = after
        before_files, after_files = decision_files(entry['path']), decision_files(copy)
        if after['status'] != 'VERIFIED':
            entry['status'] = 'ABORTED'
        elif any(after_files.get(name) != sha for name, sha in before_files.items()):
            entry['status'], entry['difference'] = 'DECISION_RECORDS_CHANGED', sorted(before_files)[:20]
        elif (after['signatures']['results'][:len(entry['before']['signatures']['results'])]
              != entry['before']['signatures']['results']
              or after['signatures']['allowed_signers'] != entry['before']['signatures']['allowed_signers']):
            entry['status'] = 'SIGNATURE_MISMATCH'
        elif manifest != entry['_manifest']:
            changed = sorted(set(manifest) ^ set(entry['_manifest']) | {k for k in manifest if entry['_manifest'].get(k) != manifest[k]})
            entry['status'], entry['difference'] = 'PAYLOAD_MISMATCH', changed[:20]
        elif after['fingerprint'] != entry['before']['fingerprint']:
            entry['status'] = 'FINGERPRINT_MISMATCH'
        else:
            entry['status'] = 'VERIFIED'
            entry['store_sha256'] = digest(tree_manifest(copy))
            continue
        ok = False
    return ok


def _report(root, mode, entries, status, extra=None):
    rows = []
    for e in entries:
        row = {k: v for k, v in e.items() if not k.startswith('_') and k != 'path'}
        row['legacy_path'] = e['path'].relative_to(root).as_posix()
        rows.append(row)
    return {'schema': REPORT_SCHEMA, 'mode': mode, 'status': status, 'root': '<root>',
            'at': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
            'counts': {'dossiers': len(rows), 'verified': sum(r.get('status') in ('VERIFIED', 'MIGRATED') for r in rows),
                       'design': sum(r['kind'] == 'design' for r in rows), 'review': sum(r['kind'] == 'review' for r in rows)},
            'dossiers': rows, **(extra or {})}


def _inventory(layout, skip):
    entries, skipped = [], []
    for row in layout.legacy_inventory():
        if row['id'] in skip:
            skipped.append({'id': row['id'], 'kind': row['kind'], 'state': row['state'], 'reason': 'SKIPPED_BY_USER'})
            continue
        entries.append(dict(row))
    ids = [e['id'] for e in entries]
    if len(ids) != len(set(ids)):
        fail('MIGRATION_CONFLICT', 'A dossier exists both active and archived in the legacy layout')
    return entries, skipped


def _destination(layout, entry):
    return (layout.active if entry['state'] == 'active' else layout.archived)(entry['id'], entry['kind'])


# ------------------------------------------------------------------ backup

def _backup(root, entries, run_dir):
    manifest = {}
    tar_path = run_dir / 'backup.tar'
    with tarfile.open(tar_path, 'w') as archive:
        for entry in entries:
            relative = entry['path'].relative_to(root).as_posix()
            archive.add(entry['path'], arcname=relative, recursive=True)
            for name, sha in tree_manifest_all(entry['path']).items():
                manifest[relative + '/' + name] = sha
    # Re-read the archive: every file is present with its fingerprint, and nothing else.
    seen = {}
    with tarfile.open(tar_path, 'r') as archive:
        for member in archive.getmembers():
            if member.issym() or member.islnk():
                fail('MIGRATION_UNSAFE', 'Link in backup')
            if member.isfile():
                seen[member.name] = hashlib.sha256(archive.extractfile(member).read()).hexdigest()
    if seen != manifest:
        fail('BACKUP_INVALID', 'The backup archive does not match the files it was made from')
    body = {'schema': 'iaf-dossier-backup/0.1', 'tar': 'backup.tar', 'tar_sha256': _sha(tar_path),
            'roots': sorted(e['path'].relative_to(root).as_posix() for e in entries), 'files': manifest}
    atomic_json(run_dir / 'backup-manifest.json', body)
    return body


def tree_manifest_all(folder):
    """Every regular file, lock files included (the backup restores the folders exactly)."""
    rows = {}
    for directory, dirs, files in os.walk(folder):
        dirs.sort()
        for name in sorted(files):
            full = os.path.join(directory, name)
            if os.path.islink(full):
                fail('MIGRATION_UNSAFE', 'Symbolic link inside a dossier')
            rows[os.path.relpath(full, folder).replace(os.sep, '/')] = _sha(full)
    return rows


# ------------------------------------------------------------------ entry points

def _state(root):
    path = Path(root) / WORK_DIR / STATE
    return read_json(path) if path.is_file() else None


def dry_run(root, skip=()):
    from .dossier_store import Layout
    root = Path(root).resolve()
    layout = Layout(root)
    entries, skipped = _inventory(layout, set(skip))
    if not entries:
        return _report(root, 'dry-run', [], 'NOTHING_TO_MIGRATE', {'skipped': skipped, 'writes': 'NONE'}), 0
    for entry in entries:
        entry['before'], entry['_manifest'] = _verify(entry['path'], entry['kind'], entry['id'], root)
        entry['status'] = 'ABORTED' if entry['before']['status'] != 'VERIFIED' else 'PENDING'
        conflict = _destination(layout, entry)
        if conflict.exists():
            entry['status'], entry['conflict'] = 'ABORTED', 'TARGET_EXISTS'
    with tempfile.TemporaryDirectory(prefix='iaf-migration-dry-') as temp:
        ok = _compare([e for e in entries if e['status'] == 'PENDING'], Path(temp), root)
    ok = ok and all(e['status'] == 'VERIFIED' for e in entries)
    return _report(root, 'dry-run', entries, 'WOULD_MIGRATE' if ok else 'WOULD_ABORT',
                   {'skipped': skipped, 'writes': 'NONE'}), (0 if ok else 1)


def apply(root, skip=()):
    from .audit_log import append
    from .dossier_store import Layout
    root = Path(root).resolve()
    layout = Layout(root)
    with layout.moving():
        entries, skipped = _inventory(layout, set(skip))
        # Resume after an interrupted commit: the copy is already in place and identical.
        resumed = []
        for entry in list(entries):
            target = _destination(layout, entry)
            if target.is_dir() and tree_manifest(target, payload_only=True) == tree_manifest(entry['path'], payload_only=True):
                shutil.rmtree(entry['path'])
                resumed.append(entry['id'])
                entries.remove(entry)
        if not entries:
            return _report(root, 'apply', [], 'NOTHING_TO_MIGRATE', {'skipped': skipped, 'resumed': resumed}), 0
        run = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + secrets.token_hex(4)
        run_dir = root / WORK_DIR / run
        run_dir.mkdir(mode=0o700, parents=True)
        backup = _backup(root, entries, run_dir)
        for entry in entries:
            entry['before'], entry['_manifest'] = _verify(entry['path'], entry['kind'], entry['id'], root)
            entry['status'] = 'ABORTED' if entry['before']['status'] != 'VERIFIED' else 'PENDING'
            if _destination(layout, entry).exists():
                entry['status'], entry['conflict'] = 'ABORTED', 'TARGET_EXISTS'
        staging = run_dir / 'staging'
        ok = all(e['status'] == 'PENDING' for e in entries) and _compare(entries, staging, root)
        extra = {'run': run, 'skipped': skipped, 'resumed': resumed,
                 'backup': {'tar': WORK_DIR + '/' + run + '/backup.tar', 'tar_sha256': backup['tar_sha256'],
                            'files': len(backup['files'])}}
        if not ok:
            shutil.rmtree(staging, ignore_errors=True)
            report = _report(root, 'apply', entries, 'ABORTED', {**extra, 'legacy_folders': 'UNTOUCHED'})
            atomic_json(run_dir / 'MIGRATION-REPORT.json', report)
            return {**report, 'report': WORK_DIR + '/' + run + '/MIGRATION-REPORT.json'}, 1
        layout.base.mkdir(mode=0o700, parents=True, exist_ok=True)
        for entry in entries:
            target = _destination(layout, entry)
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            os.replace(staging / entry['state'] / entry['id'], target)
            if digest(tree_manifest(target)) != entry['store_sha256']:  # renamed in place; cannot differ
                fail('MIGRATION_COMMIT', 'Dossier changed while being committed: ' + entry['id'])
            shutil.rmtree(entry['path'])
            entry['status'] = 'MIGRATED'
            entry['store_path'] = target.relative_to(root).as_posix()
        shutil.rmtree(staging, ignore_errors=True)
        report = _report(root, 'apply', entries, 'MIGRATED', extra)
        report['counts']['migrated'] = len(entries)
        atomic_json(run_dir / 'MIGRATION-REPORT.json', report)
        report_sha = _sha(run_dir / 'MIGRATION-REPORT.json')
        atomic_json(root / WORK_DIR / STATE, {'schema': 'iaf-dossier-migration-state/0.1', 'status': 'MIGRATED',
                                             'run': run, 'report_sha256': report_sha})
    append(root, 'dossiers.migrate', run, dossiers=len(entries), design=report['counts']['design'],
           review=report['counts']['review'], report_sha256=report_sha, backup_sha256=backup['tar_sha256'])
    return {**report, 'report': WORK_DIR + '/' + run + '/MIGRATION-REPORT.json'}, 0


def rollback(root):
    from .audit_log import append
    from .dossier_store import Layout
    root = Path(root).resolve()
    layout = Layout(root)
    with layout.moving():
        state = _state(root)
        if not state or state.get('status') != 'MIGRATED':
            return {'schema': REPORT_SCHEMA, 'mode': 'rollback', 'status': 'NOTHING_TO_ROLL_BACK',
                    'last_state': (state or {}).get('status')}, 0
        run_dir = root / WORK_DIR / state['run']
        if _sha(run_dir / 'MIGRATION-REPORT.json') != state['report_sha256']:
            fail('ROLLBACK_INVALID', 'The migration report was modified')
        report = read_json(run_dir / 'MIGRATION-REPORT.json')
        backup = read_json(run_dir / 'backup-manifest.json')
        if _sha(run_dir / backup['tar']) != backup['tar_sha256'] or backup['tar_sha256'] != report['backup']['tar_sha256']:
            fail('ROLLBACK_INVALID', 'The backup archive does not match its manifest')
        diverged = []
        for row in report['dossiers']:
            current = root / row['store_path']
            if not current.is_dir() or digest(tree_manifest(current)) != row['store_sha256']:
                diverged.append(row['id'])
            if (root / row['legacy_path']).exists():
                diverged.append(row['id'])
        if diverged:
            fail('ROLLBACK_DIVERGED', 'Dossiers changed since the migration (moved, archived, decided or '
                 'already restored): ' + ', '.join(sorted(set(diverged))[:10]) + '. Nothing was restored.')
        work = run_dir / ('rollback-' + secrets.token_hex(4))
        work.mkdir(mode=0o700)
        try:
            with tarfile.open(run_dir / backup['tar'], 'r') as archive:
                safe_extract(archive, work)
            restored = {}
            for relative in backup['roots']:
                for name, sha in tree_manifest_all(work / relative).items():
                    restored[relative + '/' + name] = sha
            if restored != backup['files']:
                fail('ROLLBACK_INVALID', 'Extracted files differ from the backup manifest')
            for relative in backup['roots']:
                (root / relative).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                os.replace(work / relative, root / relative)
            for row in report['dossiers']:
                shutil.rmtree(root / row['store_path'])
        finally:
            shutil.rmtree(work, ignore_errors=True)
        atomic_json(root / WORK_DIR / STATE, {**state, 'status': 'ROLLED_BACK',
                    'rolled_back_at': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')})
    append(root, 'dossiers.rollback', state['run'], dossiers=len(report['dossiers']), backup_sha256=backup['tar_sha256'])
    return {'schema': REPORT_SCHEMA, 'mode': 'rollback', 'status': 'ROLLED_BACK', 'run': state['run'],
            'restored': [r['legacy_path'] for r in report['dossiers']], 'files': len(backup['files'])}, 0


# ------------------------------------------------------------------ CLI (one entry in cli_core.COMMANDS)

def add_parser(commands, name):
    from .cli_core import default_root
    command = commands.add_parser(name, help='Move pre-1.27 dossiers into the unified dossier store, verified by replay (ADR-033)')
    command.add_argument('--root', default=default_root(), help='Local project directory (as for iaf app)')
    group = command.add_mutually_exclusive_group()
    group.add_argument('--dry-run', action='store_true', help='Verify everything in a temporary copy; write nothing (default)')
    group.add_argument('--apply', action='store_true', help='Back up, verify, migrate and verify again')
    group.add_argument('--rollback', action='store_true', help='Restore the last applied migration from its backup')
    command.add_argument('--skip', action='append', default=[], metavar='ID',
                         help='Leave this dossier in the legacy layout (read-only); repeatable')


def handle(args):
    if not Path(args.root).is_dir():
        fail('NOT_FOUND', 'Unknown project root')
    if args.rollback:
        if args.skip:
            fail('REQUEST_INVALID', '--skip applies to --dry-run and --apply only')
        return rollback(args.root)
    if args.apply:
        return apply(args.root, args.skip)
    return dry_run(args.root, args.skip)


CLI = (add_parser, handle)
