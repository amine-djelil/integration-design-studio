"""Optional retrieval by meaning over the knowledge base (ADR-037, proposed).

BM25 (``knowledge.KnowledgeIndex.search``) stays the default and the base. This module adds an
opt-in complement:

- **Embedders** behind a small interface, registered through the ADR-034 registry (entry-point group
  ``iaf.embedders``; a plugin is imported only when it is named). Built in:

  * ``private``    - OpenAI-compatible ``/embeddings`` endpoint run by the organization
    (``IAF_EMBED_ENDPOINT``, HTTPS; optional key ``IAF_EMBED_API_KEY``). Internal and restricted
    text may only go there, and only with explicit consent (``allow_private``).
  * ``local-http`` - an OpenAI-compatible embeddings server on this computer (Ollama, llama.cpp
    ``--embeddings``), ``IAF_EMBED_LOCAL_URL`` restricted to 127.0.0.1 / localhost / ::1, no proxy.
  * ``test-hash``  - deterministic hashed character trigrams. **Lexical, NOT semantic**: it exists
    for tests and for the reproducible evaluation; it never claims meaning.

  A plugin declares ``transfer`` (``none`` | ``loopback`` | ``private`` | ``public``); an undeclared
  or unknown transfer is treated as ``public``: synthetic or public text only, with ``allow_external``.
- **Index** written next to the knowledge: ``EMBEDDINGS.bin`` (float32 little-endian, L2-normalized
  rows) and ``EMBEDDINGS.json`` (contract ``knowledge-embedding-index/0.1``: embedder provenance,
  model, dimension, SHA-256 of the vectors file, SHA-256 of the knowledge manifest, per-entry SHA-256
  of the embedded text). An entry whose text changed is STALE and its vector is never used.
- **Hybrid search**: reciprocal rank fusion of the BM25 and the vector rankings,
  ``fused(d) = sum over r in {bm25, vector} of 1 / (RRF_K + rank_r(d))`` with ``RRF_K = 60`` and
  1-based ranks (a list that does not contain ``d`` adds nothing). An exact keyword hit (an entry
  containing every query term) that the lexical search returns within the limit is never dropped.

Pure Python (stdlib ``array``): cosine similarity over thousands of entries, no numpy.
Similarity ranks candidates; it proves nothing and grants no authority.
"""
import hashlib
import ipaddress
import math
import os
import re
import sys
import tempfile
import urllib.request
from array import array
from datetime import date
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

from .knowledge import tokens
from .model import BOOL, ID, SHA, STR, arr, canonical, digest, fail, loads, obj, read_json, validate
from .registry import EMBEDDERS_GROUP, Registry
from .store import atomic_json, replace_with_retry

INDEX_SCHEMA = 'knowledge-embedding-index/0.1'
INDEX_FILE = 'EMBEDDINGS.json'
VECTORS_FILE = 'EMBEDDINGS.bin'
TEXT_RECIPE = 'embedding-text/1'
RRF_K = 60
TRANSFERS = ('none', 'loopback', 'private', 'public')
CLASSIFICATIONS = ('synthetic', 'public', 'internal', 'restricted')
_RANK = {'synthetic': 0, 'public': 0, 'internal': 1, 'restricted': 2}
BUILTIN = ('private', 'local-http', 'test-hash')
MAX_EMBED_CHARS = 8000          # per text sent to an embedder
MAX_BATCH = 32                  # texts per request
MAX_DIMENSION = 8192
MAX_ENTRIES = 50000
MAX_RESPONSE_BYTES = 32 * 1024 * 1024
MAX_VECTORS_BYTES = 512 * 1024 * 1024
LOCAL_DEFAULT_URL = 'http://127.0.0.1:11434/v1/embeddings'
_MODEL = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.:/-]{0,99}$')
_LOOPBACK_NAMES = {'localhost'}

FORMULA = 'fused(d) = sum_r 1/(60 + rank_r(d)), r in {bm25, vector}, ranks from 1; absent from a list: no term'

