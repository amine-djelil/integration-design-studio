import base64, json, os, tempfile
from pathlib import Path
from iaf.model import FrameworkError, digest
from iaf.llm_assist import prepare, index_document
from iaf.assist_call import call
os.environ['ANTHROPIC_API_KEY'] = 'mock-key'
sent = []
def send(url, headers, payload, timeout):
    sent.append(url)
    import re
    text = payload['messages'][-1]['content']
    text = text if isinstance(text, str) else [c['text'] for c in text if c.get('type') == 'text'][-1]
    sha = re.search(r'"request_sha256": "([0-9a-f]{64})"', text).group(1)
    return {'content': [{'type': 'text', 'text': json.dumps({'schema': 'architecture-llm-prefill-response/0.1', 'request_sha256': sha, 'proposals': []})}], 'stop_reason': 'end_turn'}
# 1) hand-built request (never prepared by this server), labelled synthetic by the caller
req = prepare('prefill', document=index_document('iaf/fixtures/documents/spec.md'), classification='synthetic')
with tempfile.TemporaryDirectory() as t:
    for label, r in [('hand-built synthetic', req)]:
        try:
            out = call({'request': r, 'provider': 'anthropic', 'model': 'm', 'allow_external': True}, root=Path(t), send=send)
            print('F-04 REPRODUCED (%s): sent to' % label, sent[-1], 'classification', out['call_provenance']['classification'])
        except FrameworkError as e:
            print('F-04 REFUTED (%s):' % label, e.code, e)
    # 2) prepared by the server as internal, relabelled synthetic by the client
    from iaf.review_workbench import assist_prepare
    import inspect
    kw = {'root': Path(t)} if 'root' in inspect.signature(assist_prepare).parameters else {}
    src = {'name': 'spec.md', 'content_base64': base64.b64encode(Path('iaf/fixtures/documents/spec.md').read_bytes()).decode()}
    p = assist_prepare({'op': 'prefill', 'source': src, 'classification': 'internal'}, **kw)
    relabelled = dict(p['request'], classification='synthetic')
    try:
        out = call({'request': relabelled, 'provider': 'anthropic', 'model': 'm', 'allow_external': True}, root=Path(t), send=send)
        print('F-04 REPRODUCED (internal relabelled synthetic): sent to', sent[-1])
    except FrameworkError as e:
        print('F-04 REFUTED (internal relabelled synthetic):', e.code, e)
