"""v1.29 (w6-vision): LLM reading of visuals in PPTX and DOCX. No network: transports are injected."""
import base64
import hashlib
import json
import os
import struct
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path
from unittest.mock import patch

from iaf import llm_assist, visual_units
from iaf.cli import main as cli_main
from iaf.llm_assist import (PROMPT_VERSION, VISUAL_PROMPT_VERSION, VISUAL_STATUS, call_files, import_files, index_document,
                            prepare, prepare_files, prompt, validate_response)
from iaf.llm_review import ADAPTERS
from iaf.model import FrameworkError, digest, read_json

ROOT = Path(__file__).resolve().parents[1]
DECK = ROOT / 'examples/realistic_deck/source.pptx'
HAS_SOFFICE = visual_units.find_soffice() is not None


def png(width=40, height=20, color=(0, 0, 0)):
    raw = b''.join(b'\x00' + bytes(color) * width for _ in range(height))

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


def fake_emf():
    return b'\x01\x00\x00\x00' + b'\x00' * 36 + b' EMF' + b'\x00' * 40


def _drawing(rid, descr, n, link=False):
    attr = 'r:link' if link else 'r:embed'
    return ('<w:r><w:drawing><wp:inline><wp:extent cx="914400" cy="457200"/><wp:docPr id="%d" name="Picture %d" descr="%s"/>'
            '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
            '<pic:nvPicPr><pic:cNvPr id="%d" name="p"/><pic:cNvPicPr/></pic:nvPicPr>'
            '<pic:blipFill><a:blip %s="%s"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            '<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="914400" cy="457200"/></a:xfrm><a:prstGeom prst="rect"/></pic:spPr>'
            '</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>') % (n, n, descr, n, attr, rid)


def build_docx(path):
    """Synthetic DOCX: section 1 text only; section 2 an embedded PNG (alt text), an EMF and an external picture link."""
    body = ('<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Context</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>Orders flow from ERP-X to EventHub.</w:t></w:r></w:p>'
            '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Target diagram</w:t></w:r></w:p>'
            '<w:p>' + _drawing('rId10', 'ALT: target diagram ClientName', 1) + '</w:p>'
            '<w:p><w:r><w:t>See the diagram above.</w:t></w:r></w:p>'
            '<w:p>' + _drawing('rId11', '', 2) + '</w:p>'
            '<w:p>' + _drawing('rId12', '', 3, link=True) + '</w:p>')
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
           'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
           'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
           'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
           'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><w:body>' + body + '</w:body></w:document>')
    types = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
             '<Default Extension="emf" ContentType="image/x-emf"/>'
             '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
    image = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/image'
    doc_rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId10" Type="%s" Target="media/image1.png"/>'
                '<Relationship Id="rId11" Type="%s" Target="media/image2.emf"/>'
                '<Relationship Id="rId12" Type="%s" Target="https://example.invalid/remote.png" TargetMode="External"/>'
                '</Relationships>') % (image, image, image)
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('[Content_Types].xml', types)
        z.writestr('_rels/.rels', rels)
        z.writestr('word/document.xml', doc)
        z.writestr('word/_rels/document.xml.rels', doc_rels)
        z.writestr('word/media/image1.png', png(200, 80, (200, 30, 30)))
        z.writestr('word/media/image2.emf', fake_emf())
    return path


def extract_answer(request, *, image=None, unit=None, transcription='TOPIC ORDERS V2', attribute='protocol', extra=None):
    images = request['visuals']['images']
    first = images[0]
    claim = {'id': 'v1', 'subject': 'orders', 'attribute': attribute,
             'scope': {'phase': 'TO_BE', 'flow': 'orders', 'boundary': 'erp-inbound'},
             'value': 'ORDERS V2', 'image': image or first['id'], 'unit': unit if unit is not None else first['locations'][0],
             'transcription': transcription, 'confidence': 'medium'}
    if extra:
        claim.update(extra)
    return {'schema': 'architecture-llm-extract-response/0.1', 'request_sha256': digest(request),
            'claims': [], 'reconciliations': [], 'visual_claims': [claim]}


