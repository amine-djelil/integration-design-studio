"""Assurance boundaries: sources, scope, absence and reviewer authority."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZIP_DEFLATED, ZipFile

from iaf.architecture_assessment import (analyze, extract_slide_text,
                                         render_report, run, validate_assessment, index_source)
from iaf.model import FrameworkError

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'examples/evidence/synthetic-orders.pptx'
INPUT = ROOT / 'examples/evidence/synthetic-assessment.json'


class ArchitectureAssessmentTests(unittest.TestCase):
    def setUp(self):
        self.case = json.loads(INPUT.read_text(encoding='utf-8'))
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def assertCode(self, code, func, *args):
        with self.assertRaises(FrameworkError) as error:
            func(*args)
        self.assertEqual(error.exception.code, code)

    def test_offline_assessment_detects_gap_and_review_not_approval(self):
        result = analyze(self.case, SOURCE)
        self.assertEqual(result['status'], 'REVISION_REQUIRED')
        self.assertEqual(result['human_approval'], 'NOT_RECORDED')
        self.assertEqual(result['architectural_validity'], 'NOT_DECIDED')
        self.assertEqual(result['method'], 'DETERMINISTIC_CITATION_AND_SCOPE_CHECKS')
        self.assertTrue(all(c['source_status'] == 'QUOTE_PRESENT' for c in result['claims']))
        by_id = {c['id']: c for c in result['controls']}
        self.assertEqual(by_id['ack']['status'], 'EVIDENCE_GAP')
        self.assertEqual(by_id['idempotency']['status'], 'CONFLICTING_DECLARATIONS')
        self.assertEqual(by_id['service']['status'], 'EVIDENCE_PRESENT_REVIEW_REQUIRED')
        self.assertEqual(result['divergences'][0]['status'], 'SAME_SCOPE_CLAIM_DIVERGENCE')
        self.assertEqual({c['status'] for c in result['reconciliations']}, {'SCOPE_RECONCILIATION_REQUIRED'})

    def test_normalized_slide_text_and_accents(self):
        slides = extract_slide_text(SOURCE)
        self.assertEqual(len(slides), 6)
        self.assertIn('synchronous with mapping/transformation', slides[5])

    def test_tampered_source_is_rejected_before_review(self):
        self.case['source_sha256'] = '0' * 64
        self.assertCode('ASSESSMENT_SOURCE_HASH', analyze, self.case, SOURCE)

    def test_wrong_slide_is_not_machine_verified(self):
        self.case['claims'][0]['evidence'][0]['slide'] = 6
        result = analyze(self.case, SOURCE)
        self.assertEqual(result['claims'][0]['source_status'], 'SOURCE_UNVERIFIED')
        self.assertEqual(result['claims'][0]['evidence'][0]['status'], 'QUOTE_NOT_FOUND')
        self.assertEqual(result['reconciliations'][0]['status'], 'SOURCES_UNVERIFIED')

    def test_visual_evidence_does_not_count_as_text_validation(self):
        self.case['claims'][0]['evidence'] = [{'slide':2, 'kind':'visual'}]
        result = analyze(self.case, SOURCE)
        self.assertEqual(result['claims'][0]['evidence'][0]['status'], 'VISUAL_REVIEW_REQUIRED')
        self.assertEqual(result['claims'][0]['source_status'], 'SOURCE_UNVERIFIED')

    def test_unknown_slide_returns_invalid_evidence_status(self):
        self.case['claims'][0]['evidence'][0]['slide'] = 99
        result = analyze(self.case, SOURCE)
        self.assertEqual(result['claims'][0]['evidence'][0]['status'], 'INVALID_SLIDE')

    def test_missing_important_control_does_not_create_a_false_pass(self):
        self.case['controls'] = self.case['controls'][2:]
        self.case['claims'] = [c for c in self.case['claims'] if not c['id'].startswith('duplicate-')]
        result = analyze(self.case, SOURCE)
        self.assertEqual(result['status'], 'REVISION_REQUIRED')
        self.assertEqual(result['controls'][0]['compliance'], 'NOT_ASSESSED')

    def test_same_value_only_different_scope_is_not_an_automatic_conflict(self):
        self.case['claims'] = self.case['claims'][:2]
        self.case['controls'] = self.case['controls'][:1]
        self.case['reconciliations'] = self.case['reconciliations'][:1]
        result = analyze(self.case, SOURCE)
        self.assertEqual(result['divergences'], [])
        self.assertEqual(result['reconciliations'][0]['status'], 'SCOPE_RECONCILIATION_REQUIRED')

    def test_same_scope_opposing_values_are_machine_detected_as_declarations(self):
        self.case['claims'][1]['scope'] = copy.deepcopy(self.case['claims'][0]['scope'])
        result = analyze(self.case, SOURCE)
        self.assertIn('SAME_SCOPE_CLAIM_DIVERGENCE', [x['status'] for x in result['divergences']])
        self.assertEqual(result['reconciliations'][0]['status'], 'SAME_SCOPE_CLAIM_DIVERGENCE')

    def test_unresolved_boundary_does_not_claim_same_scope_certainty(self):
        self.case['claims'] = self.case['claims'][-2:]
        for c in self.case['claims']:
            c['scope']['boundary'] = 'unknown'
        self.case['controls'] = self.case['controls'][:1]
        self.case['reconciliations'] = []
        result = analyze(self.case, SOURCE)
        self.assertEqual(result['divergences'][0]['status'], 'POTENTIAL_CONFLICT')

    def test_missing_or_duplicate_claim_references_rejected(self):
        self.case['reconciliations'][0]['claim_ids'][0] = 'not-present'
        self.assertCode('ASSESSMENT_REFERENCE', validate_assessment, self.case)
        self.case['reconciliations'] = []
        self.case['claims'].append(copy.deepcopy(self.case['claims'][0]))
        self.assertCode('ASSESSMENT_DUPLICATE', validate_assessment, self.case)

    def test_rejects_unverified_policies_without_sources(self):
        self.case['controls'][0]['references'] = []
        self.assertCode('ASSESSMENT_SCHEMA', validate_assessment, self.case)

    def test_reference_provenance_is_not_assumed(self):
        r = self.case['controls'][0]['references'][0]
        del r['authors']
        self.assertCode('ASSESSMENT_SCHEMA', validate_assessment, self.case)
        r['authors'] = ['Gregor Hohpe', 'Bobby Woolf']
        r['checked_on'] = '2026-13-99'
        self.assertCode('ASSESSMENT_SCHEMA', validate_assessment, self.case)
        r['checked_on'] = None
        self.assertCode('ASSESSMENT_SCHEMA', validate_assessment, self.case)
        r['access_status'] = 'not-rechecked'
        validate_assessment(self.case)

    def test_unknown_fields_and_unvalidated_classification_fail_closed(self):
        self.case['approved'] = True
        self.assertCode('ASSESSMENT_SCHEMA', validate_assessment, self.case)
        self.case.pop('approved')
        self.case['classification'] = 'public'
        self.assertCode('ASSESSMENT_SCHEMA', validate_assessment, self.case)

    def test_rejects_high_zip_expansion_and_invalid_zip(self):
        malformed = self.root / 'malformed.pptx'
        malformed.write_bytes(b'not a zip')
        self.assertCode('PPTX_SOURCE', extract_slide_text, malformed)
        bomb = self.root / 'huge.pptx'
        with ZipFile(bomb, 'w', ZIP_DEFLATED) as z:
            z.writestr('ppt/slides/slide1.xml', 'A' * (9 * 1024 * 1024))
        self.assertCode('PPTX_SOURCE', extract_slide_text, bomb)

    def test_reporting_keeps_original_source_file_outside_output(self):
        ret = run(INPUT, SOURCE, self.root/'output')
        self.assertEqual(ret['human_approval'], 'NOT_RECORDED')
        self.assertEqual(sorted(x.name for x in (self.root/'output').iterdir()), ['ADR-DRAFT.md','REVIEW.md','result.json'])
        self.assertNotIn('synthetic-orders.pptx', {x.name for x in (self.root/'output').iterdir()})
        self.assertIn('EVIDENCE_GAP', (self.root/'output'/'REVIEW.md').read_text(encoding='utf-8'))
        self.assertCode('OUTPUT_EXISTS', run, INPUT, SOURCE, self.root/'output')

    def test_cli_supports_local_evidence_review(self):
        cmd = [sys.executable,'-m','iaf','evidence-review','--file',str(INPUT),'--source',str(SOURCE),'--output',str(self.root/'from-cli')]
        proc = subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True, encoding='utf-8')
        self.assertEqual(proc.returncode,0,proc.stderr)
        output = json.loads(proc.stdout)
        self.assertEqual(output['status'],'REVISION_REQUIRED')
        self.assertTrue((self.root/'from-cli'/'result.json').exists())

    def test_text_index_is_local_and_has_no_inferred_decisions(self):
        out = self.root/'text-index.json'
        result = index_source(SOURCE, out, 'synthetic')
        self.assertEqual(result['slides'], 6)
        index = json.loads(out.read_text(encoding='utf-8'))
        self.assertEqual(index['source_sha256'], self.case['source_sha256'])
        self.assertEqual(index['visual_content'], 'NOT_EXTRACTED')
        self.assertEqual(index['interpretation'], 'NOT_PERFORMED')
        self.assertCode('OUTPUT_EXISTS', index_source, SOURCE, out, 'synthetic')

    def test_empty_controls_cannot_claim_review(self):
        self.case['controls'] = []
        self.assertCode('ASSESSMENT_EMPTY_CONTROLS', validate_assessment, self.case)

    def test_bad_json_types_do_not_cause_uncaught_errors(self):
        self.case['classification'] = ['restricted']
        self.assertCode('ASSESSMENT_SCHEMA', validate_assessment, self.case)
        self.case['classification'] = 'restricted'
        self.case['controls'][0]['priority'] = []
        self.assertCode('ASSESSMENT_SCHEMA', validate_assessment, self.case)
        self.case['controls'][0]['priority'] = 'P0'
        self.case['reconciliations'][0]['claim_ids'][0] = {'id': 'bad'}
        self.assertCode('ASSESSMENT_REFERENCE', validate_assessment, self.case)

    def test_assessment_reproducible_byte_for_byte(self):
        a = analyze(self.case, SOURCE)
        b = analyze(copy.deepcopy(self.case), SOURCE)
        self.assertEqual(a,b)
        self.assertEqual(render_report(a),render_report(b))
        self.assertEqual(a['assessment_sha256'],b['assessment_sha256'])


if __name__ == '__main__':
    unittest.main()


class ValueConfirmationTests(unittest.TestCase):
    """T-C03: a required fact whose quote lacks the declared value needs a named reviewer."""

    def setUp(self):
        self.case = json.loads(INPUT.read_text(encoding='utf-8'))
        self.case['controls'] = [c for c in self.case['controls'] if c['id'] == 'service']
        self.api = next(c for c in self.case['claims'] if c['id'] == 'api')

    def control(self, result):
        return next(c for c in result['controls'] if c['id'] == 'service')

    def test_value_in_quote_keeps_required_fact_evidenced(self):
        result = analyze(self.case, SOURCE)
        self.assertEqual(self.control(result)['status'], 'EVIDENCE_PRESENT_REVIEW_REQUIRED')

    def test_value_absent_from_quote_blocks_required_fact(self):
        self.api['value'] = 'Z_INVENTED_API'
        result = analyze(self.case, SOURCE)
        control = self.control(result)
        self.assertEqual(control['facts'][0]['status'], 'VALUE_NOT_IN_QUOTE')
        self.assertEqual(control['status'], 'VALUE_CONFIRMATION_REQUIRED')
        self.assertEqual(result['status'], 'REVISION_REQUIRED')
        self.assertIn('## Value missing from the quotation', render_report(result))

    def test_named_reviewer_confirmation_unblocks(self):
        self.api['value'] = 'Z_INVENTED_API'
        self.api['value_confirmation'] = {'by': 'Synthetic Reviewer', 'rationale': 'value shown on the diagram, not in text'}
        result = analyze(self.case, SOURCE)
        self.assertEqual(self.control(result)['status'], 'EVIDENCE_PRESENT_REVIEW_REQUIRED')
        self.assertIn('api', result['quality_signals']['value_confirmed_by_reviewer'])
        self.assertIn('api', result['quality_signals']['value_not_in_quote'])

    def test_confirmation_requires_reviewer_and_rationale(self):
        for bad in ({}, {'by': 'x'}, {'rationale': 'y'}, {'by': '', 'rationale': 'y'}, 'yes'):
            self.api['value_confirmation'] = bad
            with self.assertRaises(FrameworkError) as error:
                analyze(self.case, SOURCE)
            self.assertEqual(error.exception.code, 'ASSESSMENT_SCHEMA')

    def test_value_not_in_quote_on_unrequired_claim_does_not_block(self):
        # 'volume' is VALUE_NOT_IN_QUOTE in the example but no control requires it.
        result = analyze(self.case, SOURCE)
        self.assertIn('volume', result['quality_signals']['value_not_in_quote'])
        self.assertEqual(self.control(result)['status'], 'EVIDENCE_PRESENT_REVIEW_REQUIRED')
