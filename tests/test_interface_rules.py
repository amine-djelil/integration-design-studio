"""ADR-040: rules of an organization. The expected outcomes were written by hand before the code."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from iaf.i18n import language
from iaf.interface_inventory import FIELDS
from iaf.interface_rules import _KINDS, SEVERITIES as RULE_SEVERITIES, checked, evaluate
from iaf.model import FrameworkError
from iaf.preanalysis import SEVERITIES, accept, document, markdown, propose, run, subject

ROOT = Path(__file__).resolve().parents[1]
DECKS = ROOT / 'tests' / 'fixtures' / 'interface_tables'
PACK_FILE = ROOT / 'examples' / 'interface_rules' / 'synthetic-rules.json'
PACK = json.loads(PACK_FILE.read_text(encoding='utf-8'))
EXPECTED = json.loads((DECKS / 'rules.expected.json').read_text(encoding='utf-8'))
REFERENCE = {'req-0001-en': ['ERP'], 'req-0002-fr': ['PGI'], 'req-0003-en': ['ERP', 'ERP (S4)']}


def judge(rule, *rows, reference=('ERP',), header='Volume'):
    from iaf.interface_inventory import _to_specify
    base = {**dict.fromkeys(FIELDS, ''), 'identifier': 'IF-01', 'source': 'ERP', 'target': 'WMS', 'volume_header': header}
    rows = [{k: '' if _to_specify(v) and k != 'volume_header' else v for k, v in {**base, **row}.items()} for row in rows]
    item = {'identifier': 'IF-01', 'at': [{'slide': 1}], 'rows': rows}
    return evaluate([item], {**PACK, 'rules': [rule]}, reference)[0]['outcomes'][0]


def written(name):
    path = DECKS / (name + '.pptx')
    return subject(path, accept(propose(path, path.name), REFERENCE[name]), rules=PACK)


class RuleTests(unittest.TestCase):
    def test_each_kind_has_its_positive_negative_and_not_evaluable_cases(self):
        rules = {}
        for rule in PACK['rules']:
            rules.setdefault(rule['kind'], rule)
        self.assertEqual(set(rules), set(_KINDS))
        self.assertEqual(RULE_SEVERITIES, tuple(SEVERITIES))
        for kind, cases in EXPECTED['kinds'].items():
            self.assertLessEqual({'RESPECTED', 'VIOLATED', 'NOT_EVALUATED'}, {outcome for outcome, _ in cases})
            for outcome, values in cases:
                with self.subTest(kind=kind, values=values):
                    self.assertEqual(judge(rules[kind], values)['outcome'], outcome)

    def test_the_example_pack_on_the_three_decks(self):
        for name, expected in EXPECTED['decks'].items():
            with self.subTest(deck=name):
                data = written(name)
                got = {'VIOLATED': {}, 'NOT_EVALUATED': {}}
                for remark in data['remarks']:
                    if remark.get('rule'):
                        got[remark['check'].removeprefix('RULE_')][remark['rule']['id']] = [i['interface'] for i in remark['items']]
                self.assertEqual({**got, 'concerns_no_interface': data['rules']['concerns_no_interface']}, expected)

    def test_a_remark_quotes_the_rule_its_source_and_its_owner(self):
        text = markdown(document([written('req-0001-en')]))
        blockers = text[text.index('#### Blockers'):text.index('#### Pending')]
        for part in ('R-03', 'No file exchange between the ERP and the warehouse.', 'Fictional integration handbook, section 3.1',
                     'Fictional warehouse domain', 'IF-03 (“File”)', 'slide 3'):
            self.assertIn(part, blockers)
        self.assertIn('Rule not evaluated', text[text.index('#### Pending'):])
        self.assertIn('Rules that concern no interface of this deck: R-04', text)
        with language('fr'):
            self.assertIn('Règle non évaluée', markdown(document([written('req-0001-en')])))

    def test_what_is_not_certain_is_never_respected(self):
        """Counter-examination: 13 of these 16 cases passed at first."""
        rules = {r['id']: r for r in PACK['rules']}
        volume, api = rules['R-06'], {'pattern': 'API'}
        for expected, rule, rows, options in (
                ('NOT_EVALUATED', volume, [{**api, 'volume': '2 million / day'}], {}),
                ('NOT_EVALUATED', volume, [{**api, 'volume': '> 9000 / day'}], {}),
                ('NOT_EVALUATED', volume, [{**api, 'volume': '50'}], {'header': 'Volume (thousands) / day'}),
                ('VIOLATED', volume, [{**api, 'volume': '50 000'}], {'header': 'Volume/jour'}),
                ('NOT_EVALUATED', volume, [{**api, 'volume': '5000 / year'}], {'header': 'Volume / day'}),
                ('VIOLATED', volume, [{**api, 'volume': '10.500 / day'}], {}),
                ('RESPECTED', volume, [{**api, 'volume': '0,5 / day'}], {}),
                ('NOT_EVALUATED', rules['R-03'], [{'pattern': 'Event / File'}], {}),
                ('NOT_EVALUATED', rules['R-03'], [{'pattern': 'File (daily)'}], {}),
                ('NOT_EVALUATED', rules['R-03'], [{'target': 'WMS Lyon', 'pattern': 'File'}], {}),
                ('RESPECTED', rules['R-03'], [{'target': 'WMS Lyon', 'pattern': 'Event'}], {}),
                ('VIOLATED', rules['R-03'], [{'source': 'ERP (S4)', 'pattern': 'File'}], {'reference': ('ERP', 'ERP (S4)')}),
                ('VIOLATED', rules['R-07'], [{'transport': 'REST'}, {'transport': 'FTP'}], {}),
                ('NOT_EVALUATED', rules['R-07'], [{'transport': ''}, {'transport': 'REST'}, {'transport': 'Kafka'}], {}),
                ('RESPECTED', rules['R-08'], [{'identifier': 'IF\u201101'}], {}),
                ('VIOLATED', rules['R-08'], [{'identifier': 'IF-\u0661\u0662'}], {}),
                ('NOT_EVALUATED', rules['R-05'], [{'pattern': 'Event'}], {'reference': ()})):
            with self.subTest(rule=rule['id'], rows=rows):
                self.assertEqual(judge(rule, *rows, **options)['outcome'], expected)

    def test_patterns_that_no_rule_names_are_listed(self):
        data = written('req-0002-fr')
        self.assertEqual(data['rules']['unnamed_patterns'], [('Fichier', [2, 3, 3])])
        self.assertIn('Patterns of the deck that no rule names: “Fichier” (slides 2, 3)', markdown(document([data])))

    def test_a_pack_that_is_not_valid_is_refused(self):
        def changed(n, **values):
            pack = copy.deepcopy(PACK)
            pack['rules'][n].update(values)
            return pack
        for pack in (changed(0, id='R-02'), changed(0, owner=' '), changed(0, field='colour'), changed(0, kind='script'), changed(2, systems=['ERP', 'erp']),
                     changed(2, systems=['ERP']), changed(5, above='many'), changed(0, extra=1), {**PACK, 'rules': []}, [], None):
            with self.subTest(pack=str(pack)[-60:]), self.assertRaises(FrameworkError):
                checked(pack)

    def test_a_pack_kept_in_a_git_repository_is_refused_unless_synthetic(self):
        deck = DECKS / 'req-0001-en.pptx'
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'repo' / '.git').mkdir(parents=True)
            rules = Path(folder) / 'repo' / 'rules.json'
            rules.write_text(json.dumps({**PACK, 'classification': 'internal'}), encoding='utf-8', newline='\n')
            with self.assertRaises(FrameworkError) as ctx:
                run([deck], Path(folder) / 'out', 'internal', rules=rules)
            self.assertEqual(ctx.exception.code, 'RULES_IN_GIT')
            run([deck], Path(folder) / 'out', 'internal', rules=PACK_FILE)
            self.assertEqual(run([deck], Path(folder) / 'out', 'internal', ['req-0001-en.pptx=ERP'], rules=PACK_FILE)[1], 0)
            self.assertIn('R-03', (Path(folder) / 'out' / 'preanalysis.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