EMBEDDER_INFO = obj({'name': ID, 'model': STR, 'transfer': {'enum': list(TRANSFERS)}, 'semantic': BOOL,
                     'endpoint_host': STR, 'plugin': {'type': 'object'}},
                    ['name', 'model', 'transfer', 'semantic'])
INDEX = obj({
    'schema': {'const': INDEX_SCHEMA},
    'embedder': EMBEDDER_INFO,
    'dimension': {'type': 'integer', 'minimum': 1, 'maximum': MAX_DIMENSION},
    'count': {'type': 'integer', 'minimum': 1, 'maximum': MAX_ENTRIES},
    'dtype': {'const': 'float32-le'},
    'normalized': {'const': True},
    'vectors_file': {'const': VECTORS_FILE},
    'vectors_sha256': SHA,
    'text_recipe': {'const': TEXT_RECIPE},
    'knowledge_sha256': SHA,
    'classification': {'enum': list(CLASSIFICATIONS)},
    'created_on': STR,
    'entries': arr(obj({'source_id': ID, 'entry_id': ID, 'text_sha256': SHA}), 1),
    'meaning': STR,
}, ['schema', 'embedder', 'dimension', 'count', 'dtype', 'normalized', 'vectors_file', 'vectors_sha256',
    'text_recipe', 'knowledge_sha256', 'classification', 'created_on', 'entries'])


# ------------------------------------------------------------------ embedders

class Embedder:
    """Interface of an embedder. ``embed(texts)`` returns one vector (list of floats) per text.

    ``transfer`` says where the texts go: ``none`` (in process), ``loopback`` (a server on this
    computer), ``private`` (the organization's endpoint) or ``public`` (a provider on the internet).
    ``semantic`` is False for an embedder that does not model meaning (the test embedder)."""
    name = None
    model = None
    transfer = 'public'
    semantic = False
    max_batch = MAX_BATCH

    def embed(self, texts):
        raise NotImplementedError

    def endpoint_host(self):
        return None


class HashEmbedder(Embedder):
    """TESTS ONLY. Hashed character trigrams of the BM25 tokens, signed, 512 dimensions.

    Deterministic and offline. It is lexical: it matches spelling variants ("duplicate" /
    "duplicates") and shared word fragments, never synonyms. It must not be presented as semantic."""
    name = 'test-hash'
    transfer = 'none'
    semantic = False
    DIMENSION = 512

    def __init__(self, model=None):
        expected = 'char-trigram-hash-512/1'
        if model not in (None, expected):
            fail('EMBED_MODEL', 'The test embedder has a single model: ' + expected)
        self.model = expected

    def embed(self, texts):
        rows = []
        for text in texts:
            vector = [0.0] * self.DIMENSION
            for token in tokens(text):
                padded = '#' + token + '#'
                for i in range(len(padded) - 2):
                    h = int.from_bytes(hashlib.sha256(padded[i:i + 3].encode('utf-8')).digest()[:8], 'little')
                    vector[h % self.DIMENSION] += -1.0 if (h >> 63) & 1 else 1.0
            rows.append(vector)
        return rows


def _check_timeout(timeout):
    if type(timeout) not in (int, float) or not 1 <= timeout <= 120:
        fail('EMBED_LIMIT', 'Timeout must be between 1 and 120 seconds')
    return timeout


def _check_model(model):
    if not isinstance(model, str) or not _MODEL.fullmatch(model):
        fail('EMBED_MODEL', 'An embedding model identifier is required (--model)')
    return model


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, hdrs, newurl):
        return None   # never forward texts or credentials to a redirect target


