"""Knowledge ingestion and local retrieval for architecture reviews (v1.19, chantier 1).

Three source families are ingested into one local, versioned, source-pinned store:
neutral market references (EIP, sourced checklists), optional vendor packs (e.g. SAP ISA-M), organization knowledge
(ADRs, standards, pattern catalogues exported from Confluence or Git) and previous
IAF reviews. Entries carry provenance (issuer, version, checked_on, sha256) and
optional *reference controls* that the deterministic engine applies to a dossier
declaring an integration style: a control whose attribute is covered by no dossier
control is reported as CONTROL_NOT_ADDRESSED. Retrieval is lexical (BM25) and
dependency-free; an optional embedding index (``iaf/embeddings.py``, ADR-037) can complement it
with a hybrid ranking, none is required.

The store never grants authority: an ingested standard keeps its declared lifecycle
and is still DECLARED_NOT_AUTHENTICATED downstream.
"""
import hashlib
import html
import math
import os
import re
import unicodedata
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from urllib.error import HTTPError, URLError

from .model import ID, SHA, STR, arr, digest, fail, loads, obj, read_json, validate
from .store import atomic_json
from .assurance import scope_notice
from .i18n import tr

SCHEMA = 'knowledge-source/0.1'
INDEX_SCHEMA = 'knowledge-index/0.1'
KINDS = ['market_reference', 'vendor_reference', 'organization', 'review_history']
# Nature of a reference cited by a control (D-07). The packaged base only cites neutral
# references with known consensus; vendor and organization references come from packs the
# organization loads itself (--knowledge).
NEUTRAL_NATURES = ['standard', 'draft_standard', 'reference_book', 'reference_paper', 'community_guidance']
NATURES = NEUTRAL_NATURES + ['vendor', 'organization']
PRIORITY_BASES = ['proposed_by_iaf', 'organization']
ENTRY_TYPES = ['pattern', 'standard', 'adr', 'checklist', 'vocabulary', 'guide', 'review']
LIFECYCLES = ['unknown', 'proposed', 'declared_approved', 'superseded', 'retired']
MAX_SOURCE_BYTES = 4 * 1024 * 1024
MAX_ENTRIES = 2000
MAX_TEXT = 20000
PACKAGED = Path(__file__).parent / 'knowledge'

REQUIRED_ATTRIBUTE = obj({'attribute': ID, 'rationale': STR}, ['attribute'])
REFERENCE = obj({
    'title': STR, 'issuer': STR, 'nature': {'enum': NATURES}, 'status': STR,
    'locator': STR, 'url': STR, 'checked_on': STR, 'informative': {'type': 'boolean'},
}, ['title', 'issuer', 'nature', 'locator', 'checked_on'])
CONTROL = obj({
    'id': ID, 'title': STR, 'question': STR,
    'priority': {'enum': ['P0', 'P1', 'P2']},
    'priority_basis': {'enum': PRIORITY_BASES},
    'required_attributes': arr(REQUIRED_ATTRIBUTE, 1),
    'applies_to_styles': arr(ID, 1),
    'rationale': STR,
    'references': arr(REFERENCE),
}, ['id', 'title', 'question', 'priority', 'required_attributes', 'applies_to_styles'])
ENTRY = obj({
    'id': ID, 'type': {'enum': ENTRY_TYPES}, 'title': STR,
    'summary': STR, 'text': {'type': 'string'},
    'facets': arr(ID), 'styles': arr(ID), 'tags': arr(STR),
    'pattern_id': ID, 'locator': STR, 'url': STR,
    'lifecycle': {'enum': LIFECYCLES}, 'owner': STR, 'version': STR,
    'controls': arr(CONTROL),
    'sha256': SHA,
}, ['id', 'type', 'title', 'summary'])
SOURCE = obj({
    'schema': {'const': SCHEMA}, 'id': ID, 'kind': {'enum': KINDS},
    'issuer': STR, 'title': STR, 'version': STR, 'checked_on': STR,
    'classification': {'enum': ['synthetic', 'internal', 'restricted', 'public']},
    'reuse_limit': STR, 'url': STR, 'locator': STR,
    'entries': arr(ENTRY, 1),
}, ['schema', 'id', 'kind', 'issuer', 'title', 'version', 'checked_on',
    'classification', 'reuse_limit', 'entries'])

