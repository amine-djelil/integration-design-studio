"""Lot 7: a synthetic but realistic 33-slide design deck against the PPTX intake.

Checks what the intake MUST extract (tables, groups, non-ASCII, split runs, moved slide, hidden
slides; since w6-charts, chart data read from the chart parts' caches), what it CANNOT extract and
must report (notes as evidence, pictures, alt text, master/layout text), and that nothing is invented.
"""
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from zipfile import ZIP_STORED, ZipFile

from iaf import i18n
from iaf.architecture_assessment import (_normalize, analyze, extract_slide_text, inventory_gaps, render_report, run,
                                         slide_inventory)
from iaf.llm_assist import MAX_UNIT_TEXT, index_document
from iaf.model import FrameworkError
from iaf.review_workbench import preview

ROOT = Path(__file__).resolve().parents[1]
DECK = ROOT / 'examples' / 'realistic_deck'
SOURCE = DECK / 'source.pptx'
ASSESSMENT = DECK / 'assessment.json'
PINNED = 'a69be80b662552dbaaa06702d9cff62c969172f049c0b92e9b1e895b0ff1e759'
HAS_PPTX = all(importlib.util.find_spec(m) for m in ('pptx', 'xlsxwriter'))

# Text that exists in the deck but outside slide shapes: it must never appear in extracted slide text
# (chart text is a separate unit, see extract_chart_text).
NEVER_EXTRACTED = ['notes-only', 'chart-title', 'chart-category', 'chart-series', 'erp-x -> eventhub topic',
                   'topic orders v2', 'alt-text', 'master footer text', 'layout banner', 'click to edit',
                   'patterns.northwind.example', 'restart wms-north', 'wms-north gateone']


