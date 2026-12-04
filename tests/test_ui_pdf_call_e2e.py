"""v1.30 jsdom end-to-end checks of the review workbench: PDF intake (tests/ui/ui_pdf_e2e.mjs) and the server-side model
call with a mocked transport (tests/ui/ui_assist_call_e2e.mjs, server tests/ui/assist_call_server.py).

Set JSDOM_PATH to jsdom's entry file (as for the other jsdom e2e tests) to run them."""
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
class PdfAndCallE2ETests(unittest.TestCase):
    def run_script(self, name, command, extra_args=()):
        work = Path(tempfile.mkdtemp())
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, work, True)
        self.addCleanup(shutil.rmtree, root, True)
        extra = [str(work / a) for a in extra_args]
        env = {**os.environ, 'PYTHONPATH': str(ROOT)}
        proc = subprocess.Popen(command + [str(root)] + extra, cwd=ROOT, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8')
        try:
            line = proc.stdout.readline()
            url = json.loads(line[line.index('{'):])['url'].rstrip('/')
            run = subprocess.run(['node', str(ROOT / 'tests/ui' / name), url, str(UI)] + extra,
                                 capture_output=True, text=True, timeout=300, encoding='utf-8')
            self.assertEqual(run.returncode, 0, run.stdout[-3000:] + run.stderr[-3000:])
            return run.stdout
        finally:
            proc.terminate()
            proc.wait(10)
            proc.stdout.close()

    def test_pdf_intake_in_the_workbench(self):
        output = self.run_script('ui_pdf_e2e.mjs', [sys.executable, '-m', 'iaf', 'app', '--demo', '--root'])
        self.assertIn('OK ui_pdf_e2e', output)

    def test_server_side_model_call_with_mocked_transport(self):
        output = self.run_script('ui_assist_call_e2e.mjs', [sys.executable, str(ROOT / 'tests/ui/assist_call_server.py')],
                                 extra_args=('transport.jsonl',))
        self.assertIn('OK ui_assist_call_e2e', output)


if __name__ == '__main__':
    unittest.main()
