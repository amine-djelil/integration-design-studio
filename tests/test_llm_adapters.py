"""Provider adapters, derived output budget and explicit truncation (T-B03). Mock transport only, no network."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from iaf import llm_assist, llm_review
from iaf.llm_review import (ADAPTERS, MAX_FINDINGS, TOKENS_PER_FINDING, ProviderAdapter, adapter_for,
                            output_token_budget, prepare_file, prepare_result, register_adapter,
                            response_template)
from iaf.model import FrameworkError, digest, read_json

ROOT = Path(__file__).resolve().parents[1]
PPTX = ROOT / 'iaf/fixtures/evidence/synthetic-orders.pptx'


def no_network(*args):
    raise AssertionError('send must not be called')


def openai_body(text, status='completed', reason=None):
    body = {'status': status, 'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': text}]}]}
    if reason:
        body['incomplete_details'] = {'reason': reason}
    return body


def anthropic_body(text, stop_reason='end_turn'):
    return {'content': [{'type': 'text', 'text': text}], 'stop_reason': stop_reason}


def private_body(text, finish_reason='stop'):
    return {'choices': [{'message': {'content': text}, 'finish_reason': finish_reason}]}


class Base(unittest.TestCase):
    def reject(self, code, fn, *args, **kwargs):
        with self.assertRaises(FrameworkError) as ctx:
            fn(*args, **kwargs)
        self.assertEqual(ctx.exception.code, code)
        return ctx.exception


class ReviewAdapterTests(Base):
    @classmethod
    def setUpClass(cls):
        from iaf.decision_evaluation import evaluate
        result = evaluate(read_json(ROOT / 'examples/decision/synthetic-order-decision.json'),
                          ROOT / 'examples/evidence/synthetic-orders.pptx',
                          read_json(ROOT / 'examples/evidence/synthetic-assessment.json'))
        cls.result = result
        cls.request = prepare_result(result)
        cls.answer = json.dumps(response_template(cls.request))

    def call(self, provider, send, **kwargs):
        env = {'OPENAI_API_KEY': 'fake', 'ANTHROPIC_API_KEY': 'fake'}
        with patch.dict(os.environ, env):
            return llm_review.remote_response(self.request, provider, 'model-synthetic', allow_external=True,
                                              send=send, **kwargs)

    def test_registry_and_review_is_public_only(self):
        self.assertEqual({'openai', 'anthropic', 'private'} <= set(ADAPTERS), True)
        self.assertFalse(ADAPTERS['private'].public)
        self.reject('LLM_PROVIDER', adapter_for, 'private', public_only=True)
        with patch.dict(os.environ, {'IAF_LLM_ENDPOINT': 'https://llm.internal.example/v1/chat/completions'}):
            self.reject('LLM_PROVIDER', self.call, 'private', no_network)

    def test_budget_derived_from_max_findings_not_fixed(self):
        expected = output_token_budget(MAX_FINDINGS, TOKENS_PER_FINDING)
        self.assertGreater(expected, 1800)
        self.assertGreaterEqual(expected, MAX_FINDINGS * TOKENS_PER_FINDING)
        seen = {}

        def send_openai(url, headers, payload, timeout):
            seen['openai'] = payload['max_output_tokens']
            return openai_body(self.answer)

        def send_anthropic(url, headers, payload, timeout):
            seen['anthropic'] = payload['max_tokens']
            return anthropic_body(self.answer)
        self.call('openai', send_openai)
        self.call('anthropic', send_anthropic)
        self.assertEqual(seen, {'openai': expected, 'anthropic': expected})

    def test_budget_override_is_bounded(self):
        seen = {}

        def send(url, headers, payload, timeout):
            seen['tokens'] = payload['max_tokens']
            return anthropic_body(self.answer)
        self.call('anthropic', send, max_output_tokens=4096)
        self.assertEqual(seen['tokens'], 4096)
        for bad in (10, 10 ** 6, 4096.0, '4096'):
            self.reject('LLM_LIMIT', self.call, 'anthropic', no_network, max_output_tokens=bad)

    def test_openai_max_output_tokens_is_truncation_not_invalid_json(self):
        # Even a syntactically complete text is refused: an incomplete answer is never parsed.
        for text in ('{"schema": "architecture-llm-respo', self.answer):
            error = self.reject('LLM_TRUNCATED', self.call, 'openai',
                                lambda *a, t=text: openai_body(t, 'incomplete', 'max_output_tokens'))
            self.assertIn('max-token', str(error))

    def test_anthropic_max_tokens_is_truncation(self):
        self.reject('LLM_TRUNCATED', self.call, 'anthropic',
                    lambda *a: anthropic_body('{"schema": "architecture-llm-', 'max_tokens'))

    def test_other_stop_reasons_are_incomplete_and_sanitized(self):
        error = self.reject('LLM_REMOTE_INCOMPLETE', self.call, 'openai',
                            lambda *a: openai_body(self.answer, 'incomplete', 'content_filter'))
        self.assertIn('incomplete/content_filter', str(error))
        error = self.reject('LLM_REMOTE_INCOMPLETE', self.call, 'anthropic',
                            lambda *a: anthropic_body(self.answer, 'refusal<script>\n' + 'x' * 200))
        self.assertNotIn('<', str(error))
        self.assertNotIn('\n', str(error))
        self.assertLess(len(str(error)), 120)

    def test_non_object_body_rejected(self):
        self.reject('LLM_REMOTE_FORMAT', self.call, 'openai', lambda *a: ['not', 'an', 'object'])

    def test_guards_run_before_any_send(self):
        self.reject('LLM_EXPLICIT_CONSENT', llm_review.remote_response, self.request, 'openai', 'm', send=no_network)
        env = {k: v for k, v in os.environ.items() if k != 'ANTHROPIC_API_KEY'}
        with patch.dict(os.environ, env, clear=True):
            self.reject('LLM_CREDENTIAL', llm_review.remote_response, self.request, 'anthropic', 'm',
                        allow_external=True, send=no_network)

    def test_call_file_uses_injected_transport(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / 'result.json').write_text(json.dumps(self.result), encoding='utf-8', newline='\n')
            prepare_file(tmp / 'result.json', tmp / 'req')
            with patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'fake'}):
                out = llm_review.call_file(tmp / 'req/REQUEST.json', tmp / 'result.json', tmp / 'call',
                                           'anthropic', 'model-synthetic', allow_external=True,
                                           send=lambda *a: anthropic_body(self.answer))
            self.assertEqual(out['findings'], 0)
            provenance = json.loads((tmp / 'call/CALL-PROVENANCE.json').read_text(encoding='utf-8'))
            self.assertEqual(provenance['max_output_tokens'],
                             llm_review.output_token_budget(llm_review.MAX_FINDINGS, llm_review.TOKENS_PER_FINDING))
            self.assertEqual(provenance['max_output_tokens_source'], 'derived')


class AssistAdapterTests(Base):
    def setUp(self):
        self.request = llm_assist.prepare('extract', document=llm_assist.index_document(PPTX), classification='synthetic')
        self.answer = json.dumps({'schema': 'architecture-llm-extract-response/0.1', 'request_sha256': digest(self.request),
                                  'claims': [], 'reconciliations': []})

    def call(self, provider, send, **kwargs):
        env = {'OPENAI_API_KEY': 'fake', 'ANTHROPIC_API_KEY': 'fake',
               'IAF_LLM_ENDPOINT': 'https://llm.internal.example/v1/chat/completions'}
        with patch.dict(os.environ, env):
            return llm_assist.remote_response(self.request, provider, 'model-synthetic', allow_external=True,
                                              allow_private=True, send=send, **kwargs)

    def test_per_operation_budget_is_sent_to_every_provider(self):
        expected = output_token_budget(llm_assist.MAX_ITEMS['extract'], llm_assist.TOKENS_PER_ITEM['extract'])
        seen = {}
        bodies = {'openai': openai_body, 'anthropic': anthropic_body, 'private': private_body}
        for provider, body in bodies.items():
            def send(url, headers, payload, timeout, provider=provider, body=body):
                seen[provider] = payload.get('max_output_tokens', payload.get('max_tokens'))
                return body(self.answer)
            self.call(provider, send)
        self.assertEqual(set(seen.values()), {expected})

    def test_truncation_detected_for_every_provider(self):
        partial = '{"schema": "architecture-llm-extract-response/0.1", "claims": [{"id": "c1", "subj'
        self.reject('LLM_TRUNCATED', self.call, 'openai', lambda *a: openai_body(partial, 'incomplete', 'max_output_tokens'))
        self.reject('LLM_TRUNCATED', self.call, 'anthropic', lambda *a: anthropic_body(partial, 'max_tokens'))
        self.reject('LLM_TRUNCATED', self.call, 'private', lambda *a: private_body(partial, 'length'))
        self.reject('LLM_REMOTE_INCOMPLETE', self.call, 'private', lambda *a: private_body(self.answer, 'content_filter'))

    def test_private_still_needs_consent_and_https(self):
        with patch.dict(os.environ, {'IAF_LLM_ENDPOINT': 'https://llm.internal.example/v1'}):
            self.reject('LLM_EXPLICIT_CONSENT', llm_assist.remote_response, self.request, 'private', 'm', send=no_network)
        with patch.dict(os.environ, {'IAF_LLM_ENDPOINT': 'http://llm.internal.example/v1'}):
            self.reject('LLM_CREDENTIAL', llm_assist.remote_response, self.request, 'private', 'm',
                        allow_private=True, send=no_network)

    def test_public_provider_refuses_internal_before_send(self):
        request = llm_assist.prepare('extract', document=llm_assist.index_document(PPTX), classification='internal')
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'fake'}):
            self.reject('LLM_CLASSIFICATION', llm_assist.remote_response, request, 'openai', 'm',
                        allow_external=True, send=no_network)

    def test_new_provider_is_one_adapter_class(self):
        class EchoAdapter(ProviderAdapter):
            name = 'test-echo'
            url = 'https://echo.invalid/v1'
            env_key = 'IAF_TEST_ECHO_KEY'

            def headers(self, secret):
                return {'X-Key': secret}

            def build_request(self, model, system, text, max_tokens):
                return {'model': model, 'prompt': text, 'limit': max_tokens}

            def stop_reason(self, body):
                return 'max_tokens' if body.get('cut') else 'complete'

            def parse_text(self, body):
                return body['text']
        register_adapter(EchoAdapter())
        self.addCleanup(ADAPTERS.pop, 'test-echo', None)
        with patch.dict(os.environ, {'IAF_TEST_ECHO_KEY': 'k'}):
            data = llm_assist.remote_response(self.request, 'test-echo', 'm', allow_external=True,
                                              send=lambda url, h, p, t: {'text': self.answer})
            self.assertEqual(data['request_sha256'], digest(self.request))
            self.reject('LLM_TRUNCATED', llm_assist.remote_response, self.request, 'test-echo', 'm',
                        allow_external=True, send=lambda *a: {'text': self.answer, 'cut': True})

    def test_registry_rejects_public_adapter_without_https(self):
        class Bad(ProviderAdapter):
            name = 'bad'
            url = 'http://plain.invalid'
        self.reject('LLM_PROVIDER', register_adapter, Bad())
        self.reject('LLM_PROVIDER', register_adapter, object())
        self.assertNotIn('bad', ADAPTERS)


if __name__ == '__main__':
    unittest.main()
