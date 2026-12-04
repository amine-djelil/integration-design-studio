"""v1.30: model call from the review workbench, made by the local server (opt-in, iaf app --allow-llm-calls).

Every test injects the transport: no network. The guards are those of llm-assist-call."""
import base64
import http.client as httpclient
import json
import os
import re
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from iaf import audit_log
from iaf.assist_call import call, options, records
from iaf.model import FrameworkError, digest, read_json
from iaf.review_workbench import ReviewWorkbench, assist_prepare, replay_review
from iaf.web import server

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / 'iaf/fixtures/pdf/synthetic-design.pdf'
SOURCE = {'name': 'design.pdf', 'content_base64': base64.b64encode(PDF.read_bytes()).decode('ascii')}
SCOPE = {'phase': 'TO_BE', 'flow': 'orders', 'boundary': 'erp-inbound'}
ENV = {'ANTHROPIC_API_KEY': 'server-secret-a', 'OPENAI_API_KEY': '', 'IAF_LLM_API_KEY': 'server-secret-p',
       'IAF_LLM_ENDPOINT': 'https://llm.internal.invalid/v1/chat/completions'}


def prompt_text(payload):
    """The user text of an Anthropic / OpenAI-compatible payload (last text part)."""
    if 'messages' in payload:
        content = payload['messages'][-1]['content']
    else:
        content = payload['input'][0]['content'] if isinstance(payload['input'], list) else payload['input']
    if isinstance(content, list):
        content = [c.get('text') for c in content if c.get('type') in ('text', 'input_text')][-1]
    return content


def extract_answer(text, sha=None, visual=True):
    sha = sha or re.search(r'"request_sha256": "([0-9a-f]{64})"', text).group(1)
    answer = {'schema': 'architecture-llm-extract-response/0.1', 'request_sha256': sha, 'reconciliations': [],
              'claims': [{'id': 'c1', 'subject': 'orders', 'attribute': 'transport', 'scope': SCOPE, 'value': 'HTTPS', 'unit': 1,
                          'quote': 'Orders flow from the web shop to the ERP over HTTPS.', 'confidence': 'high'}]}
    if visual:
        answer['visual_claims'] = [{'id': 'v1', 'subject': 'orders', 'attribute': 'error_handling', 'scope': SCOPE,
                                    'value': 'park after 3 retries', 'image': 'img-001', 'unit': 2,
                                    'transcription': 'RETRY 3X THEN PARK', 'confidence': 'medium'}]
    return answer


class Transport:
    """Injected transport: records what would leave the machine and answers like the provider."""
    def __init__(self, reply=None):
        self.calls = []
        self.reply = reply

    def __call__(self, url, headers, payload, timeout):
        self.calls.append({'url': url, 'headers': headers, 'payload': payload, 'timeout': timeout})
        if self.reply:
            return self.reply(payload)
        text = prompt_text(payload)
        text = json.dumps(extract_answer(text, visual='"visuals"' in text))
        if 'messages' in payload and 'system' in payload:          # anthropic
            return {'content': [{'type': 'text', 'text': text}], 'stop_reason': 'end_turn'}
        if 'messages' in payload:                                 # private (OpenAI-compatible chat)
            return {'choices': [{'message': {'content': text}, 'finish_reason': 'stop'}]}
        return {'status': 'completed', 'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': text}]}]}


def prepared(visuals='none', classification='synthetic', root=None, **extra):
    # v1.32.x (review F-04): the server calls a model only with a request it prepared itself (recorded under root).
    return assist_prepare({'op': 'extract', 'source': SOURCE, 'classification': classification, 'visuals': visuals, **extra},
                          root=root)


def images_of(answer):
    return [{'id': i['id'], 'content_base64': i['content_base64']} for i in answer['visuals']['images']]


class CallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.env = mock.patch.dict(os.environ, ENV)
        self.env.start()

    def prepared(self, *args, **kwargs):
        return prepared(*args, root=self.root, **kwargs)

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def code(self, data, send=None, **kwargs):
        send = send or Transport()
        try:
            call(data, root=self.root, send=send, **kwargs)
        except FrameworkError as exc:
            return exc.code
        self.fail('call accepted')

    def test_options_off_by_default_and_never_expose_credentials(self):
        self.assertEqual(options(False), {'enabled': False})
        value = options(True)
        text = json.dumps(value)
        self.assertNotIn('server-secret', text)
        rows = {p['id']: p for p in value['providers']}
        self.assertEqual(rows['anthropic']['endpoint_host'], 'api.anthropic.com')
        self.assertEqual((rows['anthropic']['configured'], rows['openai']['configured']), (True, False))   # no OpenAI key
        self.assertEqual(rows['private']['endpoint_host'], 'llm.internal.invalid')
        self.assertEqual(rows['private']['classifications'], ['synthetic', 'internal', 'restricted'])
        self.assertEqual(value['credentials'], 'SERVER_ENVIRONMENT_ONLY')

    def test_visual_call_to_a_public_provider_is_recorded_and_validated(self):
        answer = self.prepared('embedded')
        send = Transport()
        result = call({'request': answer['request'], 'provider': 'anthropic', 'model': 'model-x', 'allow_external': True,
                       'images': images_of(answer)}, root=self.root, send=send)
        sent = send.calls[0]
        self.assertEqual(sent['url'], 'https://api.anthropic.com/v1/messages')
        self.assertEqual(sent['headers']['x-api-key'], 'server-secret-a')            # from the server environment
        self.assertEqual(sum(c.get('type') == 'image' for c in sent['payload']['messages'][0]['content']), 1)
        self.assertEqual(sent['timeout'], 60)
        proposals = result['proposals']
        self.assertEqual(proposals['accepted_claims'][0]['evidence'][0]['page'], 1)
        self.assertEqual(proposals['visual_claims'][0]['quote_status'], 'LLM_TRANSCRIBED_REVIEW_REQUIRED')
        self.assertEqual((result['human_approval'], proposals['human_approval']), ('NOT_RECORDED', 'NOT_RECORDED'))
        folder = self.root / 'llm-calls' / result['call_id']
        provenance = read_json(folder / 'CALL-PROVENANCE.json')
        self.assertEqual(provenance, result['call_provenance'])
        self.assertEqual((provenance['request_sha256'], provenance['endpoint_host'], provenance['channel']),
                         (digest(answer['request']), 'api.anthropic.com', 'STUDIO_SERVER'))
        self.assertEqual(provenance['images']['count'], 1)
        self.assertEqual(provenance['consent_recorded'], {'allow_external': True, 'allow_private': False,
                                                          'allow_unredacted_visuals': False})
        self.assertEqual(read_json(folder / 'AI-RESPONSE.json'), result['response'])
        entry = audit_log.read(self.root)[-1]
        self.assertEqual((entry['event'], entry['subject'], entry['details']['outcome'], entry['details']['images']),
                         ('review.assist_call', result['call_id'], 'RESPONSE_VALIDATED', 1))
        self.assertNotIn('server-secret', json.dumps(audit_log.read(self.root)))
        self.assertEqual(audit_log.verify(self.root)['status'], 'INTACT')

    def test_private_endpoint_for_internal_documents(self):
        answer = self.prepared('none', 'internal')
        send = Transport()
        result = call({'request': answer['request'], 'provider': 'private', 'model': 'local/model', 'allow_private': True},
                      root=self.root, send=send)
        self.assertEqual(send.calls[0]['url'], ENV['IAF_LLM_ENDPOINT'])
        self.assertEqual(send.calls[0]['headers']['Authorization'], 'Bearer server-secret-p')
        self.assertEqual(result['call_provenance']['endpoint'], 'IAF_LLM_ENDPOINT:llm.internal.invalid')
        self.assertEqual(result['call_provenance']['classification'], 'internal')

    def test_consent_and_provider_guards_refuse_before_sending(self):
        request = self.prepared()['request']
        internal = self.prepared('none', 'internal')['request']
        send = Transport()
        cases = [
            ({'request': request, 'provider': 'anthropic', 'model': 'm'}, 'LLM_EXPLICIT_CONSENT'),
            ({'request': request, 'provider': 'anthropic', 'model': 'm', 'allow_private': True}, 'ASSIST_INPUT'),
            ({'request': request, 'provider': 'private', 'model': 'm', 'allow_external': True}, 'ASSIST_INPUT'),
            ({'request': request, 'provider': 'private', 'model': 'm'}, 'LLM_EXPLICIT_CONSENT'),
            ({'request': internal, 'provider': 'anthropic', 'model': 'm', 'allow_external': True}, 'LLM_CLASSIFICATION'),
            ({'request': request, 'provider': 'anthropic', 'model': 'm', 'allow_external': 'yes'}, 'REVIEW_INPUT'),
            ({'request': request, 'provider': 'anthropic', 'model': 'm', 'allow_external': True, 'api_key': 'x'}, 'REVIEW_INPUT'),
            ({'request': request, 'provider': 'anthropic', 'model': 'm', 'allow_external': True,
              'endpoint': 'https://elsewhere.invalid'}, 'REVIEW_INPUT'),
            ({'request': request, 'provider': 'other', 'model': 'm', 'allow_external': True}, 'LLM_PROVIDER'),
            ({'request': request, 'provider': 'anthropic', 'model': 'bad model', 'allow_external': True}, 'LLM_PROVIDER'),
            ({'request': request, 'provider': 'anthropic', 'model': 'm', 'allow_external': True, 'timeout': 600}, 'LLM_LIMIT'),
            ({'request': request, 'provider': 'anthropic', 'model': 'm', 'allow_external': True, 'max_output_tokens': 10 ** 6},
             'LLM_LIMIT'),
            ({'request': {**request, 'schema': 'x'}, 'provider': 'anthropic', 'model': 'm', 'allow_external': True}, 'REVIEW_INPUT'),
            ({'request': request, 'provider': 'anthropic', 'model': 'm', 'allow_external': True,
              'images': [{'id': 'img-001', 'content_base64': ''}]}, 'ASSIST_INPUT'),
        ]
        for data, expected in cases:
            self.assertEqual(self.code(data, send), expected, data.keys())
        self.assertEqual(send.calls, [])
        self.assertFalse((self.root / 'llm-calls').exists())

    def test_synthetic_only_preview_and_missing_credentials(self):
        internal = self.prepared('none', 'internal')['request']
        self.assertEqual(self.code({'request': internal, 'provider': 'private', 'model': 'm', 'allow_private': True},
                                   demonstration=True), 'REVIEW_DEMO_ONLY')
        request = self.prepared()['request']
        self.assertEqual(self.code({'request': request, 'provider': 'openai', 'model': 'm', 'allow_external': True}),
                         'LLM_CREDENTIAL')
        with mock.patch.dict(os.environ, {'IAF_LLM_ENDPOINT': 'http://plain.invalid/v1'}):
            self.assertEqual(self.code({'request': request, 'provider': 'private', 'model': 'm', 'allow_private': True}),
                             'LLM_CREDENTIAL')

    def test_images_must_match_their_pins_and_unredacted_consent_is_asked_again(self):
        answer = self.prepared('embedded')
        base = {'request': answer['request'], 'provider': 'anthropic', 'model': 'm', 'allow_external': True}
        self.assertEqual(self.code(base), 'VISUAL_MISSING')
        forged = base64.b64encode(b'\x89PNG\r\n\x1a\nforged').decode('ascii')
        self.assertEqual(self.code({**base, 'images': [{'id': 'img-001', 'content_base64': forged}]}), 'VISUAL_PIN')
        self.assertEqual(self.code({**base, 'images': [{'id': 'img-002', 'content_base64': forged}]}), 'VISUAL_MISSING')
        acknowledged = self.prepared('embedded', 'internal', redact=['Zürich'], allow_unredacted_visuals=True)
        self.assertTrue(acknowledged['request']['visuals']['unredacted_images_acknowledged'])
        data = {'request': acknowledged['request'], 'provider': 'private', 'model': 'm', 'allow_private': True,
                'images': images_of(acknowledged)}
        self.assertEqual(self.code(data), 'ASSIST_VISUAL_REDACTION')
        result = call({**data, 'allow_unredacted_visuals': True}, root=self.root, send=Transport())
        self.assertTrue(result['call_provenance']['consent_recorded']['allow_unredacted_visuals'])

    def test_invalid_responses_are_refused_and_the_attempt_is_audited(self):
        request = self.prepared()['request']
        data = {'request': request, 'provider': 'anthropic', 'model': 'm', 'allow_external': True}
        stale = Transport(lambda p: {'content': [{'type': 'text', 'text': json.dumps(extract_answer('', '0' * 64, False))}],
                                     'stop_reason': 'end_turn'})
        self.assertEqual(self.code(data, stale), 'ASSIST_STALE')
        truncated = Transport(lambda p: {'content': [{'type': 'text', 'text': '{"schema"'}], 'stop_reason': 'max_tokens'})
        self.assertEqual(self.code(data, truncated), 'LLM_TRUNCATED')
        failures = [e for e in audit_log.read(self.root) if e['details'].get('outcome') == 'FAILED']
        self.assertEqual([e['details']['code'] for e in failures], ['ASSIST_STALE', 'LLM_TRUNCATED'])
        self.assertEqual(failures[0]['details']['endpoint_host'], 'api.anthropic.com')
        self.assertFalse((self.root / 'llm-calls').exists())

    def test_default_transport_is_the_no_redirect_https_post(self):
        request = self.prepared()['request']
        transport = Transport()
        with mock.patch('iaf.llm_review._post', transport):
            call({'request': request, 'provider': 'anthropic', 'model': 'm', 'allow_external': True}, root=self.root)
        self.assertEqual(len(transport.calls), 1)

    def test_classified_call_records_are_not_written_into_git(self):
        (self.root / '.git').mkdir()
        internal = self.prepared('none', 'internal')['request']
        send = Transport()
        self.assertEqual(self.code({'request': internal, 'provider': 'private', 'model': 'm', 'allow_private': True}, send),
                         'LLM_RESTRICTED_GIT')
        self.assertEqual(send.calls, [])

    def test_review_records_the_calls_it_names(self):
        request = self.prepared()['request']
        result = call({'request': request, 'provider': 'anthropic', 'model': 'm', 'allow_external': True},
                      root=self.root, send=Transport())
        workbench = ReviewWorkbench(self.root)
        assessment = read_json(ROOT / 'iaf/fixtures/pdf/synthetic-assessment.json')
        with self.assertRaises(FrameworkError) as ctx:
            workbench.create({'source': SOURCE, 'assessment': assessment, 'llm_calls': ['call-' + '0' * 24]})
        self.assertEqual(ctx.exception.code, 'REVIEW_LLM_CALL')
        with self.assertRaises(FrameworkError) as ctx:
            workbench.create({'source': SOURCE, 'assessment': assessment, 'llm_calls': ['../x']})
        self.assertEqual(ctx.exception.code, 'REVIEW_INPUT')
        meta = workbench.create({'source': SOURCE, 'assessment': assessment, 'llm_calls': [result['call_id']]})
        self.assertEqual(meta['llm_call_ids'], [result['call_id']])
        folder = self.root / 'dossiers' / meta['id']
        stored = read_json(folder / 'inputs/llm-call-provenance.json')
        self.assertEqual(stored['calls'], [result['call_provenance']])
        self.assertIn('Model calls made by the local Studio server: 1', (folder / 'evidence/REVIEW.md').read_text(encoding='utf-8'))
        self.assertEqual(replay_review(folder)['state'], 'IDENTICAL')
        plain = workbench.create({'source': SOURCE, 'assessment': assessment})
        self.assertNotIn('llm_call_ids', plain)
        # A call made at another classification than the review's is refused (review F-04, integration follow-up).
        other = dict(assessment, classification='internal')
        with self.assertRaises(FrameworkError) as ctx:
            workbench.create({'source': SOURCE, 'assessment': other, 'llm_calls': [result['call_id']]})
        self.assertEqual(ctx.exception.code, 'CLASSIFICATION_MISMATCH')
        self.assertFalse((self.root / 'dossiers' / plain['id'] / 'inputs/llm-call-provenance.json').exists())
        self.assertIsNone(records(self.root, None))


