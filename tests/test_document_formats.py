"""v1.31 multi-format intake (iaf/documents.py): Markdown, text, HTML, ODT, ODP, ODS, XLSX in both entry points.

Fixtures: iaf/fixtures/documents (built by tools/build_document_fixtures.py, README expectations)."""
import base64
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from iaf import documents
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

NEW = ('md', 'txt', 'html', 'odt', 'odp', 'ods', 'xlsx')


def body(kind):
    return (FX / ('spec.' + kind)).read_bytes()


def b64(data):
    return base64.b64encode(data).decode('ascii')


def code(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except FrameworkError as exc:
        return exc.code
    raise AssertionError('no FrameworkError')


def parsed(kind):
    return documents.read(body(kind), kind)


def unit(kind, number):
    return next(u for u in parsed(kind)['units'] if u['number'] == number)


class FixtureTests(unittest.TestCase):
    def test_fixtures_are_reproducible(self):
        files = builder.all_files()
        for name, data in files.items():
            self.assertEqual((FX / name).read_bytes(), data, name)

    def test_types_are_detected_from_content(self):
        for kind in NEW:
            self.assertEqual(documents.check_type('spec.' + kind, body(kind)), kind)
        self.assertEqual(documents.detect(body('md')), 'text')
        self.assertEqual(documents.detect(body('xlsx')), 'xlsx')
        self.assertEqual(documents.detect(body('odp')), 'odp')
        self.assertEqual(documents.check_type('page.htm', body('html')), 'html')
        self.assertEqual(documents.check_type('notes.markdown', body('md')), 'md')


class ExtractionTests(unittest.TestCase):
    def test_markdown_sections_and_markup(self):
        doc = parsed('md')
        self.assertEqual(doc['unit_kind'], 'section')
        self.assertEqual([u['title'] for u in doc['units']],
                         ['Order integration — design summary', 'Error handling', 'Interface catalogue', 'Setext heading'])
        first = doc['units'][0]['text']
        self.assertIn('the acknowledgement is synchronous and returned within 2 seconds.', first)   # emphasis removed
        self.assertIn('if-01 | web shop | erp | https', doc['units'][2]['text'])
        self.assertNotIn('---', doc['units'][2]['text'])
        self.assertIn('"order_id"', doc['units'][2]['text'])                                    # fenced code kept
        self.assertIn('see the runbook for the parking procedure.', doc['units'][1]['text'])    # link target dropped
        self.assertNotIn('example.invalid', doc['units'][1]['text'])
        self.assertEqual(doc['units'][1]['not_extracted'], {'alt_text': 1, 'picture': 1})

    def test_plain_text_blocks_and_cp1252_fallback(self):
        doc = parsed('txt')
        self.assertEqual(doc['encoding'], 'cp1252')
        self.assertEqual([u['kind'] for u in doc['units']], ['block'])
        self.assertIn('les commandes reçues à zürich', doc['units'][0]['text'])
        long_text = ('\n\n'.join('Paragraph %d ' % i + 'x' * 900 for i in range(10))).encode('utf-8')
        blocks = documents.read(long_text, 'txt')['units']
        self.assertGreater(len(blocks), 2)
        self.assertTrue(all(len(b['text']) <= documents.BLOCK_CHARS + 1000 for b in blocks))

    def test_encodings(self):
        self.assertEqual(documents.decode_text('﻿café'.encode('utf-8')), ('café', 'utf-8-bom'))
        self.assertEqual(documents.decode_text('﻿café'.encode('utf-16-le'))[1], 'utf-16-le-bom')
        self.assertEqual(documents.decode_text(b'\xfe\xff' + 'café'.encode('utf-16-be')), ('café', 'utf-16-be-bom'))
        self.assertEqual(documents.decode_text(b'caf\xe9'), ('café', 'cp1252'))
        self.assertEqual(code(documents.decode_text, b'a\x00b'), 'DOCUMENT_TYPE')
        self.assertEqual(code(documents.decode_text, b'\x81\x8d\x8f'), 'DOCUMENT_ENCODING')
        self.assertEqual(code(documents.decode_text, b'\xef\xbb\xbf\xff'), 'DOCUMENT_ENCODING')

    def test_html_sections_tables_and_what_is_not_read(self):
        doc = parsed('html')
        texts = ' '.join(u['text'] for u in doc['units'])
        self.assertEqual([u['title'] for u in doc['units']], ['Order integration', 'Interface catalogue', 'Error handling'])
        self.assertIn('id | source | target | protocol if-01 | web shop | erp | https', doc['units'][1]['text'])
        self.assertIn('retried 3 times & then parked', doc['units'][2]['text'])
        for absent in ('injected script text', 'script body', 'hidden draft', 'frame text never read', 'color: red'):
            self.assertNotIn(absent, texts)
        self.assertEqual(doc['active_content'], ['event_handler', 'script'])
        self.assertEqual(doc['units'][0]['not_extracted'], {'hidden_content': 1})
        self.assertEqual(doc['units'][1]['not_extracted'], {'alt_text': 1, 'embedded_object': 1, 'picture': 1})

    def test_html_never_fetches_and_reports_active_urls(self):
        page = (b'<html><body><h1>T</h1><p>Text</p><a href="javascript:alert(1)">x</a>'
                b'<meta http-equiv="refresh" content="0;url=https://example.invalid"><svg><text>label</text></svg></body></html>')
        doc = documents.read(page, 'html')
        self.assertEqual(doc['active_content'], ['meta_refresh', 'script_url'])
        self.assertEqual(doc['units'][0]['not_extracted'], {'vector_drawing': 1})
        self.assertNotIn('label', doc['units'][0]['text'])

    def test_odt_sections_footnotes_and_pictures(self):
        doc = parsed('odt')
        self.assertEqual([u['title'] for u in doc['units']], ['Order integration', 'Target diagram'])
        self.assertIn('orders flow from the web shop to the erp over https.', doc['units'][0]['text'])
        self.assertNotIn('footnote never read', doc['units'][0]['text'])
        self.assertEqual(doc['units'][0]['not_extracted'], {'footnote': 1})
        self.assertIn('if-01 sftp to the warehouse', doc['units'][1]['text'])
        self.assertEqual(doc['visual_candidates'], [{'location': {'section': 2}, 'part': 'Pictures/diagram.png', 'alt': 'Target diagram'}])

    def test_odp_slides_hidden_and_notes(self):
        doc = parsed('odp')
        self.assertEqual([u['number'] for u in doc['units']], [1, 2, 3])
        self.assertEqual(doc['units'][0]['not_extracted'], {'speaker_notes': 1})
        self.assertNotIn('speaker note', doc['units'][0]['text'])
        self.assertTrue(doc['units'][1]['hidden'])
        self.assertEqual(doc['units'][1]['text'], '')
        self.assertEqual(doc['units'][2]['text'], 'eventhub topic orders.v1')
        self.assertEqual(doc['units'][2]['not_extracted'], {'alt_text': 1, 'chart_or_object': 1, 'picture': 1})

    def test_ods_sheets_hidden_and_formulas(self):
        doc = parsed('ods')
        self.assertEqual(doc['units'][0]['title'], 'Interfaces')
        self.assertEqual(doc['rows'][(1, 2)], 'if-01 | https')
        self.assertEqual(doc['rows'][(1, 3)], '2')
        self.assertEqual(doc['cells'][(1, 'B2')], 'https')
        self.assertEqual(doc['units'][0]['not_extracted'], {'formula_without_value': 1})
        self.assertEqual(doc['units'][1]['not_extracted'], {'hidden_sheet': 1})
        self.assertNotIn('hidden sheet text', json.dumps(doc['units']))

    def test_xlsx_sheets_rows_cells_and_gaps(self):
        doc = parsed('xlsx')
        self.assertEqual([u['title'] for u in doc['units']], ['Interfaces', 'Draft', 'Owners'])
        self.assertEqual(doc['rows'][(1, 2)], 'if-01 | web shop | erp | https')
        self.assertEqual(doc['rows'][(1, 5)], '6 | inline note | true')
        self.assertNotIn((1, 4), doc['rows'])                       # hidden row not read
        self.assertEqual(doc['cells'][(1, 'D3')], 'sftp')
        self.assertEqual(doc['cells'][(3, 'B1')], 'integration team')
        self.assertEqual(doc['units'][0]['not_extracted'],
                         {'alt_text': 1, 'formula_without_value': 1, 'hidden_row': 1, 'picture': 1})
        self.assertTrue(doc['units'][1]['hidden'])
        self.assertNotIn('use ftp', json.dumps(doc['units']))
        self.assertEqual(doc['units'][0]['rows'][1], {'row': 2, 'text': 'IF-01 | web shop | ERP | HTTPS'})

    def test_xlsx_macros_connections_hidden_columns_and_chart_cache(self):
        sys.path.insert(0, str(ROOT / 'tests'))
        import test_chart_data as tcd
        drawing = ('<?xml version="1.0" encoding="UTF-8"?><xdr:wsDr xmlns:xdr="' + builder._XDR_NS + '" xmlns:a="' + builder._A_NS
                   + '" xmlns:r="' + builder._DOC + '" xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart">'
                   '<xdr:oneCellAnchor><xdr:graphicFrame><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart">'
                   '<c:chart r:id="rIdC"/></a:graphicData></a:graphic></xdr:graphicFrame></xdr:oneCellAnchor></xdr:wsDr>')
        drawing_rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="' + builder._REL + '"><Relationship Id="rIdC" '
                        'Type="' + builder._DOC + '/chart" Target="../charts/chart1.xml"/></Relationships>')
        chart = tcd.chart_xml('<c:barChart>' + tcd.series('Volume', ['A', 'B'], [1, 2]) + '</c:barChart>', 'Volumes')

        def chart_part():
            return [('xl/drawings/drawing1.xml', drawing), ('xl/drawings/_rels/drawing1.xml.rels', drawing_rels),
                    ('xl/charts/chart1.xml', chart)]
        sheet = ('<cols><col min="2" max="2" hidden="1"/></cols><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c>'
                 '<c r="B1" t="s"><v>1</v></c></row></sheetData><drawing r:id="rIdD"/>')
        rels = {0: '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rIdD" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/drawing" '
                   'Target="../drawings/drawing1.xml"/></Relationships>'}
        data = builder.xlsx([('S', sheet)], ['visible', 'secret column'], sheet_rels=rels, extra=[
            ('xl/vbaProject.bin', b'\x00macro'), ('xl/connections.xml', '<connections/>'), *chart_part()])
        doc = documents.read(data, 'xlsx')
        self.assertEqual(doc['active_content'], ['data_connection', 'macros'])
        self.assertEqual(doc['rows'][(1, 1)], 'visible')
        self.assertEqual(doc['units'][0]['not_extracted'], {'hidden_column': 1})
        self.assertEqual(doc['charts'][1], ['chart | volume: a=1; b=2'])

    def test_xlsx_dates_keep_the_serial_and_add_the_iso_form(self):
        import zipfile
        from io import BytesIO
        styles = ('<?xml version="1.0" encoding="UTF-8"?><styleSheet xmlns="' + builder._SML + '"><numFmts count="2">'
                  '<numFmt numFmtId="164" formatCode="yyyy\\-mm\\-dd hh:mm"/><numFmt numFmtId="165" formatCode="[h]:mm"/></numFmts>'
                  '<cellXfs count="5"><xf numFmtId="0"/><xf numFmtId="14"/><xf numFmtId="164"/><xf numFmtId="20"/><xf numFmtId="165"/></cellXfs>'
                  '</styleSheet>')
        sheet = ('<sheetData><row r="1"><c r="A1" s="1"><v>45611</v></c><c r="B1" s="2"><v>45611.5</v></c><c r="C1" s="3"><v>0.75</v></c>'
                 '<c r="D1" s="4"><v>1.5</v></c><c r="E1"><v>45611</v></c><c r="F1" s="1"><v>60</v></c>'
                 '<c r="G1" s="1"><f>TODAY()</f><v>45612</v></c></row></sheetData>')
        data = builder.xlsx([('S', sheet)], [], extra=[('xl/styles.xml', styles)])
        doc = documents.read(data, 'xlsx')
        self.assertEqual(doc['units'][0]['rows'][0]['text'],
                         '45611 (2024-11-15) | 45611.5 (2024-11-15T12:00:00) | 0.75 (18:00:00) | 1.5 | 45611 | 60 | 45612 (2024-11-16)')
        self.assertEqual(doc['cells'][(1, 'A1')], '45611 (2024-11-15)')
        source = zipfile.ZipFile(BytesIO(data))
        members = [(n, source.read(n)) for n in source.namelist()]
        members = [(n, d.replace(b'<sheets>', b'<workbookPr date1904="1"/><sheets>') if n == 'xl/workbook.xml' else d) for n, d in members]
        doc1904 = documents.read(builder.zip_bytes(members), 'xlsx')
        self.assertEqual(doc1904['cells'][(1, 'A1')], '45611 (2028-11-16)')
        self.assertEqual(documents.excel_date('59', 'd'), '1900-02-28')
        self.assertEqual(documents.excel_date('61', 'd'), '1900-03-01')
        self.assertIsNone(documents.excel_date('-1', 'd'))
        # The quotation matches the serial or the ISO date (fixture assessment pattern).
        self.assertIn('2024-11-15', doc['rows'][(1, 1)])

    def test_plain_text_for_the_design_entry_keeps_case_and_locations(self):
        text = documents.plain_text(parsed('xlsx'))
        self.assertIn('[sheet 1 — Interfaces]', text)
        self.assertIn('row 2: IF-01 | web shop | ERP | HTTPS', text)
        self.assertIn('(not read: hidden_sheet)', text)


