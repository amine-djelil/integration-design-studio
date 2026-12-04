"""Lot 7 / T-C11: rehearsal of the full chain kit -> blind records -> IAF -> phase B -> campaign metrics.

The reviewer records used here are SIMULATED — NOT TO BE REPORTED. They live in
tests/fixtures/expert-review-SIMULATED-NOT-TO-BE-REPORTED and only prove that the pipeline runs.
"""
import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from iaf.expert_campaign import CASE_STYLES, campaign, check_blind_submission, check_phase_b, iaf_results, pin
from iaf.expert_metrics import cohen_kappa, compute, iaf_items, pair_agreement, percent_agreement, render
from iaf.model import FrameworkError, digest, read_json
from tools import analyze_expert_reviews as analysis
from tools.make_blind_review_kit import build

BENCH = ROOT / 'examples/architecture_benchmark'
MANIFEST = BENCH / 'manifest.json'
SIMULATED = ROOT / 'tests/fixtures/expert-review-SIMULATED-NOT-TO-BE-REPORTED'
# Phase B of the simulation: which IAF item keys each simulated finding corresponds to (substring match).
MATCHES = {
    ('R1', 'sap-synchronous-order'): {'f1': ['declared:ack'], 'f2': ['DIVERGENT_DECLARATIONS:risky'], 'f3': ['P-ERP']},
    ('R2', 'sap-synchronous-order'): {'f1': ['declared:ack'], 'f2': ['DIVERGENT_DECLARATIONS:risky'],
                                      'f3': ['reference:ref.erp.timeout', 'reference:ref.erp.retry']},
    ('R1', 'event-fanout'): {'f1': ['P-FANOUT (DOCUMENT'], 'f2': ['EVIDENCE_GAP:risky'], 'f3': ['reference:ref.event.schema']},
    ('R2', 'event-fanout'): {'f1': ['P-FANOUT (DOCUMENT'], 'f2': ['reference:ref.event.dlq']},
    ('R1', 'esb-to-ipaas'): {'f1': ['P-BUSINESS'], 'f2': ['EVIDENCE_GAP:risky']},
    ('R2', 'esb-to-ipaas'): {'f1': ['P-BUSINESS'], 'f2': ['reference:ref.mig.cutover']},
}


def phase_b_fill(record, result, reviewer):
    """Simulated reviewer after seeing IAF: match findings, then judge every item (R2 is stricter)."""
    items = sorted(iaf_items(result))
    done = copy.deepcopy(record)
    for f in done['findings']:
        wanted = MATCHES[(reviewer, record['case_id'])].get(f['id'], [])
        f['matched_iaf_items'] = [k for k in items if any(w in k for w in wanted)]
    noise = ('open:DECLARED_UNCERTAINTY',) + (('reference:',) if reviewer == 'R2' else ())
    done['iaf_item_judgements'] = [{'iaf_item': k, 'relevant': not k.startswith(noise),
                                    'comment': 'SIMULATED — NOT TO BE REPORTED'} for k in items]
    return done


class AgreementTests(unittest.TestCase):
    def test_percent_agreement_and_cohen_kappa(self):
        a = [True, True, False, False, True, False, True, True, False, True]
        b = [True, False, False, False, True, True, True, True, False, True]
        self.assertAlmostEqual(percent_agreement(a, b), 0.8)
        # po = 0.8; pe = 0.6*0.6 + 0.4*0.4 = 0.52; kappa = 0.28 / 0.48
        self.assertAlmostEqual(cohen_kappa(a, b), 0.28 / 0.48)
        self.assertAlmostEqual(cohen_kappa(['A', 'B', 'C'], ['A', 'B', 'C']), 1.0)
        self.assertIsNone(cohen_kappa([], []))
        self.assertIsNone(cohen_kappa([True, True], [True, True]))  # chance agreement is total: undefined
        self.assertAlmostEqual(cohen_kappa([True, False], [False, True]), -1.0)
        with self.assertRaises(FrameworkError):
            percent_agreement([True], [])


class CampaignRehearsalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.manifest = read_json(MANIFEST)
        cls.results = iaf_results(cls.manifest, BENCH)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def simulated(self):
        out = {}
        for path in sorted(SIMULATED.rglob('*.record.json')):
            self.assertIn('SIMULATED-NOT-TO-BE-REPORTED', path.name)
            record = read_json(path)
            self.assertIn('SIMULATED', record['reviewer_role'])
            self.assertTrue(all(f['statement'].startswith('SIMULATED — NOT TO BE REPORTED') for f in record['findings']))
            out[(record['reviewer_id'], record['case_id'])] = record
        self.assertEqual(len(out), 6)
        return out

    def test_simulated_blind_records_pass_phase_a_checks(self):
        for (_, case_id), record in self.simulated().items():
            check_blind_submission(record, case_id, self.results[case_id]['option_key'].values())

    def test_blind_check_refuses_iaf_contamination(self):
        record = self.simulated()[('R1', 'event-fanout')]
        ids = self.results['event-fanout']['option_key'].values()
        for mutate in (lambda r: r.update(result_sha256=digest(self.results['event-fanout']['result'])),
                       lambda r: r['findings'][0].update(matched_iaf_items=['reference:ref.event.dlq']),
                       lambda r: r.update(iaf_item_judgements=[{'iaf_item': 'x', 'relevant': True}]),
                       lambda r: r.update(reviewed_before_iaf_outputs=False),
                       lambda r: r.update(preferred_option='risky'),
                       lambda r: r.update(attribution='NAMED')):
            bad = copy.deepcopy(record)
            mutate(bad)
            with self.assertRaises(FrameworkError):
                check_blind_submission(bad, 'event-fanout', ids)

    def test_phase_b_refuses_changed_blind_content(self):
        record = self.simulated()[('R1', 'sap-synchronous-order')]
        result = self.results['sap-synchronous-order']['result']
        done = phase_b_fill(pin(record, result), result, 'R1')
        check_phase_b(record, done, result)
        for mutate in (lambda r: r['findings'][0].update(statement='rewritten after reading IAF'),
                       lambda r: r['findings'].append(dict(r['findings'][0], id='f9')),
                       lambda r: r['option_verdicts'][0].update(status='ACCEPT' if r['option_verdicts'][0]['status'] != 'ACCEPT' else 'REJECT'),
                       lambda r: r.update(preferred_option='none')):
            bad = copy.deepcopy(done)
            mutate(bad)
            with self.assertRaises(FrameworkError) as ctx:
                check_phase_b(record, bad, result)
            self.assertEqual(ctx.exception.code, 'EXPERT_TAMPERED')

    def test_full_chain_kit_records_iaf_metrics(self):
        # 1. The kit, as sent; reviewers fill the blank records of their slot.
        kit = self.tmp / 'kit.zip'
        build(MANIFEST, kit)
        received = self.tmp / 'received'
        with ZipFile(kit) as z:
            for (reviewer, case_id), record in self.simulated().items():
                blank = json.loads(z.read(f'returns/{reviewer}/{case_id}.record.json'))
                self.assertEqual(set(blank) - set(record), set())
                target = received / reviewer / (case_id + '.record.json')
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8', newline='\n')
        # 2. Receipt + IAF run + phase-B material.
        work = self.tmp / 'work'
        prepared = analysis.prepare(MANIFEST, received, work)
        self.assertEqual(prepared['blind_records'], 6)
        receipt = read_json(work / 'BLIND-RECEIPT.json')
        self.assertEqual(set(receipt['iaf_result_sha256']), set(CASE_STYLES))
        sheet = (work / 'phase-b/R1/event-fanout.MATCHING-SHEET.md').read_text(encoding='utf-8')
        self.assertIn('reference:ref.event.dlq', sheet)
        self.assertIn('`risky` = `option-a`', sheet)
        # 3. Reviewers return the pinned records with matches and judgements only.
        completed = self.tmp / 'completed'
        for path in sorted((work / 'phase-b').rglob('*.record.json')):
            record = read_json(path)
            result = self.results[record['case_id']]['result']
            target = completed / path.relative_to(work / 'phase-b')
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(phase_b_fill(record, result, record['reviewer_id'])), encoding='utf-8', newline='\n')
        # 4. Campaign metrics.
        answer = analysis.analyze(MANIFEST, work, completed, self.tmp / 'report')
        self.assertEqual(answer['publication_gate'], 'PUBLISHABLE')
        self.assertEqual(answer['cases_with_two_or_more_blind_independent_reviews'], 3)
        self.assertEqual(answer['phase_b_missing'], 0)
        metrics = read_json(self.tmp / 'report/CAMPAIGN-METRICS.json')
        sap = next(c for c in metrics['cases'] if c['case_id'] == 'sap-synchronous-order')
        r1 = next(x for x in sap['concordance'] if x['reviewer_id'] == 'R1')
        self.assertAlmostEqual(r1['recall'], 3 / 4)  # f4 (peak volume) matched nothing
        self.assertEqual([o['id'] for o in sap['omissions']], ['f4'])
        self.assertTrue(any(f['all_reviewers_agree'] for f in sap['false_positives']))
        self.assertTrue(any(not f['all_reviewers_agree'] for f in sap['false_positives']))
        pooled = metrics['agreement'][0]
        self.assertEqual(pooled['reviewers'], ['R1', 'R2'])
        self.assertEqual(pooled['cases'], 3)
        self.assertEqual(pooled['verdicts']['pairs'], 6)
        self.assertAlmostEqual(pooled['verdicts']['percent'], 4 / 6)
        self.assertIsNotNone(pooled['relevance']['kappa'])
        text = (self.tmp / 'report/CAMPAIGN-METRICS.md').read_text(encoding='utf-8')
        self.assertIn('PUBLISHABLE', text)
        self.assertIn('Omissions', text)
        self.assertTrue((self.tmp / 'report/EXPERT-METRICS-esb-to-ipaas.md').is_file())
        # 5. A blind file edited after the receipt is refused.
        blind = work / 'blind/R2/event-fanout.record.json'
        blind.write_text(blind.read_text(encoding='utf-8').replace('Dead-letter', 'DLQ'), encoding='utf-8', newline='\n')
        with self.assertRaises(FrameworkError) as ctx:
            analysis.analyze(MANIFEST, work, completed, self.tmp / 'report-2')
        self.assertEqual(ctx.exception.code, 'EXPERT_TAMPERED')

    def test_gate_stays_closed_below_two_reviewers_on_three_cases(self):
        sims = self.simulated()
        def cases_with(keys):
            cases = {c: {'title': e['title'], 'result': e['result'], 'records': []} for c, e in self.results.items()}
            for key in keys:
                result = self.results[key[1]]['result']
                cases[key[1]]['records'].append(phase_b_fill(pin(sims[key], result), result, key[0]))
            return cases
        two_cases = [k for k in sims if k[1] != 'esb-to-ipaas']
        self.assertEqual(campaign(cases_with(two_cases))['summary']['publication_gate'], 'NOT_PUBLISHABLE')
        one_reviewer = [k for k in sims if k[0] == 'R1']
        self.assertEqual(campaign(cases_with(one_reviewer))['summary']['publication_gate'], 'NOT_PUBLISHABLE')
        not_independent = cases_with(list(sims))
        for entry in not_independent.values():
            for record in entry['records']:
                if record['reviewer_id'] == 'R2':
                    record['independence_declared'] = False
        summary = campaign(not_independent)['summary']
        self.assertEqual(summary['publication_gate'], 'NOT_PUBLISHABLE')
        self.assertEqual(summary['distinct_blind_independent_reviewers'], 1)

    def test_iaf_run_equals_the_documented_cli_command(self):
        case = next(c for c in self.manifest['cases'] if c['id'] == 'event-fanout')
        folder = BENCH / case['directory']
        out = self.tmp / 'cli-event-fanout'
        proc = subprocess.run([sys.executable, '-m', 'iaf', 'evaluate-decision',
                               '--source', str(folder / 'source.pptx'), '--assessment', str(folder / 'assessment.json'),
                               '--file', str(folder / 'decision.json'), '--org-pack', str(BENCH / 'organization-pack.json'),
                               '--org-context', str(folder / 'organization-context.json'), '--org-source-root', str(BENCH),
                               '--style', CASE_STYLES['event-fanout'], '--output', str(out)],
                              cwd=ROOT, capture_output=True, text=True, timeout=120, encoding='utf-8')
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(digest(read_json(out / 'result.json')), digest(self.results['event-fanout']['result']))

    def test_expert_metrics_reports_agreement_and_refuses_duplicate_reviewers(self):
        sims = self.simulated()
        result = self.results['event-fanout']['result']
        records = [phase_b_fill(pin(sims[(r, 'event-fanout')], result), result, r) for r in ('R1', 'R2')]
        metrics = compute(records, result)
        self.assertEqual(len(metrics['agreement']), 1)
        self.assertEqual(metrics['agreement'][0], pair_agreement(records[0], records[1]))
        self.assertIn('Agreement between reviewers', render(metrics))
        with self.assertRaises(FrameworkError):
            compute([records[0], records[0]], result)


class RunbookDocumentationTests(unittest.TestCase):
    def test_protocol_runbook_and_report_template_are_consistent_with_the_code(self):
        for name, heading in (('expert-review-protocol.md', '## After the reviews come back'),
                              ('expert-review-protocol.fr.md', '## Après le retour des revues')):
            text = (ROOT / 'docs' / name).read_text(encoding='utf-8')
            self.assertIn(heading, text)
            for needle in ('analyze_expert_reviews.py prepare', 'analyze_expert_reviews.py analyze',
                           'make_blind_review_kit.py', 'python -m iaf expert-metrics', 'PUBLISHABLE'):
                self.assertIn(needle, text)
            for case, style in CASE_STYLES.items():
                self.assertIn(f'| `{case}` | `{style}` |', text)
        template = (ROOT / 'verification/expert-review/REPORT-TEMPLATE.md').read_text(encoding='utf-8')
        self.assertIn('at least two independent blind reviews on at least three common cases', template)
        self.assertIn('"publication_gate": "PUBLISHABLE"', template)


if __name__ == '__main__':
    unittest.main()
