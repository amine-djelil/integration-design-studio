"""v1.19.1 — audit follow-up: Studio provenance, protected source pin, reviewer signals, rule semantics."""
import base64
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from iaf.architecture_assessment import analyze, render_report, safe_xml
from iaf.context_rules import _test
from iaf.engine import predicate
from iaf.llm_assist import validate_response, prepare, index_document
from iaf.model import FrameworkError, digest
from iaf.review_workbench import ReviewWorkbench, assist_prepare, example, repin_inputs

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'examples/evidence/synthetic-orders.pptx'
ASSESSMENT = ROOT / 'examples/evidence/synthetic-assessment.json'


class StudioProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workbench = ReviewWorkbench(self.temp.name, demonstration=True)
        self.demo = example()

    def code(self, expected, request):
        with self.assertRaises(FrameworkError) as caught:
            self.workbench.create(request)
        self.assertEqual(caught.exception.code, expected)

    def test_default_case_is_author_pinned_and_llm_free(self):
        meta = self.workbench.create(copy.deepcopy(self.demo))
        self.assertEqual(meta['pin_mode'], 'AUTHOR_PINNED')
        self.assertEqual(meta['repinned_fields'], 0)
        self.assertEqual(meta['llm_applied_items'], 0)
        folder = Path(self.workbench.root) / meta['id']
        provenance = json.loads((folder / 'inputs' / 'studio-provenance.json').read_text(encoding='utf-8'))
        self.assertEqual(provenance['repin_changes'], [])
        report = (folder / 'evidence' / 'REVIEW.md').read_text(encoding='utf-8')
        self.assertIn('## Studio provenance', report)
        self.assertIn('Fingerprints supplied by the author', report)

    def test_repin_and_llm_provenance_are_recorded_in_metadata_and_report(self):
        data = copy.deepcopy(self.demo)
        claim_id = data['assessment']['claims'][0]['id']
        control_id = data['assessment']['controls'][0]['id']
        sha = '0' * 64
        data['studio_provenance'] = {
            'repin_changes': [{'file': 'decision.json', 'field': 'assessment_sha256', 'from': sha, 'to': data['decision']['assessment_sha256']}],
            'llm_applied': [{'kind': 'claim', 'id': claim_id, 'operation': 'extract', 'request_sha256': sha},
                            {'kind': 'control', 'id': control_id, 'operation': 'challenge', 'request_sha256': sha}]}
        meta = self.workbench.create(data)
        self.assertEqual(meta['pin_mode'], 'STUDIO_REPINNED')
        self.assertEqual(meta['repinned_fields'], 1)
        self.assertEqual(meta['llm_applied_items'], 2)
        self.assertEqual(meta['llm_applied_claim_ids'], [claim_id])
        self.assertEqual(meta['llm_applied_control_ids'], [control_id])
        report = (Path(self.workbench.root) / meta['id'] / 'evidence' / 'REVIEW.md').read_text(encoding='utf-8')
        self.assertIn('Fingerprints recomputed by the Studio: 1', report)
        self.assertIn('derived from language-model proposals', report)
        self.assertIn(claim_id, report)
        decision_report = (Path(self.workbench.root) / meta['id'] / 'reports' / 'DECISION-REVIEW.md').read_text(encoding='utf-8')
        self.assertIn('## Studio provenance', decision_report)
        self.assertIn('## Studio provenance', self.workbench.get(meta['id'])['reports']['DECISION-REVIEW.md'])
        # The exported bundle carries the provenance file.
        archive = zipfile.ZipFile(__import__('io').BytesIO(self.workbench.export(meta['id'])))
        self.assertIn('inputs/studio-provenance.json', archive.namelist())

    def test_provenance_pointing_at_absent_items_or_malformed_is_refused(self):
        data = copy.deepcopy(self.demo)
        data['studio_provenance'] = {'repin_changes': [], 'llm_applied': [{'kind': 'claim', 'id': 'ghost', 'operation': 'extract', 'request_sha256': '0' * 64}]}
        self.code('REVIEW_PROVENANCE', data)
        data['studio_provenance'] = {'repin_changes': [{'file': 'x', 'field': 'y', 'from': None, 'to': 'not-a-sha'}], 'llm_applied': []}
        self.code('REVIEW_INPUT', data)
        data['studio_provenance'] = {'oops': 1}
        self.code('REVIEW_INPUT', data)

    def test_source_fingerprint_is_not_repinned_silently(self):
        data = {k: copy.deepcopy(self.demo[k]) for k in ('source', 'assessment', 'decision')}
        tampered = bytearray(base64.b64decode(data['source']['content_base64']))
        tampered[-1] ^= 0xFF
        data['source']['content_base64'] = base64.b64encode(bytes(tampered)).decode()
        with self.assertRaises(FrameworkError) as caught:
            repin_inputs(copy.deepcopy(data))
        self.assertEqual(caught.exception.code, 'REPIN_SOURCE_MISMATCH')
        data['allow_source_repin'] = True
        answer = repin_inputs(copy.deepcopy(data))
        self.assertEqual(answer['inputs']['assessment']['source_sha256'], hashlib.sha256(bytes(tampered)).hexdigest())
        self.assertTrue(any(c['field'] == 'source_sha256' for c in answer['changes']))
        bad = {**data, 'allow_source_repin': 'yes'}
        with self.assertRaises(FrameworkError):
            repin_inputs(bad)

    def test_assist_prepare_applies_redaction_and_requires_restricted_acknowledgement(self):
        payload = {'op': 'extract', 'source': copy.deepcopy(self.demo['source']), 'classification': 'synthetic',
                   'redact': ['NORTH', '[0-9]{3,}']}
        answer = assist_prepare(payload, demonstration=False)
        text = json.dumps(answer['request']['document']['units'])
        self.assertNotIn('NORTH', text)
        self.assertIn('[REDACTED]', text)
        with self.assertRaises(FrameworkError) as caught:
            assist_prepare({'op': 'extract', 'source': copy.deepcopy(self.demo['source']), 'classification': 'restricted'}, demonstration=False)
        self.assertEqual(caught.exception.code, 'ASSIST_RESTRICTED')
        ok = assist_prepare({'op': 'extract', 'source': copy.deepcopy(self.demo['source']), 'classification': 'restricted',
                             'acknowledge_restricted': True}, demonstration=False)
        self.assertEqual(ok['request']['classification'], 'restricted')
        for bad in (['(unclosed'], ['x' * 201], ['a'] * 21, 'NORTH'):
            with self.assertRaises(FrameworkError):
                assist_prepare({'op': 'extract', 'source': copy.deepcopy(self.demo['source']), 'classification': 'synthetic', 'redact': bad}, demonstration=False)


