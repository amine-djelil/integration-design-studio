"""Review F-01: the Bcc of an email is removed at intake, before anything is stored, hashed, exported or sent.

A unique canary is written in every place a Bcc can be (``.eml``: top-level Bcc, folded Resent-Bcc, attached message,
email and Outlook message attached as base64 files, CRLF and LF; ``.msg``: display Bcc, Bcc recipient, folded transport
headers, embedded message, email attached by value). Each fixture goes through every entry that keeps or answers with
the document: Design create and export, review upload, save, export and bundle import, link import (mock transport,
no network), LLM assistance and pre-fill requests, reports, journals. The canary must appear in no byte of any
artefact: every file under the temporary root, every ZIP member, every JSON string decoded from base64, every MIME
part decoded, every compound file stream (ASCII and UTF-16 alike)."""
import base64
import binascii
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
import zipfile

from iaf.model import FrameworkError
from email import message_from_bytes
from pathlib import Path

from iaf import cfb, documents, source_links
from iaf.architecture_assessment import analyze, render_report, source_gaps
from iaf.email_documents import BCC_TOMBSTONE, fingerprint, without_bcc
from iaf.pilot import Pilot, demo_input, extract_document
from iaf.review_workbench import ReviewWorkbench, assist_prepare, import_bundle, preview

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import build_document_fixtures as builder  # noqa: E402

CANARY = 'zqx-bcc-canary-91c4'
NEEDLES = (CANARY.encode('ascii'), CANARY.encode('utf-16-le'), CANARY.upper().encode('ascii'))
FIXTURES = {'mail.eml': builder.canary_eml(CANARY), 'mail-lf.eml': builder.canary_eml(CANARY, '\n'),
            'mail.msg': builder.canary_msg(CANARY),
            # Review CR-01: transport headers ending lines with a lone CR or LF, and an unusual field-name case.
            'mail-cr.msg': builder.canary_msg(CANARY, eol='\r', bcc='bCc'),
            'mail-lf.msg': builder.canary_msg(CANARY, eol='\n', bcc='BCC')}
B64 = re.compile(r'^[A-Za-z0-9+/=\r\n]{16,}$')


def b64(data):
    return base64.b64encode(data).decode('ascii')


def expand(blob, depth=0):
    """The blob, then what it holds: ZIP members, JSON strings (base64 decoded when they are), MIME parts decoded,
    compound file streams."""
    yield blob
    if depth > 8 or not blob:
        return
    if blob[:4] == b'PK\x03\x04':
        try:
            with zipfile.ZipFile(io.BytesIO(blob)) as archive:
                members = [archive.read(info) for info in archive.infolist()]
        except (zipfile.BadZipFile, ValueError):
            members = []
        for member in members:
            yield from expand(member, depth + 1)
        return
    if cfb.is_compound(blob):
        try:
            compound = cfb.CompoundFile(blob)
            streams = [compound.read(e) for e in compound.entries if e is not None and e.type == cfb.STREAM]
        except Exception:  # noqa: BLE001 - a fragment, not a whole file: its raw bytes were checked
            streams = []
        for stream in streams:
            yield from expand(stream, depth + 1)
        return
    stripped = blob.lstrip()
    if stripped[:1] in (b'{', b'['):
        try:
            value = json.loads(blob.decode('utf-8'))
        except (UnicodeError, ValueError):
            value = None
        stack = [value]
        while stack:
            item = stack.pop()
            if isinstance(item, dict):
                stack.extend(item.keys())
                stack.extend(item.values())
            elif isinstance(item, list):
                stack.extend(item)
            elif isinstance(item, str):
                yield item.encode('utf-8')
                if B64.match(item):
                    try:
                        yield from expand(base64.b64decode(item, validate=False), depth + 1)
                    except (binascii.Error, ValueError):
                        pass
        return
    if re.match(rb'^[!-9;-~]+[ \t]*:', blob):
        try:
            message = message_from_bytes(blob)
        except Exception:  # noqa: BLE001
            return
        for part in message.walk():
            if part.is_multipart():
                continue
            payload = part.get_payload(decode=True)
            if payload and payload != blob:
                yield from expand(payload, depth + 1)


class CanaryTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='iaf-canary-'))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.answers = []            # every answer an entry gave back (the page receives them)

    def assertClean(self, blob, where):
        for piece in expand(blob):
            for needle in NEEDLES:
                self.assertNotIn(needle, piece, where)

    def assertRootClean(self, stored=True):
        files = [p for p in self.root.rglob('*') if p.is_file()]
        self.assertEqual(bool(files), stored)
        for path in files:
            self.assertClean(path.read_bytes(), str(path.relative_to(self.root)))
        for number, answer in enumerate(self.answers):
            self.assertClean(answer if isinstance(answer, bytes) else json.dumps(answer).encode('utf-8'), 'answer %d' % number)

    def test_fixtures_carry_the_canary_everywhere(self):
        """The test is only as good as its fixtures: the canary is really there, in each place, before the intake."""
        for name, data in FIXTURES.items():
            found = sum(any(n in piece for n in NEEDLES) for piece in expand(data))
            self.assertGreaterEqual(found, 4, name)
        message = message_from_bytes(FIXTURES['mail.eml'])
        self.assertIn(CANARY, message['Bcc'])
        self.assertIn('folded-' + CANARY, ' '.join(message['Resent-Bcc'].split()))
        compound = cfb.CompoundFile(FIXTURES['mail.msg'])
        self.assertIn('__RECIP_VERSION1.0_#00000001', compound.root.children)
        self.assertGreaterEqual(compound.root.children['__RECIP_VERSION1.0_#00000001'].children['__SUBSTG1.0_3003001F'].size, 4096)

    def test_without_bcc_removes_every_canary_and_keeps_the_rest(self):
        for name, data in FIXTURES.items():
            kept, removed = without_bcc(data)
            self.assertTrue(removed, name)
            self.assertClean(kept, name)
            self.assertEqual(without_bcc(kept), (kept, False), name)       # idempotent
            self.assertEqual(fingerprint(data), fingerprint(kept))
            if name.endswith('.msg'):
                self.assertEqual(len(kept), len(data))                       # in place: structure unchanged
                self.assertEqual(cfb.CompoundFile(kept).root.children.keys(), cfb.CompoundFile(data).root.children.keys())
            else:
                eol = b'\n' if name == 'mail-lf.eml' else b'\r\n'
                self.assertEqual(kept.count(b'\r\n'), 0 if eol == b'\n' else kept.count(b'\n'))
                # Every other line is kept as it is (the attached files are re-encoded with their line length).
                head = data.split(eol + eol, 1)[0].split(eol)
                kept_head = kept.split(eol + eol, 1)[0].split(eol)
                self.assertEqual([l for l in head if CANARY.encode() not in l and not l.lower().startswith(b'resent-bcc')],
                                 [l for l in kept_head if not l.startswith(BCC_TOMBSTONE.encode())])
            parsed = documents.read(kept, name.rsplit('.', 1)[1])
            self.assertEqual(parsed['gaps'].get('bcc_removed_at_intake'), 1, name)
            self.assertTrue(all(row['status'] == 'READ' for row in parsed['attachments']), name)
            self.assertNotIn('bcc_not_shown', json.dumps(documents.report_gaps(parsed)))
        for other in sorted((ROOT / 'iaf/fixtures/documents').glob('spec.*')):
            if other.suffix not in ('.eml', '.msg'):
                self.assertEqual(without_bcc(other.read_bytes()), (other.read_bytes(), False), other.name)

    def test_design_create_export_and_link_download(self):
        app = Pilot(self.root)
        for name, data in FIXTURES.items():
            self.answers.append(extract_document({'name': name, 'content_base64': b64(data)}))
            project = dict(demo_input(), source_document={'name': name, 'content_base64': b64(data)})
            created = app.create(project)
            self.answers.append(created)
            payload = app.export(created['id'])
            self.answers.append(payload)
            with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                stored = json.loads(archive.read('input.json'))['source_document']
                self.assertIn('bcc_removed_at_intake', archive.read('DESIGN.md').decode('utf-8') + json.dumps(
                    extract_document(stored)))
            kept = base64.b64decode(stored['content_base64'])
            self.assertEqual(kept, without_bcc(data)[0])
            # A revision keeps the source as stored (no Bcc comes back).
            self.answers.append(app.update(created['id'], dict(project, objective=project['objective'] + ' (rev)'),
                                           created['revision']))
            # A document downloaded by this server: the record pins the bytes kept, the dossier accepts them.
            fetched = self.fetch(name, data)
            linked = dict(demo_input(), source_document={**fetched['source'], 'download_id': fetched['download']['download_id']})
            self.answers.append(app.create(linked))
            self.assertEqual(fetched['download']['sha256'], fingerprint(data))
        self.assertRootClean()

    def fetch(self, name, data):
        def send(url, headers, timeout):
            return 200, {'content-type': 'application/octet-stream'}, data
        answer = source_links.fetch({'url': 'https://docs.example.invalid/mail/' + name, 'classification': 'synthetic',
                                     'consent': {'host': 'docs.example.invalid', 'classification': 'synthetic', 'confirmed': True}},
                                    root=self.root, send=send, environ={})
        self.answers.append(answer)
        self.assertEqual(base64.b64decode(answer['source']['content_base64']), without_bcc(data)[0])
        return answer

    def test_review_upload_save_export_bundle_and_reports(self):
        workbench = ReviewWorkbench(self.root)
        for name, data in FIXTURES.items():
            kind = name.rsplit('.', 1)[1]
            source = {'name': name, 'content_base64': b64(data)}
            shown = preview(source)
            self.answers.append(shown)
            self.assertEqual(shown['source_sha256'], fingerprint(data))
            self.assertEqual(shown['document_gaps'].get('bcc_removed_at_intake'), 1)
            meta = workbench.create({'source': source, 'assessment': assessment(kind, data)})
            self.answers.append(meta)
            folder = workbench._case(meta['id'])
            stored = folder / 'inputs' / ('source.' + kind)
            self.assertEqual(stored.read_bytes(), without_bcc(data)[0])
            report = (folder / 'evidence' / 'REVIEW.md').read_text(encoding='utf-8')
            self.assertIn('The Bcc was removed at intake', report)
            self.assertIn('bcc_removed_at_intake', report)
            self.assertTrue((folder / 'evidence' / 'result.json').is_file())
            for include in (False, True):
                payload = workbench.export(meta['id'], include_source=include)
                self.answers.append(payload)
            restored = import_bundle({'content_base64': b64(payload)})
            self.answers.append(restored)
            # The same document downloaded from a link, then saved as a review pinned to the download.
            fetched = self.fetch(name, data)
            self.answers.append(workbench.create({'source': fetched['source'], 'assessment': assessment(kind, data),
                                                  'source_download': fetched['download']['download_id']}))
            # The CLI path: the original file on disk, its reports (Markdown and JSON) written under the root.
            original = self.root / ('original-' + name)
            original.write_bytes(data)
            result = analyze(assessment(kind, data), original)
            self.answers.append(result)
            self.answers.append(render_report(result, gaps=source_gaps(original)))
            original.unlink()
        self.assertRootClean()

    def test_llm_assistance_and_prefill_requests(self):
        for name, data in FIXTURES.items():
            source = {'name': name, 'content_base64': b64(data)}
            for op in ('extract', 'prefill'):
                answer = assist_prepare({'op': op, 'source': source, 'classification': 'synthetic'})
                self.answers.append(answer)
                self.assertEqual(answer['request']['document']['source_sha256'], fingerprint(data))
                self.assertIn('bcc_removed_at_intake', json.dumps(answer['request']))
            from iaf.llm_assist import index_document, prepare, prompt
            original = self.root / ('cli-' + name)
            original.write_bytes(data)
            request = prepare('extract', document=index_document(original), classification='synthetic')
            original.unlink()
            self.answers.extend([request, prompt(request)])
        self.assertRootClean(stored=False)         # preparing a request stores nothing