def _post(url, headers, payload, timeout, *, use_proxy=True):
    request = urllib.request.Request(url, data=canonical(payload), headers=headers, method='POST')
    handlers = [_NoRedirect()]
    if not use_proxy:
        handlers.append(urllib.request.ProxyHandler({}))   # a loopback call never goes through a proxy
    try:
        with urllib.request.build_opener(*handlers).open(request, timeout=timeout) as response:
            if response.geturl() != url:
                fail('EMBED_REMOTE_REDIRECT', 'Embedding endpoint redirected the request')
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except (HTTPError, URLError, TimeoutError, OSError):
        fail('EMBED_REMOTE_ERROR', 'Embedding request failed; no response text or credential included')
    if len(raw) > MAX_RESPONSE_BYTES:
        fail('EMBED_REMOTE_LIMIT', 'Embedding response exceeds the configured maximum')
    try:
        return loads(raw.decode('utf-8'))
    except UnicodeError:
        fail('EMBED_REMOTE_FORMAT', 'Embedding response is not UTF-8 JSON')


def _post_loopback(url, headers, payload, timeout):
    return _post(url, headers, payload, timeout, use_proxy=False)


def _openai_vectors(body, count):
    """``{"data": [{"index": i, "embedding": [...]}, ...]}`` of an OpenAI-compatible endpoint."""
    data = body.get('data') if isinstance(body, dict) else None
    if not isinstance(data, list) or len(data) != count:
        fail('EMBED_REMOTE_FORMAT', 'Embedding endpoint returned an unexpected shape')
    rows = {}
    for position, item in enumerate(data):
        if not isinstance(item, dict) or not isinstance(item.get('embedding'), list):
            fail('EMBED_REMOTE_FORMAT', 'Embedding endpoint returned an unexpected shape')
        index = item.get('index', position)
        if type(index) is not int or not 0 <= index < count or index in rows:
            fail('EMBED_REMOTE_FORMAT', 'Embedding endpoint returned inconsistent indexes')
        rows[index] = item['embedding']
    return [rows[i] for i in range(count)]


class _OpenAICompatible(Embedder):
    env_key = None

    def __init__(self, model=None, *, send=None, timeout=30):
        self.model = _check_model(model)
        self.timeout = _check_timeout(timeout)
        self._send = send

    def url(self):
        raise NotImplementedError

    def headers(self):
        headers = {'Content-Type': 'application/json'}
        secret = os.environ.get(self.env_key) if self.env_key else None
        if secret:
            headers['Authorization'] = 'Bearer ' + secret
        return headers

    def endpoint_host(self):
        return urlsplit(self.url()).netloc

    def embed(self, texts):
        url = self.url()
        body = (self._send or self.default_send)(url, self.headers(), {'model': self.model, 'input': list(texts)}, self.timeout)
        return _openai_vectors(body, len(texts))


class PrivateEndpointEmbedder(_OpenAICompatible):
    """The organization's OpenAI-compatible embeddings endpoint (IAF_EMBED_ENDPOINT)."""
    name = 'private'
    transfer = 'private'
    semantic = True
    env_key = 'IAF_EMBED_API_KEY'
    default_send = staticmethod(_post)

    def url(self):
        endpoint = os.environ.get('IAF_EMBED_ENDPOINT', '')
        parts = urlsplit(endpoint)
        if parts.scheme != 'https' or not parts.netloc or not parts.path.rstrip('/').endswith('/embeddings') \
                or parts.query or parts.fragment or parts.username or parts.password:
            fail('EMBED_CREDENTIAL', 'IAF_EMBED_ENDPOINT must be the HTTPS URL of an OpenAI-compatible /embeddings endpoint')
        return endpoint


def _is_loopback(host):
    if host in _LOOPBACK_NAMES:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class LocalHttpEmbedder(_OpenAICompatible):
    """An embeddings server on this computer (Ollama, llama.cpp), IAF_EMBED_LOCAL_URL on loopback only."""
    name = 'local-http'
    transfer = 'loopback'
    semantic = True
    env_key = 'IAF_EMBED_LOCAL_API_KEY'
    default_send = staticmethod(_post_loopback)

    def url(self):
        endpoint = os.environ.get('IAF_EMBED_LOCAL_URL', LOCAL_DEFAULT_URL)
        parts = urlsplit(endpoint)
        if parts.scheme not in ('http', 'https') or not _is_loopback(parts.hostname or '') \
                or not parts.path.rstrip('/').endswith('/embeddings') or parts.query or parts.username:
            fail('EMBED_CREDENTIAL', 'IAF_EMBED_LOCAL_URL must be an /embeddings URL on 127.0.0.1, localhost or ::1')
        return endpoint


