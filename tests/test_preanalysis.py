"""ADR-039: pre-analysis. The content expected on the decks was written by hand before the code."""
import ast
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import tempfile
import unicodedata
import unittest
from xml.etree import ElementTree
from zipfile import ZipFile

from iaf import preanalysis
from iaf.architecture_assessment import extract_slide_text
from iaf.i18n import language, load_catalogue
from iaf.model import FrameworkError
from iaf.pptx_tables import read_texts
from iaf.preanalysis import REASONS, SENTENCES, accept, document, html, markdown, propose, run, subject
from tests.deck_variants import _LINES, _plain, cell, table_xml, variants, write_deck

DECKS = Path(__file__).resolve().parent / 'fixtures' / 'interface_tables'
EXPECTED = json.loads((DECKS / 'preanalysis.expected.json').read_text(encoding='utf-8'))
REFERENCE = {'req-0001-en': ['ERP'], 'req-0002-fr': ['PGI'], 'req-0003-en': ['ERP', 'ERP (S4)'],
             'gd-like-deck': ['ERP']}
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
HEAD = ['ID', 'Source', 'Target', 'Object', 'Direction', 'Pattern', 'Transport', 'Volume', 'Operation']


def confirmed(name, need=()):
    path = DECKS / (name + '.pptx')
    return path, accept(propose(path, path.name), REFERENCE[name], need)


def deck(folder, *rows, name='deck.pptx', title='REQ-9001 fictional', head=HEAD):
    return write_deck(Path(folder) / name, [(title, [table_xml(_plain([head, *rows]))], False)])


def raw_texts(path):
    """{slide: set of cell and paragraph texts}, read from the XML without iaf."""
    found = {}
    with ZipFile(path) as z:
        for name in z.namelist():
            number = re.fullmatch(r'ppt/slides/slide(\d+)\.xml', name)
            if number:
                texts = found.setdefault(int(number.group(1)), set())
                for node in ElementTree.fromstring(z.read(name)).iter():
                    if node.tag in (A + 'tc', A + 'p'):
                        texts.add(' '.join(' '.join(p for p in (''.join(t.text or '' for t in q.iter(A + 't'))
                                                                for q in ([node] if node.tag == A + 'p' else node.iter(A + 'p')))).split()))
    return found


def lines(blocks):
    """Every group of spans that stands alone: a title, a paragraph, a list item, a table row."""
    for kind, *content in blocks:
        if kind == 'table':
            yield content[0]
            yield from ([s for part in row for s in part] for row in content[1])
        elif kind == 'list':
            yield from content[0]
        else:
            yield content[0]


