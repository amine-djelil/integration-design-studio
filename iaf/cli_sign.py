"""CLI of SSH-signed decision records (ADR-036): ``decision-sign``, ``decision-record``,
``decision-verify`` and ``decision-canonical``.

Private keys are handled here only, by ``ssh-keygen`` on the user's computer; the web application
never receives one (it shows the command and the SHA-256 of the bytes to sign). A signature proves
possession of a key listed in an ``allowed_signers`` file the user manages, not organizational
authority.
"""
from pathlib import Path

from .model import FrameworkError, fail


def _root(value):
    root = Path(value).expanduser().resolve()
    if not root.is_dir():
        fail('NOT_FOUND', 'Unknown project root')
    return root


def _dossier(root, identifier):
    """``(kind, path, legacy)`` of an active dossier of ``root``."""
    from .dossier_store import Layout, kind_of
    kind = kind_of(identifier)
    if kind is None:
        fail('NOT_FOUND', 'Unknown dossier: use its p-... or r-... identifier')
    path, legacy = Layout(root).locate(identifier, kind)
    if not path.is_dir():
        fail('NOT_FOUND', 'Unknown dossier (archived dossiers are not signed; restore it first)')
    return kind, path, legacy


def _audit(root, event, identifier, **details):
    from .audit_log import append
    append(root, event, identifier, **details)


# ------------------------------------------------------------------ decision-sign

def add_sign(commands, name):
    command = commands.add_parser(name, help='Sign an existing decision record with an SSH key (appends a signature record, ADR-036)')
    command.add_argument('--root', required=True, help='Local project directory (as for iaf app)')
    command.add_argument('--dossier', required=True, metavar='ID', help='Dossier identifier (p-... or r-...)')
    command.add_argument('--record', required=True, help='Sequence number of the decision record to sign, or "latest"')
    command.add_argument('--key', required=True, help='SSH private key (or public key held by ssh-agent), e.g. ~/.ssh/id_ed25519')
    command.add_argument('--principal', required=True, help='Your principal as written in allowed_signers, e.g. you@example')


def handle_sign(args):
    from .decision_signing import signer
    from .dossier_store import SIGNATURE_SCHEMA, append_signature, dossier_lock, read_decisions, writable
    root = _root(args.root)
    kind, path, legacy = _dossier(root, args.dossier)
    try:
        writable(path, legacy)
        sign = signer(args.key, args.principal)
        with dossier_lock(path, busy_code='DOSSIER_BUSY', busy_message='Another operation on this dossier is in progress',
                          missing_message='Unknown dossier'):
            if args.record == 'latest':
                decisions = [r for r in read_decisions(path, root) if r['schema'] != SIGNATURE_SCHEMA]
                if not decisions:
                    fail('NOT_FOUND', 'This dossier has no decision record')
                seq = decisions[-1]['seq']
            else:
                try:
                    seq = int(args.record)
                except ValueError:
                    fail('REQUEST_INVALID', '--record is a sequence number or "latest"')
            record, verification = append_signature(path, args.dossier, kind, seq=seq, signer=sign, trust_root=root)
    except FrameworkError as exc:
        _audit(root, 'decision.sign_refused', args.dossier, code=exc.code, record=str(args.record)[:20])
        raise
    _audit(root, 'decision.sign', args.dossier, seq=record['seq'], signs=seq, embedded=False,
           public_key_fingerprint=record['signature']['public_key_fingerprint'], verification=verification['status'])
    return _signed_answer(record, verification, seq), 0


def _signed_answer(record, verification, seq):
    from .decision_signing import APPROVAL
    hint = None
    if verification['status'] == 'UNTRUSTED':
        hint = ('The signature is valid but this principal and key are not listed in <root>/allowed_signers '
                '(or the dossier\'s): the approval shows SIGNED_UNTRUSTED until the file lists them.')
    return {'record': record['seq'], 'signs': seq, 'schema': record['schema'], 'sha256': record['sha256'],
            'signature': {k: v for k, v in record['signature'].items() if k != 'signature'},
            'verification': verification, 'approval': APPROVAL[verification['status']], 'hint': hint,
            'proves': 'Possession of a key listed in an allowed_signers file you manage; not organizational authority.'}


