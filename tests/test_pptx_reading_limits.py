"""v1.31 (w9-pptx): the remaining PPTX/DOCX reading limits.

1. chartex charts (Office 2016 waterfall, treemap, sunburst, funnel, histogram, box) read from their
   ``cx:chartData`` cache like classic charts, with the same statuses;
2. display text of chart values under a documented subset of Excel number formats (raw and formatted
   values are both in the chart text, so a quotation may use either);
3. text that is extracted but probably not visible (off the slide, hidden shape, no fill or background
   colour, near-zero font) reported as warnings, never dropped; quotations on hidden slides marked.
"""
import base64
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZIP_STORED, ZipFile

from iaf import i18n
from iaf.architecture_assessment import (analyze, extract_chart_text, extract_slide_text, inventory_gaps, render_report,
                                         slide_inventory)
from iaf.chart_data import chart_text, chart_units, format_number, parse_chart
from iaf.llm_assist import index_document
from iaf.review_workbench import preview

ROOT = Path(__file__).resolve().parents[1]
DECK = ROOT / 'examples' / 'realistic_deck' / 'source.pptx'
ASSESSMENT = ROOT / 'examples' / 'realistic_deck' / 'assessment.json'
AGENDA = 'ppt/slides/slide2.xml'  # presentation slide 3 ("Agenda"), a plain text slide
CX = 'http://schemas.microsoft.com/office/drawing/2014/chartex'
C = 'http://schemas.openxmlformats.org/drawingml/2006/chart'
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
EXISTING = sorted(p for base in (ROOT / 'examples', ROOT / 'iaf' / 'fixtures')
                  for p in [base / 'evidence' / 'synthetic-orders.pptx', *(base / 'architecture_benchmark' / 'cases').glob('*/source.pptx')])


def chartex(data, series, title='', axes=''):
    return (f'<?xml version="1.0" encoding="UTF-8"?><cx:chartSpace xmlns:cx="{CX}" xmlns:a="{A}" xmlns:r="{R}">'
            f'<cx:chartData>{data}</cx:chartData><cx:chart>{title}<cx:plotArea><cx:plotAreaRegion>{series}'
            f'</cx:plotAreaRegion>{axes}</cx:plotArea></cx:chart></cx:chartSpace>').encode()


def level(values, code=None):
    attr = f' formatCode="{code}"' if code else ''
    return (f'<cx:lvl ptCount="{len(values)}"{attr}>'
            + ''.join(f'<cx:pt idx="{i}">{v}</cx:pt>' for i, v in enumerate(values) if v is not None) + '</cx:lvl>')


def cx_series(layout, name='S', data_id='0'):
    return (f'<cx:series layoutId="{layout}"><cx:tx><cx:txData><cx:f>S!$B$1</cx:f><cx:v>{name}</cx:v></cx:txData></cx:tx>'
            f'<cx:dataId val="{data_id}"/></cx:series>')


def classic(values, code, point_codes=None):
    point_codes = point_codes or {}
    pts = ''.join(f'<c:pt idx="{i}"' + (f' formatCode="{point_codes[i]}"' if i in point_codes else '') + f'><c:v>{v}</c:v></c:pt>'
                  for i, v in enumerate(values))
    return (f'<?xml version="1.0"?><c:chartSpace xmlns:c="{C}" xmlns:a="{A}"><c:chart><c:plotArea><c:barChart><c:ser>'
            '<c:tx><c:v>Share</c:v></c:tx><c:cat><c:strLit><c:ptCount val="2"/><c:pt idx="0"><c:v>Q1</c:v></c:pt>'
            '<c:pt idx="1"><c:v>Q2</c:v></c:pt></c:strLit></c:cat>'
            f'<c:val><c:numRef><c:f>x</c:f><c:numCache><c:formatCode>{code}</c:formatCode><c:ptCount val="{len(values)}"/>{pts}'
            '</c:numCache></c:numRef></c:val></c:ser></c:barChart></c:plotArea></c:chart></c:chartSpace>').encode()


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

    def with_shapes(self, name, xml, part=AGENDA):
        def add(members):
            members[part] = members[part].replace(b'</p:spTree>', xml.encode() + b'</p:spTree>', 1)
        return self.variant(name, add)


# ------------------------------------------------------------------------------------------- formats

