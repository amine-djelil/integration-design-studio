"""v1.27 (T-E01 part 2): guided forms for risk scenarios, criterion dependencies and technical constraints.

The browser behaviour is covered by tests/ui/ui_risk_form_e2e.mjs (jsdom); here: the asset is shipped,
served and referenced, follows the no-injection rule, and the documents it builds (same shapes as the
form's blank files and rows) validate once repinned. Synthetic data only."""
import copy
import http.client
import json
import re
import tempfile
import threading
import unittest
from pathlib import Path

from iaf.review_workbench import example, repin_inputs, validate_inputs
from iaf.web import server

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / 'iaf/ui'
ZERO = '0' * 64


def form_documents(e):
    """The three documents as the form writes them for the demo case (blank file + one row each)."""
    stress = {'schema': 'architecture-stress-cases/0.1', 'id': 'stress-form', 'classification': 'synthetic',
              'decision_request_sha256': ZERO,
              'scenarios': [{'id': 'retry-storm', 'title': 'Partner retries', 'trigger': 'Network cut', 'owner': 'integration-owner',
                             'hypotheses': ['The partner retries without a stable key'], 'affected_criterion_ids': ['idempotency'],
                             'effects': [{'option_id': o['id'], 'criterion_id': 'idempotency', 'assessment': 'uncertain',
                                          'rationale': 'Hypothesis to substantiate'} for o in e['decision']['options']['alternatives']]}]}
    dependencies = {'schema': 'criterion-dependencies/0.1', 'id': 'dependencies-form', 'decision_request_sha256': ZERO,
                    'classification': 'synthetic',
                    'edges': [{'prerequisite_id': 'idempotency', 'dependent_id': 'service', 'reason': 'Dedup affects the contract',
                               'owner': 'erp-owner'}]}
    scope = {'system': 'synthetic-erp', 'flow': 'partner-orders', 'environment': 'synthetic'}
    warrants = {'schema': 'architecture-technical-warrants/0.1', 'id': 'technical-warrants-form', 'classification': 'synthetic',
                'decision_sha256': ZERO, 'source_assessment_result_sha256': ZERO,
                'assurance': 'HUMAN_ENCODED_REQUIREMENTS_AND_DESIGN_FACTS',
                'checks': [{'id': 'check-1', 'option_id': 'sync', 'criterion_id': 'idempotency', 'requirement_id': 'order-identity',
                            'attribute': 'duplicate_window_seconds', 'unit': 'seconds', 'operator': 'at_least', 'expected': 3600,
                            'expected_scope': scope,
                            'observed': {'state': 'DECLARED', 'value': 600, 'scope': dict(scope), 'claim_ids': ['duplicate-a'],
                                         'explanation': 'Declared by the reviewer'},
                            'owner': 'erp-owner', 'rationale': 'Retries can arrive one hour later'}]}
    return {'stress': stress, 'dependencies': dependencies, 'technical_warrants': warrants}


class RiskFormAssetTests(unittest.TestCase):
    def test_script_is_shipped_referenced_and_safe(self):
        page = (UI / 'review.html').read_text(encoding='utf-8')
        self.assertLess(page.index('/review-forms.js'), page.index('/review-forms-risk.js'))
        for name in ('stress', 'dependencies', 'technical_warrants'):
            self.assertIn('id="' + name + '-form"', page)
            # the form container sits in the same details block as its JSON editor
            block = page[page.index('id="risk-forms-panel"'):]
            block = block[:block.index('</details>')]
            self.assertIn('id="' + name + '"', block)
        script = (UI / 'review-forms-risk.js').read_text(encoding='utf-8')
        self.assertNotIn('innerHTML', script)
        self.assertNotIn('fetch(', script)
        self.assertNotIn('http', re.sub(r'Object\.assign\(IAF_FR, \{.*?\n\}\);', '', script, flags=re.S))
        block = re.search(r'Object\.assign\(IAF_FR, (\{.*?\n\})\);', script, re.S)
        self.assertTrue(json.loads(block.group(1)))

    def test_script_is_served_as_javascript(self):
        with tempfile.TemporaryDirectory() as tmp:
            http_server = server(tmp, demonstration=True)
            thread = threading.Thread(target=http_server.serve_forever, daemon=True)
            thread.start()
            try:
                conn = http.client.HTTPConnection('127.0.0.1', http_server.server_port, timeout=10)
                conn.request('GET', '/review-forms-risk.js', headers={'Host': '127.0.0.1:' + str(http_server.server_port)})
                response = conn.getresponse()
                body = response.read().decode('utf-8')
                conn.close()
            finally:
                http_server.shutdown(); http_server.server_close(); thread.join()
        self.assertEqual(response.status, 200)
        self.assertTrue(response.getheader('Content-Type').startswith('text/javascript'))
        self.assertIn('function renderRiskForm', body)


class RiskFormDocumentsTests(unittest.TestCase):
    def test_form_shaped_documents_validate_after_repin(self):
        e = example()
        data = {k: copy.deepcopy(e[k]) for k in ('source', 'assessment', 'decision')}
        data.update(form_documents(e))
        before = validate_inputs(dict(data), demonstration=True)['fields']
        self.assertEqual(before['stress']['code'], 'STRESS_STALE_DECISION')
        pinned = repin_inputs(copy.deepcopy(data))['inputs']
        data.update({k: pinned[k] for k in ('stress', 'dependencies', 'technical_warrants')})
        after = validate_inputs(data, demonstration=True)['fields']
        for name in ('stress', 'dependencies', 'technical_warrants'):
            self.assertEqual(after[name]['status'], 'VALID', (name, after[name]))


if __name__ == '__main__':
    unittest.main()
