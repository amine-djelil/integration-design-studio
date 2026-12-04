"""v1.27 (T-E01 part 2): the step 04 guided organisation form is served, referenced and wired without HTML injection."""
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from iaf.web import server

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / 'iaf/ui'


class OrgFormAssetTests(unittest.TestCase):
    def test_asset_is_served_as_javascript(self):
        http_server = server(tempfile.mkdtemp(), demonstration=True)
        thread = threading.Thread(target=http_server.serve_forever, daemon=True)
        thread.start()
        try:
            conn = http.client.HTTPConnection('127.0.0.1', http_server.server_port, timeout=10)
            conn.request('GET', '/review-forms-org.js', headers={'Host': '127.0.0.1:' + str(http_server.server_port)})
            response = conn.getresponse()
            body = response.read().decode('utf-8')
            conn.close()
        finally:
            http_server.shutdown(); http_server.server_close(); thread.join()
        self.assertEqual(response.status, 200)
        self.assertTrue(response.getheader('Content-Type').startswith('text/javascript'))
        self.assertIn('function renderOrgForm', body)

    def test_page_references_script_and_container(self):
        page = (UI / 'review.html').read_text(encoding='utf-8')
        self.assertLess(page.index('/review-forms.js'), page.index('/review-forms-org.js'))
        step = page[page.index('id="step-organization"'):page.index('id="step-design"')]
        self.assertIn('<div id="org-form"></div>', step)
        self.assertLess(step.index('id="org-form"'), step.index('id="organization_pack"'))

    def test_script_is_safe_and_covers_both_contracts(self):
        script = (UI / 'review-forms-org.js').read_text(encoding='utf-8')
        self.assertNotIn('innerHTML', script)
        self.assertNotRegex(script, r'fetch\(|XMLHttpRequest|https?://(?!example|…)')
        for text in ('organization-policy-pack/0.1', 'organization-design-context/0.1', 'crypto.subtle',
                     'repinInputs()', "'declared_approved'", "'document_claim'"):
            self.assertIn(text, script)
        # Its own French block is valid JSON and non-empty.
        block = re.search(r'Object\.assign\(IAF_FR, (\{.*?\n\})\);', script, re.S).group(1)
        self.assertGreater(len(json.loads(block)), 50)


@unittest.skipUnless(os.environ.get('JSDOM_PATH') and shutil.which('node'), 'set JSDOM_PATH to run the jsdom e2e')
class OrgFormE2ETests(unittest.TestCase):
    def test_build_pack_and_context_then_review(self):
        root = tempfile.mkdtemp()
        env = {**os.environ, 'PYTHONPATH': str(ROOT)}
        proc = subprocess.Popen([sys.executable, '-m', 'iaf', 'app', '--demo', '--root', root],
                                cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8')
        try:
            line = proc.stdout.readline()
            url = json.loads(line[line.index('{'):])['url'].rstrip('/')
            run = subprocess.run(['node', str(ROOT / 'tests/ui/ui_org_form_e2e.mjs'), url, str(UI)],
                                 capture_output=True, text=True, timeout=240, encoding='utf-8')
            self.assertEqual(run.returncode, 0, run.stdout[-2000:] + run.stderr[-2000:])
            self.assertTrue(json.loads(run.stdout)['report_lists_policy'])
        finally:
            proc.terminate(); proc.wait(10); proc.stdout.close(); shutil.rmtree(root, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