class NumberFormatTests(unittest.TestCase):
    def test_documented_subset(self):
        cases = {('0.25', '0%'): '25%', ('0.256', '0.0%'): '25.6%', ('12000', '#,##0'): '12,000',
                 ('1234567.891', '#,##0.00'): '1,234,567.89', ('3.14159', '0.00'): '3.14', ('3', '0'): '3',
                 ('2.5', '0'): '3', ('-2.5', '0'): '-3', ('3.1', '0.0#'): '3.1', ('0.5', '#.00'): '.50',
                 ('-5', '$#,##0'): '-$5', ('-5', '#,##0;(#,##0)'): '(5)', ('0', '#,##0;-#,##0;"-"'): '-',
                 ('12', '0" ms"'): '12 ms', ('1234', '#,##0 €'): '1,234 €', ('12.5', '[$€-407]#,##0.00'): '€12.50',
                 ('12.5', '[Red]0.0'): '12.5', ('1500000', '#,##0,,"M"'): '2M', ('99', '0_)'): '99',
                 ('12', 'General'): '12', ('0.30000000000000004', 'General'): '0.3', ('-0.001', '0.00'): '0.00',
                 ('7', '\\#0'): '#7'}
        for (raw, code), expected in cases.items():
            self.assertEqual(format_number(raw, code), expected, (raw, code))

    def test_outside_the_subset_keeps_the_raw_value(self):
        for code in ('dd/mm/yyyy', 'h:mm', '0.0E+00', '# ?/?', '@', '[<100]0;0', '# ##0', '0.0.0', '"unclosed'):
            self.assertIsNone(format_number('5', code), code)
        self.assertIsNone(format_number('abc', '0'))
        self.assertIsNone(format_number('5', None))
        self.assertIsNone(format_number(None, '0'))
        self.assertIsNone(format_number('NaN', '0'))

    def test_chart_text_has_raw_and_formatted_values(self):
        status, fields = parse_chart(classic(['0.25', '0.5'], '0%'))
        self.assertEqual(status, 'READ')
        self.assertEqual(fields['series'][0]['formatted_values'], ['25%', '50%'])
        self.assertEqual(chart_text({'status': status, **fields}), 'chart | share: q1=0.25 (25%); q2=0.5 (50%)')

    def test_per_point_format_code_wins(self):
        status, fields = parse_chart(classic(['0.25', '1200'], '0%', {1: '#,##0'}))
        self.assertEqual(chart_text({'status': status, **fields}), 'chart | share: q1=0.25 (25%); q2=1200 (1,200)')

    def test_display_equal_to_cache_adds_nothing(self):
        status, fields = parse_chart(classic(['12', '8'], 'General'))
        self.assertNotIn('formatted_values', fields['series'][0])
        self.assertEqual(chart_text({'status': status, **fields}), 'chart | share: q1=12; q2=8')
        status, fields = parse_chart(classic(['5', '6'], 'mm/dd/yyyy'))  # unsupported: raw only
        self.assertNotIn('formatted_values', fields['series'][0])


class FormattedQuoteTests(Variants):
    def deck(self):
        def change(members):
            members['ppt/charts/chart2.xml'] = members['ppt/charts/chart2.xml'].replace(
                b'<c:formatCode>General</c:formatCode>', b'<c:formatCode>0" ms"</c:formatCode>')
        return self.variant('formatted.pptx', change)

    def test_quote_matches_raw_or_formatted_but_not_a_mix(self):
        deck = self.deck()
        self.assertEqual(extract_chart_text(deck)[27], ['chart | chart-series latency ms: p50=220 (220 ms); p95=780 (780 ms)'])
        data = json.loads(ASSESSMENT.read_text(encoding='utf-8'))
        data['source_sha256'] = hashlib.sha256(deck.read_bytes()).hexdigest()
        base = next(c for c in data['claims'] if c['id'] == 'table-cell')
        for cid, quote in (('raw', 'p95=780'), ('shown', '780 ms'), ('mixed', 'p95=780 ms')):
            data['claims'].append({**base, 'id': 'q-' + cid, 'attribute': 'q-' + cid,
                                   'evidence': [{'slide': 27, 'kind': 'text', 'quote': quote}]})
        claims = {c['id']: c['evidence'][0] for c in analyze(data, deck)['claims']}
        self.assertEqual((claims['q-raw']['status'], claims['q-raw']['found_in']), ('QUOTE_PRESENT', 'chart'))
        self.assertEqual((claims['q-shown']['status'], claims['q-shown']['found_in']), ('QUOTE_PRESENT', 'chart'))
        self.assertEqual(claims['q-mixed']['status'], 'QUOTE_NOT_FOUND')