class WebRouteTests(unittest.TestCase):
    def start(self, **kwargs):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        http = server(temp.name, demonstration=True, **kwargs)
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(lambda: (http.shutdown(), http.server_close(), thread.join()))
        token = self.request(http, 'GET', '/api/bootstrap', token=None)[1]['token']
        return http, token

    def request(self, http, method, path, data=None, token=''):
        headers = {'Host': '127.0.0.1:' + str(http.server_port)}
        if token:
            headers['X-IAF-Token'] = token
        body = None
        if data is not None:
            headers['Content-Type'] = 'application/json'
            body = json.dumps(data)
        conn = httpclient.HTTPConnection('127.0.0.1', http.server_port, timeout=30)
        try:
            conn.request(method, path, body=body, headers=headers)
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def test_disabled_by_default(self):
        http, token = self.start()
        self.assertEqual(self.request(http, 'GET', '/api/review/assist/call-options', token=token), (200, {'enabled': False}))
        status, body = self.request(http, 'POST', '/api/review/assist/call',
                                    {'request': {}, 'provider': 'anthropic', 'model': 'm'}, token=token)
        self.assertEqual((status, body['error']['code']), (422, 'LLM_CALLS_DISABLED'))

    def test_enabled_route_uses_the_injected_transport(self):
        send = Transport()
        with mock.patch.dict(os.environ, ENV):
            http, token = self.start(allow_llm_calls=True, llm_send=send)
            self.assertTrue(self.request(http, 'GET', '/api/review/assist/call-options', token=token)[1]['enabled'])
            status, answer = self.request(http, 'POST', '/api/review/assist/prepare',
                                          {'op': 'extract', 'source': SOURCE, 'classification': 'synthetic'}, token=token)
            self.assertEqual(status, 200, answer)
            request = answer['request']
            status, body = self.request(http, 'POST', '/api/review/assist/call',
                                        {'request': request, 'provider': 'anthropic', 'model': 'm', 'allow_external': True},
                                        token=token)
        self.assertEqual(status, 200, body)
        self.assertEqual(body['proposals']['summary']['quote_verified'], 1)
        self.assertEqual(len(send.calls), 1)
        self.assertEqual(self.request(http, 'POST', '/api/review/assist/call', {'request': request}, token='')[0], 403)

    def test_network_preview_cannot_enable_calls(self):
        with self.assertRaises(FrameworkError) as ctx:
            server(tempfile.gettempdir(), demonstration=True, preview=True, allow_llm_calls=True)
        self.assertEqual(ctx.exception.code, 'PREVIEW_DEMO_ONLY')

    def test_cli_flag(self):
        from iaf.cli import parser as cli_parser
        self.assertTrue(cli_parser().parse_args(['app', '--allow-llm-calls']).allow_llm_calls)
        self.assertFalse(cli_parser().parse_args(['app']).allow_llm_calls)
        from iaf.cli_core import handle_app
        seen = []
        with mock.patch('iaf.web.serve', lambda *a, **k: seen.append(k)):
            handle_app(cli_parser().parse_args(['app', '--allow-llm-calls']))
            handle_app(cli_parser().parse_args(['app']))
        self.assertTrue(seen[0]['allow_llm_calls'])
        self.assertNotIn('allow_llm_calls', seen[1])


if __name__ == '__main__':
    unittest.main()
