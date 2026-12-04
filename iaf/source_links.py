"""Import a source document from a link (v1.31): a Confluence page or an HTTPS URL, opt-in and per download.

IAF makes no network call by default. A download happens only when

- the application was started with ``iaf app --allow-downloads`` (or the CLI is given ``--allow-download``), and
- the request carries a consent for *this* download: the host and the classification shown to the user, confirmed.

Rules: HTTPS only, no credentials in the URL, no cookies; a generic URL is fetched without any credential, a
Confluence page with the bearer token of the server environment (``IAF_CONFLUENCE_TOKEN``, as ``knowledge-import
--confluence``) and only from the server-configured site (``IAF_CONFLUENCE_URL``): the browser never supplies or sees
the token, and cannot send it elsewhere. Redirects are followed only on the same host (at most 3); a redirect to
another host is refused with its target, for an explicit new consent. Size limit, timeout, and the announced media
type must agree with the type detected from the content (``iaf.documents``). The downloaded bytes are pinned by
SHA-256; the URL, the time, the host and the consent are recorded under ``<root>/downloads/<id>`` and in the audit
log, and copied into the review or design dossier that uses the document.
"""
import html
import json
import os
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlsplit
import hashlib

from .model import fail, read_json
from .store import atomic_json

MAX_DOWNLOAD_BYTES = 8 * 1024 * 1024
DEFAULT_TIMEOUT = 30
MAX_REDIRECTS = 3
DOWNLOADS_DIR = 'downloads'
DOWNLOAD_ID = re.compile(r'^dl-[0-9a-f]{24}$')
CONFLUENCE_TOKEN_ENV = 'IAF_CONFLUENCE_TOKEN'     # same variable as knowledge.ingest_confluence
CONFLUENCE_URL_ENV = 'IAF_CONFLUENCE_URL'
CLASSIFICATIONS = ('synthetic', 'internal', 'restricted')
_PAGE_ID = re.compile(r'^[0-9]{1,20}$')
_OCTET = ('application/octet-stream', 'binary/octet-stream', 'application/x-download')


def _https(url, what='URL'):
    if not isinstance(url, str) or len(url) > 2000 or any(ord(c) < 33 for c in url):
        fail('LINK_URL', 'Give one ' + what + ' of at most 2000 characters, without spaces')
    parts = urlsplit(url)
    if parts.scheme != 'https' or not parts.hostname:
        fail('LINK_URL', 'Only https:// links are downloaded')
    if parts.username or parts.password:
        fail('LINK_URL', 'Credentials in a URL are refused; a Confluence token comes from the server environment only')
    return parts


def confluence_site(environ=None):
    """The Confluence site configured on the server (``IAF_CONFLUENCE_URL``), or None."""
    environ = os.environ if environ is None else environ
    base = environ.get(CONFLUENCE_URL_ENV)
    if not base:
        return None
    parts = _https(base.rstrip('/'), 'Confluence site URL')
    return {'base_url': base.rstrip('/'), 'host': parts.hostname.lower(),
            'token_configured': bool(environ.get(CONFLUENCE_TOKEN_ENV))}


def _page_id(value):
    """A Confluence page id, or the id taken from a page URL (``.../pages/<id>/...`` or ``?pageId=<id>``)."""
    if isinstance(value, str) and _PAGE_ID.fullmatch(value):
        return value
    if isinstance(value, str):
        match = re.search(r'/pages/([0-9]{1,20})(?:/|$)', value) or re.search(r'[?&]pageId=([0-9]{1,20})\b', value)
        if match:
            return match.group(1)
    fail('LINK_URL', 'Give a Confluence page id or a page URL that contains it')


def plan(data, environ=None):
    """What a download would do, without any network call: the host and the kind, for the consent."""
    if not isinstance(data, dict) or set(data) - {'url', 'confluence_page', 'classification', 'consent'}:
        fail('LINK_INPUT', 'Provide url or confluence_page, the classification and the consent')
    if ('url' in data) == ('confluence_page' in data):
        fail('LINK_INPUT', 'Provide exactly one of url and confluence_page')
    if data.get('classification') not in CLASSIFICATIONS:
        fail('LINK_INPUT', 'Classification must be synthetic, internal or restricted')
    if 'url' in data:
        parts = _https(data['url'])
        return {'kind': 'url', 'url': data['url'], 'host': parts.hostname.lower(), 'classification': data['classification'],
                'credentials': 'NONE'}
    site = confluence_site(environ)
    if site is None:
        fail('LINK_CONFLUENCE', 'No Confluence site is configured on the server (' + CONFLUENCE_URL_ENV + ')')
    if not site['token_configured']:
        fail('KNOWLEDGE_CREDENTIAL', 'Confluence token missing from environment: ' + CONFLUENCE_TOKEN_ENV)
    value = data['confluence_page']
    if isinstance(value, str) and value.startswith('https://'):
        host = _https(value).hostname.lower()
        if host != site['host']:
            fail('LINK_CONFLUENCE', 'The page is not on the configured Confluence site')
    page = _page_id(value)
    url = site['base_url'] + '/rest/api/content/' + quote(page) + '?expand=body.storage,version'
    return {'kind': 'confluence', 'page_id': page, 'url': url, 'host': site['host'], 'classification': data['classification'],
            'credentials': 'SERVER_ENVIRONMENT_TOKEN'}