class Base(unittest.TestCase):
    def reject(self, code, fn, *args, **kwargs):
        with self.assertRaises(FrameworkError) as ctx:
            fn(*args, **kwargs)
        self.assertEqual(ctx.exception.code, code, ctx.exception)
        return ctx.exception

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()


class CollectionTests(Base):
    def test_realistic_deck_embedded_pictures_with_location_alt_text_and_pin(self):
        collected = visual_units.collect(DECK, 'embedded')
        refs = visual_units.refs(collected)
        self.assertEqual([(r['id'], r['locations']) for r in refs],
                         [('img-001', [10]), ('img-002', [11]), ('img-003', [17]), ('img-004', [32])])
        with zipfile.ZipFile(DECK) as z:
            for ref in refs:
                self.assertEqual(ref['sha256'], hashlib.sha256(z.read(ref['part'])).hexdigest())
                self.assertEqual(ref['media_type'], 'image/png')
        self.assertEqual(refs[1]['alt_text'], ['ALT-TEXT: WMS-North polls GateOne every 5 minutes'])
        self.assertEqual(refs[0]['part'], 'ppt/media/image1.png')   # slide 10: text inside an image
        self.assertEqual(collected['not_sent'], [])
        self.assertEqual(collected['render'], {'status': 'NOT_REQUESTED'})
        self.assertTrue(all('data' not in r for r in refs))

    def test_none_mode_collects_nothing(self):
        self.assertEqual(visual_units.collect(DECK, 'none'),
                         {'mode': 'none', 'images': [], 'not_sent': [], 'render': {'status': 'NOT_REQUESTED'}})
        self.reject('VISUAL_MODE', visual_units.collect, DECK, 'ocr')

    def test_docx_embedded_png_located_by_section_and_unsendable_formats_reported(self):
        path = build_docx(self.dir / 'design.docx')
        collected = visual_units.collect(path, 'embedded')
        refs = visual_units.refs(collected)
        self.assertEqual(len(refs), 1)
        self.assertEqual((refs[0]['id'], refs[0]['location_kind'], refs[0]['locations']), ('img-001', 'section', [2]))
        self.assertEqual((refs[0]['width'], refs[0]['height']), (200, 80))
        self.assertEqual(refs[0]['alt_text'], ['ALT: target diagram ClientName'])
        reasons = sorted((r['reason'], r.get('media_type')) for r in collected['not_sent'])
        self.assertEqual(reasons, [('EXTERNAL_LINK_NOT_FETCHED', None), ('FORMAT_NOT_SENDABLE', 'image/x-emf')])
        # The section numbering is the one of the text index: section 2 exists there.
        self.assertIn(2, [u['number'] for u in index_document(path)['units']])

    def test_limits_refuse_rather_than_resample(self):
        with patch.object(visual_units, 'MAX_IMAGES', 2):
            collected = visual_units.collect(DECK, 'embedded')
        self.assertEqual(len(collected['images']), 2)
        self.assertEqual([r['reason'] for r in collected['not_sent']], ['IMAGE_LIMIT', 'IMAGE_LIMIT'])
        with patch.object(visual_units, 'MAX_TOTAL_BYTES', 240000):
            collected = visual_units.collect(DECK, 'embedded')
        self.assertLessEqual(sum(u['bytes'] for u in collected['images']), 240000)
        self.assertIn('TOTAL_LIMIT', [r['reason'] for r in collected['not_sent']])
        with patch.object(visual_units, 'MAX_IMAGE_BYTES', 130000):
            collected = visual_units.collect(DECK, 'embedded')
        self.assertEqual(sorted(r['reason'] for r in collected['not_sent']), ['IMAGE_TOO_LARGE', 'IMAGE_TOO_LARGE'])
        self.assertTrue(all(u['bytes'] <= 130000 for u in collected['images']))

    def test_missing_soffice_falls_back_to_embedded_pictures_and_says_so(self):
        with patch.dict(os.environ, {'IAF_SOFFICE': ''}):
            self.assertFalse(visual_units.capabilities()['render_available'])
            collected = visual_units.collect(DECK, 'rendered')
        self.assertEqual(collected['render'], {'status': 'SOFFICE_NOT_AVAILABLE'})
        self.assertEqual([u['origin'] for u in collected['images']], ['embedded_picture'] * 4)

    @unittest.skipUnless(HAS_SOFFICE, 'LibreOffice (soffice) not installed')
    def test_soffice_renders_slides_and_pages_with_visuals(self):
        collected = visual_units.collect(DECK, 'rendered')
        self.assertEqual(collected['render']['status'], 'RENDERED')
        rendered = {u['id']: u for u in collected['images'] if u['origin'] == 'rendered_slide'}
        self.assertIn('slide-010', rendered)       # text inside an image
        self.assertNotIn('slide-008', rendered)    # chart: its data cache is read deterministically (v1.29)
        self.assertIn('slide-006', rendered)       # grouped shapes
        self.assertNotIn('slide-003', rendered)    # text-only agenda
        for unit in rendered.values():
            self.assertEqual(unit['media_type'], 'image/png')
            self.assertEqual(unit['sha256'], hashlib.sha256(unit['data']).hexdigest())
            self.assertLessEqual(unit['bytes'], visual_units.MAX_IMAGE_BYTES)
        docx = visual_units.collect(build_docx(self.dir / 'design.docx'), 'rendered')
        self.assertEqual(docx['render']['status'], 'RENDERED')
        self.assertEqual([u['id'] for u in docx['images']], ['img-001', 'page-001'])
        self.assertEqual(docx['images'][1]['location_kind'], 'page')

    def test_render_copy_drops_external_relationships_and_keeps_one_slide(self):
        members = [('ppt/presentation.xml', b'<p:sldIdLst><p:sldId id="256" r:id="rId2"/><p:sldId id="257" r:id="rId3"/></p:sldIdLst>'),
                   ('ppt/slides/_rels/slide1.xml.rels', b'<Relationships><Relationship Id="rId9" Type="x" Target="https://x.invalid" TargetMode="External"/>'
                                                        b'<Relationship Id="rId1" Type="y" Target="../media/a.png"/></Relationships>')]
        copy = dict(visual_units._single_slide_copy(members, 2))
        self.assertEqual(copy['ppt/presentation.xml'], b'<p:sldIdLst><p:sldId id="257" r:id="rId3"/></p:sldIdLst>')
        self.assertNotIn(b'External', visual_units._EXTERNAL_REL.sub(b'', members[1][1]))
        self.assertIn(b'rId1', visual_units._EXTERNAL_REL.sub(b'', members[1][1]))

    def test_sniff_trusts_bytes_not_extensions(self):
        self.assertEqual(visual_units.sniff(png()), 'image/png')
        self.assertEqual(visual_units.sniff(b'\xff\xd8\xff\xe0' + b'\x00' * 20), 'image/jpeg')
        self.assertEqual(visual_units.sniff(b'GIF89a' + b'\x00' * 10), 'image/gif')
        self.assertEqual(visual_units.sniff(fake_emf()), 'image/x-emf')
        self.assertEqual(visual_units.sniff(b'<svg xmlns="http://www.w3.org/2000/svg"/>'), 'image/svg+xml')
        self.assertEqual(visual_units.sniff(b'\xd7\xcd\xc6\x9a' + b'\x00' * 20), 'image/x-wmf')


