"""ADR-036 (proposed): optional SSH signatures on dossier decision records.

Throwaway ed25519 keys are generated with ssh-keygen in temporary folders (the tests are skipped
when ssh-keygen is absent, except those about its absence). Covered: the signed bytes, signing an
existing record (signature record) and at decision time (embedded block), SIGNED_VERIFIED /
SIGNED_UNTRUSTED / SIGNATURE_INVALID / SIGNATURE_UNVERIFIABLE, writes refused behind an invalid
signature, audit-log events, migration (byte-identical records, same verification before and
after) and exports (signatures and allowed_signers fingerprints)."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import shlex
import unittest
import zipfile

from iaf import audit_log, cli
from iaf import decision_signing as ds
from iaf.dossier_migration import apply, dry_run
from iaf.dossier_store import DECISION_SCHEMA, SIGNATURE_SCHEMA, _record_digest, decision_chain
from iaf.model import FrameworkError, canonical, read_json
from iaf.pilot import Pilot, demo_input
from iaf.review_workbench import ReviewWorkbench, example

HAVE_SSH = shutil.which('ssh-keygen') is not None
DEFER = {'outcome': 'defer', 'confirmed': True, 'resolutions': {}, 'rationale': 'SYNTHETIC TEST ONLY: deferred.'}
KEYS = None
REVIEW_TEMPLATE = None


def setUpModule():
    global KEYS, REVIEW_TEMPLATE
    KEYS = tempfile.mkdtemp(prefix='iaf-sign-keys-')
    if HAVE_SSH:
        for name in ('alice', 'bob'):
            subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', name + '@example', '-f',
                            str(Path(KEYS) / name)], check=True, capture_output=True)
    # One synthetic review, built once and copied by the tests that need it.
    REVIEW_TEMPLATE = tempfile.mkdtemp(prefix='iaf-sign-review-')
    bench = ReviewWorkbench(Path(REVIEW_TEMPLATE) / 'root', demonstration=True)
    REVIEW_IDS.append(bench.create(example())['id'])


def tearDownModule():
    shutil.rmtree(KEYS, ignore_errors=True)
    shutil.rmtree(REVIEW_TEMPLATE, ignore_errors=True)


REVIEW_IDS = []


def key(name):
    return Path(KEYS) / name


def allowed_line(name, principal=None):
    kind, blob = key(name).with_suffix('.pub').read_text(encoding='utf-8').split()[:2]
    return (principal or name + '@example') + ' namespaces="' + ds.NAMESPACE + '" ' + kind + ' ' + blob + '\n'


def run_cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(argv))
    text = out.getvalue() or err.getvalue()
    return code, json.loads(text)


def rewrite(folder, seq, change):
    """Edit record ``seq`` and recompute every chain hash after it (an attacker with write access)."""
    files = sorted((folder / 'decisions').glob('*.json'))
    previous = None
    for file in files:
        record = read_json(file)
        if record['seq'] == seq:
            change(record)
        if previous is not None:
            record['prev_sha256'], record['previous'] = previous['sha256'], previous['id']
        if record.get('schema') == SIGNATURE_SCHEMA and record['signs']['seq'] == seq:
            target = read_json(files[seq - 1])
            record['signs'].update({'sha256': target['sha256'], 'canonical_sha256': ds.canonical_sha256(target)})
        record['sha256'] = _record_digest(record)
        file.write_bytes(canonical(record))
        previous = record


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.root = self.tmp / 'root'
        self.pilot = Pilot(self.root, demonstration=True)
        ds._CACHE.clear()

    def code(self, expected, fn, *args, **kwargs):
        with self.assertRaises(FrameworkError) as caught:
            fn(*args, **kwargs)
        self.assertEqual(caught.exception.code, expected, str(caught.exception))

    def decided(self):
        project = self.pilot.create(demo_input())
        return self.pilot.decide(project['id'], {**DEFER, 'run': project['run']})

    def review(self):
        shutil.copytree(Path(REVIEW_TEMPLATE) / 'root' / 'dossiers', self.root / 'dossiers', dirs_exist_ok=True)
        return REVIEW_IDS[0]

    def trust(self, *lines, folder=None):
        (folder or self.root).joinpath(ds.ALLOWED_SIGNERS).write_text(''.join(lines), encoding='utf-8', newline='\n')

    def sign(self, identifier, record='1', who='alice', principal=None):
        return run_cli('decision-sign', '--root', str(self.root), '--dossier', identifier, '--record', record,
                       '--key', str(key(who)), '--principal', principal or who + '@example')

    def events(self):
        return [e['event'] for e in audit_log.read(self.root)]


class SignedBytesTests(Base):
    def test_signed_bytes_are_the_canonical_record_without_signature_and_hash(self):
        project = self.decided()
        record = project['dossier_decisions'][0]
        data = ds.canonical_bytes({**record, 'signature': {'any': 'thing'}})
        body = json.loads(data)
        self.assertEqual(data, canonical(body))
        self.assertNotIn('sha256', body)
        self.assertNotIn('signature', body)
        for field in ('schema', 'seq', 'id', 'dossier', 'outcome', 'rationale', 'target', 'previous', 'prev_sha256', 'approval'):
            self.assertIn(field, body)
        self.assertEqual(body['target']['run'], project['run'])
        self.assertEqual(body['dossier'], {'id': project['id'], 'kind': 'design'})

    def test_unsigned_records_stay_valid_and_show_the_command_and_hash_to_sign(self):
        project = self.decided()
        view = self.pilot.get(project['id'])
        self.assertEqual(view['dossier_decisions'][0]['schema'], DECISION_SCHEMA)
        self.assertNotIn('signature', view['dossier_decisions'][0])
        self.assertEqual((view['decision_chain']['status'], view['approval']['status']), ('INTACT', 'DECLARED_NOT_AUTHENTICATED'))
        unsigned = view['decision_chain']['signatures']['unsigned']
        self.assertEqual(len(unsigned), 1)
        self.assertEqual(unsigned[0]['canonical_sha256'], ds.canonical_sha256(view['dossier_decisions'][0]))
        command = unsigned[0]['command']
        self.assertIn(' --dossier ' + project['id'] + ' --record 1 ', command)
        # The root is quoted for the user's shell (POSIX or Windows) and names this root, whatever its spelling
        # (a Windows temporary folder can be given in its short 8.3 form and printed in its long form).
        quoted = command.split(' --root ', 1)[1].split(' --dossier ', 1)[0]
        token = quoted.strip('"') if os.name == 'nt' else shlex.split(quoted)[0]
        self.assertEqual(Path(token).resolve(), Path(self.root).resolve())

    def test_malformed_blocks_are_invalid_without_running_anything(self):
        for block in ({}, {'scheme': 'gpg'}, {'scheme': 'ssh-sig', 'namespace': 'git', 'signer_principal': 'a@b',
                                               'public_key_fingerprint': 'x', 'signature': 'y'}):
            self.assertEqual(ds.verify(b'x', block, [])['status'], ds.INVALID)
        self.code('SIGNATURE_PRINCIPAL', ds.check_principal, 'two words')


@unittest.skipUnless(HAVE_SSH, 'ssh-keygen (OpenSSH) is not installed')
class SigningTests(Base):
    def test_fingerprint_is_the_one_ssh_keygen_prints(self):
        block = ds.sign(b'payload', key('alice'), 'alice@example')
        listed = subprocess.run(['ssh-keygen', '-l', '-E', 'sha256', '-f', str(key('alice').with_suffix('.pub'))],
                                capture_output=True, text=True, check=True, encoding='utf-8').stdout.split()[1]
        self.assertEqual(block['public_key_fingerprint'], listed)
        self.assertEqual(set(block), ds.BLOCK_KEYS)
        self.assertEqual(ds.parse_armor(block['signature'])['namespace'], ds.NAMESPACE)

    def test_sign_an_existing_record_untrusted_then_verified_by_root_or_dossier_file(self):
        project = self.decided()
        code, answer = self.sign(project['id'])
        self.assertEqual((code, answer['approval'], answer['verification']['reason']),
                         (0, 'SIGNED_UNTRUSTED', 'NO_ALLOWED_SIGNERS_FILE'))
        view = self.pilot.get(project['id'])
        records = view['dossier_decisions']
        self.assertEqual([r['schema'] for r in records], [DECISION_SCHEMA, SIGNATURE_SCHEMA])
        self.assertEqual(records[1]['signs'], {'seq': 1, 'id': records[0]['id'], 'sha256': records[0]['sha256'],
                                               'canonical_sha256': ds.canonical_sha256(records[0])})
        self.assertNotIn('signature', records[0])  # the signed record stays byte for byte as written
        self.assertEqual(view['approval']['status'], 'SIGNED_UNTRUSTED')
        self.assertEqual(view['decision_records'], {'complete': True, 'missing': 0})
        self.assertEqual(view['decision_chain']['signatures']['unsigned'], [])
        self.trust(allowed_line('alice'))
        view = self.pilot.get(project['id'])
        self.assertEqual((view['approval']['status'], view['approval']['signers'], view['approval']['authentication']),
                         ('SIGNED_VERIFIED', ['alice@example'], 'SSH_SIGNATURE_KEY_POSSESSION'))
        self.assertEqual(view['decision_chain']['signatures']['results'][0]['trusted_by'], 'root')
        (self.root / ds.ALLOWED_SIGNERS).unlink()
        self.trust(allowed_line('alice'), folder=self.root / 'dossiers' / project['id'])
        view = self.pilot.get(project['id'])
        self.assertEqual((view['approval']['status'], view['decision_chain']['signatures']['results'][0]['trusted_by']),
                         ('SIGNED_VERIFIED', 'dossier'))
        self.assertIn('decision.sign', self.events())
        # A later decision is unsigned again: the approval follows the latest verdict.
        self.pilot.decide(project['id'], {**DEFER, 'run': view['run'], 'rationale': 'SYNTHETIC TEST ONLY: again.'})
        self.assertEqual(self.pilot.get(project['id'])['approval']['status'], 'DECLARED_NOT_AUTHENTICATED')

    def test_untrusted_signer(self):
        project = self.decided()
        self.trust(allowed_line('alice'))
        self.assertEqual(self.sign(project['id'], who='bob')[1]['verification']['reason'], 'SIGNER_NOT_IN_ALLOWED_SIGNERS')
        self.assertEqual(self.pilot.get(project['id'])['approval']['status'], 'SIGNED_UNTRUSTED')
        # Bob's key listed under Alice's principal does not make Bob Alice.
        self.trust(allowed_line('alice'), allowed_line('bob', 'carol@example'))
        self.assertEqual(self.pilot.get(project['id'])['approval']['status'], 'SIGNED_UNTRUSTED')
        # A key listed for another namespace is not trusted for decisions.
        self.trust(allowed_line('bob').replace(ds.NAMESPACE, 'git'))
        self.assertEqual(self.pilot.get(project['id'])['approval']['status'], 'SIGNED_UNTRUSTED')

    def test_duplicate_signature_and_unknown_record_are_refused_and_audited(self):
        project = self.decided()
        self.assertEqual(self.sign(project['id'])[0], 0)
        code, answer = self.sign(project['id'])
        self.assertEqual((code, answer['error']['code']), (4, 'SIGNATURE_DUPLICATE'))
        code, answer = self.sign(project['id'], record='2')  # record 2 is the signature record
        self.assertEqual(answer['error']['code'], 'NOT_FOUND')
        self.assertEqual(self.sign(project['id'], record='latest', who='bob')[0], 0)  # co-signature
        self.assertEqual(self.events().count('decision.sign_refused'), 2)
        self.assertEqual(len(self.pilot.get(project['id'])['decision_chain']['signatures']['results']), 2)

    def test_sign_at_decision_time_review_and_design(self):
        identifier = self.review()
        self.trust(allowed_line('alice'))
        code, answer = run_cli('decision-record', '--root', str(self.root), '--dossier', identifier, '--outcome', 'approve',
                               '--rationale', 'SYNTHETIC TEST ONLY: approved.', '--sign-key', str(key('alice')),
                               '--principal', 'alice@example', '--yes')
        self.assertEqual((code, answer['approval']['status'], answer['verification']['status']), (0, 'SIGNED_VERIFIED', 'VERIFIED'))
        review = ReviewWorkbench(self.root).get(identifier)
        record = review['decisions'][0]
        self.assertEqual((record['schema'], record['approval'], record['signature']['signer_principal']),
                         (DECISION_SCHEMA, 'DECLARED_NOT_AUTHENTICATED', 'alice@example'))
        self.assertTrue(review['decision_chain']['signatures']['results'][0]['embedded'])
        self.assertEqual(review['approval']['status'], 'SIGNED_VERIFIED')
        project = self.pilot.create(demo_input())
        code, answer = run_cli('decision-record', '--root', str(self.root), '--dossier', project['id'], '--outcome', 'defer',
                               '--rationale', 'SYNTHETIC TEST ONLY: deferred.', '--sign-key', str(key('bob')),
                               '--principal', 'bob@example', '--yes')
        self.assertEqual((code, answer['approval']['status']), (0, 'SIGNED_UNTRUSTED'))
        self.assertEqual(run_cli('decision-record', '--root', str(self.root), '--dossier', project['id'],
                                 '--outcome', 'defer', '--rationale', 'x')[1]['error']['code'], 'DECISION_CONFIRMATION')

    def test_tampered_signed_record_is_signature_invalid_and_blocks_writes(self):
        identifier = self.review()
        bench = ReviewWorkbench(self.root, demonstration=True)
        folder = self.root / 'dossiers' / identifier
        bench.decide(identifier, {'outcome': 'defer', 'rationale': 'SYNTHETIC TEST ONLY: first.', 'expected_records': 0,
                                  'confirmed': True}, signer=ds.signer(key('alice'), 'alice@example'))
        self.trust(allowed_line('alice'))
        self.assertEqual(self.sign(identifier, who='bob')[0], 0)
        self.assertEqual(bench.get(identifier)['approval']['status'], 'SIGNED_VERIFIED')
        # The hash chain is recomputed by the attacker: only the signatures can tell.
        rewrite(folder, 1, lambda r: r.update(rationale='Edited after the fact.'))
        ds._CACHE.clear()
        records, chain = decision_chain(folder)
        self.assertEqual((chain['status'], chain['cause'], chain['broken_at'], records), ('BROKEN', 'SIGNATURE_INVALID', 1, []))
        view = bench.get(identifier, tolerate_broken_chain=True)
        self.assertEqual((view['approval']['status'], view['decisions']), ('SIGNATURE_INVALID', []))
        self.code('DOSSIER_INTEGRITY', bench.decide, identifier, {'outcome': 'defer', 'rationale': 'x', 'expected_records': 2,
                                                                  'confirmed': True})
        self.assertEqual(self.sign(identifier)[1]['error']['code'], 'DOSSIER_INTEGRITY')
        code, report = run_cli('decision-verify', '--root', str(self.root))
        self.assertEqual((code, report['status'], report['dossiers'][0]['approval']), (1, 'FAILED', 'SIGNATURE_INVALID'))
        failures = [e for e in audit_log.read(self.root) if e['event'] == 'decision.verify_failed']
        self.assertEqual({e['details']['context'] for e in failures}, {'write_refused', 'verify_command'})
        self.assertEqual(audit_log.verify(self.root)['status'], 'INTACT')

    def test_tampered_signature_record_or_swapped_signature(self):
        project = self.decided()
        self.assertEqual(self.sign(project['id'])[0], 0)
        folder = self.root / 'dossiers' / project['id']
        other = ds.sign(b'other bytes', key('alice'), 'alice@example')
        rewrite(folder, 2, lambda r: r.update(signature=other))
        ds._CACHE.clear()
        _, chain = decision_chain(folder)
        self.assertEqual((chain['status'], chain['cause'], chain['broken_at'], chain['verified']), ('BROKEN', 'SIGNATURE_INVALID', 2, 1))
        self.code('DOSSIER_INTEGRITY', self.pilot.export, project['id'])
        # A signature record whose ``signs`` no longer matches its target is a hash-chain break.
        rewrite(folder, 2, lambda r: r['signs'].update(seq=1, id='dd-forged'))
        self.assertEqual(decision_chain(folder)[1]['cause'], 'HASH_CHAIN')

    def test_export_carries_signatures_and_allowed_signers_fingerprints(self):
        project = self.decided()
        self.trust(allowed_line('alice'))
        self.sign(project['id'])
        with zipfile.ZipFile(io.BytesIO(self.pilot.export(project['id']))) as archive:
            provenance = json.loads(archive.read('decision-signatures.json'))
            decisions = json.loads(archive.read('dossier-decisions.json'))
        self.assertEqual((provenance['schema'], provenance['status'], provenance['chain']['status']),
                         ('iaf-decision-signatures/0.1', 'VERIFIED', 'INTACT'))
        import hashlib
        self.assertEqual(provenance['allowed_signers'][0]['sha256'], hashlib.sha256((self.root / ds.ALLOWED_SIGNERS).read_bytes()).hexdigest())
        self.assertEqual(provenance['signatures'][0]['signature'], decisions[1]['signature'])
        identifier = self.review()
        ReviewWorkbench(self.root).decide(identifier, {'outcome': 'defer', 'rationale': 'SYNTHETIC TEST ONLY.', 'expected_records': 0,
                                                       'confirmed': True}, signer=ds.signer(key('alice'), 'alice@example'))
        with zipfile.ZipFile(io.BytesIO(ReviewWorkbench(self.root).export(identifier))) as archive:
            provenance = json.loads(archive.read('decision-signatures.json'))
            record = json.loads(archive.read('decisions/000001.json'))
        self.assertEqual((provenance['status'], provenance['results'][0]['embedded']), ('VERIFIED', True))
        self.assertEqual(provenance['signatures'][0]['signature'], record['signature'])
        # A review whose signature no longer verifies is not exported (same rule as a design dossier).
        folder = self.root / 'dossiers' / identifier
        rewrite(folder, 1, lambda r: r['signature'].update(public_key_fingerprint='SHA256:forged'))
        ds._CACHE.clear()
        self.code('DOSSIER_INTEGRITY', ReviewWorkbench(self.root).export, identifier)

    def test_migration_keeps_signed_records_byte_identical_and_verifies_them(self):
        identifier = self.review()
        bench = ReviewWorkbench(self.root, demonstration=True)
        bench.decide(identifier, {'outcome': 'defer', 'rationale': 'SYNTHETIC TEST ONLY.', 'expected_records': 0,
                                  'confirmed': True}, signer=ds.signer(key('alice'), 'alice@example'))
        project = self.decided()
        self.sign(project['id'], who='bob')
        self.trust(allowed_line('alice'), allowed_line('bob'))
        # Put both dossiers where a pre-1.27 version kept them (records and signatures included).
        legacy_review = self.root / 'review-workbench' / identifier
        legacy_review.parent.mkdir()
        os.replace(self.root / 'dossiers' / identifier, legacy_review)
        os.replace(self.root / 'dossiers' / project['id'], self.root / project['id'])
        for folder in (legacy_review, self.root / project['id']):
            (folder / 'dossier.json').unlink()
            (folder / 'list-cache.json').unlink(missing_ok=True)
        before = {f.parent.parent.name + '/decisions/' + f.name: f.read_bytes() for f in self.root.rglob('decisions/*.json')}
        self.assertEqual(len(before), 3)
        report, code = dry_run(self.root)
        self.assertEqual((code, report['status']), (0, 'WOULD_MIGRATE'))
        report, code = apply(self.root)
        self.assertEqual((code, report['status']), (0, 'MIGRATED'), json.dumps(report)[:2000])
        for row in report['dossiers']:
            self.assertEqual(row['before']['signatures'], row['after']['signatures'])
            self.assertEqual([r['status'] for r in row['after']['signatures']['results']], ['VERIFIED'])
        for name, data in before.items():
            moved = self.root / 'dossiers' / name
            self.assertEqual(moved.read_bytes(), data, name)
        self.assertEqual(ReviewWorkbench(self.root).get(identifier)['approval']['status'], 'SIGNED_VERIFIED')
        self.assertEqual(self.pilot.get(project['id'])['approval']['status'], 'SIGNED_VERIFIED')

    def test_migration_aborts_on_an_invalid_signature(self):
        project = self.decided()
        self.sign(project['id'])
        os.replace(self.root / 'dossiers' / project['id'], self.root / project['id'])
        (self.root / project['id'] / 'dossier.json').unlink()
        rewrite(self.root / project['id'], 1, lambda r: r.update(rationale='Edited after the fact.'))
        report, code = dry_run(self.root)
        self.assertEqual((code, report['status']), (1, 'WOULD_ABORT'))
        self.assertEqual(report['dossiers'][0]['before']['error']['code'], 'DOSSIER_INTEGRITY')

    def test_canonical_bytes_command_lets_anyone_verify_with_ssh_keygen(self):
        project = self.decided()
        self.trust(allowed_line('alice'))
        self.sign(project['id'])
        target = self.tmp / 'record.bin'
        code, answer = run_cli('decision-canonical', '--root', str(self.root), '--dossier', project['id'], '--record', '1',
                               '--output', str(target))
        self.assertEqual(code, 0)
        record = self.pilot.get(project['id'])['dossier_decisions'][1]
        sig = self.tmp / 'record.sig'
        sig.write_text(record['signature']['signature'], encoding='utf-8', newline='\n')
        with open(target, 'rb') as stream:
            checked = subprocess.run(['ssh-keygen', '-Y', 'verify', '-f', str(self.root / ds.ALLOWED_SIGNERS), '-I', 'alice@example',
                                      '-n', ds.NAMESPACE, '-s', str(sig)], stdin=stream, capture_output=True)
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertEqual(answer['canonical_sha256'], record['signs']['canonical_sha256'])


class MissingToolTests(Base):
    def setUp(self):
        super().setUp()
        previous = os.environ.get('IAF_SSH_KEYGEN')
        os.environ['IAF_SSH_KEYGEN'] = str(self.tmp / 'no-such-ssh-keygen')
        self.addCleanup(lambda: os.environ.pop('IAF_SSH_KEYGEN') if previous is None else os.environ.update(IAF_SSH_KEYGEN=previous))

    def test_signing_unavailable_is_reported(self):
        project = self.decided()
        self.assertEqual(ds.tool_status(), 'UNAVAILABLE')
        code, answer = run_cli('decision-sign', '--root', str(self.root), '--dossier', project['id'], '--record', '1',
                               '--key', str(self.tmp / 'k'), '--principal', 'you@example')
        self.assertEqual((code, answer['error']['code']), (4, 'SIGNING_UNAVAILABLE'))
        self.assertEqual(self.events()[-1], 'decision.sign_refused')
        self.assertEqual(self.pilot.get(project['id'])['decision_chain']['signatures']['tool'], 'UNAVAILABLE')

    @unittest.skipUnless(HAVE_SSH, 'ssh-keygen (OpenSSH) is not installed')
    def test_existing_signatures_are_unverifiable_and_do_not_block(self):
        project = self.decided()
        folder = self.root / 'dossiers' / project['id']
        tool = os.environ.pop('IAF_SSH_KEYGEN')
        try:
            self.assertEqual(self.sign(project['id'])[0], 0)
        finally:
            os.environ['IAF_SSH_KEYGEN'] = tool
        ds._CACHE.clear()
        view = self.pilot.get(project['id'])
        self.assertEqual((view['decision_chain']['status'], view['approval']['status'],
                          view['decision_chain']['signatures']['results'][0]['status']),
                         ('INTACT', 'SIGNATURE_UNVERIFIABLE', 'UNVERIFIABLE'))
        # Structural checks still run without ssh-keygen: a fingerprint mismatch is INVALID.
        rewrite(folder, 2, lambda r: r['signature'].update(public_key_fingerprint='SHA256:forged'))
        self.assertEqual(decision_chain(folder)[1]['cause'], 'SIGNATURE_INVALID')

    def test_unsigned_dossiers_are_unaffected(self):
        project = self.decided()
        view = self.pilot.get(project['id'])
        self.assertEqual((view['decision_chain']['status'], view['approval']['status'],
                          view['decision_chain']['signatures']['status']), ('INTACT', 'DECLARED_NOT_AUTHENTICATED', 'NONE'))


if __name__ == '__main__':
    unittest.main()