_TOKEN = re.compile(r'[a-z0-9][a-z0-9_.-]{1,}')
_STOP = {'the', 'and', 'for', 'with', 'that', 'this', 'les', 'des', 'une', 'est', 'pour', 'dans',
         'sur', 'par', 'pas', 'aux', 'qui', 'que', 'sont', 'from', 'into', 'when', 'then', 'are'}


def _normalize(text):
    text = unicodedata.normalize('NFKD', text)
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return text.casefold()


def tokens(text):
    return [t for t in _TOKEN.findall(_normalize(text)) if t not in _STOP]


def _check_date(value, what):
    try:
        checked = date.fromisoformat(value)
    except ValueError:
        fail('KNOWLEDGE_SOURCE', what + ' must be an ISO date')
    if checked.isoformat() != value or checked > date.today():
        fail('KNOWLEDGE_SOURCE', what + ' cannot be imprecise or in the future')


def check_source(source, packaged=False):
    """Validate a knowledge source. ``packaged`` applies the rules of the base shipped with
    IAF (D-07): neutral market references only, and every control cites at least one
    neutral, non-informative reference with a checked date and an HTTPS link."""
    validate(source, SOURCE)
    if len(source['entries']) > MAX_ENTRIES:
        fail('KNOWLEDGE_LIMIT', 'Too many entries in one knowledge source')
    _check_date(source['checked_on'], 'checked_on')
    if 'url' in source and not source['url'].startswith('https://'):
        fail('KNOWLEDGE_SOURCE', 'Source URL must use HTTPS')
    ids = [e['id'] for e in source['entries']]
    if len(set(ids)) != len(ids):
        fail('KNOWLEDGE_DUPLICATE', 'Duplicate entry id in ' + source['id'])
    control_ids = []
    for entry in source['entries']:
        if len(entry.get('text', '')) > MAX_TEXT:
            fail('KNOWLEDGE_LIMIT', 'Entry text too long: ' + entry['id'])
        if 'url' in entry and not entry['url'].startswith('https://'):
            fail('KNOWLEDGE_SOURCE', 'Entry URL must use HTTPS: ' + entry['id'])
        for control in entry.get('controls', []):
            control_ids.append(control['id'])
            attrs = [a['attribute'] for a in control['required_attributes']]
            if len(set(attrs)) != len(attrs):
                fail('KNOWLEDGE_DUPLICATE', 'Duplicate attribute in control ' + control['id'])
            for ref in control.get('references', []):
                _check_date(ref['checked_on'], 'Reference checked_on of ' + control['id'])
                if 'url' in ref and not ref['url'].startswith('https://'):
                    fail('KNOWLEDGE_SOURCE', 'Reference URL must use HTTPS: ' + control['id'])
            if packaged:
                refs = control.get('references', [])
                if not any(r['nature'] in NEUTRAL_NATURES and not r.get('informative') for r in refs):
                    fail('KNOWLEDGE_UNSOURCED', 'Packaged control without a normative neutral reference: ' + control['id'])
                if any(r['nature'] not in NEUTRAL_NATURES for r in refs):
                    fail('KNOWLEDGE_UNSOURCED', 'Packaged control cites a vendor or organization reference: ' + control['id'])
                if any('url' not in r for r in refs):
                    fail('KNOWLEDGE_UNSOURCED', 'Packaged reference without a link: ' + control['id'])
                if control.get('priority_basis') != 'proposed_by_iaf':
                    fail('KNOWLEDGE_UNSOURCED', 'Packaged priorities must be marked proposed_by_iaf: ' + control['id'])
    if packaged and source['kind'] != 'market_reference':
        fail('KNOWLEDGE_UNSOURCED', 'The packaged base only holds neutral market references: ' + source['id'])
    if packaged and any(e.get('lifecycle') == 'declared_approved' for e in source['entries']):
        fail('KNOWLEDGE_UNSOURCED', 'Packaged paraphrases cannot claim an approval: ' + source['id'])
    if len(set(control_ids)) != len(control_ids):
        fail('KNOWLEDGE_DUPLICATE', 'Duplicate control id in ' + source['id'])
    return source