class RefusalTests(unittest.TestCase):
    def test_name_and_content_mismatch_is_refused(self):
        for name, data in (('x.docx', body('xlsx')), ('x.xlsx', body('odt')), ('x.odt', body('ods')), ('x.md', body('xlsx')),
                           ('x.pdf', body('md')), ('x.html', body('txt')), ('x.pptx', body('md')), ('x.ods', body('html'))):
            self.assertEqual(code(documents.check_type, name, data), 'DOCUMENT_TYPE', name)

    def test_unsupported_and_legacy_types(self):
        self.assertEqual(code(documents.type_for_name, 'x.doc'), 'DOCUMENT_TYPE')
        self.assertEqual(code(documents.type_for_name, 'x.xlsm'), 'DOCUMENT_TYPE')
        self.assertEqual(code(documents.type_for_name, 'x.exe'), 'DOCUMENT_TYPE')
        ole = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' + b'\x00' * 100
        self.assertEqual(code(documents.check_type, 'x.docx', ole), 'DOCUMENT_TYPE')
        self.assertEqual(code(documents.check_type, 'x.rtf.txt', b'{\\rtf1 hello}'), 'DOCUMENT_TYPE')

    def test_dtd_and_entities_are_refused(self):
        content = ('<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e "boom">]><office:document-content '
                   'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"><office:body/></office:document-content>')
        data = builder.zip_bytes([('mimetype', 'application/vnd.oasis.opendocument.text'), ('content.xml', content)])
        self.assertEqual(code(documents.read, data, 'odt'), 'DOCUMENT_TYPE')
        sheet = '<!DOCTYPE x [<!ENTITY e "boom">]><sheetData/>'
        self.assertEqual(code(documents.read, builder.xlsx([('S', sheet)], []), 'xlsx'), 'DOCUMENT_TYPE')

    def test_zip_bomb_and_member_limits(self):
        import zipfile
        from io import BytesIO
        blob = BytesIO()
        with zipfile.ZipFile(blob, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('mimetype', 'application/vnd.oasis.opendocument.text')
            z.writestr('content.xml', b' ' * (5 * 1024 * 1024))
        self.assertEqual(code(documents.read, blob.getvalue(), 'odt'), 'DOCUMENT_LIMIT')
        many = builder.zip_bytes([('mimetype', 'application/vnd.oasis.opendocument.text')]
                                 + [('m%d.txt' % i, '') for i in range(documents.MAX_MEMBERS + 1)])
        self.assertEqual(code(documents.read, many, 'odt'), 'DOCUMENT_LIMIT')

    def test_cell_and_size_limits(self):
        saved = documents.MAX_CELLS
        documents.MAX_CELLS = 5
        try:
            self.assertEqual(code(documents.read, body('xlsx'), 'xlsx'), 'DOCUMENT_LIMIT')
        finally:
            documents.MAX_CELLS = saved
        self.assertEqual(code(documents.read, b'a' * (documents.MAX_TEXT_BYTES + 1), 'txt'), 'DOCUMENT_LIMIT')
        self.assertEqual(code(documents.read, b'', 'txt'), 'DOCUMENT_TYPE')
        self.assertEqual(code(documents.read, b'<p>no markup head</p>'[3:], 'html'), 'DOCUMENT_TYPE')

    def test_broken_packages_fail_closed(self):
        self.assertEqual(code(documents.read, b'PK\x03\x04garbage', 'xlsx'), 'DOCUMENT_TYPE')
        no_body = builder.zip_bytes([('mimetype', 'application/vnd.oasis.opendocument.text'),
                                     ('content.xml', '<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"/>')])
        self.assertEqual(code(documents.read, no_body, 'odt'), 'DOCUMENT_TYPE')
        self.assertEqual(code(documents.read, builder.xlsx([('S', '<sheetData><row><c t="s"><v>9</v></c></row></sheetData>')], []), 'xlsx'),
                         'DOCUMENT_TYPE')


class EvidenceTests(unittest.TestCase):
    def assessment(self, kind):
        return json.loads((FX / ('assessment-' + kind + '.json')).read_text(encoding='utf-8'))

    def test_fixture_assessments_give_the_readme_statuses(self):
        for name, rows in builder.CLAIMS.items():
            kind = name.rsplit('.', 1)[1]
            result = analyze(self.assessment(kind), FX / name)
            self.assertEqual([c['evidence'][0]['status'] for c in result['claims']], [r[2] for r in rows], name)
            self.assertEqual(result['source']['type'], kind)
            self.assertEqual(result['status'], 'REVIEW_REQUIRED')
            self.assertEqual(result['human_approval'], 'NOT_RECORDED')

    def test_sheet_rows_cells_and_invalid_locations(self):
        data = self.assessment('xlsx')
        claim = data['claims'][0]
        cases = [({'sheet': 1, 'row': 2}, 'web shop | ERP', 'QUOTE_PRESENT'),
                 ({'sheet': 1, 'row': 3}, 'web shop', 'QUOTE_NOT_FOUND'),
                 ({'sheet': 1, 'row': 4}, 'Hidden draft', 'INVALID_ROW'),
                 ({'sheet': 1, 'cell': 'Z9'}, 'abc', 'INVALID_CELL'),
                 ({'sheet': 9}, 'abc', 'INVALID_SHEET'),
                 ({'slide': 1}, 'abc', 'INVALID_SHEET'),
                 ({'sheet': 1}, 'IF-02 | ERP | warehouse', 'QUOTE_PRESENT')]
        data['claims'] = [dict(claim, id='c%d' % i, evidence=[{**loc, 'kind': 'text', 'quote': q}]) for i, (loc, q, _s) in enumerate(cases)]
        result = analyze(data, FX / 'spec.xlsx')
        self.assertEqual([c['evidence'][0]['status'] for c in result['claims']], [c[2] for c in cases])
        report = render_report(result, gaps=source_gaps(FX / 'spec.xlsx'))
        self.assertIn('| c0 | orders.transport | sheet 1, row 2 |', report)
        self.assertIn('| c3 | orders.transport | sheet 1, cell Z9 |', report)
        self.assertIn('| sheet 2 | yes | no | hidden_sheet |', report)
        with language('fr'):
            french = render_report(result, gaps=source_gaps(FX / 'spec.xlsx'))
        self.assertIn('feuille 1, ligne 2', french)
        self.assertIn('Emplacement', french)

    def test_docx_sections_cite_section_or_legacy_slide(self):
        sys.path.insert(0, str(ROOT / 'tests'))
        from test_llm_assist import make_docx
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        path = folder / 'source.docx'
        make_docx(path, [('Heading1', 'Context'), (None, 'Orders flow from ERP-X.'), ('Heading1', 'Target'), (None, 'Kafka topic orders.v1')])
        data = self.assessment('md')
        data['source_sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
        claim = data['claims'][0]
        data['claims'] = [dict(claim, id='a', evidence=[{'section': 2, 'kind': 'text', 'quote': 'Kafka topic'}]),
                          dict(claim, id='b', evidence=[{'slide': 2, 'kind': 'text', 'quote': 'Kafka topic'}]),
                          dict(claim, id='c', evidence=[{'section': 3, 'kind': 'text', 'quote': 'Kafka topic'}])]
        result = analyze(data, path)
        self.assertEqual([c['evidence'][0]['status'] for c in result['claims']], ['QUOTE_PRESENT', 'QUOTE_PRESENT', 'INVALID_SECTION'])

    def test_exactly_one_location_key(self):
        data = self.assessment('xlsx')
        claim = data['claims'][0]
        for evidence in ({'sheet': 1, 'section': 1, 'kind': 'text', 'quote': 'abc'},
                         {'kind': 'text', 'quote': 'abc'},
                         {'sheet': 1, 'row': 1, 'cell': 'A1', 'kind': 'text', 'quote': 'abc'},
                         {'sheet': 1, 'row': 0, 'kind': 'text', 'quote': 'abc'},
                         {'sheet': 1, 'cell': 'a1', 'kind': 'text', 'quote': 'abc'},
                         {'sheet': 1, 'row': 2, 'kind': 'visual'},
                         {'section': 1, 'row': 2, 'kind': 'text', 'quote': 'abc'},
                         {'block': True, 'kind': 'text', 'quote': 'abc'}):
            bad = deepcopy(data)
            bad['claims'] = [dict(claim, evidence=[evidence])]
            self.assertEqual(code(validate_assessment, bad), 'ASSESSMENT_SCHEMA', evidence)

    def test_published_schema_lists_every_location(self):
        schema = json.loads((ROOT / 'iaf/schemas/architecture-assessment.schema.json').read_text(encoding='utf-8'))
        variants = schema['properties']['claims']['items']['properties']['evidence']['items']['oneOf']
        keys = sorted({k for v in variants for k in v['required'] if k not in ('kind', 'quote')})
        self.assertEqual(keys, ['attachment', 'block', 'cell', 'page', 'part', 'row', 'section', 'sheet', 'slide'])   # v1.32: part, attachment


class ReviewEntryTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.workbench = ReviewWorkbench(self.root)

    def test_preview_of_every_type(self):
        for kind in NEW:
            answer = preview({'name': 'spec.' + kind, 'content_base64': b64(body(kind))})
            self.assertEqual(answer['type'], kind)
            self.assertEqual(answer['unit_kind'], documents.UNIT_KEY[kind])
            self.assertEqual(answer['interpretation'], 'NOT_PERFORMED')
        sheet = preview({'name': 'catalogue.xlsx', 'content_base64': b64(body('xlsx'))})
        self.assertEqual(sheet['units'][1]['not_extracted'], {'hidden_sheet': 1})
        self.assertEqual(sheet['units'][0]['rows'][0], {'row': 1, 'text': 'ID | Source | Target | Protocol'})
        self.assertEqual(preview({'name': 'n.txt', 'content_base64': b64(body('txt'))})['encoding'], 'cp1252')
        self.assertEqual(preview({'name': 'p.html', 'content_base64': b64(body('html'))})['active_content'], ['event_handler', 'script'])

    def test_preview_refuses_mismatch_and_demo_accepts_only_fixtures(self):
        self.assertEqual(code(preview, {'name': 'x.docx', 'content_base64': b64(body('xlsx'))}), 'REVIEW_SOURCE')
        self.assertEqual(code(preview, {'name': 'x.exe', 'content_base64': b64(body('xlsx'))}), 'REVIEW_SOURCE')
        self.assertEqual(preview({'name': 'spec.ods', 'content_base64': b64(body('ods'))}, demonstration=True)['type'], 'ods')
        other = body('md') + b'\nchanged\n'
        self.assertEqual(code(preview, {'name': 'spec.md', 'content_base64': b64(other)}, demonstration=True), 'REVIEW_DEMO_ONLY')

    def test_case_creation_replay_and_bundle_for_each_type(self):
        for kind in NEW:
            assessment = json.loads((FX / ('assessment-' + kind + '.json')).read_text(encoding='utf-8'))
            meta = self.workbench.create({'source': {'name': 'spec.' + kind, 'content_base64': b64(body(kind))},
                                          'assessment': assessment})
            folder = self.workbench._case(meta['id'])
            self.assertTrue((folder / 'inputs' / ('source.' + kind)).is_file(), kind)
            self.assertEqual(meta['claim_count'], 2)
            self.assertEqual(replay_review(folder)['state'], 'IDENTICAL', kind)
            report = (folder / 'evidence' / 'REVIEW.md').read_text(encoding='utf-8')
            self.assertIn('Source ' + kind.upper() + ' SHA-256', report)
            payload = self.workbench.export(meta['id'], include_source=True)
            restored = import_bundle({'content_base64': b64(payload)})
            self.assertEqual(base64.b64decode(restored['source']['content_base64']), body(kind))
            self.assertEqual(restored['source']['name'], 'spec.' + kind)

    def test_document_index_and_assist_extract_per_type(self):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        for kind in NEW:
            path = folder / ('spec.' + kind)
            path.write_bytes(body(kind))
            index = index_document(path)
            self.assertEqual(index['type'], kind)
            self.assertEqual(index['unit_kind'], documents.UNIT_KEY[kind])
        index = index_document(folder / 'spec.xlsx')
        self.assertEqual([u['number'] for u in index['units']], [1, 3])          # the hidden sheet is not a unit
        request = prepare('extract', document=index, classification='synthetic')
        response = {'schema': 'architecture-llm-extract-response/0.1', 'request_sha256': digest(request), 'reconciliations': [],
                    'claims': [{'id': 'x', 'subject': 'orders', 'attribute': 'transport',
                                'scope': {'phase': 'TO_BE', 'flow': 'orders', 'boundary': 'erp-inbound'}, 'value': 'HTTPS',
                                'unit': 1, 'quote': 'IF-01 | web shop | ERP | HTTPS', 'confidence': 'high'}]}
        proposals = validate_response(request, response)
        self.assertEqual(proposals['accepted_claims'][0]['evidence'][0], {'sheet': 1, 'kind': 'text', 'quote': 'IF-01 | web shop | ERP | HTTPS'})

    def test_visual_candidates_of_packages(self):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        for kind, location in (('xlsx', ('sheet', [1])), ('odp', ('slide', [3])), ('odt', ('section', [2]))):
            path = folder / ('spec.' + kind)
            path.write_bytes(body(kind))
            collected = collect(path, 'rendered', soffice=False)
            self.assertEqual([(r['location_kind'], r['locations'], r['media_type']) for r in refs(collected)],
                             [(location[0], location[1], 'image/png')], kind)
            self.assertEqual(collected['render'], {'status': 'NOT_SUPPORTED_FOR_TYPE'})
        path = folder / 'spec.md'
        path.write_bytes(body('md'))
        self.assertEqual(collect(path, 'embedded')['not_sent'], [{'location': {'section': 2}, 'reason': 'EXTERNAL_LINK_NOT_FETCHED'}])


class DesignEntryTests(unittest.TestCase):
    def test_every_format_is_extracted_for_the_need(self):
        for kind in NEW + ('pptx', 'pdf'):
            data = body(kind) if kind in NEW else (ROOT / ('iaf/fixtures/evidence/synthetic-orders.pptx' if kind == 'pptx'
                                                          else 'iaf/fixtures/pdf/synthetic-design.pdf')).read_bytes()
            answer = extract_document({'name': 'spec.' + kind, 'content_base64': b64(data)})
            self.assertEqual(answer['assurance'], 'extracted-text-not-approved-facts')
            self.assertTrue(answer['text'], kind)
        sheet = extract_document({'name': 'catalogue.xlsx', 'content_base64': b64(body('xlsx'))})
        self.assertEqual((sheet['type'], sheet['unit_kind'], sheet['units']), ('xlsx', 'sheet', 3))
        self.assertIn('row 2: IF-01 | web shop | ERP | HTTPS', sheet['text'])
        self.assertEqual(sheet['not_read'][1]['not_extracted'], {'hidden_sheet': 1})
        html = extract_document({'name': 'wiki.html', 'content_base64': b64(body('html'))})
        self.assertEqual(html['active_content'], ['event_handler', 'script'])
        self.assertNotIn('INJECTED', html['text'])

    def test_text_keeps_its_previous_answer_and_falls_back_to_cp1252(self):
        utf8 = extract_document({'name': 'a.md', 'content_base64': b64('# Title\n\ncafé'.encode('utf-8'))})
        self.assertEqual(set(utf8), {'name', 'original_sha256', 'text', 'assurance'})
        self.assertEqual(utf8['text'], '# Title\n\ncafé')
        legacy = extract_document({'name': 'a.txt', 'content_base64': b64(b'caf\xe9')})
        self.assertEqual((legacy['text'], legacy['encoding']), ('café', 'cp1252'))

    def test_mismatch_and_unsupported_are_refused(self):
        self.assertEqual(code(extract_document, {'name': 'a.docx', 'content_base64': b64(body('xlsx'))}), 'DOCUMENT_FORMAT')
        self.assertEqual(code(extract_document, {'name': 'a.xlsx', 'content_base64': b64(body('odt'))}), 'DOCUMENT_FORMAT')
        self.assertEqual(code(extract_document, {'name': 'a.exe', 'content_base64': b64(b'MZ')}), 'DOCUMENT_FORMAT')
        self.assertEqual(code(extract_document, {'name': 'a.pdf', 'content_base64': b64(b'x' * (documents.ENTRY_SOURCE_BYTES + 1))}),
                         'DOCUMENT_LIMIT')

    def test_design_import_takes_a_source_as_large_as_a_review_source(self):
        from iaf.review_workbench import MAX_SOURCE
        self.assertEqual(MAX_SOURCE, documents.ENTRY_SOURCE_BYTES)
        # A 3 MiB Markdown specification: refused before (1 MiB), read now.
        big = ('# Interfaces\n\n' + 'IF-01 web shop to ERP over HTTPS. ' * 100000).encode('utf-8')
        self.assertGreater(len(big), 3 * 1024 * 1024)
        answer = extract_document({'name': 'big.md', 'content_base64': b64(big)})
        self.assertTrue(answer['text'].startswith('# Interfaces'))


if __name__ == '__main__':
    unittest.main()
