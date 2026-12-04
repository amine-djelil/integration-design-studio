"""Regression only: test independent handwritten expectations on four domains."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from iaf.model import FrameworkError
from tools.check_stress_corpus import replay

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT/'examples/stress/synthetic-architecture-corpus.json'


class StressCorpusTests(unittest.TestCase):
    def setUp(self):
        self.corpus = json.loads(CORPUS.read_text(encoding='utf-8'))

    def test_four_distinct_architecture_domains_and_oracles(self):
        result = replay(self.corpus)
        self.assertEqual(result['status'], 'MATCH')
        self.assertEqual(result['count'], 4)
        self.assertEqual(result['expected_checks'], 20)
        self.assertEqual({r['id'] for r in result['cases']}, {
            'edi-order-ack', 'stock-event-vs-bulk', 'file-vs-api-cutoff', 'agent-side-effect-approval'})
        self.assertTrue(all(x['result'] == 'MATCH' for x in result['cases']))
        self.assertIn('NOT_EXPERT_ARCHITECTURE_VALIDATION', result['scope'])

    def test_corrupted_manual_oracle_is_detected(self):
        self.corpus['cases'][0]['expected']['mandatory_conflicts']['sync'] = []
        result = replay(self.corpus)
        self.assertEqual(result['status'], 'MISMATCH')
        self.assertEqual(result['cases'][0]['result'], 'MISMATCH')
        self.assertIn('mandatory_conflicts/sync', result['cases'][0]['issues'][0])

    def test_alternative_omitted_from_fixture_is_rejected(self):
        self.corpus['cases'][1]['scenario']['effects'].pop('events')
        with self.assertRaises(FrameworkError) as err:
            replay(self.corpus)
        self.assertEqual(err.exception.code, 'STRESS_CORPUS')

    def test_incomplete_mandatory_criterion_is_rejected(self):
        self.corpus['cases'][2]['baseline']['file'].pop('cutoff')
        with self.assertRaises(FrameworkError) as err:
            replay(self.corpus)
        self.assertEqual(err.exception.code, 'STRESS_CORPUS')

    def test_schema_change_is_rejected(self):
        self.corpus['schema'] = 'new-unsupported/1.0'
        with self.assertRaises(FrameworkError) as err:
            replay(self.corpus)
        self.assertEqual(err.exception.code, 'STRESS_CORPUS')

    def test_duplicate_domain_is_rejected(self):
        self.corpus['cases'].append(copy.deepcopy(self.corpus['cases'][0]))
        with self.assertRaises(FrameworkError) as err:
            replay(self.corpus)
        self.assertEqual(err.exception.code, 'STRESS_CORPUS')

    def test_cli_output_matches_and_is_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            target = p/'report.json'
            proc = subprocess.run([sys.executable, '-m', 'tools.check_stress_corpus',
                                   '--corpus', str(CORPUS), '--output', str(target)],
                                  cwd=ROOT, capture_output=True, text=True, timeout=30, encoding='utf-8')
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn('"status": "MATCH"', proc.stdout)
            self.assertEqual(json.loads(target.read_text(encoding='utf-8')), replay(self.corpus))

    def test_cli_refuses_to_overwrite_existing_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'report.json'
            p.write_text('keep', encoding='utf-8', newline='\n')
            proc = subprocess.run([sys.executable, '-m', 'tools.check_stress_corpus',
                                   '--corpus', str(CORPUS), '--output', str(p)],
                                  cwd=ROOT, capture_output=True, text=True, timeout=30, encoding='utf-8')
            self.assertNotEqual(proc.returncode, 0)
            self.assertEqual(p.read_text(encoding='utf-8'), 'keep')

    def test_not_confused_with_independent_architect_reviews(self):
        output = replay(self.corpus)
        self.assertNotIn('expert_validation', output)
        self.assertNotIn('approved', output)
        self.assertIn('SYNTHETIC_REGRESSION', output['scope'])


if __name__=='__main__':
    unittest.main()
