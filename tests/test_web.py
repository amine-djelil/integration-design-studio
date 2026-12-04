"""HTTP protocol/security tests; synthetic data only, ephemeral loopback server."""
import http.client
import io
import json
import tempfile
import threading
import unittest
import zipfile
from iaf.model import FrameworkError
from iaf.web import server
from iaf.pilot import demo_input


class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.http = server(cls.temp.name, demonstration=True)
        cls.thread = threading.Thread(target=cls.http.serve_forever, daemon=True)
        cls.thread.start()
        cls.token = cls.request('GET', '/api/bootstrap', auth=False)[2]['token']

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown(); cls.http.server_close(); cls.thread.join(); cls.temp.cleanup()

    @classmethod
    def request(cls, method, path, data=None, auth=True, headers=None, raw=None):
        h = {'Host': '127.0.0.1:'+str(cls.http.server_port)}
        if auth:
            h['X-IAF-Token'] = cls.token
        if data is not None:
            h['Content-Type'] = 'application/json'; raw = json.dumps(data)
        h.update(headers or {})
        conn = http.client.HTTPConnection('127.0.0.1', cls.http.server_port, timeout=15)
        try:
            conn.request(method, path, body=raw, headers=h)
            response = conn.getresponse()
            body = response.read()
            content = json.loads(body) if response.getheader('Content-Type', '').startswith('application/json') else body
            return response.status, dict(response.getheaders()), content
        finally:
            conn.close()

    def test_composition_api_is_guarded_and_invalid_example_is_rejected(self):
        self.assertEqual(self.request('GET','/api/composition-example',auth=False)[0],403)
        status,_,extension=self.request('GET','/api/composition-example')
        self.assertEqual(status,200)
        data=demo_input();data['composition']=extension
        status,_,record=self.request('POST','/api/projects',data)
        self.assertEqual(status,201);self.assertTrue(record['composition']['oracle_match'])
        status,_,body=self.request('GET','/api/projects/'+record['id']+'/export')
        self.assertEqual(status,200)
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            self.assertIn('composition/result.json',archive.namelist())
        data['composition']['design']['steps'][0]['version']='invalid'
        self.assertEqual(self.request('POST','/api/projects',data)[0],422)

    def test_default_language_is_english_and_configurable(self):
        status, _, body = self.request('GET', '/')
        self.assertIn(b'data-iaf-default-lang="en"', body)
        self.assertEqual(self.request('GET', '/i18n.js')[0], 200)
        french = server(tempfile.mkdtemp(), demonstration=True, language='fr')
        try:
            thread = threading.Thread(target=french.serve_forever, daemon=True); thread.start()
            conn = http.client.HTTPConnection('127.0.0.1', french.server_port, timeout=10)
            conn.request('GET', '/review', headers={'Host': '127.0.0.1:' + str(french.server_port)})
            self.assertIn(b'data-iaf-default-lang="fr"', conn.getresponse().read())
            conn.close()
        finally:
            french.shutdown(); french.server_close()
        with self.assertRaises(Exception):
            server(tempfile.mkdtemp(), language='de')

    def test_dossier_index_and_bridge_routes(self):
        self.assertEqual(self.request('GET', '/home.js')[0], 200)
        self.assertEqual(self.request('GET', '/api/dossiers', auth=False)[0], 403)
        status, _, record = self.request('POST', '/api/projects', demo_input())
        self.assertEqual(status, 201)
        status, _, index = self.request('GET', '/api/dossiers')
        self.assertEqual(status, 200)
        self.assertIn(record['id'], [d['id'] for d in index['dossiers'] if d['kind'] == 'design'])
        status, _, seed = self.request('GET', '/api/projects/' + record['id'] + '/review-seed')
        self.assertEqual(status, 200)
        self.assertEqual(seed['origin']['project_id'], record['id'])
        self.assertEqual(self.request('GET', '/api/dossiers/archived')[0], 200)
        self.assertEqual(self.request('GET', '/api/review/cases/r-000000000000000000000000/design-seed')[0], 404)
        self.assertEqual(self.request('POST', '/api/projects/from-review', {'input': demo_input()})[0], 422)
        forged = {'schema': 'iaf-dossier-origin/0.1', 'kind': 'review', 'case_id': 'r-000000000000000000000000', 'decision_sha256': '0' * 64}
        self.assertEqual(self.request('POST', '/api/projects/from-review', {'input': demo_input(), 'origin': forged})[0], 404)

    def test_review_forms_asset_and_validation_endpoint(self):
        status, headers, body = self.request('GET', '/review-forms.js')
        self.assertEqual(status, 200)
        self.assertTrue(headers['Content-Type'].startswith('text/javascript'))
        from iaf.review_workbench import example
        e = example()
        self.assertEqual(self.request('POST', '/api/review/validate', {'assessment': e['assessment']}, auth=False)[0], 403)
        status, _, answer = self.request('POST', '/api/review/validate', {'assessment': e['assessment'], 'decision': e['decision']})
        self.assertEqual(status, 200)
        self.assertEqual(answer['fields']['decision']['status'], 'VALID')
        self.assertFalse(answer['saved'])

    def test_security_boundary(self):
        self.assertEqual(self.request('GET', '/api/projects', auth=False)[0], 403)
        self.assertEqual(self.request('GET', '/api/bootstrap', auth=False, headers={'Host': 'evil.example'})[0], 403)
        self.assertEqual(self.request('POST', '/api/projects', demo_input(), headers={'Origin': 'https://evil.example'})[0], 403)
        self.assertEqual(self.request('GET', '/')[0], 200)
        self.assertIn("script-src 'self'", self.request('GET', '/')[1]['Content-Security-Policy'])
        self.assertEqual(self.request('GET', '/../../pilot.py')[0], 404)
        self.assertEqual(self.request('GET', '/api/unknown')[0], 404)
        self.assertEqual(self.request('POST', '/api/projects', raw='{}')[0], 422)
        self.assertEqual(self.request('POST', '/api/pattern-candidates', raw='{}', headers={'Content-Type':'application/json', 'Content-Length':'3000000'})[0], 422)
        # v1.31: a design dossier may carry an 8 MiB source document; its routes take up to 16 MiB, not more.
        self.assertEqual(self.request('POST', '/api/projects', raw='{}', headers={'Content-Type':'application/json', 'Content-Length':str(16 * 1024 * 1024 + 1)})[0], 422)
        for raw in ('{"x":1,"x":2}', '{"x":NaN}', '[]', 'null'):
            self.assertEqual(self.request('POST', '/api/projects', raw=raw, headers={'Content-Type':'application/json'})[0], 422)

    def test_full_http_workflow_and_trace(self):
        status, _, record = self.request('POST', '/api/projects', demo_input())
        self.assertEqual(status, 201)
        path = '/api/projects/'+record['id']
        self.assertTrue(record['ready_for_review'])
        self.assertEqual(self.request('GET', path)[2]['run'], record['run'])
        status, _, trace = self.request('POST', path+'/trace', {'events':['valid','persisted','business_success']})
        self.assertEqual(status, 200)
        self.assertEqual(trace['state'], 'COMPLETED')
        request = {'run':record['run'], 'outcome':'defer', 'rationale':'SYNTHETIC HTTP TEST ONLY', 'resolutions':{}, 'confirmed':True}
        self.assertEqual(self.request('POST', path+'/decision', request)[0], 200)
        status, headers, body = self.request('GET', path+'/export')
        self.assertEqual(status, 200)
        self.assertIn('attachment', headers['Content-Disposition'])
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            self.assertIn('dossier-bundle.json', archive.namelist())
        data = demo_input(); data['objective'] += ' HTTP revision.'
        self.assertEqual(self.request('POST', path+'/revisions', {'input':data,'expected_revision':1})[2]['revision'], 2)
        self.assertEqual(self.request('POST', path+'/decision', request)[0], 409)
        self.assertEqual(self.request('POST', path+'/revisions', {'input':data,'expected_revision':1})[0], 409)

    def test_sourced_patterns_endpoint_requires_session_and_preserves_metadata(self):
        self.assertEqual(self.request('GET', '/api/patterns', auth=False)[0],403)
        status, _, library=self.request('GET', '/api/patterns')
        self.assertEqual(status,200)
        self.assertEqual(len(library['patterns']),24)
        self.assertTrue(all(p['sources'] for p in library['patterns']))
        # ADR-035: only the four catalogue patterns with a studio block are Studio-selectable.
        self.assertEqual(sum(p['implementation']['studio_selectable'] for p in library['patterns']),4)
        self.assertTrue(all(p['implementation']['studio_selectable']==('studio' in p) for p in library['patterns']))

    def test_demo_not_real_exposure(self):
        data = demo_input(); data['classification'] = 'internal'
        self.assertEqual(self.request('POST', '/api/projects', data)[0], 422)
        with self.assertRaises(FrameworkError):
            server(self.temp.name, preview=True, demonstration=False)