def _transport(url, headers, timeout):
    """Default HTTPS GET: no redirect following (handled by the caller), no cookie jar, bounded read."""
    import urllib.request
    from urllib.error import HTTPError, URLError

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    opener = urllib.request.build_opener(NoRedirect)
    request = urllib.request.Request(url, headers=headers, method='GET')
    try:
        with opener.open(request, timeout=timeout) as response:
            body = response.read(MAX_DOWNLOAD_BYTES + 1)
            return response.status, {k.lower(): v for k, v in response.headers.items()}, body
    except HTTPError as exc:
        return exc.code, {k.lower(): v for k, v in (exc.headers or {}).items()}, b''
    except (URLError, TimeoutError, OSError):
        fail('LINK_REMOTE', 'The download failed (no credential is included in this message)')


def _get(url, headers, timeout, send):
    """GET with same-host redirects only. Returns (final URL, headers, body, redirects)."""
    host = urlsplit(url).hostname.lower()
    redirects = []
    for _ in range(MAX_REDIRECTS + 1):
        status, answer, body = send(url, headers, timeout)
        if status in (301, 302, 303, 307, 308):
            location = answer.get('location', '')
            target = location if location.startswith('https://') else None
            if location.startswith('/') and not location.startswith('//'):
                parts = urlsplit(url)
                target = parts.scheme + '://' + parts.netloc + location
            if not target:
                fail('LINK_REDIRECT', 'Redirect to a non-HTTPS or unreadable location refused')
            new_host = urlsplit(target).hostname or ''
            if new_host.lower() != host:
                fail('LINK_REDIRECT', 'Redirect to another host refused (' + new_host[:200] + '): import that link explicitly')
            redirects.append(target)
            url = target
            continue
        if status != 200:
            fail('LINK_REMOTE', 'The server answered HTTP ' + str(status))
        if len(body) > MAX_DOWNLOAD_BYTES:
            fail('LINK_LIMIT', 'The document exceeds the download limit of 8 MiB')
        return url, answer, body, redirects
    fail('LINK_REDIRECT', 'Too many redirects')


def _media_type(headers):
    return (headers.get('content-type') or '').split(';')[0].strip().lower()


def _typed(body, media_type, path_name):
    """(type, file name): the type comes from the content; the announced media type must agree with it."""
    from .documents import EXTENSIONS, MEDIA_TYPES, TEXT_TYPES, _looks_like_html, decode_text, detect
    detected = detect(body)
    if detected in (None, 'legacy-office'):
        fail('LINK_TYPE', 'The downloaded content is not a supported document')
    suffix = Path(path_name).suffix.lower()
    if detected == 'text':
        if media_type in MEDIA_TYPES['html']:
            kind = 'html'
        elif media_type in ('text/markdown', 'text/x-markdown') or (EXTENSIONS.get(suffix) == 'md'):
            kind = 'md'
        elif EXTENSIONS.get(suffix) == 'html' and _looks_like_html(decode_text(body)[0]):
            kind = 'html'
        else:
            kind = 'txt'
        if kind == 'html' and not _looks_like_html(decode_text(body)[0]):
            fail('LINK_TYPE', 'Announced as HTML, but the content is not HTML markup')
    else:
        kind = detected
    allowed = MEDIA_TYPES[kind] + (_OCTET if kind not in TEXT_TYPES else ())
    if media_type and media_type not in allowed:
        fail('LINK_TYPE', 'The announced media type (' + media_type[:80] + ') does not match the content (' + kind + ')')
    base = re.sub(r'[^A-Za-z0-9_.-]', '-', Path(path_name).stem)[:80].strip('.-') or 'download'
    return kind, base + '.' + kind


def _in_git(root):
    root = Path(root).resolve()
    return any((p / '.git').exists() for p in [root, *root.parents])


