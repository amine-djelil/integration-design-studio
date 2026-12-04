"""Design invariants, rejection boundaries and source/organization independence."""
from copy import deepcopy
import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest

from iaf.cli import main
from iaf.design import build, propose, verify_document
from iaf.design_adapters import source_observations
from iaf.design_contracts import DESIGN_SCHEMAS, check_brief, check_source
from iaf.model import FrameworkError, digest, read_json
from iaf.store import atomic_json, Store

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_no_employer_context import PATTERN as EMPLOYER_PATTERN  # noqa: E402


class DesignTests(unittest.TestCase):
    def setUp(self):
        fixture = ROOT / 'examples' / 'design'
        self.brief = read_json(fixture / 'need.json')
        self.a = read_json(fixture / 'workato.json')
        self.b = read_json(fixture / 'boomi.json')
        self.source = read_json(fixture / 'migration-plan.synthetic.json')
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name) / 'design'

    def assert_code(self, code, fn, *args):
        with self.assertRaises(FrameworkError) as caught:
            fn(*args)
        self.assertEqual(caught.exception.code, code)

    def test_brief_schemas_are_published(self):
        for key, value in DESIGN_SCHEMAS.items():
            self.assertEqual(read_json(ROOT / 'iaf' / 'schemas' / (key + '.schema.json')), value)

    def test_no_source_is_required_and_no_source_adapter_is_loaded(self):
        import subprocess, sys
        code = "from iaf.design import propose; from iaf.model import read_json; import sys; propose(read_json('examples/design/need.json'),read_json('examples/design/workato.json')); assert 'iaf.design_adapters' not in sys.modules"
        subprocess.run([sys.executable, '-c', code], cwd=ROOT, check=True, capture_output=True)

    def test_core_and_common_contract_do_not_name_vendors_or_organization(self):
        for filename in ('design.py', 'design_contracts.py'):
            text = (ROOT / 'iaf' / filename).read_text(encoding='utf-8').lower()
            for word in ('workato', 'boomi', 'apigee'):
                self.assertNotIn(word, text)
            # Organization names are guarded by the encoded patterns of the repository-wide test.
            self.assertIsNone(EMPLOYER_PATTERN.search(text), filename)

    def test_same_intent_and_contracts_across_targets(self):
        a, b = propose(self.brief, self.a), propose(self.brief, self.b)
        self.assertEqual(a['intent'], b['intent'])
        self.assertEqual(a['dependencies'], b['dependencies'])
        self.assertNotEqual(a['steps'], b['steps'])
        self.assertNotEqual(a['decision_basis_sha256'], b['decision_basis_sha256'])

    def test_source_observations_do_not_create_requirements(self):
        result = propose(self.brief, self.a, source_observations(self.source))
        self.assertEqual(result['intent'], self.brief)
        self.assertEqual(result['source_observations']['original'], self.source)
        self.assertEqual(result['source_observations']['equivalence'], 'NOT_RUN')
        self.assertTrue(any(q['id'] == 'migration-reconciliation' for q in result['unknowns']))

    def test_an_unrelated_source_format_uses_same_core(self):
        original = {'kind': 'other-platform-export', 'nodes': ['a', 'b']}
        evidence = {'schema': 'source-evidence/0.1', 'origin': 'synthetic independent source',
                    'adapter': 'other-source/0.1', 'input_sha256': digest(original),
                    'original': original, 'observations': [{'id': 'one', 'pointer': '/nodes/0',
                    'statement': 'Observed a source node', 'details': {'node': 'a'}}],
                    'qualification': 'HUMAN_RECONCILIATION_REQUIRED', 'equivalence': 'NOT_RUN'}
        self.assertEqual(propose(self.brief, self.a, evidence)['intent'], self.brief)

    def test_unknown_contract_reference_rejected(self):
        self.brief['steps'][0]['contract_ids'] = ['absent']
        self.assert_code('DESIGN_REFERENCE', check_brief, self.brief)

    def test_unknown_participant_rejected(self):
        self.brief['steps'][0]['source'] = 'absent'
        self.assert_code('DESIGN_REFERENCE', check_brief, self.brief)

    def test_unknown_requirement_rejected(self):
        self.brief['constraints'][0]['requirement_ids'] = ['absent']
        self.assert_code('DESIGN_REFERENCE', check_brief, self.brief)

    def test_uncovered_requirement_blocks_design(self):
        self.brief['requirements'].append({'id': 'lost', 'statement': 'Retain audit history', 'acceptance': 'Audit record available'})
        result = propose(self.brief, self.a)
        self.assertEqual(result['mode'], 'Blocked')
        self.assertEqual(next(c for c in result['checks'] if c['scope'] == 'lost')['status'], 'FAIL')

    def test_dependency_cycle_rejected(self):
        self.brief['dependencies'].append({'before': 'send-order', 'after': 'receive-order'})
        self.assert_code('DESIGN_CYCLE', check_brief, self.brief)

    def test_duplicate_dependency_rejected(self):
        self.brief['dependencies'].append(deepcopy(self.brief['dependencies'][0]))
        self.assert_code('DESIGN_DUPLICATE', check_brief, self.brief)

    def test_unknown_fields_and_version_rejected(self):
        for field, value in [('schema', 'design-brief/99'), ('tenant', 'not-core')]:
            data = {**self.brief, field: value}
            self.assert_code('CONTRACT_INVALID', check_brief, data)

    def test_source_operation_duplicate_rejected(self):
        self.source['proposal']['source_to_target_operations'] *= 2
        self.assert_code('SOURCE_DUPLICATE', source_observations, self.source)

    def test_modified_source_fingerprint_rejected(self):
        source = source_observations(self.source)
        source['original']['tampered'] = True
        self.assert_code('SOURCE_INTEGRITY', check_source, source)

    def test_supported_declaration_does_not_become_proof(self):
        self.a['capabilities'][0]['status'] = 'supported'
        result = propose(self.brief, self.a)
        self.assertEqual(result['mode'], 'Partial')
        self.assertEqual(next(c for c in result['checks'] if c['id'].startswith('capability-'))['status'], 'NOT_EVALUATED')
        self.assertEqual(result['runtime_validation'], 'NOT_RUN')

    def test_unsupported_capability_blocks(self):
        self.a['capabilities'][0]['status'] = 'unsupported'
        self.assertEqual(propose(self.brief, self.a)['mode'], 'Blocked')

    def test_missing_binding_stays_explicit(self):
        self.a['bindings'] = []
        self.assertTrue(all(s['binding_status'] == 'MISSING' for s in propose(self.brief, self.a)['steps']))

    def test_organization_policy_is_opt_in(self):
        generic = propose(self.brief, self.a)
        self.a['organization_rules'] = [{'id': 'synthetic-gateway', 'statement': 'Use example gateway', 'owner': 'fictional owner'}]
        specific = propose(self.brief, self.a)
        self.assertEqual(generic['organization_rules'], [])
        self.assertEqual(generic['intent'], specific['intent'])
        self.assertNotEqual(generic['decision_basis_sha256'], specific['decision_basis_sha256'])
        self.assertEqual(specific['checks'][-1]['status'], 'NOT_EVALUATED')

    def test_create_verify_and_restore_bundle(self):
        build(self.brief, self.a, self.out)
        self.assertTrue(verify_document(self.out / 'design.json')['identical'])
        restored = Store.initialize(Path(self.temp.name) / 'restored')
        bundle = read_json(self.out / 'dossier-bundle.json')
        roots = restored.import_bundle(bundle)
        self.assertEqual(restored.bundle(roots), bundle)
        self.assertTrue(all(r['kind'] != 'ArchitectureDecision' for r in restored.all_refs()))

    def test_report_tamper_rejected(self):
        build(self.brief, self.a, self.out)
        doc = read_json(self.out / 'design.json')
        doc['proposal']['human_approval'] = 'APPROVED'
        atomic_json(self.out / 'design.json', doc)
        self.assert_code('CONTRACT_INVALID', verify_document, self.out / 'design.json')

    def test_long_valid_identifier_still_builds(self):
        self.brief['id'] = 'a' * 96
        build(self.brief, self.a, self.out)
        self.assertTrue(verify_document(self.out / 'design.json')['identical'])

    def test_output_is_not_overwritten(self):
        self.out.mkdir()
        self.assert_code('OUTPUT_EXISTS', build, self.brief, self.a, self.out)

    def test_one_command_needs_no_workspace_and_reports_partial(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = main(['design', '--need', str(ROOT / 'examples/design/need.json'),
                         '--profile', str(ROOT / 'examples/design/workato.json'), '--output', str(self.out)])
        self.assertEqual(code, 2)
        self.assertTrue((self.out / 'DESIGN.md').exists())

    def test_pinned_example_contract_has_correct_digest(self):
        self.assertEqual(self.brief['contracts'][0]['sha256'], digest(read_json(ROOT / 'examples/design/order-contract.json')))


if __name__ == '__main__':
    unittest.main()
