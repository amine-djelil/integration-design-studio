"""w6-charts: chart data read deterministically from the chart parts' XML caches (PPTX and DOCX).

Covers the realistic deck charts, a DOCX chart built by hand (python-docx cannot create charts),
missing/malformed caches (reported, never invented), limits, and byte identity of the extraction
of the existing decks without charts.
"""
import base64
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZIP_STORED, ZipFile

from iaf import chart_data
from iaf.architecture_assessment import (analyze, extract_chart_text, extract_slide_text, inventory_gaps, render_report,
                                         slide_inventory)
from iaf.chart_data import chart_text, chart_units, parse_chart
from iaf.llm_assist import _docx_sections, index_document
from iaf.model import FrameworkError, canonical
from iaf.review_workbench import preview

ROOT = Path(__file__).resolve().parents[1]
DECK = ROOT / 'examples' / 'realistic_deck' / 'source.pptx'
ASSESSMENT = ROOT / 'examples' / 'realistic_deck' / 'assessment.json'
EXISTING = sorted(p for base in (ROOT / 'examples', ROOT / 'iaf' / 'fixtures')
                  for p in [base / 'evidence' / 'synthetic-orders.pptx', *(base / 'architecture_benchmark' / 'cases').glob('*/source.pptx')])
# Digest of extract_slide_text + slide_inventory of the 14 existing decks, computed BEFORE chart reading
# was added (v1.28.1 base): they carry no chart, so their extraction must stay byte-identical.
# Repinned in 1.29.1: one boundary id of the edi-cross-boundary deck was renamed to a neutral one
# (extraction of the 1.29.0 decks with only that id substituted is equal to the new extraction).
EXISTING_DIGEST = '2d41259052c257089756a3f48d01e8eafbdb4d476a529b91fdb5afdeebdc24f6'

C = 'http://schemas.openxmlformats.org/drawingml/2006/chart'
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'


def chart_xml(plot, title='', axes=''):
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><c:chartSpace xmlns:c="{C}" xmlns:a="{A}" xmlns:r="{R}">'
            f'<c:chart>{title}<c:plotArea><c:layout/>{plot}{axes}</c:plotArea></c:chart></c:chartSpace>').encode()


def rich(text):
    return f'<c:title><c:tx><c:rich><a:bodyPr/><a:p><a:r><a:t>{text}</a:t></a:r></a:p></c:rich></c:tx></c:title>'


def str_cache(values):
    return (f'<c:strCache><c:ptCount val="{len(values)}"/>'
            + ''.join(f'<c:pt idx="{i}"><c:v>{v}</c:v></c:pt>' for i, v in enumerate(values)) + '</c:strCache>')


def num_cache(values, code='General'):
    return (f'<c:numCache><c:formatCode>{code}</c:formatCode><c:ptCount val="{len(values)}"/>'
            + ''.join(f'<c:pt idx="{i}"><c:v>{v}</c:v></c:pt>' for i, v in enumerate(values) if v is not None) + '</c:numCache>')


def series(name, cats, vals, code='General'):
    return (f'<c:ser><c:idx val="0"/><c:order val="0"/><c:tx><c:strRef><c:f>S!$B$1</c:f>{str_cache([name])}</c:strRef></c:tx>'
            f'<c:cat><c:strRef><c:f>S!$A$2</c:f>{str_cache(cats)}</c:strRef></c:cat>'
            f'<c:val><c:numRef><c:f>S!$B$2</c:f>{num_cache(vals, code)}</c:numRef></c:val></c:ser>')


