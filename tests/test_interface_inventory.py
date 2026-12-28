"""ADR-038: interface inventory. The expected findings of the decks were written by hand before the reader."""
import copy
import json
from pathlib import Path
import unittest

from iaf.interface_inventory import _header, inventory, propose, unlinked
from iaf.model import FrameworkError
from iaf.pptx_tables import read_tables

DECKS = Path(__file__).resolve().parent / 'fixtures' / 'interface_tables'
NAMES = ('req-0001-en', 'req-0002-fr', 'req-0003-en', 'gd-like-deck')


def load(name):
    path = DECKS / (name + '.pptx')
    return path, read_tables(path), json.loads((DECKS / (name + '.expected.json')).read_text(encoding='utf-8'))


def rows_of(item):
    return [[a[k] for k in ('slide', 'table', 'row') if k in a] for a in item['at']]


def table(*lines, slide=1):
    """A table without merges, as ``read_tables`` gives it; a text starting with ~ is struck."""
    rows = []
    for n, line in enumerate(lines, 1):
        cells = [{'text': t.lstrip('~'), 'struck': 'WHOLE' if t.startswith('~') else 'NONE', 'merged': False, 'origin': [n, c]}
                 for c, t in enumerate(line, 1)]
        states = {c['struck'] for c in cells if c['text']}
        rows.append({'row': n, 'struck': states.pop() if len(states) == 1 else 'PARTIAL' if states else 'NONE',
                     'quote': ' '.join(c['text'] for c in cells), 'cells': cells})
    return {'slide': slide, 'table': 1, 'hidden': False, 'rows': rows}


def check(tables, roles, uses=('list',), reference=('ERP',), required=(), announced=None, header=(1,)):
    read = {'source_sha256': '0' * 64, 'slides': 3, 'tables': tables}
    return inventory(read, {
        'tables': [{'slide': t['slide'], 'table': 1, 'use': use, 'header_rows': list(header), 'roles': list(roles)}
                   for t, use in zip(tables, uses)],
        'reference_system': list(reference), 'required': list(required), 'announced': announced})


HEAD = ('ID', 'Source', 'Target', 'Direction')
ROLES = ('identifier', 'source', 'target', 'direction')


class DeckTests(unittest.TestCase):
    def test_findings_are_exactly_the_expected_ones(self):
        for name in NAMES:
            with self.subTest(deck=name):
                _, read, expected = load(name)
                result = inventory(read, expected['confirmation'])
                got = [{'check': f['check'], 'interface': f['interface'], 'field': f['field'], 'at': rows_of(f),
                        **({'values': f['values']} if f['values'] else {})} for f in result['findings']]
                key = lambda f: (f['check'], f['interface'] or '', f['field'] or '')  # noqa: E731
                self.assertEqual(sorted(got, key=key), sorted(expected['findings'], key=key))
                self.assertEqual([{'check': n['check'], 'interface': n['interface'], 'reason': n['reason'], 'at': rows_of(n)}
                                  for n in result['not_evaluated']], expected['not_evaluated'])
                self.assertEqual(result['counts'], expected['counts'])
                self.assertFalse(set(expected['raises_nothing']) & {f['interface'] for f in got})

    def test_the_proposal_only_leaves_the_reference_system_to_the_user(self):
        for name in NAMES:
            with self.subTest(deck=name):
                path, read, expected = load(name)
                proposal = propose(read, path)
                self.assertEqual(proposal['confirmation'], {**expected['confirmation'], 'reference_system': []})
                self.assertIn(expected['confirmation']['reference_system'][0], proposal['systems'])

    def test_a_hidden_table_counts_only_when_the_user_includes_it(self):
        _, read, expected = load('req-0002-fr')
        confirmation = copy.deepcopy(expected['confirmation'])
        confirmation['tables'][2]['use'] = 'repeats'
        result = inventory(read, confirmation)
        self.assertEqual(result['counts']['active'], 8)
        self.assertIn(('DIVERGENT_VALUES', 'F-01', 'volume'),
                      [(f['check'], f['interface'], f['field']) for f in result['findings']])


