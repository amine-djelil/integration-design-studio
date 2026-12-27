"""ADR-038: local route and panel of the interface inventory.

The panel check (tests/ui/ui_interfaces_e2e.mjs) needs jsdom: set JSDOM_PATH to its entry file, as for the other jsdom tests."""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from iaf.model import FrameworkError
from iaf.review_workbench import interfaces, preanalysis

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / 'iaf/ui'
DECK = ROOT / 'tests/fixtures/interface_tables/req-0002-fr.pptx'


def source(path=DECK, name=None):
    return {'name': name or path.name, 'content_base64': base64.b64encode(path.read_bytes()).decode('ascii')}


class RouteTests(unittest.TestCase):
    def test_proposal_then_systems_then_inventory(self):
        answer = interfaces({'source': source()})
        confirmation = {**answer['confirmation'], 'reference_system': ['PGI']}
        self.assertEqual([t['hidden'] for t in answer['tables']], [False, False, True, False, False])
        self.assertEqual(interfaces({'source': source(), 'tables': confirmation['tables']}), {'systems': answer['systems'], 'unlinked': []})
        result = interfaces({'source': source(), 'confirmation': confirmation})
        self.assertEqual((result['schema'], len(result['findings'])), ('interface-inventory/0.1', 5))

    def refused(self, code, data, **options):
        with self.assertRaises(FrameworkError) as ctx:
            interfaces(data, **options)
        self.assertEqual(ctx.exception.code, code)

    def test_draft_then_document(self):
        draft = preanalysis({'source': source()})
        self.assertEqual((draft['status'], draft['source_name']), ('TO_CONFIRM', DECK.name))
        self.assertEqual(preanalysis({'source': source(), 'previous': draft})['reused_from'], DECK.name)
        confirmation = {**draft, 'status': 'CONFIRMED', 'inventory': {**draft['inventory'], 'reference_system': ['PGI']}}
        answer = preanalysis({'source': source(), 'confirmation': confirmation})
        self.assertIn('REQ-0002', answer['markdown'])
        self.assertEqual(answer['confirmation'], confirmation)
        for code, data, options in (('PREANALYSIS_CONFIRMATION', {'source': source(), 'confirmation': draft}, {}),
                                    ('REQUEST_INVALID', {'source': source(), 'previous': draft, 'confirmation': draft}, {}),
                                    ('REQUEST_INVALID', {}, {}), ('REVIEW_SOURCE', {'source': source(ROOT / 'README.md')}, {}),
                                    ('REVIEW_DEMO_ONLY', {'source': source()}, {'demonstration': True})):
            with self.subTest(code=code), self.assertRaises(FrameworkError) as ctx:
                preanalysis(data, **options)
            self.assertEqual(ctx.exception.code, code)

    def test_refusals(self):
        self.refused('REQUEST_INVALID', {})
        self.refused('REQUEST_INVALID', {'source': source(), 'tables': [], 'confirmation': {}})
        self.refused('CONTRACT_INVALID', {'source': source(), 'confirmation': {}})
        self.refused('CONTRACT_INVALID', {'source': source(), 'tables': 'all'})
        self.refused('REVIEW_DEMO_ONLY', {'source': source()}, demonstration=True)
        self.refused('REVIEW_SOURCE', {'source': source(ROOT / 'README.md')})


@unittest.skipUnless(os.environ.get('JSDOM_PATH') and shutil.which('node'), 'set JSDOM_PATH to run the jsdom e2e')
class PanelE2ETests(unittest.TestCase):
    def test_interface_inventory_panel(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        proc = subprocess.Popen([sys.executable, '-m', 'iaf', 'app', '--root', str(root)], cwd=ROOT,
                                env={**os.environ, 'PYTHONPATH': str(ROOT)},
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8')
        try:
            line = proc.stdout.readline()
            url = json.loads(line[line.index('{'):])['url'].rstrip('/')
            run = subprocess.run(['node', str(ROOT / 'tests/ui/ui_interfaces_e2e.mjs'), url, str(UI)],
                                 capture_output=True, text=True, timeout=300, encoding='utf-8')
            self.assertEqual(run.returncode, 0, run.stdout[-3000:] + run.stderr[-3000:])
            self.assertIn('OK ui_interfaces_e2e', run.stdout)
        finally:
            proc.terminate()
            proc.wait(10)
            proc.stdout.close()


if __name__ == '__main__':
    unittest.main()
