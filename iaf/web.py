"""Loopback-only browser application; preview is synthetic-only and explicitly opt-in."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hmac
import json
from pathlib import Path
import secrets
import sys
from urllib.parse import urlsplit
from .model import FrameworkError, loads, fail, read_json
from .pilot import Pilot, demo_input, extract_document


def server(root, port=0, demonstration=False, preview=False, host='127.0.0.1', language='en', allow_llm_calls=False,
           llm_send=None, allow_downloads=False, link_send=None, embedding_index=None, embedder=None, embed_send=None):
    """``allow_llm_calls`` (v1.30, ``iaf app --allow-llm-calls``) enables the server-side model call of the review
    workbench; off by default. ``llm_send`` replaces the HTTPS transport (tests only). ``allow_downloads`` (v1.31,
    ``iaf app --allow-downloads``) enables "Import from a link" (each download still needs its own consent);
    ``link_send`` replaces its HTTPS transport (tests only). ``embedding_index``
    (ADR-037, ``iaf app --embedding-index``) offers "Search by meaning" for missing controls; ``embedder``
    names a plugin embedder; ``embed_send`` replaces the embedding transport (tests only)."""
    if language not in ('en', 'fr'):
        fail('LANGUAGE_INVALID', 'Language must be en or fr')
    if allow_downloads and (preview or demonstration):
        fail('PREVIEW_DEMO_ONLY', 'Downloads cannot be enabled on a synthetic-only server')
    semantic = None
    if embedding_index is not None:
        if preview:
            fail('PREVIEW_DEMO_ONLY', 'An embedding index cannot be enabled on a network preview')
        from .embeddings import load as load_vectors
        load_vectors(embedding_index)   # fail at start-up, not at the first search
        semantic = {'index': str(embedding_index), 'embedder': embedder, 'send': embed_send}
    if allow_llm_calls and preview:
        fail('PREVIEW_DEMO_ONLY', 'Model calls cannot be enabled on a network preview')
    if preview and not demonstration:
        fail('PREVIEW_DEMO_ONLY', 'Network preview requires a synthetic-only server')
    if host not in ('127.0.0.1', '0.0.0.0'):
        fail('HOST_INVALID', 'Bind address must be 127.0.0.1 or, for a synthetic preview, 0.0.0.0')
    if host == '0.0.0.0' and not (preview and demonstration):
        fail('PREVIEW_DEMO_ONLY', 'Network binding is restricted to synthetic previews')
    local_prefixes = sorted({str(Path(root).resolve()), str(Path.home())}, key=len, reverse=True)
    app = Pilot(root, demonstration=demonstration)
    from .review_workbench import ReviewWorkbench
    workbench = ReviewWorkbench(root, demonstration=demonstration)
    token = secrets.token_urlsafe(32)
    assets = Path(__file__).parent / 'ui'
    class Handler(BaseHTTPRequestHandler):
        server_version = 'IAF-local'

        def log_message(self, *args):
            pass

        def send(self, status, body, mime='application/json; charset=utf-8', download=None):
            if not isinstance(body, bytes):
                body = json.dumps(body, ensure_ascii=False, allow_nan=False).encode('utf-8')
                if host == '0.0.0.0':
                    # ADR-036: a network preview never shows the local root path (e.g. in sign commands).
                    for path in {str(root), str(Path(root).resolve())}:
                        body = body.replace(json.dumps(path, ensure_ascii=False)[1:-1].encode('utf-8'), b'<root>')
            self.send_response(status)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('X-Frame-Options', 'DENY')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            if download:
                self.send_header('Content-Disposition', 'attachment; filename="' + download + '"')
            self.end_headers()
            self.wfile.write(body)

        def guard(self, mutation=False):
            host = self.headers.get('Host', '')
            allowed = {f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}'}
            if not preview and host not in allowed:
                fail('HOST_REJECTED', 'Use the local application address')
            origin = self.headers.get('Origin')
            if origin and urlsplit(origin).netloc != host:
                fail('ORIGIN_REJECTED', 'Cross-origin requests are refused')
            if mutation or self.path.startswith('/api/') and self.path != '/api/bootstrap':
                provided = self.headers.get('X-IAF-Token', '')
                if not hmac.compare_digest(provided, token):
                    fail('SESSION_REJECTED', 'Reload the local application')

        def request_data(self):
            if self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
                fail('CONTENT_TYPE', 'Use application/json')
            try:
                length = int(self.headers.get('Content-Length', '0'))
            except ValueError:
                fail('BODY_LIMIT', 'Invalid content length')
            # v1.31: a design dossier may carry a source document of 8 MiB (base64 in the JSON), as a review source.
            route = urlsplit(self.path).path
            limit = 16 * 1024 * 1024 if route.startswith(('/api/review/', '/api/projects')) or route == '/api/document' else 2 * 1024 * 1024
            if allow_llm_calls and urlsplit(self.path).path == '/api/review/assist/call':
                from .assist_call import MAX_BODY
                limit = MAX_BODY   # the prepared request plus its pinned images (base64)
            if length < 1 or length > limit:
                fail('BODY_LIMIT', 'Request exceeds the bounded JSON upload limit')
            return loads(self.rfile.read(length).decode('utf-8'))

        def route(self, mutation=False):
            self.guard(mutation)
            path = urlsplit(self.path).path
            if not mutation:
                if path in ('/', '/i18n.js', '/app.js', '/home.js', '/app.css', '/review', '/review.js', '/review-forms.js', '/review-forms-org.js', '/review-forms-design.js', '/review-forms-risk.js', '/review.css', '/dossier-store.js', '/studio-patterns.js', '/source-links.js', '/prefill.js', '/interfaces.js'):
                    name = 'index.html' if path == '/' else 'review.html' if path == '/review' else path[1:]
                    mime = {'index.html': 'text/html; charset=utf-8', 'review.html': 'text/html; charset=utf-8',
                            'app.js': 'text/javascript; charset=utf-8', 'app.css': 'text/css; charset=utf-8',
                            'review.js': 'text/javascript; charset=utf-8', 'review-forms.js': 'text/javascript; charset=utf-8', 'review-forms-org.js': 'text/javascript; charset=utf-8', 'review-forms-design.js': 'text/javascript; charset=utf-8', 'review-forms-risk.js': 'text/javascript; charset=utf-8', 'dossier-store.js': 'text/javascript; charset=utf-8', 'studio-patterns.js': 'text/javascript; charset=utf-8', 'home.js': 'text/javascript; charset=utf-8', 'i18n.js': 'text/javascript; charset=utf-8', 'source-links.js': 'text/javascript; charset=utf-8', 'prefill.js': 'text/javascript; charset=utf-8', 'interfaces.js': 'text/javascript; charset=utf-8', 'review.css': 'text/css; charset=utf-8'}[name]
                    body = (assets / name).read_bytes()
                    if name.endswith('.html'):
                        # v1.24: default UI language of this server; each browser may still switch.
                        body = body.replace(b'<html lang="en">', ('<html lang="en" data-iaf-default-lang="' + language + '">').encode())
                    return self.send(200, body, mime)
                if path == '/api/bootstrap':
                    from . import __version__
                    return self.send(200, {'token': token, 'version': __version__, 'demonstration': demonstration,
                                           'assurance': 'trusted-local-os-not-enterprise-sso'})
                if path == '/api/patterns':
                    from .patterns import load
                    return self.send(200, load())
                if path == '/api/composition-example':
                    directory=Path(__file__).parent/'fixtures/composition'
                    return self.send(200,{'design':read_json(directory/'design.json'),
                        'witness':read_json(directory/'input.json'),'expected_output':read_json(directory/'expected.json')})
                if path == '/api/example':
                    return self.send(200, demo_input())
                if path == '/api/studio-patterns':
                    # ADR-035: guided questions and reference controls of the Studio patterns.
                    from .studio_patterns import view
                    return self.send(200, view())
                if path == '/api/brief-catalog':
                    # v1.27 (T-E03): declarative starter briefs; they structure a need, they design nothing.
                    from .starter_briefs import load as load_starters
                    return self.send(200, load_starters())
                if path == '/api/review/example':
                    from .review_workbench import example
                    return self.send(200, example())
                if path == '/api/review/styles':
                    from .styles import STYLE_IDS
                    from .knowledge import load_index
                    index = load_index()
                    return self.send(200, {'styles': [{'id': s, 'reference_controls': len(index.controls_for_style(s))} for s in STYLE_IDS],
                                           'knowledge': index.manifest()})
                if path == '/api/review/assist/call-options':
                    from .assist_call import options
                    return self.send(200, options(allow_llm_calls))
                if path == '/api/links':
                    # v1.31: whether "Import from a link" is enabled, and the Confluence site configured on the server.
                    from .source_links import confluence_site
                    from .documents import ACCEPT
                    site = confluence_site() if allow_downloads else None
                    return self.send(200, {'enabled': bool(allow_downloads), 'accept': ACCEPT,
                                           'confluence': {'host': site['host'], 'token_configured': site['token_configured']}
                                           if site else None})
                if path == '/api/review/assist/semantic':
                    from .review_workbench import semantic_options
                    return self.send(200, semantic_options(semantic))
                if path == '/api/review/assist/visuals':
                    from .review_workbench import assist_visual_capabilities
                    return self.send(200, assist_visual_capabilities())
                if path == '/api/review/cases':
                    return self.send(200, workbench.list())
                if path == '/api/dossiers':
                    from . import dossiers
                    return self.send(200, dossiers.index(app, workbench))
                if path == '/api/dossiers/archived':
                    from . import dossiers
                    return self.send(200, dossiers.archived(app, workbench))
                segments = path.split('/')
                if len(segments) == 6 and segments[1:4] == ['api', 'review', 'cases'] and segments[5] == 'design-seed':
                    from . import dossiers
                    return self.send(200, dossiers.design_seed(workbench, segments[4]))
                if len(segments) == 5 and segments[1:4] == ['api', 'review', 'cases']:
                    return self.send(200, workbench.get(segments[4], tolerate_broken_chain=True))
                if len(segments) == 6 and segments[1:4] == ['api', 'review', 'cases'] and segments[5] == 'export':
                    include_source = urlsplit(self.path).query == 'include_source=1'
                    return self.send(200, workbench.export(segments[4], include_source=include_source),
                                     'application/zip', 'IAF-review-' + segments[4] + '.zip')
                if path == '/api/projects':
                    return self.send(200, {'projects': app.list()})
                if path == '/api/projects/archived':
                    return self.send(200, app.archived())
                if path == '/api/review/archived':
                    return self.send(200, workbench.archived())
                parts = path.split('/')
                if len(parts) == 4 and parts[1:3] == ['api', 'projects']:
                    return self.send(200, app.get(parts[3], tolerate_broken_chain=True))
                if len(parts) == 5 and parts[1:3] == ['api', 'projects'] and parts[4] == 'review-seed':
                    from . import dossiers
                    return self.send(200, dossiers.review_seed(app, parts[3]))
                if len(parts) == 5 and parts[1:3] == ['api', 'projects'] and parts[4] == 'export':
                    return self.send(200, app.export(parts[3]), 'application/zip', 'dossier-iaf.zip')
                fail('NOT_FOUND', 'Unknown application resource')
            data = self.request_data()
            if path == '/api/review/import':
                from .review_workbench import import_bundle
                return self.send(200, import_bundle(data, demonstration=demonstration))
            if path == '/api/review/preview':
                from .review_workbench import preview
                return self.send(200, preview(data, demonstration=demonstration))
            if path == '/api/review/interfaces':
                from .review_workbench import interfaces
                return self.send(200, interfaces(data, demonstration=demonstration))
            if path == '/api/review/preanalysis':
                from .review_workbench import preanalysis
                return self.send(200, preanalysis(data, demonstration=demonstration))
            if path == '/api/review/assist/prepare':
                from .review_workbench import assist_prepare
                return self.send(200, assist_prepare(data, demonstration=demonstration, semantic=semantic, root=root))
            if path == '/api/review/assist/call':
                # v1.30: opt-in server-side model call (iaf app --allow-llm-calls), same guards as llm-assist-call.
                if not allow_llm_calls:
                    fail('LLM_CALLS_DISABLED', 'Model calls from the Studio are disabled; start the application with --allow-llm-calls')
                from .assist_call import call as assist_call
                return self.send(200, assist_call(data, root=root, demonstration=demonstration, send=llm_send))
            if path == '/api/review/assist/import':
                from .review_workbench import assist_import
                return self.send(200, assist_import(data))
            if path == '/api/review/skeleton':
                from .review_workbench import decision_skeleton_inputs
                return self.send(200, decision_skeleton_inputs(data))
            if path == '/api/review/validate':
                from .review_workbench import validate_inputs
                return self.send(200, validate_inputs(data, demonstration=demonstration))
            if path == '/api/review/repin':
                from .review_workbench import repin_inputs
                return self.send(200, repin_inputs(data))
            if path == '/api/review/cases':
                return self.send(201, workbench.create(data))
            segments = path.split('/')
            if len(segments) == 6 and segments[1:4] == ['api', 'review', 'cases'] and segments[5] == 'archive':
                if data != {'confirmed': True}:
                    fail('REQUEST_INVALID', 'Explicit confirmation required')
                return self.send(200, workbench.archive(segments[4]))
            if len(segments) == 6 and segments[1:4] == ['api', 'review', 'cases'] and segments[5] == 'decision':
                # ADR-033 step 3: review decision or minutes, declared and not authenticated.
                return self.send(200, workbench.decide(segments[4], data))
            if len(segments) == 6 and segments[1:4] == ['api', 'review', 'archived'] and segments[5] == 'restore':
                if data != {'confirmed': True}:
                    fail('REQUEST_INVALID', 'Explicit confirmation required')
                return self.send(200, workbench.restore(segments[4]))
            if path in ('/api/links/plan', '/api/links/fetch'):
                if not allow_downloads:
                    fail('LINKS_DISABLED', 'Downloads are disabled; start the application with --allow-downloads')
                from .source_links import fetch, plan
                if path == '/api/links/plan':
                    return self.send(200, plan(data))
                return self.send(200, fetch(data, root=root, send=link_send))
            if path == '/api/document':
                from .model import obj, STR, validate
                validate(data, obj({'name': STR, 'content_base64': STR, 'download_id': STR}, ['name', 'content_base64']))
                data = {'name': data['name'], 'content_base64': data['content_base64']}
                return self.send(200, extract_document(data))
            if path == '/api/pattern-candidates':
                # ADR-035: a proposal from the declared answers; nothing is chosen or saved.
                if not isinstance(data, dict) or set(data) - {'objective', 'values'} or not isinstance(data.get('values'), dict) \
                        or not isinstance(data.get('objective', ''), str) or len(data.get('objective', '')) > 20000:
                    fail('REQUEST_INVALID', 'Values and an optional objective required')
                from .studio_patterns import candidates
                return self.send(200, candidates(data['values'], data.get('objective', '')))
            if path == '/api/projects':
                return self.send(201, app.create(data))
            if path == '/api/projects/from-review':
                # v1.23: redesign from a review; the origin pin is checked against the saved review.
                if not isinstance(data, dict) or set(data) != {'input', 'origin'}:
                    fail('REQUEST_INVALID', 'Input and origin required')
                from . import dossiers
                return self.send(201, app.create(data['input'], origin=dossiers.verify_review_origin(workbench, data['origin'])))
            parts = path.split('/')
            if len(parts) == 6 and parts[1:4] == ['api', 'projects', 'archived'] and parts[5] == 'restore':
                if data != {'confirmed': True}:
                    fail('REQUEST_INVALID', 'Explicit confirmation required')
                return self.send(200, app.restore(parts[4]))
            if len(parts) == 5 and parts[1:3] == ['api', 'projects']:
                identifier, action = parts[3:]
                if action == 'revisions':
                    if not isinstance(data, dict) or set(data) != {'input', 'expected_revision'}:
                        fail('REQUEST_INVALID', 'Input and expected revision required')
                    return self.send(200, app.update(identifier, data['input'], data['expected_revision']))
                if action == 'decision':
                    return self.send(200, app.decide(identifier, data))
                if action == 'archive':
                    if not isinstance(data, dict) or set(data) != {'expected_revision', 'confirmed'} or data['confirmed'] is not True:
                        fail('REQUEST_INVALID', 'Expected revision and explicit confirmation required')
                    return self.send(200, app.archive(identifier, data['expected_revision']))
                if action == 'restore' and identifier != 'archived':
                    fail('NOT_FOUND', 'Unknown application action')
                if action == 'rerun':
                    if not isinstance(data, dict) or set(data) != {'expected_revision', 'confirmed'} or data['confirmed'] is not True:
                        fail('REQUEST_INVALID', 'Expected revision and explicit confirmation required')
                    return self.send(200, app.rerun(identifier, data['expected_revision']))
                if action == 'trace':
                    current = app.get(identifier)
                    if 'proposal' not in current:
                        fail('PROJECT_DRAFT', 'No design behavior available')
                    from .behavior import simulate
                    from .model import digest
                    if isinstance(data, dict) and set(data) == {'events'}:
                        data = {'schema': 'behavior-trace/0.1', 'behavior_sha256': digest(current['proposal']['behavior']), 'events': data['events']}
                    return self.send(200, simulate(current['proposal']['behavior'], data))
            fail('NOT_FOUND', 'Unknown application action')

        def handle_request(self, mutation=False):
            from .i18n import language as report_language
            asked = self.headers.get('X-IAF-Lang')
            try:
                with report_language(asked if asked in ('en', 'fr') else language):
                    self.route(mutation)
            except FrameworkError as exc:
                code = 404 if exc.code == 'NOT_FOUND' else 403 if exc.code.endswith('REJECTED') else 409 if exc.code in ('PROJECT_STALE', 'PROJECT_BUSY', 'WORKSPACE_BUSY', 'ARCHIVE_EXISTS', 'ORIGIN_STALE', 'REVIEW_BUSY', 'REVIEW_STALE', 'MIGRATION_REQUIRED') else 422
                message = str(exc)
                for prefix in local_prefixes:  # T-D02: no local path reaches the browser
                    message = message.replace(prefix, '<local>')
                self.send(code, {'error': {'code': exc.code, 'message': message}})
            except (OSError, UnicodeError, ValueError, RecursionError):
                self.send(400, {'error': {'code': 'REQUEST_ERROR', 'message': 'Unreadable input or local storage error; previous versions are preserved.'}})

        def do_GET(self):
            self.handle_request()

        def do_POST(self):
            self.handle_request(True)

    # T-D08: a preview stays on the loopback interface unless 0.0.0.0 is requested explicitly.
    http = _LocalServer((host, port), Handler)
    return http


class _LocalServer(ThreadingHTTPServer):
    # socketserver's default listen backlog is 5. A browser (or the T-F06 concurrency tests) opens
    # more connections at once; when the accept loop lags (slow VM, busy CPU) the queue overflows,
    # and macOS answers the extra connections with a reset instead of letting them retry. 64 stays
    # below the usual somaxconn (128 on macOS, 4096 on Linux).
    request_queue_size = 64
    daemon_threads = True


def serve(root, port=0, demonstration=False, preview=False, open_browser=False, host='127.0.0.1', language='en',
          allow_llm_calls=False, allow_downloads=False, embedding_index=None, embedder=None):
    http = server(root, port, demonstration, preview, host, language, allow_llm_calls=allow_llm_calls,
                  allow_downloads=allow_downloads, embedding_index=embedding_index, embedder=embedder)
    url = 'http://127.0.0.1:' + str(http.server_port)
    status = {'url': url, 'mode': 'synthetic-only' if demonstration else 'trusted-local',
              'bind': host, 'note': 'Leave this terminal open; Ctrl+C stops the application.'}
    if allow_llm_calls:
        status['llm_calls'] = 'ENABLED_PER_CALL_CONSENT'
    if allow_downloads:
        status['downloads'] = 'ENABLED_PER_DOWNLOAD_CONSENT'
    if embedding_index is not None:
        status['search_by_meaning'] = 'ENABLED_PER_CALL_CONSENT'
    print(json.dumps(status), flush=True)
    if host == '0.0.0.0':
        print(json.dumps({'warning': 'NETWORK_EXPOSED', 'message': 'The synthetic preview listens on every network interface: '
                          'anyone who can reach this machine and obtains the session token can use it. Use only behind a trusted proxy.'}),
              file=sys.stderr, flush=True)
    if open_browser and not preview:
        import webbrowser
        webbrowser.open(url)
    try:
        http.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        http.server_close()
