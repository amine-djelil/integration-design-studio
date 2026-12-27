"""ADR-038: tables of a PowerPoint file, cell by cell."""
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from iaf.architecture_assessment import extract_slide_text
from iaf.model import FrameworkError
from iaf.pptx_tables import read_tables

ROOT = Path(__file__).resolve().parents[1]
DECKS = ROOT / 'tests' / 'fixtures' / 'interface_tables'
A = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
P = 'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'


def deck(folder, table, show=''):
    path = Path(folder) / 'x.pptx'
    with ZipFile(path, 'w') as z:
        z.writestr('ppt/slides/slide1.xml', f'<p:sld {A} {P}{show}><p:graphicFrame><a:tbl>{table}</a:tbl></p:graphicFrame></p:sld>')
    return path


def cell(text, attributes='', strike=''):
    props = f'<a:rPr strike="{strike}"/>' if strike else ''
    run = f'<a:r>{props}<a:t>{text}</a:t></a:r>' if text else ''
    return f'<a:tc{attributes}><a:txBody><a:p>{run}</a:p></a:txBody></a:tc>'


def tables(name):
    return {(t['slide'], t['table']): t for t in read_tables(DECKS / name)['tables']}


class TableReaderTests(unittest.TestCase):
    def test_english_deck_keeps_columns_case_empty_cells_and_strikethrough(self):
        found = tables('req-0001-en.pptx')
        self.assertEqual(sorted(found), [(3, 1), (6, 1)])
        rows = found[3, 1]['rows']
        self.assertEqual([c['text'] for c in rows[2]['cells']],
                         ['IF-02', 'WMS', 'ERP', 'Shipment confirmation', 'Inbound', 'Synchronous API', 'REST', ''])
        self.assertEqual([r['struck'] for r in rows], ['NONE'] * 5 + ['WHOLE'])

    def test_french_deck_keeps_merges_partial_strikethrough_and_hidden_slides(self):
        found = tables('req-0002-fr.pptx')
        self.assertEqual([k for k, t in found.items() if t['hidden']], [(4, 1)])
        rows = found[2, 1]['rows']
        self.assertEqual({c['text'] for c in rows[0]['cells']}, {'Interfaces du périmètre'})
        self.assertEqual(rows[5]['cells'][1], {'text': 'PGI', 'struck': 'NONE', 'merged': True, 'origin': [4, 2]})
        self.assertEqual(rows[6]['cells'][7], {'text': '', 'struck': 'NONE', 'merged': False, 'origin': [7, 8]})
        row = found[3, 1]['rows'][3]
        self.assertEqual((row['struck'], row['cells'][3]['text'], row['cells'][3]['struck']),
                         ('PARTIAL', 'Retours et avoirs', 'PARTIAL'))

    def test_every_row_is_a_quotation_of_the_unchanged_slide_text(self):
        seen = 0
        for path in [*DECKS.glob('*.pptx'), ROOT / 'examples' / 'realistic_deck' / 'source.pptx']:
            text = extract_slide_text(path)
            for table in read_tables(path)['tables']:
                for row in table['rows']:
                    self.assertIn(row['quote'], text[table['slide']])
                    seen += 1
        self.assertGreater(seen, 30)

    def test_a_struck_cell_shared_by_two_rows_does_not_strike_the_second(self):
        with tempfile.TemporaryDirectory() as folder:
            path = deck(folder, '<a:tr>' + cell('ERP', ' rowSpan="2"', 'sngStrike') + cell('one', strike='dblStrike') + '</a:tr>'
                                '<a:tr>' + cell('', ' vMerge="1"') + cell('two', strike='noStrike') + '</a:tr>')
            rows = read_tables(path)['tables'][0]['rows']
        self.assertEqual([r['struck'] for r in rows], ['WHOLE', 'NONE'])
        self.assertEqual(rows[1]['cells'][0]['text'], 'ERP')

    def test_malformed_spans_are_bounded_or_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            path = deck(folder, '<a:tr>' + cell('x', ' rowSpan="2000000000" gridSpan="2000000000"') + cell('y') + '</a:tr>')
            self.assertEqual([c['text'] for c in read_tables(path)['tables'][0]['rows'][0]['cells']], ['x', 'y'])
            with self.assertRaises(FrameworkError) as ctx:
                read_tables(deck(folder, '<a:tr>' + cell('x', ' rowSpan="many"') + '</a:tr>'))
        self.assertEqual(ctx.exception.code, 'PPTX_SOURCE')


if __name__ == '__main__':
    unittest.main()