class IdentifierColumnTests(unittest.TestCase):
    def test_a_row_number_is_the_identifier_only_when_no_column_names_the_interface(self):
        ends = ('Source', 'Target', 'Pattern')
        for heads, first, expected in (
                (('#', 'Interface name'), ('1', 'STOCK_OUT'), 1), (('N°', 'Nom du flux'), ('1', 'STOCK_OUT'), 1),
                (('No.', 'Interface code'), ('1', 'STOCK_OUT'), 1), (('ID', 'Interface'), ('1', 'STOCK_OUT'), 1),
                (('Item', 'Interface name'), ('1', 'STOCK_OUT'), 1), (('Interface name', '#'), ('STOCK_OUT', '1'), 0),
                (('#', 'Interface name'), ('IF-01', 'Stock'), 1),
                (('ID', 'Interface name'), ('IF-01', 'Stock'), 0),    # a real identifier wins over the name
                (('#', 'Interface type'), ('1', 'Batch'), 0), (('#', 'Status'), ('1', 'Live'), 0), (('N° flux', 'Statut'), ('1', 'Actif'), 0)):
            with self.subTest(heads=heads, first=first):
                rows = table((*heads, *ends), *((*first, 'ERP', 'CRM', 'API'),) * 3)['rows']
                self.assertEqual(_header(rows)[1].index('identifier'), expected)

    def test_a_column_for_both_ends_next_to_a_source_or_a_target_is_still_a_valid_proposal(self):
        path = DECKS / 'req-0001-en.pptx'   # only its text is read, for the announced number
        for heads, expected in (
                (('ID', 'Source / Target', 'Source', 'Target'), ['identifier', 'other', 'source', 'target']),
                (('ID', 'Source', 'Target', 'Source / Target'), ['identifier', 'source', 'target', 'other']),
                (('ID', 'Source / Target', 'Source', 'Pattern'), ['identifier', 'source_target', 'other', 'pattern']),
                (('Topic', 'Source / Target', 'Target', 'Notes'), None)):   # not a list: it must not refuse the deck
            with self.subTest(heads=heads):
                read = {'source_sha256': '0' * 64, 'slides': 6, 'tables': [table(heads, ('1', 'ERP -> CRM', 'ERP', 'CRM'))]}
                choice = propose(read, path)['confirmation']['tables'][0]
                self.assertEqual((choice['use'], choice['roles']) if expected else choice['use'], ('list', expected) if expected else 'ignore')

    def test_api_topic_is_a_transport(self):
        for head in ('API / Topic', 'Topic/API'):
            self.assertEqual(_header(table(('ID', 'Source', 'Target', head), ('1', 'ERP', 'CRM', 'GET Order'))['rows'])[1][3], 'transport')

    def test_a_total_under_the_row_numbers_is_not_an_interface(self):
        roles = ('other', 'identifier', 'source', 'target', 'volume')
        result = check([table(('#', 'Interface name', 'Source', 'Target', 'Volume'), ('1', 'STOCK_OUT', 'ERP', 'CRM', '5'),
                              ('Total', '', '', '', '5'))], roles)
        self.assertEqual((result['counts']['active'], len(result['skipped_rows'])), (1, 1))

    def test_unlinked_tables_name_the_same_systems_and_no_common_identifier(self):
        def pairs(*lists, heads=(HEAD, ('Name', 'From', 'To', 'Flow'))):
            tables = [table(heads[n > 1], *((*row, 'Outbound') for row in rows), slide=n) for n, rows in enumerate(lists, 1)]
            return [(u['slide'], u['other_slide']) for u in unlinked({'source_sha256': '0' * 64, 'slides': 3, 'tables': tables}, [
                {'slide': n, 'table': 1, 'use': 'list' if n == 1 else 'continues', 'header_rows': [1], 'roles': list(ROLES)}
                for n in range(1, len(lists) + 1)])]
        listed = (('1', 'ERP', 'WMS'), ('2', 'CRM', 'ERP'))
        self.assertEqual(pairs(listed, (('STOCK', 'erp', 'WMS'),)), [(2, 1)])
        # the same headers (spacing and case aside): one list cut over two slides, no warning
        self.assertEqual(pairs(listed, (('STOCK', 'erp', 'WMS'),), heads=(HEAD, (' id', 'SOURCE ', 'Target', 'Direction'))), [])
        self.assertEqual(pairs(listed, (('2', 'CRM', 'ERP'),)), [])
        self.assertEqual(pairs(listed, (('STOCK', 'ERP', 'Web shop'),)), [])
        self.assertEqual(pairs(listed, (('STOCK', '', ''),)), [])


