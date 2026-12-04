"""v1.32.x, review findings F-02, F-03 and F-04 (pre-fill provenance and the classification of model calls).

F-03: a saved location is matched exactly against the document index (no fallback to the first number).
F-02: a pre-fill session is pinned to the dossier's own document and to a request this server builds for it;
      a pasted response is recorded as not verified; a server call must be in this server's store.
F-04: the Studio server takes the classification of a call from its own record of the prepared request (and the
      saved dossier's stored classification), never from the request body.

Synthetic data only; every model call goes through an injected transport (no network)."""
import base64
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from iaf import audit_log
from iaf.assist_call import call, prepared_record
from iaf.llm_assist import call_files, index_document, prepare, prepare_files
from iaf.model import FrameworkError, digest, read_json
from iaf.pilot import Pilot, demo_input
from iaf.prefill import _units, unit_for
from iaf.review_workbench import assist_prepare

ROOT = Path(__file__).resolve().parents[1]
FX = ROOT / 'iaf/fixtures/documents'
SPEC, EML = FX / 'spec.md', FX / 'spec.eml'
PDF = ROOT / 'iaf/fixtures/pdf/synthetic-design.pdf'
BODY = 'Orders flow from the web shop to the ERP over HTTPS.'
ENV = {'ANTHROPIC_API_KEY': 'server-secret-a', 'OPENAI_API_KEY': '', 'IAF_LLM_API_KEY': 'server-secret-p',
       'IAF_LLM_ENDPOINT': 'https://llm.internal.invalid/v1/chat/completions'}
sys.path.insert(0, str(ROOT / 'tools'))
import build_document_fixtures as builder  # noqa: E402

HEAD = [('From', 'Ana <ana@shop.example.invalid>'), ('To', 'erp@example.invalid'), ('Date', 'Tue, 3 Nov 2026 10:00:00 +0000'),
        ('Subject', 'Synthetic'), ('MIME-Version', '1.0')]


def with_attachments(body_text, attachments):
    parts = [builder.mime_part([('Content-Type', 'text/plain; charset="utf-8"')], body_text)]
    parts += [builder.attachment_part(media, name, data) for media, name, data in attachments]
    head, body = builder.multipart('mixed', 'b-test', parts)
    return builder.mime_message(HEAD, head, body)


def source(raw, name):
    return {'name': name, 'content_base64': base64.b64encode(raw).decode('ascii')}