class RequestTests(Base):
    @classmethod
    def setUpClass(cls):
        cls.document = index_document(DECK)
        cls.collected = visual_units.collect(DECK, 'embedded')

    def test_default_none_is_the_v128_request_and_files(self):
        plain = prepare('extract', document=self.document, classification='synthetic')
        none = prepare('extract', document=self.document, classification='synthetic', visuals=visual_units.collect(DECK, 'none'))
        self.assertEqual(json.dumps(plain, sort_keys=True), json.dumps(none, sort_keys=True))
        self.assertNotIn('visuals', plain)
        self.assertEqual(plain['prompt_version'], PROMPT_VERSION)
        self.assertEqual(set(plain), {'schema', 'operation', 'prompt_version', 'classification', 'document', 'facets',
                                      'scope_fields', 'knowledge_manifest'})
        self.assertNotIn('visual_claims', prompt(plain))
        self.assertTrue(prompt(plain).startswith(llm_assist.SYSTEM['extract'] + '\n\n'))
        out = prepare_files('extract', self.dir / 'plain', document=self.document, classification='synthetic')
        self.assertNotIn('visuals', out)
        self.assertFalse((self.dir / 'plain' / 'VISUALS').exists())
        self.assertNotIn('visual_claims', read_json(self.dir / 'plain' / 'RESPONSE-TEMPLATE.json'))

    def test_visual_request_carries_pinned_refs_and_files(self):
        request = prepare('extract', document=self.document, classification='synthetic', visuals=self.collected)
        block = request['visuals']
        self.assertEqual(request['prompt_version'], VISUAL_PROMPT_VERSION)
        self.assertEqual((block['mode'], block['image_count'], block['redaction']), ('embedded', 4, 'NOT_APPLICABLE_TO_IMAGES'))
        self.assertEqual(block['total_bytes'], sum(u['bytes'] for u in self.collected['images']))
        self.assertTrue(all(set(i) >= {'id', 'locations', 'sha256', 'media_type'} and 'data' not in i for i in block['images']))
        text = prompt(request)
        self.assertIn('visual_claims', text)
        self.assertIn('img-001', text)
        self.assertIn(llm_assist.VISUAL_SYSTEM, text)
        out = prepare_files('extract', self.dir / 'visual', document=self.document, classification='synthetic', visuals=self.collected)
        self.assertEqual(out['visuals']['images'], 4)
        for ref in block['images']:
            data = (self.dir / 'visual' / 'VISUALS' / visual_units.file_name(ref)).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), ref['sha256'])
        self.assertIn('visual_claims', read_json(self.dir / 'visual' / 'RESPONSE-TEMPLATE.json'))

    def test_redaction_cannot_apply_to_images(self):
        docx = build_docx(self.dir / 'design.docx')
        document, collected = index_document(docx), visual_units.collect(docx, 'embedded')
        self.reject('ASSIST_VISUAL_REDACTION', prepare, 'extract', document=document, classification='internal',
                    redact_patterns=['ClientName'], visuals=collected)
        request = prepare('extract', document=document, classification='internal', redact_patterns=['ClientName'],
                          visuals=collected, allow_unredacted_visuals=True)
        self.assertTrue(request['visuals']['unredacted_images_acknowledged'])
        self.assertEqual(request['visuals']['images'][0]['alt_text'], ['ALT: target diagram [REDACTED]'])   # alt text is text
        synthetic = prepare('extract', document=document, classification='synthetic', redact_patterns=['ClientName'], visuals=collected)
        self.assertFalse(synthetic['visuals']['unredacted_images_acknowledged'])
        # Without redaction patterns nothing is hidden: the classification guards apply at call time.
        prepare('extract', document=document, classification='restricted', visuals=collected)

    def test_visuals_only_for_extract(self):
        self.reject('ASSIST_INPUT', prepare, 'challenge', assessment=read_json(ROOT / 'examples/realistic_deck/assessment.json'),
                    visuals=self.collected)
        self.reject('ASSIST_INPUT', prepare, 'extract', document=self.document, allow_unredacted_visuals=True)