class CheckTests(unittest.TestCase):
    def test_direction_is_not_evaluated_without_a_usable_reference(self):
        body = table(HEAD, ('1', 'ERP', 'ERP', 'Inbound'), ('2', 'A', 'B', 'Inbound'), ('3', 'ERP', 'A', 'Both'),
                     ('4', 'ERP', '', 'Outbound'))
        result = check([body], ROLES)
        self.assertEqual([n['reason'] for n in result['not_evaluated']],
                         ['REFERENCE_AT_BOTH_ENDS', 'REFERENCE_AT_NEITHER_END', 'UNKNOWN_DIRECTION', 'EMPTY_END'])
        self.assertEqual(result['findings'], [])
        self.assertEqual({n['reason'] for n in check([body], ROLES, reference=())['not_evaluated']}, {'NO_REFERENCE_SYSTEM'})

    def test_several_spellings_of_the_reference_system(self):
        body = table(HEAD, ('1', 'ERP', 'A', 'Outbound'), ('2', 'erp core', 'A', 'Inbound'))
        self.assertEqual([f['interface'] for f in check([body], ROLES, reference=('ERP', 'ERP Core'))['findings']], ['2'])

    def test_rows_without_identifier_are_reported_and_never_matched(self):
        result = check([table(HEAD, ('', 'ERP', 'A', ''), ('', 'ERP', 'A', ''))], ROLES, announced={'number': 2, 'slide': 1})
        self.assertEqual([(f['check'], f['field']) for f in result['findings']], [('EMPTY_FIELD', 'identifier')] * 2)
        self.assertEqual(result['counts'], {'announced': 2, 'active': 2, 'struck': 0, 'without_identifier': 2})

    def test_a_struck_row_is_left_out_of_the_other_checks(self):
        result = check([table(HEAD, ('~1', '~ERP', '~A', '~Inbound'), ('1', 'ERP', 'A', 'Outbound'))], ROLES, required=('source',))
        self.assertEqual([f['check'] for f in result['findings']], ['STRUCK_ROW'])
        self.assertEqual((result['counts']['active'], result['counts']['struck']), (1, 0))

    def test_a_missing_column_and_a_table_without_header_are_stated(self):
        result = check([table(('1', 'ERP', 'A', 'Outbound'))], ROLES, header=(), required=('volume',))
        self.assertEqual([(n['field'], n['reason']) for n in result['not_evaluated']], [('volume', 'NO_SUCH_COLUMN')])
        self.assertEqual(len(result['interfaces']), 1)

    def test_one_column_for_both_ends(self):
        roles = ('identifier', 'source_target', 'direction')
        body = table(('ID', 'Source -> Target', 'Direction'), ('1', 'A → ERP', 'Outbound'), ('2', 'ERP -> A', 'Outbound'),
                     ('3', 'ERP <-> A', 'Outbound'), ('4', '', 'Outbound'))
        result = check([body], roles, required=('source', 'target'))
        self.assertEqual([(f['check'], f['interface']) for f in result['findings']],
                         [('DIRECTION_MISMATCH', '1'), ('EMPTY_FIELD', '4'), ('EMPTY_FIELD', '4')])
        self.assertEqual([(n['interface'], n['reason']) for n in result['not_evaluated']],
                         [('3', 'UNREADABLE_ENDS'), ('4', 'EMPTY_END')])
        self.assertEqual(result['interfaces'][1]['values'], {'source': 'ERP', 'target': 'A', 'direction': 'Outbound'})

    def test_the_existing_sample_deck_proposes_both_ends_and_states_the_missing_direction(self):
        path = DECKS.parents[2] / 'examples' / 'realistic_deck' / 'source.pptx'
        read = read_tables(path)
        proposal = propose(read, path)
        self.assertEqual(proposal['confirmation']['tables'][0]['roles'], ['identifier', 'source_target', 'object', 'pattern'])
        self.assertIn('ERP-X', proposal['systems'])
        result = inventory(read, proposal['confirmation'])
        self.assertEqual([(n['check'], n['reason']) for n in result['not_evaluated']], [('DIRECTION_MISMATCH', 'NO_SUCH_COLUMN')])

    def test_values_to_specify(self):
        rows = [(str(n), 'ERP', text, 'Outbound') for n, text in
                enumerate(('tbd', 'TBC', 'À définir', 'à préciser', '?', '???', 'N/A', '-', 'TBD Systems'), 1)]
        result = check([table(HEAD, *rows)], ROLES, required=('target',))
        self.assertEqual([(f['check'], f['interface']) for f in result['findings']],
                         [('VALUE_TO_SPECIFY', str(n)) for n in range(1, 7)])

    def test_thousands_separators_are_ignored_in_the_volume_only(self):
        def lists(role, one, other):
            head = ('ID', role)
            found = check([table(head, ('1', one)), table(head, ('1', other), slide=2)], ('identifier', role),
                          uses=('list', 'repeats'), reference=())['findings']
            return [f['check'] for f in found]
        for same in ('12 000', '12,000', '12.000', '12\u202f000'):
            self.assertEqual(lists('volume', '12000', same), [], same)
        self.assertEqual(lists('volume', '1,200,000', '1200000'), [])
        self.assertEqual(lists('volume', '1.5', '15'), ['DIVERGENT_VALUES'])
        self.assertEqual(lists('volume', '1,2000', '12000'), ['DIVERGENT_VALUES'])
        self.assertEqual(lists('object', 'Order 12,000', 'Order 12000'), ['DIVERGENT_VALUES'])

    def test_blank_rows_are_skipped_and_listed(self):
        result = check([table(HEAD, ('', '', '', ''), ('1', 'ERP', 'A', 'Outbound'))], ROLES)
        self.assertEqual(rows_of({'at': result['skipped_rows']}), [[1, 1, 2]])
        self.assertEqual(result['findings'], [])

    def test_a_confirmation_that_does_not_fit_the_tables_is_refused(self):
        body = table(HEAD, ('1', 'ERP', 'A', 'Outbound'))
        for change in ({'roles': ROLES[:3]}, {'roles': ('identifier', 'source', 'source', 'direction')},
                       {'roles': ('other', 'source', 'target', 'direction')}, {'uses': ('continues',)},
                       {'reference': ('CRM',)}, {'header': (3,)}, {'announced': {'number': 1, 'slide': 4}},
                       {'roles': ('identifier', 'source', 'source_target', 'direction')}):
            with self.subTest(change=change), self.assertRaises(FrameworkError) as ctx:
                check([body], **{'roles': ROLES, **change})
            self.assertEqual(ctx.exception.code, 'INVENTORY_CONFIRMATION')


if __name__ == '__main__':
    unittest.main()
