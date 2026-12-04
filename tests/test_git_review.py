"""PR review runner: no-network evidence, contract integrity and failure gates."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from iaf.git_review import review_one, run_repository
from iaf.model import FrameworkError

SOURCE = Path(__file__).resolve().parents[1]


class GitReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "source"
        self.root.mkdir()
        self.output = Path(self.tmp.name) / "results"
        self.copy_case("erp-order")

    def copy_case(self, slug):
        manifest = json.loads((SOURCE / "reviews" / slug / "manifest.json").read_text(encoding='utf-8'))
        paths = ["reviews/" + slug + "/manifest.json", *manifest["inputs"].values(), *manifest["contracts"].values()]
        if "composition" in manifest:
            paths.extend(manifest["composition"].values())
        for rel in paths:
            source = SOURCE / rel
            target = self.root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        return self.root / "reviews" / slug / "manifest.json"

    def modify_json(self, rel, f):
        path = self.root / rel
        obj = json.loads(path.read_text(encoding='utf-8'))
        f(obj)
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding='utf-8', newline='\n')

    def assertError(self, code, operation):
        with self.assertRaises(FrameworkError) as ctx:
            operation()
        self.assertEqual(ctx.exception.code, code)

    def test_erp_review_is_human_pending_with_verified_contract(self):
        result = review_one(self.root, Path('reviews/erp-order/manifest.json'), self.output)
        self.assertEqual(result['status'], 'REVIEW_REQUIRED')
        self.assertEqual(result['design_replay'], 'IDENTICAL')
        self.assertEqual(result['human_approval'], 'NOT_RECORDED')
        self.assertEqual(result['platform_execution'], 'NOT_RUN')
        self.assertFalse(result['deployment_authorized'])
        self.assertEqual(set(result['evidence']['contracts']), {'order'})
        self.assertTrue((self.output/'ADR-DRAFT.md').exists())

    def test_four_heterogeneous_cases_are_reviewable_not_approved(self):
        for slug in ('eip-composition', 'microservices-saga', 'agentic-incident'):
            self.copy_case(slug)
        result = run_repository(self.root, self.output)
        self.assertEqual(result['total'], 4)
        self.assertEqual(result['blocked'], 0)
        self.assertEqual(result['ready_for_human_review'], 4)
        self.assertTrue(all(x['human_approval'] == 'NOT_RECORDED' for x in result['reviews']))
        eip = next(x for x in result['reviews'] if x['id'] == 'eip-composition')
        self.assertEqual(eip['composition_witness'], 'SYNTHETIC_PASS')
        other = [x for x in result['reviews'] if x['id'] in ('microservices-saga', 'agentic-incident')]
        self.assertTrue(all(x['composition_witness'] == 'NOT_RUN' for x in other))
        self.assertTrue(all(p['implementation'] == 'reference-only' for x in other for p in x['patterns']))

    def test_json_contract_tampering_blocks(self):
        self.modify_json('examples/design/order-contract.json', lambda x: x.update({'tamper': True}))
        self.assertError('GIT_REVIEW_CONTRACT', lambda: review_one(self.root, 'reviews/erp-order/manifest.json', self.output))

    def test_missing_contract_mapping_blocks(self):
        self.modify_json('reviews/erp-order/manifest.json', lambda x: x.update({'contracts': {'other': 'examples/design/order-contract.json'}}))
        self.assertError('GIT_REVIEW_CONTRACT', lambda: review_one(self.root, 'reviews/erp-order/manifest.json', self.output))

    def test_absolute_path_blocks(self):
        self.modify_json('reviews/erp-order/manifest.json', lambda x: x['inputs'].update({'need': '/etc/passwd.json'}))
        self.assertError('GIT_REVIEW_PATH', lambda: review_one(self.root, 'reviews/erp-order/manifest.json', self.output))

    def test_parent_traversal_blocks(self):
        self.modify_json('reviews/erp-order/manifest.json', lambda x: x['inputs'].update({'need': '../outside.json'}))
        self.assertError('GIT_REVIEW_PATH', lambda: review_one(self.root, 'reviews/erp-order/manifest.json', self.output))

    def test_windows_path_blocks(self):
        self.modify_json('reviews/erp-order/manifest.json', lambda x: x['inputs'].update({'need': r'..\\outside.json'}))
        self.assertError('GIT_REVIEW_PATH', lambda: review_one(self.root, 'reviews/erp-order/manifest.json', self.output))

    def test_symlink_blocks(self):
        target = self.root / 'examples/design/need.json'
        target.unlink()
        try:
            target.symlink_to(SOURCE / 'examples/design/need.json')
        except (NotImplementedError, OSError):
            self.skipTest('symlinks unavailable')
        self.assertError('GIT_REVIEW_PATH', lambda: review_one(self.root, 'reviews/erp-order/manifest.json', self.output))

    def test_unknown_pattern_is_a_blocker(self):
        self.modify_json('reviews/erp-order/manifest.json', lambda x: x.update({'patterns': ['unknown.pattern']}))
        result = run_repository(self.root, self.output)
        self.assertEqual(result['blocked'], 1)
        self.assertEqual(result['reviews'][0]['error_code'], 'PATTERN_NOT_FOUND')
        self.assertTrue((self.output/'REPORT.md').exists())

    def test_unsupported_capability_blocked_not_passed(self):
        self.modify_json('examples/design/workato.json', lambda x: x['capabilities'][0].update({'status': 'unsupported'}))
        result = run_repository(self.root, self.output)
        self.assertEqual(result['reviews'][0]['status'], 'BLOCKED')
        self.assertEqual(result['reviews'][0]['mode'], 'Blocked')
        self.assertEqual(result['blocked'], 1)
        self.assertEqual(result['reviews'][0]['human_approval'], 'NOT_RECORDED')

    def test_unknown_manifest_field_blocks(self):
        self.modify_json('reviews/erp-order/manifest.json', lambda x: x.update({'approved': True}))
        self.assertError('GIT_REVIEW_MANIFEST', lambda: review_one(self.root, 'reviews/erp-order/manifest.json', self.output))

    def test_mismatched_manifest_id_blocks(self):
        self.modify_json('reviews/erp-order/manifest.json', lambda x: x.update({'id': 'other'}))
        self.assertError('GIT_REVIEW_MANIFEST', lambda: review_one(self.root, 'reviews/erp-order/manifest.json', self.output))

    def test_existing_outputs_are_not_overwritten(self):
        self.output.mkdir()
        self.assertError('OUTPUT_EXISTS', lambda: run_repository(self.root, self.output))

    def test_missing_manifest_in_existing_dossier_blocks(self):
        (self.root / 'reviews/erp-order/manifest.json').unlink()
        result = run_repository(self.root, self.output)
        self.assertEqual(result['total'], 1)
        self.assertEqual(result['blocked'], 1)
        self.assertEqual(result['reviews'][0]['error_code'], 'GIT_REVIEW_PATH')
        self.assertTrue((self.output / 'REPORT.md').exists())

    def test_empty_repository_is_not_silent_success(self):
        blank = Path(self.tmp.name) / 'empty'
        blank.mkdir()
        self.assertError('GIT_REVIEW_EMPTY', lambda: run_repository(blank, self.output))

    def test_duplicate_json_keys_are_rejected(self):
        path = self.root / 'reviews/erp-order/manifest.json'
        path.write_text('{"schema": "one", "schema": "two"}', encoding='utf-8', newline='\n')
        self.assertError('INVALID_JSON', lambda: review_one(self.root, 'reviews/erp-order/manifest.json', self.output))


if __name__ == '__main__':
    unittest.main()
