"""ADR-037: optional embedding retrieval next to BM25 (index, staleness, RRF, consent, transport, plugins, CLI, Studio)."""
import http.client as httpclient
import http.server
import importlib
import json
import os
import struct
import sys
import tempfile
import textwrap
import threading
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from iaf import embeddings
from iaf.embeddings import (HashEmbedder, RRF_K, build, check_transfer, embed_texts, hybrid_search, load, make_embedder,
                            recall_at_k)
from iaf.knowledge import KnowledgeIndex, load_index, write_source
from iaf.llm_assist import prepare, validate_response
from iaf.model import FrameworkError, digest, read_json, validate
from iaf.registry import discover
from iaf.review_workbench import assist_prepare
from iaf.web import server

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cli import CliTestCase  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FX = ROOT / 'iaf/fixtures'
ASSESSMENT = FX / 'evidence/synthetic-assessment.json'
ENV = {'IAF_EMBED_ENDPOINT': 'https://embed.example.test/v1/embeddings', 'IAF_EMBED_API_KEY': 'secret-key'}


def source(entries, classification='synthetic', source_id='synthetic-notes'):
    return {'schema': 'knowledge-source/0.1', 'id': source_id, 'kind': 'organization', 'issuer': 'Synthetic team',
            'title': 'Synthetic notes', 'version': '1', 'checked_on': date.today().isoformat(),
            'classification': classification, 'reuse_limit': 'Synthetic test data.', 'entries': entries}


def entry(eid, title, summary):
    return {'id': eid, 'type': 'guide', 'title': title, 'summary': summary}