class _PluginEmbedder(Embedder):
    """Wraps an object returned by a plugin factory; its declarations are recorded, not verified."""

    def __init__(self, name, target, plugin):
        if not callable(getattr(target, 'embed', None)):
            fail('PLUGIN_INVALID', 'Embedder plugin ' + name + ' has no embed(texts) method')
        self.name = name
        self.model = _check_model(getattr(target, 'model', None))
        transfer = getattr(target, 'transfer', None)
        self.transfer = transfer if transfer in TRANSFERS else 'public'
        self.semantic = getattr(target, 'semantic', False) is True
        batch = getattr(target, 'max_batch', MAX_BATCH)
        self.max_batch = batch if type(batch) is int and 1 <= batch <= MAX_BATCH else MAX_BATCH
        self.plugin = plugin
        self._target = target

    def embed(self, texts):
        return self._target.embed(list(texts))

    def endpoint_host(self):
        host = getattr(self._target, 'endpoint_host', None)
        value = host() if callable(host) else host
        return value if isinstance(value, str) and value else None


def embedder_registry():
    registry = Registry()
    registry.add_embedder('private', PrivateEndpointEmbedder)
    registry.add_embedder('local-http', LocalHttpEmbedder)
    registry.add_embedder('test-hash', HashEmbedder)
    return registry


def make_embedder(name, model=None, *, send=None, timeout=30, entry_points=None):
    """Built-in embedder, or the plugin of that name in ``iaf.embedders`` (imported only now, because named)."""
    if not isinstance(name, str) or not name:
        fail('EMBEDDER_UNKNOWN', 'An embedder name is required (--embedder)')
    registry = embedder_registry()
    if name not in BUILTIN:
        registry.load([EMBEDDERS_GROUP + ':' + name], entry_points)
    factory, plugin = registry.embedder(name)
    if plugin is None:
        if name == 'test-hash':
            return factory(model)
        return factory(model, send=send, timeout=timeout)
    try:
        target = factory(model=model)
    except Exception as exc:   # a broken plugin is refused, never silently skipped
        fail('PLUGIN_LOAD_FAILED', 'Embedder plugin ' + name + ' could not start: ' + type(exc).__name__)
    record = next((p for p in registry.provenance() if p['entry_point'] == plugin), {'entry_point': plugin})
    return _PluginEmbedder(name, target, record)


def describe(embedder):
    info = {'name': embedder.name, 'model': embedder.model, 'transfer': embedder.transfer, 'semantic': embedder.semantic}
    if embedder.transfer in ('private', 'loopback', 'public'):
        host = embedder.endpoint_host()
        if host:
            info['endpoint_host'] = host
    plugin = getattr(embedder, 'plugin', None)
    if plugin:
        info['plugin'] = plugin
    return info


def max_classification(values):
    values = [v for v in values if v in _RANK]
    if not values:
        return 'internal'
    top = max(_RANK[v] for v in values)
    named = [v for v in values if _RANK[v] == top]
    return 'public' if 'public' in named and top == 0 else named[0]