class KnowledgeIndex:
    """Dependency-free BM25 index over knowledge entries plus control lookup."""

    def __init__(self, sources, facets=None, packaged_ids=()):
        self.sources = {}
        self.entries = []
        for source in sources:
            check_source(source, packaged=source['id'] in packaged_ids)
            if source['id'] in self.sources:
                fail('KNOWLEDGE_DUPLICATE', 'Duplicate knowledge source id: ' + source['id'])
            self.sources[source['id']] = source
            for entry in source['entries']:
                self.entries.append({**entry, 'source_id': source['id'], 'kind': source['kind']})
        self.facets = facets
        self._build()

    def _build(self):
        self._docs = []
        self._df = Counter()
        for entry in self.entries:
            text = ' '.join([entry['title'], entry['summary'], entry.get('text', ''),
                             ' '.join(entry.get('tags', [])), ' '.join(entry.get('facets', [])),
                             ' '.join(c['title'] + ' ' + c['question'] for c in entry.get('controls', []))])
            counts = Counter(tokens(text))
            self._docs.append(counts)
            for term in counts:
                self._df[term] += 1
        self._avg = (sum(sum(d.values()) for d in self._docs) / len(self._docs)) if self._docs else 0

    def search(self, query, k=8, kinds=None, styles=None):
        """BM25 ranking; returns entries with score and source provenance."""
        terms = tokens(query)
        if not terms:
            return []
        n = len(self._docs)
        results = []
        for entry, counts in zip(self.entries, self._docs):
            if kinds and entry['kind'] not in kinds:
                continue
            if styles and not set(entry.get('styles', [])).intersection(styles):
                continue
            length = sum(counts.values()) or 1
            score = 0.0
            for term in terms:
                tf = counts.get(term, 0)
                if not tf:
                    continue
                idf = math.log(1 + (n - self._df[term] + 0.5) / (self._df[term] + 0.5))
                score += idf * (tf * 2.2) / (tf + 1.2 * (0.25 + 0.75 * length / (self._avg or 1)))
            if score > 0:
                results.append((score, entry))
        results.sort(key=lambda x: (-x[0], x[1]['id']))
        return [self.hit(e, round(s, 4)) for s, e in results[:k]]

    def hit(self, e, score):
        """Search-result view of an entry (shared by the lexical and the hybrid search)."""
        return {'score': score, 'entry_id': e['id'], 'source_id': e['source_id'],
                'type': e['type'], 'title': e['title'], 'summary': e['summary'],
                'url': e.get('url') or self.sources[e['source_id']].get('url'),
                'locator': e.get('locator') or self.sources[e['source_id']].get('locator'),
                'lifecycle': e.get('lifecycle', 'unknown')}

    def terms_of(self, source_id, entry_id):
        """Set of BM25 terms of one entry (used to detect an exact keyword hit), or an empty set."""
        for entry, counts in zip(self.entries, self._docs):
            if entry['source_id'] == source_id and entry['id'] == entry_id:
                return set(counts)
        return set()

    def entry(self, entry_id):
        for entry in self.entries:
            if entry['id'] == entry_id:
                return entry
        return None

    def controls_for_style(self, style_id):
        rows = []
        for entry in self.entries:
            for control in entry.get('controls', []):
                if style_id in control['applies_to_styles']:
                    rows.append({**control, 'entry_id': entry['id'], 'source_id': entry['source_id'],
                                 'source_kind': entry['kind'],
                                 'lifecycle': entry.get('lifecycle', 'unknown'),
                                 'url': entry.get('url') or self.sources[entry['source_id']].get('url')})
        rows.sort(key=lambda r: ({'P0': 0, 'P1': 1, 'P2': 2}[r['priority']], r['id']))
        return rows

    def manifest(self):
        return {'schema': INDEX_SCHEMA, 'sources': {sid: {'kind': s['kind'], 'issuer': s['issuer'],
                 'version': s['version'], 'checked_on': s['checked_on'], 'classification': s['classification'],
                 'entries': len(s['entries']), 'sha256': digest(s)} for sid, s in sorted(self.sources.items())},
                'entries': len(self.entries), 'controls': sum(len(e.get('controls', [])) for e in self.entries)}


def _canonical_attribute(attribute, facets):
    if facets is None:
        return attribute
    return facets.canonical(attribute)


