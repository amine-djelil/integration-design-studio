"""Deterministic builder of a SYNTHETIC but realistic design deck for the PPTX intake.

Every company, system, person and URL in the deck is FICTIONAL ("Northwind Cosmetics", "ERP-X",
"EventHub", "GateOne"). The deck reproduces what real General Design decks contain and what the
intake must not get wrong: text inside images, tables, speaker notes, grouped shapes, a chart,
hidden slides, master text, duplicated titles, very long lists, non-ASCII text, hyperlinks, split
formatting runs, a slide moved late in the deck, slides without text, and (v1.31) an Office 2016
``chartex`` waterfall chart, which python-pptx cannot create: its part is injected by ``CHARTEX_*`` below.

Requires python-pptx (and its xlsxwriter dependency, for the chart) only while regenerating; the
IAF runtime reads the result with the standard library. Output is byte-reproducible: fixed core
properties, fixed workbook creation date, archive rewritten with fixed member timestamps and no
compression (stored members do not depend on the zlib build). The PNG pictures use stored deflate
blocks and the embedded chart workbook is rewritten with stored members, so no byte depends on the
zlib build. The XML that python-pptx and xlsxwriter write can still change between their versions:
the SHA-256 pinned in tests/test_realistic_deck.py is the one produced with TOOLCHAIN below.

Usage: python tools/build_realistic_deck.py [--output DIR]   (default: examples/realistic_deck and
its packaged mirror iaf/fixtures/realistic_deck)
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import io
import json
import struct
import zlib
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

# Versions that produced the pinned deck (the XML they write can change between versions).
TOOLCHAIN = {'python-pptx': '1.0.2', 'xlsxwriter': '3.3.1'}

ROOT = Path(__file__).resolve().parents[1]
DESTINATIONS = (ROOT / 'examples' / 'realistic_deck', ROOT / 'iaf' / 'fixtures' / 'realistic_deck')
FIXED = dt.datetime(2026, 11, 1, 9, 0, 0)
ZIP_TIME = (2026, 11, 1, 9, 0, 0)

# ---------------------------------------------------------------- deterministic PNG with text in it
# 5x7 glyphs, enough for the text drawn inside the pictures. The intake must NOT read this text.
_GLYPHS = {
    'A': ('01110', '10001', '10001', '11111', '10001', '10001', '10001'),
    'B': ('11110', '10001', '10001', '11110', '10001', '10001', '11110'),
    'C': ('01110', '10001', '10000', '10000', '10000', '10001', '01110'),
    'D': ('11110', '10001', '10001', '10001', '10001', '10001', '11110'),
    'E': ('11111', '10000', '10000', '11110', '10000', '10000', '11111'),
    'G': ('01110', '10001', '10000', '10111', '10001', '10001', '01110'),
    'H': ('10001', '10001', '10001', '11111', '10001', '10001', '10001'),
    'I': ('01110', '00100', '00100', '00100', '00100', '00100', '01110'),
    'N': ('10001', '11001', '10101', '10011', '10001', '10001', '10001'),
    'O': ('01110', '10001', '10001', '10001', '10001', '10001', '01110'),
    'P': ('11110', '10001', '10001', '11110', '10000', '10000', '10000'),
    'R': ('11110', '10001', '10001', '11110', '10100', '10010', '10001'),
    'M': ('10001', '11011', '10101', '10101', '10001', '10001', '10001'),
    'S': ('01111', '10000', '10000', '01110', '00001', '00001', '11110'),
    'T': ('11111', '00100', '00100', '00100', '00100', '00100', '00100'),
    'U': ('10001', '10001', '10001', '10001', '10001', '10001', '01110'),
    'V': ('10001', '10001', '10001', '10001', '10001', '01010', '00100'),
    'W': ('10001', '10001', '10001', '10101', '10101', '10101', '01010'),
    'X': ('10001', '10001', '01010', '00100', '01010', '10001', '10001'),
    'Y': ('10001', '10001', '01010', '00100', '00100', '00100', '00100'),
    '2': ('01110', '10001', '00001', '00010', '00100', '01000', '11111'),
    '-': ('00000', '00000', '00000', '11111', '00000', '00000', '00000'),
    '>': ('10000', '01000', '00100', '00010', '00100', '01000', '10000'),
    ' ': ('00000',) * 7,
}


def png_with_text(lines, scale=6, border=8):
    """Black-on-white RGB PNG rendering ``lines`` with the 5x7 font (stdlib only, deterministic)."""
    width = max(len(x) for x in lines) * 6 * scale + 2 * border
    height = len(lines) * 9 * scale + 2 * border
    pixels = [[255] * width for _ in range(height)]
    for row, line in enumerate(lines):
        for col, char in enumerate(line):
            glyph = _GLYPHS[char]
            for gy, bits in enumerate(glyph):
                for gx, bit in enumerate(bits):
                    if bit == '1':
                        for dy in range(scale):
                            for dx in range(scale):
                                pixels[border + (row * 9 + gy) * scale + dy][border + (col * 6 + gx) * scale + dx] = 0
    raw = b''.join(b'\x00' + bytes(v for p in line for v in (p, p, p)) for line in pixels)

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', stored_zlib(raw)) + chunk(b'IEND', b''))


def stored_zlib(data):
    """zlib stream made of uncompressed (stored) deflate blocks: identical bytes on every zlib build."""
    out = bytearray(b'\x78\x01')
    for start in range(0, len(data), 65535):
        block = data[start:start + 65535]
        final = 1 if start + 65535 >= len(data) else 0
        out += bytes([final]) + struct.pack('<HH', len(block), len(block) ^ 0xffff) + block
    if not data:
        out += b'\x01\x00\x00\xff\xff'
    return bytes(out + struct.pack('>I', zlib.adler32(data) & 0xffffffff))


def stored_zip(data):
    """Rewrite an embedded OOXML package (the chart workbook) with stored members and fixed times."""
    buffer = io.BytesIO()
    with ZipFile(io.BytesIO(data)) as source, ZipFile(buffer, 'w', ZIP_STORED) as target:
        for info in source.infolist():
            member = ZipInfo(info.filename, ZIP_TIME)
            member.compress_type = ZIP_STORED
            member.external_attr = 0o600 << 16
            member.create_system = 3  # Unix, on every OS (zipfile defaults to 0 on Windows)
            target.writestr(member, source.read(info.filename))
    return buffer.getvalue()


def png_logo():
    """A tiny 'logo' with no text at all (decorative picture)."""
    return png_with_text([' '], scale=2, border=6)


# ---------------------------------------------------------------- deck content (all fictional)

# v1.31: a minimal Office 2016 chartex part (waterfall), injected after python-pptx saved the deck, on
# slide 21 (part slide20.xml). Its data is cached in cx:chartData (strDim/numDim, lvl/pt) with a
# '#,##0' format code, so the intake reads both the raw values and their display text. No workbook.
CHARTEX_SLIDE = 'ppt/slides/slide20.xml'
CHARTEX_PART = 'ppt/charts/chartEx1.xml'
CHARTEX_REL = ('<Relationship Id="rIdCx1" Type="http://schemas.microsoft.com/office/2014/relationships/chartEx" '
               'Target="../charts/chartEx1.xml"/>')
CHARTEX_TYPE = '<Override PartName="/ppt/charts/chartEx1.xml" ContentType="application/vnd.ms-office.chartex+xml"/>'
CHARTEX_FRAME = (
    '<mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006">'
    '<mc:Choice xmlns:cx1="http://schemas.microsoft.com/office/drawing/2015/9/8/chartex" Requires="cx1">'
    '<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="50" name="Waterfall chart"/><p:cNvGraphicFramePr/><p:nvPr/>'
    '</p:nvGraphicFramePr><p:xfrm><a:off x="6400800" y="3200400"/><a:ext cx="4572000" cy="3017520"/></p:xfrm>'
    '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/drawing/2014/chartex">'
    '<cx:chart xmlns:cx="http://schemas.microsoft.com/office/drawing/2014/chartex" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:id="rIdCx1"/>'
    '</a:graphicData></a:graphic></p:graphicFrame></mc:Choice>'
    '<mc:Fallback><p:sp><p:nvSpPr><p:cNvPr id="50" name="Waterfall chart"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
    '<p:spPr><a:xfrm><a:off x="6400800" y="3200400"/><a:ext cx="4572000" cy="3017520"/></a:xfrm>'
    '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:sp></mc:Fallback></mc:AlternateContent>')
_CX_POINTS = (('CX-CATEGORY opening backlog', '10000'), ('CX-CATEGORY new orders', '2500'),
              ('CX-CATEGORY cancelled', '-500'), ('CX-CATEGORY closing backlog', '12000'))
CHARTEX_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<cx:chartSpace xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
    'xmlns:cx="http://schemas.microsoft.com/office/drawing/2014/chartex">'
    '<cx:chartData><cx:data id="0">'
    '<cx:strDim type="cat"><cx:f>Sheet1!$A$2:$A$5</cx:f><cx:lvl ptCount="4">'
    + ''.join(f'<cx:pt idx="{i}">{c}</cx:pt>' for i, (c, _v) in enumerate(_CX_POINTS)) + '</cx:lvl></cx:strDim>'
    '<cx:numDim type="val"><cx:f>Sheet1!$B$2:$B$5</cx:f><cx:lvl ptCount="4" formatCode="#,##0">'
    + ''.join(f'<cx:pt idx="{i}">{v}</cx:pt>' for i, (_c, v) in enumerate(_CX_POINTS)) + '</cx:lvl></cx:numDim>'
    '</cx:data></cx:chartData>'
    '<cx:chart><cx:title pos="t" align="ctr" overlay="0"><cx:tx><cx:txData><cx:v>CX-TITLE Daily order backlog bridge</cx:v>'
    '</cx:txData></cx:tx></cx:title><cx:plotArea><cx:plotAreaRegion>'
    '<cx:series layoutId="waterfall" uniqueId="{00000000-0000-0000-0000-000000000001}">'
    '<cx:tx><cx:txData><cx:f>Sheet1!$B$1</cx:f><cx:v>CX-SERIES orders</cx:v></cx:txData></cx:tx>'
    '<cx:dataId val="0"/><cx:layoutPr><cx:subtotals><cx:idx val="0"/><cx:idx val="3"/></cx:subtotals></cx:layoutPr>'
    '</cx:series></cx:plotAreaRegion><cx:axis id="0"><cx:catScaling gapWidth="0.5"/></cx:axis>'
    '<cx:axis id="1"><cx:valScaling/><cx:majorGridlines/></cx:axis></cx:plotArea></cx:chart></cx:chartSpace>')


def inject_chartex(name, body):
    """Add the chartex part's frame, relationship and content type to the members python-pptx wrote."""
    if name == CHARTEX_SLIDE:
        return body.replace(b'</p:spTree>', CHARTEX_FRAME.encode() + b'</p:spTree>', 1)
    if name == 'ppt/slides/_rels/slide20.xml.rels':
        return body.replace(b'</Relationships>', CHARTEX_REL.encode() + b'</Relationships>', 1)
    if name == '[Content_Types].xml':
        return body.replace(b'</Types>', CHARTEX_TYPE.encode() + b'</Types>', 1)
    return body