# ------------------------------------------------------------------ decision-record (sign at decision time)

def add_record(commands, name):
    command = commands.add_parser(name, help='Record a dossier decision from the command line, optionally signed at decision time (ADR-036)')
    command.add_argument('--root', required=True, help='Local project directory (as for iaf app)')
    command.add_argument('--dossier', required=True, metavar='ID', help='Dossier identifier (p-... or r-...)')
    command.add_argument('--outcome', required=True, choices=['approve', 'approve_with_exceptions', 'reject', 'defer', 'minutes'])
    command.add_argument('--rationale')
    command.add_argument('--minutes', help='Review dossiers only')
    command.add_argument('--exception', action='append', default=[], help='Condition of an approval with exceptions; repeatable')
    command.add_argument('--expected-records', type=int, help='Review dossiers: number of records you saw (default: current)')
    command.add_argument('--resolutions-file', help='Design dossiers: human resolutions JSON pinned to the current run')
    command.add_argument('--sign-key', help='Sign the record at decision time with this SSH key')
    command.add_argument('--principal', help='Principal for --sign-key, as written in allowed_signers')
    command.add_argument('--yes', action='store_true', help='Confirm that you examined the dossier and declare this record')


def handle_record(args):
    from .decision_signing import signer
    from .dossier_store import decision_chain
    from .model import read_json
    root = _root(args.root)
    if not args.yes:
        fail('DECISION_CONFIRMATION', 'Add --yes to confirm that you examined the dossier and declare this record')
    if bool(args.sign_key) != bool(args.principal):
        fail('REQUEST_INVALID', '--sign-key and --principal go together')
    kind, path, _ = _dossier(root, args.dossier)
    sign = signer(args.sign_key, args.principal) if args.sign_key else None
    try:
        if kind == 'review':
            from .review_workbench import ReviewWorkbench
            expected = args.expected_records if args.expected_records is not None else decision_chain(path, root)[1]['verified']
            request = {'outcome': args.outcome, 'rationale': args.rationale, 'minutes': args.minutes,
                       'exceptions': args.exception, 'expected_records': expected, 'confirmed': True}
            result = ReviewWorkbench(root).decide(args.dossier, request, signer=sign)
            records = result['decisions']
        else:
            from .pilot import Pilot
            if args.minutes:
                fail('REQUEST_INVALID', '--minutes applies to review dossiers')
            if args.outcome == 'minutes':
                fail('REQUEST_INVALID', 'Design dossiers record a verdict, not minutes')
            pilot = Pilot(root)
            current = pilot.get(args.dossier)
            if 'run' not in current:
                fail('PROJECT_DRAFT', 'Complete the basic need before recording a decision')
            resolutions = read_json(Path(args.resolutions_file)) if args.resolutions_file else {}
            if args.exception:
                fail('REQUEST_INVALID', 'Design exceptions come from the human resolutions of the review')
            result = pilot.decide(args.dossier, {'run': current['run'], 'outcome': args.outcome, 'rationale': args.rationale,
                                                 'resolutions': resolutions, 'confirmed': True}, signer=sign)
            records = result['dossier_decisions']
    except FrameworkError as exc:
        if sign is not None:
            _audit(root, 'decision.sign_refused', args.dossier, code=exc.code, record='new')
        raise
    record = records[-1]
    answer = {'record': record['seq'], 'id': record['id'], 'outcome': record['outcome'], 'approval': result['approval']}
    if sign is not None:
        row = next(r for r in result['decision_chain']['signatures']['results'] if r['seq'] == record['seq'])
        _audit(root, 'decision.sign', args.dossier, seq=record['seq'], signs=record['seq'], embedded=True,
               public_key_fingerprint=record['signature']['public_key_fingerprint'], verification=row['status'])
        answer.update(_signed_answer(record, row, record['seq']))
        answer['approval'] = result['approval']
    return answer, 0