def code(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except FrameworkError as exc:
        return exc.code
    raise AssertionError('no FrameworkError')


def response_for(sha, *rows):
    return {'schema': 'architecture-llm-prefill-response/0.1', 'request_sha256': sha, 'proposals': list(rows)}


def session(request, rows, *, response_sha=None, call_id=None, name='spec.md', document_sha=None, request_sha=None):
    return {'schema': 'design-answer-provenance/0.1', 'operation': 'prefill', 'document_name': name,
            'document_sha256': document_sha or request['document']['source_sha256'],
            'request_sha256': request_sha or digest(request), 'response_sha256': response_sha or 'c' * 64,
            'call_id': call_id, 'classification': request['classification'], 'accepted': list(rows), 'rejected': []}


def accepted(qid, value, quote, location, status='QUOTE_PRESENT', override=None):
    return {'question_id': qid, 'value': value, 'proposed_value': value, 'decision': 'accepted', 'quote': quote,
            'location': location, 'quote_status': status, 'confidence': 'high', 'override': override}


class Transport:
    def __init__(self, rows=()):
        self.calls, self.rows = [], list(rows)

    def __call__(self, url, headers, payload, timeout):
        self.calls.append(url)
        content = payload['messages'][-1]['content']
        text = content if isinstance(content, str) else [c['text'] for c in content if c.get('type') == 'text'][-1]
        sha = re.search(r'"request_sha256": "([0-9a-f]{64})"', text).group(1)
        return {'content': [{'type': 'text', 'text': json.dumps(response_for(sha, *self.rows))}], 'stop_reason': 'end_turn'}


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.app = Pilot(self.root)
        env = mock.patch.dict(os.environ, ENV)
        env.start()
        self.addCleanup(env.stop)

    def data(self, raw, name, sessions, **values):
        data = demo_input()
        data['source_document'] = source(raw, name)
        data['values'].update(values)
        data['answer_provenance'] = sessions
        return data

    def create(self, raw, name, rows, **kwargs):
        request = prepare('prefill', document=index_document(self.write(raw, name)), classification='synthetic')
        values = {r['question_id']: r['value'] for r in rows}
        return self.app.create(self.data(raw, name, [session(request, rows, name=name, **kwargs)], **values))

    def write(self, raw, name):
        path = self.root / ('copy-' + name)
        path.write_bytes(raw)
        return path


class LocationTests(Base):
    """F-03: exact location matching."""
    def test_body_quote_never_validates_an_attachment_location(self):
        raw = EML.read_bytes()
        # The reproduction of the review: {"attachment": 2} is not an index location; it used to fall back to unit 2 (the body).
        self.assertEqual(code(self.create, raw, 'spec.eml', [accepted('source', 'web shop', BODY, {'attachment': 2})]),
                         'PROVENANCE_LOCATION_UNKNOWN')
        # A real attachment location: the body quotation is not there.
        self.assertEqual(code(self.create, raw, 'spec.eml', [accepted('source', 'web shop', BODY, {'attachment': 2, 'page': 1})]),
                         'PREFILL_PROVENANCE')
        # The body location: verified.
        project = self.create(raw, 'spec.eml', [accepted('source', 'web shop', BODY, {'part': 2})])
        self.assertEqual(project['answer_provenance']['sessions'][0]['quotations_rechecked'], 'AGAINST_DOSSIER_DOCUMENT')
        # An attachment quotation at its exact location.
        project = self.create(raw, 'spec.eml', [accepted('target', 'operator', 'then parked for an operator', {'attachment': 2, 'page': 3})])
        self.assertEqual(project['answer_provenance']['answers_from_accepted_proposals'], ['target'])

    def test_unknown_location_refused(self):
        eml, md = EML.read_bytes(), SPEC.read_bytes()
        cases = [(eml, 'spec.eml', {'attachment': 9, 'page': 1}), (eml, 'spec.eml', {'section': 2}),
                 (eml, 'spec.eml', {'part': 2, 'page': 1}), (eml, 'spec.eml', {'attachment': [2], 'page': 3}),
                 (md, 'spec.md', {'page': 1}), (md, 'spec.md', {'section': 99}), (md, 'spec.md', {'section': 1, 'part': 1}),
                 (md, 'spec.md', {'section': '1'}), (md, 'spec.md', {'attachment': 1})]
        for raw, name, location in cases:
            for status, override in (('QUOTE_PRESENT', None), ('QUOTE_NOT_FOUND', 'QUOTE_NOT_FOUND_ACCEPTED')):
                with self.subTest(location=location, status=status):
                    self.assertEqual(code(self.create, raw, name, [accepted('source', 'web shop', BODY, location, status, override)]),
                                     'PROVENANCE_LOCATION_UNKNOWN')

    def test_nested_attachment_path_accepted(self):
        middle = with_attachments('Middle body.', [('text/markdown', 'notes.md', b'# Notes\n\nThe ERP parks failed orders.\n')])
        raw = with_attachments('Outer body.', [('message/rfc822', 'middle.eml', middle)])
        units = _units(raw, 'outer.eml')
        location = next(json.loads(k) for k, n in units['by_location'].items() if 'parks failed orders' in units['text'][n])
        self.assertIsInstance(location['attachment'], list)
        project = self.create(raw, 'outer.eml', [accepted('target', 'ERP', 'The ERP parks failed orders.', location)])
        self.assertEqual(project['answer_provenance']['sessions'][0]['accepted'][0]['location'], location)
        self.assertEqual(code(self.create, raw, 'outer.eml', [accepted('target', 'ERP', 'The ERP parks failed orders.',
                                                                       {**location, 'attachment': location['attachment'][:1]})]),
                         'PROVENANCE_LOCATION_UNKNOWN')

    def test_non_email_documents_unchanged(self):
        project = self.create(SPEC.read_bytes(), 'spec.md', [accepted('source', 'web shop', BODY, {'section': 1})])
        self.assertEqual(project['answer_provenance']['sessions'][0]['request_check'], 'RECOMPUTED_BY_THIS_SERVER')
        units = _units(PDF.read_bytes(), 'design.pdf')
        self.assertEqual(units['kind'], 'page')
        self.assertEqual(unit_for(units, {'page': 1}), 1)
        self.assertIsNone(unit_for(units, {'slide': 1}))
        # A transcription read in an image keeps its image pin and the unit kind of the image.
        self.assertEqual(unit_for(units, {'image': 'img-001', 'image_sha256': 'a' * 64, 'page': 2}, 'LLM_TRANSCRIBED_REVIEW_REQUIRED'), 2)
        self.assertIsNone(unit_for(units, {'image': 'img-001', 'page': 2}, 'LLM_TRANSCRIBED_REVIEW_REQUIRED'))

    def test_validate_cites_exactly_the_index_shapes(self):
        from iaf.llm_assist import validate_response
        for path in (EML, SPEC, PDF):
            request = prepare('prefill', document=index_document(path), classification='synthetic')
            units = _units(path.read_bytes(), path.name)
            rows = [{'question_id': 'objective', 'value': 'x', 'units': [n], 'quote': units['index']['units'][i]['text'][:20] or 'zzz',
                     'confidence': 'low'} for i, n in enumerate(units['text']) if i == 0]
            proposals = validate_response(request, response_for(digest(request), *rows))
            for p in proposals['proposals']:
                location = {k: v for k, v in p['evidence'].items() if k not in ('kind', 'quote', 'transcription')}
                with self.subTest(path=path.name):
                    self.assertEqual(unit_for(units, location, p['quote_status']), p['units'][0])


class DocumentAndRequestTests(Base):
    """F-02: the session is pinned to the dossier document and to a request this server builds."""
    good = staticmethod(lambda: [accepted('source', 'web shop', BODY, {'section': 1})])

    def test_other_or_missing_document_refused(self):
        md = SPEC.read_bytes()
        request = prepare('prefill', document=index_document(PDF), classification='synthetic')
        forged = session(request, self.good(), name='design.pdf')
        self.assertEqual(code(self.app.create, self.data(md, 'spec.md', [forged], source='web shop')), 'PROVENANCE_DOCUMENT_MISMATCH')
        arbitrary = session(request, [accepted('source', 'web shop', 'A fictitious quotation.', {'section': 9})],
                            document_sha='a' * 64, request_sha='b' * 64)
        self.assertEqual(code(self.app.create, self.data(md, 'spec.md', [arbitrary], source='web shop')), 'PROVENANCE_DOCUMENT_MISMATCH')
        data = self.data(md, 'spec.md', [arbitrary], source='web shop')
        data['source_document'] = None
        self.assertEqual(code(self.app.create, data), 'PROVENANCE_DOCUMENT_MISMATCH')

    def test_forged_request_refused_and_pasted_response_labelled(self):
        md = SPEC.read_bytes()
        self.assertEqual(code(self.create, md, 'spec.md', self.good(), request_sha='b' * 64), 'PROVENANCE_REQUEST_MISMATCH')
        project = self.create(md, 'spec.md', self.good())
        record = project['answer_provenance']
        row = record['sessions'][0]
        self.assertEqual(row['response_assurance'], 'pasted-response-not-verified')
        self.assertEqual(row['request_check'], 'RECOMPUTED_BY_THIS_SERVER')
        self.assertEqual(record['human_decision'], 'DECLARED_ACCEPTED_ONE_BY_ONE_BY_THE_USER_IN_THIS_TOOL')
        self.assertEqual(record['human_decision_assurance'], 'declared-by-the-user-in-this-tool-not-authenticated')
        self.assertEqual(record['assurance'], 'declared-not-authenticated')
        self.assertNotIn('verified', json.dumps({k: v for k, v in row.items() if k != 'response_assurance'}).replace('not-verified', ''))
        import io
        import zipfile
        with zipfile.ZipFile(io.BytesIO(self.app.export(project['id']))) as archive:
            report = archive.read('DESIGN.md').decode('utf-8')
        self.assertIn('none (response pasted by the architect, not verified)', report)
        self.assertIn('declared accepted one by one by the user in this tool (declared, not authenticated)', report)

    def test_client_cannot_add_server_verification_fields(self):
        md = SPEC.read_bytes()
        request = prepare('prefill', document=index_document(SPEC), classification='synthetic')
        claimed = {**session(request, self.good()), 'response_assurance': 'server-call-record-matched'}
        self.assertEqual(code(self.app.create, self.data(md, 'spec.md', [claimed], source='web shop')), 'PREFILL_PROVENANCE')

    def test_request_prepared_by_this_server_with_redaction(self):
        md = SPEC.read_bytes()
        answer = assist_prepare({'op': 'prefill', 'source': source(md, 'spec.md'), 'classification': 'synthetic',
                                 'redact': ['erp']}, root=self.root)
        row = self.app.create(self.data(md, 'spec.md', [session(answer['request'], self.good())], source='web shop'))
        self.assertEqual(row['answer_provenance']['sessions'][0]['request_check'], 'PREPARED_BY_THIS_SERVER_FOR_THIS_DOCUMENT')

    def test_server_call_must_match_its_record(self):
        md = SPEC.read_bytes()
        answer = assist_prepare({'op': 'prefill', 'source': source(md, 'spec.md'), 'classification': 'synthetic'}, root=self.root)
        rows = [{'question_id': 'source', 'value': 'web shop', 'units': [1], 'quote': BODY, 'confidence': 'high'}]
        result = call({'request': answer['request'], 'provider': 'anthropic', 'model': 'm', 'allow_external': True},
                      root=self.root, send=Transport(rows))
        good = session(answer['request'], self.good(), response_sha=result['call_provenance']['response_sha256'],
                       call_id=result['call_id'])
        self.assertEqual(code(self.app.create, self.data(md, 'spec.md', [{**good, 'response_sha256': 'd' * 64}], source='web shop')),
                         'PREFILL_PROVENANCE')
        self.assertEqual(code(self.app.create, self.data(md, 'spec.md', [{**good, 'call_id': 'call-' + '1' * 24}], source='web shop')),
                         'REVIEW_LLM_CALL')
        project = self.app.create(self.data(md, 'spec.md', [good], source='web shop'))
        row = project['answer_provenance']['sessions'][0]
        self.assertEqual(row['response_assurance'], 'server-call-record-matched')
        self.assertEqual(row['call_provenance']['call_id'], result['call_id'])


class ClassificationTests(Base):
    """F-04: the classification of a server call comes from this server's records, not from the request body."""
    def prepared(self, classification='synthetic', **extra):
        return assist_prepare({'op': 'prefill', 'source': source(SPEC.read_bytes(), 'spec.md'), 'classification': classification,
                               **extra}, root=self.root)

    def test_request_not_prepared_by_this_server_is_refused(self):
        send = Transport()
        request = prepare('prefill', document=index_document(SPEC), classification='synthetic')
        self.assertEqual(code(call, {'request': request, 'provider': 'anthropic', 'model': 'm', 'allow_external': True},
                              root=self.root, send=send), 'ASSIST_NOT_PREPARED')
        self.assertEqual(send.calls, [])

    def test_relabelled_classification_is_refused(self):
        send = Transport()
        internal = self.prepared('internal')['request']
        for label in ('synthetic', 'restricted'):
            with self.subTest(label=label):
                self.assertEqual(code(call, {'request': {**internal, 'classification': label}, 'provider': 'anthropic',
                                             'model': 'm', 'allow_external': True}, root=self.root, send=send),
                                 'CLASSIFICATION_MISMATCH')
        self.assertEqual(code(call, {'request': {**internal, 'classification': 'synthetic'}, 'provider': 'private',
                                     'model': 'm', 'allow_private': True}, root=self.root, send=send), 'CLASSIFICATION_MISMATCH')
        self.assertEqual(send.calls, [])
        record = prepared_record(self.root, digest(internal))
        self.assertEqual((record['classification'], record['classification_basis']), ('internal', 'DECLARED_BY_THE_USER_AT_PREPARATION'))
        self.assertNotIn('text', json.dumps(record))
        events = [e for e in audit_log.read(self.root) if e['event'] == 'review.assist_prepare']
        self.assertEqual(events[-1]['details']['classification'], 'internal')

    def test_saved_dossier_classification_is_the_stored_one(self):
        data = demo_input()
        data['classification'] = 'internal'
        project = self.app.create(data)
        self.assertEqual(code(self.prepared, 'synthetic', project=project['id']), 'CLASSIFICATION_MISMATCH')
        answer = self.prepared('internal', project=project['id'])
        record = prepared_record(self.root, answer['request_sha256'])
        self.assertEqual((record['classification_basis'], record['project']), ('STORED_DOSSIER_CLASSIFICATION', project['id']))
        # A saved dossier's classification is never changed in place (downgrade included).
        changed = dict(project['input'], classification='synthetic', objective=project['input']['objective'] + ' (changed)')
        self.assertEqual(code(self.app.update, project['id'], changed, project['revision']), 'PROJECT_CLASSIFICATION')
        self.assertEqual(code(assist_prepare, {'op': 'prefill', 'source': source(SPEC.read_bytes(), 'spec.md'),
                                               'project': project['id']}), 'REVIEW_INPUT')

    def test_server_call_records_where_its_classification_comes_from(self):
        answer = self.prepared()
        result = call({'request': answer['request'], 'provider': 'anthropic', 'model': 'm', 'allow_external': True},
                      root=self.root, send=Transport())
        provenance = read_json(self.root / 'llm-calls' / result['call_id'] / 'CALL-PROVENANCE.json')
        self.assertEqual(provenance['classification_basis'], 'DECLARED_BY_THE_USER_AT_PREPARATION')
        self.assertEqual(provenance['prepared_request'], 'RECORDED_BY_THIS_SERVER')

    def test_cli_call_says_the_classification_is_declared(self):
        prepare_files('prefill', self.root / 'p', document=index_document(SPEC), classification='synthetic')
        result = call_files(self.root / 'p/REQUEST.json', self.root / 'c', 'anthropic', 'm', allow_external=True, send=Transport())
        self.assertEqual(result['classification_basis'], 'DECLARED_BY_THE_USER_NOT_DETECTED')
        self.assertIn('cannot detect confidential content', result['classification_note'])
        self.assertEqual(read_json(self.root / 'c/CALL-PROVENANCE.json')['classification_basis'], 'DECLARED_BY_THE_USER_NOT_DETECTED')


if __name__ == '__main__':
    unittest.main()


class ImageProvenanceTests(Base):
    """Integration follow-up: a transcription read in an image names an image of the dossier document."""
    DECK = ROOT / 'iaf/fixtures/realistic_deck/source.pptx'

    def image_row(self, sha):
        return accepted('source', 'web shop', 'web shop', {'image': 'img-001', 'image_sha256': sha, 'slide': 10},
                        status='LLM_TRANSCRIBED_REVIEW_REQUIRED', override='TRANSCRIPTION_CONFIRMED')

    def test_embedded_image_is_rechecked_and_an_unknown_one_is_labelled(self):
        from iaf.visual_units import collect
        sha = collect(self.DECK, 'embedded', soffice=False)['images'][0]['sha256']
        project = self.create(self.DECK.read_bytes(), 'source.pptx', [self.image_row(sha)])
        session = project['answer_provenance']['sessions'][0]
        self.assertEqual(session['image_checks'], [{'question_id': 'source', 'image_check': 'EMBEDDED_IMAGE_AT_THIS_LOCATION'}])
        self.assertEqual(session['quotations_rechecked'], 'AGAINST_DOSSIER_DOCUMENT')
        project = self.create(self.DECK.read_bytes(), 'source.pptx', [self.image_row('d' * 64)])
        session = project['answer_provenance']['sessions'][0]
        self.assertEqual(session['image_checks'][0]['image_check'], 'NOT_RECHECKED_NOT_AN_EMBEDDED_IMAGE')
        # An image that cannot be rechecked never lets the session claim a full recheck (review CR-02).
        self.assertEqual(session['quotations_rechecked'], 'AGAINST_DOSSIER_DOCUMENT_EXCEPT_IMAGE_TRANSCRIPTIONS_NOT_RECHECKED')

    def test_image_transcription_cites_a_unit_of_the_document_and_the_image_place(self):
        # Review CR-02: slide 999 does not exist; the embedded image of slide 10 cited at slide 1 is refused too.
        from iaf.visual_units import collect
        sha = collect(self.DECK, 'embedded', soffice=False)['images'][0]['sha256']
        for sha_value, slide in (('d' * 64, 999), (sha, 1)):
            row = accepted('source', 'web shop', 'web shop', {'image': 'img-001', 'image_sha256': sha_value, 'slide': slide},
                           status='LLM_TRANSCRIBED_REVIEW_REQUIRED', override='TRANSCRIPTION_CONFIRMED')
            with self.subTest(slide=slide), self.assertRaises(FrameworkError) as ctx:
                self.create(self.DECK.read_bytes(), 'source.pptx', [row])
            self.assertEqual(ctx.exception.code, 'PROVENANCE_LOCATION_UNKNOWN')


class EmailImageProvenanceTests(Base):
    """Review N-02: a picture attached to an email, or in its body, can carry a confirmed transcription when it is
    cited where the email holds it; any other place is refused."""

    def email_with_attached_picture(self):
        import base64
        from iaf.visual_units import collect
        picture = collect(ROOT / 'iaf/fixtures/documents/spec.eml', 'embedded', soffice=False)['images'][0]
        data = picture['data'] if isinstance(picture['data'], bytes) else base64.b64decode(picture['data'])
        encoded = base64.encodebytes(data).replace(b'\n', b'\r\n')
        return (b'From: Ana <ana@shop.example.invalid>\r\nTo: erp@example.invalid\r\nDate: Mon, 2 Nov 2026 08:30:00 +0000\r\n'
                b'Subject: Order flow\r\nMIME-Version: 1.0\r\nContent-Type: multipart/mixed; boundary="b1"\r\n\r\n'
                b'--b1\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nOrders flow from the web shop to the ERP.\r\n'
                b'--b1\r\nContent-Type: image/png\r\nContent-Disposition: attachment; filename="flow.png"\r\n'
                b'Content-Transfer-Encoding: base64\r\n\r\n' + encoded + b'--b1--\r\n')

    def row(self, sha, place):
        return accepted('source', 'web shop', 'web shop', {'image': 'img-001', 'image_sha256': sha, **place},
                        status='LLM_TRANSCRIBED_REVIEW_REQUIRED', override='TRANSCRIPTION_CONFIRMED')

    def test_attached_picture_is_accepted_at_its_place_and_refused_elsewhere(self):
        import tempfile as _tempfile
        from iaf.visual_units import collect
        raw = self.email_with_attached_picture()
        with _tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'mail.eml'
            path.write_bytes(raw)
            candidates = collect(path, 'embedded', soffice=False)['images']
        self.assertEqual([(c['location_kind'], c['locations']) for c in candidates], [('attachment', [1])])
        sha = candidates[0]['sha256']
        project = self.create(raw, 'mail.eml', [self.row(sha, {'attachment': 1})])
        session = project['answer_provenance']['sessions'][0]
        self.assertEqual(session['image_checks'], [{'question_id': 'source', 'image_check': 'EMBEDDED_IMAGE_AT_THIS_LOCATION'}])
        self.assertEqual(session['quotations_rechecked'], 'AGAINST_DOSSIER_DOCUMENT')
        for place, image in (({'attachment': 2}, sha), ({'part': 1}, sha), ({'attachment': 1}, 'e' * 64),
                             ({'attachment': [1, 1]}, sha), ({'attachment': True}, sha), ({'slide': 1}, sha)):
            with self.subTest(place=place, image=image[:4]), self.assertRaises(FrameworkError) as ctx:
                self.create(raw, 'mail.eml', [self.row(image, place)])
            # A malformed place (a boolean) is already refused by the shape check of the record.
            self.assertIn(ctx.exception.code, ('PROVENANCE_LOCATION_UNKNOWN', 'PREFILL_PROVENANCE'))

    def test_body_picture_of_the_fixture(self):
        from iaf.visual_units import collect
        eml = ROOT / 'iaf/fixtures/documents/spec.eml'
        sha = collect(eml, 'embedded', soffice=False)['images'][0]['sha256']
        project = self.create(eml.read_bytes(), 'spec.eml', [self.row(sha, {'part': 2})])
        self.assertEqual(project['answer_provenance']['sessions'][0]['image_checks'][0]['image_check'],
                         'EMBEDDED_IMAGE_AT_THIS_LOCATION')