def rebuild(folder):
    spec = importlib.util.spec_from_file_location('build_realistic_deck', ROOT / 'tools' / 'build_realistic_deck.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.build(Path(folder) / 'source.pptx')


class BuilderTests(unittest.TestCase):
    def test_committed_deck_and_mirror_match_the_pin(self):
        self.assertEqual(hashlib.sha256(SOURCE.read_bytes()).hexdigest(), PINNED)
        mirror = ROOT / 'iaf' / 'fixtures' / 'realistic_deck'
        for name in ('source.pptx', 'assessment.json', 'README.md'):
            self.assertEqual((mirror / name).read_bytes(), (DECK / name).read_bytes(), name)
        self.assertEqual(json.loads(ASSESSMENT.read_text(encoding='utf-8'))['source_sha256'], PINNED)
        self.assertIn(PINNED, (DECK / 'README.md').read_text(encoding='utf-8'))

    @unittest.skipUnless(HAS_PPTX, 'python-pptx is a developer-only dependency of the builder')
    def test_builder_is_byte_reproducible(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            self.assertEqual(rebuild(a), rebuild(b))
            first = rebuild(a)
        # The pin is only comparable with the toolchain that produced it: other python-pptx or
        # xlsxwriter versions may write different XML. Compression no longer depends on zlib.
        from importlib.metadata import version
        spec = importlib.util.spec_from_file_location('build_realistic_deck', ROOT / 'tools' / 'build_realistic_deck.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        installed = {name: version(name) for name in module.TOOLCHAIN}
        if installed != module.TOOLCHAIN:
            self.skipTest(f'pin produced with {module.TOOLCHAIN}, installed {installed}: reproducibility checked, pin not comparable')
        self.assertEqual(first, PINNED)

    def test_archive_shape(self):
        with ZipFile(SOURCE) as z:
            infos = z.infolist()
            self.assertTrue(all(i.date_time == (2026, 11, 1, 9, 0, 0) and i.compress_type == ZIP_STORED for i in infos))
            names = {i.filename for i in infos}
        self.assertIn('ppt/slides/slide33.xml', names)
        self.assertTrue(any(n.startswith('ppt/charts/') for n in names))
        self.assertTrue(any(n.startswith('ppt/media/') for n in names))
        self.assertTrue(any(n.startswith('ppt/notesSlides/') for n in names))
        self.assertLess(SOURCE.stat().st_size, 8 * 1024 * 1024)  # within the Studio limit


class ExtractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.slides = extract_slide_text(SOURCE)
        cls.inventory = slide_inventory(SOURCE)

    def has(self, number, text):
        self.assertIn(_normalize(text), self.slides[number], f'slide {number}')

    def test_slide_numbers_follow_the_presentation_order(self):
        self.assertEqual(sorted(self.slides), list(range(1, 34)))
        self.has(2, 'MOVED-SLIDE: this summary was added last')
        self.assertEqual(self.inventory['slides'][2]['part'], 'ppt/slides/slide33.xml')
        self.has(3, 'Agenda')

    def test_must_extract(self):
        self.has(4, 'INT-102 ERP-X -> EventHub Order status Publish-Subscribe')       # table, row by row
        self.has(6, 'GROUP: WebShop channel')                                          # group
        self.has(6, 'NESTED GROUP: ERP-X order service')                               # nested group
        self.has(7, 'STEP 4: Deliver')                                                 # SmartArt-like group
        self.has(9, 'HIDDEN: nightly FTP fallback')                                    # hidden slide text
        self.has(12, 'DUPLICATE-TITLE-A')
        self.has(13, 'DUPLICATE-TITLE-B')
        self.assertTrue(self.slides[12].startswith('error handling') and self.slides[13].startswith('error handling'))
        self.has(14, 'consumer group cg-120')                                          # last of 120 bullets
        self.has(15, 'Réception de commande')
        self.has(15, 'Größe der Nachricht ≤ 256 KB')
        self.has(15, '订单状态 (order status) 由 ERP-X 发布')
        self.has(15, 'Status ✅ validated, ⚠️ to confirm, 🚀 go-live')
        self.assertIn('file transfer over sftp', self.slides[15])                       # NFKC ligature + full-width
        self.has(16, 'HYPERLINK-TEXT Northwind pattern catalogue')
        self.has(19, 'published on EventHub topic nw.orders.v2 by ERP-X')               # split runs
        self.has(20, 'Order Management team Backup: Integration Platform team')         # line break = space
        self.has(21, 'peak 12000 orders per day 20')                                    # cached field value
        self.has(22, 'MERGED-HEADER Responsible and accountable')
        self.has(24, 'OFF-SLIDE: legacy basic auth')
        self.has(25, 'INVISIBLE: white text')
        self.has(27, 'GateOne to ERP-X 800 ms')
        self.has(30, '死信队列 dead-letter queue')
        self.has(31, 'HIDDEN-DECLARATION')
        self.assertEqual(self.slides[23], 'open points')                                # no layout prompt text

    def test_nothing_outside_slide_shapes_is_invented(self):
        text = ' '.join(self.slides.values())
        for marker in NEVER_EXTRACTED:
            self.assertNotIn(marker, text)
        self.assertEqual(self.slides[17], '')
        self.assertEqual(self.slides[18], '')

    def test_inventory_reports_every_gap(self):
        gaps = {row['slide']: row for row in inventory_gaps(self.inventory)}
        # Charts (slides 8, 21 and 27) are read from their data cache: no longer gaps. v1.31: slides 24
        # (off-slide box) and 25 (white on white) are rows for their text warnings only.
        self.assertEqual(sorted(gaps), [5, 9, 10, 11, 17, 18, 21, 24, 25, 31, 32])
        self.assertEqual({n: [(w['kind'], w['text']) for w in row['text_warnings']] for n, row in gaps.items()
                          if row.get('text_warnings')},
                         {24: [('text_off_slide', 'off-slide: legacy basic auth still enabled on int-104')],
                          25: [('text_invisible_color', 'invisible: white text, no sla agreed yet')]})
        self.assertEqual(gaps[24]['not_extracted'], {})
        self.assertEqual(gaps[5]['not_extracted'], {'speaker_notes': 1})
        self.assertEqual(gaps[10]['not_extracted'], {'picture': 1})
        self.assertEqual(gaps[11]['not_extracted'], {'alt_text': 1, 'picture': 1})
        self.assertEqual({n: (s['charts_read'], s['chart_status']) for n, s in self.inventory['slides'].items()
                          if 'charts_read' in s}, {8: (1, ['READ']), 21: (1, ['READ']), 27: (1, ['READ'])})
        self.assertTrue(gaps[9]['hidden'] and gaps[31]['hidden'])
        self.assertTrue(gaps[17]['no_text'] and gaps[18]['no_text'])
        self.assertEqual(self.inventory['master_or_layout_text'],
                         ['ppt/slideLayouts/slideLayout6.xml', 'ppt/slideMasters/slideMaster1.xml'])

    def test_notes_are_attached_to_their_own_slide(self):
        # notesSlide1.xml belongs to slide 21 and notesSlide2.xml to slide 5 (created out of order).
        self.assertIn('retry budget is 5 attempts', self.inventory['slides'][5]['notes'])
        self.assertIn('2025 peak week', self.inventory['slides'][21]['notes'])
        self.assertEqual([n for n, s in self.inventory['slides'].items() if s['notes']], [5, 21])
        index = index_document(SOURCE)
        units = {u['number']: u['text'] for u in index['units']}
        self.assertIn('[notes] notes-only: the retry budget', units[5])
        self.assertIn('[notes] notes-only: volumes measured', units[21])
        self.assertEqual([n for n, t in units.items() if '[notes]' in t], [5, 21])
        self.assertEqual(index['truncated_units'], [14])
        self.assertEqual(len(units[14]), MAX_UNIT_TEXT)
        self.assertEqual(index['hidden_slides'], [9, 31])
        self.assertEqual(index['master_or_layout_text'], 'NOT_EXTRACTED')
        self.assertEqual(index['visual_content'], 'NOT_EXTRACTED')
        self.assertEqual([n for n, t in units.items() if '[chart]' in t], [8, 21, 27])
        self.assertIn('[chart] chart: cx-title daily order backlog bridge | cx-series orders: '
                      'cx-category opening backlog=10000 (10,000);', units[21])
        self.assertIn('[chart] chart: chart-title peak 12000 orders per day | chart-series orders per day: '
                      'chart-category north=12000; chart-category south=8500; chart-category east=4300', units[8])
        self.assertIn('[chart] chart | chart-series latency ms: p50=220; p95=780', units[27])
        self.assertEqual(index['chart_data'], 'READ_FROM_CACHE')

    def test_studio_preview_flags_gaps_and_truncation(self):
        raw = SOURCE.read_bytes()
        result = preview({'name': 'source.pptx', 'content_base64': base64.b64encode(raw).decode('ascii')}, demonstration=True)
        rows = {s['number']: s for s in result['slides']}
        self.assertTrue(rows[14]['truncated'])
        self.assertEqual(len(rows[14]['text']), 5000)
        self.assertTrue(rows[9]['hidden'] and rows[31]['hidden'])
        self.assertNotIn('not_extracted', rows[8])
        self.assertEqual(rows[27]['charts'], ['chart | chart-series latency ms: p50=220; p95=780'])
        self.assertEqual(rows[5]['not_extracted'], {'speaker_notes': 1})
        self.assertNotIn('not_extracted', rows[4])
        self.assertNotIn('hidden', rows[4])


class EvidenceReportTests(unittest.TestCase):
    EXPECTED = {'table-cell': 'QUOTE_PRESENT', 'grouped-shape': 'QUOTE_PRESENT', 'notes-only': 'QUOTE_NOT_FOUND',
                'chart-title': 'QUOTE_PRESENT', 'hidden-declaration': 'QUOTE_PRESENT',
                'visible-declaration': 'QUOTE_PRESENT', 'image-text': 'QUOTE_NOT_FOUND',
                'image-visual': 'VISUAL_REVIEW_REQUIRED', 'alt-text': 'QUOTE_NOT_FOUND', 'split-runs': 'QUOTE_PRESENT',
                'non-ascii': 'QUOTE_PRESENT', 'cjk-table': 'QUOTE_PRESENT', 'moved-slide': 'QUOTE_PRESENT',
                'master-footer': 'QUOTE_NOT_FOUND', 'long-list-tail': 'QUOTE_PRESENT',
                'chartex-raw': 'QUOTE_PRESENT', 'chartex-formatted': 'QUOTE_PRESENT',
                'off-slide-text': 'QUOTE_PRESENT', 'white-text': 'QUOTE_PRESENT'}

    def test_statuses_per_trap(self):
        result = analyze(json.loads(ASSESSMENT.read_text(encoding='utf-8')), SOURCE)
        self.assertEqual({c['id']: c['evidence'][0]['status'] for c in result['claims']}, self.EXPECTED)
        # w6-charts: the chart title quote is found in the chart's data cache, not in the shape text.
        found = {c['id']: c['evidence'][0].get('found_in') for c in result['claims'] if c['evidence'][0].get('found_in')}
        self.assertEqual(found, {'chart-title': 'chart', 'chartex-raw': 'chart', 'chartex-formatted': 'chart'})
        # v1.31: a quotation found on a hidden slide is marked, and only those.
        self.assertEqual([c['id'] for c in result['claims'] if c['evidence'][0].get('on_hidden_slide')], ['hidden-declaration'])
        self.assertEqual({c['id']: c['value_check'] for c in result['claims']}['chart-title'], 'VALUE_IN_QUOTE')
        controls = {c['id']: c['status'] for c in result['controls']}
        self.assertEqual(controls, {'distribution': 'CONFLICTING_DECLARATIONS', 'retries': 'SOURCE_UNVERIFIED'})
        self.assertEqual(result['status'], 'REVISION_REQUIRED')

    def test_report_lists_what_was_not_read(self):
        with tempfile.TemporaryDirectory() as folder:
            run(ASSESSMENT, SOURCE, Path(folder) / 'out')
            report = (Path(folder) / 'out' / 'REVIEW.md').read_text(encoding='utf-8')
        section = report.split('## Source content not read by the intake', 1)[1].split('## Decision', 1)[0]
        self.assertNotIn('| 8 | no | yes |', section)
        self.assertIn('| chart-title | orders.peak-volume | 8 | Peak 12000 orders per day | QUOTE_PRESENT (chart data) |', report)
        for row in ('| 5 | no | yes | speaker_notes |', '| 9 | yes | yes | - |',
                    '| 10 | no | yes | picture |', '| 17 | no | no | picture |', '| 18 | no | no | - |'):
            self.assertIn(row, section)
        self.assertIn('Claims citing a hidden slide: hidden-declaration.', section)
        self.assertIn('| hidden-declaration | orders.delivery-pattern | 31 | INT-102 used point-to-point queues | '
                      'QUOTE_PRESENT (hidden slide) |', report)
        self.assertIn('marked `on_hidden_slide`', section)
        self.assertNotIn('| 24 |', section.split('## Text probably not visible', 1)[0])  # a warning is not a gap row
        warnings = report.split('## Text probably not visible on the slide', 1)[1].split('## Decision', 1)[0]
        self.assertIn('| 24 | text_off_slide (outside the slide area) | TextBox 3 | off-slide: legacy basic auth', warnings)
        self.assertIn('| 25 | text_invisible_color (no fill or the background colour) | TextBox 3 |', warnings)
        self.assertIn('Claims quoting such text: off-slide-text, white-text.', warnings)
        self.assertIn('ppt/slideMasters/slideMaster1.xml', section)
        self.assertNotIn('TOPIC ORDERS V2 |', section)
        with i18n.language('fr'):
            french = render_report(analyze(json.loads(ASSESSMENT.read_text(encoding='utf-8')), SOURCE),
                                   gaps={'slides': inventory_gaps(slide_inventory(SOURCE)), 'master_or_layout_text': []})
        self.assertIn("## Contenu de la source non lu par l'ingestion", french)
        self.assertIn('## Texte probablement invisible sur la diapositive', french)
        self.assertIn('QUOTE_PRESENT (diapositive masquée)', french)

    def test_text_only_decks_get_no_new_section(self):
        for deck in [ROOT / 'examples/evidence/synthetic-orders.pptx',
                     *sorted((ROOT / 'examples/architecture_benchmark/cases').glob('*/source.pptx'))]:
            inventory = slide_inventory(deck)
            self.assertEqual(inventory_gaps(inventory), [], deck)
            self.assertEqual(inventory['master_or_layout_text'], [], deck)
            self.assertNotIn('hidden_slides', index_document(deck))


class LimitTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def variant(self, name, change):
        """Copy the realistic deck with one member replaced or added."""
        target = self.root / name
        with ZipFile(SOURCE) as source, ZipFile(target, 'w', ZIP_STORED) as out:
            members = {i.filename: source.read(i.filename) for i in source.infolist()}
            change(members)
            for member, data in members.items():
                out.writestr(member, data)
        return target

    def code(self, function, *args):
        with self.assertRaises(FrameworkError) as caught:
            function(*args)
        return caught.exception.code

    def test_slide_list_pointing_to_a_missing_part_fails_closed(self):
        deck = self.variant('missing.pptx', lambda m: m.pop('ppt/slides/slide33.xml'))
        self.assertEqual(self.code(extract_slide_text, deck), 'PPTX_SOURCE')

    def test_oversized_notes_are_reported_not_silently_dropped(self):
        def grow(members):
            members['ppt/notesSlides/notesSlide2.xml'] += b' ' * (2 * 1024 * 1024 + 1)
        deck = self.variant('big-notes.pptx', grow)
        inventory = slide_inventory(deck)
        self.assertEqual(inventory['slides'][5]['notes_status'], 'TOO_LARGE_NOT_READ')
        self.assertEqual(inventory['slides'][5]['notes'], '')
        self.assertIn(5, [r['slide'] for r in inventory_gaps(inventory)])

    def test_smartart_diagram_frame_is_counted(self):
        frame = ('<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="99" name="Diagram"/><p:cNvGraphicFramePr/><p:nvPr/>'
                 '</p:nvGraphicFramePr><p:xfrm><a:off x="0" y="0"/><a:ext cx="1" cy="1"/></p:xfrm><a:graphic>'
                 '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/diagram"/></a:graphic></p:graphicFrame>')

        def add(members):
            members['ppt/slides/slide3.xml'] = members['ppt/slides/slide3.xml'].replace(
                b'</p:spTree>', frame.encode() + b'</p:spTree>', 1)
        deck = self.variant('smartart.pptx', add)
        self.assertEqual(slide_inventory(deck)['slides'][4]['not_extracted'], {'diagram': 1})
        self.assertEqual(extract_slide_text(deck), extract_slide_text(SOURCE))

    def test_doctype_in_any_read_part_is_refused(self):
        def poison(members):
            members['ppt/notesSlides/notesSlide1.xml'] = b'<!DOCTYPE x [<!ENTITY a "b">]>' + members['ppt/notesSlides/notesSlide1.xml']
        deck = self.variant('doctype.pptx', poison)
        self.assertEqual(self.code(slide_inventory, deck), 'PPTX_SOURCE')

    def test_too_many_slides_is_refused(self):
        def many(members):
            for n in range(34, 502):
                members[f'ppt/slides/slide{n}.xml'] = members['ppt/slides/slide1.xml']
        deck = self.variant('many.pptx', many)
        self.assertEqual(self.code(extract_slide_text, deck), 'PPTX_SOURCE')


if __name__ == '__main__':
    unittest.main()
