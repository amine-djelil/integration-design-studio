"""w4-ui: the review workbench preview API reports what the PPTX intake did not read (keys `hidden` and
`not_extracted`), for the synthetic realistic deck only; text-only decks keep the unchanged preview shape."""
import base64
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest

from iaf.web import server

FIXTURES = Path(__file__).resolve().parents[1] / 'iaf/fixtures'


def document(path):
    return {'name': path.name, 'content_base64': base64.b64encode(path.read_bytes()).decode('ascii')}


class PreviewIntakeGapsHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.http = server(cls.temp.name, demonstration=True)
        cls.thread = threading.Thread(target=cls.http.serve_forever, daemon=True)
        cls.thread.start()
        cls.token = cls.post('/api/bootstrap', None, auth=False)[1]['token']

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.thread.join()
        cls.temp.cleanup()

    @classmethod
    def post(cls, path, data, auth=True):
        conn = http.client.HTTPConnection('127.0.0.1', cls.http.server_port, timeout=30)
        headers = {'Host': '127.0.0.1:' + str(cls.http.server_port)}
        if auth:
            headers['X-IAF-Token'] = cls.token
        body = None
        if data is not None:
            headers['Content-Type'] = 'application/json'
            body = json.dumps(data).encode('utf-8')
        try:
            conn.request('GET' if data is None else 'POST', path, body=body, headers=headers)
            res = conn.getresponse()
            return res.status, json.loads(res.read())
        finally:
            conn.close()

    def test_realistic_deck_preview_carries_the_gap_keys(self):
        status, body = self.post('/api/review/preview', document(FIXTURES / 'realistic_deck/source.pptx'))
        self.assertEqual(status, 200, body)
        slides = {s['number']: s for s in body['slides']}
        self.assertEqual(len(slides), 33)
        self.assertEqual(sorted(n for n, s in slides.items() if s.get('hidden')), [9, 31])
        gaps = {n: s['not_extracted'] for n, s in slides.items() if 'not_extracted' in s}
        # w6-charts: charts are read from their data cache, so slides 8 and 27 are no longer gaps.
        self.assertEqual(sorted(gaps), [5, 10, 11, 17, 21, 32])
        self.assertEqual(sorted(n for n, s in slides.items() if 'charts' in s), [8, 21, 27])
        # v1.31: extracted text probably not visible on the slide (still quotable): counts per kind.
        self.assertEqual({n: s['text_warnings'] for n, s in slides.items() if 'text_warnings' in s},
                         {24: {'text_off_slide': 1}, 25: {'text_invisible_color': 1}})
        self.assertIn('chart-category north=12000', slides[8]['charts'][0])
        self.assertEqual(gaps[11], {'alt_text': 1, 'picture': 1})
        self.assertEqual(gaps[5], {'speaker_notes': 1})
        # Slides without text are shown as "no text" by the UI from the empty text itself.
        self.assertEqual(sorted(n for n, s in slides.items() if not s['text'].strip()), [17, 18])
        self.assertEqual(body['visual_content'], 'NOT_EXTRACTED')

    def test_benchmark_and_demo_decks_have_no_gap_keys(self):
        decks = [FIXTURES / 'evidence/synthetic-orders.pptx',
                 *sorted((FIXTURES / 'architecture_benchmark/cases').glob('*/source.pptx'))]
        self.assertGreater(len(decks), 1)
        for deck in decks:
            status, body = self.post('/api/review/preview', document(deck))
            self.assertEqual(status, 200, (deck, body))
            for s in body['slides']:
                self.assertEqual(set(s), {'number', 'text', 'truncated'}, (deck, s['number']))
                self.assertTrue(s['text'].strip(), (deck, s['number']))


if __name__ == '__main__':
    unittest.main()