class ValueInQuoteSignalTests(unittest.TestCase):
    def setUp(self):
        self.case = json.loads(ASSESSMENT.read_text(encoding='utf-8'))

    def test_downstream_invented_value_is_flagged_without_status_change(self):
        baseline = analyze(self.case, SOURCE)
        edited = copy.deepcopy(self.case)
        fake = copy.deepcopy(edited['claims'][0])
        fake['id'] = 'auditor-invented'
        fake['value'] = 'valeur-arbitraire-inventee'
        edited['claims'].append(fake)
        result = analyze(edited, SOURCE)
        flagged = next(c for c in result['claims'] if c['id'] == 'auditor-invented')
        self.assertEqual(flagged['source_status'], 'QUOTE_PRESENT')
        self.assertEqual(flagged['value_check'], 'VALUE_NOT_IN_QUOTE')
        self.assertIn('auditor-invented', result['quality_signals']['value_not_in_quote'])
        self.assertEqual(result['status'], baseline['status'])
        self.assertEqual([c['status'] for c in result['controls']], [c['status'] for c in baseline['controls']])
        self.assertIn('not containing the claimed value', render_report(result))

    def test_near_duplicate_fact_keys_are_signalled_not_merged(self):
        edited = copy.deepcopy(self.case)
        twin = copy.deepcopy(edited['claims'][0])
        twin['id'] = 'auditor-twin'
        twin['attribute'] = twin['attribute'].upper().replace('_', '-')
        twin['value'] = 'autre valeur'
        edited['claims'].append(twin)
        result = analyze(edited, SOURCE)
        signal = result['quality_signals']['near_duplicate_keys']
        self.assertEqual(len(signal), 1)
        self.assertIn('auditor-twin', signal[0]['claim_ids'])
        self.assertFalse(any('auditor-twin' in d['claim_ids'] for d in result['divergences']))
        self.assertEqual(analyze(self.case, SOURCE)['quality_signals']['near_duplicate_keys'], [])

    def test_upstream_llm_claim_with_unsupported_value_is_flagged(self):
        document = index_document(SOURCE)
        request = prepare('extract', document=document, classification='synthetic')
        unit = document['units'][0]
        quote = unit['text'][:40].strip()
        response = {'schema': 'architecture-llm-extract-response/0.1', 'request_sha256': digest(request), 'reconciliations': [],
                    'claims': [{'id': 'llm-1', 'subject': 'orders', 'attribute': 'transport', 'scope': {'phase': 'TO_BE', 'flow': 'orders', 'boundary': 'partner'},
                                'value': 'valeur-non-soutenue', 'unit': unit['number'], 'quote': quote, 'confidence': 'high'}]}
        proposals = validate_response(request, response)
        self.assertEqual(len(proposals['accepted_claims']), 1)
        self.assertEqual(proposals['accepted_claims'][0]['value_check'], 'VALUE_NOT_IN_QUOTE')
        self.assertEqual(proposals['summary']['value_not_in_quote'], 1)


