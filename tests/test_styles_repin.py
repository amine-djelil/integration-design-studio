"""Chantier 3 — integration styles, sourced alternatives, unified scope and repin."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from iaf.architecture_assessment import analyze, validate_assessment
from iaf.decision_evaluation import evaluate, validate_request
from iaf.design_contracts import check_options
from iaf.knowledge import load_index
from iaf.model import FrameworkError, digest, read_json
from iaf.repin import repin
from iaf.styles import STYLE_IDS, alternatives, load_style, render
from iaf.technical_warrants import check_warrants

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / 'iaf/fixtures/architecture_benchmark/cases/sap-synchronous-order'
EX = ROOT / 'iaf/fixtures'


class StyleTests(unittest.TestCase):
    def test_every_style_yields_sourced_unrated_candidates(self):
        index = load_index()
        brief = read_json(CASE / 'decision.json')['brief']
        for style_id in STYLE_IDS:
            draft = alternatives(load_style(style_id), brief, index)
            options = draft['options']
            check_options(options, brief)
            self.assertGreaterEqual(len(options['alternatives']), 2)
            self.assertIsNone(options['proposed_option'])
            self.assertTrue(all(a['assessment'] == 'uncertain' for o in options['alternatives'] for a in o['assessments']))
            self.assertTrue(draft['sources'])
            self.assertTrue(all(s['source_id'] in draft['knowledge_manifest']['sources'] for s in draft['sources'].values()))
        text = render(alternatives(load_style('event-fanout'), brief, index))
        self.assertIn('pubsub-independent', text)
        self.assertIn('No candidate is preferred', text)

    def test_style_document_and_unknown_style(self):
        tmp = Path(tempfile.mkdtemp())
        doc = {'schema': 'integration-style/0.1', 'id': 's1', 'style': 'event-fanout', 'interaction': 'event',
               'cardinality': 'one-to-many', 'qos': {'delivery_guarantee': 'at-least-once', 'ordering': 'per-key',
                                                     'partition_key': 'order_id'}, 'boundaries': ['producer', 'broker']}
        (tmp / 'style.json').write_text(json.dumps(doc), encoding='utf-8', newline='\n')
        loaded = load_style(str(tmp / 'style.json'))
        self.assertEqual(loaded['qos']['partition_key'], 'order_id')
        with self.assertRaises(FrameworkError) as ctx:
            load_style('not-a-style')
        self.assertEqual(ctx.exception.code, 'STYLE_UNKNOWN')
        assessment = read_json(CASE / 'assessment.json')
        decision = read_json(CASE / 'decision.json')
        result = evaluate(decision, CASE / 'source.pptx', assessment, style=str(tmp / 'style.json'))
        self.assertEqual(result['reference_controls']['declared_style']['style'], 'event-fanout')
        self.assertIn('facets', result)
        self.assertEqual({r['facet'] for r in result['facets']['rows'] if r['status'] == 'UNKNOWN'}, set())

    def test_facet_report_in_result_flags_aliases(self):
        assessment = read_json(CASE / 'assessment.json')
        decision = read_json(CASE / 'decision.json')
        result = evaluate(decision, CASE / 'source.pptx', assessment)
        rows = {r['facet']: r for r in result['facets']['rows']}
        self.assertEqual(rows['response-semantics']['canonical'], 'ack_semantics')


class ScopeTests(unittest.TestCase):
    def test_claims_accept_unified_optional_scope_fields(self):
        assessment = read_json(CASE / 'assessment.json')
        assessment['claims'][0]['scope']['system'] = 'S4HANA'
        assessment['claims'][0]['scope']['environment'] = 'prod'
        validate_assessment(assessment)
        result = analyze(assessment, CASE / 'source.pptx')
        self.assertEqual(result['claims'][0]['scope']['system'], 'S4HANA')
        assessment['claims'][0]['scope']['unexpected'] = 'x'
        with self.assertRaises(FrameworkError):
            validate_assessment(assessment)

    def test_warrants_accept_document_scope_fields(self):
        base = ROOT / 'iaf/fixtures/technical_warrants/cases'
        case = sorted(base.iterdir())[0]
        warrants = read_json(case / 'warrants.json')
        warrants['checks'][0]['expected_scope']['boundary'] = 'erp-inbound'
        warrants['checks'][0]['observed']['scope']['boundary'] = 'erp-inbound'
        warrants['checks'][0]['expected_scope']['phase'] = 'TO_BE'
        warrants['checks'][0]['observed']['scope']['phase'] = 'TO_BE'
        # Validation of the document shape must accept the unified fields.
        from iaf.model import validate
        from iaf.technical_warrants import REQUEST
        validate(warrants, REQUEST)


class RepinTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copy(EX / 'evidence/synthetic-assessment.json', self.tmp / 'assessment.json')
        shutil.copy(EX / 'decision/synthetic-order-decision.json', self.tmp / 'decision.json')
        shutil.copy(EX / 'decision/synthetic-order-stress.json', self.tmp / 'stress.json') if (EX / 'decision/synthetic-order-stress.json').exists() else shutil.copy(EX / 'stress/synthetic-order-stress.json', self.tmp / 'stress.json')
        shutil.copy(EX / 'decision/synthetic-order-dependencies.json', self.tmp / 'dependencies.json')
        shutil.copy(EX / 'decision/synthetic-order-design-details.json', self.tmp / 'design-details.json')
        shutil.copy(EX / 'organization/synthetic-organization-pack.json', self.tmp / 'organization-pack.json')
        shutil.copy(EX / 'organization/synthetic-organization-context.json', self.tmp / 'organization-context.json')
        self.source = EX / 'evidence/synthetic-orders.pptx'

    def test_dry_run_reports_no_change_on_consistent_folder(self):
        report = repin(self.tmp, self.source)
        self.assertEqual(report['changes'], [])
        self.assertFalse(report['written'])

    def test_edit_then_repin_restores_every_dependent_pin(self):
        decision_path = self.tmp / 'decision.json'
        decision = read_json(decision_path)
        decision['title'] = decision['title'] + ' (edited)'
        decision_path.write_text(json.dumps(decision), encoding='utf-8', newline='\n')
        # Before repin, dependent inputs are stale.
        with self.assertRaises(FrameworkError):
            evaluate(read_json(decision_path), self.source, read_json(self.tmp / 'assessment.json'),
                     stress=read_json(self.tmp / 'stress.json'))
        report = repin(self.tmp, self.source, write=True)
        changed = {(c['file'], c['field']) for c in report['changes']}
        self.assertIn(('stress.json', 'decision_request_sha256'), changed)
        self.assertIn(('dependencies.json', 'decision_request_sha256'), changed)
        self.assertIn(('design-details.json', 'decision_request_sha256'), changed)
        self.assertIn(('organization-context.json', 'decision_sha256'), changed)
        self.assertTrue(report['written'])
        result = evaluate(read_json(decision_path), self.source, read_json(self.tmp / 'assessment.json'),
                          stress=read_json(self.tmp / 'stress.json'), dependencies=read_json(self.tmp / 'dependencies.json'),
                          organization_pack=read_json(self.tmp / 'organization-pack.json'),
                          organization_context=read_json(self.tmp / 'organization-context.json'))
        self.assertIn('stress_analysis', result)
        self.assertEqual(repin(self.tmp, self.source)['changes'], [])

    def test_repin_requires_core_files(self):
        with self.assertRaises(FrameworkError) as ctx:
            repin(Path(tempfile.mkdtemp()))
        self.assertEqual(ctx.exception.code, 'REPIN_INPUT')

    def test_cli_repin_and_alternatives(self):
        proc = subprocess.run([sys.executable, '-m', 'iaf', 'repin', '--dir', str(self.tmp), '--source', str(self.source)],
                              cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)['changes'], [])
        out = self.tmp / 'alt'
        brief = self.tmp / 'brief.json'
        brief.write_text(json.dumps(read_json(self.tmp / 'decision.json')['brief']), encoding='utf-8', newline='\n')
        proc = subprocess.run([sys.executable, '-m', 'iaf', 'alternatives', '--style', 'b2b-file-edi', '--brief', str(brief),
                               '--output', str(out)], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(sorted(p.name for p in out.iterdir()), ['ALTERNATIVES.md', 'alternatives.json', 'options-draft.json'])


if __name__ == '__main__':
    unittest.main()