def assessment(kind, data):
    """A synthetic assessment pinned to the document as kept: one quotation of the body."""
    return {'schema': 'architecture-assessment/0.1', 'id': 'synthetic-canary-' + kind, 'title': 'Synthetic canary - ' + kind,
            'classification': 'synthetic', 'source_sha256': fingerprint(data), 'reconciliations': [],
            'controls': [builder.CONTROL],
            'claims': [{'id': kind + '-present', 'subject': 'orders', 'attribute': 'transport', 'scope': builder.SCOPE,
                        'value': 'HTTPS', 'evidence': [{'part': 2, 'kind': 'text', 'quote': 'Orders flow over HTTPS to the ERP.'}]}]}


if __name__ == '__main__':
    unittest.main()


class AmbiguousBccTests(unittest.TestCase):
    """Review N-01: a Bcc field behind a NUL, a control byte or a byte-order mark is not parsed as a field; it must
    be refused before anything is stored, never kept."""

    def test_msg_transport_headers_with_a_prefixed_bcc_are_refused(self):
        from iaf.email_documents import without_bcc
        for prefix in ('﻿', '\x00', '\x01', '﻿\x00'):
            for eol in ('\r\n', '\r', '\n'):
                with self.subTest(prefix=repr(prefix), eol=repr(eol)), self.assertRaises(FrameworkError) as ctx:
                    without_bcc(builder.canary_msg(CANARY, eol=eol, bcc=prefix + 'Bcc'))
                self.assertEqual(ctx.exception.code, 'DOCUMENT_TYPE')

    def test_ascii_transport_headers_with_a_prefixed_bcc_are_refused(self):
        from iaf.email_documents import _transport_scrub
        for prefix in (b'\x00', b'\xef\xbb\xbf', b'\x0b'):
            raw = b'Received: from relay.example.invalid\r\n' + prefix + b'Bcc: ' + CANARY.encode() + b'\r\n\r\n'
            with self.subTest(prefix=prefix), self.assertRaises(FrameworkError) as ctx:
                _transport_scrub(raw, False)
            self.assertEqual(ctx.exception.code, 'DOCUMENT_TYPE')
        # A Bcc word inside a value, or after folding whitespace, is not a field: nothing to refuse.
        plain = b'Received: from relay.example.invalid\r\nSubject: about bcc: lists\r\n\r\n'
        self.assertEqual(_transport_scrub(plain, False), plain)

    def test_eml_with_a_prefixed_bcc_is_refused(self):
        from iaf import documents
        from iaf.email_documents import without_bcc
        head = b'From: Ana <ana@shop.example.invalid>\r\nTo: erp@example.invalid\r\nDate: Mon, 2 Nov 2026 08:30:00 +0000\r\n'
        for prefix in (b'\x00', b'\xef\xbb\xbf'):
            bad = prefix + b'Bcc: ' + CANARY.encode() + b'\r\n'
            # At the top level the header block is not an email header block: the intake refuses the file.
            top = head + bad + b'Subject: Orders\r\nMIME-Version: 1.0\r\n\r\nBody.\r\n'
            with self.subTest(level='top', prefix=prefix), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / 'mail.eml'
                path.write_bytes(top)
                with self.assertRaises(FrameworkError) as ctx:
                    documents.read(path)
                self.assertEqual(ctx.exception.code, 'DOCUMENT_TYPE')
            # In an attached message, the Bcc removal refuses the email before anything is stored.
            nested = (head + b'Subject: Orders\r\nMIME-Version: 1.0\r\nContent-Type: multipart/mixed; boundary="b1"\r\n\r\n'
                      b'--b1\r\nContent-Type: text/plain\r\n\r\nSee attached.\r\n--b1\r\nContent-Type: message/rfc822\r\n\r\n'
                      + head + bad + b'Subject: Inner\r\n\r\nInner body.\r\n--b1--\r\n')
            with self.subTest(level='attached', prefix=prefix):
                with self.assertRaises(FrameworkError) as ctx:
                    without_bcc(nested)
                self.assertEqual(ctx.exception.code, 'DOCUMENT_TYPE')