def reference_control_coverage(index, style_id, assessment_controls, facets=None):
    """Compare reference controls of a style with the dossier's own controls.

    A reference control is ADDRESSED when at least one dossier control requires a fact
    whose attribute normalizes to the same canonical attribute; otherwise it is
    CONTROL_NOT_ADDRESSED. Coverage is about *presence of a control*, never about the
    quality of the answer: it tells the architect what the dossier does not ask.
    """
    reference = index.controls_for_style(style_id)
    covered = defaultdict(list)
    for control in assessment_controls:
        for fact in control['required_facts']:
            covered[_canonical_attribute(fact['attribute'], facets)].append(control['id'])
    rows = []
    for control in reference:
        hits = {}
        for wanted in control['required_attributes']:
            canonical = _canonical_attribute(wanted['attribute'], facets)
            if covered.get(canonical):
                hits[wanted['attribute']] = sorted(set(covered[canonical]))
        status = 'ADDRESSED' if len(hits) == len(control['required_attributes']) else (
            'PARTIALLY_ADDRESSED' if hits else 'CONTROL_NOT_ADDRESSED')
        rows.append({'reference_control_id': control['id'], 'title': control['title'],
                     'question': control['question'], 'priority': control['priority'],
                     'required_attributes': [a['attribute'] for a in control['required_attributes']],
                     'addressed_by': hits, 'status': status,
                     'source_id': control['source_id'], 'entry_id': control['entry_id'],
                     'source_lifecycle': control['lifecycle'], 'url': control.get('url'),
                     'source_kind': control['source_kind'],
                     'priority_basis': control.get('priority_basis', 'organization' if control['source_kind'] == 'organization' else 'unknown'),
                     'references': control.get('references', []),
                     'rationale': control.get('rationale'), 'human_decision_required': True})
    summary = Counter(r['status'] for r in rows)
    return {'schema': 'reference-control-coverage/0.1', 'style': style_id,
            'knowledge_manifest': index.manifest(), 'rows': rows,
            'summary': {'reference_controls': len(rows), 'addressed': summary['ADDRESSED'],
                        'partially_addressed': summary['PARTIALLY_ADDRESSED'],
                        'not_addressed': summary['CONTROL_NOT_ADDRESSED'],
                        'not_addressed_p0_p1': sum(1 for r in rows if r['status'] == 'CONTROL_NOT_ADDRESSED'
                                                   and r['priority'] in ('P0', 'P1'))},
            'meaning': 'A missing control means the dossier does not ask the question; it is not a violation.'}


_NATURE_LABEL = {'standard': 'standard', 'draft_standard': 'draft standard', 'reference_book': 'book',
                 'reference_paper': 'paper', 'community_guidance': 'community guidance',
                 'vendor': 'vendor', 'organization': 'organization'}


def _references_cell(row):
    refs = row.get('references') or []
    if not refs:
        return tr('{source} (no reference cited)').format(source=row['source_id'])
    return '; '.join(r['title'] + ', ' + r['locator'] + ' [' + tr(_NATURE_LABEL[r['nature']])
                     + (', ' + tr('informative') if r.get('informative') else '') + ']' for r in refs)


# What the reader sees; the recorded status does not change. "Addressed" read as an answer: only the question is raised.
_STATUS_LABEL = {'ADDRESSED': 'question raised', 'PARTIALLY_ADDRESSED': 'question raised in part',
                 'CONTROL_NOT_ADDRESSED': 'question not raised (CONTROL_NOT_ADDRESSED)'}


