"""v1.31 "Import from a link" (iaf/source_links.py): opt-in, per-download consent, injected transport (no network)."""
import base64
import http.client
import json
import shutil
import tempfile
import threading
import unittest
from argparse import Namespace
from pathlib import Path

from iaf import source_links
from iaf.audit_log import read as read_audit
from iaf.model import FrameworkError
from iaf.pilot import Pilot, demo_input
from iaf.review_workbench import ReviewWorkbench, replay_review
from iaf.web import server

ROOT = Path(__file__).resolve().parents[1]
FX = ROOT / 'iaf/fixtures/documents'
XLSX = (FX / 'spec.xlsx').read_bytes()
MD = (FX / 'spec.md').read_bytes()
SITE = {'IAF_CONFLUENCE_URL': 'https://wiki.example.invalid', 'IAF_CONFLUENCE_TOKEN': 'server-token'}


def code(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except FrameworkError as exc:
        return exc.code
    raise AssertionError('no FrameworkError')


class Transport:
    """Answers like an HTTPS server and records what would have left the machine."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = []

    def __call__(self, url, headers, timeout):
        self.calls.append({'url': url, 'headers': dict(headers), 'timeout': timeout})
        return self.answers.pop(0)


def consent(host, classification='synthetic'):
    return {'host': host, 'classification': classification, 'confirmed': True}


class LinkTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)

    def fetch(self, data, answers, environ=None):
        send = Transport(answers)
        return source_links.fetch(data, root=self.root, send=send, environ=environ or {}), send

    def test_plan_makes_no_network_call_and_checks_the_url(self):
        self.assertEqual(source_links.plan({'url': 'https://docs.example.invalid/a/spec.xlsx', 'classification': 'internal'}, {}),
                         {'kind': 'url', 'url': 'https://docs.example.invalid/a/spec.xlsx', 'host': 'docs.example.invalid',
                          'classification': 'internal', 'credentials': 'NONE'})
        for url in ('http://docs.example.invalid/x.md', 'https://user:pw@docs.example.invalid/x.md', 'ftp://x/y', 'https://a b/c'):
            self.assertEqual(code(source_links.plan, {'url': url, 'classification': 'internal'}, {}), 'LINK_URL', url)
        self.assertEqual(code(source_links.plan, {'url': 'https://x.invalid/a', 'classification': 'secret'}, {}), 'LINK_INPUT')
        self.assertEqual(code(source_links.plan, {'url': 'https://x.invalid/a', 'confluence_page': '1', 'classification': 'internal'}, {}),
                         'LINK_INPUT')

    def test_generic_url_download_with_consent(self):
        url = 'https://docs.example.invalid/specs/catalogue.xlsx'
        answer, send = self.fetch({'url': url, 'classification': 'synthetic', 'consent': consent('docs.example.invalid')},
                                  [(200, {'content-type': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}, XLSX)])
        self.assertEqual(answer['source']['name'], 'catalogue.xlsx')
        self.assertEqual(base64.b64decode(answer['source']['content_base64']), XLSX)
        record = answer['download']
        self.assertEqual((record['url'], record['host'], record['detected_type'], record['credentials']),
                         (url, 'docs.example.invalid', 'xlsx', 'NONE'))
        self.assertTrue(record['fetched_at'])
        self.assertNotIn('Authorization', send.calls[0]['headers'])
        self.assertNotIn('Cookie', send.calls[0]['headers'])
        stored = json.loads((self.root / 'downloads' / record['download_id'] / 'DOWNLOAD-PROVENANCE.json').read_text(encoding='utf-8'))
        self.assertEqual(stored['sha256'], record['sha256'])
        events = [e for e in read_audit(self.root) if e['event'] == 'source.download']
        self.assertEqual(events[-1]['details']['outcome'], 'DOWNLOADED')
        self.assertEqual(events[-1]['details']['sha256'], record['sha256'])

    def test_consent_must_name_this_host_and_classification(self):
        data = {'url': 'https://docs.example.invalid/x.md', 'classification': 'internal'}
        for bad in (None, {'host': 'docs.example.invalid', 'classification': 'internal', 'confirmed': False},
                    consent('other.example.invalid', 'internal'), consent('docs.example.invalid', 'synthetic')):
            send = Transport([])
            self.assertEqual(code(source_links.fetch, {**data, 'consent': bad}, root=self.root, send=send, environ={}), 'LINK_CONSENT')
            self.assertEqual(send.calls, [])

    def test_redirects_same_host_only(self):
        data = {'url': 'https://docs.example.invalid/x.md', 'classification': 'synthetic', 'consent': consent('docs.example.invalid')}
        answer, send = self.fetch(data, [(302, {'location': '/v2/spec.md'}, b''), (200, {'content-type': 'text/markdown'}, MD)])
        self.assertEqual(answer['download']['redirects'], ['https://docs.example.invalid/v2/spec.md'])
        self.assertEqual(answer['download']['detected_type'], 'md')
        send = Transport([(301, {'location': 'https://elsewhere.example.invalid/spec.md'}, b'')])
        self.assertEqual(code(source_links.fetch, data, root=self.root, send=send, environ={}), 'LINK_REDIRECT')
        self.assertEqual(len(send.calls), 1)
        send = Transport([(302, {'location': 'http://docs.example.invalid/x.md'}, b'')])
        self.assertEqual(code(source_links.fetch, data, root=self.root, send=send, environ={}), 'LINK_REDIRECT')
        failed = [e for e in read_audit(self.root) if e['details'].get('outcome') == 'FAILED']
        self.assertEqual(failed[-1]['details']['code'], 'LINK_REDIRECT')

    def test_size_status_and_type_checks(self):
        data = {'url': 'https://docs.example.invalid/x.xlsx', 'classification': 'synthetic', 'consent': consent('docs.example.invalid')}
        for answer, expected in (((200, {}, b'x' * (source_links.MAX_DOWNLOAD_BYTES + 1)), 'LINK_LIMIT'),
                                 ((404, {}, b''), 'LINK_REMOTE'),
                                 ((200, {'content-type': 'text/html'}, XLSX), 'LINK_TYPE'),
                                 ((200, {'content-type': 'application/pdf'}, MD), 'LINK_TYPE'),
                                 ((200, {'content-type': 'text/html'}, b'plain words'), 'LINK_TYPE'),
                                 ((200, {}, b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' + b'\x00' * 64), 'LINK_TYPE')):
            self.assertEqual(code(source_links.fetch, data, root=self.root, send=Transport([answer]), environ={}), expected, expected)
        answer, _ = self.fetch(data, [(200, {'content-type': 'application/octet-stream'}, XLSX)])
        self.assertEqual(answer['download']['detected_type'], 'xlsx')

    def test_confluence_uses_the_server_token_on_the_configured_site_only(self):
        self.assertEqual(code(source_links.plan, {'confluence_page': '123', 'classification': 'internal'}, {}), 'LINK_CONFLUENCE')
        self.assertEqual(code(source_links.plan, {'confluence_page': '123', 'classification': 'internal'},
                              {'IAF_CONFLUENCE_URL': SITE['IAF_CONFLUENCE_URL']}), 'KNOWLEDGE_CREDENTIAL')
        self.assertEqual(code(source_links.plan, {'confluence_page': 'https://evil.example.invalid/pages/123/x', 'classification': 'internal'},
                              SITE), 'LINK_CONFLUENCE')
        page = {'id': '123', 'title': 'Order <integration>', 'version': {'number': 7},
                'body': {'storage': {'value': '<p>Orders flow from the web shop to the ERP over HTTPS.</p><table><tr><td>IF-01</td>'
                                              '<td>HTTPS</td></tr></table>'}}}
        data = {'confluence_page': 'https://wiki.example.invalid/spaces/X/pages/123/Orders', 'classification': 'synthetic',
                'consent': consent('wiki.example.invalid')}
        answer, send = self.fetch(data, [(200, {'content-type': 'application/json'}, json.dumps(page).encode())], SITE)
        self.assertEqual(send.calls[0]['url'], 'https://wiki.example.invalid/rest/api/content/123?expand=body.storage,version')
        self.assertEqual(send.calls[0]['headers']['Authorization'], 'Bearer server-token')
        record = answer['download']
        self.assertEqual((record['kind'], record['page_id'], record['page_version'], record['detected_type']),
                         ('confluence', '123', '7', 'html'))
        self.assertNotIn('server-token', json.dumps(record))
        self.assertEqual(answer['source']['name'], 'confluence-123.html')
        html = base64.b64decode(answer['source']['content_base64']).decode()
        self.assertIn('<title>Order &lt;integration&gt;</title>', html)

    def test_restricted_record_refused_inside_git(self):
        git_root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, git_root, True)
        (git_root / '.git').mkdir()
        data = {'url': 'https://docs.example.invalid/x.md', 'classification': 'restricted', 'consent': consent('docs.example.invalid', 'restricted')}
        send = Transport([])
        self.assertEqual(code(source_links.fetch, data, root=git_root, send=send, environ={}), 'LINK_RESTRICTED_GIT')
        self.assertEqual(send.calls, [])


class DossierProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        data = {'url': 'https://docs.example.invalid/spec.xlsx', 'classification': 'synthetic', 'consent': consent('docs.example.invalid')}
        self.answer = source_links.fetch(data, root=self.root, send=Transport([(200, {}, XLSX)]), environ={})

    def test_review_records_the_download_and_replays_identically(self):
        workbench = ReviewWorkbench(self.root)
        assessment = json.loads((FX / 'assessment-xlsx.json').read_text(encoding='utf-8'))
        meta = workbench.create({'source': self.answer['source'], 'assessment': assessment,
                                 'source_download': self.answer['download']['download_id']})
        self.assertEqual(meta['source_download']['url'], 'https://docs.example.invalid/spec.xlsx')
        self.assertEqual(meta['source_download']['sha256'], self.answer['download']['sha256'])
        folder = workbench._case(meta['id'])
        self.assertTrue((folder / 'inputs/source-download.json').is_file())
        self.assertEqual(replay_review(folder)['state'], 'IDENTICAL')
        created = [e for e in read_audit(self.root) if e['event'] == 'review.create'][-1]
        self.assertEqual(created['details']['source_download'], self.answer['download']['download_id'])

    def test_review_refuses_other_bytes_unknown_ids_and_other_classification(self):
        workbench = ReviewWorkbench(self.root)
        assessment = json.loads((FX / 'assessment-md.json').read_text(encoding='utf-8'))
        source = {'name': 'spec.md', 'content_base64': base64.b64encode(MD).decode()}
        with self.assertRaises(FrameworkError) as caught:
            workbench.create({'source': source, 'assessment': assessment, 'source_download': self.answer['download']['download_id']})
        self.assertEqual(caught.exception.code, 'LINK_RECORD')
        with self.assertRaises(FrameworkError) as caught:
            workbench.create({'source': source, 'assessment': assessment, 'source_download': 'dl-' + '0' * 24})
        self.assertEqual(caught.exception.code, 'LINK_RECORD')
        xlsx = json.loads((FX / 'assessment-xlsx.json').read_text(encoding='utf-8'))
        xlsx['classification'] = 'internal'
        with self.assertRaises(FrameworkError) as caught:
            workbench.create({'source': self.answer['source'], 'assessment': xlsx, 'source_download': self.answer['download']['download_id']})
        self.assertEqual(caught.exception.code, 'LINK_CLASSIFICATION')

    def test_design_dossier_records_the_download(self):
        pilot = Pilot(self.root)
        data = demo_input()
        data['source_document'] = {**self.answer['source'], 'download_id': self.answer['download']['download_id']}
        project = pilot.create(data)
        self.assertEqual(project['source_download']['sha256'], self.answer['download']['sha256'])
        data['source_document'] = {'name': 'spec.md', 'content_base64': base64.b64encode(MD).decode(),
                                   'download_id': self.answer['download']['download_id']}
        with self.assertRaises(FrameworkError) as caught:
            pilot.create(data)
        self.assertEqual(caught.exception.code, 'LINK_RECORD')


class CliTests(unittest.TestCase):
    def test_document_index_needs_explicit_consent_and_records_it(self):
        from iaf import cli_review
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        args = Namespace(source=None, source_url='https://docs.example.invalid/spec.xlsx', confluence_page=None, allow_download=False,
                         output=str(folder / 'index.json'), classification='synthetic')
        self.assertEqual(code(cli_review.handle_document_index, args), 'LINK_CONSENT')
        args.allow_download = True
        saved = source_links._transport
        source_links._transport = Transport([(200, {}, XLSX)])
        try:
            answer, status = cli_review.handle_document_index(args)
        finally:
            source_links._transport = saved
        index = json.loads((folder / 'index.json').read_text(encoding='utf-8'))
        self.assertEqual((status, index['type'], index['source_download']['channel']), (0, 'xlsx', 'CLI'))
        self.assertTrue((folder / 'downloads' / index['source_download']['download_id'] / 'DOWNLOAD-PROVENANCE.json').is_file())
        both = Namespace(source='x.md', source_url='https://x.invalid/a', confluence_page=None, allow_download=True,
                         output=str(folder / 'other.json'), classification='synthetic')
        self.assertEqual(code(cli_review.handle_document_index, both), 'SOURCE_INPUT')


class ApiTests(unittest.TestCase):
    def start(self, **kwargs):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, True)
        app = server(root, **kwargs)
        thread = threading.Thread(target=app.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(lambda: (app.shutdown(), app.server_close(), thread.join()))
        token = self.call(app, 'GET', '/api/bootstrap')[1]['token']
        return app, token

    def call(self, app, method, path, data=None, auth=None):
        headers = {'Host': '127.0.0.1:' + str(app.server_port)}
        if auth:
            headers['X-IAF-Token'] = auth
        body = None
        if data is not None:
            headers['Content-Type'] = 'application/json'
            body = json.dumps(data)
        conn = http.client.HTTPConnection('127.0.0.1', app.server_port, timeout=15)
        try:
            conn.request(method, path, body=body, headers=headers)
            response = conn.getresponse()
            raw = response.read()
            return response.status, (json.loads(raw) if response.getheader('Content-Type', '').startswith('application/json') else raw)
        finally:
            conn.close()

    def test_links_disabled_by_default(self):
        app, token = self.start()
        self.assertEqual(self.call(app, 'GET', '/api/links', auth=token)[1]['enabled'], False)
        status, body = self.call(app, 'POST', '/api/links/fetch', {'url': 'https://x.invalid/a.md'}, auth=token)
        self.assertEqual((status, body['error']['code']), (422, 'LINKS_DISABLED'))
        self.assertEqual(code(server, tempfile.mkdtemp(), demonstration=True, allow_downloads=True), 'PREVIEW_DEMO_ONLY')

    def test_links_enabled_with_injected_transport(self):
        send = Transport([(200, {'content-type': 'text/markdown'}, MD)])
        app, token = self.start(allow_downloads=True, link_send=send)
        state = self.call(app, 'GET', '/api/links', auth=token)[1]
        self.assertTrue(state['enabled'])
        self.assertIn('.xlsx', state['accept'])
        data = {'url': 'https://docs.example.invalid/spec.md', 'classification': 'synthetic'}
        planned = self.call(app, 'POST', '/api/links/plan', data, auth=token)[1]
        self.assertEqual(planned['host'], 'docs.example.invalid')
        self.assertEqual(send.calls, [])
        status, answer = self.call(app, 'POST', '/api/links/fetch', {**data, 'consent': consent('docs.example.invalid')}, auth=token)
        self.assertEqual(status, 200)
        self.assertEqual(answer['download']['detected_type'], 'md')
        status, extracted = self.call(app, 'POST', '/api/document', {**answer['source'], 'download_id': answer['download']['download_id']},
                                      auth=token)
        self.assertEqual(status, 200)
        self.assertEqual(extracted['assurance'], 'extracted-text-not-approved-facts')
        status, previewed = self.call(app, 'POST', '/api/review/preview', answer['source'], auth=token)
        self.assertEqual((status, previewed['unit_kind']), (200, 'section'))
        self.assertEqual(self.call(app, 'GET', '/source-links.js', auth=token)[0], 200)


if __name__ == '__main__':
    unittest.main()
