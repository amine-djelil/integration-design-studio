import base64, tempfile
from pathlib import Path
from iaf.model import FrameworkError
from iaf.pilot import Pilot, demo_input
SPEC = Path('iaf/fixtures/documents/spec.md')
row = {'question_id': 'source', 'value': 'web shop', 'proposed_value': 'web shop', 'decision': 'accepted',
       'quote': 'A fictitious quotation that is in no document.', 'location': {'section': 9},
       'quote_status': 'QUOTE_PRESENT', 'confidence': 'high', 'override': None}
session = {'schema': 'design-answer-provenance/0.1', 'operation': 'prefill', 'document_name': 'other.pdf',
           'document_sha256': 'a' * 64, 'request_sha256': 'b' * 64, 'response_sha256': 'c' * 64,
           'call_id': None, 'classification': 'synthetic', 'accepted': [row], 'rejected': []}
for with_doc in (True, False):
    data = demo_input(); data['values']['source'] = 'web shop'
    if with_doc:
        data['source_document'] = {'name': 'spec.md', 'content_base64': base64.b64encode(SPEC.read_bytes()).decode()}
    data['answer_provenance'] = [session]
    with tempfile.TemporaryDirectory() as t:
        try:
            p = Pilot(Path(t)).create(data)
            r = p['answer_provenance']
            print('F-02 REPRODUCED (doc=%s):' % with_doc, r['human_decision'], r['sessions'][0]['quotations_rechecked'])
        except FrameworkError as e:
            print('F-02 REFUTED (doc=%s):' % with_doc, e.code, e)
# forged request sha on the right document, pasted path
from iaf.llm_assist import index_document, prepare
from iaf.model import digest
import hashlib
req = prepare('prefill', document=index_document(SPEC), classification='synthetic')
row2 = dict(row, quote='Orders flow from the web shop to the ERP over HTTPS.', location={'section': 1})
s2 = dict(session, document_name='spec.md', document_sha256=hashlib.sha256(SPEC.read_bytes()).hexdigest(), accepted=[row2])
data = demo_input(); data['values']['source'] = 'web shop'
data['source_document'] = {'name': 'spec.md', 'content_base64': base64.b64encode(SPEC.read_bytes()).decode()}
data['answer_provenance'] = [s2]
with tempfile.TemporaryDirectory() as t:
    try:
        p = Pilot(Path(t)).create(data)
        print('F-02b REPRODUCED forged request sha accepted:', p['answer_provenance']['sessions'][0]['request_sha256'][:8])
    except FrameworkError as e:
        print('F-02b REFUTED:', e.code, e)