def render_coverage(result):
    def safe(x):
        return str(x).replace('|', '\\|').replace('\n', ' ')
    summary = result['summary']
    lines = ['# ' + tr('IAF — Reference controls not addressed by the dossier'), '', scope_notice(), '',
             tr('Declared style: `{style}`. Reference controls: **{total}**; question raised: {addressed}; '
                'in part: {partial}; **not raised: {not_addressed}** (of which P0/P1: {p0_p1}).').format(
                 style=result['style'], total=summary['reference_controls'], addressed=summary['addressed'],
                 partial=summary['partially_addressed'], not_addressed=summary['not_addressed'],
                 p0_p1=summary['not_addressed_p0_p1']), '',
             tr('A control not addressed means the dossier **does not ask the question**; it is neither a violation nor compliance.'),
             tr('Ingested sources keep their declared status; none is authenticated by this report.'), '',
             tr('“Proposed by IAF” priority: a choice made by IAF, no source sets a priority; the organization overrides it in its pack.'), '',
             tr('| Reference control | Priority | Status | Expected attributes | Covered by | References |'),
             '|---|---|---|---|---|---|']
    for r in result['rows']:
        lines.append('| ' + ' | '.join(safe(x) for x in (
            r['reference_control_id'] + ' — ' + r['title'],
            r['priority'] + (' (' + tr('proposed by IAF') + ')' if r['priority_basis'] == 'proposed_by_iaf' else ''), tr(_STATUS_LABEL[r['status']]),
            ', '.join(r['required_attributes']),
            ', '.join(sorted({c for v in r['addressed_by'].values() for c in v})) or '—',
            _references_cell(r))) + ' |')
    lines += ['', '## ' + tr('Questions to investigate'), '']
    for r in result['rows']:
        if r['status'] != 'ADDRESSED':
            lines.append(f"- **{safe(r['reference_control_id'])}** ({r['priority']}): {safe(r['question'])}"
                         + (f" — {safe(r['rationale'])}" if r.get('rationale') else '')
                         + ''.join(f"\n  - {safe(ref['title'])}, {safe(ref['locator'])}" + (f" — {ref['url']}" if ref.get('url') else '')
                                   for ref in r.get('references', [])))
    lines += ['', '## ' + tr('Knowledge provenance'), '']
    for sid, meta in result['knowledge_manifest']['sources'].items():
        lines.append('- `' + sid + '` — ' + tr('{issuer}, version {version}, checked on {checked_on}, classification '
                                               '{classification}, {entries} entries, SHA-256 `{sha256}`').format(
            issuer=safe(meta['issuer']), version=safe(meta['version']), checked_on=meta['checked_on'],
            classification=meta['classification'], entries=meta['entries'], sha256=meta['sha256']))
    return '\n'.join(lines) + '\n'


# ---------------------------------------------------------------- ingestion

def load_sources(paths):
    sources = []
    for path in paths:
        path = Path(path)
        files = sorted(path.glob('*.json')) if path.is_dir() else [path]
        for file in files:
            if file.name == 'INDEX.json':
                continue
            if file.stat().st_size > MAX_SOURCE_BYTES:
                fail('KNOWLEDGE_LIMIT', 'Knowledge source too large: ' + file.name)
            data = read_json(file)
            if isinstance(data, dict) and data.get('schema') == SCHEMA:
                sources.append(data)
    return sources


def load_index(knowledge_dirs=None, include_packaged=True, facets=None):
    paths = []
    if include_packaged:
        paths.append(PACKAGED)
    paths.extend(knowledge_dirs or [])
    sources = load_sources(paths)
    if not sources:
        fail('KNOWLEDGE_EMPTY', 'No knowledge source found')
    packaged_ids = {s['id'] for s in load_sources([PACKAGED])} if include_packaged else set()
    return KnowledgeIndex(sources, facets, packaged_ids=packaged_ids)


_FRONT = re.compile(r'\A---\s*\n(.*?)\n---\s*\n', re.S)
_HEADING = re.compile(r'^#\s+(.+)$', re.M)
_META_KEYS = {'issuer', 'version', 'lifecycle', 'owner', 'approval', 'approved_on', 'type',
              'styles', 'facets', 'tags', 'url', 'locator', 'id', 'title'}


def _front_matter(text):
    match = _FRONT.match(text)
    meta = {}
    if not match:
        return meta, text
    for line in match.group(1).splitlines():
        if ':' not in line:
            continue
        key, value = line.split(':', 1)
        key, value = key.strip().lower(), value.strip()
        if key in _META_KEYS:
            if key in ('styles', 'facets', 'tags'):
                value = [v.strip() for v in value.strip('[]').split(',') if v.strip()]
            meta[key] = value
    return meta, text[match.end():]


def _slug(text):
    slug = re.sub(r'[^A-Za-z0-9_.-]+', '-', _normalize(text)).strip('-')
    return (slug or 'entry')[:96]


