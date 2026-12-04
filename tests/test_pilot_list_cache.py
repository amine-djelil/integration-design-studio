"""T-A03 — the project list reuses verified rows until anything they depend on changes."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from iaf.pilot import Pilot, demo_input


class ListCacheTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app = Pilot(self.temp.name, demonstration=True)
        self.record = self.app.create(demo_input())
        self.path = self.app.project(self.record['id'])

    def calls(self):
        with patch.object(Pilot, 'read', wraps=self.app.read) as spy:
            rows = self.app.list()
        return rows, spy.call_count

    def test_second_listing_does_not_replay(self):
        first, n1 = self.calls()
        second, n2 = self.calls()
        self.assertEqual((n1, n2), (1, 0))
        self.assertFalse(first[0]['cached']); self.assertTrue(second[0]['cached'])
        strip = lambda r: {k: v for k, v in r.items() if k != 'cached'}
        self.assertEqual(strip(first[0]), strip(second[0]))
        self.assertTrue((self.path / 'list-cache.json').is_file())

    def test_opening_a_project_does_not_invalidate_the_row(self):
        self.app.list()
        self.app.get(self.record['id'])
        self.assertEqual(self.calls()[1], 0)

    def test_new_revision_decision_and_engine_change_invalidate(self):
        self.app.list()
        data = demo_input(); data['objective'] += ' révision'
        self.app.update(self.record['id'], data, 1)
        rows, n = self.calls(); self.assertEqual((n, rows[0]['revision']), (1, 2))
        record = self.app.get(self.record['id'])
        self.app.decide(record['id'], {'run': record['run'], 'outcome': 'defer', 'confirmed': True, 'resolutions': {},
                                       'rationale': 'SYNTHETIC TEST ONLY'})
        self.assertEqual(self.calls()[1], 1)
        with patch('iaf.engine.fingerprint', return_value='e' * 64), patch('iaf.service.fingerprint', return_value='e' * 64), \
             patch('iaf.design.fingerprint', return_value='e' * 64):
            rows, n = self.calls()
        self.assertEqual((n, rows[0]['replay']), (1, 'IDENTICAL_UNDER_CURRENT_ENGINE'))

    def test_tampering_after_caching_is_detected_at_next_listing(self):
        self.app.list()
        target = self.path / 'generations' / '1' / 'input.json'
        data = json.loads(target.read_text(encoding='utf-8')); data['objective'] += ' altéré'
        target.write_text(json.dumps(data), encoding='utf-8', newline='\n')
        rows, n = self.calls()
        self.assertEqual((n, rows[0]['mode']), (1, 'IntegrityError'))
        self.assertEqual(rows[0]['error']['code'], 'PROJECT_INTEGRITY')
        self.assertEqual(self.calls()[1], 1)  # errors are never cached

    def test_corrupt_or_foreign_cache_is_ignored(self):
        self.app.list()
        (self.path / 'list-cache.json').write_text('{not json', encoding='utf-8', newline='\n')
        self.assertEqual(self.calls()[1], 1)
        cache = json.loads((self.path / 'list-cache.json').read_text(encoding='utf-8'))
        cache['row']['id'] = 'p-' + '0' * 32
        (self.path / 'list-cache.json').write_text(json.dumps(cache), encoding='utf-8', newline='\n')
        self.assertEqual(self.calls()[1], 1)

    def test_demonstration_mode_is_part_of_the_signature(self):
        self.app.list()
        other = Pilot(self.temp.name)
        with patch.object(Pilot, 'read', wraps=other.read) as spy:
            other.list()
        self.assertEqual(spy.call_count, 1)


if __name__ == '__main__':
    unittest.main()