def docx(path, body, charts):
    """Minimal WordprocessingML package with chart parts injected by hand."""
    rels = ''.join(f'<Relationship Id="rIdC{i}" Type="{R}/chart" Target="charts/chart{i}.xml"/>' for i in charts)
    with ZipFile(path, 'w', ZIP_STORED) as z:
        z.writestr('[Content_Types].xml',
                   '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                   + ''.join(f'<Override PartName="/word/charts/chart{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.drawingml.chart+xml"/>'
                             for i in charts) + '</Types>')
        z.writestr('_rels/.rels', '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   f'<Relationship Id="rId1" Type="{R}/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr('word/_rels/document.xml.rels', '<?xml version="1.0" encoding="UTF-8"?>'
                   f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{rels}</Relationships>')
        z.writestr('word/document.xml', f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{W}" xmlns:a="{A}" '
                   f'xmlns:c="{C}" xmlns:r="{R}" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">'
                   f'<w:body>{body}</w:body></w:document>')
        for i, payload in charts.items():
            z.writestr(f'word/charts/chart{i}.xml', payload)
    return path


def para(text='', heading=False):
    style = '<w:pPr><w:pStyle w:val="Heading1"/></w:pPr>' if heading else ''
    return f'<w:p>{style}<w:r><w:t>{text}</w:t></w:r></w:p>'


def chart_para(i):
    return (f'<w:p><w:r><w:drawing><wp:inline><a:graphic><a:graphicData uri="{C}"><c:chart r:id="rIdC{i}"/>'
            '</a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')


class Variants(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def variant(self, name, change):
        target = self.root / name
        with ZipFile(DECK) as source, ZipFile(target, 'w', ZIP_STORED) as out:
            members = {i.filename: source.read(i.filename) for i in source.infolist()}
            change(members)
            for member, data in members.items():
                out.writestr(member, data)
        return target

    def code(self, function, *args):
        with self.assertRaises(FrameworkError) as caught:
            function(*args)
        return caught.exception.code


class RealisticDeckTests(Variants):
    def test_both_charts_are_read_from_their_cache(self):
        units = chart_units(DECK)
        self.assertEqual([(u['location'], u['part'], u['status']) for u in units],
                         [({'slide': 8, 'chart': 1}, 'ppt/charts/chart1.xml', 'READ'),
                          ({'slide': 21, 'chart': 1}, 'ppt/charts/chartEx1.xml', 'READ'),
                          ({'slide': 27, 'chart': 1}, 'ppt/charts/chart2.xml', 'READ')])
        first, chartex, second = units
        self.assertEqual(chartex['kind'], 'chartex')
        self.assertEqual(chartex['chart_types'], ['waterfall'])
        self.assertNotIn('kind', first)
        self.assertEqual(first['chart_types'], ['bar'])
        self.assertEqual(first['title'], 'CHART-TITLE Peak 12000 orders per day')
        self.assertEqual(first['axis_titles'], [])
        self.assertEqual(first['series'], [{'name': 'CHART-SERIES orders per day',
                                            'categories': ['CHART-CATEGORY North', 'CHART-CATEGORY South', 'CHART-CATEGORY East'],
                                            'values': ['12000', '8500', '4300'], 'format_code': 'General'}])
        self.assertEqual(first['workbook'], 'EMBEDDED_NOT_READ')
        self.assertEqual(second['chart_types'], ['line'])
        self.assertIsNone(second['title'])
        self.assertEqual(second['series'][0]['values'], ['220', '780'])

    def test_quotable_text_is_a_separate_unit(self):
        self.assertEqual(extract_chart_text(DECK), {
            8: ['chart: chart-title peak 12000 orders per day | chart-series orders per day: '
                'chart-category north=12000; chart-category south=8500; chart-category east=4300'],
            21: ['chart: cx-title daily order backlog bridge | cx-series orders: cx-category opening backlog=10000 (10,000); '
                 'cx-category new orders=2500 (2,500); cx-category cancelled=-500; cx-category closing backlog=12000 (12,000)'],
            27: ['chart | chart-series latency ms: p50=220; p95=780']})
        # The shape text itself is unchanged: chart text never leaks into it.
        self.assertNotIn('chart-title', ' '.join(extract_slide_text(DECK).values()))

    def test_quote_cannot_span_shape_text_and_chart(self):
        data = json.loads(ASSESSMENT.read_text(encoding='utf-8'))
        slide8 = extract_slide_text(DECK)[8]
        spanning = slide8.split()[-1] + ' chart: chart-title'
        claim = next(c for c in data['claims'] if c['id'] == 'chart-title')
        claim['evidence'] = [{'slide': 8, 'kind': 'text', 'quote': spanning}]
        evidence = next(c for c in analyze(data, DECK)['claims'] if c['id'] == 'chart-title')['evidence'][0]
        self.assertEqual(evidence['status'], 'QUOTE_NOT_FOUND')
        self.assertNotIn('found_in', evidence)


class DocxTests(Variants):
    def build(self):
        body = (para('Intro', heading=True) + para('Context text') + chart_para(1)
                + para('Volumes', heading=True) + para('Daily volume per region') + chart_para(2)
                + para('Annex', heading=True) + para('No chart here'))
        axes = f'<c:valAx><c:axId val="1"/>{rich("Orders per day")}</c:valAx>'
        charts = {1: chart_xml(f'<c:pieChart>{series("Share", ["API", "File"], ["0.7", "0.3"], "0%")}</c:pieChart>', rich('Channel share')),
                  2: chart_xml(f'<c:barChart>{series("Volume", ["North", "South"], ["12000", "8500"])}</c:barChart>'
                               f'<c:lineChart>{series("Target", ["North", "South"], ["10000", "9000"])}</c:lineChart>', axes=axes)}
        return docx(self.root / 'design.docx', body, charts)

    def test_docx_chart_locations_follow_the_section_numbering(self):
        path = self.build()
        units = chart_units(path)
        self.assertEqual([u['location'] for u in units], [{'section': 1, 'paragraph': 3}, {'section': 2, 'paragraph': 6}])
        self.assertEqual([u['part'] for u in units], ['word/charts/chart1.xml', 'word/charts/chart2.xml'])
        self.assertEqual(units[0]['series'][0]['format_code'], '0%')
        self.assertEqual(units[0]['series'][0]['values'], ['0.7', '0.3'])
        self.assertEqual(units[1]['chart_types'], ['bar', 'line'])
        self.assertEqual(units[1]['axis_titles'], [{'axis': 'valAx', 'title': 'Orders per day'}])
        self.assertEqual(units[1]['workbook'], 'NONE')
        sections = _docx_sections(path)
        self.assertEqual(sections, {1: 'intro context text', 2: 'volumes daily volume per region', 3: 'annex no chart here'})
        index = index_document(path)
        texts = {u['number']: u['text'] for u in index['units']}
        # v1.31: the '0%' format code adds the displayed value next to the cached one.
        self.assertEqual(texts[1], 'intro context text [chart] chart: channel share | share: api=0.7 (70%); file=0.3 (30%)')
        self.assertEqual(texts[2], 'volumes daily volume per region [chart] chart | axis: orders per day | '
                                   'volume: north=12000; south=8500 | target: north=10000; south=9000')
        self.assertEqual(texts[3], 'annex no chart here')
        self.assertEqual(index['chart_data'], 'READ_FROM_CACHE')

    def test_docx_without_chart_is_unchanged(self):
        path = docx(self.root / 'plain.docx', para('Intro', heading=True) + para('Body'), {})
        self.assertEqual(chart_units(path), [])
        self.assertNotIn('chart_data', index_document(path))
        self.assertEqual([u['text'] for u in index_document(path)['units']], ['intro body'])

    def test_docx_chart_with_doctype_is_refused(self):
        body = para('Intro') + chart_para(1)
        path = docx(self.root / 'dtd.docx', body, {1: b'<!DOCTYPE x [<!ENTITY a "b">]>' + chart_xml('<c:barChart/>')})
        self.assertEqual(self.code(chart_units, path), 'DOCUMENT_TYPE')
        self.assertEqual(self.code(index_document, path), 'DOCUMENT_TYPE')


class MissingAndMalformedTests(Variants):
    def no_cache(self, members):
        xml = members['ppt/charts/chart1.xml'].decode()
        start, end = xml.index('<c:numCache>'), xml.index('</c:numCache>') + len('</c:numCache>')
        members['ppt/charts/chart1.xml'] = (xml[:start] + xml[end:]).encode()

    def test_missing_cache_is_reported_not_invented(self):
        deck = self.variant('nocache.pptx', self.no_cache)
        units = chart_units(deck)
        self.assertEqual([u['status'] for u in units], ['CHART_CACHE_MISSING', 'READ', 'READ'])
        self.assertNotIn('series', units[0])
        self.assertEqual(sorted(extract_chart_text(deck)), [21, 27])
        inventory = slide_inventory(deck)
        self.assertEqual(inventory['slides'][8]['not_extracted'], {'chart': 1})
        self.assertEqual(inventory['slides'][8]['chart_status'], ['CHART_CACHE_MISSING'])
        gaps = {row['slide']: row for row in inventory_gaps(inventory)}
        self.assertEqual(gaps[8]['chart_status'], ['CHART_CACHE_MISSING'])
        self.assertNotIn(27, gaps)
        index = index_document(deck)
        units_text = {u['number']: u['text'] for u in index['units']}
        self.assertNotIn('[chart]', units_text[8])
        self.assertIn('[chart]', units_text[27])
        data = json.loads(ASSESSMENT.read_text(encoding='utf-8'))
        data['source_sha256'] = hashlib.sha256(deck.read_bytes()).hexdigest()
        result = analyze(data, deck)
        self.assertEqual({c['id']: c['evidence'][0]['status'] for c in result['claims']}['chart-title'], 'QUOTE_NOT_FOUND')
        report = render_report(result, gaps={'slides': inventory_gaps(inventory), 'master_or_layout_text': []})
        self.assertIn('| 8 | no | yes | chart (CHART_CACHE_MISSING) |', report)
        self.assertIn('CHART_CACHE_MISSING: no cached data', report)

    def test_series_name_reference_without_cache_is_missing(self):
        payload = chart_xml('<c:barChart><c:ser><c:tx><c:strRef><c:f>S!$B$1</c:f></c:strRef></c:tx>'
                            f'<c:val><c:numLit>{num_cache(["1"])[len("<c:numCache>"):-len("</c:numCache>")]}</c:numLit></c:val></c:ser></c:barChart>')
        self.assertEqual(parse_chart(payload), ('CHART_CACHE_MISSING', {}))

    def test_series_without_values_is_missing(self):
        self.assertEqual(parse_chart(chart_xml('<c:barChart><c:ser><c:tx><c:v>Name</c:v></c:tx></c:ser></c:barChart>'))[0],
                         'CHART_CACHE_MISSING')

    def test_literals_and_gaps_in_cache(self):
        status, fields = parse_chart(chart_xml(
            '<c:scatterChart><c:ser><c:tx><c:v>Latency</c:v></c:tx>'
            f'<c:xVal><c:numRef><c:f>x</c:f>{num_cache(["1", "2", "3"])}</c:numRef></c:xVal>'
            f'<c:yVal><c:numRef><c:f>y</c:f>{num_cache(["5", None, "7"], "0.0")}</c:numRef></c:yVal></c:ser></c:scatterChart>'))
        self.assertEqual(status, 'READ')
        self.assertEqual(fields['series'][0], {'name': 'Latency', 'categories': ['1', '2', '3'], 'values': ['5', None, '7'],
                                               'format_code': '0.0', 'formatted_values': ['5.0', None, '7.0']})
        self.assertEqual(chart_text({'status': 'READ', **fields}), 'chart | latency: 1=5 (5.0); 2=; 3=7 (7.0)')

    def test_malformed_chart_part_is_unreadable_and_deck_still_read(self):
        deck = self.variant('malformed.pptx', lambda m: m.__setitem__('ppt/charts/chart1.xml', b'<c:chartSpace><unclosed>'))
        self.assertEqual([u['status'] for u in chart_units(deck)], ['CHART_UNREADABLE', 'READ', 'READ'])
        self.assertEqual(extract_slide_text(deck), extract_slide_text(DECK))
        self.assertEqual(slide_inventory(deck)['slides'][8]['not_extracted'], {'chart': 1})

    def test_missing_chart_part_is_reported(self):
        deck = self.variant('nopart.pptx', lambda m: m.pop('ppt/charts/chart2.xml'))
        self.assertEqual([u['status'] for u in chart_units(deck)], ['READ', 'READ', 'CHART_PART_MISSING'])
        self.assertIn(27, [r['slide'] for r in inventory_gaps(slide_inventory(deck))])

    def test_doctype_in_chart_part_refuses_the_deck(self):
        def poison(members):
            members['ppt/charts/chart1.xml'] = b'<!DOCTYPE x [<!ENTITY a "b">]>' + members['ppt/charts/chart1.xml']
        deck = self.variant('doctype.pptx', poison)
        self.assertEqual(self.code(chart_units, deck), 'PPTX_SOURCE')
        self.assertEqual(self.code(slide_inventory, deck), 'PPTX_SOURCE')
        self.assertEqual(self.code(index_document, deck), 'PPTX_SOURCE')

    def test_unsupported_type(self):
        path = self.root / 'x.pdf'
        path.write_bytes(b'%PDF')
        self.assertEqual(self.code(chart_units, path), 'DOCUMENT_TYPE')


class LimitTests(Variants):
    def test_oversized_chart_part_is_not_read(self):
        def grow(members):
            members['ppt/charts/chart1.xml'] += b' ' * (chart_data.MAX_CHART_XML_BYTES + 1)
        deck = self.variant('big.pptx', grow)
        self.assertEqual(chart_units(deck)[0]['status'], 'CHART_TOO_LARGE_NOT_READ')
        self.assertEqual(slide_inventory(deck)['slides'][8]['chart_status'], ['CHART_TOO_LARGE_NOT_READ'])

    def test_too_many_points_is_not_read(self):
        huge = chart_xml('<c:barChart><c:ser><c:tx><c:v>s</c:v></c:tx><c:val><c:numRef><c:f>x</c:f><c:numCache>'
                         f'<c:ptCount val="{chart_data.MAX_POINTS + 1}"/></c:numCache></c:numRef></c:val></c:ser></c:barChart>')
        self.assertEqual(parse_chart(huge)[0], 'CHART_TOO_LARGE_NOT_READ')
        far = chart_xml('<c:barChart><c:ser><c:val><c:numRef><c:f>x</c:f><c:numCache><c:ptCount val="1"/>'
                        f'<c:pt idx="{chart_data.MAX_POINTS}"><c:v>1</c:v></c:pt></c:numCache></c:numRef></c:val></c:ser></c:barChart>')
        self.assertEqual(parse_chart(far)[0], 'CHART_TOO_LARGE_NOT_READ')

    def test_too_many_series_is_not_read(self):
        many = ''.join(f'<c:ser><c:val><c:numLit><c:ptCount val="1"/><c:pt idx="0"><c:v>{i}</c:v></c:pt></c:numLit></c:val></c:ser>'
                       for i in range(chart_data.MAX_SERIES + 1))
        self.assertEqual(parse_chart(chart_xml(f'<c:barChart>{many}</c:barChart>'))[0], 'CHART_TOO_LARGE_NOT_READ')

    def test_too_many_charts_is_refused(self):
        frame = (b'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="90" name="C"/><p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr>'
                 b'<p:xfrm><a:off x="0" y="0"/><a:ext cx="1" cy="1"/></p:xfrm><a:graphic><a:graphicData uri="' + C.encode()
                 + b'"><c:chart xmlns:c="' + C.encode() + b'" r:id="rIdX"/></a:graphicData></a:graphic></p:graphicFrame>')

        def add(members):
            slide = 'ppt/slides/slide3.xml'
            members[slide] = members[slide].replace(b'</p:spTree>', frame * (chart_data.MAX_CHARTS + 1) + b'</p:spTree>', 1)
        deck = self.variant('many.pptx', add)
        self.assertEqual(self.code(chart_units, deck), 'PPTX_SOURCE')

    def test_text_is_bounded(self):
        cats = [f'c{i}' for i in range(2000)]
        status, fields = parse_chart(chart_xml(f'<c:barChart>{series("s", cats, ["1"] * 2000)}</c:barChart>'))
        self.assertEqual(status, 'READ')
        self.assertEqual(len(chart_text({'status': status, **fields})), chart_data.MAX_CHART_TEXT)


class ExistingDecksTests(unittest.TestCase):
    def test_extraction_of_existing_decks_is_byte_identical(self):
        self.assertEqual(len(EXISTING), 14)
        rows = {p.relative_to(ROOT).as_posix(): {'text': extract_slide_text(p), 'inv': slide_inventory(p)} for p in EXISTING}
        rows = json.loads(json.dumps(rows))  # same key typing as the pre-change snapshot
        self.assertEqual(hashlib.sha256(canonical(rows)).hexdigest(), EXISTING_DIGEST)

    def test_existing_decks_get_no_chart_keys(self):
        for deck in EXISTING:
            self.assertEqual(chart_units(deck), [], deck)
            self.assertEqual(extract_chart_text(deck), {}, deck)
            index = index_document(deck)
            self.assertNotIn('chart_data', index, deck)
            self.assertFalse(any('[chart]' in u['text'] for u in index['units']), deck)
            result = preview({'name': 'source.pptx', 'content_base64': base64.b64encode(deck.read_bytes()).decode('ascii')},
                             demonstration=True)
            self.assertTrue(all('charts' not in row for row in result['slides']), deck)


if __name__ == '__main__':
    unittest.main()
