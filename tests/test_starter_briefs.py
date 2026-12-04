"""v1.27 (T-E03): declarative starter briefs for common topologies."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from iaf.design_contracts import check_brief
from iaf.model import FrameworkError
from iaf.starter_briefs import DIRECTORY, check_catalog, load
from iaf.styles import STYLE_IDS

ROOT = Path(__file__).resolve().parents[1]
TOPOLOGIES = {'pubsub-fanout', 'file-transfer-b2b', 'saga-compensation', 'api-led-layers'}


class StarterBriefTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load()

    def test_catalogue_covers_the_four_topologies(self):
        self.assertEqual({e['id'] for e in self.catalog['entries']}, TOPOLOGIES)
        self.assertEqual(self.catalog['assurance'], 'starter-not-a-design')

    def test_every_entry_is_a_valid_design_brief(self):
        for entry in self.catalog['entries']:
            with self.subTest(entry=entry['id']):
                self.assertEqual(check_brief(copy.deepcopy(entry['brief'])), entry['brief'])
                brief = entry['brief']
                self.assertEqual(brief['schema'], 'design-brief/0.1')
                for key in ('requirements', 'participants', 'contracts', 'steps'):
                    self.assertTrue(brief[key], key)
                self.assertGreaterEqual(len(brief['unknowns']), 1)

    def test_entries_seed_the_studio_and_the_review_skeleton(self):
        for entry in self.catalog['entries']:
            with self.subTest(entry=entry['id']):
                studio = entry['studio']
                self.assertEqual(studio['objective'], entry['brief']['objective'])
                self.assertTrue(studio['acceptance'] and studio['business_object'] and studio['source_hint'] and studio['target_hint'])
                self.assertTrue(entry['review_style'] is None or entry['review_style'] in STYLE_IDS)

    def test_references_are_citations_only(self):
        for entry in self.catalog['entries']:
            for ref in entry['references']:
                self.assertEqual(set(ref), {'title', 'url', 'section', 'publisher'})
                self.assertTrue(ref['url'].startswith('https://'))

    def test_limits_say_the_studio_proposes_the_matching_pattern_without_choosing(self):
        # ADR-035: each starter maps to its Studio catalogue pattern; the architect chooses.
        for entry in self.catalog['entries']:
            text = ' '.join(entry['limits'])
            self.assertIn('matching catalogue pattern (' + entry['studio']['pattern'] + ')', text)
            self.assertIn('the starter does not choose it', text)
            self.assertIn('not a design', text)

    def test_placeholder_contracts_are_visible(self):
        for entry in self.catalog['entries']:
            for contract in entry['brief']['contracts']:
                self.assertEqual(contract['sha256'], '0' * 64)

    def test_invalid_catalogues_are_refused(self):
        raw = json.loads((DIRECTORY / 'starter-briefs.json').read_text(encoding='utf-8'))
        broken = copy.deepcopy(raw)
        broken['entries'][0]['brief']['steps'][0]['source'] = 'nobody'
        with self.assertRaises(FrameworkError):
            check_catalog(broken)
        duplicate = copy.deepcopy(raw)
        duplicate['entries'].append(copy.deepcopy(raw['entries'][0]))
        with self.assertRaises(FrameworkError):
            check_catalog(duplicate)
        style = copy.deepcopy(raw)
        style['entries'][0]['review_style'] = 'no-such-style'
        with self.assertRaises(FrameworkError):
            check_catalog(style)
        cycle = copy.deepcopy(raw)
        deps = cycle['entries'][0]['brief']['dependencies']
        deps.append({'before': deps[0]['after'], 'after': deps[0]['before']})
        with self.assertRaises(FrameworkError):
            check_catalog(cycle)

    def test_duplicate_ids_across_files_are_refused(self):
        raw = (DIRECTORY / 'starter-briefs.json').read_text(encoding='utf-8')
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'a.json').write_text(raw, encoding='utf-8', newline='\n')
            Path(tmp, 'b.json').write_text(raw.replace('"id": "iaf-starter-briefs"', '"id": "copy"'), encoding='utf-8', newline='\n')
            with self.assertRaises(FrameworkError):
                load(tmp)

    def test_skeleton_accepts_a_starter_brief(self):
        """A starter brief is a valid input for the review decision skeleton (no new engine path)."""
        from iaf.review_workbench import decision_skeleton_inputs, example
        assessment = example()['assessment']
        entry = next(e for e in self.catalog['entries'] if e['id'] == 'api-led-layers')
        try:
            answer = decision_skeleton_inputs({'style': entry['review_style'], 'brief': entry['brief'],
                                               'assessment': assessment, 'id': 'decision-starter', 'title': 'Starter'})
        except FrameworkError as exc:
            self.assertEqual(exc.code, 'SKELETON_NO_LINK')  # the brief was accepted; only control coverage is missing
            return
        self.assertEqual(answer['decision']['brief'], entry['brief'])

    def test_served_by_the_local_api(self):
        from iaf.web import server
        import threading
        import urllib.request
        with tempfile.TemporaryDirectory() as tmp:
            httpd = server(tmp, demonstration=True)
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                base = 'http://127.0.0.1:%d' % httpd.server_address[1]
                token = json.loads(urllib.request.urlopen(base + '/api/bootstrap').read())['token']
                request = urllib.request.Request(base + '/api/brief-catalog', headers={'X-IAF-Token': token})
                served = json.loads(urllib.request.urlopen(request).read())
            finally:
                httpd.shutdown()
                httpd.server_close()
        self.assertEqual([e['id'] for e in served['entries']], [e['id'] for e in self.catalog['entries']])

    def test_packaged(self):
        text = (ROOT / 'pyproject.toml').read_text(encoding='utf-8')
        self.assertIn('"brief_catalog/*.json"', text)


if __name__ == '__main__':
    unittest.main()
