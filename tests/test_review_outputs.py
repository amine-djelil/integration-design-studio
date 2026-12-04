"""Chantier 5 — MADR ADR, CALM projection from the review chain, decision skeleton."""
import json
import tempfile
import unittest
from pathlib import Path

from iaf.architecture_assessment import validate_assessment
from iaf.decision_evaluation import evaluate, run, validate_request
from iaf.facets import load as load_facets
from iaf.knowledge import load_index
from iaf.model import FrameworkError, read_json
from iaf.review_outputs import calm_projection, decision_skeleton, render_madr
from iaf.styles import load_style

ROOT = Path(__file__).resolve().parents[1]
FX = ROOT / 'iaf/fixtures'
PPTX = FX / 'evidence/synthetic-orders.pptx'
ASSESSMENT = FX / 'evidence/synthetic-assessment.json'
DECISION = FX / 'decision/synthetic-order-decision.json'
CALM_SCHEMA = ROOT / 'third_party/calm-1.2'


class MadrTests(unittest.TestCase):
    def test_adr_has_madr_sections_and_no_recorded_decision(self):
        decision = read_json(DECISION)
        result = evaluate(decision, PPTX, read_json(ASSESSMENT))
        text = render_madr(decision, result)
        for section in ('## Context and Problem Statement', '## Decision Drivers', '## Considered Options',
                        '## Decision Outcome', '### Consequences', '### Confirmation', '## Pros and Cons of the Options', '## More Information'):
            self.assertIn(section, text)
        self.assertIn('Chosen option: **not recorded**', text)
        self.assertIn('HUMAN_REVIEW_REQUIRED', text)
        self.assertIn('* Good, because', text)
        self.assertGreater(len(text.splitlines()), 40)

    def test_run_writes_madr_and_optional_calm(self):
        tmp = Path(tempfile.mkdtemp())
        out = run(DECISION, PPTX, ASSESSMENT, tmp / 'r1')
        self.assertEqual(sorted(p.name for p in (tmp / 'r1').iterdir()), ['ADR-DRAFT.md', 'ARCHITECTURE-DESIGN-ANNEX.md', 'DECISION-REVIEW.md', 'result.json'])
        self.assertIn('## Decision Outcome', (tmp / 'r1/ADR-DRAFT.md').read_text(encoding='utf-8'))
        run(DECISION, PPTX, ASSESSMENT, tmp / 'r2', calm_export=True)
        calm = read_json(tmp / 'r2/CALM-REVIEW.json')
        self.assertEqual(calm['$schema'], 'https://calm.finos.org/release/1.2/meta/calm.json')
        self.assertEqual(len(calm['nodes']), 3)
        self.assertTrue(all(r['relationship-type']['connects']['source']['node'].startswith('participant-') for r in calm['relationships']))
        self.assertTrue(any(k.startswith('iaf-control-') for k in calm['controls']))
        self.assertEqual(calm['metadata'][0]['human_approval'], 'NOT_RECORDED')


class CalmSchemaTests(unittest.TestCase):
    def test_projection_validates_against_vendored_calm_schema_when_jsonschema_available(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest('jsonschema not installed')
        import sys
        sys.path.insert(0, str(ROOT / 'tools'))
        from validate_calm import validate_architecture
        decision = read_json(DECISION)
        result = evaluate(decision, PPTX, read_json(ASSESSMENT))
        calm = calm_projection(decision, result)
        errors = validate_architecture(calm)
        self.assertEqual(errors, [], errors[:3])


class SkeletonTests(unittest.TestCase):
    def test_skeleton_links_only_covered_criteria_and_stays_unrated(self):
        assessment = validate_assessment(read_json(ASSESSMENT))
        brief = read_json(DECISION)['brief']
        answer = decision_skeleton(load_style('erp-sync-api'), brief, assessment, load_index(), load_facets(),
                                   decision_id='d1', title='Draft', classification='synthetic')
        decision = answer['decision']
        # validate_request requires a real assessment result; check structural pieces instead
        from iaf.design_contracts import check_brief, check_options
        check_brief(decision['brief'])
        check_options(decision['options'], decision['brief'])
        self.assertTrue(decision['criterion_links'])
        self.assertEqual(decision['evidence_bindings'], [])
        covered = {c['id'] for c in assessment['controls']}
        self.assertTrue(all(set(link['control_ids']) <= covered for link in decision['criterion_links']))
        self.assertTrue(all(a['assessment'] == 'uncertain' for o in decision['options']['alternatives'] for a in o['assessments']))
        self.assertIn('ref-erp-timeout', answer['dropped_criteria'])
        # and the skeleton is accepted by the real validator once bound to the evidence review
        from iaf.architecture_assessment import analyze
        validate_request(decision, analyze(assessment, PPTX))

    def test_skeleton_fails_when_no_control_matches(self):
        assessment = validate_assessment(read_json(ASSESSMENT))
        brief = read_json(DECISION)['brief']
        with self.assertRaises(FrameworkError) as ctx:
            decision_skeleton(load_style('agentic-tooling'), brief, assessment, load_index(), load_facets(),
                              decision_id='d1', title='Draft', classification='synthetic')
        self.assertEqual(ctx.exception.code, 'SKELETON_NO_LINK')


if __name__ == '__main__':
    unittest.main()
