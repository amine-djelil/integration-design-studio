"""ADR-037 jsdom end-to-end check of "Search by meaning" in the review workbench (tests/ui/ui_semantic_e2e.mjs).

Set JSDOM_PATH to jsdom's entry file (as for the other jsdom e2e tests) to run it."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / 'iaf/ui'


@unittest.skipUnless(os.environ.get('JSDOM_PATH') and shutil.which('node'), 'set JSDOM_PATH to run the jsdom e2e')
class SemanticToggleE2ETests(unittest.TestCase):
    def test_search_by_meaning_toggle(self):
        from iaf.embeddings import HashEmbedder, build
        from iaf.knowledge import load_index
        work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, work, True)
        build(load_index(), HashEmbedder(), work / 'index')
        env = {**os.environ, 'PYTHONPATH': str(ROOT)}
        proc = subprocess.Popen([sys.executable, '-m', 'iaf', 'app', '--demo', '--root', str(work / 'root'),
                                 '--embedding-index', str(work / 'index')], cwd=ROOT, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8')
        try:
            line = proc.stdout.readline()
            status = json.loads(line[line.index('{'):])
            self.assertEqual(status['search_by_meaning'], 'ENABLED_PER_CALL_CONSENT')
            run = subprocess.run(['node', str(ROOT / 'tests/ui/ui_semantic_e2e.mjs'), status['url'].rstrip('/'), str(UI)],
                                 capture_output=True, text=True, timeout=300, encoding='utf-8')
            self.assertEqual(run.returncode, 0, run.stdout[-3000:] + run.stderr[-3000:])
            self.assertIn('OK ui_semantic_e2e', run.stdout)
        finally:
            proc.terminate()
            proc.wait(10)
            proc.stdout.close()


if __name__ == '__main__':
    unittest.main()