class ResponseTests(Base):
    @classmethod
    def setUpClass(cls):
        cls.request = prepare('extract', document=index_document(DECK), classification='synthetic',
                              visuals=visual_units.collect(DECK, 'embedded'))

    def test_visual_claim_is_a_proposal_with_explicit_status(self):
        proposals = validate_response(self.request, extract_answer(self.request))
        self.assertEqual(proposals['accepted_claims'], [])
        claim, = proposals['visual_claims']
        self.assertEqual(claim['quote_status'], VISUAL_STATUS)
        self.assertEqual(claim['basis'], 'llm_proposal')
        self.assertTrue(claim['human_decision_required'])
        self.assertEqual(claim['value_check'], 'VALUE_IN_TRANSCRIPTION')
        self.assertEqual(claim['evidence'], [{'kind': 'visual_llm', 'image': 'img-001', 'slide': 10,
                                              'image_sha256': self.request['visuals']['images'][0]['sha256'],
                                              'transcription': 'TOPIC ORDERS V2'}])
        self.assertEqual(proposals['summary']['visual_to_confirm'], 1)
        self.assertIn(VISUAL_STATUS, llm_assist.render(proposals))

    def test_unknown_image_missing_transcription_and_wrong_location_fail_closed(self):
        self.reject('ASSIST_SCOPE', validate_response, self.request, extract_answer(self.request, image='img-099'))
        self.reject('ASSIST_SCOPE', validate_response, self.request, extract_answer(self.request, image='slide-010'))
        self.reject('ASSIST_SCOPE', validate_response, self.request, extract_answer(self.request, unit=3))
        self.reject('ASSIST_CONTRACT', validate_response, self.request, extract_answer(self.request, transcription=''))
        answer = extract_answer(self.request)
        del answer['visual_claims'][0]['transcription']
        self.reject('ASSIST_CONTRACT', validate_response, self.request, answer)
        answer = extract_answer(self.request)
        del answer['visual_claims']
        self.reject('ASSIST_CONTRACT', validate_response, self.request, answer)

    def test_unknown_facet_is_rejected_and_text_requests_refuse_visual_claims(self):
        proposals = validate_response(self.request, extract_answer(self.request, attribute='made_up_facet'))
        self.assertEqual(proposals['visual_claims'], [])
        self.assertEqual(proposals['rejected_claims'][0]['quote_status'], VISUAL_STATUS)
        llm_assist.render(proposals)
        plain = prepare('extract', document=index_document(DECK), classification='synthetic')
        answer = extract_answer(self.request)
        answer['request_sha256'] = digest(plain)
        self.reject('ASSIST_CONTRACT', validate_response, plain, answer)

    def test_import_keeps_visual_claims_out_of_the_claims_draft(self):
        out = prepare_files('extract', self.dir / 'req', document=index_document(DECK), classification='synthetic',
                            visuals=visual_units.collect(DECK, 'embedded'))
        request = read_json(self.dir / 'req' / 'REQUEST.json')
        (self.dir / 'answer.json').write_text(json.dumps(extract_answer(request)), encoding='utf-8', newline='\n')
        import_files(self.dir / 'req' / 'REQUEST.json', self.dir / 'answer.json', self.dir / 'imported')
        self.assertEqual(read_json(self.dir / 'imported' / 'claims-draft.json')['claims'], [])
        pending = read_json(self.dir / 'imported' / 'visual-claims-to-confirm.json')
        self.assertEqual((pending['status'], len(pending['claims'])), (VISUAL_STATUS, 1))
        self.assertEqual(out['request_sha256'], digest(request))