def code(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except FrameworkError as exc:
        return exc.code
    raise AssertionError('no error raised')


class TableEmbedder(embeddings.Embedder):
    """In-process embedder with chosen vectors, keyed by the first line of the text."""
    name = 'table'
    model = 'table/1'
    transfer = 'none'
    semantic = True

    def __init__(self, table, default=(0.0, 0.0, 1.0)):
        self.table, self.default, self.calls = table, default, []

    def embed(self, texts):
        self.calls.append(list(texts))
        return [list(self.table.get(t.split('\n')[0], self.default)) for t in texts]


class Transport:
    """OpenAI-compatible /embeddings answer, recorded; no network."""

    def __init__(self, dimension=3):
        self.calls, self.dimension = [], dimension

    def __call__(self, url, headers, payload, timeout):
        self.calls.append((url, headers, payload, timeout))
        data = []
        for i, text in enumerate(payload['input']):
            seed = sum(text.encode('utf-8')) % 97 + 1
            data.append({'index': i, 'object': 'embedding', 'embedding': [seed, (seed * 7) % 13 + 1, 1][:self.dimension]})
        return {'object': 'list', 'data': data, 'model': payload['model']}


class IndexTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)

    def test_test_embedder_is_deterministic_and_declared_not_semantic(self):
        e = HashEmbedder()
        self.assertEqual(e.embed(['Idempotent receiver']), e.embed(['Idempotent receiver']))
        self.assertEqual(len(e.embed(['x y'])[0]), 512)
        self.assertFalse(e.semantic)
        self.assertEqual(e.transfer, 'none')
        self.assertEqual(code(HashEmbedder, 'other-model'), 'EMBED_MODEL')

    def test_build_writes_float32_le_vectors_and_a_valid_manifest(self):
        kindex = load_index()
        summary = build(kindex, HashEmbedder(), self.tmp)
        manifest = read_json(self.tmp / 'EMBEDDINGS.json')
        validate(manifest, embeddings.INDEX)
        self.assertEqual(manifest['count'], len(kindex.entries))
        self.assertEqual(manifest['knowledge_sha256'], digest(kindex.manifest()))
        self.assertEqual(manifest['embedder'], {'name': 'test-hash', 'model': 'char-trigram-hash-512/1',
                                                'transfer': 'none', 'semantic': False})
        self.assertEqual(manifest['classification'], 'public')
        raw = (self.tmp / 'EMBEDDINGS.bin').read_bytes()
        self.assertEqual(len(raw), manifest['count'] * manifest['dimension'] * 4)
        vindex = load(self.tmp)
        first = vindex.vectors[vindex.keys[0]]
        self.assertAlmostEqual(struct.unpack('<f', raw[:4])[0], first[0], places=6)
        self.assertAlmostEqual(sum(x * x for x in first), 1.0, places=4)   # rows are L2-normalized
        self.assertEqual(summary['entries'], manifest['count'])
        self.assertEqual(vindex.status(kindex)['status'], 'FRESH')

    def test_tampered_or_truncated_vectors_are_refused(self):
        build(load_index(), HashEmbedder(), self.tmp)
        raw = bytearray((self.tmp / 'EMBEDDINGS.bin').read_bytes())
        raw[0] ^= 1
        (self.tmp / 'EMBEDDINGS.bin').write_bytes(bytes(raw))
        self.assertEqual(code(load, self.tmp), 'EMBED_INDEX_INVALID')
        (self.tmp / 'EMBEDDINGS.bin').write_bytes(bytes(raw[:-4]))
        self.assertEqual(code(load, self.tmp), 'EMBED_INDEX_INVALID')
        self.assertEqual(code(load, self.tmp / 'nowhere'), 'EMBED_INDEX_MISSING')

    def test_changed_new_and_removed_entries_are_reported_and_never_used(self):
        entries = [entry('a', 'Retry budget', 'How many retries a client may spend.'),
                   entry('b', 'Dead letters', 'Where undeliverable messages go.'),
                   entry('c', 'Timeouts', 'Bound every remote call.')]
        build(KnowledgeIndex([source(entries)]), HashEmbedder(), self.tmp)
        changed = [dict(entries[0], summary='Retries are counted per consumer group.'), entries[1],
                   entry('d', 'Backpressure', 'Slow producers when consumers lag.')]
        kindex = KnowledgeIndex([source(changed)])
        vindex = load(self.tmp)
        state = vindex.status(kindex)
        self.assertEqual((state['status'], state['stale'], state['missing'], state['orphan']),
                         ('STALE', ['synthetic-notes/a'], ['synthetic-notes/d'], ['synthetic-notes/c']))
        self.assertTrue(state['knowledge_changed'])
        hits, retrieval = hybrid_search(kindex, vindex, HashEmbedder(), 'retries consumer', 5, classification='synthetic')
        by_id = {h['entry_id']: h for h in hits}
        self.assertIsNone(by_id['a']['vector_rank'])          # stale vector not used ...
        self.assertEqual(by_id['a']['bm25_rank'], 1)          # ... the entry is still found by keywords
        self.assertEqual(retrieval['index_status']['status'], 'STALE')
        self.assertEqual(code(hybrid_search, kindex, vindex, HashEmbedder(), 'retries', 5, classification='synthetic',
                              require_fresh=True), 'EMBED_STALE')

    def test_query_must_use_the_index_embedder(self):
        build(load_index(), HashEmbedder(), self.tmp)
        other = TableEmbedder({})
        self.assertEqual(code(hybrid_search, load_index(), load(self.tmp), other, 'x', 3), 'EMBED_MISMATCH')


class FusionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        names = ['one', 'two', 'three', 'four', 'five']
        entries = [entry('exact', 'Kafka retry policy', 'Kafka consumers retry with backoff; retry topics are bounded.')]
        entries += [entry('r-' + n, 'Retry budget ' + n, 'Retry retry: how many retries a client may spend, ' + n + '.')
                    for n in names]
        self.kindex = KnowledgeIndex([source(entries)])
        table = {'Kafka retry policy': (-1.0, 0.0, 0.0), 'kafka retry': (1.0, 0.0, 0.0)}
        table.update({'Retry budget ' + n: (1.0, 0.1 * (i + 1), 0.0) for i, n in enumerate(names)})
        self.embedder = TableEmbedder(table)
        build(self.kindex, self.embedder, self.tmp)
        self.vindex = load(self.tmp)

    def test_fused_score_is_reciprocal_rank_fusion_with_k_60(self):
        hits, retrieval = hybrid_search(self.kindex, self.vindex, self.embedder, 'kafka retry', 6, classification='synthetic')
        self.assertEqual((retrieval['method'], retrieval['rrf_k'], RRF_K), ('hybrid-rrf', 60, 60))
        for hit in hits:
            expected = sum(1 / (60 + r) for r in (hit['bm25_rank'], hit['vector_rank']) if r is not None)
            self.assertAlmostEqual(hit['fused_score'], expected, places=6)
            self.assertEqual(hit['score'], hit['fused_score'])
        scores = [h['fused_score'] for h in hits]
        self.assertEqual(scores, sorted(scores, reverse=True))
        exact = next(h for h in hits if h['entry_id'] == 'exact')
        self.assertTrue(exact['exact_keyword_hit'])
        self.assertIsNone(exact['vector_rank'])               # negative cosine: absent from the vector list

    def test_exact_keyword_hit_is_never_dropped(self):
        lexical = [h['entry_id'] for h in self.kindex.search('kafka retry', 2)]
        self.assertIn('exact', lexical)
        hits, _ = hybrid_search(self.kindex, self.vindex, self.embedder, 'kafka retry', 2, classification='synthetic')
        ids = [h['entry_id'] for h in hits]
        self.assertEqual(len(ids), 2)
        self.assertIn('exact', ids)
        kept = next(h for h in hits if h['entry_id'] == 'exact')
        self.assertTrue(kept.get('kept_as_exact_keyword_hit'))   # fusion alone would have pushed it out
        # Every exact hit within the lexical limit survives, on the packaged base too.
        kindex = load_index()
        folder = self.tmp / 'packaged'
        build(kindex, HashEmbedder(), folder)
        vindex = load(folder)
        for query in ('idempotent receiver', 'dead letter channel', 'correlation identifier', 'message'):
            for k in (1, 3, 5):
                hits, _ = hybrid_search(kindex, vindex, HashEmbedder(), query, k, classification='synthetic')
                got = {h['entry_id'] for h in hits}
                for h in kindex.search(query, k):
                    if set(embeddings.tokens(query)) <= kindex.terms_of(h['source_id'], h['entry_id']):
                        self.assertIn(h['entry_id'], got, (query, k))

    def test_filters_apply_to_the_vector_side(self):
        hits, _ = hybrid_search(self.kindex, self.vindex, self.embedder, 'kafka retry', 6, kinds=['market_reference'],
                                classification='synthetic')
        self.assertEqual(hits, [])


