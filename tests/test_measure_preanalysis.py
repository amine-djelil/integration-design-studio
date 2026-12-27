"""tools/measure_preanalysis.py: the fictional example gives the figures computed by hand in EXPECTED.json."""
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / 'evaluation' / 'preanalysis-measure' / 'example'
EXPECTED = json.loads((EXAMPLE / 'EXPECTED.json').read_text(encoding='utf-8'))


class MeasureTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name) / 'measure'
        shutil.copytree(EXAMPLE, self.folder)

    def run_tool(self, *options):
        return subprocess.run([sys.executable, str(ROOT / 'tools' / 'measure_preanalysis.py'), str(self.folder), *options],
                              capture_output=True, text=True, encoding='utf-8')

    def decide(self, answer):
        path = self.folder / 'decisions.csv'
        with path.open(encoding='utf-8-sig', newline='') as stream:
            rows = list(csv.DictReader(stream))
        for row in rows:
            row['decision'] = answer(row)
        with path.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, rows[0], delimiter=';')   # as Excel saves it in French
            writer.writeheader()
            writer.writerows(rows)

    def test_the_example_before_and_after_the_decisions(self):
        run = self.run_tool()
        self.assertEqual((run.returncode, json.loads(run.stdout)), (2, EXPECTED['before_decisions']))
        self.decide(lambda row: {('IF-05', 'STRUCK_ROW'): 'yes', ('F-03', 'DIRECTION_MISMATCH'): 'non' if row['remark_type'] else ''}.get(
            (row['finding_interface'], row['finding_type']), 'right' if row['deck'] == 'req-0001-en' and row['finding_type'] == 'COUNT_MISMATCH' else ''))
        for _ in range(2):   # the answers are kept from one run to the next
            run = self.run_tool()
            self.assertEqual((run.returncode, json.loads(run.stdout)), (0, EXPECTED['after_decisions']))

    def test_nothing_of_the_decks_is_printed(self):
        outputs = [self.run_tool()]
        for text in ('interface,field,type,on_table,minutes\nSECRET-1,volume,SECRET-2,yes,3\n', 'SECRET-3\nSECRET-4\n',
                     'interface,field,type,on_table,minutes\nSECRET-5,volume,OTHER,yes,SECRET-6\n'):
            (self.folder / 'req-0001-en.remarks.csv').write_text(text, encoding='utf-8', newline='\n')
            outputs.append(self.run_tool())
            self.assertEqual(outputs[-1].returncode, 4)
        (self.folder / 'req-0001-en.inventory.json').write_text('{"SECRET-7": 1}', encoding='utf-8', newline='\n')
        outputs.append(self.run_tool())
        for run in outputs:
            for text in ('SECRET', 'IF-0', 'F-0', 'req-0', 'Traceback', str(self.folder)):
                self.assertNotIn(text, run.stdout + run.stderr)

    def test_a_folder_in_a_git_repository_is_refused(self):
        (self.folder / '.git').mkdir()
        self.assertEqual(self.run_tool().returncode, 4)
        self.assertFalse((self.folder / 'decisions.csv').exists())
        self.assertEqual(self.run_tool('--synthetic').returncode, 2)


if __name__ == '__main__':
    unittest.main()
