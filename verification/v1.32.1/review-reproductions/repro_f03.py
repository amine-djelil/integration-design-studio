import base64, sys, tempfile
from pathlib import Path
from iaf.llm_assist import index_document, prepare
from iaf.model import digest, FrameworkError
from iaf.pilot import Pilot, demo_input
EML = Path('iaf/fixtures/documents/spec.eml')
QUOTE = 'Orders flow from the web shop to the ERP over HTTPS.'
req = prepare('prefill', document=index_document(EML), classification='synthetic')
resp = {'schema': 'architecture-llm-prefill-response/0.1', 'request_sha256': digest(req), 'proposals': []}
row = {'question_id': 'source', 'value': 'web shop', 'proposed_value': 'web shop', 'decision': 'accepted', 'quote': QUOTE,
       'location': {'attachment': 2}, 'quote_status': 'QUOTE_PRESENT', 'confidence': 'high', 'override': None}
session = {'schema': 'design-answer-provenance/0.1', 'operation': 'prefill', 'document_name': 'spec.eml',
           'document_sha256': req['document']['source_sha256'], 'request_sha256': digest(req), 'response_sha256': digest(resp),
           'call_id': None, 'classification': 'synthetic', 'accepted': [row], 'rejected': []}
data = demo_input(); data['values']['source'] = 'web shop'
data['source_document'] = {'name': 'spec.eml', 'content_base64': base64.b64encode(EML.read_bytes()).decode()}
data['answer_provenance'] = [session]
with tempfile.TemporaryDirectory() as t:
    try:
        p = Pilot(Path(t)).create(data)
        print('F-03 REPRODUCED: accepted, rechecked =', p['answer_provenance']['sessions'][0]['quotations_rechecked'])
    except FrameworkError as e:
        print('F-03 REFUTED:', e.code, e)