class SafeXmlAndRuleSemanticsTests(unittest.TestCase):
    def test_office_xml_with_doctype_is_refused(self):
        with self.assertRaises(ValueError):
            safe_xml(b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><p:sld>&a;</p:sld>')
        self.assertEqual(safe_xml(b'<root><a>1</a></root>').find('a').text, '1')
        pptx = Path(tempfile.mkdtemp()) / 'bad.pptx'
        with zipfile.ZipFile(pptx, 'w') as z:
            z.writestr('ppt/slides/slide1.xml', '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><p:sld xmlns:p="x" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:t>&a;</a:t></p:sld>')
        with self.assertRaises(FrameworkError) as caught:
            from iaf.architecture_assessment import extract_slide_text
            extract_slide_text(pptx)
        self.assertEqual(caught.exception.code, 'PPTX_SOURCE')

    def test_numeric_equality_by_value_without_coercion(self):
        self.assertEqual(_test({'facet': 'f', 'operator': 'eq', 'value': 100.0}, {'f': {'value': 100}}), 'TRUE')
        self.assertEqual(_test({'facet': 'f', 'operator': 'in', 'value': [1, 2.0]}, {'f': {'value': 2}}), 'TRUE')
        self.assertEqual(_test({'facet': 'f', 'operator': 'eq', 'value': '100'}, {'f': {'value': 100}}), 'FALSE')
        self.assertEqual(_test({'facet': 'f', 'operator': 'eq', 'value': 1}, {'f': {'value': True}}), 'FALSE')

    def test_min_count_counts_collections_only(self):
        rule = {'predicate': {'op': 'min_count', 'path': 'flow.content.items', 'value': 2}}
        self.assertTrue(predicate(rule, {'flow': {'content': {'items': [1, 2]}}}))
        self.assertFalse(predicate(rule, {'flow': {'content': {'items': [1]}}}))
        self.assertIsNone(predicate(rule, {'flow': {'content': {'items': 'abcd'}}}))


if __name__ == '__main__':
    unittest.main()
