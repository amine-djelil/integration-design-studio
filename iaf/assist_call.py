"""Model call from the review workbench, made by the local server (v1.30, opt-in).

Disabled unless the application is started with ``iaf app --allow-llm-calls``; the default
behaviour of the Studio is unchanged (the page prepares a prompt and makes no network call).
When enabled, ``POST /api/review/assist/call`` sends one prepared assistance request with exactly
the guards of ``iaf llm-assist-call`` (``llm_assist.remote_response``):

- provider ``openai`` / ``anthropic`` (fixed HTTPS endpoints, synthetic data only) or ``private``
  (OpenAI-compatible endpoint read from ``IAF_LLM_ENDPOINT``, for internal/restricted data);
- credentials only from the server environment (``OPENAI_API_KEY``, ``ANTHROPIC_API_KEY``,
  ``IAF_LLM_API_KEY``): the closed request shape has no field that could carry one;
- explicit per-call consent fields mirroring the CLI flags: ``allow_external`` (public provider),
  ``allow_private`` (private endpoint), ``allow_unredacted_visuals`` (images of a request whose
  preparation acknowledged that they leave unredacted); the flag of the other kind is refused;
- timeout (1-120 s), prompt and response size bounds, no redirect, response pinned to the request SHA
  and revalidated; images re-verified against the SHA-256 pinned in the request.

The response then goes through the existing import path (``review_workbench.assist_import``): the
page shows proposals, nothing becomes a fact without the existing human confirmation. Each call
leaves a ``CALL-PROVENANCE.json`` (plus the raw ``AI-RESPONSE.json``) under ``<root>/llm-calls/<id>``
and an audit-log event; a review created afterwards with ``llm_calls: [id]`` copies the provenance
into its inputs.

v1.32.x (review F-04): the classification is never taken from the request body. The Studio server only calls a
model with a request it prepared itself (``POST /api/review/assist/prepare`` records ``<root>/llm-prepared/<sha>.json``
and an audit-log event); the classification of the call is the one recorded at preparation, which is the stored
classification of the saved dossier when the preparation names it (``project``). A request whose classification
differs from the recorded one is refused (``CLASSIFICATION_MISMATCH``); a dossier's classification cannot be changed
in place (create a new dossier: ``project.create`` is journaled with its classification). The classification remains
a declaration of the user: the tool cannot detect confidential content, and public providers are for synthetic or
demonstration documents only.
"""
import os
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from .model import FrameworkError, canonical, digest, fail, read_json
from .store import atomic_json

CALLS_DIR = 'llm-calls'
PREPARED_DIR = 'llm-prepared'
PREPARED_SCHEMA = 'assist-prepared-request/0.1'
CLASSIFICATIONS = ('synthetic', 'internal', 'restricted')
_SHA = re.compile(r'^[0-9a-f]{64}$')
CALL_ID = re.compile(r'^call-[a-f0-9]{24}$')
PROVIDERS = ('openai', 'anthropic', 'private')
FIELDS = {'request', 'provider', 'model', 'allow_external', 'allow_private', 'allow_unredacted_visuals', 'images',
          'timeout', 'max_output_tokens'}
CONSENT_FLAGS = ('allow_external', 'allow_private', 'allow_unredacted_visuals')
DEFAULT_TIMEOUT = 60
MAX_CALLS_PER_REVIEW = 50
# Body bound of the call route: the request (prompt bound) plus the pinned images in base64.
MAX_BODY = 40 * 1024 * 1024


def endpoint_host(provider):
    """Host that receives the request: fixed for public providers, from IAF_LLM_ENDPOINT for ``private``."""
    from .llm_review import ADAPTERS
    adapter = ADAPTERS[provider]
    if adapter.public:
        return urlsplit(adapter.url).netloc
    endpoint = os.environ.get('IAF_LLM_ENDPOINT', '')
    return urlsplit(endpoint).netloc or None if endpoint.startswith('https://') else None