def ingest_markdown(directory, *, source_id, issuer, kind='organization', classification='internal',
                    version='working-copy', reuse_limit='Internal document; reuse subject to its owner.',
                    default_type='standard', checked_on=None):
    """Turn a folder of Markdown/HTML pages (Confluence or Git export) into a knowledge source.

    Each page becomes one entry with SHA-256 of its bytes, title from front matter or first
    heading, lifecycle/owner/version read from front matter when present (never inferred).
    """
    root = Path(directory)
    if not root.is_dir():
        fail('KNOWLEDGE_SOURCE', 'Markdown directory not found')
    entries = []
    for file in sorted([*root.rglob('*.md'), *root.rglob('*.markdown'), *root.rglob('*.html')]):
        if file.stat().st_size > MAX_SOURCE_BYTES or len(entries) >= MAX_ENTRIES:
            fail('KNOWLEDGE_LIMIT', 'Page too large or too many pages: ' + file.name)
        raw = file.read_bytes()
        text = raw.decode('utf-8', errors='replace')
        if file.suffix == '.html':
            text = html.unescape(re.sub(r'<[^>]+>', ' ', text))
        meta, body = _front_matter(text)
        heading = _HEADING.search(body)
        title = meta.get('title') or (heading.group(1).strip() if heading else file.stem)
        entry = {'id': _slug(meta.get('id') or file.relative_to(root).as_posix()),
                 'type': meta.get('type', default_type) if meta.get('type') in ENTRY_TYPES else default_type,
                 'title': title[:500], 'summary': ' '.join(body.split())[:600] or title,
                 'text': ' '.join(body.split())[:MAX_TEXT], 'locator': file.relative_to(root).as_posix(),
                 'lifecycle': meta.get('lifecycle', 'unknown') if meta.get('lifecycle') in LIFECYCLES else 'unknown',
                 'sha256': hashlib.sha256(raw).hexdigest(), 'tags': meta.get('tags', [])}
        for key in ('owner', 'version', 'url'):
            if meta.get(key):
                entry[key] = meta[key]
        if meta.get('styles'):
            entry['styles'] = [_slug(s) for s in meta['styles']]
        if meta.get('facets'):
            entry['facets'] = [_slug(s) for s in meta['facets']]
        entries.append(entry)
    if not entries:
        fail('KNOWLEDGE_EMPTY', 'No Markdown or HTML page found')
    source = {'schema': SCHEMA, 'id': source_id, 'kind': kind, 'issuer': issuer,
              'title': 'Pages imported from ' + root.name, 'version': version,
              'checked_on': checked_on or date.today().isoformat(), 'classification': classification,
              'reuse_limit': reuse_limit, 'locator': str(root), 'entries': entries}
    return check_source(source)


def ingest_reviews(workbench_root, *, source_id='iaf-reviews', classification='internal'):
    """Index previous workbench reviews as review_history entries (findings and decisions)."""
    root = Path(workbench_root)
    entries = []
    for result in sorted([*root.glob('dossiers/r-*/reports/result.json'), *root.glob('review-workbench/r-*/reports/result.json')]) or sorted(root.glob('*/result.json')):
        data = read_json(result)
        if not isinstance(data, dict) or data.get('schema') != 'architecture-decision-evaluation-result/0.1':
            continue
        risks = data.get('risks', [])
        text = ' '.join([data.get('title', ''), ' '.join(r['criterion_id'] + ' ' + r['issue'] for r in risks),
                         ' '.join(c.get('question', '') for c in data.get('criteria', []))])
        entries.append({'id': _slug(data['id']), 'type': 'review', 'title': data.get('title', data['id'])[:500],
                        'summary': f"Status {data.get('status')}; {len(risks)} risks; candidate {data.get('candidate')}",
                        'text': text[:MAX_TEXT], 'locator': result.relative_to(root).as_posix(),
                        'sha256': digest(data), 'tags': ['review', str(data.get('classification'))],
                        'lifecycle': 'unknown'})
    if not entries:
        fail('KNOWLEDGE_EMPTY', 'No previous review result found under ' + str(root))
    source = {'schema': SCHEMA, 'id': source_id, 'kind': 'review_history', 'issuer': 'IAF local workbench',
              'title': 'Previous IAF reviews', 'version': date.today().isoformat(),
              'checked_on': date.today().isoformat(), 'classification': classification,
              'reuse_limit': 'Local review history; decisions remain those recorded by humans.', 'entries': entries}
    return check_source(source)