class BccResidueTests(unittest.TestCase):
    """Review of 1.32.6: once the Bcc is removed, none of its recipients may remain anywhere in the bytes kept (another
    property, the slack of a compound-file sector, a copy in the body); otherwise the email is refused."""
    ADDRESS = 'hp@ex.invalid'

    def msg(self, body='Orders flow over HTTPS to the ERP.', extra_strings=None, name='Hidden Person'):
        recipient = {'__substg1.0_3001001F': builder._u(name), '__substg1.0_3003001F': builder._u(self.ADDRESS),
                     '__properties_version1.0': builder._props(b'\0' * 8, [(0x0C150003, builder.struct.pack('<I', 3))])}
        strings = {0x001A: 'IPM.Note', 0x0037: 'Residue', 0x0C1A: 'Ana', 0x0E04: 'Integration team', 0x1000: body}
        strings.update(extra_strings or {})
        return builder.msg_bytes(strings, recipients=[('Integration team', 'integration@erp.example.invalid')],
                                 extra={'__recip_version1.0_#00000001': recipient})

    def refused(self, data):
        with self.assertRaises(FrameworkError) as ctx:
            without_bcc(data)
        self.assertEqual(ctx.exception.code, 'DOCUMENT_TYPE')

    def test_clean_message_is_kept_without_its_bcc(self):
        out, removed = without_bcc(self.msg())
        self.assertTrue(removed)
        for needle in (self.ADDRESS, 'Hidden Person'):
            self.assertNotIn(needle.encode('utf-16-le'), out)

    def test_bcc_copied_in_the_body_or_another_property_is_refused(self):
        self.refused(self.msg(body='Copy for HP@EX.INVALID only.'))
        self.refused(self.msg(body='Hidden person said yes.'))                     # name, ASCII case ignored
        self.refused(self.msg(extra_strings={0x3FFA: self.ADDRESS}))              # last modifier name

    def test_bcc_left_in_sector_slack_is_refused(self):
        data = bytearray(self.msg())
        body = 'Orders flow over HTTPS to the ERP.'.encode('utf-16-le')
        at = bytes(data).index(body) + len(body)
        copy = self.ADDRESS.encode('utf-16-le')
        self.assertEqual(bytes(data[at:at + len(copy)]), b'\0' * len(copy))       # unused bytes of the mini sector
        data[at:at + len(copy)] = copy
        self.refused(bytes(data))

    def test_short_names_are_not_searched(self):
        out, removed = without_bcc(self.msg(body='Anne agrees.', name='Anne'))
        self.assertTrue(removed)

    def test_eml_bcc_copied_in_the_body_is_refused(self):
        head = 'From: a@example.invalid\r\nDate: Tue, 3 Nov 2026 10:00:00 +0000\r\nTo: b@example.invalid\r\nBcc: Hidden Person <%s>\r\nSubject: x\r\n\r\n'
        self.assertTrue(without_bcc((head % self.ADDRESS + 'Nothing else.\r\n').encode())[1])
        with self.assertRaises(FrameworkError):
            without_bcc((head % self.ADDRESS + 'Forwarded to %s too.\r\n' % self.ADDRESS).encode())
