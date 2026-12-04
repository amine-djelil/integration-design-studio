"""v1.27 (T-E01 part 2): the step-05 guided HLD / Detailed Design form is served and wired into /review.

The behaviour itself is checked end to end by tests/ui/ui_design_form_e2e.mjs (jsdom, real local server)."""
import re
import tempfile
import threading
import unittest
import http.client
from pathlib import Path

from iaf.web import server

UI = Path(__file__).resolve().parents[1] / 'iaf/ui'


class DesignFormAssetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.http = server(cls.temp.name, demonstration=True)
        cls.thread = threading.Thread(target=cls.http.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown(); cls.http.server_close(); cls.thread.join(); cls.temp.cleanup()

    def get(self, path):
        conn = http.client.HTTPConnection('127.0.0.1', self.http.server_port, timeout=15)
        try:
            conn.request('GET', path, headers={'Host': '127.0.0.1:' + str(self.http.server_port)})
            response = conn.getresponse()
            return response.status, response.getheader('Content-Type', ''), response.read().decode('utf-8')
        finally:
            conn.close()

    def test_script_is_served(self):
        status, kind, body = self.get('/review-forms-design.js')
        self.assertEqual(status, 200)
        self.assertTrue(kind.startswith('text/javascript'))
        self.assertIn('function renderDesignForm', body)
        self.assertIn("architecture-design-details/0.1", body)

    def test_page_loads_it_after_the_shared_helpers_and_has_one_container_in_step_05(self):
        status, _, page = self.get('/review')
        self.assertEqual(status, 200)
        self.assertLess(page.index('/review-forms.js'), page.index('/review-forms-design.js'))
        self.assertEqual(page.count('id="design-form-panel"'), 1)
        step = re.search(r'<section class="panel" id="step-design".*?</section>', page, re.S).group(0)
        self.assertIn('id="design-form-panel"', step)
        self.assertLess(step.index('design-form-panel'), step.index('id="design_details"'))

    def test_no_html_injection_and_no_remote_call(self):
        src = (UI / 'review-forms-design.js').read_text(encoding='utf-8')
        self.assertNotRegex(src, r'innerHTML|outerHTML|insertAdjacentHTML|document\.write')
        self.assertNotRegex(src, r'\bfetch\(|XMLHttpRequest|https?://')
        # The pin is recomputed through the existing repin flow, never computed or invented here.
        self.assertIn('repinInputs()', src)


if __name__ == '__main__':
    unittest.main()