def check_transfer(embedder, classification, *, allow_private=False, allow_external=False):
    """Where may this text go? Same rules as the LLM adapters (ADR-025, v1.19.1)."""
    if classification not in CLASSIFICATIONS:
        fail('EMBED_CLASSIFICATION', 'Classification must be synthetic, public, internal or restricted')
    transfer = embedder.transfer if embedder.transfer in TRANSFERS else 'public'
    if transfer == 'public':
        if not allow_external:
            fail('EMBED_EXPLICIT_CONSENT', 'A public embedding provider requires explicit --allow-external')
        if _RANK[classification] > 0:
            fail('EMBED_CLASSIFICATION', 'Public embedding providers are limited to synthetic or public text; '
                                         'use the private endpoint or a local model for internal/restricted knowledge')
    elif transfer == 'private' and not allow_private:
        fail('EMBED_EXPLICIT_CONSENT', 'The private embedding endpoint requires explicit --allow-private')
    return transfer


def _normalized(vector, dimension=None):
    if not isinstance(vector, list) or not vector or len(vector) > MAX_DIMENSION:
        fail('EMBED_REMOTE_FORMAT', 'Embedding vector missing or too large')
    if dimension is not None and len(vector) != dimension:
        fail('EMBED_DIMENSION', 'Embedding dimension changed: expected ' + str(dimension) + ', got ' + str(len(vector)))
    for x in vector:
        if type(x) not in (int, float) or not math.isfinite(x):
            fail('EMBED_REMOTE_FORMAT', 'Embedding vector holds a non-finite or non-numeric value')
    norm = math.sqrt(math.fsum(x * x for x in vector))
    if norm == 0:
        return array('f', [0.0] * len(vector))
    return array('f', [x / norm for x in vector])


def embed_texts(embedder, texts, *, classification, allow_private=False, allow_external=False, dimension=None):
    """Embed after the transfer check; vectors come back L2-normalized as array('f')."""
    check_transfer(embedder, classification, allow_private=allow_private, allow_external=allow_external)
    out = []
    batch = max(1, min(getattr(embedder, 'max_batch', MAX_BATCH), MAX_BATCH))
    for start in range(0, len(texts), batch):
        chunk = [t[:MAX_EMBED_CHARS] for t in texts[start:start + batch]]
        rows = embedder.embed(chunk)
        if not isinstance(rows, list) or len(rows) != len(chunk):
            fail('EMBED_REMOTE_FORMAT', 'Embedder returned a different number of vectors')
        for row in rows:
            vector = _normalized(list(row) if isinstance(row, (list, tuple, array)) else row, dimension)
            dimension = len(vector)
            out.append(vector)
    return out


# ------------------------------------------------------------------ index

def entry_text(entry):
    """Text embedded for one knowledge entry (recipe ``embedding-text/1``)."""
    parts = [entry['title'], entry['summary'], entry.get('text', '')]
    parts += [c['title'] + ' ' + c['question'] for c in entry.get('controls', [])]
    return '\n'.join(p for p in parts if p)[:MAX_EMBED_CHARS]


def text_sha256(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def knowledge_sha256(kindex):
    return digest(kindex.manifest())


def _to_bytes(vectors):
    data = array('f')
    for v in vectors:
        data.extend(v)
    if data.itemsize != 4:
        fail('EMBED_PLATFORM', 'float32 arrays are not 4 bytes on this platform')
    if sys.byteorder == 'big':
        data.byteswap()
    return data.tobytes()


def build(kindex, embedder, output_dir, *, allow_private=False, allow_external=False):
    """Embed every entry of ``kindex`` and write EMBEDDINGS.bin + EMBEDDINGS.json in ``output_dir``."""
    if len(kindex.entries) > MAX_ENTRIES:
        fail('EMBED_LIMIT', 'Too many knowledge entries for one embedding index')
    classification = max_classification([s['classification'] for s in kindex.sources.values()])
    texts = [entry_text(e) for e in kindex.entries]
    vectors = embed_texts(embedder, texts, classification=classification,
                          allow_private=allow_private, allow_external=allow_external)
    raw = _to_bytes(vectors)
    manifest = {'schema': INDEX_SCHEMA, 'embedder': describe(embedder), 'dimension': len(vectors[0]),
                'count': len(vectors), 'dtype': 'float32-le', 'normalized': True, 'vectors_file': VECTORS_FILE,
                'vectors_sha256': hashlib.sha256(raw).hexdigest(), 'text_recipe': TEXT_RECIPE,
                'knowledge_sha256': knowledge_sha256(kindex), 'classification': classification,
                'created_on': date.today().isoformat(),
                'entries': [{'source_id': e['source_id'], 'entry_id': e['id'], 'text_sha256': text_sha256(t)}
                            for e, t in zip(kindex.entries, texts)],
                'meaning': 'Similarity ranks candidates for a human; it proves nothing and grants no authority.'}
    validate(manifest, INDEX)
    target = Path(output_dir)
    target.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix='.iaf-', dir=target)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        replace_with_retry(temp, target / VECTORS_FILE)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    atomic_json(target / INDEX_FILE, manifest)
    return {'output': str(target / INDEX_FILE), 'entries': manifest['count'], 'dimension': manifest['dimension'],
            'embedder': manifest['embedder'], 'classification': classification,
            'vectors_sha256': manifest['vectors_sha256'], 'knowledge_sha256': manifest['knowledge_sha256']}