# ------------------------------------------------------------------------------------------- chartex

class ChartexTests(Variants):
    def test_realistic_deck_waterfall(self):
        unit = next(u for u in chart_units(DECK) if u['location'] == {'slide': 21, 'chart': 1})
        self.assertEqual((unit['part'], unit['status'], unit['kind'], unit['chart_types'], unit['workbook']),
                         ('ppt/charts/chartEx1.xml', 'READ', 'chartex', ['waterfall'], 'NONE'))
        self.assertEqual(unit['title'], 'CX-TITLE Daily order backlog bridge')
        self.assertEqual(unit['series'][0]['values'], ['10000', '2500', '-500', '12000'])
        self.assertEqual(unit['series'][0]['formatted_values'], ['10,000', '2,500', '-500', '12,000'])
        inventory = slide_inventory(DECK)['slides'][21]
        self.assertEqual((inventory['charts_read'], inventory['chart_status']), (1, ['READ']))
        self.assertNotIn('chart', inventory['not_extracted'])
        # The chart never leaks into the shape text of the slide.
        self.assertNotIn('cx-title', extract_slide_text(DECK)[21])

    def test_hierarchical_categories_size_values_and_rich_title(self):
        data = ('<cx:data id="0"><cx:strDim type="cat"><cx:f>A</cx:f>' + level(['Leaf a', 'Leaf b', 'Leaf c'])
                + level(['North', None, 'South']) + '</cx:strDim><cx:numDim type="size"><cx:f>B</cx:f>'
                + level(['10', '20', '30'], '0') + '</cx:numDim></cx:data>')
        title = '<cx:title><cx:tx><cx:rich><a:bodyPr/><a:p><a:r><a:t>Spend</a:t></a:r></a:p><a:p><a:r><a:t>tree</a:t></a:r></a:p></cx:rich></cx:tx></cx:title>'
        axes = '<cx:axis id="0"><cx:valScaling/><cx:title><cx:tx><cx:txData><cx:v>EUR</cx:v></cx:txData></cx:tx></cx:title></cx:axis>'
        status, fields = parse_chart(chartex(data, cx_series('treemap', 'Cost'), title, axes))
        self.assertEqual(status, 'READ')
        self.assertEqual(fields['title'], 'Spend tree')
        self.assertEqual(fields['axis_titles'], [{'axis': 'valAx', 'title': 'EUR'}])
        self.assertEqual(fields['series'][0]['categories'], ['North / Leaf a', 'Leaf b', 'South / Leaf c'])
        self.assertEqual(chart_text({'status': status, **fields}),
                         'chart: spend tree | axis: eur | cost: north / leaf a=10; leaf b=20; south / leaf c=30')

    def test_histogram_without_categories_and_several_types(self):
        data = ('<cx:data id="0"><cx:numDim type="val">' + level(['1', '2']) + '</cx:numDim></cx:data>'
                '<cx:data id="1"><cx:strDim type="cat">' + level(['a', 'b']) + '</cx:strDim><cx:numDim type="val">'
                + level(['0.1', '0.2'], '0%') + '</cx:numDim></cx:data>')
        status, fields = parse_chart(chartex(data, cx_series('clusteredColumn', 'H') + cx_series('paretoLine', 'P', '1')))
        self.assertEqual(status, 'READ')
        self.assertEqual(fields['chart_types'], ['clusteredColumn', 'paretoLine'])
        self.assertEqual(chart_text({'status': status, **fields}), 'chart | h: 1; 2 | p: a=0.1 (10%); b=0.2 (20%)')

    def test_statuses_like_classic_charts(self):
        only_formula = '<cx:data id="0"><cx:numDim type="val"><cx:f>Sheet1!$B$2:$B$5</cx:f></cx:numDim></cx:data>'
        self.assertEqual(parse_chart(chartex(only_formula, cx_series('funnel'))), ('CHART_CACHE_MISSING', {}))
        values = '<cx:data id="0"><cx:numDim type="val">' + level(['1']) + '</cx:numDim></cx:data>'
        self.assertEqual(parse_chart(chartex(values, cx_series('funnel', data_id='9'))), ('CHART_CACHE_MISSING', {}))
        name_without_cache = '<cx:series layoutId="funnel"><cx:tx><cx:txData><cx:f>S!$B$1</cx:f></cx:txData></cx:tx><cx:dataId val="0"/></cx:series>'
        self.assertEqual(parse_chart(chartex(values, name_without_cache)), ('CHART_CACHE_MISSING', {}))
        no_values = '<cx:data id="0"><cx:strDim type="cat">' + level(['a']) + '</cx:strDim></cx:data>'
        self.assertEqual(parse_chart(chartex(no_values, cx_series('boxWhisker'))), ('CHART_CACHE_MISSING', {}))
        self.assertEqual(parse_chart(chartex(values, '')), ('CHART_UNREADABLE', {}))
        self.assertEqual(parse_chart(f'<cx:chartSpace xmlns:cx="{CX}"/>'.encode()), ('CHART_UNREADABLE', {}))
        many = '<cx:data id="0"><cx:numDim type="val"><cx:lvl ptCount="999999"/></cx:numDim></cx:data>'
        self.assertEqual(parse_chart(chartex(many, cx_series('sunburst'))), ('CHART_TOO_LARGE_NOT_READ', {}))

    def test_unreadable_chartex_is_a_gap_and_deck_still_read(self):
        deck = self.variant('cx-missing.pptx', lambda m: m.__setitem__('ppt/charts/chartEx1.xml', chartex(
            '<cx:data id="0"><cx:numDim type="val"><cx:f>B</cx:f></cx:numDim></cx:data>', cx_series('waterfall'))))
        self.assertEqual([u['status'] for u in chart_units(deck)], ['READ', 'CHART_CACHE_MISSING', 'READ'])
        gaps = {row['slide']: row for row in inventory_gaps(slide_inventory(deck))}
        self.assertEqual(gaps[21]['chart_status'], ['CHART_CACHE_MISSING'])
        self.assertEqual(gaps[21]['not_extracted'], {'chart': 1, 'speaker_notes': 1})
        self.assertEqual(extract_slide_text(deck), extract_slide_text(DECK))
        deck = self.variant('cx-nopart.pptx', lambda m: m.pop('ppt/charts/chartEx1.xml'))
        self.assertEqual([u['status'] for u in chart_units(deck)], ['READ', 'CHART_PART_MISSING', 'READ'])

    def test_docx_chartex(self):
        path = self.root / 'design.docx'
        cx = chartex('<cx:data id="0"><cx:strDim type="cat">' + level(['Lead', 'Won']) + '</cx:strDim><cx:numDim type="val">'
                     + level(['200', '50']) + '</cx:numDim></cx:data>', cx_series('funnel', 'Pipeline'))
        body = (f'<w:p><w:r><w:t>Intro</w:t></w:r></w:p><w:p><w:r><mc:AlternateContent '
                'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"><mc:Choice Requires="cx1">'
                f'<w:drawing><a:graphic><a:graphicData uri="{CX}"><cx:chart xmlns:cx="{CX}" r:id="rIdX"/></a:graphicData>'
                '</a:graphic></w:drawing></mc:Choice><mc:Fallback/></mc:AlternateContent></w:r></w:p>')
        with ZipFile(path, 'w', ZIP_STORED) as z:
            z.writestr('[Content_Types].xml', '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
            z.writestr('word/_rels/document.xml.rels', '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                       '<Relationship Id="rIdX" Type="http://schemas.microsoft.com/office/2014/relationships/chartEx" '
                       'Target="charts/chartEx1.xml"/></Relationships>')
            z.writestr('word/document.xml', f'<w:document xmlns:w="{W}" xmlns:a="{A}" xmlns:r="{R}"><w:body>{body}</w:body></w:document>')
            z.writestr('word/charts/chartEx1.xml', cx)
        units = chart_units(path)
        self.assertEqual([(u['location'], u['status'], u.get('kind')) for u in units],
                         [({'section': 1, 'paragraph': 2}, 'READ', 'chartex')])
        texts = {u['number']: u['text'] for u in index_document(path)['units']}
        self.assertEqual(texts[1], 'intro [chart] chart | pipeline: lead=200; won=50')


# ------------------------------------------------------------------------------------- text warnings

def textbox(shape_id, text, x=914400, y=914400, cx=3000000, cy=400000, run='', hidden=False, sp='', body=''):
    flag = ' hidden="1"' if hidden else ''
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{shape_id}" name="Probe {shape_id}"{flag}/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>{sp}</p:spPr>'
            f'<p:txBody><a:bodyPr>{body}</a:bodyPr><a:lstStyle/><a:p><a:r><a:rPr lang="en-US"{run}</a:r></a:p></p:txBody></p:sp>'
            ).replace('{TEXT}', text)


