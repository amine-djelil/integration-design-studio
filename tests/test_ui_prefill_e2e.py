"""v1.32 jsdom end-to-end check of the Design entry pre-fill (tests/ui/ui_prefill_e2e.mjs, server tests/ui/prefill_server.py):
import a document, prepare the prompt, paste a mocked answer, accept / edit / reject, save, reload (English); server-side
call with a per-call consent and a mocked transport (French).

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
class PrefillE2ETests(unittest.TestCase):
    def test_prefill_from_a_document(self):
        work = Path(tempfile.mkdtemp())
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, work, True)
        self.addCleanup(shutil.rmtree, root, True)
        log = work / 'transport.jsonl'
        env = {**os.environ, 'PYTHONPATH': str(ROOT)}
        proc = subprocess.Popen([sys.executable, str(ROOT / 'tests/ui/prefill_server.py'), str(root), str(log)], cwd=ROOT, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8')
        try:
            line = proc.stdout.readline()
            url = json.loads(line[line.index('{'):])['url'].rstrip('/')
            run = subprocess.run(['node', str(ROOT / 'tests/ui/ui_prefill_e2e.mjs'), url, str(UI), str(log)],
                                 capture_output=True, text=True, timeout=300, encoding='utf-8')
            self.assertEqual(run.returncode, 0, run.stdout[-3000:] + run.stderr[-3000:])
            self.assertIn('OK ui_prefill_e2e', run.stdout)
        finally:
            proc.terminate()
            proc.wait(10)
            proc.stdout.close()


if __name__ == '__main__':
    unittest.main()