class AdapterTests(Base):
    IMAGES = [{'id': 'img-001', 'media_type': 'image/png', 'data': png(), 'label': 'Image img-001 (slide 10)', 'sha256': 'x'}]

    def test_text_only_requests_are_unchanged(self):
        self.assertEqual(ADAPTERS['openai'].build_request('m', 's', 't', 300),
                         {'model': 'm', 'instructions': 's', 'input': 't', 'store': False, 'max_output_tokens': 300})
        self.assertEqual(ADAPTERS['anthropic'].build_request('m', 's', 't', 300),
                         {'model': 'm', 'max_tokens': 300, 'system': 's', 'messages': [{'role': 'user', 'content': 't'}]})
        self.assertEqual(ADAPTERS['private'].build_request('m', 's', 't', 300),
                         {'model': 'm', 'messages': [{'role': 'system', 'content': 's'}, {'role': 'user', 'content': 't'}],
                          'temperature': 0, 'max_tokens': 300})

    def test_image_parts_for_the_three_providers(self):
        encoded = base64.b64encode(png()).decode('ascii')
        openai = ADAPTERS['openai'].build_request('m', 's', 't', 300, images=self.IMAGES)
        self.assertEqual(openai['input'], [{'role': 'user', 'content': [
            {'type': 'input_text', 'text': 'Image img-001 (slide 10)'},
            {'type': 'input_image', 'image_url': 'data:image/png;base64,' + encoded},
            {'type': 'input_text', 'text': 't'}]}])
        anthropic = ADAPTERS['anthropic'].build_request('m', 's', 't', 300, images=self.IMAGES)
        self.assertEqual(anthropic['messages'], [{'role': 'user', 'content': [
            {'type': 'text', 'text': 'Image img-001 (slide 10)'},
            {'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/png', 'data': encoded}},
            {'type': 'text', 'text': 't'}]}])
        private = ADAPTERS['private'].build_request('m', 's', 't', 300, images=self.IMAGES)
        self.assertEqual(private['messages'][1], {'role': 'user', 'content': [
            {'type': 'text', 'text': 'Image img-001 (slide 10)'},
            {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + encoded}},
            {'type': 'text', 'text': 't'}]})
        self.assertEqual(private['messages'][0], {'role': 'system', 'content': 's'})


