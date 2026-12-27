"""ADR-038: the findings do not depend on how a deck presents its list. Decks from tests/deck_variants.py."""
from pathlib import Path
import sys
import tempfile
import unittest

from iaf.interface_inventory import inventory, propose
from iaf.pptx_tables import read_tables

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deck_variants import _plain, cell, measure, table_xml, unseen_headers, write_deck  # noqa: E402

HEAD = ['ID', 'Source', 'Target', 'Direction']
ROLES = ['identifier', 'source', 'target', 'direction']


class VariantTests(unittest.TestCase):
    def test_no_finding_is_missed_or_invented_whatever_the_presentation(self):
        result = measure()
        self.assertEqual((result['decks'], result['missed'], result['false'], result['not_evaluated']), (768, 0, 0, 0))
        # The reader was adjusted on these headers: this figure says nothing of a deck it has not seen.
        self.assertEqual(result['exact'], 768, result['wrong'])

    def test_the_proposal_on_headers_never_used_to_adjust_the_reader(self):
        """The honest figure. A change here is not a failure by itself: update it, and the documentation, knowingly."""
        self.assertEqual(unseen_headers(), (41, 64, 7, 8))


class CounterCaseTests(unittest.TestCase):
    """Written to break the reader after it passed every variant."""

    def read(self, *tables):
        with tempfile.TemporaryDirectory() as folder:
            path = write_deck(Path(folder) / 'deck.pptx', [('Slide', [t], False) for t in tables])
            read = read_tables(path)
            return read, propose(read, path)['confirmation']

    def check(self, *tables, uses=('list',), reference=('ERP',), required=(), announced=None):
        read, _ = self.read(*(t if isinstance(t, str) else table_xml(_plain([HEAD, *t])) for t in tables))
        result = inventory(read, {
            'tables': [{'slide': n, 'table': 1, 'use': use, 'header_rows': [1], 'roles': ROLES} for n, use in enumerate(uses, 1)],
            'reference_system': list(reference), 'required': list(required),
            'announced': announced and {'number': announced, 'slide': 1}})
        return [(f['check'], f['interface']) for f in result['findings']], [n['reason'] for n in result['not_evaluated']], result

    def test_a_direction_written_with_the_two_systems(self):
        found, still_open, _ = self.check(
            [['1', 'ERP', 'Go to Market', 'Go to Market to ERP'], ['2', 'CRM', 'ERP (S4)', 'ERP to CRM'], ['3', 'ERP', 'CRM', 'ERP (S4) vers CRM'],
             ['4', 'A', 'B', 'B => A']], reference=('ERP', 'ERP (S4)'))
        self.assertEqual((found, still_open), ([('DIRECTION_MISMATCH', n) for n in '124'], []))

    def test_other_directions_stay_open(self):
        found, still_open, _ = self.check([['1', 'ERP', 'CRM', 'ERP to WMS'], ['2', 'ERP', 'CRM', 'ERP to CRM / CRM to ERP'],
                                           ['3', 'ERP', 'CRM', 'ERP <-> CRM'], ['4', 'ERP', 'ERP', 'ERP to ERP']])
        self.assertEqual((found, still_open), ([], ['UNKNOWN_DIRECTION'] * 3 + ['REFERENCE_AT_BOTH_ENDS']))

    def test_dashes_and_invisible_characters_do_not_make_two_interfaces(self):
        found, _, _ = self.check([['IF-01', 'ERP\u200b', 'CRM', 'Outbound']], [['IF\u201101', 'ERP', 'CRM', 'Outbound']],
                                 uses=('list', 'repeats'), announced=1)
        self.assertEqual(found, [])

    def test_a_repeated_header_and_a_total_are_set_aside_and_listed(self):
        found, still_open, result = self.check([['1', 'ERP', 'CRM', 'Outbound'], HEAD, ['2', 'CRM', 'ERP', 'Inbound'], ['Total: 2', '', '', '']],
                                               required=('source',), announced=2)
        self.assertEqual((found, still_open, [r['row'] for r in result['skipped_rows']]), ([], [], [3, 5]))
        found, _, _ = self.check([['Total', 'ERP', 'CRM', 'Outbound']], announced=1)   # a system named so is an interface
        self.assertEqual(found, [])

    def test_words_may_follow_a_value_to_specify(self):
        found, _, _ = self.check([['1', 'ERP', 'À définir avec le métier', 'Sortant'], ['2', 'ERP', 'TBD Systems', 'Sortant']], required=('target',))
        self.assertEqual(found, [('VALUE_TO_SPECIFY', '1')])

    def test_inherited_strikethrough_can_be_switched_off_by_the_run(self):
        row = [cell('1', 'whole', True), cell('ERP', '', True), cell('CRM', 'whole', True), cell('Outbound', 'whole', True)]
        found, _, _ = self.check(table_xml([[cell(h) for h in HEAD], row]))
        self.assertEqual(found, [('PARTLY_STRUCK_ROW', '1')])

    def test_tables_that_are_not_lists_are_proposed_as_ignored(self):
        for rows in ([['ID', 'Risk', 'Owner', 'Source'], ['1', 'Late', 'Project', 'Audit']],
                     [['Error code', 'Source', 'Message'], ['401', 'Gateway', 'Not allowed']]):
            _, proposed = self.read(table_xml(_plain(rows)))
            self.assertEqual(proposed['tables'][0]['use'], 'ignore')


if __name__ == '__main__':
    unittest.main()
