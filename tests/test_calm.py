"""One-way projection, explicit losses, restricted exports and pinned CALM schemas."""
from copy import deepcopy
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
import zipfile

from iaf.calm import project, check_links, export_document
from iaf.model import digest, FrameworkError, read_json
from iaf.pilot import Pilot, demo_input

ROOT = Path(__file__).resolve().parents[1]



def _modern_jsonschema():
    """T-F04: the system jsonschema 3.2 shipped by some Linux distributions lacks Draft202012Validator."""
    if not (importlib.util.find_spec('jsonschema') and importlib.util.find_spec('referencing')
            and importlib.util.find_spec('jsonschema_specifications')):
        return False
    import jsonschema
    return hasattr(jsonschema, 'Draft202012Validator')

class CalmTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.app = Pilot(self.temp.name, demonstration=True)
        self.record = self.app.create(demo_input())
        self.proposal = self.record['proposal']

    def test_projection_preserves_logical_graph_and_labels_metadata_without_authority(self):
        value, report = project(self.proposal)
        self.assertEqual(len(value['nodes']), len(self.proposal['intent']['participants']))
        self.assertEqual(len(value['relationships']), len(self.proposal['steps']))
        self.assertEqual(len(value['flows'][0]['transitions']), len(self.proposal['steps']))
        meta = value['metadata']['iaf']
        self.assertEqual(meta['behavior'], self.proposal['behavior'])
        self.assertEqual(meta['requirements'], self.proposal['intent']['requirements'])
        self.assertEqual(meta['human_approval'], 'NOT_TRANSFERRED')
        self.assertFalse(meta['deployment_authorized'])
        self.assertFalse(any('protocol' in r for r in value['relationships']))
        self.assertEqual(report['calm_json_schema_validation'], 'NOT_RUN_BY_EXPORTER')
        self.assertEqual(project(self.proposal), (value, report))

    def test_partial_order_never_becomes_an_invented_sequence(self):
        proposal = deepcopy(self.proposal)
        proposal['intent']['dependencies'] = []
        proposal['dependencies'] = []
        proposal['intent_sha256'] = digest(proposal['intent'])
        value, report = project(proposal)
        self.assertNotIn('flows', value)
        self.assertEqual(value['metadata']['iaf']['flow_order'], 'not-projected-partial-order')
        self.assertTrue(any('Partial order' in warning for warning in report['warnings']))

    def test_divergent_steps_and_fingerprint_are_rejected(self):
        for change in ('fingerprint', 'steps'):
            proposal = deepcopy(self.proposal)
            if change == 'fingerprint':
                proposal['intent_sha256'] = '0'*64
            else:
                proposal['steps'][0]['target'] = 'target'
            with self.assertRaises(FrameworkError):
                project(proposal)

    def test_projection_checks_references_beyond_json_schema(self):
        value, _ = project(self.proposal)
        value['relationships'][0]['relationship-type']['connects']['source']['node'] = 'missing'
        with self.assertRaises(FrameworkError): check_links(value)
        value, _ = project(self.proposal)
        value['flows'][0]['transitions'][0]['relationship-unique-id'] = 'missing'
        with self.assertRaises(FrameworkError): check_links(value)

    def test_export_bundle_contains_projection_and_does_not_modify_review(self):
        before = self.record['run']
        with zipfile.ZipFile(io.BytesIO(self.app.export(self.record['id']))) as archive:
            self.assertIn('architecture.calm.json', archive.namelist())
            self.assertIn('calm-projection.json', archive.namelist())
        record = self.app.get(self.record['id'])
        self.assertEqual(record['run'], before)
        self.assertEqual(record['decisions'], [])

    def test_cli_service_exports_verified_document_and_refuses_overwrite(self):
        doc = self.app.project(self.record['id']) / self.record['history'][-1]['document']
        output = Path(self.temp.name) / 'calm-export'
        export_document(doc, output)
        self.assertTrue((output / 'architecture.calm.json').is_file())
        with self.assertRaises(FrameworkError): export_document(doc, output)

    def test_cli_service_requires_explicit_restricted_export(self):
        data = demo_input(); data['classification'] = 'internal'
        local = Pilot(Path(self.temp.name) / 'local')
        record = local.create(data)
        doc = local.project(record['id']) / record['history'][-1]['document']
        output = Path(self.temp.name) / 'restricted-export'
        with self.assertRaises(FrameworkError) as caught: export_document(doc, output)
        self.assertEqual(caught.exception.code, 'EXPORT_RESTRICTED')
        self.assertFalse(output.exists())
        export_document(doc, output, include_restricted=True)

    @unittest.skipUnless(_modern_jsonschema(), 'Optional validation extra required (jsonschema >= 4.18 with referencing)')
    def test_official_schema_positive_and_negative_controls(self):
        from tools.validate_calm import validate_architecture
        value, _ = project(self.proposal)
        self.assertEqual(validate_architecture(value), [])
        del value['nodes'][0]['name']
        self.assertTrue(validate_architecture(value))
        value, _ = project(self.proposal)
        value['flows'][0]['transitions'][0]['sequence-number'] = 'not-an-integer'
        self.assertTrue(validate_architecture(value))

    def test_three_case_fixtures_create_consistent_designs_with_transform_slo(self):
        for path in (ROOT / 'evaluation/cases').glob('*.json'):
            case = read_json(path)
            with self.subTest(case=case['id']):
                record = self.app.create(case['input'])
                self.assertTrue(record['ready_for_review'])
                self.assertEqual(record['mode'], 'Partial')
                self.assertFalse(record['decisions'])
                if case['input']['values']['transformation_required']:
                    transform = next(s for s in record['proposal']['steps'] if s['kind'] == 'transform')
                    self.assertIn('deadline-ms', transform['requirement_ids'])
                    self.assertIn('peak-per-minute', transform['requirement_ids'])
                value, _ = project(record['proposal'])
                check_links(value)