def body_for(provider, text):
    if provider == 'openai':
        return {'status': 'completed', 'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': text}]}]}
    if provider == 'anthropic':
        return {'content': [{'type': 'text', 'text': text}], 'stop_reason': 'end_turn'}
    return {'choices': [{'message': {'content': text}, 'finish_reason': 'stop'}]}


class CallTests(Base):
    ENV = {'OPENAI_API_KEY': 'fake', 'ANTHROPIC_API_KEY': 'fake', 'IAF_LLM_ENDPOINT': 'https://llm.internal.invalid/v1/chat/completions'}

    def prepared(self, classification='synthetic', name='req'):
        prepare_files('extract', self.dir / name, document=index_document(DECK), classification=classification,
                      visuals=visual_units.collect(DECK, 'embedded'))
        return self.dir / name / 'REQUEST.json', read_json(self.dir / name / 'REQUEST.json')

    def test_each_provider_sends_the_pinned_images_and_records_them(self):
        path, request = self.prepared()
        answer = json.dumps(extract_answer(request))
        for provider in ('openai', 'anthropic', 'private'):
            sent = []

            def send(url, headers, payload, timeout):
                sent.append(payload)
                return body_for(provider, answer)
            with patch.dict(os.environ, self.ENV):
                call_files(path, self.dir / ('out-' + provider), provider, 'model-x', allow_external=provider != 'private',
                           allow_private=provider == 'private', send=send)
            payload = json.dumps(sent[0])
            for ref in request['visuals']['images']:
                data = (self.dir / 'req' / 'VISUALS' / visual_units.file_name(ref)).read_bytes()
                self.assertIn(base64.b64encode(data).decode('ascii'), payload)
            provenance = read_json(self.dir / ('out-' + provider) / 'CALL-PROVENANCE.json')
            self.assertEqual(provenance['images']['count'], 4)
            self.assertEqual(provenance['images']['sha256'], [r['sha256'] for r in request['visuals']['images']])
            self.assertEqual(provenance['images']['bytes'], request['visuals']['total_bytes'])
            self.assertEqual(provenance['prompt_version'], VISUAL_PROMPT_VERSION)
            self.assertTrue((self.dir / ('out-' + provider) / 'visual-claims-to-confirm.json').is_file())

    def test_consent_classification_and_pins_are_enforced_before_any_send(self):
        def no_network(*args):
            raise AssertionError('send must not be called')
        path, _ = self.prepared()
        with patch.dict(os.environ, self.ENV):
            self.reject('LLM_EXPLICIT_CONSENT', call_files, path, self.dir / 'o1', 'openai', 'm', send=no_network)
            self.reject('LLM_EXPLICIT_CONSENT', call_files, path, self.dir / 'o2', 'private', 'm', send=no_network)
        internal, _ = self.prepared('internal', 'internal')
        with patch.dict(os.environ, self.ENV):
            self.reject('LLM_CLASSIFICATION', call_files, internal, self.dir / 'o3', 'anthropic', 'm', allow_external=True,
                        send=no_network)
        image = self.dir / 'req' / 'VISUALS' / 'img-001.png'
        image.write_bytes(image.read_bytes() + b'\x00')
        with patch.dict(os.environ, self.ENV):
            self.reject('VISUAL_PIN', call_files, path, self.dir / 'o4', 'openai', 'm', allow_external=True, send=no_network)
        image.unlink()
        with patch.dict(os.environ, self.ENV):
            self.reject('VISUAL_MISSING', call_files, path, self.dir / 'o5', 'openai', 'm', allow_external=True, send=no_network)

    def test_remote_response_needs_the_verified_images(self):
        _, request = self.prepared()
        with patch.dict(os.environ, self.ENV):
            self.reject('VISUAL_MISSING', llm_assist.remote_response, request, 'openai', 'm', allow_external=True,
                        send=lambda *a: self.fail('no send'))