def index_path(path):
    path = Path(path)
    return path / INDEX_FILE if path.is_dir() else path


def find_index(knowledge_dirs):
    """The single EMBEDDINGS.json among the knowledge directories (none or several: refused)."""
    found = [Path(d) / INDEX_FILE for d in knowledge_dirs or [] if (Path(d) / INDEX_FILE).is_file()]
    if not found:
        fail('EMBED_INDEX_MISSING', 'No ' + INDEX_FILE + ' in the knowledge directories; build one with knowledge-embed '
                                    'or give --embedding-index')
    if len(found) > 1:
        fail('EMBED_INDEX_AMBIGUOUS', 'Several embedding indexes found; choose one with --embedding-index')
    return found[0]


class VectorIndex:
    def __init__(self, manifest, vectors):
        self.manifest = manifest
        self.dimension = manifest['dimension']
        self.keys = [(e['source_id'], e['entry_id']) for e in manifest['entries']]
        self.hashes = {k: e['text_sha256'] for k, e in zip(self.keys, manifest['entries'])}
        self.vectors = dict(zip(self.keys, vectors))

    def status(self, kindex):
        """FRESH, or STALE with the entries that cannot be used by meaning (never silently used)."""
        current = {(e['source_id'], e['id']): text_sha256(entry_text(e)) for e in kindex.entries}
        stale = sorted(k for k in current if k in self.hashes and self.hashes[k] != current[k])
        missing = sorted(k for k in current if k not in self.hashes)
        orphan = sorted(k for k in self.hashes if k not in current)
        usable = [k for k in current if k in self.hashes and self.hashes[k] == current[k]]
        fmt = [s + '/' + e for s, e in stale], [s + '/' + e for s, e in missing], [s + '/' + e for s, e in orphan]
        return {'status': 'FRESH' if not (stale or missing or orphan) else 'STALE',
                'usable': len(usable), 'stale': fmt[0], 'missing': fmt[1], 'orphan': fmt[2],
                'knowledge_changed': self.manifest['knowledge_sha256'] != knowledge_sha256(kindex),
                '_usable': set(usable)}