class ConsentTests(unittest.TestCase):
    def plugin(self, **attrs):
        target = type('Target', (), {'model': 'm1', 'embed': lambda self, texts: [[1.0, 0.0] for _ in texts], **attrs})()
        return embeddings._PluginEmbedder('acme', target, {'entry_point': 'iaf.embedders:acme'})

    def test_public_providers_are_synthetic_only_with_explicit_consent(self):
        public = self.plugin(transfer='public', semantic=True)
        self.assertEqual(code(check_transfer, public, 'synthetic'), 'EMBED_EXPLICIT_CONSENT')
        for level in ('internal', 'restricted'):
            self.assertEqual(code(check_transfer, public, level, allow_external=True), 'EMBED_CLASSIFICATION')
        self.assertEqual(check_transfer(public, 'synthetic', allow_external=True), 'public')
        self.assertEqual(check_transfer(public, 'public', allow_external=True), 'public')
        undeclared = self.plugin()
        self.assertEqual(undeclared.transfer, 'public')        # an undeclared transfer is treated as public
        self.assertFalse(undeclared.semantic)

    def test_private_endpoint_needs_consent_but_accepts_internal_and_restricted(self):
        with mock.patch.dict(os.environ, ENV):
            private = make_embedder('private', 'embed-small', send=Transport())
            self.assertEqual(code(embed_texts, private, ['x'], classification='internal'), 'EMBED_EXPLICIT_CONSENT')
            self.assertEqual(len(embed_texts(private, ['x'], classification='restricted', allow_private=True)), 1)
        self.assertEqual(code(check_transfer, HashEmbedder(), 'confidential'), 'EMBED_CLASSIFICATION')
        self.assertEqual(check_transfer(HashEmbedder(), 'restricted'), 'none')   # in process: nothing leaves

    def test_query_classification_defaults_to_internal(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        public = self.plugin(transfer='public', semantic=True)
        kindex = KnowledgeIndex([source([entry('a', 'Alpha', 'alpha notes')])])
        build(kindex, public, temp.name, allow_external=True)
        vindex = load(temp.name)
        self.assertEqual(code(hybrid_search, kindex, vindex, public, 'alpha', 3, allow_external=True), 'EMBED_CLASSIFICATION')
        hits, _ = hybrid_search(kindex, vindex, public, 'alpha', 3, classification='synthetic', allow_external=True)
        self.assertEqual(hits[0]['entry_id'], 'a')
        internal = KnowledgeIndex([source([entry('a', 'Alpha', 'alpha notes')], classification='internal')])
        self.assertEqual(code(build, internal, public, temp.name, allow_external=True), 'EMBED_CLASSIFICATION')

    def test_endpoint_urls_are_checked(self):
        for url in ('http://embed.example.test/v1/embeddings', 'https://embed.example.test/v1/chat/completions',
                    'https://user:pw@embed.example.test/v1/embeddings', ''):
            with mock.patch.dict(os.environ, {'IAF_EMBED_ENDPOINT': url}):
                self.assertEqual(code(make_embedder('private', 'm', send=Transport()).embed, ['x']), 'EMBED_CREDENTIAL', url)
        for url in ('http://10.0.0.5:11434/v1/embeddings', 'http://embed.example.test/v1/embeddings'):
            with mock.patch.dict(os.environ, {'IAF_EMBED_LOCAL_URL': url}):
                self.assertEqual(code(make_embedder('local-http', 'm', send=Transport()).embed, ['x']), 'EMBED_CREDENTIAL', url)
        for url in ('http://127.0.0.1:8080/v1/embeddings', 'http://localhost:11434/v1/embeddings', 'http://[::1]:8080/v1/embeddings'):
            send = Transport()
            with mock.patch.dict(os.environ, {'IAF_EMBED_LOCAL_URL': url}):
                local = make_embedder('local-http', 'nomic-embed-text', send=send)
                self.assertEqual(len(embed_texts(local, ['x'], classification='restricted')), 1)   # loopback: no consent needed
            self.assertEqual(send.calls[0][0], url)
        self.assertEqual(code(make_embedder, 'private', None), 'EMBED_MODEL')
        self.assertEqual(code(make_embedder, 'private', 'm', timeout=500), 'EMBED_LIMIT')


class TransportTests(unittest.TestCase):
    def test_private_endpoint_through_the_injected_transport(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        send = Transport()
        entries = [entry('e%02d' % i, 'Note %d' % i, 'internal text %d' % i) for i in range(40)]
        kindex = KnowledgeIndex([source(entries, classification='internal')])
        with mock.patch.dict(os.environ, ENV):
            private = make_embedder('private', 'embed-small', send=send)
            self.assertEqual(code(build, kindex, private, temp.name), 'EMBED_EXPLICIT_CONSENT')
            self.assertEqual(send.calls, [])                  # refused before any transfer
            summary = build(kindex, private, temp.name, allow_private=True)
            self.assertEqual(summary['embedder']['endpoint_host'], 'embed.example.test')
            self.assertEqual([len(c[2]['input']) for c in send.calls], [32, 8])   # batches of at most 32 texts
            url, headers, payload, timeout = send.calls[0]
            self.assertEqual((url, headers['Authorization'], payload['model'], timeout),
                             (ENV['IAF_EMBED_ENDPOINT'], 'Bearer secret-key', 'embed-small', 30))
            vindex = load(temp.name)
            hits, retrieval = hybrid_search(kindex, vindex, private, 'internal text 3', 3, allow_private=True)
            self.assertEqual(retrieval['query_classification'], 'internal')
            self.assertEqual(len(hits), 3)
            self.assertTrue(all(h['vector_rank'] for h in hits))
            self.assertEqual(code(hybrid_search, kindex, vindex, private, 'internal', 3), 'EMBED_EXPLICIT_CONSENT')
        with mock.patch.dict(os.environ, dict(ENV, IAF_EMBED_ENDPOINT='https://other.example.test/v1/embeddings')):
            moved = make_embedder('private', 'embed-small', send=send)
            self.assertEqual(code(hybrid_search, kindex, vindex, moved, 'x', 3, allow_private=True), 'EMBED_MISMATCH')

    def test_malformed_answers_are_refused(self):
        def answer(body):
            return lambda url, headers, payload, timeout: body
        cases = {'EMBED_REMOTE_FORMAT': [{'data': []}, {'data': [{'index': 0}]}, {'data': [{'index': 5, 'embedding': [1]}]},
                                         {'data': [{'index': 0, 'embedding': ['a']}]}, [], {'data': [{'index': 0, 'embedding': []}]}]}
        with mock.patch.dict(os.environ, ENV):
            for expected, bodies in cases.items():
                for body in bodies:
                    private = make_embedder('private', 'm', send=answer(body))
                    self.assertEqual(code(embed_texts, private, ['x'], classification='internal', allow_private=True), expected, body)
            private = make_embedder('private', 'm', send=answer({'data': [{'index': 0, 'embedding': [1.0, 2.0]}]}))
            self.assertEqual(code(embed_texts, private, ['x'], classification='internal', allow_private=True, dimension=3),
                             'EMBED_DIMENSION')

    def test_redirects_are_not_followed_and_loopback_bypasses_proxies(self):
        seen = []

        class Redirect(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append(self.path)
                self.send_response(302)
                self.send_header('Location', 'http://127.0.0.1:9/v1/embeddings')
                self.end_headers()

            def log_message(self, *args):
                pass
        httpd = http.server.HTTPServer(('127.0.0.1', 0), Redirect)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close(), thread.join()))
        url = 'http://127.0.0.1:%d/v1/embeddings' % httpd.server_port
        with mock.patch.dict(os.environ, {'IAF_EMBED_LOCAL_URL': url, 'HTTP_PROXY': 'http://192.0.2.1:3128',
                                          'http_proxy': 'http://192.0.2.1:3128'}):
            local = make_embedder('local-http', 'm', timeout=5)
            # Reaching the local server despite the proxy variables proves the bypass; the 302 is refused.
            self.assertEqual(code(local.embed, ['x']), 'EMBED_REMOTE_ERROR')
        self.assertEqual(seen, ['/v1/embeddings'])               # reached directly, and only once (redirect not followed)


PLUGIN = '''
"""Synthetic embedder plugin used by tests only."""
IMPORTED = True


class Factory:
    transfer = "loopback"
    semantic = True

    def __init__(self, model=None):
        self.model = model or "acme-mini"

    def embed(self, texts):
        return [[float(len(t)), 1.0] for t in texts]


def broken(model=None):
    raise RuntimeError("no model files")
'''


class PluginTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.site = Path(temp.name) / 'site'
        (self.site / 'iaf_test_embedder').mkdir(parents=True)
        (self.site / 'iaf_test_embedder/__init__.py').write_text(textwrap.dedent(PLUGIN), encoding='utf-8', newline='\n')
        info = self.site / 'iaf_test_embedder-0.2.0.dist-info'
        info.mkdir()
        (info / 'METADATA').write_text('Metadata-Version: 2.1\nName: iaf-test-embedder\nVersion: 0.2.0\n', encoding='utf-8', newline='\n')
        (info / 'entry_points.txt').write_text('[iaf.embedders]\nacme-embed = iaf_test_embedder:Factory\n'
                                               'acme-broken = iaf_test_embedder:broken\n', encoding='utf-8', newline='\n')
        sys.path.insert(0, str(self.site))
        importlib.invalidate_caches()
        self.addCleanup(self.cleanup)

    def cleanup(self):
        sys.path.remove(str(self.site))
        sys.modules.pop('iaf_test_embedder', None)
        importlib.invalidate_caches()

    def test_plugin_is_discovered_without_import_and_loaded_only_when_named(self):
        self.assertIn(('iaf.embedders', 'acme-embed'), [(ep.group, ep.name) for ep in discover()])
        make_embedder('test-hash')
        self.assertNotIn('iaf_test_embedder', sys.modules)
        plugin = make_embedder('acme-embed', 'acme-small')
        self.assertIn('iaf_test_embedder', sys.modules)
        info = embeddings.describe(plugin)
        self.assertEqual((info['name'], info['model'], info['transfer'], info['semantic']), ('acme-embed', 'acme-small', 'loopback', True))
        self.assertEqual((info['plugin']['entry_point'], info['plugin']['distribution'], info['plugin']['version']),
                         ('iaf.embedders:acme-embed', 'iaf-test-embedder', '0.2.0'))
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        build(load_index(), plugin, temp.name)
        self.assertEqual(read_json(Path(temp.name) / 'EMBEDDINGS.json')['embedder']['plugin']['entry_point'], 'iaf.embedders:acme-embed')

    def test_unknown_or_broken_plugins_are_refused(self):
        self.assertEqual(code(make_embedder, 'nope'), 'PLUGIN_NOT_FOUND')
        self.assertEqual(code(make_embedder, 'acme-broken', 'm'), 'PLUGIN_LOAD_FAILED')


def write_knowledge(folder, summary='Consumers record processed message ids to ignore replays.'):
    return write_source(source([entry('dedupe', 'Duplicate handling', summary),
                                entry('ordering', 'Ordering', 'Partitions keep per-key order.')]), folder)


class CliTests(CliTestCase):
    def test_embed_check_search_and_stale_refusal(self):
        knowledge = self.tmp / 'knowledge'
        write_knowledge(knowledge)
        built = self.ok(['knowledge-embed', '--knowledge', knowledge, '--embedder', 'test-hash'])
        self.assertEqual(built['output'], str(knowledge / 'EMBEDDINGS.json'))
        self.assertEqual(self.ok(['knowledge-embed', '--knowledge', knowledge, '--check'])['status'], 'FRESH')
        found = self.ok(['knowledge-search', '--knowledge', knowledge, '--semantic', '--query', 'duplicates replayed', '--limit', '3'])
        self.assertEqual(found['retrieval']['method'], 'hybrid-rrf')
        self.assertFalse(found['retrieval']['semantic'])
        self.assertIn('not semantic', found['retrieval']['note'])
        self.assertTrue(all({'bm25_rank', 'vector_rank', 'fused_score'} <= set(h) for h in found['results']))
        lexical = self.ok(['knowledge-search', '--knowledge', knowledge, '--query', 'duplicates replayed'])
        self.assertNotIn('retrieval', lexical)                 # BM25 stays the default, unchanged
        self.error(['knowledge-search', '--knowledge', knowledge, '--query', 'x', '--embedder', 'test-hash'], 'KNOWLEDGE_INPUT')
        write_knowledge(knowledge, summary='Consumers keep an idempotency key per message.')
        stale = self.ok(['knowledge-embed', '--knowledge', knowledge, '--check'], code=1)
        self.assertEqual(stale['stale'], ['synthetic-notes/dedupe'])
        again = self.ok(['knowledge-search', '--knowledge', knowledge, '--semantic', '--query', 'idempotency key'])
        self.assertEqual(again['retrieval']['index_status']['status'], 'STALE')
        self.error(['knowledge-search', '--knowledge', knowledge, '--semantic', '--require-fresh', '--query', 'x'], 'EMBED_STALE')
        self.error(['knowledge-embed', '--knowledge', knowledge, '--embedder', 'private', '--model', 'm'], 'EMBED_EXPLICIT_CONSENT')
        self.error(['knowledge-embed', '--embedder', 'test-hash'], 'KNOWLEDGE_INPUT')
        self.error(['knowledge-search', '--semantic', '--query', 'x'], 'EMBED_INDEX_MISSING')

    def test_assist_challenge_uses_hybrid_retrieval_and_still_cites_only_retrieved_entries(self):
        knowledge = self.tmp / 'knowledge'
        write_knowledge(knowledge)
        self.ok(['knowledge-embed', '--knowledge', knowledge, '--embedder', 'test-hash'])
        out = self.tmp / 'assist'
        self.ok(['llm-assist-prepare', '--op', 'challenge', '--assessment', ASSESSMENT, '--knowledge', knowledge,
                 '--semantic', '--output', out])
        request = read_json(out / 'REQUEST.json')
        self.assertEqual(request['knowledge_retrieval']['method'], 'hybrid-rrf')
        self.assertEqual(request['knowledge_retrieval']['index_status']['status'], 'FRESH')
        self.assertIn('fused_score', request['knowledge'][0])
        plain = self.tmp / 'plain'
        self.ok(['llm-assist-prepare', '--op', 'challenge', '--assessment', ASSESSMENT, '--knowledge', knowledge, '--output', plain])
        self.assertNotIn('knowledge_retrieval', read_json(plain / 'REQUEST.json'))
        self.error(['llm-assist-prepare', '--op', 'extract', '--source', FX / 'evidence/synthetic-orders.pptx', '--semantic',
                    '--output', self.tmp / 'x'], 'ASSIST_INPUT')
        self.error(['llm-assist-prepare', '--op', 'challenge', '--assessment', ASSESSMENT, '--allow-private',
                    '--output', self.tmp / 'y'], 'ASSIST_INPUT')
        cited = request['knowledge'][0]['entry_id']
        response = {'schema': 'architecture-llm-challenge-response/0.1', 'request_sha256': digest(request), 'proposals': [
            {'id': 'p1', 'kind': 'QUESTION', 'title': 'Replays', 'question': 'How are replays ignored?', 'attribute': '',
             'priority': 'P2', 'claim_ids': [], 'knowledge_entry_ids': [cited], 'rationale': 'Retrieved entry.'}]}
        self.assertEqual(validate_response(request, response)['proposals'][0]['grounding'], 'KNOWLEDGE_CITED')
        response['proposals'][0]['knowledge_entry_ids'] = ['eip.not-retrieved']
        self.assertEqual(code(validate_response, request, response), 'ASSIST_SCOPE')


class StudioTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        build(load_index(), HashEmbedder(), self.tmp / 'index')

    def start(self, **kwargs):
        http = server(str(self.tmp / 'root'), demonstration=True, **kwargs)
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(lambda: (http.shutdown(), http.server_close(), thread.join()))
        token = self.request(http, 'GET', '/api/bootstrap', token=None)[1]['token']
        return http, token

    def request(self, http, method, path, data=None, token=''):
        headers = {'Host': '127.0.0.1:' + str(http.server_port)}
        if token:
            headers['X-IAF-Token'] = token
        body = None
        if data is not None:
            headers['Content-Type'] = 'application/json'
            body = json.dumps(data)
        conn = httpclient.HTTPConnection('127.0.0.1', http.server_port, timeout=30)
        try:
            conn.request(method, path, body=body, headers=headers)
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def test_toggle_is_offered_only_with_an_index_and_uses_hybrid_retrieval(self):
        challenge = {'op': 'challenge', 'assessment': read_json(ASSESSMENT), 'style': 'b2b-file-edi'}
        http, token = self.start()
        self.assertEqual(self.request(http, 'GET', '/api/review/assist/semantic', token=token), (200, {'available': False}))
        status, body = self.request(http, 'POST', '/api/review/assist/prepare', dict(challenge, semantic=True), token=token)
        self.assertEqual((status, body['error']['code']), (422, 'SEMANTIC_DISABLED'))
        http, token = self.start(embedding_index=str(self.tmp / 'index'))
        status, info = self.request(http, 'GET', '/api/review/assist/semantic', token=token)
        self.assertEqual((status, info['available'], info['embedder']['name'], info['embedder']['transfer'], info['index_status']),
                         (200, True, 'test-hash', 'none', 'FRESH'))
        status, body = self.request(http, 'POST', '/api/review/assist/prepare', dict(challenge, semantic=True), token=token)
        self.assertEqual(status, 200, body)
        self.assertEqual(body['request']['knowledge_retrieval']['method'], 'hybrid-rrf')
        status, body = self.request(http, 'POST', '/api/review/assist/prepare', challenge, token=token)
        self.assertNotIn('knowledge_retrieval', body['request'])
        status, body = self.request(http, 'POST', '/api/review/assist/prepare',
                                    {'op': 'extract', 'semantic': True, 'source': 'x'}, token=token)
        self.assertEqual(body['error']['code'], 'REVIEW_INPUT')

    def test_private_index_in_the_studio_sends_the_query_only_to_the_private_endpoint(self):
        send = Transport()
        with mock.patch.dict(os.environ, ENV):
            build(load_index(), make_embedder('private', 'embed-small', send=send), self.tmp / 'private', allow_private=True)
            semantic = {'index': str(self.tmp / 'private'), 'embedder': None, 'send': send}
            before = len(send.calls)
            answer = assist_prepare({'op': 'challenge', 'assessment': read_json(ASSESSMENT), 'semantic': True}, semantic=semantic)
        self.assertEqual(len(send.calls), before + 1)
        self.assertEqual(send.calls[-1][0], ENV['IAF_EMBED_ENDPOINT'])
        self.assertEqual(answer['request']['knowledge_retrieval']['embedder']['endpoint_host'], 'embed.example.test')
        with self.assertRaises(FrameworkError) as caught:
            server(str(self.tmp / 'root'), demonstration=True, preview=True, embedding_index=str(self.tmp / 'private'))
        self.assertEqual(caught.exception.code, 'PREVIEW_DEMO_ONLY')


class EvaluationTests(unittest.TestCase):
    def test_committed_paraphrase_results_are_reproducible_and_labelled_lexical(self):
        cases = read_json(ROOT / 'evaluation/semantic-retrieval/paraphrases.json')
        self.assertEqual(cases['classification'], 'synthetic')
        committed = read_json(ROOT / 'evaluation/semantic-retrieval/RESULTS.json')
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        kindex = load_index()
        build(kindex, HashEmbedder(), temp.name)
        result = recall_at_k(kindex, load(temp.name), HashEmbedder(), cases['cases'])
        self.assertEqual(result['recall'], committed['recall'])
        self.assertEqual(result['rows'], committed['rows'])
        self.assertFalse(committed['embedder']['semantic'])
        self.assertIn('not semantic', committed['note'])
        for k, counts in committed['recall'].items():
            self.assertGreaterEqual(counts['hybrid'], counts['bm25'], k)
        # No case found by BM25 alone is lost by the hybrid ranking at the same limit.
        for row in committed['rows']:
            for k in ('3', '5'):
                if row['bm25@' + k]:
                    self.assertTrue(row['hybrid@' + k], row['id'])


if __name__ == '__main__':
    unittest.main()
