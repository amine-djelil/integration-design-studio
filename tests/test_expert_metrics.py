"""Chantier 6 — external review metrics are counted from human records, never self-graded."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from iaf.decision_evaluation import evaluate
from iaf.expert_metrics import check_record, compute, iaf_items, render, template
from iaf.model import FrameworkError, digest, read_json

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / 'iaf/fixtures/architecture_benchmark/cases/sap-synchronous-order'


class ExpertMetricsTests(unittest.TestCase):
    def setUp(self):
        self.result = evaluate(read_json(CASE / 'decision.json'), CASE / 'source.pptx', read_json(CASE / 'assessment.json'), style='erp-sync-api')
        self.items = sorted(iaf_items(self.result))
        self.assertTrue(any(k.startswith('reference:ref.erp.timeout') for k in self.items))

    def record(self, reviewer, blind=True, independent=True):
        rec = template(self.result, 'sap', reviewer)
        rec['reviewed_before_iaf_outputs'] = blind
        rec['independence_declared'] = independent
        rec['findings'] = [
            {'id': 'f1', 'statement': 'Timeout semantics undefined', 'severity': 'blocking', 'matched_iaf_items': ['reference:ref.erp.timeout']},
            {'id': 'f2', 'statement': 'Two idempotency keys compete', 'severity': 'major',
             'matched_iaf_items': [k for k in self.items if k.startswith('finding:DIVERGENT_DECLARATIONS')][:1]},
            {'id': 'f3', 'statement': 'No SAP sizing for 10k orders/day peaks', 'severity': 'major', 'matched_iaf_items': []},
        ]
        rec['iaf_item_judgements'] = [{'iaf_item': k, 'relevant': not k.startswith('open:DECLARED_UNCERTAINTY'), 'comment': 'x'} for k in self.items]
        return rec

    def test_metrics_count_apport_rappel_precision(self):
        metrics = compute([self.record('arch-a'), self.record('arch-b', blind=False)], self.result)
        a = metrics['reviewers'][0]
        self.assertAlmostEqual(a['rappel'], 2 / 3)
        self.assertGreater(a['apport'], 0)
        self.assertEqual(len(a['missed_by_iaf']), 1)
        self.assertEqual(metrics['summary']['blind_independent_records'], 1)
        self.assertEqual(metrics['summary']['go_no_go'], 'GO')
        text = render(metrics)
        self.assertIn('No SAP sizing', text)
        self.assertIn('Limits', text)

    def test_reference_control_is_listed_once(self):
        from iaf.expert_metrics import iaf_items
        result = {'findings': [], 'declared_conflicts': [],
                  'open_points': [{'option_id': None, 'criterion_id': None, 'kind': 'REFERENCE_CONTROL_NOT_ADDRESSED',
                                   'detail': 'RC-1 (P1) — question?'}],
                  'reference_controls': {'rows': [{'reference_control_id': 'RC-1', 'status': 'NOT_ADDRESSED',
                                                    'question': 'question?'}]}}
        self.assertEqual(sorted(iaf_items(result)), ['reference:RC-1'])

    def test_non_blind_only_records_are_not_measurable(self):
        metrics = compute([self.record('arch-b', blind=False)], self.result)
        self.assertEqual(metrics['summary']['go_no_go'], 'NOT_MEASURABLE')
        self.assertIsNone(metrics['summary']['mean_rappel'])

    def test_records_must_pin_result_and_reference_existing_items(self):
        rec = self.record('arch-a')
        stale = dict(rec, result_sha256='0' * 64)
        with self.assertRaises(FrameworkError) as ctx:
            check_record(stale, self.result)
        self.assertEqual(ctx.exception.code, 'EXPERT_STALE')
        bad = copy.deepcopy(rec)
        bad['findings'][0]['matched_iaf_items'] = ['finding:made-up']
        with self.assertRaises(FrameworkError) as ctx:
            check_record(bad, self.result)
        self.assertEqual(ctx.exception.code, 'EXPERT_REFERENCE')

    def test_cli_template_and_metrics(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / 'result.json').write_text(json.dumps(self.result), encoding='utf-8', newline='\n')
        proc = subprocess.run([sys.executable, '-m', 'iaf', 'expert-metrics', '--result', str(tmp / 'result.json'),
                               '--template-for', 'arch-a', '--output', str(tmp / 'rec.json')], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rec = read_json(tmp / 'rec.json')
        self.assertEqual(rec['result_sha256'], digest(self.result))
        (tmp / 'rec.json').write_text(json.dumps(self.record('arch-a')), encoding='utf-8', newline='\n')
        proc = subprocess.run([sys.executable, '-m', 'iaf', 'expert-metrics', '--result', str(tmp / 'result.json'),
                               '--record', str(tmp / 'rec.json'), '--output', str(tmp / 'metrics')], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue((tmp / 'metrics/EXPERT-METRICS.md').is_file())


if __name__ == '__main__':
    unittest.main()