LONG_BULLETS = [f'Rule {n:03d}: EventHub topic nw.orders.v{1 + n % 3} keeps partition key order_id for consumer group cg-{n:03d}'
                for n in range(1, 121)]
MASTER_TEXT = 'Northwind Cosmetics - SYNTHETIC deck - master footer text'
LAYOUT_TEXT = 'LAYOUT BANNER: Draft for review (synthetic)'


def build(path):
    import pptx.chart.xlsx as chart_xlsx
    from pptx import Presentation
    from pptx.chart.data import CategoryChartData
    from pptx.dml.color import RGBColor
    from pptx.enum.chart import XL_CHART_TYPE
    from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
    from pptx.oxml import parse_xml
    from pptx.util import Inches, Pt

    class FixedWorkbook(chart_xlsx.Workbook):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.set_properties({'created': FIXED})
    chart_xlsx.Workbook = FixedWorkbook

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    blank, title_only, title_content = prs.slide_layouts[6], prs.slide_layouts[5], prs.slide_layouts[1]
    ns = 'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'

    def own_textbox(shape_id, text, top):
        return parse_xml(f'<p:sp {ns}><p:nvSpPr><p:cNvPr id="{shape_id}" name="Own text {shape_id}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
                         f'<p:spPr><a:xfrm><a:off x="457200" y="{top}"/><a:ext cx="8000000" cy="300000"/></a:xfrm>'
                         f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr><p:txBody><a:bodyPr/><a:lstStyle/>'
                         f'<a:p><a:r><a:rPr lang="en-US" sz="1000"/><a:t>{text}</a:t></a:r></a:p></p:txBody></p:sp>')
    # Trap: master and layout text outside placeholders (shown on slides, never extracted).
    prs.slide_master.shapes._spTree.append(own_textbox(900, MASTER_TEXT, 6700000))
    title_only.shapes._spTree.append(own_textbox(901, LAYOUT_TEXT, 100000))

    def textbox(slide, text, left=0.7, top=1.5, width=11.9, height=5.0, size=18):
        frame = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height)).text_frame
        frame.word_wrap = True
        lines = text if isinstance(text, list) else [text]
        frame.text = lines[0]
        for line in lines[1:]:
            frame.add_paragraph().text = line
        for p in frame.paragraphs:
            p.font.size = Pt(size)
        return frame

    def picture(slide, png, left, top, width, alt=''):
        # python-pptx writes the image file name as alt text; real alt text is set explicitly or left empty.
        shape = slide.shapes.add_picture(io.BytesIO(png), Inches(left), Inches(top), Inches(width))
        shape._element.nvPicPr.cNvPr.set('descr', alt)
        return shape

    def titled(title, layout=None):
        slide = prs.slides.add_slide(layout or title_only)
        slide.shapes.title.text = title
        return slide

    notes_later = []
    # 1 cover
    s = titled('Northwind Cosmetics - Order-to-Cash integration General Design')
    textbox(s, ['SYNTHETIC - NOT AN ENTERPRISE SOURCE', 'Fictional company, systems and people', 'Version 0.9 - 2026-11-01'])
    # 2 agenda
    s = titled('Agenda')
    textbox(s, ['Context and scope', 'Interface inventory', 'Event distribution on EventHub', 'Error handling', 'Appendix'])
    # 3 table (must be extracted cell by cell)
    s = titled('Interface inventory')
    rows = [('ID', 'Source -> Target', 'Object', 'Pattern'),
            ('INT-101', 'WebShop -> ERP-X', 'Sales order', 'Request-Reply via GateOne'),
            ('INT-102', 'ERP-X -> EventHub', 'Order status', 'Publish-Subscribe'),
            ('INT-103', 'EventHub -> WMS-North', 'Delivery request', 'Event consumer'),
            ('INT-104', 'ERP-X -> BankLink', 'Payment file', 'Managed file transfer')]
    table = s.shapes.add_table(len(rows), 4, Inches(0.7), Inches(1.5), Inches(11.9), Inches(3)).table
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            table.cell(r, c).text = value
    # 4 speaker notes (notes created later, out of order, to test notes attribution)
    s = titled('Acknowledgement semantics')
    textbox(s, ['GateOne returns HTTP 202 when the order is queued, not when ERP-X has committed it.'])
    notes_later.append((s, 'NOTES-ONLY: the retry budget is 5 attempts with exponential backoff; '
                           'this sentence exists only in the speaker notes of the acknowledgement slide.'))
    # 5 grouped shapes, nested group
    s = titled('Logical view (grouped shapes)')
    group = s.shapes.add_group_shape()
    group.shapes.add_textbox(Inches(0.7), Inches(2), Inches(3), Inches(1)).text_frame.text = 'GROUP: WebShop channel'
    inner = group.shapes.add_group_shape()
    inner.shapes.add_textbox(Inches(4.5), Inches(2), Inches(3), Inches(1)).text_frame.text = 'NESTED GROUP: GateOne API gateway'
    inner.shapes.add_textbox(Inches(8.5), Inches(2), Inches(3), Inches(1)).text_frame.text = 'NESTED GROUP: ERP-X order service'
    # 6 SmartArt-like process: chevrons and connectors inside a group
    s = titled('Order flow (SmartArt-like process)')
    group = s.shapes.add_group_shape()
    for i, step in enumerate(('Validate', 'Enrich', 'Route', 'Deliver')):
        shape = group.shapes.add_shape(MSO_SHAPE.CHEVRON, Inches(0.7 + i * 3), Inches(3), Inches(2.8), Inches(1.2))
        shape.text_frame.text = f'STEP {i + 1}: {step}'
    connector = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(1), Inches(5), Inches(12), Inches(5))
    connector.name = 'Arrow without text'
    # 7 chart (title, categories and values NOT extracted)
    s = titled('Order volume per region')
    data = CategoryChartData()
    data.categories = ['CHART-CATEGORY North', 'CHART-CATEGORY South', 'CHART-CATEGORY East']
    data.add_series('CHART-SERIES orders per day', (12000, 8500, 4300))
    chart = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1), Inches(1.5), Inches(11), Inches(5.5), data).chart
    chart.has_title = True
    chart.chart_title.text_frame.text = 'CHART-TITLE Peak 12000 orders per day'
    # 8 hidden slide (extracted, must be flagged hidden)
    s = titled('Deprecated option (hidden slide)')
    textbox(s, ['HIDDEN: nightly FTP fallback from ERP-X to WMS-North was discarded in October.'])
    s._element.set('show', '0')
    # 9 text inside an image (screenshot of a diagram)
    s = titled('Target architecture (screenshot)')
    picture(s, png_with_text(['ERP-X -> EVENTHUB', 'TOPIC ORDERS V2']), 1, 1.6, 8)
    # 10 picture with alt text only
    s = titled('Deployment view (picture with alt text)')
    picture(s, png_with_text(['WMS-NORTH', 'GATEONE']), 1, 1.6, 6, alt='ALT-TEXT: WMS-North polls GateOne every 5 minutes')
    # 11, 12 duplicated titles
    s = titled('Error handling')
    textbox(s, ['DUPLICATE-TITLE-A: functional errors go to the business error queue nw.orders.dlq'])
    s = titled('Error handling')
    textbox(s, ['DUPLICATE-TITLE-B: technical errors are retried by GateOne, then alerted'])
    # 13 very long bullet list (> 6000 characters)
    s = titled('Topic and consumer group rules')
    textbox(s, LONG_BULLETS, top=1.2, height=6, size=6)
    # 14 non-ASCII
    s = titled('Glossaire / Glossar / 术语表')
    textbox(s, ['Réception de commande: accusé de réception fonctionnel',
                'Übertragung: Größe der Nachricht ≤ 256 KB',
                '订单状态 (order status) 由 ERP-X 发布',
                'Status ✅ validated, ⚠️ to confirm, 🚀 go-live',
                'NFKC: ﬁle transfer over ＳＦＴＰ'])
    # 15 hyperlinks (text extracted, URL not)
    s = titled('References')
    frame = textbox(s, ['See the fictional pattern catalogue:'])
    run = frame.add_paragraph().add_run()
    run.text = 'HYPERLINK-TEXT Northwind pattern catalogue'
    run.hyperlink.address = 'https://patterns.northwind.example/catalogue'
    # 16 decorative picture only, no text
    s = prs.slides.add_slide(blank)
    picture(s, png_logo(), 5, 3, 2)
    # 17 completely blank slide
    prs.slides.add_slide(blank)
    # 18 split formatting runs inside one word
    s = titled('Event backbone')
    frame = textbox(s, [''])
    paragraph = frame.paragraphs[0]
    for text, bold in (('Orders are published on Event', True), ('Hub', False), (' topic nw.orders.v2 by ERP-', True), ('X', False)):
        run = paragraph.add_run()
        run.text = text
        run.font.bold = bold
    # 19 line breaks inside one paragraph
    s = titled('Ownership')
    frame = textbox(s, ['Owner: Order Management team\vBackup: Integration Platform team'])
    # 20 slide-number field and notes (v1.31: plus the injected chartex waterfall, see CHARTEX_*)
    s = titled('Volumes')
    frame = textbox(s, ['Average 10000 orders per day, peak 12000 orders per day'])
    field = parse_xml(f'<a:fld {ns} id="{{11111111-2222-3333-4444-555555555555}}" type="slidenum"><a:rPr lang="en-US"/><a:t>20</a:t></a:fld>')
    frame.add_paragraph()._p.append(field)
    notes_later.insert(0, (s, 'NOTES-ONLY: volumes measured on the fictional 2025 peak week.'))
    # 21 table with merged and empty cells
    s = titled('Responsibility matrix')
    table = s.shapes.add_table(3, 3, Inches(0.7), Inches(1.5), Inches(11.9), Inches(2.5)).table
    table.cell(0, 0).text = 'Activity'
    table.cell(0, 1).text = 'MERGED-HEADER Responsible and accountable'
    table.cell(0, 1).merge(table.cell(0, 2))
    table.cell(1, 0).text = 'Replay of failed orders'
    table.cell(1, 1).text = 'Integration Platform team'
    table.cell(2, 0).text = 'Master data fixes'
    # 22 empty placeholder from a layout (prompt text is not slide text)
    s = prs.slides.add_slide(title_content)
    s.shapes.title.text = 'Open points'
    # 23 text placed outside the slide area (extracted although nobody sees it)
    s = titled('Security')
    textbox(s, ['Client credentials flow on GateOne, secrets in the fictional vault'])
    textbox(s, ['OFF-SLIDE: legacy basic auth still enabled on INT-104'], left=14.5, top=1, width=4, height=1)
    # 24 white-on-white text (extracted although invisible)
    s = titled('Monitoring')
    textbox(s, ['Consumer lag alert above 5000 messages'])
    frame = textbox(s, ['INVISIBLE: white text, no SLA agreed yet'], top=5, height=1)
    frame.paragraphs[0].font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    # 25 shapes with labels and an arrow
    s = titled('Sequence (shapes)')
    for i, label in enumerate(('SHAPE: WebShop', 'SHAPE: GateOne', 'SHAPE: ERP-X')):
        s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.7 + i * 4.2), Inches(2.5), Inches(3.5), Inches(1.2)).text_frame.text = label
    s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(4), Inches(4.5), Inches(2), Inches(0.6))
    # 26 chart next to a table
    s = titled('Latency budget')
    table = s.shapes.add_table(2, 2, Inches(0.7), Inches(1.5), Inches(5), Inches(1.2)).table
    for r, (hop, budget) in enumerate((('Hop', 'Budget'), ('GateOne to ERP-X', '800 ms'))):
        table.cell(r, 0).text, table.cell(r, 1).text = hop, budget
    data = CategoryChartData()
    data.categories = ['p50', 'p95']
    data.add_series('CHART-SERIES latency ms', (220, 780))
    s.shapes.add_chart(XL_CHART_TYPE.LINE, Inches(6.5), Inches(1.5), Inches(6), Inches(4), data)
    # 27 decision-style declarations (used by the assessment)
    s = titled('Design declarations')
    textbox(s, ['INT-101 | response-semantics | received_not_committed | boundary=gateone-erp',
                'INT-102 | delivery-pattern | publish_subscribe | boundary=erp-eventhub',
                'INT-103 | idempotency-key | order_id | boundary=eventhub-wms'])
    # 28 section header
    s = titled('Appendix')
    # 29 glossary table with CJK
    s = titled('Glossary table')
    table = s.shapes.add_table(3, 2, Inches(0.7), Inches(1.5), Inches(11.9), Inches(2)).table
    for r, (term, meaning) in enumerate((('Term', 'Meaning'), ('死信队列', 'dead-letter queue'), ('Größe', 'size'))):
        table.cell(r, 0).text, table.cell(r, 1).text = term, meaning
    # 30 second hidden slide with a declaration contradicting slide 27
    s = titled('Old decision (hidden)')
    textbox(s, ['HIDDEN-DECLARATION: INT-102 used point-to-point queues in version 0.3'])
    s._element.set('show', '0')
    # 31 picture plus text on the same slide
    s = titled('Runbook excerpt')
    textbox(s, ['Restart procedure is shown in the screenshot below.'], height=1)
    picture(s, png_with_text(['RESTART WMS-NORTH']), 1, 3, 6)
    # 32 closing
    s = titled('Questions')
    textbox(s, ['Thank you - fictional contact: architecture@northwind.example'])
    # 33 executive summary, authored last, moved to position 2 (part file name != slide number)
    s = titled('Executive summary (moved)')
    textbox(s, ['MOVED-SLIDE: this summary was added last and moved to position 2 of the deck.'])
    slide_list = prs.slides._sldIdLst
    moved = list(slide_list)[-1]
    slide_list.remove(moved)
    slide_list.insert(1, moved)
    # Notes created out of slide order: notesSlide1.xml belongs to slide 21 (was 20), notesSlide2 to slide 5.
    for slide, text in notes_later:
        slide.notes_slide.notes_text_frame.text = text

    core = prs.core_properties
    core.title = 'Northwind Cosmetics - Order-to-Cash General Design (SYNTHETIC)'
    core.author = core.last_modified_by = 'Fictional architect'
    core.created = core.modified = core.last_printed = FIXED
    core.revision = 1
    core.subject = core.keywords = core.comments = core.category = ''
    buffer = io.BytesIO()
    prs.save(buffer)
    # Rewrite the archive: fixed timestamps, stored members, original member order.
    with ZipFile(io.BytesIO(buffer.getvalue())) as source, ZipFile(path, 'w', ZIP_STORED) as target:
        for info in source.infolist():
            member = ZipInfo(info.filename, ZIP_TIME)
            member.compress_type = ZIP_STORED
            member.external_attr = 0o600 << 16
            member.create_system = 3  # Unix, on every OS (zipfile defaults to 0 on Windows)
            body = inject_chartex(info.filename, source.read(info.filename))
            if info.filename.startswith('ppt/embeddings/') and info.filename.endswith('.xlsx'):
                body = stored_zip(body)
            target.writestr(member, body)
        member = ZipInfo(CHARTEX_PART, ZIP_TIME)
        member.compress_type = ZIP_STORED
        member.external_attr = 0o600 << 16
        member.create_system = 3
        target.writestr(member, CHARTEX_XML.encode())
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def claim(cid, attribute, value, slide, quote=None, boundary='gateone-erp'):
    evidence = {'slide': slide, 'kind': 'visual'} if quote is None else {'slide': slide, 'kind': 'text', 'quote': quote}
    return {'id': cid, 'subject': 'orders', 'attribute': attribute,
            'scope': {'phase': 'TO_BE', 'flow': 'orders', 'boundary': boundary}, 'value': value, 'evidence': [evidence]}


