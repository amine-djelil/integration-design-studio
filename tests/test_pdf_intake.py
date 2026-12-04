"""v1.30: PDF intake (stdlib reader iaf.pdf_text): pages as units for quotations, index, preview and visual reading.

Synthetic data only: the fixture is built by tools/build_pdf_fixture.py; small PDFs for edge cases are built here
with the same writer."""
import base64
import importlib.util
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from iaf import pdf_text
from iaf.architecture_assessment import analyze, render_report, source_gaps, validate_assessment
from iaf.llm_assist import index_document, prepare, validate_response
from iaf.model import FrameworkError, digest, read_json
from iaf.review_workbench import ReviewWorkbench, assist_prepare, import_bundle, preview, replay_review
from iaf.visual_units import collect, find_soffice

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'iaf/fixtures/pdf'
PDF = FIXTURE / 'synthetic-design.pdf'
spec = importlib.util.spec_from_file_location('build_pdf_fixture', ROOT / 'tools' / 'build_pdf_fixture.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)
Raw, ref, stream, pdf_bytes = builder.Raw, builder.ref, builder.stream, builder.pdf_bytes


def one_page(content, resources=None, extra=None, trailer_extra=None, page_extra=None):
    """A one-page PDF whose content stream is ``content`` (bytes)."""
    objects = {1: {'Type': 'Catalog', 'Pages': ref(2)}, 2: {'Type': 'Pages', 'Kids': [ref(3)], 'Count': 1},
               3: {'Type': 'Page', 'Parent': ref(2), 'MediaBox': [0, 0, 612, 792], 'Contents': ref(4),
                   'Resources': resources or {'Font': {'F1': ref(5)}}, **(page_extra or {})},
               4: stream({}, content),
               5: {'Type': 'Font', 'Subtype': 'Type1', 'BaseFont': 'Helvetica', 'Encoding': 'WinAnsiEncoding'}}
    objects.update(extra or {})
    return pdf_bytes(objects, trailer_extra=trailer_extra)


def code(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except FrameworkError as exc:
        return exc.code
    return None


class FixtureTests(unittest.TestCase):
    def test_fixture_is_reproduced_byte_for_byte_by_its_builder(self):
        for name, content in builder.outputs().items():
            self.assertEqual((FIXTURE / name).read_bytes(), content, name)
        self.assertTrue((FIXTURE / 'README.md').is_file())

    def test_pages_text_and_gaps_match_the_readme(self):
        parsed = pdf_text.read(PDF)
        pages = {p['number']: p for p in parsed['pages']}
        self.assertEqual(sorted(pages), [1, 2, 3, 4, 5])
        self.assertIn('orders flow from the web shop to the erp over https.', pages[1]['text'])
        self.assertIn('acknowledgement is synchronous and returned within 2 seconds.', pages[1]['text'])  # TJ word gap
        self.assertIn('partner files are sent by sftp (nightly batch).', pages[1]['text'])               # escaped parentheses
        self.assertEqual(pages[2]['text'], '')
        self.assertEqual((pages[2]['images'], pages[2]['vector_paths']), (1, 0))
        self.assertIn('if-02 erp warehouse sftp', pages[3]['text'])                                       # table row order
        self.assertGreater(pages[3]['vector_paths'], 0)
        self.assertIn('les commandes reçues à zürich sont traitées en moins de 5 s.', pages[4]['text'])
        self.assertIn('web shop → erp: 3 € per 1000 orders', pages[4]['text'])                           # ToUnicode CMap
        self.assertEqual(pages[5]['undecoded_glyphs'], 3)                                                 # Identity-H, no ToUnicode
        self.assertEqual(pages[5]['text'], 'appendix: glyphs that cannot be decoded')
        self.assertEqual(parsed['active_content'], [])
        gaps = pdf_text.gaps(PDF)
        self.assertEqual([r['page'] for r in gaps['pages']], [2, 3, 5])
        self.assertTrue(gaps['pages'][0]['likely_scanned'])


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.assessment = read_json(FIXTURE / 'synthetic-assessment.json')

    def test_quotes_are_checked_on_page_text(self):
        result = analyze(self.assessment, PDF)
        status = {c['id']: [e['status'] for e in c['evidence']] for c in result['claims']}
        self.assertEqual(status, {'pdf-transport': ['QUOTE_PRESENT'], 'pdf-ack': ['QUOTE_PRESENT'],
                                  'pdf-table-row': ['QUOTE_PRESENT'], 'pdf-latency': ['QUOTE_PRESENT'],
                                  'pdf-scan': ['VISUAL_REVIEW_REQUIRED'], 'pdf-not-found': ['QUOTE_NOT_FOUND']})
        self.assertEqual(result['source'], {'sha256': self.assessment['source_sha256'], 'pages': 5, 'pages_with_text': 4,
                                            'type': 'pdf'})

    def test_slide_key_or_unknown_page_is_invalid_for_a_pdf(self):
        self.assessment['claims'][0]['evidence'] = [{'slide': 1, 'kind': 'text', 'quote': 'Orders flow from the web shop'}]
        self.assessment['claims'][1]['evidence'] = [{'page': 9, 'kind': 'text', 'quote': 'Acknowledgement is synchronous'}]
        result = analyze(self.assessment, PDF)
        self.assertEqual([c['evidence'][0]['status'] for c in result['claims'][:2]], ['INVALID_PAGE', 'INVALID_PAGE'])

    def test_page_evidence_shape_is_closed(self):
        for evidence in ({'page': 0, 'kind': 'text', 'quote': 'abc'}, {'page': 1, 'slide': 1, 'kind': 'text', 'quote': 'abc'},
                         {'page': '1', 'kind': 'visual'}, {'page': 1, 'kind': 'visual', 'quote': 'abc'}):
            self.assessment['claims'][0]['evidence'] = [evidence]
            self.assertEqual(code(validate_assessment, self.assessment), 'ASSESSMENT_SCHEMA', evidence)

    def test_page_evidence_on_a_pptx_is_invalid(self):
        demo = ROOT / 'iaf/fixtures/evidence/synthetic-orders.pptx'
        assessment = read_json(ROOT / 'iaf/fixtures/evidence/synthetic-assessment.json')
        assessment['claims'][0]['evidence'] = [{'page': 2, 'kind': 'text', 'quote': 'NORTH partner'}]
        result = analyze(assessment, demo)
        self.assertEqual(result['claims'][0]['evidence'][0]['status'], 'INVALID_SLIDE')

    def test_report_lists_pages_not_read(self):
        result = analyze(self.assessment, PDF)
        report = render_report(result, gaps=source_gaps(PDF))
        self.assertIn('Source PDF SHA-256', report)
        self.assertIn('PDF pages: 5; pages with extractable text: 4', report)
        self.assertIn('| 2 | no | yes | picture |', report)
        self.assertIn('Claims citing a page without extractable text: pdf-scan.', report)
        self.assertIn('| Claim | Claimed fact | Page |', report)


class IndexAndAssistTests(unittest.TestCase):
    def test_index_document_uses_pages_with_text_as_units(self):
        index = index_document(PDF)
        self.assertEqual((index['type'], index['unit_kind'], index['pages']), ('pdf', 'page', 5))
        self.assertEqual([u['number'] for u in index['units']], [1, 3, 4, 5])
        self.assertEqual(index['pages_without_text'], [2])
        self.assertEqual([r['page'] for r in index['not_extracted']], [2, 3, 5])

    def test_extract_proposals_cite_pages(self):
        request = prepare('extract', document=index_document(PDF), classification='synthetic')
        response = {'schema': 'architecture-llm-extract-response/0.1', 'request_sha256': digest(request), 'reconciliations': [],
                    'claims': [{'id': 'c1', 'subject': 'orders', 'attribute': 'transport',
                                'scope': {'phase': 'TO_BE', 'flow': 'orders', 'boundary': 'erp-inbound'}, 'value': 'HTTPS',
                                'unit': 1, 'quote': 'over HTTPS', 'confidence': 'high'},
                               {'id': 'c2', 'subject': 'orders', 'attribute': 'transport',
                                'scope': {'phase': 'TO_BE', 'flow': 'orders', 'boundary': 'erp-inbound'}, 'value': 'SFTP',
                                'unit': 2, 'quote': 'RETRY 3X', 'confidence': 'low'}]}
        proposals = validate_response(request, response)
        self.assertEqual(proposals['accepted_claims'][0]['evidence'], [{'page': 1, 'kind': 'text', 'quote': 'over HTTPS'}])
        self.assertEqual(proposals['rejected_claims'][0]['quote_status'], 'QUOTE_NOT_FOUND')   # page 2 was not read

    def test_visuals_embedded_picture_located_on_its_page(self):
        visuals = collect(PDF, 'embedded')
        self.assertEqual([(i['id'], i['location_kind'], i['locations'], i['media_type'], i['width'], i['height'])
                          for i in visuals['images']], [('img-001', 'page', [2], 'image/png', 348, 45)])
        self.assertTrue(visuals['images'][0]['data'].startswith(b'\x89PNG'))
        request = prepare('extract', document=index_document(PDF), classification='synthetic', visuals=visuals)
        self.assertEqual(request['visuals']['images'][0]['location_kind'], 'page')

    @unittest.skipUnless(find_soffice(), 'LibreOffice not available')
    def test_visuals_rendered_pages_with_visuals_or_no_text(self):
        visuals = collect(PDF, 'rendered')
        self.assertEqual(visuals['render']['status'], 'RENDERED')
        self.assertEqual(visuals['render']['requested'], [2, 3])
        self.assertEqual([i['id'] for i in visuals['images']], ['img-001', 'page-002', 'page-003'])

    def test_rendered_without_soffice_falls_back_to_embedded(self):
        visuals = collect(PDF, 'rendered', soffice=False)
        self.assertEqual(visuals['render'], {'status': 'SOFFICE_NOT_AVAILABLE'})
        self.assertEqual(len(visuals['images']), 1)


class SafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def write(self, name, data):
        path = self.root / name
        path.write_bytes(data)
        return path

    def test_not_a_pdf_missing_or_wrong_suffix(self):
        self.assertEqual(code(pdf_text.read, self.write('x.pdf', b'PK\x03\x04 not a pdf')), 'DOCUMENT_TYPE')
        self.assertEqual(code(pdf_text.read, self.root / 'absent.pdf'), 'DOCUMENT_TYPE')
        self.assertEqual(code(pdf_text.read, self.write('x.txt', PDF.read_bytes())), 'DOCUMENT_TYPE')

    def test_encrypted_pdf_is_refused(self):
        data = one_page(b'BT /F1 12 Tf (secret) Tj ET', extra={9: {'Filter': 'Standard', 'V': 1, 'R': 2}},
                        trailer_extra={'Encrypt': ref(9)})
        self.assertEqual(code(pdf_text.read, data), 'PDF_ENCRYPTED')
        self.assertEqual(code(index_document, self.write('enc.pdf', data)), 'PDF_ENCRYPTED')

    def test_decompression_bomb_is_refused(self):
        objects = {1: {'Type': 'Catalog', 'Pages': ref(2)}, 2: {'Type': 'Pages', 'Kids': [ref(3)], 'Count': 1},
                   3: {'Type': 'Page', 'Parent': ref(2), 'Contents': ref(4)}}
        import zlib
        bomb = zlib.compress(b'\0' * (pdf_text.MAX_STREAM_BYTES + 10), 9)
        objects[4] = ({'Filter': 'FlateDecode', 'Length': len(bomb)}, bomb)
        self.assertLess(len(bomb), 64 * 1024)
        self.assertEqual(code(pdf_text.read, pdf_bytes(objects)), 'PDF_LIMIT')

    def test_page_and_size_limits(self):
        kids = list(range(10, 10 + pdf_text.MAX_PAGES + 1))
        objects = {1: {'Type': 'Catalog', 'Pages': ref(2)}, 2: {'Type': 'Pages', 'Kids': [ref(k) for k in kids], 'Count': len(kids)}}
        for k in kids:
            objects[k] = {'Type': 'Page', 'Parent': ref(2)}
        self.assertEqual(code(pdf_text.read, pdf_bytes(objects)), 'PDF_LIMIT')
        original = pdf_text.MAX_PDF_BYTES
        pdf_text.MAX_PDF_BYTES = 1000
        try:
            self.assertEqual(code(pdf_text.read, PDF), 'DOCUMENT_LIMIT')
        finally:
            pdf_text.MAX_PDF_BYTES = original

    def test_cyclic_structures_terminate(self):
        objects = {1: {'Type': 'Catalog', 'Pages': ref(2)}, 2: {'Type': 'Pages', 'Kids': [ref(2), ref(3)], 'Count': 1},
                   3: {'Type': 'Page', 'Parent': ref(2), 'Contents': ref(4), 'Resources': {'XObject': {'X': ref(5)}}},
                   4: stream({}, b'/X Do'),
                   5: stream({'Type': 'XObject', 'Subtype': 'Form', 'Resources': {'XObject': {'X': ref(5)}}}, b'/X Do')}
        self.assertEqual([p['number'] for p in pdf_text.read(pdf_bytes(objects))['pages']], [1])

    def test_deep_nesting_is_refused_or_skipped(self):
        data = one_page(b'BT /F1 12 Tf (ok) Tj ET', extra={9: Raw('[' * 5000 + ']' * 5000)})
        self.assertEqual(pdf_text.page_texts(data), {1: 'ok'})

    def test_active_content_is_reported_never_processed(self):
        data = one_page(b'BT /F1 12 Tf (visible text) Tj ET',
                        extra={1: {'Type': 'Catalog', 'Pages': ref(2), 'OpenAction': ref(9), 'Names': {'EmbeddedFiles': ref(10)}},
                               9: {'S': 'JavaScript', 'JS': Raw('(app.alert\\(1\\))')}, 10: {'Names': []}})
        parsed = pdf_text.read(data)
        self.assertEqual(parsed['pages'][0]['text'], 'visible text')
        self.assertIn('JavaScript', parsed['active_content'])
        self.assertIn('EmbeddedFiles', parsed['active_content'])

    def test_unsupported_content_filter_is_reported_not_guessed(self):
        objects = {1: {'Type': 'Catalog', 'Pages': ref(2)}, 2: {'Type': 'Pages', 'Kids': [ref(3)], 'Count': 1},
                   3: {'Type': 'Page', 'Parent': ref(2), 'Contents': ref(4)},
                   4: ({'Filter': 'JBIG2Decode', 'Length': 3}, b'abc')}
        page = pdf_text.read(pdf_bytes(objects))['pages'][0]
        self.assertEqual((page['text'], page['unreadable_streams']), ('', 1))

    def test_object_streams_hex_and_ascii85_filters_and_glyph_names(self):
        # Font dictionary stored in an object stream; content stream encoded ASCIIHex then Flate; Differences glyph names.
        font = b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding << /Differences [65 /eacute /arrowright /uni00DF] >> >>'
        header = b'5 0 '
        objstm = header + font
        import zlib
        content = b'BT /F1 12 Tf (caf) Tj <41> Tj ( ) Tj <4243> Tj ET'
        hexed = content.hex().encode() + b'>'
        objects = {1: {'Type': 'Catalog', 'Pages': ref(2)}, 2: {'Type': 'Pages', 'Kids': [ref(3)], 'Count': 1},
                   3: {'Type': 'Page', 'Parent': ref(2), 'Contents': ref(4), 'Resources': {'Font': {'F1': ref(5)}}},
                   4: ({'Filter': ['FlateDecode', 'ASCIIHexDecode'], 'Length': 0}, zlib.compress(hexed)),
                   6: ({'Type': 'ObjStm', 'N': 1, 'First': len(header), 'Filter': 'FlateDecode', 'Length': 0}, zlib.compress(objstm))}
        for n in (4, 6):
            objects[n][0]['Length'] = len(objects[n][1])
        self.assertEqual(pdf_text.page_texts(pdf_bytes(objects)), {1: 'café →ss'})   # normalized like the PPTX text (casefold: ß -> ss)
        # ASCII85
        a85 = base64.a85encode(b'BT /F1 12 Tf (ascii eighty-five) Tj ET', adobe=True)
        objects[4] = ({'Filter': 'ASCII85Decode', 'Length': len(a85)}, a85)
        self.assertEqual(pdf_text.page_texts(pdf_bytes(objects)), {1: 'ascii eighty-five'})

    def test_two_byte_tounicode_bfrange_and_form_xobject_text(self):
        cmap = (b'1 begincodespacerange <0000> <FFFF> endcodespacerange\n'
                b'1 beginbfrange <0010> <0012> <0041> endbfrange\n1 beginbfrange <0020> <0021> [<00E9> <00E8>] endbfrange\n')
        objects = {1: {'Type': 'Catalog', 'Pages': ref(2)}, 2: {'Type': 'Pages', 'Kids': [ref(3)], 'Count': 1},
                   3: {'Type': 'Page', 'Parent': ref(2), 'Contents': ref(4),
                       'Resources': {'Font': {'F1': ref(5)}, 'XObject': {'Fm': ref(7)}}},
                   4: stream({}, b'BT /F1 12 Tf <001000110012> Tj ET /Fm Do'),
                   5: {'Type': 'Font', 'Subtype': 'Type0', 'Encoding': 'Identity-H', 'ToUnicode': ref(6)},
                   6: stream({}, cmap),
                   7: stream({'Type': 'XObject', 'Subtype': 'Form', 'Resources': {'Font': {'F1': ref(5)}}},
                             b'BT /F1 9 Tf [<0020> -400 <0021>] TJ ET')}
        self.assertEqual(pdf_text.page_texts(pdf_bytes(objects)), {1: 'abc é è'})


class WorkbenchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.source = {'name': 'design.pdf', 'content_base64': base64.b64encode(PDF.read_bytes()).decode('ascii')}
        self.assessment = read_json(FIXTURE / 'synthetic-assessment.json')

    def tearDown(self):
        self.temp.cleanup()

    def test_preview_lists_pages_and_pages_not_read(self):
        result = preview(self.source, demonstration=True)
        self.assertEqual((result['type'], result['pages_without_text']), ('pdf', [2]))
        self.assertEqual([p['number'] for p in result['pages']], [1, 2, 3, 4, 5])
        self.assertEqual(result['pages'][1], {'number': 2, 'text': '', 'truncated': False, 'not_extracted': {'picture': 1},
                                              'no_text': True, 'likely_scanned': True})
        self.assertNotIn('slides', result)

    def test_name_and_content_must_agree_and_demo_accepts_only_the_fixture(self):
        pptx = base64.b64encode((ROOT / 'iaf/fixtures/evidence/synthetic-orders.pptx').read_bytes()).decode('ascii')
        self.assertEqual(code(preview, {'name': 'x.pdf', 'content_base64': pptx}), 'REVIEW_SOURCE')
        self.assertEqual(code(preview, {**self.source, 'name': 'x.pptx'}), 'REVIEW_SOURCE')
        other = base64.b64encode(one_page(b'BT /F1 12 Tf (other) Tj ET')).decode('ascii')
        self.assertEqual(code(preview, {'name': 'other.pdf', 'content_base64': other}, demonstration=True), 'REVIEW_DEMO_ONLY')
        self.assertEqual(preview({'name': 'other.pdf', 'content_base64': other})['pages'][0]['text'], 'other')

    def test_review_of_a_pdf_is_stored_replayed_exported_and_reimported(self):
        workbench = ReviewWorkbench(self.temp.name, demonstration=True)
        meta = workbench.create({'source': self.source, 'assessment': self.assessment})
        self.assertEqual((meta['status'], meta['verified_text_claims'], meta['claim_count']), ('EVIDENCE_ONLY', 4, 6))
        folder = Path(self.temp.name) / 'dossiers' / meta['id']
        self.assertTrue((folder / 'inputs/source.pdf').is_file())
        self.assertFalse((folder / 'inputs/source.pptx').exists())
        self.assertEqual(replay_review(folder)['state'], 'IDENTICAL')
        self.assertIn('Source content not read by the intake', (folder / 'evidence/REVIEW.md').read_text(encoding='utf-8'))
        with zipfile.ZipFile(io.BytesIO(workbench.export(meta['id']))) as z:
            self.assertNotIn('inputs/source.pdf', z.namelist())
        bundle = workbench.export(meta['id'], include_source=True)
        with zipfile.ZipFile(io.BytesIO(bundle)) as z:
            self.assertIn('inputs/source.pdf', z.namelist())
        data = import_bundle({'content_base64': base64.b64encode(bundle).decode('ascii')}, demonstration=True)
        self.assertEqual(data['source']['name'], 'design.pdf')
        self.assertEqual(base64.b64decode(data['source']['content_base64']), PDF.read_bytes())

    def test_assist_prepare_extract_from_a_pdf(self):
        answer = assist_prepare({'op': 'extract', 'source': self.source, 'classification': 'synthetic', 'visuals': 'embedded'},
                                demonstration=True)
        self.assertEqual(answer['request']['document']['type'], 'pdf')
        self.assertEqual(answer['request']['document']['pages_without_text'], [2])
        self.assertEqual(answer['visuals']['images'][0]['location_kind'], 'page')
        self.assertFalse(answer['external_call'])
        json.dumps(answer)   # nothing internal (parser objects) leaks into the answer


if __name__ == '__main__':
    unittest.main()