# ------------------------------------------------------------------ decision-verify

def add_verify(commands, name):
    command = commands.add_parser(name, help='Verify the decision chains and SSH signatures of a root or of one dossier (ADR-036)')
    command.add_argument('--root', required=True, help='Local project directory (as for iaf app)')
    command.add_argument('--dossier', metavar='ID', help='One dossier (default: every active and archived dossier)')


def handle_verify(args):
    from .dossier_store import Layout, approval_summary, blocked_approval, decision_chain, audit_signature_failure
    root = _root(args.root)
    layout = Layout(root)
    if args.dossier:
        kind, path, _ = _dossier(root, args.dossier)
        folders = [(args.dossier, kind, path)]
    else:
        folders = []
        for kind in ('design', 'review'):
            folders += [(item.name, kind, item) for item, _ in layout.iter_active(kind)]
            folders += [(item.name, kind, item) for item, _ in layout.iter_archived(kind)]
    rows, failed = [], 0
    for identifier, kind, path in folders:
        records, chain = decision_chain(path, root)
        approval = approval_summary(records, chain) if chain['status'] != 'BROKEN' else blocked_approval(chain)
        if chain['status'] == 'BROKEN':
            failed += 1
            if chain['cause'] == 'SIGNATURE_INVALID':
                audit_signature_failure(root, identifier, chain, 'verify_command')
        rows.append({'id': identifier, 'kind': kind, 'chain': {k: chain[k] for k in ('status', 'cause', 'broken_at', 'verified')},
                     'approval': approval['status'], 'signatures': chain['signatures']})
    from .decision_signing import tool_status
    return {'status': 'FAILED' if failed else 'OK', 'tool': tool_status(), 'dossiers': rows,
            'note': 'A verified signature proves possession of a key listed in an allowed_signers file you manage, '
                    'not organizational authority.'}, (1 if failed else 0)


# ------------------------------------------------------------------ decision-canonical

def add_canonical(commands, name):
    command = commands.add_parser(name, help='Write the exact bytes a signature of one decision record covers (ADR-036)')
    command.add_argument('--root', required=True, help='Local project directory (as for iaf app)')
    command.add_argument('--dossier', required=True, metavar='ID')
    command.add_argument('--record', required=True, type=int)
    command.add_argument('--output', required=True, help='New file to write the canonical bytes to')


def handle_canonical(args):
    import hashlib
    from .decision_signing import NAMESPACE, canonical_bytes
    from .dossier_store import DECISION_SCHEMA, read_decisions
    root = _root(args.root)
    _, path, _ = _dossier(root, args.dossier)
    record = next((r for r in read_decisions(path, root) if r['seq'] == args.record and r['schema'] == DECISION_SCHEMA), None)
    if record is None:
        fail('NOT_FOUND', 'Unknown decision record: ' + str(args.record))
    target = Path(args.output)
    if target.exists():
        fail('OUTPUT_EXISTS', 'Refusing to overwrite ' + str(target))
    data = canonical_bytes(record)
    target.write_bytes(data)
    return {'output': str(target), 'bytes': len(data), 'canonical_sha256': hashlib.sha256(data).hexdigest(),
            'namespace': NAMESPACE,
            'verify_with': 'ssh-keygen -Y verify -f <root>/allowed_signers -I <principal> -n ' + NAMESPACE
                           + ' -s <signature file> < ' + str(target)}, 0


COMMANDS = {
    'decision-sign': (add_sign, handle_sign),
    'decision-record': (add_record, handle_record),
    'decision-verify': (add_verify, handle_verify),
    'decision-canonical': (add_canonical, handle_canonical),
}
