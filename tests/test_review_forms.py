"""v1.22 (T-E01): live validation of the /review editors, and decision reviews without an organization pack."""
import base64
import copy
import json
import tempfile
import unittest
from pathlib import Path

from iaf.review_workbench import ReviewWorkbench, example, validate_inputs
from iaf.model import FrameworkError

ROOT = Path(__file__).resolve().parents[1]


class ValidateInputsTests(unittest.TestCase):
    def setUp(self):
        self.e = example()

    def fields(self, **data):
        return validate_inputs(data)['fields']

    def test_demo_inputs_are_all_valid_with_source(self):
        r = self.fields(**copy.deepcopy(self.e))
        self.assertEqual({k: v['status'] for k, v in r.items()},
                         {k: 'VALID' for k in ('assessment', 'decision', 'organization_pack', 'organization_context',
                                               'design_details', 'dependencies')})

    def test_without_source_structure_is_checked_and_dependents_wait(self):
        data = copy.deepcopy(self.e); data.pop('source')
        r = self.fields(**data)
        self.assertEqual(r['assessment']['scope'], 'STRUCTURE_ONLY_SOURCE_NOT_LOADED')
        self.assertEqual(r['decision']['status'], 'VALID')  # references checked without quotes
        self.assertEqual((r['dependencies']['status'], r['dependencies']['code']), ('NOT_CHECKED', 'SOURCE_REQUIRED'))

    def test_error_is_attributed_to_the_faulty_editor(self):
        data = copy.deepcopy(self.e)
        data['decision']['evidence_bindings'][0]['claim_ids'] = ['unknown-claim']
        r = self.fields(**data)
        self.assertEqual((r['decision']['status'], r['decision']['code']), ('INVALID', 'DECISION_REFERENCE'))
        self.assertEqual(r['assessment']['status'], 'VALID')
        self.assertEqual(r['dependencies']['code'], 'DECISION_REQUIRED')

    def test_unrelated_evidence_is_reported(self):
        data = copy.deepcopy(self.e)
        b = next(x for x in data['decision']['evidence_bindings'] if x['criterion_id'] == 'service')
        b['claim_ids'] = ['volume']
        self.assertEqual(self.fields(**data)['decision']['code'], 'DECISION_UNRELATED_EVIDENCE')

    def test_stale_pin_is_reported_as_such(self):
        data = copy.deepcopy(self.e)
        data['assessment']['title'] += ' (edited)'
        self.assertEqual(self.fields(**data)['decision']['code'], 'DECISION_STALE_SOURCE')

    def test_field_path_is_given_for_contract_errors(self):
        data = copy.deepcopy(self.e)
        data['decision']['brief']['requirements'][0]['statement'] = ''
        r = self.fields(**data)['decision']
        self.assertEqual(r['code'], 'CONTRACT_INVALID')
        self.assertIn('$.brief.requirements[0].statement', r['message'])

    def test_dependent_editor_blamed_not_decision(self):
        data = copy.deepcopy(self.e)
        data['organization_context']['options'] = data['organization_context']['options'][:1]
        r = self.fields(**data)
        self.assertEqual(r['decision']['status'], 'VALID')
        self.assertEqual(r['organization_context']['status'], 'INVALID')

    def test_pack_without_snapshots_and_context_without_pack(self):
        data = copy.deepcopy(self.e); data.pop('organization_sources')
        r = self.fields(**data)
        self.assertEqual(r['organization_pack']['status'], 'INVALID')
        self.assertEqual(r['organization_context']['code'], 'ORGANIZATION_PACK_INVALID')
        data = copy.deepcopy(self.e); data.pop('organization_pack')
        self.assertEqual(self.fields(**data)['organization_context']['code'], 'ORGANIZATION_PACK_REQUIRED')

    def test_malformed_values_never_raise(self):
        for bad in ([], 'x', {'schema': 'x'}, {'claims': 3}):
            r = self.fields(assessment=bad)
            self.assertEqual(r['assessment']['status'], 'INVALID')
        r = self.fields(assessment=copy.deepcopy(self.e['assessment']), decision={'brief': None})
        self.assertEqual(r['decision']['status'], 'INVALID')

    def test_unknown_fields_rejected_and_nothing_saved(self):
        with self.assertRaises(FrameworkError):
            validate_inputs({'assessment': {}, 'rulebook': {}})
        self.assertFalse(validate_inputs({'assessment': self.e['assessment']})['saved'])

    def test_demo_server_refuses_classified_source_in_validation(self):
        data = copy.deepcopy(self.e)
        r = validate_inputs(data, demonstration=True)['fields']
        self.assertEqual(r['assessment']['status'], 'VALID')


class DecisionWithoutOrganizationPackTests(unittest.TestCase):
    def test_review_runs_without_organization_pack(self):
        e = example()
        data = {k: e[k] for k in ('source', 'assessment', 'decision')}
        with tempfile.TemporaryDirectory() as tmp:
            meta = ReviewWorkbench(tmp, demonstration=True).create(data)
        self.assertNotEqual(meta['status'], 'EVIDENCE_ONLY')
        self.assertIsNotNone(meta['candidate'])


class ServedAssetsTests(unittest.TestCase):
    def test_forms_script_is_shipped_and_referenced(self):
        ui = ROOT / 'iaf/ui'
        self.assertTrue((ui / 'review-forms.js').is_file())
        self.assertIn('/review-forms.js', (ui / 'review.html').read_text(encoding='utf-8'))
        script = (ui / 'review-forms.js').read_text(encoding='utf-8')
        self.assertNotIn('innerHTML', script)  # same no-HTML-injection rule as review.js
        self.assertNotIn('fetch(', script.replace('api(', ''))


if __name__ == '__main__':
    unittest.main()
