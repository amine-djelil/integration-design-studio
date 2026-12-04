"""v1.32 email messages in the unified intake (iaf/documents.py, iaf/email_documents.py, iaf/cfb.py): .eml (RFC 5322 /
MIME) and .msg (Outlook compound file), their attachments read as sub-documents, both entries, evidence, link import.

Fixtures: iaf/fixtures/documents/spec.eml and spec.msg (built by tools/build_document_fixtures.py, README expectations)."""
import base64
import io
import json
import shutil
import struct
import sys
import tempfile
import unittest
import zipfile
from copy import deepcopy
from pathlib import Path

from iaf import cfb, documents, email_documents
from iaf.architecture_assessment import analyze, render_report, source_gaps, validate_assessment
from iaf.i18n import language
from iaf.llm_assist import index_document, prepare, validate_response
from iaf.model import FrameworkError, digest
from iaf.pilot import extract_document
from iaf.review_workbench import ReviewWorkbench, import_bundle, preview, replay_review
from iaf.visual_units import collect, refs

ROOT = Path(__file__).resolve().parents[1]
FX = ROOT / 'iaf/fixtures/documents'
sys.path.insert(0, str(ROOT / 'tools'))
import build_document_fixtures as builder  # noqa: E402

EML = (FX / 'spec.eml').read_bytes()
MSG = (FX / 'spec.msg').read_bytes()
HEAD = [('From', 'Ana <ana@shop.example.invalid>'), ('To', 'erp@example.invalid'), ('Date', 'Tue, 3 Nov 2026 10:00:00 +0000'),
        ('Subject', 'Synthetic'), ('MIME-Version', '1.0')]


def b64(data):
    return base64.b64encode(data).decode('ascii')