def fetch(data, *, root, send=None, environ=None, channel='STUDIO_SERVER', timeout=DEFAULT_TIMEOUT):
    """Download one consented document. Returns {'source': {name, content_base64}, 'download': provenance}."""
    import base64
    from .audit_log import append
    from .documents import read
    environ = os.environ if environ is None else environ
    planned = plan(data, environ)
    consent = data.get('consent')
    if (not isinstance(consent, dict) or set(consent) != {'host', 'classification', 'confirmed'} or consent['confirmed'] is not True
            or consent['host'] != planned['host'] or consent['classification'] != planned['classification']):
        fail('LINK_CONSENT', 'Confirm this download explicitly: consent must name its host and classification')
    if planned['classification'] != 'synthetic' and _in_git(root):
        fail('LINK_RESTRICTED_GIT', 'Internal and restricted download records cannot be written into a Git checkout')
    send = send or _transport
    if planned['kind'] == 'confluence':
        headers = {'Authorization': 'Bearer ' + environ[CONFLUENCE_TOKEN_ENV], 'Accept': 'application/json'}
    else:
        headers = {'Accept': '*/*', 'User-Agent': 'IAF-local'}
    download_id = 'dl-' + secrets.token_hex(12)
    try:
        final_url, answer, body, redirects = _get(planned['url'], headers, timeout, send)
        if planned['kind'] == 'confluence':
            try:
                page = json.loads(body.decode('utf-8'))
            except (UnicodeError, ValueError):
                fail('LINK_REMOTE', 'Confluence did not answer with a page')
            storage = (((page.get('body') or {}).get('storage') or {}).get('value')) if isinstance(page, dict) else None
            if not isinstance(storage, str):
                fail('LINK_REMOTE', 'Confluence did not answer with a page body')
            title = str(page.get('title') or planned['page_id'])[:500]
            body = ('<!DOCTYPE html><html><head><meta charset="utf-8"><title>' + html.escape(title) + '</title></head><body><h1>'
                    + html.escape(title) + '</h1>' + storage + '</body></html>').encode('utf-8')
            if len(body) > MAX_DOWNLOAD_BYTES:
                fail('LINK_LIMIT', 'The page exceeds the download limit of 8 MiB')
            kind, name = 'html', 'confluence-' + planned['page_id'] + '.html'
            version = str((page.get('version') or {}).get('number', 'unknown'))
        else:
            kind, name = _typed(body, _media_type(answer), urlsplit(final_url).path.rsplit('/', 1)[-1] or 'download')
            version = None
        if kind in ('eml', 'msg'):
            # Review F-01: the email is kept without its Bcc, removed before it is recorded, hashed or returned.
            from .email_documents import without_bcc
            body = without_bcc(body)[0]
        read(body, kind)   # the document must be readable by the intake before anything is recorded
    except Exception as exc:  # noqa: BLE001 - recorded, then re-raised unchanged
        code = getattr(exc, 'code', type(exc).__name__)
        append(root, 'source.download', download_id, outcome='FAILED', code=str(code), host=planned['host'],
               link_kind=planned['kind'], classification=planned['classification'], channel=channel)
        raise
    record = {'schema': 'source-download/0.1', 'download_id': download_id, 'kind': planned['kind'],
              'url': planned['url'] if planned['kind'] == 'url' else planned['url'].split('?', 1)[0],
              'final_url': final_url if planned['kind'] == 'url' else None, 'redirects': redirects,
              'host': planned['host'], 'classification': planned['classification'],
              'credentials': planned['credentials'], 'consent': dict(consent), 'channel': channel,
              'fetched_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
              'sha256': hashlib.sha256(body).hexdigest(), 'bytes': len(body), 'media_type': _media_type(answer) or None,
              'detected_type': kind, 'name': name, 'interpretation': 'NOT_PERFORMED'}
    if planned['kind'] == 'confluence':
        record['page_id'] = planned['page_id']
        record['page_version'] = version
    folder = Path(root) / DOWNLOADS_DIR / download_id
    folder.mkdir(mode=0o700, parents=True)
    atomic_json(folder / 'DOWNLOAD-PROVENANCE.json', record)
    append(root, 'source.download', download_id, outcome='DOWNLOADED', host=planned['host'], link_kind=planned['kind'],
           classification=planned['classification'], sha256=record['sha256'], bytes=len(body), detected_type=kind,
           channel=channel)
    return {'source': {'name': name, 'content_base64': base64.b64encode(body).decode('ascii')}, 'download': record}


def record_for(root, download_id, sha256):
    """The provenance of a download made by this server, checked against the bytes it is said to be."""
    if not isinstance(download_id, str) or not DOWNLOAD_ID.fullmatch(download_id):
        fail('LINK_RECORD', 'Unknown download')
    path = Path(root) / DOWNLOADS_DIR / download_id / 'DOWNLOAD-PROVENANCE.json'
    if not path.is_file() or path.is_symlink() or path.parent.is_symlink():
        fail('LINK_RECORD', 'Unknown download: ' + download_id)
    record = read_json(path)
    if not isinstance(record, dict) or record.get('download_id') != download_id:
        fail('LINK_RECORD', 'Download record does not match its identifier')
    if record.get('sha256') != sha256:
        fail('LINK_RECORD', 'The document differs from the downloaded bytes (SHA-256)')
    return record
