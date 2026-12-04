"""End-to-end local application checks. Every decision is synthetic only."""
import base64
from copy import deepcopy
import io
import json
import shutil
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from iaf.model import FrameworkError, read_json, loads
from iaf.payloads import schema_check, validate_payload, apply_mapping
from iaf.pilot import Pilot, demo_input, extract_document, contract_checks
from iaf.store import Store


class Errors(unittest.TestCase):
    def code(self, expected, fn, *args, **kwargs):
        with self.assertRaises(FrameworkError) as caught:
            fn(*args, **kwargs)
        self.assertEqual(caught.exception.code, expected)


class PayloadTests(Errors):
    def test_types_and_constraints(self):
        schema = {'type': 'object', 'properties': {
            'id': {'type': 'string', 'minLength': 2, 'maxLength': 4, 'pattern': '^[A-Z]+$'},
            'count': {'type': 'integer', 'minimum': 1, 'maximum': 3},
            'tags': {'type': 'array', 'minItems': 1, 'maxItems': 2,
                     'items': {'type': 'string', 'enum': ['a', 'b']}}},
            'required': ['id', 'count', 'tags'], 'additionalProperties': False}
        self.assertEqual(validate_payload({'id': 'AB', 'count': 2, 'tags': ['a']}, schema), [])
        for value in ({}, {'id': 'x', 'count': True, 'tags': []},
                      {'id': 'ABCDE', 'count': 4, 'tags': ['z'], 'extra': None}):
            self.assertTrue(validate_payload(value, schema))
        self.assertTrue(validate_payload(True, {'type': 'number'}))
        self.assertEqual(validate_payload(None, {'type': 'null', 'const': None}), [])
        self.assertTrue(validate_payload(False, {'type': 'boolean', 'const': True}))
        self.assertTrue(validate_payload(True, {'type': 'boolean', 'enum': [1]}))

    def test_schema_fails_closed(self):
        for schema in ({'type': ['string', 'null']}, {'$ref': '#a'},
                       {'type': 'string', 'oneOf': []}, {'type': 'array'},
                       {'type': 'object', 'required': ['unknown']},
                       {'type': 'object', 'required': [[]]},
                       {'type': 'object', 'additionalProperties': {}},
                       {'type': 'string', 'pattern': '(a+)+'},
                       {'type': 'string', 'pattern': 'a*a*'},
                       {'type': 'string', 'pattern': '['},
                       {'type': 'string', 'format': 'email'},
                       {'type': 'integer', 'minimum': True},
                       {'type': 'integer', 'minimum': 4, 'maximum': 2},
                       {'type': 'string', 'required': []},
                       {'type': 'string', 'title': []}):
            with self.subTest(schema=schema), self.assertRaises(FrameworkError):
                schema_check(schema)

    def test_formats(self):
        for fmt, valid, invalid in [('date', '2024-02-29', ['2023-02-29', '20240229']),
                                   ('date-time', '2024-02-29T12:30:00Z',
                                    ['2024-02-29', '2024-02-29T12:30:00', '2024-02-29 12:30:00Z'])]:
            schema = {'type': 'string', 'format': fmt}
            self.assertEqual(validate_payload(valid, schema), [])
            for value in invalid:
                self.assertTrue(validate_payload(value, schema))

    def test_mapping_no_execution_and_no_ambiguous_target(self):
        rules = [{'source': 'order.id', 'target': 'erp.code', 'op': 'uppercase'}]
        self.assertEqual(apply_mapping({'order': {'id': 'ab'}}, rules), {'erp': {'code': 'AB'}})
        self.code('MAPPING_MISSING', apply_mapping, {}, rules)
        self.code('MAPPING_TYPE', apply_mapping, {'order': {'id': 2}}, rules)
        self.code('MAPPING_INVALID', apply_mapping, {}, [{'source': 'x', 'target': 'a', 'op': 'eval'}])
        self.code('MAPPING_INVALID', apply_mapping, {'x': 1}, [
            {'source': 'x', 'target': 'a', 'op': 'copy'},
            {'source': 'x', 'target': 'a.b', 'op': 'copy'}])
        source = {'x': [1]}
        result = apply_mapping(source, [{'source': 'x', 'target': 'y', 'op': 'copy'}])
        result['y'].append(2)
        self.assertEqual(source, {'x': [1]})


