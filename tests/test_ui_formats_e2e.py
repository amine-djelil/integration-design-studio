"""v1.31 jsdom end-to-end check of both entry points with every specification format and "Import from a link"
(tests/ui/ui_formats_e2e.mjs, server tests/ui/formats_server.py: downloads enabled, injected transport, no network).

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
class FormatsE2ETests(unittest.TestCase):
    def test_every_format_in_both_entries_and_link_import(self):
        work = Path(tempfile.mkdtemp())
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, work, True)
        self.addCleanup(shutil.rmtree, root, True)
        log = work / 'transport.jsonl'
        env = {**os.environ, 'PYTHONPATH': str(ROOT)}
        proc = subprocess.Popen([sys.executable, str(ROOT / 'tests/ui/formats_server.py'), str(root), str(log)], cwd=ROOT, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8')
        try:
            line = proc.stdout.readline()
            url = json.loads(line[line.index('{'):])['url'].rstrip('/')
            run = subprocess.run(['node', str(ROOT / 'tests/ui/ui_formats_e2e.mjs'), url, str(UI), str(log)],
                                 capture_output=True, text=True, timeout=300, encoding='utf-8')
            self.assertEqual(run.returncode, 0, run.stdout[-3000:] + run.stderr[-3000:])
            self.assertIn('OK ui_formats_e2e', run.stdout)
        finally:
            proc.terminate()
            proc.wait(10)
            proc.stdout.close()


if __name__ == '__main__':
    unittest.main()
