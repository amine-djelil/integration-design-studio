"""Test-only launcher for tests/ui/ui_prefill_e2e.mjs: the local app (--allow-llm-calls) with an injected model
transport answering a prefill request. No network: the transport logs, one JSON line per call, what would have left
the machine (URL, whether the credential came from the server environment, operation, request pin).

Usage: python tests/ui/prefill_server.py <root> <log.jsonl>   (prints the app's JSON status line)
"""
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from iaf.web import server  # noqa: E402

KEY = 'server-environment-test-key'


def main():
    root, log = sys.argv[1], Path(sys.argv[2])
    os.environ['ANTHROPIC_API_KEY'] = KEY
    os.environ.pop('OPENAI_API_KEY', None)
    os.environ['IAF_LLM_ENDPOINT'] = 'https://llm.internal.invalid/v1/chat/completions'

    def send(url, headers, payload, timeout):
        content = payload['messages'][-1]['content']
        text = content if isinstance(content, str) else [p['text'] for p in content if p.get('type') == 'text'][-1]
        sha = re.search(r'"request_sha256": "([0-9a-f]{64})"', text).group(1)
        operation = re.search(r'"operation": "([a-z]+)"', text).group(1)
        answer = {'schema': 'architecture-llm-prefill-response/0.1', 'request_sha256': sha, 'proposals': [
            {'question_id': 'objective', 'value': 'Send web shop orders to the ERP', 'units': [1],
             'quote': 'Orders flow from the web shop to the ERP over HTTPS.', 'confidence': 'high'},
            {'question_id': 'target', 'value': 'ERP', 'units': [1],
             'quote': 'Orders flow from the web shop to the ERP over HTTPS.', 'confidence': 'high'}]}
        with log.open('a', encoding='utf-8', newline='\n') as handle:
            handle.write(json.dumps({'url': url, 'credential_from_server_environment': headers.get('x-api-key') == KEY,
                                     'operation': operation, 'request_sha256': sha}) + '\n')
        return {'content': [{'type': 'text', 'text': json.dumps(answer)}], 'stop_reason': 'end_turn'}

    # Trusted-local (not --demo), root in a temporary folder; the page chooses the synthetic classification.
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
