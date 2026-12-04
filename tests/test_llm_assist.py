"""Chantier 2 — upstream LLM assistance: extract, challenge, alternatives; providers; Studio endpoints."""
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

from iaf.llm_assist import (call_files, import_files, index_document, prepare, prepare_files, prompt,
                            remote_response, validate_response)
from iaf.model import FrameworkError, digest, read_json
from iaf.review_workbench import assist_import, assist_prepare, repin_inputs

ROOT = Path(__file__).resolve().parents[1]
FX = ROOT / 'iaf/fixtures'
PPTX = FX / 'evidence/synthetic-orders.pptx'
ASSESSMENT = FX / 'evidence/synthetic-assessment.json'
DECISION = FX / 'decision/synthetic-order-decision.json'


def make_docx(path, paragraphs):
    ns = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    body = ''
    for style, text in paragraphs:
        pstyle = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ''
        body += f'<w:p>{pstyle}<w:r><w:t>{text}</w:t></w:r></w:p>'
    xml = f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{ns}"><w:body>{body}</w:body></w:document>'
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('[Content_Types].xml', '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr('word/document.xml', xml)


class DocumentIndexTests(unittest.TestCase):
    def test_pptx_index_matches_slide_extraction(self):
        index = index_document(PPTX)
        self.assertEqual(index['type'], 'pptx')
        self.assertEqual(len(index['units']), 6)
        self.assertEqual(index['visual_content'], 'NOT_EXTRACTED')

    def test_docx_sections_split_on_headings(self):
        tmp = Path(tempfile.mkdtemp())
        make_docx(tmp / 'gd.docx', [('Heading1', 'Context'), (None, 'Orders arrive by MFT (SFTP): No'),
                                     ('Heading1', 'Pattern'), (None, 'Synchronous call to Z_TEST_SALES_ORDER_API')])
        index = index_document(tmp / 'gd.docx')
        self.assertEqual(index['type'], 'docx')
        self.assertEqual(len(index['units']), 2)
        self.assertIn('z_test_sales_order_api', index['units'][1]['text'])
        with self.assertRaises(FrameworkError) as ctx:
            index_document(tmp / 'gd.pdf')
        self.assertEqual(ctx.exception.code, 'DOCUMENT_TYPE')


class ExtractTests(unittest.TestCase):
    def setUp(self):
        self.document = index_document(PPTX)
        self.request = prepare('extract', document=self.document, classification='synthetic', style='b2b-file-edi')

    def response(self, claims, reconciliations=None):
        return {'schema': 'architecture-llm-extract-response/0.1', 'request_sha256': digest(self.request),
                'claims': claims, 'reconciliations': reconciliations or []}

    def claim(self, cid, attribute, unit, quote, value='mft', boundary='partner'):
        return {'id': cid, 'subject': 'orders', 'attribute': attribute, 'scope': {'phase': 'TO_BE', 'flow': 'orders', 'boundary': boundary},
                'value': value, 'unit': unit, 'quote': quote, 'confidence': 'high'}

    def test_prompt_contains_facets_and_pinned_sha(self):
        text = prompt(self.request)
        self.assertIn(digest(self.request), text)
        self.assertIn('ack_semantics', text)
        self.assertIn('untrusted', text)

    def test_exact_quotes_are_accepted_and_paraphrases_rejected(self):
        proposals = validate_response(self.request, self.response([
            self.claim('c1', 'transport', 2, 'File - MFT'),
            self.claim('c2', 'transport-mft', 4, 'MFT = No', value='no', boundary='platform'),
            self.claim('c3', 'made_up_attribute', 2, 'File - MFT'),
        ], [{'claim_ids': ['c1', 'c2'], 'question': 'MFT on one boundary, no MFT on another: contradiction or segments?'}]))
        accepted = {c['id']: c for c in proposals['accepted_claims']}
        rejected = {c['id']: c for c in proposals['rejected_claims']}
        self.assertEqual(set(accepted), {'c1'})
        self.assertEqual(accepted['c1']['attribute'], 'transport')
        self.assertEqual(accepted['c1']['basis'], 'llm_proposal')
        self.assertEqual(rejected['c2']['quote_status'], 'QUOTE_NOT_FOUND')
        self.assertEqual(rejected['c3']['attribute_status'], 'UNKNOWN_FACET')
        self.assertEqual(proposals['summary'], {'proposed': 3, 'quote_verified': 1, 'rejected': 2, 'value_not_in_quote': 0})
        self.assertTrue(all(c['value_check'] in ('VALUE_IN_QUOTE', 'VALUE_NOT_IN_QUOTE') for c in proposals['accepted_claims']))
        self.assertEqual(proposals['reconciliations'][0]['claim_ids'], ['c1', 'c2'])

    def test_stale_or_malformed_responses_fail_closed(self):
        bad = self.response([self.claim('c1', 'transport', 2, 'File - MFT')])
        bad['request_sha256'] = '0' * 64
        with self.assertRaises(FrameworkError) as ctx:
            validate_response(self.request, bad)
        self.assertEqual(ctx.exception.code, 'ASSIST_STALE')
        extra = self.response([{**self.claim('c1', 'transport', 2, 'File - MFT'), 'approved': True}])
        with self.assertRaises(FrameworkError):
            validate_response(self.request, extra)
        unknown = self.response([self.claim('c1', 'transport', 2, 'File - MFT')], [{'claim_ids': ['c1', 'zz'], 'question': 'x'}])
        with self.assertRaises(FrameworkError) as ctx:
            validate_response(self.request, unknown)
        self.assertEqual(ctx.exception.code, 'ASSIST_SCOPE')

    def test_redaction_masks_document_text_in_prompt(self):
        request = prepare('extract', document=self.document, classification='internal', redact_patterns=[r'z_test_sales_order_api'])
        self.assertIn('[REDACTED]', json.dumps(request))
        self.assertNotIn('z_test_sales_order_api', json.dumps(request))

    def test_files_roundtrip_and_restricted_git_guard(self):
        tmp = Path(tempfile.mkdtemp())
        out = prepare_files('extract', tmp / 'req', document=self.document, classification='synthetic')
        self.assertFalse(out['external_call'])
        request = read_json(tmp / 'req/REQUEST.json')
        response = {'schema': 'architecture-llm-extract-response/0.1', 'request_sha256': digest(request),
                    'claims': [self.claim('c1', 'transport', 2, 'File - MFT')], 'reconciliations': []}
        (tmp / 'resp.json').write_text(json.dumps(response), encoding='utf-8', newline='\n')
        result = import_files(tmp / 'req/REQUEST.json', tmp / 'resp.json', tmp / 'out')
        self.assertEqual(result['summary']['quote_verified'], 1)
        self.assertEqual(sorted(p.name for p in (tmp / 'out').iterdir()), ['PROPOSALS.json', 'PROPOSALS.md', 'claims-draft.json'])


class ChallengeTests(unittest.TestCase):
    def setUp(self):
        self.assessment = read_json(ASSESSMENT)
        from iaf.styles import load_style
        self.request = prepare('challenge', assessment=self.assessment, style=load_style('b2b-file-edi'),
                               organization_pack=read_json(FX / 'organization/synthetic-organization-pack.json'))

    def test_request_carries_reference_controls_and_declared_policies(self):
        ids = {k.get('reference_control_id') for k in self.request['knowledge']}
        self.assertIn('ref.edi.secrets', ids)
        self.assertEqual(self.request['organization_authority'], 'DECLARED_NOT_AUTHENTICATED')

    def test_proposals_must_cite_known_entries_and_become_controls_draft(self):
        entry = next(k['entry_id'] for k in self.request['knowledge'] if k.get('reference_control_id') == 'ref.edi.secrets')
        response = {'schema': 'architecture-llm-challenge-response/0.1', 'request_sha256': digest(self.request), 'proposals': [
            {'id': 'p1', 'kind': 'MISSING_CONTROL', 'title': 'Secret storage', 'question': 'Where are OAuth secrets stored?',
             'attribute': 'secret_storage', 'priority': 'P0', 'claim_ids': ['api'], 'knowledge_entry_ids': [entry], 'rationale': 'Not covered by any control.'},
            {'id': 'p2', 'kind': 'AMBIGUITY', 'title': 'MFT yes/no', 'question': 'Does MFT apply to the partner leg only?',
             'attribute': '', 'priority': 'P1', 'claim_ids': ['mft-overview', 'mft-platform'], 'knowledge_entry_ids': [], 'rationale': 'Two statements on different boundaries.'},
        ]}
        proposals = validate_response(self.request, response)
        rows = {r['id']: r for r in proposals['proposals']}
        self.assertEqual(rows['p1']['already_controlled'], False)
        self.assertEqual(rows['p2']['grounding'], 'UNGROUNDED')
        from iaf.llm_assist import controls_draft
        from iaf.knowledge import load_index
        draft = controls_draft(proposals, load_index())
        self.assertEqual(len(draft['controls']), 1)
        control = draft['controls'][0]
        self.assertEqual(control['required_facts'][0]['attribute'], 'secret_storage')
        self.assertTrue(control['references'][0]['url'].startswith('https://'))
        bad = dict(response)
        bad['proposals'] = [dict(response['proposals'][0], knowledge_entry_ids=['not.in.input'])]
        with self.assertRaises(FrameworkError) as ctx:
            validate_response(self.request, bad)
        self.assertEqual(ctx.exception.code, 'ASSIST_SCOPE')


class AlternativesTests(unittest.TestCase):
    def test_candidates_cite_entries_and_stay_unrated(self):
        brief = read_json(DECISION)['brief']
        request = prepare('alternatives', brief=brief, style='event-fanout', classification='synthetic')
        entries = [k['entry_id'] for k in request['knowledge']][:2]
        response = {'schema': 'architecture-llm-alternatives-response/0.1', 'request_sha256': digest(request), 'alternatives': [
            {'id': 'a1', 'title': 'Pub/sub', 'description': 'd', 'benefits': ['b'], 'drawbacks': ['d'], 'assumptions': [], 'knowledge_entry_ids': entries[:1]},
            {'id': 'a2', 'title': 'Outbox', 'description': 'd', 'benefits': ['b'], 'drawbacks': ['d'], 'assumptions': ['x'], 'knowledge_entry_ids': entries},
        ]}
        proposals = validate_response(request, response)
        from iaf.design_contracts import check_options
        check_options(proposals['options_draft'], brief)
        self.assertIsNone(proposals['options_draft']['proposed_option'])
        self.assertTrue(all(a['assessment'] == 'uncertain' for o in proposals['options_draft']['alternatives'] for a in o['assessments']))


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.request = prepare('extract', document=index_document(PPTX), classification='internal')
        self.good = {'schema': 'architecture-llm-extract-response/0.1', 'request_sha256': digest(self.request), 'claims': [], 'reconciliations': []}

    def test_public_provider_refuses_internal_data_even_with_consent(self):
        os.environ['OPENAI_API_KEY'] = 'k'
        try:
            with self.assertRaises(FrameworkError) as ctx:
                remote_response(self.request, 'openai', 'gpt', allow_external=True, send=lambda *a: {})
            self.assertEqual(ctx.exception.code, 'LLM_CLASSIFICATION')
        finally:
            os.environ.pop('OPENAI_API_KEY', None)

    def test_private_endpoint_requires_consent_https_and_validates_output(self):
        with self.assertRaises(FrameworkError) as ctx:
            remote_response(self.request, 'private', 'local-model', send=lambda *a: {})
        self.assertEqual(ctx.exception.code, 'LLM_EXPLICIT_CONSENT')
        os.environ['IAF_LLM_ENDPOINT'] = 'http://insecure.local/v1/chat/completions'
        try:
            with self.assertRaises(FrameworkError) as ctx:
                remote_response(self.request, 'private', 'local-model', allow_private=True, send=lambda *a: {})
            self.assertEqual(ctx.exception.code, 'LLM_CREDENTIAL')
            os.environ['IAF_LLM_ENDPOINT'] = 'https://llm.internal.example/v1/chat/completions'
            seen = {}

            def send(url, headers, payload, timeout):
                seen['url'] = url
                seen['has_auth'] = 'Authorization' in headers
                return {'choices': [{'message': {'content': '```json\n' + json.dumps(self.good) + '\n```'}}]}
            data = remote_response(self.request, 'private', 'local-model', allow_private=True, send=send)
            self.assertEqual(data['schema'], 'architecture-llm-extract-response/0.1')
            self.assertEqual(seen['url'], 'https://llm.internal.example/v1/chat/completions')
            self.assertFalse(seen['has_auth'])
            with self.assertRaises(FrameworkError):
                remote_response(self.request, 'private', 'local-model', allow_private=True,
                                send=lambda *a: {'choices': [{'message': {'content': json.dumps(dict(self.good, request_sha256='0' * 64))}}]})
            tmp = Path(tempfile.mkdtemp())
            prepare_files('extract', tmp / 'req', document=index_document(PPTX), classification='internal')
            out = call_files(tmp / 'req/REQUEST.json', tmp / 'call', 'private', 'local-model', allow_private=True,
                             send=lambda *a: {'choices': [{'message': {'content': json.dumps(dict(self.good, request_sha256=digest(read_json(tmp / 'req/REQUEST.json'))))}}]})
            self.assertEqual(out['provider'], 'private')
            provenance = read_json(tmp / 'call' / 'CALL-PROVENANCE.json')
            self.assertEqual(provenance['max_output_tokens_source'], 'derived')
            self.assertGreaterEqual(provenance['max_output_tokens'], 256)
            call_files(tmp / 'req/REQUEST.json', tmp / 'call2', 'private', 'local-model', allow_private=True,
                       max_output_tokens=2048,
                       send=lambda *a: {'choices': [{'message': {'content': json.dumps(dict(self.good, request_sha256=digest(read_json(tmp / 'req/REQUEST.json'))))}}]})
            provenance = read_json(tmp / 'call2' / 'CALL-PROVENANCE.json')
            self.assertEqual((provenance['max_output_tokens'], provenance['max_output_tokens_source']), (2048, 'requested'))
        finally:
            os.environ.pop('IAF_LLM_ENDPOINT', None)


class StudioEndpointTests(unittest.TestCase):
    def test_assist_prepare_and_import_without_network(self):
        import base64
        source = {'name': 'synthetic-orders.pptx', 'content_base64': base64.b64encode(PPTX.read_bytes()).decode()}
        prepared = assist_prepare({'op': 'extract', 'source': source, 'style': 'b2b-file-edi', 'classification': 'synthetic'}, demonstration=True)
        self.assertFalse(prepared['external_call'])
        response = {'schema': 'architecture-llm-extract-response/0.1', 'request_sha256': prepared['request_sha256'],
                    'claims': [{'id': 'c1', 'subject': 'orders', 'attribute': 'transport', 'scope': {'phase': 'TO_BE', 'flow': 'orders', 'boundary': 'partner'},
                                'value': 'mft', 'unit': 2, 'quote': 'File - MFT', 'confidence': 'high'}], 'reconciliations': []}
        imported = assist_import({'request': prepared['request'], 'response': json.dumps(response)})
        self.assertEqual(imported['proposals']['summary']['quote_verified'], 1)
        self.assertIn('Proposals, not facts', imported['markdown'])
        challenge = assist_prepare({'op': 'challenge', 'assessment': read_json(ASSESSMENT), 'style': 'b2b-file-edi'})
        self.assertEqual(challenge['request']['operation'], 'challenge')
        with self.assertRaises(FrameworkError):
            assist_prepare({'op': 'extract', 'source': source, 'style': 'nope'})

    def test_repin_inputs_recomputes_pins_in_memory(self):
        assessment = read_json(ASSESSMENT)
        decision = read_json(DECISION)
        decision['title'] = decision['title'] + ' edited'
        stress = read_json(FX / 'stress/synthetic-order-stress.json')
        answer = repin_inputs({'assessment': assessment, 'decision': decision, 'stress': stress})
        self.assertTrue(any(c['field'] == 'decision_request_sha256' for c in answer['changes']))
        self.assertEqual(answer['inputs']['stress']['decision_request_sha256'], digest(answer['inputs']['decision']))


if __name__ == '__main__':
    unittest.main()
