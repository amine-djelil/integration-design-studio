"""Test-only launcher for tests/ui/ui_assist_call_e2e.mjs: the local app (--allow-llm-calls) with an
injected model transport. No network: the transport answers like the provider and logs, one JSON line per call, what
would have left the machine (URL, whether the credential came from the server environment, image count, request pin).

Usage: python tests/ui/assist_call_server.py <root> <log.jsonl>   (prints the app's JSON status line)
"""
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from iaf.web import server  # noqa: E402

KEY = 'server-environment-test-key'
SCOPE = {'phase': 'TO_BE', 'flow': 'orders', 'boundary': 'erp-inbound'}


def main():
    root, log = sys.argv[1], Path(sys.argv[2])
    os.environ['ANTHROPIC_API_KEY'] = KEY
    os.environ.pop('OPENAI_API_KEY', None)
    os.environ['IAF_LLM_ENDPOINT'] = 'https://llm.internal.invalid/v1/chat/completions'

    def send(url, headers, payload, timeout):
        content = payload['messages'][-1]['content']
        parts = content if isinstance(content, list) else [{'type': 'text', 'text': content}]
        text = [p['text'] for p in parts if p.get('type') == 'text'][-1]
        sha = re.search(r'"request_sha256": "([0-9a-f]{64})"', text).group(1)
        images = sum(p.get('type') in ('image', 'image_url') for p in parts)
        answer = {'schema': 'architecture-llm-extract-response/0.1', 'request_sha256': sha, 'reconciliations': [],
                  'claims': [{'id': 'llm-transport', 'subject': 'orders', 'attribute': 'transport', 'scope': SCOPE,
                              'value': 'HTTPS', 'unit': 1, 'quote': 'Orders flow from the web shop to the ERP over HTTPS.',
                              'confidence': 'high'}]}
        if '"visuals"' in text:
            answer['visual_claims'] = [{'id': 'llm-scan', 'subject': 'orders', 'attribute': 'error_handling', 'scope': SCOPE,
                                        'value': 'park after 3 retries', 'image': 'img-001', 'unit': 2,
                                        'transcription': 'RETRY 3X THEN PARK', 'confidence': 'medium'}]
        with log.open('a', encoding='utf-8', newline='\n') as handle:
            handle.write(json.dumps({'url': url, 'credential_from_server_environment': headers.get('x-api-key') == KEY,
                                     'header_names': sorted(headers), 'images': images, 'request_sha256': sha,
                                     'timeout': timeout}) + '\n')
        return {'content': [{'type': 'text', 'text': json.dumps(answer)}], 'stop_reason': 'end_turn'}

    # Trusted-local (not --demo) so that an internal document can be prepared; the root is a temporary folder.
    http = server(root, allow_llm_calls=True, llm_send=send)
    print(json.dumps({'url': 'http://127.0.0.1:' + str(http.server_port), 'llm_calls': 'ENABLED_TEST_TRANSPORT'}), flush=True)
    try:
        http.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        http.server_close()


if __name__ == '__main__':
    main()