def _http_json(url, headers, timeout=30):
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    request = urllib.request.Request(url, headers=headers, method='GET')
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=timeout) as response:
            raw = response.read(MAX_SOURCE_BYTES + 1)
    except (HTTPError, URLError, TimeoutError, OSError):
        fail('KNOWLEDGE_REMOTE', 'Confluence request failed (no credential included in this message)')
    if len(raw) > MAX_SOURCE_BYTES:
        fail('KNOWLEDGE_LIMIT', 'Confluence response too large')
    return loads(raw.decode('utf-8'))


def ingest_confluence(base_url, space_key, *, source_id, issuer, classification='internal', label=None,
                      limit=200, fetch=_http_json, token_env='IAF_CONFLUENCE_TOKEN'):
    """Import pages of a Confluence space (REST API v1 `content` with body.storage) as entries.

    Authentication: bearer token from the environment (never a parameter, never logged).
    Pages keep their version number and last-modified date; lifecycle is NOT inferred from
    labels unless a label `lifecycle:<value>` is present.
    """
    if not base_url.startswith('https://'):
        fail('KNOWLEDGE_SOURCE', 'Confluence base URL must use HTTPS')
    token = os.environ.get(token_env)
    if not token:
        fail('KNOWLEDGE_CREDENTIAL', 'Confluence token missing from environment: ' + token_env)
    headers = {'Authorization': 'Bearer ' + token, 'Accept': 'application/json'}
    query = {'spaceKey': space_key, 'limit': str(min(limit, 200)), 'expand': 'body.storage,version,metadata.labels'}
    if label:
        query['label'] = label
    body = fetch(base_url.rstrip('/') + '/rest/api/content?' + urllib.parse.urlencode(query), headers)
    entries = []
    for page in body.get('results', []) if isinstance(body, dict) else []:
        storage = ((page.get('body') or {}).get('storage') or {}).get('value', '')
        text = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', storage)).split())
        labels = [x.get('name', '') for x in ((page.get('metadata') or {}).get('labels') or {}).get('results', [])]
        lifecycle = next((l.split(':', 1)[1] for l in labels if l.startswith('lifecycle:')), 'unknown')
        entry = {'id': _slug('confluence-' + str(page.get('id'))), 'type': 'adr' if 'adr' in labels else 'standard',
                 'title': str(page.get('title', page.get('id')))[:500], 'summary': text[:600] or str(page.get('title')),
                 'text': text[:MAX_TEXT], 'locator': 'confluence:' + space_key + ':' + str(page.get('id')),
                 'version': str((page.get('version') or {}).get('number', 'unknown')),
                 'lifecycle': lifecycle if lifecycle in LIFECYCLES else 'unknown',
                 'sha256': hashlib.sha256(storage.encode('utf-8')).hexdigest(), 'tags': labels}
        link = ((page.get('_links') or {}).get('webui'))
        if link:
            entry['url'] = base_url.rstrip('/') + link
        entries.append(entry)
    if not entries:
        fail('KNOWLEDGE_EMPTY', 'No Confluence page returned for space ' + space_key)
    source = {'schema': SCHEMA, 'id': source_id, 'kind': 'organization', 'issuer': issuer,
              'title': 'Confluence ' + space_key, 'version': date.today().isoformat(),
              'checked_on': date.today().isoformat(), 'classification': classification,
              'reuse_limit': 'Organization pages; authority is declared by their owners, not by this import.',
              'url': base_url, 'locator': 'space:' + space_key, 'entries': entries}
    return check_source(source)


def write_source(source, output_dir):
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    target = output / (source['id'] + '.json')
    atomic_json(target, source)
    manifest_path = output / 'INDEX.json'
    manifest = read_json(manifest_path) if manifest_path.exists() else {'schema': INDEX_SCHEMA, 'sources': {}}
    manifest['sources'][source['id']] = {'file': target.name, 'sha256': digest(source), 'kind': source['kind'],
                                         'entries': len(source['entries']), 'checked_on': source['checked_on']}
    atomic_json(manifest_path, manifest)
    return {'output': str(target), 'source_id': source['id'], 'entries': len(source['entries']),
            'sha256': digest(source), 'authority': 'DECLARED_NOT_AUTHENTICATED'}


def packaged_sources():
    return load_sources([PACKAGED])