class Reader(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.text, self.skip = [], '', False

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.skip = tag in ('style', 'title')

    def handle_endtag(self, tag):
        self.skip = False

    def handle_data(self, data):
        self.text += '' if self.skip else data


class ContentTests(unittest.TestCase):
    def test_the_decks_give_the_expected_content(self):
        for name, expected in EXPECTED.items():
            with self.subTest(deck=name):
                data = subject(*confirmed(name))
                self.assertEqual(data['request_id'] and [data['request_id'][k] for k in ('value', 'slide')], expected['request_id'])
                self.assertEqual(data['slides'], expected['slides'])
                self.assertEqual([[flow['values'][f][0] for f in ('object', 'source', 'target')] + [
                    [i['identifier'] for i in flow['interfaces']], sorted({a['slide'] for i in flow['interfaces'] for a in i['at']})] for flow in data['flows']],
                    expected['flows'])
                self.assertEqual({i['identifier']: [list(o) for o in i['operations']] for i in data['interfaces'] if i['operations']}, expected['operations'])
                self.assertEqual(sorted(([r['check'], r['field'], [i['interface'] for i in r['items'] if i['interface']],
                                          sorted({a['slide'] for i in r['items'] for a in i['at']})] for r in data['remarks']), key=str),
                                 sorted(expected['remarks'], key=str))
                self.assertEqual({r['severity'] for r in data['remarks']}, {'pending'})

    def test_every_value_displayed_has_an_origin(self):
        """Deck values are looked up in the raw XML of a slide cited on the same line; fixed wording in the source of the module."""
        fixed = {n.value for n in ast.walk(ast.parse(Path(preanalysis.__file__).read_text(encoding='utf-8')))
                 if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        catalogue = load_catalogue()
        seen = 0
        for lang in ('en', 'fr'):
            wording = {catalogue.get(x, x) if lang == 'fr' else x for x in fixed} | {x for x in fixed if not re.search(r'\w', x)}
            for name in EXPECTED:
                path, confirmation = confirmed(name, need=(1, 2))
                confirmation['need_open'] = ['Who owns the replay?']
                given = {confirmation['source_name'], *confirmation['need_open'], *confirmation['inventory']['reference_system'],
                         str((confirmation['inventory']['announced'] or {}).get('number'))}
                raw = raw_texts(path)
                with language(lang):
                    blocks = document([subject(path, confirmation)])
                for line in lines(blocks):
                    slides = [int(n) for origin, text in line if origin == 'place' for n in re.findall(r'\d+', text)]
                    for origin, text in line:
                        with self.subTest(deck=name, lang=lang, origin=origin, text=text):
                            seen += 1
                            if origin == 'deck' and confirmation['request_id'] and text == confirmation['request_id']['value']:
                                self.assertTrue(any(text in x for x in raw[confirmation['request_id']['slide']]))
                            elif origin == 'deck' and ('deduced', text) in line:   # the word of a cell that gives the HTTP operation
                                self.assertTrue(any(text in x.split() for n in slides for x in raw[n]), slides)
                            elif origin == 'deck':
                                self.assertTrue(any(text in raw[n] for n in slides), slides)
                            elif origin == 'deduced':
                                self.assertIn(text, ('GET', 'POST', 'PUT', 'PATCH', 'DELETE'))
                            elif origin == 'given':
                                self.assertIn(text, given)
                            elif origin == 'count':
                                self.assertRegex(text, r'^\d+$')
                            elif origin == 'todo':
                                self.assertIn(text, {'en': ('to specify', 'to be completed by the architect', 'column not recognised'),
                                                     'fr': ('à préciser', 'à compléter par l\'architecte', 'colonne non reconnue')}[lang])
                            else:
                                self.assertIn(origin, ('label', 'place'))
                                self.assertTrue(origin == 'place' or text in wording)
                # Both renderings hold the spans and nothing else.
                everything = re.sub(r'\s', '', ''.join(text for line in lines(blocks) for _, text in line))
                with language(lang):
                    page, plain = Reader(), markdown(blocks)
                    page.feed(html(blocks))
                self.assertEqual(re.sub(r'\s', '', page.text), everything)
                plain = re.sub(r'(?m)^(#+ |- |\|( --- \|)+$)', '', plain)
                self.assertEqual(re.sub(r'[\s|_\\]', '', plain), re.sub(r'[\s|_\\]', '', everything))
        self.assertGreater(seen, 1500)

    def test_all_the_wording_exists_in_french(self):
        catalogue = load_catalogue()
        with language('en'):
            texts = {text for name in EXPECTED for line in lines(document([subject(*confirmed(name))])) for origin, text in line
                     if origin in ('label', 'todo') and re.search(r'\w', text)}
        self.assertEqual({t for t in texts | set(SENTENCES.values()) if t not in catalogue}, set())
        self.assertEqual(set(SENTENCES), set(preanalysis.CHECKS + REASONS))

    def test_paragraphs_outside_the_tables_are_valid_quotations(self):
        for name in EXPECTED:
            slides = extract_slide_text(DECKS / (name + '.pptx'))
            for text in read_texts(DECKS / (name + '.pptx')):
                self.assertIn(' '.join(text['text'].casefold().split()), slides[text['slide']])

    def test_http_operation_only_from_a_word_of_the_row(self):
        cases = {'1': (['API', 'REST', '1', 'Create'], [('POST', 'Create')]), '2': (['API', 'REST', '1', 'PATCH /orders'], [('PATCH', 'PATCH')]),
                 '3': (['Event', 'Kafka', '1', 'Create'], []), '4': (['API', 'OData', '1', 'Mise à jour'], []),
                 '5': (['API', 'REST', '1', 'Modification, suppression'], [('PUT or PATCH', 'Modification'), ('DELETE', 'suppression')]),
                 '6': (['API', 'REST', '1', 'posted daily'], [])}
        with tempfile.TemporaryDirectory() as folder:
            path = deck(folder, *([k, 'ERP', 'CRM', 'Read receipt ' + k, 'Outbound', *row] for k, (row, _) in cases.items()))
            data = subject(path, accept(propose(path, 'deck.pptx'), ['ERP']))
            text = markdown(document([data]))
        self.assertEqual({i['identifier']: i['operations'] for i in data['interfaces']}, {k: want for k, (_, want) in cases.items()})
        self.assertIn('POST (deduced from “Create”)', text)
        self.assertIn('| Kafka | no API named |', text)

    def test_flows_group_the_same_object_source_and_target_only(self):
        with tempfile.TemporaryDirectory() as folder:
            path = deck(folder, *([n, *ends, o, 'Outbound', 'API', 'REST', '1', ''] for n, ends, o in (
                ('1', ('ERP', 'CRM'), 'Order'), ('2', ('ERP (S4)', 'crm'), 'order'), ('3', ('ERP', 'CRM'), ''), ('4', ('ERP', 'CRM'), ''),
                ('', ('ERP', 'CRM'), 'Order'))))
            data = subject(path, accept(propose(path, 'deck.pptx'), ['ERP', 'ERP (S4)']))
            text = markdown(document([data]))
        self.assertEqual([[i['identifier'] for i in flow['interfaces']] for flow in data['flows']], [['1', '2', None], ['3'], ['4']])
        self.assertIn('_to specify_ (slide 1, row 6)', text)

    def test_severities_come_from_the_settings_and_blockers_are_a_table(self):
        path, confirmation = confirmed('req-0001-en')
        settings = {'schema': 'preanalysis-settings/0.1', 'severities': {'DIRECTION_MISMATCH': 'blocker', 'STRUCK_ROW': 'settled'}}
        text = markdown(document([subject(path, confirmation, settings)]))
        self.assertLess(text.index('#### Blockers\n\n| Remark | Interfaces | Slides |'), text.index('#### Pending'))
        self.assertLess(text.index('#### Pending'), text.index('#### Settled'))
        self.assertNotIn('Conditions', text)
        with self.assertRaises(FrameworkError):
            subject(path, confirmation, {**settings, 'severities': {'DIRECTION_MISMATCH': 'fatal'}})

    def test_text_of_the_deck_cannot_change_the_page(self):
        with tempfile.TemporaryDirectory() as folder:
            path = deck(folder, ['1', 'ERP', '<script>x</script>', 'a | b', 'Outbound', '[x](http://y)', 'REST', '1', ''])
            blocks = document([subject(path, accept(propose(path, '<b>.pptx'), ['ERP']))])
        page = Reader()
        page.feed(html(blocks))
        self.assertFalse({'script', 'b', 'a'} & set(page.tags))
        self.assertIn(r'| ERP -> \<script>x\</script> | a \| b |', markdown(blocks))

    def test_one_section_per_subject_in_the_same_order(self):
        with language('fr'):
            text = markdown(document([subject(*confirmed(name)) for name in EXPECTED]))
        parts = re.split(r'(?m)^## ', text)[1:]
        self.assertEqual(len(parts), len(EXPECTED))
        for part in parts:
            self.assertEqual(re.findall(r'(?m)^### (\d)', part), list('12345'))


class NothingLostTests(unittest.TestCase):
    """Counter-examination: what the draft could drop without a word. An architect signs what the table shows."""

    def draft(self, table, reference=('ERP',), need=(), title='REQ-9000', hidden=False):
        with tempfile.TemporaryDirectory() as folder:
            path = write_deck(Path(folder) / 'x.pptx', [(title, [table], hidden)])
            draft = propose(path, 'x.pptx')
            if hidden:
                draft['inventory']['tables'][0]['use'] = 'list'
            data = subject(path, accept(draft, reference, need))
        return data, re.split(r'(?m)^### \d.*$', markdown(document([data])))

    def test_every_value_of_every_active_row_is_in_the_technical_table(self):
        lost = []
        with tempfile.TemporaryDirectory() as folder:
            for n, (names, path, truth) in enumerate(variants(folder)):
                if n % 7:
                    continue   # 110 of the 768 decks: every header, order and layout is met
                draft = propose(path, 'deck.pptx')
                draft['inventory'] = truth
                shown = {i['identifier']: i['values'] for i in subject(path, accept(draft, ['ERP']))['interfaces']}
                for key, source, target, item, _, pattern, transport, volume in _LINES:
                    for field, value in (('source', source), ('target', target), ('object', item), ('pattern', pattern),
                                         ('transport', transport), ('volume', volume)):
                        if key != 'IF-05' and value not in ('', '?') and value not in shown[key][field]:
                            lost.append((names, key, field))
        self.assertEqual(lost, [])

    def test_an_interface_on_two_rows_keeps_both_objects(self):
        rows = [[cell(x) for x in HEAD[:-1]],
                [cell('1', rowSpan=2)] + [cell(x) for x in ('ERP', 'CRM', 'Order', 'Outbound', 'API', 'REST', '1')],
                [cell(vMerge=1)] + [cell(x) for x in ('ERP', 'CRM', 'Order cancellation', 'Outbound', 'API', 'REST', '1')]]
        data, parts = self.draft(table_xml(rows))
        self.assertEqual([f['values']['object'] for f in data['flows']], [['Order'], ['Order cancellation']])
        self.assertIn('| Order / Order cancellation |', parts[4])

    def test_a_column_without_a_role_is_named_instead_of_to_specify(self):
        head = ['#', 'Interface name', 'Source', 'Target', 'Object', 'Direction', 'Pattern', 'Endpoint', 'Volume']
        rows = [['1', 'STOCK_OUT', 'ERP', 'CRM', 'Stock', 'Outbound', '', 'GET Stock', '10']]
        data, parts = self.draft(table_xml(_plain([head, *rows])))
        self.assertIn('| Stock | Outbound | _to specify_ | _column not recognised_: Endpoint |', parts[4])   # an empty cell stays to specify
        _, parts = self.draft(table_xml(_plain([[*head[:6], 'Way of working', *head[7:]], *rows])))
        self.assertIn('| _columns not recognised_: Way of working, Endpoint | _columns not recognised_: Way of working, Endpoint |', parts[4])
        _, parts = self.draft(table_xml(_plain([head[:7], rows[0][:7]])))   # nothing unread but the numbering
        self.assertIn('| Stock | Outbound | _to specify_ | _to specify_ |', parts[4])

    def test_a_list_that_goes_on_without_its_header_names_the_column_and_its_slide(self):
        head = ['#', 'Interface name', 'Source', 'Target', 'Object', 'Endpoint']
        slides = [('REQ-9000', [table_xml(_plain([head, ['1', 'STOCK_OUT', 'ERP', 'CRM', 'Stock', 'x']]))], False),
                  ('Next', [table_xml(_plain([['2', 'ORDER_IN', 'CRM', 'ERP', 'Order', 'y']]))], False)]
        with tempfile.TemporaryDirectory() as folder:
            path = write_deck(Path(folder) / 'x.pptx', slides)
            text = markdown(document([subject(path, accept(propose(path, 'x.pptx'), ['ERP']))]))
        self.assertIn('| ORDER\\_IN | CRM -> ERP | Order | _column not recognised_: Endpoint (slide 1) |', text)

    def test_a_repeated_identifier_keeps_both_targets(self):
        data, parts = self.draft(table_xml(_plain([HEAD[:-1], *(['1', 'ERP', x, 'Order', 'Outbound', 'API', 'REST', '1'] for x in ('CRM', 'WMS'))])))
        self.assertEqual([f['values']['target'] for f in data['flows']], [['CRM'], ['WMS']])
        self.assertIn('| ERP -> CRM / WMS |', parts[4])

    def test_both_ends_in_one_unreadable_cell_are_shown_as_written(self):
        _, parts = self.draft(table_xml(_plain([['ID', 'Source -> Target', 'Object'], ['1', 'ERP <-> CRM', 'Stock']])), reference=())
        self.assertIn(r'| ERP \<-> CRM |', parts[4])

    def test_a_list_pasted_as_a_picture_is_said_to_be_unread(self):
        _, parts = self.draft('<p:pic><p:nvPicPr/></p:pic>', reference=())
        self.assertIn('Pictures, notes or objects not read: slide 1', parts[1])
        self.assertIn('No active interface in the confirmed tables.', parts[4])

    def test_a_hidden_quotation_says_so_and_a_standard_is_not_a_request(self):
        row = ['1', 'ERP', 'CRM', 'Order', 'Outbound', 'API', 'REST', '1']
        data, parts = self.draft(table_xml(_plain([HEAD[:-1], row])), need=(1,), title='ISO 27001 scope, REQ-9042', hidden=True)
        self.assertIn('(slide 1) – from a hidden slide', parts[2])
        self.assertEqual(data['request_id']['value'], 'REQ-9042')

    def test_deck_names_with_an_accent_or_an_equal_sign(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ('Étude.pptx', 'a=b.pptx'):
                path = deck(folder, ['1', 'ERP', 'CRM', 'Order', 'Outbound', 'API', 'REST', '1', ''], name=unicodedata.normalize('NFD', name))
                run([path], Path(folder) / ('out ' + name), 'internal')
                self.assertEqual(run([path], Path(folder) / ('out ' + name), 'internal', [name + '=ERP'])[1], 0)


class ConfirmationTests(unittest.TestCase):
    def refused(self, code, action, *args, **options):
        with self.assertRaises(FrameworkError) as ctx:
            action(*args, **options)
        self.assertEqual(ctx.exception.code, code)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name) / 'out'
        self.folder = Path(folder.name)
        self.deck = DECKS / 'req-0001-en.pptx'

    def test_nothing_is_written_before_every_deck_is_accepted(self):
        both = [self.deck, DECKS / 'req-0002-fr.pptx']
        self.refused('PREANALYSIS_CONFIRMATION', run, both, self.out, 'synthetic', ['req-0001-en.pptx=ERP'])
        answer, code = run(both, self.out, 'synthetic')
        self.assertEqual((code, [w['deck'] for w in answer['to_confirm']]), (2, ['req-0001-en.pptx', 'req-0002-fr.pptx']))
        answer, code = run(both, self.out, 'synthetic', ['req-0001-en.pptx=ERP'], ['req-0001-en.pptx=4'])
        self.assertEqual((code, answer['confirmed'], [w['deck'] for w in answer['to_confirm']]), (2, ['req-0001-en.pptx'], ['req-0002-fr.pptx']))
        self.assertFalse(list(self.out.glob('preanalysis*')))
        answer, code = run(both, self.out, 'synthetic', ['req-0002-fr.pptx=PGI'])
        self.assertEqual((code, answer['subjects']), (0, 2))
        inventory = json.loads((self.out / 'req-0002-fr.inventory.json').read_text(encoding='utf-8'))
        self.assertEqual((inventory['schema'], len(inventory['findings'])), ('interface-inventory/0.1', 5))
        self.assertIn('“The provider receives delivery orders', (self.out / 'preanalysis.md').read_text(encoding='utf-8'))
        self.refused('OUTPUT_EXISTS', run, both, self.out, 'synthetic')

    def test_tables_without_a_common_identifier_are_reported_before_the_confirmation(self):
        head = ['ID', 'Source', 'Target', 'Pattern']
        path = write_deck(self.folder / 'x.pptx', [
            ('List', [table_xml(_plain([head, ['1', 'ERP', 'CRM', 'API'], ['2', 'WMS', 'ERP', 'File']]))], False),
            ('Details', [table_xml(_plain([['Interface name', 'Source', 'Target', 'Pattern'], ['STOCK_IN', 'WMS', 'ERP', 'API']]))], False)])
        with language('fr'):
            answer, code = run([path], self.out, 'synthetic')
        self.assertEqual((code, len(answer['to_confirm'][0]['warnings'])), (2, 1))
        self.assertIn('La slide 2, tableau 1 et la slide 1, tableau 1 nomment les mêmes systèmes', answer['to_confirm'][0]['warnings'][0])
        self.assertEqual(run([path], self.out, 'synthetic', ['x.pptx=ERP'])[1], 0)   # a warning, not a refusal
        self.assertEqual(run([self.deck], self.folder / 'other', 'synthetic')[0]['to_confirm'][0]['warnings'], [])

    def test_a_refused_acceptance_leaves_the_deck_to_confirm(self):
        run([self.deck], self.out, 'synthetic')
        self.refused('INVENTORY_CONFIRMATION', run, [self.deck], self.out, 'synthetic', ['req-0001-en.pptx=SAP'])
        self.assertEqual(run([self.deck], self.out, 'synthetic')[1], 2)
        self.refused('PREANALYSIS_CONFIRMATION', subject, self.deck, propose(self.deck, 'x.pptx'))
        self.refused('PREANALYSIS_INPUT', run, [self.deck], self.out, 'synthetic', ['other.pptx=ERP'])
        self.refused('PREANALYSIS_CONFIRMATION', run, [self.deck], self.out, 'synthetic', ['req-0001-en.pptx=ERP'], ['req-0001-en.pptx=99'])

    def test_a_confirmation_holds_for_its_deck_and_its_quotations(self):
        path, confirmation = confirmed('req-0001-en', need=(4,))
        self.refused('PREANALYSIS_CONFIRMATION', subject, DECKS / 'req-0002-fr.pptx', confirmation)
        self.refused('PREANALYSIS_CONFIRMATION', subject, path, {**confirmation, 'need': [{'slide': 2, 'quote': 'We need speed.'}]})
        self.refused('PREANALYSIS_CONFIRMATION', subject, path, {**confirmation, 'request_id': {'value': 'REQ-7', 'slide': 1}})
        text = markdown(document([subject(path, {**confirmation, 'request_id': {'value': 'REQ-7', 'slide': None}})]))
        self.assertIn('Request ID: REQ-7 (given by the user)', text)

    def test_no_output_in_a_git_repository_unless_synthetic(self):
        (self.folder / '.git').mkdir()
        self.refused('OUTPUT_IN_GIT', run, [self.deck], self.out, 'internal')
        self.assertFalse(self.out.exists())
        self.assertEqual(run([self.deck], self.out, 'synthetic')[1], 2)

    def test_a_confirmation_is_reused_for_identical_headers_only_and_accepted_again(self):
        row = ['1', 'ERP', 'CRM', 'Order', 'Outbound', 'API', 'REST', '1', 'Create']
        head = HEAD[:-1] + ['Nature']   # not recognised: the user corrected something once
        first = accept(propose(deck(self.folder, row, head=head), 'first.pptx'), ['ERP'])
        first['inventory']['tables'][0]['roles'][3] = 'other'
        first['inventory']['required'] = ['source']
        again = propose(deck(self.folder, ['2', *row[1:]], name='b.pptx', title='REQ-9002', head=head), 'b.pptx', first)
        self.assertEqual((again['reused_from'], again['status'], again['inventory']['reference_system'], again['request_id']['value']),
                         ('first.pptx', 'TO_CONFIRM', [], 'REQ-9002'))
        self.assertEqual((again['inventory']['tables'][0]['roles'][3], again['inventory']['required']), ('other', ['source']))
        other = propose(deck(self.folder, row, name='c.pptx', head=HEAD), 'c.pptx', first)
        self.assertEqual((other['reused_from'], other['inventory']['tables'][0]['roles'][3]), (None, 'object'))


class StruckTextTests(unittest.TestCase):
    def test_a_struck_quotation_says_so(self):
        struck = cell('Old need', 'whole').replace('a:tc', 'p:sp').replace('a:txBody', 'p:txBody').replace('<a:tcPr/>', '')
        with tempfile.TemporaryDirectory() as folder:
            path = write_deck(Path(folder) / 'x.pptx', [('REQ-9003', [struck, table_xml(_plain([HEAD, ['1'] + ['x'] * 8]))], False)])
            draft = propose(path, 'x.pptx')
            text = markdown(document([subject(path, accept(draft, [], [2]))]))
        self.assertIn('“Old need” (slide 1) – text struck in the deck, at least in part', text)


if __name__ == '__main__':
    unittest.main()