def assessment(sha256):
    """Human-curated claims, one per trap; expected statuses are documented in README.md."""
    claims = [
        claim('table-cell', 'producer', 'ERP-X', 4, 'ERP-X -> EventHub Order status', 'erp-eventhub'),
        claim('grouped-shape', 'gateway', 'GateOne', 6, 'NESTED GROUP: GateOne API gateway'),
        claim('notes-only', 'retry-budget', '5 attempts', 5, 'retry budget is 5 attempts'),
        claim('chart-title', 'peak-volume', '12000', 8, 'Peak 12000 orders per day', 'erp-inbound'),
        claim('hidden-declaration', 'delivery-pattern', 'point-to-point', 31, 'INT-102 used point-to-point queues', 'erp-eventhub'),
        claim('visible-declaration', 'delivery-pattern', 'publish_subscribe', 28, 'INT-102 | delivery-pattern | publish_subscribe', 'erp-eventhub'),
        claim('image-text', 'topic', 'ORDERS V2', 10, 'TOPIC ORDERS V2', 'erp-eventhub'),
        claim('image-visual', 'topology', 'erp-to-eventhub', 10, None, 'erp-eventhub'),
        claim('alt-text', 'polling', '5 minutes', 11, 'polls GateOne every 5 minutes', 'wms-gateone'),
        claim('split-runs', 'topic-name', 'nw.orders.v2', 19, 'published on EventHub topic nw.orders.v2', 'erp-eventhub'),
        claim('non-ascii', 'max-size', '256 KB', 15, 'Größe der Nachricht ≤ 256 KB', 'erp-eventhub'),
        claim('cjk-table', 'dlq-term', '死信队列', 30, '死信队列 dead-letter queue', 'erp-eventhub'),
        claim('moved-slide', 'summary', 'moved', 2, 'MOVED-SLIDE: this summary was added last', 'overview'),
        claim('master-footer', 'classification', 'SYNTHETIC', 1, 'master footer text', 'overview'),
        claim('long-list-tail', 'consumer-group', 'cg-120', 14, 'consumer group cg-120', 'eventhub-wms'),
        # v1.31: chartex data cache (raw and formatted values) and text probably not visible on the slide.
        claim('chartex-raw', 'closing-backlog', '12000', 21, 'CX-CATEGORY closing backlog=12000', 'erp-inbound'),
        claim('chartex-formatted', 'opening-backlog', '10,000', 21, 'opening backlog=10000 (10,000)', 'erp-inbound'),
        claim('off-slide-text', 'basic-auth', 'enabled', 24, 'legacy basic auth still enabled', 'wms-gateone'),
        claim('white-text', 'sla', 'no SLA agreed', 25, 'no SLA agreed yet', 'overview'),
    ]
    ref = {'title': 'Publish-Subscribe Channel - Enterprise Integration Patterns', 'authors': ['Gregor Hohpe', 'Bobby Woolf'],
           'url': 'https://www.enterpriseintegrationpatterns.com/patterns/messaging/PublishSubscribeChannel.html',
           'relationship': 'conceptual-reference', 'locator': 'Publish-Subscribe Channel',
           'source_version': 'Unversioned EIP web page', 'checked_on': None, 'access_status': 'not-rechecked',
           'interpretation': 'Conceptual reference only; not an enterprise policy.',
           'reuse_limit': 'Fictional test dossier; no architecture approval implied.'}
    controls = [
        {'id': 'distribution', 'title': 'Event distribution', 'priority': 'P0', 'owner': 'fictional-architect',
         'question': 'How is the order status distributed to consumers?',
         'required_facts': [{'subject': 'orders', 'attribute': 'delivery-pattern',
                             'scope': {'phase': 'TO_BE', 'flow': 'orders', 'boundary': 'erp-eventhub'}}], 'references': [ref]},
        {'id': 'retries', 'title': 'Retry budget', 'priority': 'P1', 'owner': 'fictional-architect',
         'question': 'What retry budget applies before an order is parked?',
         'required_facts': [{'subject': 'orders', 'attribute': 'retry-budget',
                             'scope': {'phase': 'TO_BE', 'flow': 'orders', 'boundary': 'gateone-erp'}}], 'references': [ref]},
    ]
    return {'schema': 'architecture-assessment/0.1', 'id': 'realistic-deck', 'classification': 'synthetic',
            'title': 'Northwind Cosmetics - realistic deck intake test (SYNTHETIC)', 'source_sha256': sha256,
            'claims': claims, 'controls': controls, 'reconciliations': []}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--output', help='Directory to write source.pptx into (default: examples + packaged mirror)')
    args = parser.parse_args(argv)
    targets = [Path(args.output)] if args.output else list(DESTINATIONS)
    digests = []
    for folder in targets:
        folder.mkdir(parents=True, exist_ok=True)
        digests.append(build(folder / 'source.pptx'))
        (folder / 'assessment.json').write_text(json.dumps(assessment(digests[-1]), indent=1, ensure_ascii=False) + '\n',
                                                encoding='utf-8', newline='\n')
    print(json.dumps({'source.pptx': digests[0], 'outputs': [str(t / 'source.pptx') for t in targets]}))


if __name__ == '__main__':
    main()