def run_props(attrs='', fill=''):
    return f'{attrs}>{fill}</a:rPr><a:t>{{TEXT}}</a:t>'


def solid(hex_value):
    return f'<a:solidFill><a:srgbClr val="{hex_value}"/></a:solidFill>'


class TextWarningTests(Variants):
    def warnings(self, deck, slide=3):
        return [(w['kind'], w['shape'], w['text']) for w in slide_inventory(deck)['slides'][slide].get('text_warnings', [])]

    def test_each_kind_is_reported_and_text_stays_quotable(self):
        shapes = (textbox(201, 'PROBE-OFF beyond the right edge', x=14 * 914400, run=run_props())
                  + textbox(202, 'PROBE-HIDDEN shape', hidden=True, run=run_props())
                  + textbox(203, 'PROBE-NOFILL text', run=run_props(fill='<a:noFill/>'))
                  + textbox(204, 'PROBE-WHITE text', run=run_props(fill=solid('FFFFFF')))
                  + textbox(205, 'PROBE-TINY text', run=run_props(' sz="100"'))
                  + textbox(206, 'PROBE-SCALED text', run=run_props(' sz="600"'), body='<a:normAutofit fontScale="25000"/>')
                  + textbox(207, 'PROBE-ALPHA text', run=run_props(fill='<a:solidFill><a:srgbClr val="000000"><a:alpha val="0"/></a:srgbClr></a:solidFill>'))
                  + textbox(208, 'PROBE-ON-FILL text', run=run_props(fill=solid('1F4E79')), sp=solid('1F4E79')))
        deck = self.with_shapes('kinds.pptx', shapes)
        self.assertEqual(self.warnings(deck), [
            ('text_off_slide', 'Probe 201', 'probe-off beyond the right edge'),
            ('text_hidden_shape', 'Probe 202', 'probe-hidden shape'),
            ('text_invisible_color', 'Probe 203', 'probe-nofill text'),
            ('text_invisible_color', 'Probe 204', 'probe-white text'),
            ('text_tiny_font', 'Probe 205', 'probe-tiny text'),
            ('text_tiny_font', 'Probe 206', 'probe-scaled text'),
            ('text_invisible_color', 'Probe 207', 'probe-alpha text'),
            ('text_invisible_color', 'Probe 208', 'probe-on-fill text')])
        text = extract_slide_text(deck)[3]
        for marker in ('probe-off', 'probe-hidden', 'probe-nofill', 'probe-white', 'probe-tiny', 'probe-alpha', 'probe-on-fill'):
            self.assertIn(marker, text)
        row = {r['slide']: r for r in inventory_gaps(slide_inventory(deck))}[3]
        self.assertEqual(row['not_extracted'], {})
        self.assertEqual(len(row['text_warnings']), 8)
        result = preview({'name': 'source.pptx', 'content_base64': base64.b64encode(deck.read_bytes()).decode('ascii')})
        self.assertEqual(result['slides'][2]['text_warnings'], {'text_hidden_shape': 1, 'text_invisible_color': 4,
                                                                 'text_off_slide': 1, 'text_tiny_font': 2})

    def test_visible_or_unresolvable_text_is_not_flagged(self):
        shapes = (textbox(301, 'VISIBLE dark text', run=run_props(fill=solid('1F1F1F')))
                  + textbox(302, 'PARTLY off the slide', x=12 * 914400, cx=3 * 914400, run=run_props())
                  + textbox(303, 'MODIFIED white', run=run_props(fill='<a:solidFill><a:schemeClr val="bg1"><a:lumMod val="50000"/></a:schemeClr></a:solidFill>'))
                  + textbox(304, 'GRADIENT fill shape', run=run_props(fill=solid('FFFFFF')),
                            sp='<a:gradFill><a:gsLst><a:gs pos="0"><a:srgbClr val="000000"/></a:gs></a:gsLst></a:gradFill>')
                  + textbox(305, 'TWO POINT font', run=run_props(' sz="200"'))
                  + textbox(306, 'WHITE on dark fill', run=run_props(fill=solid('FFFFFF')), sp=solid('000000')))
        self.assertEqual(self.warnings(self.with_shapes('visible.pptx', shapes)), [])

    def test_scheme_colours_resolve_through_the_theme(self):
        shape = textbox(401, 'SCHEME bg1 text', run=run_props(fill='<a:solidFill><a:schemeClr val="bg1"/></a:solidFill>'))
        self.assertEqual(self.warnings(self.with_shapes('scheme.pptx', shape)),
                         [('text_invisible_color', 'Probe 401', 'scheme bg1 text')])
        # Without the theme part the scheme colour and the background cannot be resolved: not flagged.
        def drop_theme(members):
            members[AGENDA] = members[AGENDA].replace(b'</p:spTree>', shape.encode() + b'</p:spTree>', 1)
            members.pop('ppt/theme/theme1.xml')
        self.assertEqual(self.warnings(self.variant('no-theme.pptx', drop_theme)), [])

    def test_slide_background_is_used_and_unresolvable_background_is_not(self):
        dark_bg = b'<p:bg><p:bgPr><a:solidFill><a:srgbClr val="000000"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>'
        shapes = (textbox(501, 'BLACK on black slide', run=run_props(fill=solid('000000')))
                  + textbox(502, 'WHITE on black slide', run=run_props(fill=solid('FFFFFF'))))

        def background(fill):
            def change(members):
                xml = members[AGENDA].replace(b'</p:spTree>', shapes.encode() + b'</p:spTree>', 1)
                members[AGENDA] = xml.replace(b'<p:cSld>', b'<p:cSld>' + fill, 1)
            return change
        self.assertEqual(self.warnings(self.variant('dark.pptx', background(dark_bg))),
                         [('text_invisible_color', 'Probe 501', 'black on black slide')])
        picture_bg = b'<p:bg><p:bgPr><a:blipFill><a:blip/></a:blipFill><a:effectLst/></p:bgPr></p:bg>'
        self.assertEqual(self.warnings(self.variant('picture-bg.pptx', background(picture_bg))), [])

    def test_group_transforms_are_applied(self):
        inner = textbox(601, 'GROUPED child', x=100, y=100, cx=50, cy=50, run=run_props())

        def group(off_x, ch_off_x, hidden=False):
            flag = ' hidden="1"' if hidden else ''
            return (f'<p:grpSp><p:nvGrpSpPr><p:cNvPr id="600" name="Group 600"{flag}/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
                    f'<p:grpSpPr><a:xfrm><a:off x="{off_x}" y="914400"/><a:ext cx="914400" cy="914400"/>'
                    f'<a:chOff x="{ch_off_x}" y="0"/><a:chExt cx="200" cy="200"/></a:xfrm></p:grpSpPr>{inner}</p:grpSp>')
        # Child at x=100 in a 200-wide child space mapped to 914400 EMU: lands at off + 457200.
        self.assertEqual(self.warnings(self.with_shapes('g-in.pptx', group(914400, 0))), [])
        self.assertEqual(self.warnings(self.with_shapes('g-out.pptx', group(12192000 - 100000, 0))),
                         [('text_off_slide', 'Probe 601', 'grouped child')])
        # Child coordinates far outside, but the group maps them back onto the slide: not flagged.
        far = inner.replace('<a:off x="100" y="100"/>', '<a:off x="90000100" y="100"/>')
        moved = group(914400, 90000000).replace(inner, far)
        self.assertEqual(self.warnings(self.with_shapes('g-far.pptx', moved)), [])
        self.assertEqual(self.warnings(self.with_shapes('g-hidden.pptx', group(914400, 0, hidden=True))),
                         [('text_hidden_shape', 'Probe 601', 'grouped child')])

    def test_table_cells(self):
        frame = ('<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="701" name="Table 701"/><p:cNvGraphicFramePr/><p:nvPr/>'
                 '</p:nvGraphicFramePr><p:xfrm><a:off x="914400" y="914400"/><a:ext cx="3000000" cy="400000"/></p:xfrm>'
                 '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table"><a:tbl><a:tblGrid>'
                 '<a:gridCol w="3000000"/></a:tblGrid><a:tr h="400000"><a:tc><a:txBody><a:bodyPr/><a:p><a:r><a:rPr lang="en-US">'
                 + solid('C00000') + '</a:rPr><a:t>CELL red on red</a:t></a:r></a:p></a:txBody><a:tcPr>' + solid('C00000')
                 + '</a:tcPr></a:tc></a:tr><a:tr h="400000"><a:tc><a:txBody><a:bodyPr/><a:p><a:r><a:rPr lang="en-US">'
                 + solid('FFFFFF') + '</a:rPr><a:t>CELL white on table style</a:t></a:r></a:p></a:txBody><a:tcPr/></a:tc></a:tr>'
                 '</a:tbl></a:graphicData></a:graphic></p:graphicFrame>')
        self.assertEqual(self.warnings(self.with_shapes('table.pptx', frame)),
                         [('text_invisible_color', 'Table 701', 'cell red on red')])

    def test_report_section_and_french(self):
        deck = self.with_shapes('report.pptx', textbox(801, 'PROBE-HIDDEN design note', hidden=True, run=run_props()))
        data = json.loads(ASSESSMENT.read_text(encoding='utf-8'))
        data['source_sha256'] = hashlib.sha256(deck.read_bytes()).hexdigest()
        base = next(c for c in data['claims'] if c['id'] == 'table-cell')
        data['claims'].append({**base, 'id': 'hidden-shape', 'attribute': 'hidden-shape',
                               'evidence': [{'slide': 3, 'kind': 'text', 'quote': 'PROBE-HIDDEN design note'}]})
        result = analyze(data, deck)
        self.assertEqual(next(c for c in result['claims'] if c['id'] == 'hidden-shape')['evidence'][0]['status'], 'QUOTE_PRESENT')
        gaps = {'slides': inventory_gaps(slide_inventory(deck)), 'master_or_layout_text': []}
        report = render_report(result, gaps=gaps)
        self.assertIn('| 3 | text_hidden_shape (in a hidden shape) | Probe 801 | probe-hidden design note |', report)
        self.assertIn('Claims quoting such text: hidden-shape, off-slide-text, white-text.', report)
        with i18n.language('fr'):
            french = render_report(result, gaps=gaps)
        self.assertIn('## Texte probablement invisible sur la diapositive', french)
        self.assertIn('| 3 | text_hidden_shape (dans une forme masquée) | Probe 801 |', french)
        self.assertIn('Affirmations citant ce texte : hidden-shape, off-slide-text, white-text.', french)

    def test_only_warnings_render_no_gap_table(self):
        deck = self.with_shapes('only.pptx', textbox(901, 'PROBE alone', hidden=True, run=run_props()))
        result = analyze({**json.loads(ASSESSMENT.read_text(encoding='utf-8')),
                          'source_sha256': hashlib.sha256(deck.read_bytes()).hexdigest()}, deck)
        rows = [r for r in inventory_gaps(slide_inventory(deck)) if r['slide'] == 3]
        report = render_report(result, gaps={'slides': rows, 'master_or_layout_text': []})
        self.assertNotIn('## Source content not read by the intake', report)
        self.assertIn('## Text probably not visible on the slide', report)


class ExistingDecksTests(unittest.TestCase):
    def test_benchmark_and_demo_decks_get_no_warning_and_no_chart(self):
        self.assertEqual(len(EXISTING), 14)
        for deck in EXISTING:
            inventory = slide_inventory(deck)
            self.assertFalse(any('text_warnings' in s for s in inventory['slides'].values()), deck)
            self.assertEqual(inventory_gaps(inventory), [], deck)
            self.assertEqual(extract_chart_text(deck), {}, deck)

    def test_hidden_slide_marker_only_on_quotations_present_on_hidden_slides(self):
        result = analyze(json.loads(ASSESSMENT.read_text(encoding='utf-8')), DECK)
        marked = {c['id']: e for c in result['claims'] for e in c['evidence'] if 'on_hidden_slide' in e}
        self.assertEqual(list(marked), ['hidden-declaration'])
        self.assertIs(marked['hidden-declaration']['on_hidden_slide'], True)


if __name__ == '__main__':
    unittest.main()