def load(path):
    """Load and verify an index: contract, vectors SHA-256, size = count x dimension x 4 bytes."""
    manifest_path = index_path(path)
    if not manifest_path.is_file():
        fail('EMBED_INDEX_MISSING', 'Embedding index not found: ' + manifest_path.name)
    manifest = read_json(manifest_path)
    if not isinstance(manifest, dict) or manifest.get('schema') != INDEX_SCHEMA:
        fail('EMBED_INDEX_INVALID', 'Not a knowledge embedding index')
    validate(manifest, INDEX)
    if len(manifest['entries']) != manifest['count']:
        fail('EMBED_INDEX_INVALID', 'Entry list and vector count differ')
    if len({(e['source_id'], e['entry_id']) for e in manifest['entries']}) != manifest['count']:
        fail('EMBED_INDEX_INVALID', 'Duplicate entry in the embedding index')
    vectors_path = manifest_path.parent / VECTORS_FILE
    expected = manifest['count'] * manifest['dimension'] * 4
    if not vectors_path.is_file() or vectors_path.stat().st_size != expected or expected > MAX_VECTORS_BYTES:
        fail('EMBED_INDEX_INVALID', 'Vectors file missing or of the wrong size')
    raw = vectors_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest['vectors_sha256']:
        fail('EMBED_INDEX_INVALID', 'Vectors file does not match the SHA-256 of its manifest')
    data = array('f')
    data.frombytes(raw)
    if sys.byteorder == 'big':
        data.byteswap()
    d = manifest['dimension']
    vectors = [data[i * d:(i + 1) * d] for i in range(manifest['count'])]
    return VectorIndex(manifest, vectors)


def check_embedder(vindex, embedder):
    """The query must be embedded by the same embedder, model and endpoint as the index."""
    recorded = vindex.manifest['embedder']
    current = describe(embedder)
    for key in ('name', 'model', 'transfer'):
        if recorded.get(key) != current.get(key):
            fail('EMBED_MISMATCH', 'The index was built with another embedder (' + key + ' differs); rebuild it or use the same one')
    if recorded.get('endpoint_host') and recorded.get('endpoint_host') != current.get('endpoint_host'):
        fail('EMBED_MISMATCH', 'The index was built against another endpoint host; rebuild it or use the same endpoint')


def _dot(a, b):
    return math.fsum(x * y for x, y in zip(a, b))


def hybrid_search(kindex, vindex, embedder, query, k=8, *, kinds=None, styles=None, classification='internal',
                  allow_private=False, allow_external=False, require_fresh=False, depth=None):
    """Reciprocal rank fusion of BM25 and cosine rankings (see module docstring); returns hits + retrieval provenance."""
    if type(k) is not int or not 1 <= k <= 200:
        fail('KNOWLEDGE_LIMIT', 'Result limit must be between 1 and 200')
    check_embedder(vindex, embedder)
    state = vindex.status(kindex)
    usable = state.pop('_usable')
    if require_fresh and state['status'] != 'FRESH':
        fail('EMBED_STALE', 'Embedding index is stale: ' + str(len(state['stale'])) + ' changed, ' + str(len(state['missing']))
             + ' missing, ' + str(len(state['orphan'])) + ' removed entries; rebuild it with knowledge-embed')
    depth = depth or max(3 * k, 30)
    bm25 = kindex.search(query, k=depth, kinds=kinds, styles=styles)
    bm25_rank = {(h['source_id'], h['entry_id']): (i + 1, h['score']) for i, h in enumerate(bm25)}
    entries = {(e['source_id'], e['id']): e for e in kindex.entries}
    vector_rank = {}
    if query.strip():
        qvec = embed_texts(embedder, [query], classification=classification, allow_private=allow_private,
                           allow_external=allow_external, dimension=vindex.dimension)[0]
        scored = []
        for key in usable:
            entry = entries[key]
            if kinds and entry['kind'] not in kinds:
                continue
            if styles and not set(entry.get('styles', [])).intersection(styles):
                continue
            cosine = _dot(qvec, vindex.vectors[key])
            if cosine > 0:
                scored.append((cosine, key))
        scored.sort(key=lambda x: (-x[0], x[1]))
        vector_rank = {key: (i + 1, c) for i, (c, key) in enumerate(scored[:depth])}
    terms = set(tokens(query))
    rows = []
    for key in set(bm25_rank) | set(vector_rank):
        b = bm25_rank.get(key)
        v = vector_rank.get(key)
        fused = (1 / (RRF_K + b[0]) if b else 0.0) + (1 / (RRF_K + v[0]) if v else 0.0)
        exact = bool(terms) and terms <= kindex.terms_of(*key)
        rows.append({'key': key, 'fused': fused, 'bm25': b, 'vector': v, 'exact': exact})
    rows.sort(key=lambda r: (-r['fused'], r['bm25'][0] if r['bm25'] else 10 ** 9, r['key']))
    selected = rows[:k]
    # Exact keyword hits that the lexical search returns within the limit are never displaced.
    protected = [r for r in rows if r['exact'] and r['bm25'] and r['bm25'][0] <= k and r not in selected]
    for row in protected:
        for i in range(len(selected) - 1, -1, -1):
            if not (selected[i]['exact'] and selected[i]['bm25'] and selected[i]['bm25'][0] <= k):
                selected[i] = dict(row, kept=True)
                break
    selected.sort(key=lambda r: (-r['fused'], r['bm25'][0] if r['bm25'] else 10 ** 9, r['key']))
    hits = []
    for r in selected:
        hit = kindex.hit(entries[r['key']], round(r['fused'], 6))
        hit.update({'fused_score': round(r['fused'], 6),
                    'bm25_rank': r['bm25'][0] if r['bm25'] else None, 'bm25_score': r['bm25'][1] if r['bm25'] else None,
                    'vector_rank': r['vector'][0] if r['vector'] else None,
                    'cosine': round(r['vector'][1], 6) if r['vector'] else None,
                    'exact_keyword_hit': r['exact']})
        if r.get('kept'):
            hit['kept_as_exact_keyword_hit'] = True
        hits.append(hit)
    retrieval = {'method': 'hybrid-rrf', 'rrf_k': RRF_K, 'formula': FORMULA, 'depth': depth,
                 'embedder': vindex.manifest['embedder'], 'vectors_sha256': vindex.manifest['vectors_sha256'],
                 'index_status': state, 'query_classification': classification,
                 'semantic': vindex.manifest['embedder']['semantic']}
    if not retrieval['semantic']:
        retrieval['note'] = 'The test embedder is lexical (character trigrams): this ranking is not semantic.'
    return hits, retrieval