def options(enabled):
    """What the page needs to offer the call (never a credential, only whether one is set)."""
    if not enabled:
        return {'enabled': False}
    from .llm_review import ADAPTERS, MAX_RESPONSE_BYTES
    from .llm_assist import MAX_PROMPT_BYTES
    from .visual_units import MAX_IMAGES, MAX_TOTAL_BYTES
    rows = []
    for name in PROVIDERS:
        adapter = ADAPTERS[name]
        host = endpoint_host(name)
        credential = bool(os.environ.get(adapter.env_key))
        rows.append({'id': name, 'kind': 'public' if adapter.public else 'private', 'endpoint_host': host,
                     'credential': 'SET_IN_SERVER_ENVIRONMENT' if credential else 'NOT_SET',
                     'configured': bool(host) and (credential or not adapter.public),
                     'classifications': ['synthetic'] if adapter.public else ['synthetic', 'internal', 'restricted'],
                     'consent': 'allow_external' if adapter.public else 'allow_private'})
    return {'enabled': True, 'providers': rows, 'credentials': 'SERVER_ENVIRONMENT_ONLY',
            'limits': {'timeout_seconds': [1, 120], 'default_timeout_seconds': DEFAULT_TIMEOUT,
                       'max_prompt_bytes': MAX_PROMPT_BYTES, 'max_response_bytes': MAX_RESPONSE_BYTES,
                       'max_images': MAX_IMAGES, 'max_total_image_bytes': MAX_TOTAL_BYTES},
            'redirects': 'REFUSED', 'result': 'PROPOSALS_TO_VALIDATE_NOT_FACTS'}


def stored_classification(root, project):
    """Classification of the latest saved version of a design dossier of this server (``Pilot``)."""
    from .pilot import Pilot
    path = Pilot(root).project(project)
    if not (path / 'project.json').is_file():
        fail('NOT_FOUND', 'Unknown project')
    meta = read_json(path / 'project.json')
    if not isinstance(meta.get('history'), list) or not meta['history']:
        fail('PROJECT_INTEGRITY', 'Invalid project journal')
    return read_json(path / 'generations' / str(len(meta['history'])) / 'input.json')['classification']


def record_prepared(root, request, *, project=None):
    """Record, server-side, a request this server prepared (hashes and classification only, never content)."""
    from .audit_log import append
    sha = digest(request)
    if project is not None:
        stored = stored_classification(root, project)
        if stored != request['classification']:
            fail('CLASSIFICATION_MISMATCH', 'The dossier is classified ' + stored + '; the request was prepared as '
                 + request['classification'] + ' (a dossier\'s classification is changed only by creating a new dossier)')
    row = {'schema': PREPARED_SCHEMA, 'request_sha256': sha, 'operation': request['operation'],
           'classification': request['classification'],
           'classification_basis': 'STORED_DOSSIER_CLASSIFICATION' if project else 'DECLARED_BY_THE_USER_AT_PREPARATION',
           'source_sha256': (request.get('document') or {}).get('source_sha256'), 'project': project}
    folder = Path(root) / PREPARED_DIR
    if folder.is_symlink():
        fail('ASSIST_STORE', 'Invalid prepared-request store')
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    atomic_json(folder / (sha + '.json'), row)
    append(root, 'review.assist_prepare', sha[:24], operation=request['operation'], classification=request['classification'],
           classification_basis=row['classification_basis'], request_sha256=sha, project=project)
    return row


def prepared_record(root, sha):
    """The record of a request this server prepared, or None."""
    if root is None or not isinstance(sha, str) or not _SHA.fullmatch(sha):
        return None
    path = Path(root) / PREPARED_DIR / (sha + '.json')
    if not path.is_file() or path.is_symlink() or path.parent.is_symlink():
        return None
    row = read_json(path)
    if not isinstance(row, dict) or row.get('schema') != PREPARED_SCHEMA or row.get('request_sha256') != sha \
            or row.get('classification') not in CLASSIFICATIONS:
        return None
    return row


