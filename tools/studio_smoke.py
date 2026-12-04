"""Offline smoke of an installed wheel; only synthetic data and decisions."""
import http.client
import io
import json
from pathlib import Path
import sys
import threading
import zipfile

import iaf
from iaf.engine import fingerprint
from iaf.web import server
from iaf.model import canonical, loads
from iaf.store import Store
from iaf.service import replay

root = Path(sys.argv[1]).resolve()
root.mkdir(parents=True, exist_ok=False)
app_server = server(root / 'projects', demonstration=True)
thread = threading.Thread(target=app_server.serve_forever, daemon=True)
thread.start()
token = None


def request(method, path, data=None):
    connection = http.client.HTTPConnection('127.0.0.1', app_server.server_port, timeout=30)
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['X-IAF-Token'] = token
    try:
        connection.request(method, path, body=None if data is None else json.dumps(data), headers=headers)
        response = connection.getresponse(); body = response.read()
        assert response.status in (200, 201), (response.status, body)
        return loads(body.decode()) if response.getheader('Content-Type', '').startswith('application/json') else body
    finally:
        connection.close()


try:
    token = request('GET', '/api/bootstrap')['token']
    assert b'IAF Studio' in request('GET', '/')
    assert b'function render' in request('GET', '/app.js')
    assert b'body' in request('GET', '/app.css')
    data = request('GET', '/api/example')
    record = request('POST', '/api/projects', data)
    assert record['ready_for_review'] and record['mode'] == 'Partial'
    path = '/api/projects/' + record['id']
    resolutions = {f['rule_id']: 'SYNTHETIC INSTALLED-WHEEL TEST ONLY, no real approval.'
        for f in record['findings'] if f['mandatory'] and f['method'] == 'human'
        and f['status'] in ('NOT_EVALUATED', 'ADVISORY', 'FAIL')}
    record = request('POST', path+'/decision', {'run': record['run'], 'outcome': 'approve',
        'rationale': 'SYNTHETIC INSTALLED-WHEEL TEST ONLY, no real approval.', 'resolutions': resolutions, 'confirmed': True})
    assert record['decisions'][0]['content']['assurance'] == 'demonstration'
    assert not record['decisions'][0]['approval_applies']
    data['objective'] += ' Nouvelle version synthétique du paquet installé.'
    record = request('POST', path+'/revisions', {'input': data, 'expected_revision': 1})
    assert record['revision'] == 2 and not record['decisions']
    trace = request('POST', path+'/trace', {'events': ['valid', 'persisted', 'response_lost', 'inconclusive']})
    assert trace['state'] == 'HOLD' and trace['platform_execution'] == 'NOT_RUN'
    archive = request('GET', path+'/export')
    (root / 'dossier-export.zip').write_bytes(archive)
    with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
        bundle = loads(zipped.read('dossier-bundle.json').decode())
        calm = loads(zipped.read('architecture.calm.json').decode())
        assert calm['metadata']['iaf']['human_approval'] == 'NOT_TRANSFERRED'
        assert calm['$schema'] == 'https://calm.finos.org/release/1.2/meta/calm.json'
    restored = Store.initialize(root / 'restored', demonstration=True)
    restored.import_bundle(bundle)
    for ref in restored.all_refs('Run'):
        assert replay(restored, ref)['identical']
    report = {'version': iaf.__version__, 'module_path': str(Path(iaf.__file__).resolve()),
        'engine': fingerprint(), 'status': 'PASS', 'static_assets': 'PASS', 'calm_export': 'PASS', 'create_review_revise_export': 'PASS',
        'all_runs_replayed': len(restored.all_refs('Run')), 'decision_assurance': 'demonstration',
        'trace': trace, 'platform_execution': 'NOT_RUN'}
    (root / 'smoke-result.json').write_bytes(canonical(report)+b'\n')
    print(json.dumps(report))
finally:
    app_server.shutdown(); app_server.server_close(); thread.join()