def availability(path, kindex):
    """What the Studio shows next to the toggle: embedder, model, transfer, freshness (no network call)."""
    vindex = load(path)
    state = vindex.status(kindex)
    state.pop('_usable')
    return {'available': True, 'embedder': vindex.manifest['embedder'], 'dimension': vindex.dimension,
            'entries': vindex.manifest['count'], 'index_status': state['status'], 'stale': len(state['stale']),
            'missing': len(state['missing']), 'orphan': len(state['orphan']), 'rrf_k': RRF_K}


def recall_at_k(kindex, vindex, embedder, cases, ks=(3, 5), classification='synthetic', **consent):
    """Recall@k of BM25 alone and of the hybrid ranking on (query, expected entry id) cases.

    A measure of retrieval on the given cases only: with the test embedder it measures lexical
    variants, not meaning; with a real model it depends on that model and on the cases."""
    rows = []
    totals = {k: {'bm25': 0, 'hybrid': 0} for k in ks}
    for case in cases:
        row = {'id': case['id'], 'expected': case['expected']}
        for k in ks:
            lexical = [h['entry_id'] for h in kindex.search(case['query'], k)]
            hybrid = [h['entry_id'] for h in hybrid_search(kindex, vindex, embedder, case['query'], k,
                                                           classification=classification, **consent)[0]]
            row['bm25@' + str(k)] = case['expected'] in lexical
            row['hybrid@' + str(k)] = case['expected'] in hybrid
            totals[k]['bm25'] += row['bm25@' + str(k)]
            totals[k]['hybrid'] += row['hybrid@' + str(k)]
        rows.append(row)
    return {'cases': len(cases), 'embedder': vindex.manifest['embedder'],
            'recall': {str(k): {'bm25': totals[k]['bm25'], 'hybrid': totals[k]['hybrid']} for k in ks}, 'rows': rows}