class PilotTests(Errors):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app = Pilot(self.temp.name, demonstration=True)
        self.data = demo_input()

    def request(self, record, outcome='approve'):
        return {'run': record['run'], 'outcome': outcome,
                'rationale': 'SYNTHETIC TEST ONLY: no real architecture approval.', 'confirmed': True,
                'resolutions': {} if outcome != 'approve' else {f['rule_id']: 'SYNTHETIC TEST ONLY: assumption accepted for this fictional case.'
                    for f in record['findings'] if f['mandatory'] and f['method'] == 'human' and f['status'] in ('NOT_EVALUATED', 'ADVISORY', 'FAIL')}}

    def test_full_cycle_decision_revision_export_replay(self):
        record = self.app.create(self.data)
        self.assertTrue(record['ready_for_review'])
        self.assertEqual(record['mode'], 'Partial')
        self.assertFalse(record['decisions'])
        record = self.app.decide(record['id'], self.request(record))
        self.assertEqual(record['decisions'][0]['content']['assurance'], 'demonstration')
        self.assertFalse(record['decisions'][0]['approval_applies'])
        old_run = record['run']
        self.data['objective'] += ' Révision synthétique.'
        record = self.app.update(record['id'], self.data, 1)
        self.assertEqual(record['revision'], 2)
        self.assertNotEqual(record['run'], old_run)
        self.assertFalse(record['decisions'])
        self.assertTrue(record['changes'])
        self.code('PROJECT_STALE', self.app.decide, record['id'], {**self.request(record), 'run': old_run})
        with zipfile.ZipFile(io.BytesIO(self.app.export(record['id']))) as archive:
            self.assertIn('DESIGN.html', archive.namelist())
            bundle = loads(archive.read('dossier-bundle.json').decode())
            target = Store.initialize(Path(self.temp.name) / 'restored', demonstration=True)
            target.import_bundle(bundle)
            self.assertEqual(len(target.all_refs('ArchitectureDecision')), 1)
            self.assertEqual(len(target.all_refs('Run')), 2)
            from iaf.service import replay
            for ref in target.all_refs('Run'):
                self.assertTrue(replay(target, ref)['identical'])

    def test_draft_complete_and_optimistic_concurrency(self):
        draft = deepcopy(self.data)
        draft['values']['source'] = None
        record = self.app.create(draft)
        self.assertEqual(record['mode'], 'Draft')
        self.code('PROJECT_DRAFT', self.app.export, record['id'])
        record = self.app.update(record['id'], self.data, 1)
        self.assertTrue(record['ready_for_review'])
        self.code('PROJECT_STALE', self.app.update, record['id'], self.data, 1)
        self.code('PROJECT_NO_CHANGE', self.app.update, record['id'], self.data, 2)
        changed = deepcopy(self.data); changed['classification'] = 'internal'
        self.code('DEMO_ONLY', self.app.update, record['id'], changed, 2)

    def test_missing_guarantees_and_wrong_witness_cannot_be_waived(self):
        self.data['quality']['security_model'] = None
        self.data['samples'][0]['payload'] = {'revision': 1}
        record = self.app.create(self.data)
        self.assertFalse(record['ready_for_review'])
        self.assertEqual(record['mode'], 'Blocked')
        self.code('APPROVAL_BLOCKED', self.app.decide, record['id'], self.request(record))
        record = self.app.decide(record['id'], self.request(record, 'defer'))
        self.assertEqual(record['decisions'][0]['content']['outcome'], 'defer')

    def test_decision_requires_confirmation_and_human_resolutions(self):
        record = self.app.create(self.data)
        request = self.request(record)
        self.code('DECISION_CONFIRMATION', self.app.decide, record['id'], {**request, 'confirmed': False})
        with self.assertRaises(FrameworkError):
            self.app.decide(record['id'], {**request, 'resolutions': {}})

    def test_mapping_witness_success_and_failure(self):
        self.data['values']['transformation_required'] = True
        self.data['mapping'] = [{'source': 'order_id', 'target': 'code', 'op': 'lowercase'}]
        self.data['mapping_owner'] = 'Synthetic owner'
        self.data['output_contract'] = {'type': 'object', 'properties': {'code': {'type': 'string'}},
                                        'required': ['code'], 'additionalProperties': False}
        self.data['samples'][0]['expected_output'] = {'code': 'a-1'}
        self.assertTrue(all(r['status'] == 'PASS' for r in contract_checks(self.data)))
        self.data['samples'][0]['expected_output'] = {'code': 'wrong'}
        self.assertIn('FAIL', [r['status'] for r in contract_checks(self.data)])
        self.data['samples'][0]['expected_output'] = None
        self.assertIn('NOT_EVALUATED', [r['status'] for r in contract_checks(self.data)])

    def test_path_demo_and_integrity_boundaries(self):
        for identity in ('../outside', 'p-../x', 'p-'+('a'*31)):
            self.code('PROJECT_ID', self.app.get, identity)
        self.data['classification'] = 'internal'
        self.code('DEMO_ONLY', self.app.create, self.data)
        self.data['classification'] = 'synthetic'
        record = self.app.create(self.data)
        path = self.app.project(record['id']) / 'generations/1/input.json'
        content = read_json(path); content['objective'] = 'Tampered'
        path.write_text(json.dumps(content), encoding='utf-8', newline='\n')
        self.code('PROJECT_INTEGRITY', self.app.get, record['id'])
        self.assertEqual(self.app.list()[0]['mode'], 'IntegrityError')

    def test_interrupted_save_preserves_published_revision_and_allows_retry(self):
        record = self.app.create(self.data)
        self.data['objective'] += ' Retry after interruption.'
        from iaf.pilot import atomic_json
        def interrupted(path, value):
            if Path(path).name == 'project.json':
                raise OSError('synthetic disk interruption')
            return atomic_json(path, value)
        with patch('iaf.pilot.atomic_json', side_effect=interrupted), self.assertRaises(OSError):
            self.app.update(record['id'], self.data, 1)
        self.assertEqual(self.app.get(record['id'])['revision'], 1)
        retried = self.app.update(record['id'], self.data, 1)
        self.assertEqual(retried['revision'], 2)
        self.assertTrue(list(self.app.project(record['id']).glob('unpublished-*')))

    def test_local_governed_policy_draft_blocks_approval(self):
        rules = read_json(Path(__file__).resolve().parents[1] / 'iaf/fixtures/governance/generic-rules.json')[:1]
        self.data['policies'] = [{'id': 'synthetic-local-policy', 'version': '1', 'owner': 'Synthetic owner', 'rules': rules}]
        record = self.app.create(self.data)
        self.assertFalse(record['ready_for_review'])
        self.assertTrue(any(f['rule_id'].startswith('iaf-policy-') and f['status'] == 'FAIL' for f in record['findings']))
        self.code('APPROVAL_BLOCKED', self.app.decide, record['id'], self.request(record))

    def test_unsupported_contract_and_missing_negative_witness_block(self):
        self.data['values']['contract']['document']['$ref'] = 'https://unfetched.example/contract'
        record = self.app.create(self.data)
        self.assertFalse(record['ready_for_review'])
        self.data = demo_input(); self.data['samples'] = self.data['samples'][:1]
        record = self.app.create(self.data)
        self.assertFalse(record['ready_for_review'])

    def test_demo_cannot_read_or_modify_preexisting_internal_project(self):
        self.data['classification'] = 'internal'
        draft = deepcopy(self.data); draft['values']['source'] = None
        local = Pilot(self.temp.name)
        record = local.create(draft)
        self.code('DEMO_ONLY', self.app.get, record['id'])
        self.code('DEMO_ONLY', self.app.export, record['id'])
        draft['objective'] += ' Forbidden demo revision.'
        self.code('DEMO_ONLY', self.app.update, record['id'], draft, 1)
        self.assertEqual(local.get(record['id'])['revision'], 1)

    def test_application_findings_cannot_be_removed_from_analysis(self):
        record = self.app.create(self.data)
        store = Store((self.app.project(record['id']) / record['history'][-1]['document']).parent / 'workspace')
        analysis = deepcopy(store.get(store.get(record['run'])['content']['analysis'])['content'])
        analysis['findings'] = [f for f in analysis['findings'] if not f['rule_id'].startswith('iaf-pilot-')]
        from iaf.service import save
        from iaf.service import validate_analysis
        with store.transaction():
            ref = save(store, 'AnalysisResult', 'tampered-analysis', analysis)
        with self.assertRaises(FrameworkError):
            validate_analysis(store, ref)

    def test_filesystem_backup_restore_keeps_editable_history(self):
        record = self.app.create(self.data)
        self.data['objective'] += ' Backup revision.'
        record = self.app.update(record['id'], self.data, 1)
        restored_root = Path(self.temp.name) / 'backup'
        restored_root.mkdir()
        # ADR-033 step 3: a dossier folder is restored into the unified store of the other root.
        shutil.copytree(self.app.project(record['id']), restored_root / 'dossiers' / record['id'])
        restored = Pilot(restored_root, demonstration=True)
        self.assertEqual(restored.get(record['id'])['run'], record['run'])
        self.data['objective'] += ' After restore.'
        self.assertEqual(restored.update(record['id'], self.data, 2)['revision'], 3)

    def test_parallel_writer_lock(self):
        record = self.app.create(self.data)
        with self.app.lock(self.app.project(record['id'])):
            self.code('PROJECT_BUSY', self.app.update, record['id'], self.data, 1)

    def test_document_extraction_is_not_facts_or_execution(self):
        doc = {'name': 'need.md', 'content_base64': base64.b64encode('Besoin énoncé'.encode()).decode()}
        self.assertEqual(extract_document(doc)['text'], 'Besoin énoncé')
        self.assertEqual(extract_document(doc)['assurance'], 'extracted-text-not-approved-facts')
        self.code('DOCUMENT_FORMAT', extract_document, {**doc, 'name': 'need.pdf'})
        self.code('DOCUMENT_ENCODING', extract_document, {**doc, 'content_base64': '!!'})
        self.code('DOCUMENT_LIMIT', extract_document, {**doc, 'content_base64': base64.b64encode(b'x'*(8 * 1024 * 1024 + 1)).decode()})
        def word(xml):
            stream = io.BytesIO()
            with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as archive:
                archive.writestr('word/document.xml', xml)
            return {'name': 'need.docx', 'content_base64': base64.b64encode(stream.getvalue()).decode()}
        xml = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:t>Need</w:t></w:document>'
        self.assertEqual(extract_document(word(xml))['text'], 'Need')
        self.code('DOCUMENT_FORMAT', extract_document, word('<!DOCTYPE x [<!ENTITY a "boom">]><x>&a;</x>'))
        self.code('DOCUMENT_FORMAT', extract_document, word(xml.encode('utf-16')))
        self.code('DOCUMENT_LIMIT', extract_document, word('x'*(64*1024*1024+1)))