def code(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except FrameworkError as exc:
        return exc.code
    raise AssertionError('no FrameworkError')


def plain(text, charset='utf-8', headers=HEAD, encoding='8bit'):
    body = text if isinstance(text, bytes) else text.encode(charset)
    head = builder.mime_part(list(headers) + [('Content-Type', 'text/plain; charset="' + charset + '"'),
                                              ('Content-Transfer-Encoding', encoding)], '').encode('ascii')
    return head + body


def with_attachments(body_text, attachments, headers=HEAD):
    """A multipart/mixed message: a text body, then [(media type, name, bytes)] base64 attachments."""
    parts = [builder.mime_part([('Content-Type', 'text/plain; charset="utf-8"')], body_text)]
    parts += [builder.attachment_part(media, name, data) for media, name, data in attachments]
    head, body = builder.multipart('mixed', 'b-test', parts)
    return builder.mime_message(headers, head, body)


def assessment(kind):
    return json.loads((FX / ('assessment-' + kind + '.json')).read_text(encoding='utf-8'))


class DetectionTests(unittest.TestCase):
    def test_types_come_from_the_content(self):
        self.assertEqual(documents.detect(EML), 'eml')
        self.assertEqual(documents.detect(MSG), 'msg')
        self.assertEqual(documents.check_type('mail.eml', EML), 'eml')
        self.assertEqual(documents.check_type('mail.msg', MSG), 'msg')
        self.assertEqual(documents.suffix_for(EML, 'x.txt'), '.eml')
        self.assertEqual(documents.suffix_for(MSG), '.msg')
        self.assertIn('.eml', documents.ACCEPT)
        self.assertIn('.msg', documents.ACCEPT)

    def test_extension_alone_is_never_enough(self):
        # A .eml without an RFC 5322 header block, or with From only, is not an email.
        self.assertEqual(code(documents.check_type, 'a.eml', b'Hello, this is not a message.\n'), 'DOCUMENT_TYPE')
        self.assertEqual(code(documents.check_type, 'a.eml', b'From: a@example.invalid\n\nbody\n'), 'DOCUMENT_TYPE')
        self.assertEqual(code(documents.check_type, 'a.eml', (FX / 'spec.md').read_bytes()), 'DOCUMENT_TYPE')
        # An email named as text, or as another type, is a mismatch; so is any other content named .msg.
        self.assertEqual(code(documents.check_type, 'notes.txt', EML), 'DOCUMENT_TYPE')
        self.assertEqual(code(documents.check_type, 'spec.pdf', EML), 'DOCUMENT_TYPE')
        self.assertEqual(code(documents.check_type, 'a.msg', EML), 'DOCUMENT_TYPE')
        self.assertEqual(code(documents.check_type, 'a.eml', MSG), 'DOCUMENT_TYPE')
        self.assertEqual(code(documents.check_type, 'a.docx', MSG), 'DOCUMENT_TYPE')
        other = builder.cfb_bytes({'WordDocument': b'x' * 100})
        self.assertEqual(documents.detect(other), 'legacy-office')
        try:
            documents.check_type('a.msg', other)
        except FrameworkError as exc:
            self.assertIn('msg expected', str(exc))
        else:
            self.fail('a compound file without a message is refused')
        # Header-like text without From/Date stays text (no change for existing text documents).
        self.assertEqual(documents.detect(b'Subject: notes\nOwner: team\n\nbody\n'), 'text')


class EmlTests(unittest.TestCase):
    def setUp(self):
        self.doc = documents.read(EML, 'eml')

    def test_units_headers_body_and_attachments(self):
        doc = self.doc
        self.assertEqual((doc['type'], doc['unit_kind'], [u['title'] for u in doc['units']]), ('eml', 'part', ['Headers', 'Body']))
        self.assertEqual(doc['email'], {'from': 'Renée Martin <renee.martin@shop.example.invalid>',
                                        'to': 'Integration team <integration@erp.example.invalid>',
                                        'cc': 'warehouse@example.invalid', 'date': 'Mon, 2 Nov 2026 09:30:00 +0100',
                                        'subject': 'Order integration — design summary'})
        self.assertIn('orders flow from the web shop to the erp over https.', doc['units'][1]['text'])
        self.assertEqual(doc['units'][1]['not_extracted'], {'alt_text': 1, 'picture': 2})
        self.assertEqual(doc['gaps'], {'bcc_removed_at_intake': 1, 'other_headers': 4})   # review F-01
        self.assertEqual([(a['number'], a['name'], a['status'], a['type']) for a in doc['attachments']],
                         [(1, 'interfaces.xlsx', 'READ', 'xlsx'), (2, 'design.pdf', 'READ', 'pdf')])
        pdf = doc['attachments'][1]['document']
        self.assertEqual(len(pdf['units']), 3)
        self.assertIn('retried three times', pdf['units'][2]['text'])

    def test_bcc_is_never_read_nor_shown(self):
        everything = json.dumps(documents.preview(self.doc)) + documents.plain_text(self.doc) + json.dumps(
            [t for _l, t in documents.index_units(self.doc)])
        self.assertNotIn('archive@example.invalid', everything)
        self.assertNotIn('bcc', self.doc['email'])

    def test_html_body_cid_picture_is_a_visual_candidate_and_nothing_is_fetched(self):
        rows = self.doc['visual_candidates']
        self.assertEqual([r['location'] for r in rows], [{'part': 2}, {'part': 2}])
        self.assertTrue(rows[0]['external'])
        self.assertEqual((rows[1]['media_type'], rows[1]['data']), ('image/png', builder.PNG))
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        path = folder / 'mail.eml'
        path.write_bytes(EML)
        collected = collect(path, 'rendered', soffice=False)
        self.assertEqual([(r['location_kind'], r['locations'], r['media_type'], r['alt_text']) for r in refs(collected)],
                         [('part', [2], 'image/png', ['Target diagram'])])
        self.assertEqual(collected['not_sent'], [{'location': {'part': 2}, 'reason': 'EXTERNAL_LINK_NOT_FETCHED'}])

    def test_plain_body_preferred_and_alternatives_reported(self):
        alt_head, alt_body = builder.multipart('alternative', 'alt', [
            builder.mime_part([('Content-Type', 'text/plain; charset="utf-8"')], 'Plain variant over HTTPS.'),
            builder.mime_part([('Content-Type', 'text/html; charset="utf-8"')], '<html><body><p>HTML variant</p></body></html>')])
        doc = documents.read(builder.mime_message(HEAD, alt_head, alt_body), 'eml')
        self.assertEqual(doc['units'][1]['raw'], 'Plain variant over HTTPS.')
        self.assertEqual(doc['gaps']['alternative_body'], 1)
        self.assertEqual(doc['attachments'], [])

    def test_encodings(self):
        # RFC 2047 headers in two charsets; declared body charset honoured.
        doc = documents.read(plain('Caf\xe9 de Z\xfcrich', 'iso-8859-1', encoding='8bit'), 'eml')
        self.assertEqual((doc['units'][1]['raw'], doc['encoding']), ('Café de Zürich', 'iso-8859-1'))
        quoted = documents.read(plain(b'R=C3=A9sum=C3=A9', 'utf-8', encoding='quoted-printable'), 'eml')
        self.assertEqual(quoted['units'][1]['raw'], 'Résumé')
        # A declared charset that does not decode the bytes: the intake fallback (UTF-8, then Windows-1252), reported.
        wrong = documents.read(plain('caf\xe9'.encode('cp1252'), 'utf-8'), 'eml')
        self.assertEqual((wrong['units'][1]['raw'], wrong['encoding'], wrong['gaps']['charset_not_matching']), ('café', 'cp1252', 1))
        # No charset: detected with the same fallback; an unknown charset: same.
        bare = HEAD + [('Content-Type', 'text/plain')]
        undeclared = documents.read(builder.mime_part(bare, '').encode('ascii') + 'déjà'.encode('utf-8'), 'eml')
        self.assertEqual((undeclared['units'][1]['raw'], undeclared['encoding']), ('déjà', 'utf-8'))
        unknown = documents.read(plain(b'plain text', 'x-unknown-charset'), 'eml')
        self.assertEqual((unknown['units'][1]['raw'], unknown['gaps']['charset_not_matching']), ('plain text', 1))
        subject = [('From', '=?ISO-8859-1?Q?Andr=E9?= <a@example.invalid>'), ('Date', 'Tue, 3 Nov 2026 10:00:00 +0000'),
                   ('Subject', '=?UTF-8?B?w4ljaMOpYW5jZSDihpIgRVJQ?=')]
        self.assertEqual(documents.read(plain('x', headers=subject), 'eml')['email'],
                         {'from': 'André <a@example.invalid>', 'date': 'Tue, 3 Nov 2026 10:00:00 +0000', 'subject': 'Échéance → ERP'})

    def test_attachments_recursion_and_depth_limit(self):
        inner = with_attachments('Inner body.', [('text/plain', 'deep.txt', b'Deep attachment text.')])
        middle = with_attachments('Middle body.', [('message/rfc822', 'inner.eml', inner)])
        outer = with_attachments('Outer body.', [('message/rfc822', 'middle.eml', middle),
                                                 ('text/markdown', 'notes.md', b'# Notes\n\nNested notes.\n')])
        doc = documents.read(outer, 'eml')
        first = doc['attachments'][0]
        self.assertEqual((first['status'], first['type']), ('READ', 'eml'))
        second = first['document']['attachments'][0]
        self.assertEqual((second['status'], second['type']), ('READ', 'eml'))      # depth 2: read
        third = second['document']['attachments'][0]
        self.assertEqual((third['status'], third['reason']), ('NOT_READ', 'DEPTH_LIMIT'))   # depth 3: not read
        locations = [loc for loc, _t in documents.index_units(doc)]
        self.assertIn({'attachment': [1, 1], 'part': 2}, locations)
        self.assertIn({'attachment': 2, 'section': 1}, locations)
        rows = documents.report_gaps(doc)['units']
        self.assertIn({'location': {'attachment': [1, 1, 1]}, 'hidden': False, 'no_text': True,
                       'not_extracted': {'attachment_depth_limit': 1}}, rows)
        text = documents.plain_text(doc)
        self.assertIn('[attachment 1.1, part 2 — body]', text)
        self.assertIn('[attachment 2, section 1 — Notes]', text)

    def test_attachment_limits_and_refusals(self):
        bomb = io.BytesIO()
        with zipfile.ZipFile(bomb, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('xl/workbook.xml', ' ' * (2 * 1024 * 1024))
        renamed = (FX / 'spec.xlsx').read_bytes()
        doc = documents.read(with_attachments('Body.', [
            ('application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'bomb.xlsx', bomb.getvalue()),
            ('application/pdf', 'renamed.pdf', renamed),
            ('application/octet-stream', 'tool.exe', b'MZ\x90\x00'),
            ('image/png', 'diagram.png', builder.PNG),
            ('application/msword', 'old.doc', builder.cfb_bytes({'WordDocument': b'x'}))]), 'eml')
        self.assertEqual([(a['status'], a['reason']) for a in doc['attachments']],
                         [('NOT_READ', 'DOCUMENT_LIMIT'), ('NOT_READ', 'TYPE_MISMATCH'), ('NOT_READ', 'UNSUPPORTED_TYPE'),
                          ('NOT_READ', 'PICTURE'), ('NOT_READ', 'LEGACY_OFFICE')])
        self.assertEqual(doc['visual_candidates'][-1]['location'], {'attachment': 4})
        saved = email_documents.MAX_ATTACHMENTS, email_documents.MAX_ATTACHMENT_BYTES
        try:
            email_documents.MAX_ATTACHMENTS = 2
            email_documents.MAX_ATTACHMENT_BYTES = 10
            many = documents.read(with_attachments('Body.', [('text/plain', 'a%d.txt' % i, b'attachment text %d' % i)
                                                             for i in range(4)]), 'eml')
            self.assertEqual([a['reason'] for a in many['attachments']], ['SIZE_LIMIT', 'SIZE_LIMIT'])
            self.assertEqual(many['gaps']['attachments_over_limit'], 2)
        finally:
            email_documents.MAX_ATTACHMENTS, email_documents.MAX_ATTACHMENT_BYTES = saved

    def test_malformed_mime_and_limits_are_refused(self):
        no_boundary = builder.mime_part(HEAD + [('Content-Type', 'multipart/mixed')], 'body').encode('ascii')
        self.assertEqual(code(documents.read, no_boundary, 'eml'), 'DOCUMENT_TYPE')
        missing_start = builder.mime_part(HEAD + [('Content-Type', 'multipart/mixed; boundary="zz"')], 'no parts').encode('ascii')
        self.assertEqual(code(documents.read, missing_start, 'eml'), 'DOCUMENT_TYPE')
        self.assertEqual(code(documents.read, b'not an email at all', 'eml'), 'DOCUMENT_TYPE')
        saved = email_documents.MAX_MIME_PARTS
        try:
            email_documents.MAX_MIME_PARTS = 3
            self.assertEqual(code(documents.read, with_attachments('x', [('text/plain', 'a.txt', b'a')] * 3), 'eml'),
                             'DOCUMENT_LIMIT')
        finally:
            email_documents.MAX_MIME_PARTS = saved

    def test_signed_and_encrypted_parts(self):
        signed_head, signed_body = builder.multipart('signed', 'sig', [
            builder.mime_part([('Content-Type', 'text/plain; charset="utf-8"')], 'Signed body over HTTPS.'),
            builder.mime_part([('Content-Type', 'application/pkcs7-signature; name="smime.p7s"'),
                               ('Content-Transfer-Encoding', 'base64')], 'AAAA')],
            [('Content-Type', 'multipart/signed; protocol="application/pkcs7-signature"; boundary="sig"')])
        signed_head = [signed_head[1]]
        doc = documents.read(builder.mime_message(HEAD, signed_head, signed_body), 'eml')
        self.assertEqual((doc['units'][1]['raw'], doc['signature'], doc['gaps']['signature']),
                         ('Signed body over HTTPS.', 'NOT_VERIFIED', 1))
        self.assertEqual(doc['attachments'], [])
        enc_head, enc_body = builder.multipart('encrypted', 'enc', [
            builder.mime_part([('Content-Type', 'application/pgp-encrypted')], 'Version: 1'),
            builder.mime_part([('Content-Type', 'application/octet-stream')], '-----BEGIN PGP MESSAGE-----\r\nxx')])
        encrypted = documents.read(builder.mime_message(HEAD, enc_head, enc_body), 'eml')
        self.assertEqual((encrypted['gaps']['encrypted_part'], encrypted['units'][1]['text'], encrypted['attachments']), (1, '', []))
        smime = documents.read(builder.mime_message(HEAD, [('Content-Type', 'application/pkcs7-mime; smime-type=enveloped-data'),
                                                           ('Content-Transfer-Encoding', 'base64')], 'AAAA'), 'eml')
        self.assertEqual((smime['gaps']['smime_part'], smime['attachments']), (1, []))
        inline = documents.read(plain('-----BEGIN PGP MESSAGE-----\nhQEMA\n-----END PGP MESSAGE-----\n'), 'eml')
        self.assertEqual(inline['units'][1]['not_extracted'], {'pgp_encrypted_text': 1})
        report = render_report(analyze(dict(assessment('eml'), source_sha256=doc['sha256'], claims=[]), _write(self, 'signed.eml',
                               builder.mime_message(HEAD, signed_head, signed_body))), gaps=source_gaps(_path(self, 'signed.eml')))
        self.assertIn('the signature was **not verified** by IAF', report)


def _path(test, name):
    return Path(test._folder) / name


def _write(test, name, data):
    if not getattr(test, '_folder', None):
        test._folder = tempfile.mkdtemp()
        test.addCleanup(shutil.rmtree, test._folder, True)
    path = Path(test._folder) / name
    path.write_bytes(data)
    return path


class MsgTests(unittest.TestCase):
    def test_fixture(self):
        doc = documents.read(MSG, 'msg')
        self.assertEqual(doc['email'], {'from': 'Renée Martin <renee.martin@shop.example.invalid>', 'to': 'Integration team',
                                        'cc': 'warehouse@example.invalid', 'date': '2026-11-02T08:30:00Z',
                                        'subject': 'Order integration — design summary'})
        self.assertEqual(doc['units'][1]['raw'], 'Orders flow from the web shop to the ERP over HTTPS. The acknowledgement is synchronous.')
        self.assertEqual(doc['gaps'], {'bcc_removed_at_intake': 1, 'recipient_details': 1})   # review F-01
        self.assertEqual([(a['name'], a['status'], a['type'], len(a['document']['units'])) for a in doc['attachments']],
                         [('interfaces.md', 'READ', 'md', 2)])
        self.assertNotIn('archive@example.invalid', json.dumps(documents.preview(doc)) + documents.plain_text(doc))

    def test_html_rtf_and_string8_bodies(self):
        html = builder.msg_bytes({0x0037: 'HTML'}, extra={'__substg1.0_10130102': b'<html><body><p>HTML body over SFTP</p>'
                                                                                  b'<img src="cid:pic1"></body></html>'},
                                 attachments=[{0x3707: 'pic.png', 0x370E: 'image/png', 0x3712: 'pic1', 0x3701: builder.PNG}])
        doc = documents.read(html, 'msg')
        self.assertEqual(doc['units'][1]['raw'], 'HTML body over SFTP')
        self.assertEqual((doc['visual_candidates'][0]['location'], doc['attachments']), ({'part': 2}, []))
        rtf = ('{\\rtf1\\ansi\\ansicpg1252{\\fonttbl{\\f0 Arial;}}\\pard Orders are sent nightly by SFTP.\\par '
               'Caf\\\'e9{\\pict\\pngblip 00}\\par}').encode('ascii')
        doc = documents.read(builder.msg_bytes({0x0037: 'RTF'}, extra={'__substg1.0_10090102': builder.lzfu_literal(rtf)}), 'msg')
        self.assertEqual(doc['units'][1]['raw'], 'Orders are sent nightly by SFTP. Café')
        self.assertEqual((doc['gaps']['rtf_formatting'], doc['gaps']['picture']), (1, 1))
        broken = builder.lzfu_literal(rtf)
        broken = broken[:-1] + bytes([broken[-1] ^ 1])        # CRC no longer matches: never guessed
        doc = documents.read(builder.msg_bytes({0x0037: 'RTF'}, extra={'__substg1.0_10090102': broken}), 'msg')
        self.assertEqual((doc['units'][1]['text'], doc['gaps']['rtf_not_read']), ('', 1))
        string8 = builder.msg_bytes({}, extra={'__substg1.0_0037001E': 'Commande re\xe7ue'.encode('cp1252'),
                                               '__substg1.0_1000001E': 'Re\xe7u'.encode('cp1252')},
                                    fixed=[(0x3FFD0003, struct.pack('<I', 1252))])
        doc = documents.read(string8, 'msg')
        self.assertEqual((doc['email']['subject'], doc['units'][1]['raw'], doc['encoding']), ('Commande reçue', 'Reçu', 'cp1252'))

    def test_embedded_message_and_unread_attachments(self):
        embedded = {'__substg1.0_0037001F': 'Inner subject'.encode('utf-16-le'),
                    '__substg1.0_1000001F': 'Inner body over HTTPS.'.encode('utf-16-le'),
                    '__properties_version1.0': b'\0' * 24}
        data = builder.msg_bytes({0x0037: 'Outer', 0x1000: 'Outer body.'},
                                 [{0x3707: 'inner.msg', 'method': 5, 0x3701: embedded},
                                  {0x3707: 'linked.docx', 'method': 2},
                                  {0x3707: 'object.bin', 'method': 6, 0x3701: {'Contents': b'x'}}])
        doc = documents.read(data, 'msg')
        first = doc['attachments'][0]
        self.assertEqual((first['status'], first['type'], first['document']['email']['subject']), ('READ', 'msg', 'Inner subject'))
        self.assertEqual([(a['status'], a.get('reason')) for a in doc['attachments'][1:]],
                         [('NOT_READ', 'BY_REFERENCE'), ('NOT_READ', 'OLE_OBJECT')])
        self.assertIn(({'attachment': 1, 'part': 2}, 'inner body over https.'), documents.index_units(doc))

    def test_malformed_compound_files_are_refused(self):
        good = bytearray(MSG)
        self.assertEqual(code(documents.read, b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' + b'\0' * 100, 'msg'), 'DOCUMENT_TYPE')
        bad_order = bytearray(good)
        bad_order[0x1C:0x1E] = b'\x00\x00'
        self.assertEqual(code(documents.read, bytes(bad_order), 'msg'), 'DOCUMENT_TYPE')
        bad_version = bytearray(good)
        struct.pack_into('<H', bad_version, 0x1E, 10)
        self.assertEqual(code(documents.read, bytes(bad_version), 'msg'), 'DOCUMENT_TYPE')
        # The directory chain loops on itself.
        looping = bytearray(good)
        first_dir = struct.unpack_from('<I', looping, 0x30)[0]
        fat_sector = struct.unpack_from('<I', looping, 0x4C)[0]
        struct.pack_into('<I', looping, 512 + fat_sector * 512 + first_dir * 4, first_dir)
        self.assertEqual(code(documents.read, bytes(looping), 'msg'), 'DOCUMENT_TYPE')
        # A FAT sector outside the file.
        outside = bytearray(good)
        struct.pack_into('<I', outside, 0x4C, 10 ** 6)
        self.assertEqual(code(documents.read, bytes(outside), 'msg'), 'DOCUMENT_TYPE')
        # A stream larger than its chain.
        cf = cfb.CompoundFile(bytes(good))
        entry = cf.root.children['__SUBSTG1.0_1000001F']
        oversized = bytearray(good)
        dir_offset = 512 + first_dir * 512 + entry.index * 128
        struct.pack_into('<I', oversized, dir_offset + 0x78, 4000)
        self.assertEqual(code(documents.read, bytes(oversized), 'msg'), 'DOCUMENT_TYPE')
        # Limits: directory entries, stream size.
        saved = cfb.MAX_ENTRIES
        try:
            cfb.MAX_ENTRIES = 4
            self.assertEqual(code(documents.read, bytes(good), 'msg'), 'DOCUMENT_LIMIT')
        finally:
            cfb.MAX_ENTRIES = saved
        saved = cfb.MAX_STREAM_BYTES
        try:
            cfb.MAX_STREAM_BYTES = 100
            self.assertEqual(code(documents.read, bytes(good), 'msg'), 'DOCUMENT_LIMIT')
        finally:
            cfb.MAX_STREAM_BYTES = saved
        # Truncated file.
        self.assertEqual(code(documents.read, bytes(good[:1024]), 'msg'), 'DOCUMENT_TYPE')

    def test_cfb_reader_reads_big_and_mini_streams(self):
        data = builder.cfb_bytes({'big': b'b' * 10000, 'small': b'abc', 'store': {'inner': b'i' * 5000, 'x': b''}})
        cf = cfb.CompoundFile(data)
        self.assertEqual(sorted(cf.root.children), ['BIG', 'SMALL', 'STORE'])
        self.assertEqual(cf.read(cf.root.children['BIG']), b'b' * 10000)
        self.assertEqual(cf.read(cf.root.children['SMALL']), b'abc')
        self.assertEqual(cf.read(cf.root.children['STORE'].children['INNER']), b'i' * 5000)
        self.assertEqual(cf.read(cf.root.children['STORE'].children['X']), b'')

    def test_lzfu_reference_sample(self):
        # MS-OXRTFCP 3.1.1 compressed sample (back-references in the dictionary).
        sample = bytes.fromhex('2d0000002b0000004c5a4675f1c5c7a703000a007263706731323542320af32068656c090020627705b06c647d0a800fa0')
        self.assertEqual(cfb.decompress_rtf(sample), b'{\\rtf1\\ansi\\ansicpg1252\\pard hello world}\r\n')
        self.assertIsNone(cfb.decompress_rtf(sample[:-1] + b'\x00'))
        self.assertIsNone(cfb.rtf_text(b'not rtf'))


class EvidenceTests(unittest.TestCase):
    def test_fixture_assessments_cite_parts_and_attachment_units(self):
        for kind in ('eml', 'msg'):
            result = analyze(assessment(kind), FX / ('spec.' + kind))
            self.assertEqual([c['evidence'][0]['status'] for c in result['claims']], [r[2] for r in builder.CLAIMS['spec.' + kind]])
            self.assertEqual((result['source']['type'], result['source']['unit_kind']), (kind, 'part'))
            self.assertEqual(result['status'], 'REVIEW_REQUIRED')
        report = render_report(analyze(assessment('eml'), FX / 'spec.eml'), gaps=source_gaps(FX / 'spec.eml'))
        self.assertIn('| eml-attachment | orders.retries | attachment 2, page 3 | retried three times, then parked | QUOTE_PRESENT |', report)
        self.assertIn('Bcc is never read', report)
        self.assertIn('The Bcc was removed at intake', report)
        with language('fr'):
            french = render_report(analyze(assessment('eml'), FX / 'spec.eml'), gaps=source_gaps(FX / 'spec.eml'))
        self.assertIn('pièce jointe 2, page 3', french)
        self.assertIn('partie 2', french)

    def test_attachment_locations(self):
        data = assessment('eml')
        claim = data['claims'][0]
        cases = [({'attachment': 2, 'page': 3}, 'parked for an operator', 'QUOTE_PRESENT'),
                 ({'attachment': 2, 'page': 9}, 'parked', 'INVALID_PAGE'),
                 ({'attachment': 2, 'sheet': 1}, 'parked', 'INVALID_PAGE'),
                 ({'attachment': 1, 'sheet': 1, 'cell': 'B2'}, 'HTTPS', 'QUOTE_PRESENT'),
                 ({'attachment': 1, 'sheet': 1, 'row': 2}, 'IF-01 | HTTPS', 'QUOTE_PRESENT'),
                 ({'attachment': 7, 'page': 1}, 'parked', 'INVALID_ATTACHMENT'),
                 ({'attachment': [2, 1], 'page': 1}, 'parked', 'INVALID_ATTACHMENT'),
                 ({'part': 3}, 'abc', 'INVALID_PART')]
        data['claims'] = [dict(claim, id='c%d' % i, evidence=[{**loc, 'kind': 'text', 'quote': q}]) for i, (loc, q, _s) in enumerate(cases)]
        data['claims'].append(dict(claim, id='v', evidence=[{'attachment': 2, 'kind': 'visual'}]))
        result = analyze(data, FX / 'spec.eml')
        self.assertEqual([c['evidence'][0]['status'] for c in result['claims']], [c[2] for c in cases] + ['VISUAL_REVIEW_REQUIRED'])
        # A source that is not an email has no attachment.
        md = assessment('md')
        md['claims'] = [dict(md['claims'][0], evidence=[{'attachment': 1, 'section': 1, 'kind': 'text', 'quote': 'Orders'}])]
        self.assertEqual(analyze(md, FX / 'spec.md')['claims'][0]['evidence'][0]['status'], 'INVALID_ATTACHMENT')

    def test_attachment_evidence_shape(self):
        data = assessment('eml')
        claim = data['claims'][0]
        for evidence in ({'attachment': 2, 'kind': 'text', 'quote': 'abc'},
                         {'attachment': 0, 'page': 1, 'kind': 'text', 'quote': 'abc'},
                         {'attachment': [2], 'page': 1, 'kind': 'text', 'quote': 'abc'},
                         {'attachment': [1, 2, 3], 'page': 1, 'kind': 'text', 'quote': 'abc'},
                         {'attachment': True, 'page': 1, 'kind': 'text', 'quote': 'abc'},
                         {'attachment': 2, 'page': 1, 'section': 1, 'kind': 'text', 'quote': 'abc'},
                         {'attachment': 2, 'page': 1, 'row': 1, 'kind': 'text', 'quote': 'abc'},
                         {'attachment': 2, 'kind': 'visual', 'quote': 'abc'},
                         {'part': 1, 'row': 1, 'kind': 'text', 'quote': 'abc'}):
            bad = deepcopy(data)
            bad['claims'] = [dict(claim, evidence=[evidence])]
            self.assertEqual(code(validate_assessment, bad), 'ASSESSMENT_SCHEMA', evidence)
        good = deepcopy(data)
        good['claims'] = [dict(claim, evidence=[{'attachment': [1, 2], 'sheet': 1, 'cell': 'B2', 'kind': 'text', 'quote': 'abc'}]),
                          dict(claim, id='b', evidence=[{'attachment': 1, 'kind': 'visual'}])]
        validate_assessment(good)


class EntryTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)

    def test_review_preview_case_replay_and_bundle(self):
        workbench = ReviewWorkbench(self.root)
        for kind, data in (('eml', EML), ('msg', MSG)):
            answer = preview({'name': 'spec.' + kind, 'content_base64': b64(data)}, demonstration=True)
            self.assertEqual((answer['type'], answer['unit_kind'], len(answer['units'])), (kind, 'part', 2))
            self.assertEqual(answer['email']['subject'], 'Order integration — design summary')
            self.assertNotIn('bcc', answer['email'])
            self.assertTrue(all(a['status'] == 'READ' and a['preview']['units'] for a in answer['attachments']))
            meta = workbench.create({'source': {'name': 'mail.' + kind, 'content_base64': b64(data)}, 'assessment': assessment(kind)})
            folder = workbench._case(meta['id'])
            self.assertTrue((folder / 'inputs' / ('source.' + kind)).is_file())
            self.assertEqual(replay_review(folder)['state'], 'IDENTICAL')
            report = (folder / 'evidence' / 'REVIEW.md').read_text(encoding='utf-8')
            self.assertIn('Source ' + kind.upper() + ' SHA-256', report)
            restored = import_bundle({'content_base64': b64(workbench.export(meta['id'], include_source=True))})
            # Review F-01: the source is kept (and exported) without its Bcc.
            self.assertEqual(base64.b64decode(restored['source']['content_base64']), email_documents.without_bcc(data)[0])
        eml_preview = preview({'name': 'spec.eml', 'content_base64': b64(EML)})
        self.assertEqual(eml_preview['attachments'][1]['preview']['units'][2]['number'], 3)
        self.assertEqual(code(preview, {'name': 'mail.txt', 'content_base64': b64(EML)}), 'REVIEW_SOURCE')
        self.assertEqual(code(preview, {'name': 'mail.msg', 'content_base64': b64(EML)}), 'REVIEW_SOURCE')

    def test_design_entry_extracts_headers_body_and_attachments(self):
        answer = extract_document({'name': 'mail.eml', 'content_base64': b64(EML)})
        self.assertEqual((answer['type'], answer['unit_kind'], answer['assurance']), ('eml', 'part', 'extracted-text-not-approved-facts'))
        self.assertIn('Subject: Order integration — design summary', answer['text'])
        self.assertIn('[attachment 2, page 3]', answer['text'])
        self.assertNotIn('archive@example.invalid', answer['text'])
        self.assertEqual(answer['not_read'][0]['location'], {'part': 2})
        msg = extract_document({'name': 'mail.msg', 'content_base64': b64(MSG)})
        self.assertIn('[attachment 1, section 2 — Error handling]', msg['text'])
        self.assertEqual(code(extract_document, {'name': 'mail.eml', 'content_base64': b64(b'plain text')}), 'DOCUMENT_FORMAT')

    def test_document_index_and_llm_extract_cite_attachment_units(self):
        path = self.root / 'mail.eml'
        path.write_bytes(EML)
        index = index_document(path)
        self.assertEqual((index['type'], index['unit_kind']), ('eml', 'part'))
        self.assertEqual([u['location'] for u in index['units']],
                         [{'part': 1}, {'part': 2}, {'attachment': 1, 'sheet': 1}] + [{'attachment': 2, 'page': n} for n in (1, 2, 3)])
        request = prepare('extract', document=index, classification='synthetic', redact_patterns=[r'[\w.]+@[\w.-]+\.invalid'])
        self.assertNotIn('renee.martin@shop.example.invalid', json.dumps(request))   # redaction applies to header text
        self.assertEqual(request['document']['units'][5]['location'], {'attachment': 2, 'page': 3})
        response = {'schema': 'architecture-llm-extract-response/0.1', 'request_sha256': digest(request), 'reconciliations': [],
                    'claims': [{'id': 'x', 'subject': 'orders', 'attribute': 'transport',
                                'scope': {'phase': 'TO_BE', 'flow': 'orders', 'boundary': 'erp-inbound'}, 'value': 'three',
                                'unit': 6, 'quote': 'retried three times', 'confidence': 'high'}]}
        proposals = validate_response(request, response)
        evidence = proposals['accepted_claims'][0]['evidence'][0]
        self.assertEqual(evidence, {'attachment': 2, 'page': 3, 'kind': 'text', 'quote': 'retried three times'})
        data = assessment('eml')
        data['claims'] = [dict(data['claims'][0], evidence=[evidence])]
        self.assertEqual(analyze(data, path)['claims'][0]['evidence'][0]['status'], 'QUOTE_PRESENT')

    def test_link_import_of_an_eml(self):
        from iaf import source_links
        calls = []

        def send(url, headers, timeout):
            calls.append(url)
            return 200, {'content-type': 'message/rfc822'}, EML
        answer = source_links.fetch({'url': 'https://docs.example.invalid/mail/spec.eml', 'classification': 'synthetic',
                                     'consent': {'host': 'docs.example.invalid', 'classification': 'synthetic', 'confirmed': True}},
                                    root=self.root, send=send, environ={})
        self.assertEqual((answer['source']['name'], answer['download']['detected_type']), ('spec.eml', 'eml'))
        self.assertEqual(base64.b64decode(answer['source']['content_base64']), email_documents.without_bcc(EML)[0])   # F-01

        def wrong(url, headers, timeout):
            return 200, {'content-type': 'text/html'}, EML
        self.assertEqual(code(source_links.fetch, {'url': 'https://docs.example.invalid/mail/spec.eml', 'classification': 'synthetic',
                                                   'consent': {'host': 'docs.example.invalid', 'classification': 'synthetic',
                                                               'confirmed': True}},
                              root=self.root, send=wrong, environ={}), 'LINK_TYPE')


if __name__ == '__main__':
    unittest.main()