def bound_classification(root, request):
    """The classification of a call, from this server's record of the prepared request (never from the body)."""
    record = prepared_record(root, digest(request))
    if record is None:
        for other in CLASSIFICATIONS:
            if other != request['classification'] and prepared_record(root, digest({**request, 'classification': other})):
                fail('CLASSIFICATION_MISMATCH', 'This request was prepared as ' + other + '; its classification cannot be changed '
                     'for the call (prepare it again; a saved dossier keeps its classification)')
        fail('ASSIST_NOT_PREPARED', 'The server calls a model only with a request it prepared itself: prepare the prompt '
             'in the Studio first (the classification of the call is the one recorded at preparation)')
    if record['classification'] != request['classification']:
        fail('CLASSIFICATION_MISMATCH', 'The request classification differs from the one recorded at preparation')
    if record.get('project') is not None and stored_classification(root, record['project']) != record['classification']:
        fail('CLASSIFICATION_MISMATCH', 'The dossier classification differs from the one recorded at preparation')
    return record


def _in_git(root):
    root = Path(root).resolve()
    return any((p / '.git').exists() for p in [root, *root.parents])


def call(data, *, root, demonstration=False, send=None):
    """Send one prepared assistance request and return the validated proposals (see the module doc)."""
    from .audit_log import append
    from .llm_assist import MAX_PROMPT_BYTES, OPS, call_provenance, remote_response
    from .llm_review import _post
    from .review_workbench import assist_import
    send = send or _post
    if not isinstance(data, dict) or not set(data) <= FIELDS or not {'request', 'provider', 'model'} <= set(data):
        fail('REVIEW_INPUT', 'Provide the prepared request, the provider, the model and the consent fields only '
                             '(credentials are read from the server environment, never from the page)')
    for flag in CONSENT_FLAGS:
        if not isinstance(data.get(flag, False), bool):
            fail('REVIEW_INPUT', flag + ' must be a boolean')
    request, provider, model = data['request'], data['provider'], data['model']
    if not isinstance(request, dict) or request.get('schema') != 'architecture-llm-assist-request/0.1' \
            or request.get('operation') not in OPS:
        fail('REVIEW_INPUT', 'Not an assistance request')
    if request.get('classification') not in CLASSIFICATIONS:
        fail('ASSIST_CLASSIFICATION', 'Classification must be synthetic, internal or restricted')
    if len(canonical(request)) > MAX_PROMPT_BYTES:
        fail('ASSIST_LIMIT', 'Assistance request exceeds the prompt bound')
    if demonstration and request['classification'] != 'synthetic':
        fail('REVIEW_DEMO_ONLY', 'Synthetic-only preview')
    if provider not in PROVIDERS:
        fail('LLM_PROVIDER', 'Unsupported LLM provider')
    allow_external, allow_private = data.get('allow_external', False), data.get('allow_private', False)
    allow_unredacted = data.get('allow_unredacted_visuals', False)
    # One consent field per kind of provider, as on the command line: the other one is refused.
    if provider == 'private' and allow_external:
        fail('ASSIST_INPUT', 'allow_external applies to public providers; use allow_private with the private endpoint')
    if provider != 'private' and allow_private:
        fail('ASSIST_INPUT', 'allow_private applies to the private endpoint; use allow_external with a public provider')
    images = None
    if 'visuals' in request:
        from .visual_units import images_from_payload
        visuals = request['visuals']
        if not isinstance(visuals, dict) or not isinstance(visuals.get('images'), list):
            fail('ASSIST_CONTRACT', 'Invalid visual request')
        if visuals.get('unredacted_images_acknowledged') is True and not allow_unredacted:
            fail('ASSIST_VISUAL_REDACTION', 'The images of this request leave unredacted: confirm it again for this call '
                                            '(allow_unredacted_visuals)')
        images = images_from_payload(visuals['images'], data.get('images'))
    elif data.get('images') or allow_unredacted:
        fail('ASSIST_INPUT', 'Images and allow_unredacted_visuals only apply to a visual extraction request')
    prepared = bound_classification(root, request)   # review F-04: stored classification, not the request body's
    if request['classification'] != 'synthetic' and _in_git(root):
        fail('LLM_RESTRICTED_GIT', 'Internal and restricted call records cannot be written into a Git checkout')
    timeout = data.get('timeout', DEFAULT_TIMEOUT)
    host = endpoint_host(provider)
    call_id = 'call-' + secrets.token_hex(12)
    sent = []

    def tracked(url, headers, payload, timeout):
        sent.append(urlsplit(url).netloc)
        return send(url, headers, payload, timeout)
    try:
        response = remote_response(request, provider, model, allow_external=allow_external, allow_private=allow_private,
                                   timeout=timeout, send=tracked, max_output_tokens=data.get('max_output_tokens'),
                                   images=images)
    except FrameworkError as exc:
        if sent:   # the request left the machine: the attempt is recorded, without any content
            append(root, 'review.assist_call', call_id, outcome='FAILED', code=exc.code, provider=provider,
                   endpoint_host=sent[0], operation=request['operation'], classification=request['classification'],
                   request_sha256=digest(request), images=len(images or []))
        raise
    provenance = {**call_provenance(request, response, provider, model, data.get('max_output_tokens'), images),
                  'call_id': call_id, 'channel': 'STUDIO_SERVER', 'endpoint_host': sent[0] if sent else host,
                  'classification_basis': prepared['classification_basis'], 'prepared_request': 'RECORDED_BY_THIS_SERVER',
                  'consent_recorded': {flag: bool(data.get(flag, False)) for flag in CONSENT_FLAGS},
                  'called_at': datetime.now(timezone.utc).isoformat(timespec='seconds')}
    folder = Path(root) / CALLS_DIR / call_id
    folder.mkdir(mode=0o700, parents=True)
    atomic_json(folder / 'AI-RESPONSE.json', response)
    atomic_json(folder / 'CALL-PROVENANCE.json', provenance)
    append(root, 'review.assist_call', call_id, outcome='RESPONSE_VALIDATED', provider=provider,
           endpoint_host=provenance['endpoint_host'], operation=request['operation'],
           classification=request['classification'], request_sha256=provenance['request_sha256'],
           response_sha256=provenance['response_sha256'], images=len(images or []),
           image_bytes=sum(len(i['data']) for i in images or []))
    answer = assist_import({'request': request, 'response': response})
    return {**answer, 'response': response, 'call_id': call_id, 'call_provenance': provenance, 'external_call': True,
            'human_approval': 'NOT_RECORDED'}


def records(root, identifiers):
    """Call provenance records for a review being created (``llm_calls``), read from this server's own store."""
    if identifiers is None:
        return None
    if (not isinstance(identifiers, list) or len(identifiers) > MAX_CALLS_PER_REVIEW
            or any(not isinstance(i, str) or not CALL_ID.fullmatch(i) for i in identifiers)
            or len(set(identifiers)) != len(identifiers)):
        fail('REVIEW_INPUT', 'llm_calls must list at most 50 distinct call identifiers')
    rows = []
    for identifier in identifiers:
        path = Path(root) / CALLS_DIR / identifier / 'CALL-PROVENANCE.json'
        if not path.is_file() or path.is_symlink() or path.parent.is_symlink():
            fail('REVIEW_LLM_CALL', 'Unknown model call: ' + identifier)
        row = read_json(path)
        if not isinstance(row, dict) or row.get('call_id') != identifier:
            fail('REVIEW_LLM_CALL', 'Model call record does not match its identifier: ' + identifier)
        rows.append(row)
    return rows
