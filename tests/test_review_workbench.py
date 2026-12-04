"""Local Studio review cockpit, no confidential data or remote model use."""
import base64
from copy import deepcopy
import http.client
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
import zipfile

from iaf.model import FrameworkError
from iaf.review_workbench import ReviewWorkbench, example, preview, import_bundle
from iaf.web import server


class ReviewWorkbenchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workbench = ReviewWorkbench(self.temp.name, demonstration=True)
        self.demo = example()

    def code(self, expected, request):
        with self.assertRaises(FrameworkError) as caught:
            self.workbench.create(request)
        self.assertEqual(caught.exception.code, expected)

    def test_complete_synthetic_review_and_outputs_are_local(self):
        record = self.workbench.create(self.demo)
        self.assertEqual(record['status'], 'REVISION_REQUIRED')
        self.assertTrue(record['design_generated'])
        self.assertEqual(record['candidate'], 'sync')
        self.assertEqual(record['human_approval'], 'NOT_RECORDED')
        result = self.workbench.get(record['id'])
        self.assertIn('ORGANIZATION-GOVERNANCE.md', result['reports'])
        self.assertIn('HLD-DRAFT.md', result['reports'])
        self.assertIn('DETAILED-DESIGN-DRAFT.md', result['reports'])
        self.assertIn('ADR-DRAFT.md', result['reports'])
        self.assertTrue(self.workbench.list()['cases'])
        self.assertNotIn('source.pptx', [n for n in zipfile.ZipFile(io.BytesIO(self.workbench.export(record['id']))).namelist()])
        with zipfile.ZipFile(io.BytesIO(self.workbench.export(record['id']))) as z:
            self.assertNotIn('inputs/source.pptx', z.namelist())
            self.assertIn('reports/HLD-DRAFT.md', z.namelist())
            self.assertIn('inputs/organization-pack.json', z.namelist())
        with zipfile.ZipFile(io.BytesIO(self.workbench.export(record['id'], include_source=True))) as z:
            self.assertIn('inputs/source.pptx', z.namelist())
        self.assertTrue((Path(self.temp.name)/'dossiers'/record['id']/'inputs/source.pptx').is_file())

    def test_import_export_roundtrip_is_explicit_and_safe(self):
        record = self.workbench.create(self.demo)
        replay = self.workbench.export(record['id'], include_source=True)
        imported = import_bundle({'content_base64': base64.b64encode(replay).decode('ascii')})
        self.assertEqual(imported['assessment'], self.demo['assessment'])
        self.assertEqual(imported['decision'], self.demo['decision'])
        second = self.workbench.create(imported)
        self.assertEqual(second['assessment_sha256'], record['assessment_sha256'])
        self.assertEqual(second['decision_sha256'], record['decision_sha256'])
        without_source = self.workbench.export(record['id'])
        with self.assertRaises(FrameworkError) as caught:
            import_bundle({'content_base64': base64.b64encode(without_source).decode('ascii')})
        self.assertEqual(caught.exception.code, 'REVIEW_BUNDLE')

    def test_import_refuses_archive_traversal(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w') as bundle:
            bundle.writestr('../evil.txt', 'secret')
        with self.assertRaises(FrameworkError) as caught:
            import_bundle({'content_base64': base64.b64encode(stream.getvalue()).decode('ascii')})
        self.assertEqual(caught.exception.code, 'REVIEW_BUNDLE')

    def test_evidence_only_and_empty_controls_are_not_certified(self):
        data = deepcopy(self.demo)
        for key in tuple(data):
            if key not in ('source', 'assessment'):
                data.pop(key)
        data['assessment']['claims'] = []
        data['assessment']['controls'] = []
        data['assessment']['reconciliations'] = []
        self.code('ASSESSMENT_EMPTY_CONTROLS', data)
        # A source-only review is allowed only with explicitly authored controls.
        data['assessment'] = deepcopy(self.demo['assessment'])
        item = self.workbench.create(data)
        self.assertEqual(item['status'], 'EVIDENCE_ONLY')
        self.assertEqual(item['review_completeness'], 'CURATED_CONTROLS_NOT_INDEPENDENTLY_APPROVED')
        self.assertNotIn('HLD-DRAFT.md', self.workbench.get(item['id'])['reports'])
        self.assertIn('EVIDENCE-REVIEW.md', self.workbench.get(item['id'])['reports'])

    def test_fails_closed_on_tampered_source_and_does_not_persist(self):
        data = deepcopy(self.demo)
        data['source']['content_base64'] = base64.b64encode(b'not-the-pptx').decode()
        self.code('REVIEW_DEMO_ONLY', data)
        self.assertFalse(self.workbench.list()['cases'])

    def test_no_stale_context_for_changed_decision(self):
        data = deepcopy(self.demo)
        data['decision']['title'] += ' changed'
        self.code('ORG_STALE', data)
        self.assertFalse(self.workbench.list()['cases'])

    def test_synthetic_preview_cannot_be_bypassed_by_relabeled_document(self):
        from iaf.review_workbench import _synthetic_only
        data=deepcopy(self.demo)
        data['source']['content_base64']=base64.b64encode(b'arbitrary data').decode()
        self.code('REVIEW_DEMO_ONLY',data)
        with self.assertRaises(FrameworkError) as ctx:
            preview(data['source'], demonstration=True)
        self.assertEqual(ctx.exception.code,'REVIEW_DEMO_ONLY')
        self.assertGreater(len(preview(self.demo['source'],demonstration=True)['slides']),0)

    def test_org_pack_requires_context(self):
        data = deepcopy(self.demo)
        del data['organization_context']
        self.code('REVIEW_PAIR', data)

    def test_classification_must_be_synthetic_in_demo(self):
        data = deepcopy(self.demo)
        data['assessment']['classification'] = 'restricted'
        self.code('REVIEW_DEMO_ONLY', data)

    def test_organization_source_paths_are_strict(self):
        for path in ('../../secrets.md', '/etc/passwd', 'other/place.md', 'sources/.hidden.md', 'sources/file.py', 'sources/nested/path.md'):
            with self.subTest(path=path):
                data = deepcopy(self.demo)
                data['organization_sources'] = {path:'secret'}
                self.code('REVIEW_SOURCES', data)

    def test_read_is_confined_to_exact_id(self):
        for name in ('../other', 'r-../bad', 'r-123', 'r-'+'f'*25):
            with self.subTest(name=name):
                with self.assertRaises(FrameworkError) as caught:
                    self.workbench.get(name)
                self.assertEqual(caught.exception.code,'NOT_FOUND')

    def test_preview_requires_valid_pptx_and_keeps_text_uninterpreted(self):
        result = preview(self.demo['source'])
        self.assertGreaterEqual(len(result['slides']), 2)
        self.assertEqual(result['source_sha256'], self.demo['assessment']['source_sha256'])
        self.assertEqual(result['interpretation'],'NOT_PERFORMED')
        with self.assertRaises(FrameworkError):
            preview({'name':'report.pdf','content_base64':self.demo['source']['content_base64']})

    def test_missing_snapshot_does_not_claim_policy_provenance(self):
        data=deepcopy(self.demo)
        data['organization_sources'] = {}
        self.code('ORG_SOURCE', data)


class ReviewWorkbenchHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.http=server(cls.temp.name, demonstration=True)
        cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True)
        cls.thread.start()
        cls.token=cls.request('GET','/api/bootstrap', auth=False)[2]['token']

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown();cls.http.server_close();cls.thread.join();cls.temp.cleanup()

    @classmethod
    def request(cls, method, path, data=None, auth=True):
        conn=http.client.HTTPConnection('127.0.0.1',cls.http.server_port,timeout=20)
        headers={'Host':'127.0.0.1:'+str(cls.http.server_port)}
        if auth:headers['X-IAF-Token']=cls.token
        body=None
        if data is not None:
            headers['Content-Type']='application/json'
            body=json.dumps(data).encode('utf-8')
        try:
            conn.request(method,path,body=body,headers=headers)
            res=conn.getresponse()
            content=res.read()
            if res.getheader('Content-Type','').startswith('application/json'):
                content=json.loads(content)
            return res.status,res.getheader('Content-Type'),content
        finally:
            conn.close()

    def test_workbench_assets_and_authentication(self):
        self.assertEqual(self.request('GET','/review',auth=False)[0],200)
        self.assertEqual(self.request('GET','/review.js',auth=False)[0],200)
        self.assertEqual(self.request('GET','/review.css',auth=False)[0],200)
        self.assertEqual(self.request('GET','/api/review/example',auth=False)[0],403)
        self.assertEqual(self.request('GET','/api/review/cases',auth=False)[0],403)
        self.assertEqual(self.request('POST','/api/review/cases',example(),auth=False)[0],403)

    def test_complete_http_review_flow(self):
        status,_,data=self.request('GET','/api/review/example')
        self.assertEqual(status,200)
        status,_,indexed=self.request('POST','/api/review/preview',data['source'])
        self.assertEqual(status,200)
        self.assertEqual(indexed['source_sha256'],data['assessment']['source_sha256'])
        status,_,meta=self.request('POST','/api/review/cases',data)
        self.assertEqual(status,201,meta)
        identifier=meta['id']
        status,_,report=self.request('GET','/api/review/cases/'+identifier)
        self.assertEqual(status,200)
        self.assertIn('HLD-DRAFT.md',report['reports'])
        status,mime,zip_blob=self.request('GET','/api/review/cases/'+identifier+'/export')
        self.assertEqual(status,200)
        self.assertEqual(mime,'application/zip')
        with zipfile.ZipFile(io.BytesIO(zip_blob)) as z:
            self.assertIn('reports/DECISION-REVIEW.md',z.namelist())
            self.assertNotIn('inputs/source.pptx',z.namelist())

    def test_http_import_requires_authentication_and_replay_source(self):
        status,_,meta=self.request('POST','/api/review/cases',example())
        self.assertEqual(status,201)
        _,_,zip_blob=self.request('GET','/api/review/cases/'+meta['id']+'/export?include_source=1')
        payload={'content_base64':base64.b64encode(zip_blob).decode('ascii')}
        self.assertEqual(self.request('POST','/api/review/import',payload,auth=False)[0],403)
        status,_,replay=self.request('POST','/api/review/import',payload)
        self.assertEqual(status,200)
        self.assertEqual(replay['assessment']['source_sha256'],meta['source_sha256'])

    def test_http_rejects_path_traversal(self):
        status,_,_=self.request('GET','/api/review/cases/r-../../passwd')
        self.assertEqual(status,404)