class WorkbenchTests(Base):
    def source(self):
        return {'name': 'source.pptx', 'content_base64': base64.b64encode((ROOT / 'iaf/fixtures/realistic_deck/source.pptx').read_bytes()).decode()}

    def test_studio_prepare_hands_over_the_images_and_their_count(self):
        from iaf.review_workbench import assist_prepare, check_studio_provenance
        answer = assist_prepare({'op': 'extract', 'source': self.source(), 'classification': 'synthetic', 'visuals': 'embedded'},
                                demonstration=True)
        visuals = answer['visuals']
        self.assertEqual((visuals['image_count'], len(visuals['images'])), (4, 4))
        self.assertEqual(visuals['total_bytes'], answer['request']['visuals']['total_bytes'])
        first = visuals['images'][0]
        self.assertEqual(hashlib.sha256(base64.b64decode(first['content_base64'])).hexdigest(), first['sha256'])
        plain = assist_prepare({'op': 'extract', 'source': self.source(), 'classification': 'synthetic'}, demonstration=True)
        self.assertNotIn('visuals', plain)
        self.assertNotIn('visuals', plain['request'])
        with self.assertRaises(FrameworkError) as ctx:
            assist_prepare({'op': 'extract', 'source': self.source(), 'classification': 'internal', 'visuals': 'embedded',
                            'redact': ['Northwind']})
        self.assertEqual(ctx.exception.code, 'ASSIST_VISUAL_REDACTION')
        with self.assertRaises(FrameworkError):
            assist_prepare({'op': 'challenge', 'visuals': 'embedded'})
        record = {'kind': 'claim', 'id': 'v1', 'operation': 'extract', 'request_sha256': 'a' * 64, 'image_sha256': 'b' * 64}
        self.assertEqual(check_studio_provenance({'repin_changes': [], 'llm_applied': [record]})['llm_applied'], [record])
        with self.assertRaises(FrameworkError):
            check_studio_provenance({'repin_changes': [], 'llm_applied': [{**record, 'image_sha256': 'nope'}]})


class CliTests(Base):
    def run_cli(self, *args):
        from io import StringIO
        from contextlib import redirect_stderr, redirect_stdout
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli_main(list(args))
        return code, out.getvalue() + err.getvalue()

    def test_visual_flags_are_refused_where_they_do_not_apply(self):
        code, out = self.run_cli('llm-assist-prepare', '--op', 'challenge', '--assessment', str(ROOT / 'examples/realistic_deck/assessment.json'),
                                 '--output', str(self.dir / 'c'), '--visuals', 'embedded')
        self.assertNotEqual(code, 0)
        self.assertIn('ASSIST_INPUT', out)
        code, out = self.run_cli('llm-assist-prepare', '--op', 'extract', '--source', str(DECK), '--output', str(self.dir / 'd'),
                                 '--allow-unredacted-visuals')
        self.assertIn('ASSIST_INPUT', out)
        code, out = self.run_cli('llm-assist-prepare', '--op', 'extract', '--source', str(DECK), '--output', str(self.dir / 'e'),
                                 '--visuals', 'embedded', '--classification', 'internal', '--redact', 'Northwind')
        self.assertIn('ASSIST_VISUAL_REDACTION', out)
        code, out = self.run_cli('llm-assist-prepare', '--op', 'extract', '--source', str(DECK), '--output', str(self.dir / 'f'),
                                 '--visuals', 'embedded', '--classification', 'synthetic')
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)['visuals']['images'], 4)


if __name__ == '__main__':
    unittest.main()
