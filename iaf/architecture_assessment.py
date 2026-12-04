"""Offline architecture evidence assessment for PowerPoint General Designs.

It verifies citations and reconciles explicitly scoped, human-curated claims.
It does not infer business facts from prose, validate architecture automatically,
or grant authority to a policy/reference. Suitable for restricted local dossiers.
"""
import hashlib
import posixpath
import re
import unicodedata
from collections import defaultdict
from datetime import date
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from . import __version__
from .model import digest, fail, read_json
from .store import atomic_json
from .assurance import scope_notice
from .i18n import tr

_ID = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,95}$')
_SLIDE = re.compile(r'ppt/slides/slide([1-9][0-9]*)\.xml$')
_SHA = re.compile(r'^[a-f0-9]{64}$')
_XML_TEXT = '{http://schemas.openxmlformats.org/drawingml/2006/main}t'
_MAX_SOURCE_BYTES = 30 * 1024 * 1024
_MAX_XML_BYTES = 8 * 1024 * 1024
_MAX_MEMBERS = 3000
_MAX_TOTAL_XML_BYTES = 80 * 1024 * 1024
_MAX_ASSESSMENT_BYTES = 2 * 1024 * 1024
_SCOPE_FIELDS = {'phase', 'flow', 'boundary', 'country', 'system', 'environment'}  # unified scope (v1.19)
_ALLOWED = {'synthetic', 'internal', 'restricted'}
_PRIORITY = {'P0', 'P1', 'P2'}
LOCATION_KEYS = ('slide', 'page', 'section', 'block', 'sheet', 'part')   # v1.31: one per evidence item (v1.32: part)
_CELL = re.compile(r'^[A-Z]{1,3}[1-9][0-9]{0,6}$')


def _exact(value, required, optional=()):
    return isinstance(value, dict) and set(required) <= value.keys() and not (value.keys() - set(required) - set(optional))


def _string(value):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= 2000


def _id(value):
    return isinstance(value, str) and bool(_ID.fullmatch(value))


def _unique(rows, field):
    keys = [row[field] for row in rows]
    if len(keys) != len(set(keys)):
        fail('ASSESSMENT_DUPLICATE', 'Duplicate ' + field)


def _scope(value):
    return (_exact(value, ('phase', 'flow', 'boundary'), ('country', 'system', 'environment'))
            and all(_id(x) for x in value.values()))


def _fact_key(claim):
    return (claim['subject'], claim['attribute'], tuple(sorted(claim['scope'].items())))


def _normalize(text):
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split())


def _loose(text):
    """Identifier normalisation used only to *signal* near-duplicate fact keys (never to merge them)."""
    return _normalize(str(text)).replace('-', '_').replace(' ', '_')


def _loose_key(key):
    return (_loose(key[0]), _loose(key[1]), tuple((_loose(k), _loose(v)) for k, v in key[2]))


def _single(text):
    return str(text).replace('\r', ' ').replace('\n', ' ').replace('|', '\\|')


def validate_assessment(data):
    """Closed input contract; no implicit source assumptions or approvers."""
    if not _exact(data, ('schema', 'id', 'title', 'classification', 'source_sha256',
                         'claims', 'controls', 'reconciliations'), ('notes',)):
        fail('ASSESSMENT_SCHEMA', 'Required fields missing or unknown fields present')
    if (data['schema'] != 'architecture-assessment/0.1' or not _id(data['id'])
            or not _string(data['title']) or not isinstance(data['classification'], str) or data['classification'] not in _ALLOWED
            or not isinstance(data['source_sha256'], str)
            or not _SHA.fullmatch(data['source_sha256'])):
        fail('ASSESSMENT_SCHEMA', 'Invalid schema, id, classification, title or source fingerprint')
    if 'notes' in data and not isinstance(data['notes'], str):
        fail('ASSESSMENT_SCHEMA', 'Notes must be text')
    for key, limit in (('claims', 250), ('controls', 100), ('reconciliations', 100)):
        if not isinstance(data[key], list) or len(data[key]) > limit:
            fail('ASSESSMENT_LIMIT', 'Invalid count for ' + key)
        if any(not isinstance(x, dict) or not _id(x.get('id')) for x in data[key]):
            fail('ASSESSMENT_SCHEMA', 'Every ' + key + ' entry needs an id')
        _unique(data[key], 'id')
    if not data['controls']:
        fail('ASSESSMENT_EMPTY_CONTROLS', 'A review without architecture controls cannot establish evidence coverage')
    claims = {c['id']: c for c in data['claims']}
    for c in data['claims']:
        if not _exact(c, ('id', 'subject', 'attribute', 'scope', 'value', 'evidence'), ('value_confirmation',)):
            fail('ASSESSMENT_SCHEMA', 'Invalid claim structure: ' + c['id'])
        if 'value_confirmation' in c:
            vc = c['value_confirmation']
            if not _exact(vc, ('by', 'rationale')) or not _string(vc['by']) or not _string(vc['rationale']):
                fail('ASSESSMENT_SCHEMA', 'value_confirmation needs a reviewer (by) and a rationale: ' + c['id'])
        if not (_id(c['subject']) and _id(c['attribute']) and _scope(c['scope'])
                and _string(c['value']) and isinstance(c['evidence'], list)
                and 1 <= len(c['evidence']) <= 20):
            fail('ASSESSMENT_SCHEMA', 'Invalid claim field: ' + c['id'])
        for e in c['evidence']:
            # v1.30: a PDF source is cited by page ({"page": N}). v1.31: exactly one location key among slide, page,
            # section, block and sheet; a sheet citation may narrow to one row or one cell (not both).
            # v1.32: part (email headers 1, body 2); a unit of an email attachment adds "attachment": N (or [N, K]
            # for an attachment of an attached email); visual evidence may cite a whole attachment.
            keys = [k for k in LOCATION_KEYS if k in e] if isinstance(e, dict) else []
            if isinstance(e, dict) and 'attachment' in e:
                path = e['attachment'] if isinstance(e['attachment'], list) else [e['attachment']]
                if (not 1 <= len(path) <= 2 or any(type(n) is not int or n < 1 for n in path)
                        or (isinstance(e['attachment'], list) and len(path) == 1)
                        or len(keys) > 1 or (not keys and e.get('kind') != 'visual')):
                    fail('ASSESSMENT_SCHEMA', 'An attachment citation gives the attachment number (or [N, K]) and, for '
                                              'text, exactly one unit of it: ' + c['id'])
                if not keys:
                    if not _exact(e, ('attachment', 'kind')):
                        fail('ASSESSMENT_SCHEMA', 'Invalid attachment evidence in ' + c['id'])
                    continue
            key = keys[0] if len(keys) == 1 else 'slide'
            refine = ('row', 'cell') if key == 'sheet' else ()
            attached = ('attachment',) if isinstance(e, dict) and 'attachment' in e else ()
            if (len(keys) != 1 or not _exact(e, (key, 'kind'), ('quote',) + refine + attached) or type(e[key]) is not int
                    or e[key] < 1):
                fail('ASSESSMENT_SCHEMA', 'Invalid slide evidence in ' + c['id'])
            if refine and ('row' in e or 'cell' in e):
                if (('row' in e) == ('cell' in e) or e['kind'] != 'text'
                        or ('row' in e and (type(e['row']) is not int or not 1 <= e['row'] <= 10 ** 7))
                        or ('cell' in e and (not isinstance(e['cell'], str) or not _CELL.fullmatch(e['cell'])))):
                    fail('ASSESSMENT_SCHEMA', 'A sheet citation narrows to one row (integer) or one cell (A1 reference), '
                                              'for text evidence only: ' + c['id'])
            if e['kind'] == 'text':
                if not _string(e.get('quote')) or len(e['quote']) < 3:
                    fail('ASSESSMENT_SCHEMA', 'Text evidence must quote a meaningful snippet')
            elif e['kind'] == 'visual':
                if 'quote' in e:
                    fail('ASSESSMENT_SCHEMA', 'Visual evidence does not support verified text quotes')
            else:
                fail('ASSESSMENT_SCHEMA', 'Unknown evidence kind in ' + c['id'])
    for c in data['controls']:
        if not _exact(c, ('id', 'title', 'priority', 'owner', 'question', 'required_facts', 'references')):
            fail('ASSESSMENT_SCHEMA', 'Invalid architecture control: ' + c['id'])
        if (not all(_string(c[k]) for k in ('title', 'owner', 'question'))
                or not isinstance(c['priority'], str) or c['priority'] not in _PRIORITY
                or not isinstance(c['required_facts'], list) or not c['required_facts']
                or len(c['required_facts']) > 20
                or not isinstance(c['references'], list) or not c['references']):
            fail('ASSESSMENT_SCHEMA', 'Invalid control fields: ' + c['id'])
        for f in c['required_facts']:
            if not _exact(f, ('subject', 'attribute', 'scope')) or not _id(f['subject']) or not _id(f['attribute']) or not _scope(f['scope']):
                fail('ASSESSMENT_SCHEMA', 'Invalid controlled fact in ' + c['id'])
        for ref in c['references']:
            required = ('title', 'authors', 'url', 'locator', 'source_version', 'checked_on',
                        'access_status', 'relationship', 'interpretation', 'reuse_limit')
            if not _exact(ref, required):
                fail('ASSESSMENT_SCHEMA', 'Each source must include detailed provenance and interpretation')
            if (not all(_string(ref[k]) for k in ('title', 'locator', 'source_version',
                                               'interpretation', 'reuse_limit'))
                    or not isinstance(ref['authors'], list) or not ref['authors']
                    or any(not _string(author) for author in ref['authors'])
                    or not isinstance(ref['url'], str) or not ref['url'].startswith('https://')
                    or not isinstance(ref['relationship'], str)
                    or ref['relationship'] not in {'conceptual-reference', 'organizational-policy', 'iaf-proposal'}
                    or not isinstance(ref['access_status'], str)
                    or ref['access_status'] not in {'accessed', 'not-rechecked'}):
                fail('ASSESSMENT_SCHEMA', 'Invalid reference metadata or URL')
            when = ref['checked_on']
            if when is None:
                if ref['access_status'] != 'not-rechecked':
                    fail('ASSESSMENT_SCHEMA', 'Accessed references must declare a checked date')
            else:
                if not isinstance(when, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', when):
                    fail('ASSESSMENT_SCHEMA', 'Invalid reference checked_on date')
                try:
                    date.fromisoformat(when)
                except ValueError:
                    fail('ASSESSMENT_SCHEMA', 'Invalid reference checked_on calendar date')
    for c in data['reconciliations']:
        if not _exact(c, ('id', 'claim_ids', 'priority', 'question', 'owner')):
            fail('ASSESSMENT_SCHEMA', 'Invalid reconciliation: ' + c['id'])
        if (not isinstance(c['priority'], str) or c['priority'] not in _PRIORITY or not _string(c['question']) or not _string(c['owner'])
                or not isinstance(c['claim_ids'], list) or len(c['claim_ids']) < 2
                or any(not _id(cid) for cid in c['claim_ids'])
                or len(c['claim_ids']) != len(set(c['claim_ids']))
                or any(cid not in claims for cid in c['claim_ids'])):
            fail('ASSESSMENT_REFERENCE', 'Reconciliation references missing or invalid claims')
    return data


def safe_xml(payload):
    """Parse Office XML without DTD processing: declarations are refused, not expanded.

    Python's expat already bounds entity expansion, but refusing DOCTYPE/ENTITY up front makes
    the behaviour independent of the interpreter build (same rule as the DOCX import in pilot).
    """
    if isinstance(payload, bytes):
        head = payload[:4096]
        if b'<!DOCTYPE' in head or b'<!ENTITY' in head or b'<!DOCTYPE' in payload or b'<!ENTITY' in payload:
            raise ValueError('XML document type declarations are not accepted')
    return ElementTree.fromstring(payload)


_A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
_P = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
_R_ID = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
_PKG_REL = '{http://schemas.openxmlformats.org/package/2006/relationships}Relationship'
_A_P = _A + 'p'
_A_BR = _A + 'br'
_MAX_NOTES_XML_BYTES = 2 * 1024 * 1024
# graphicData URIs of content the intake does not read (text inside them is never extracted).
# Charts are read from their data cache (iaf.chart_data); only those whose cache could not be read
# are counted as ``chart`` (their status is listed under ``chart_status``).
_GRAPHIC_KINDS = (('/diagram', 'diagram'), ('/ole', 'embedded_object'))


def _xml_text(root):
    """Text of a DrawingML part: runs of one paragraph are concatenated (a word split across two
    formatting runs stays one word), a line break counts as a space, paragraphs are space-separated."""
    in_paragraph = set()
    for paragraph in root.iter(_A_P):
        for node in paragraph.iter():
            if node is not paragraph:
                in_paragraph.add(id(node))
    parts = []
    for node in root.iter():
        if id(node) in in_paragraph:
            continue
        if node.tag == _A_P:
            parts.append(''.join((n.text or '') if n.tag == _XML_TEXT else ' '
                                 for n in node.iter() if n.tag in (_XML_TEXT, _A_BR)))
        elif node.tag == _XML_TEXT:
            parts.append(node.text or '')
    return _normalize(' '.join(parts))


def _rels(z, part):
    """Relationships of one package part: {id: (type suffix, resolved member name or external URL, external)}."""
    folder, name = posixpath.split(part)
    rels_name = posixpath.join(folder, '_rels', name + '.rels')
    try:
        info = z.getinfo(rels_name)
    except KeyError:
        return {}
    if info.file_size > _MAX_XML_BYTES:
        fail('PPTX_SOURCE', 'Relationship part too large')
    rows = {}
    for rel in safe_xml(z.read(rels_name)).iter(_PKG_REL):
        target = rel.get('Target', '')
        external = rel.get('TargetMode') == 'External'
        resolved = target if external else posixpath.normpath(
            target.lstrip('/') if target.startswith('/') else posixpath.join(folder, target))
        rows[rel.get('Id')] = (rel.get('Type', '').rsplit('/', 1)[-1], resolved, external)
    return rows


def _slide_parts(z):
    """Ordered {number: member name}. The number is the position in the presentation's slide list
    (ppt/presentation.xml), i.e. the number PowerPoint shows; part file names are not an order.
    Archives without a presentation part keep the historical file-name numbering."""
    infos = z.infolist()
    if len(infos) > _MAX_MEMBERS or sum(x.file_size for x in infos if x.filename.endswith('.xml')) > _MAX_TOTAL_XML_BYTES:
        fail('PPTX_SOURCE', 'Archive limits exceeded')
    numbered = {}
    for entry in infos:
        m = _SLIDE.fullmatch(entry.filename)
        if m:
            if entry.file_size > _MAX_XML_BYTES:
                fail('PPTX_SOURCE', 'Individual slide XML too large')
            num = int(m.group(1))
            if num in numbered:
                fail('PPTX_SOURCE', 'Duplicate slide number')
            numbered[num] = entry.filename
    if not numbered or len(numbered) > 500:
        fail('PPTX_SOURCE', 'No slide XML found or too many slides')
    names = {x.filename for x in infos}
    if 'ppt/presentation.xml' not in names:
        return dict(sorted(numbered.items()))
    if z.getinfo('ppt/presentation.xml').file_size > _MAX_XML_BYTES:
        fail('PPTX_SOURCE', 'Presentation part too large')
    listing = safe_xml(z.read('ppt/presentation.xml')).find(_P + 'sldIdLst')
    if listing is None:
        return dict(sorted(numbered.items()))
    rels = _rels(z, 'ppt/presentation.xml')
    ordered = {}
    for position, entry in enumerate(listing.findall(_P + 'sldId'), 1):
        rel = rels.get(entry.get(_R_ID))
        if rel is None or rel[2] or rel[1] not in numbered.values() or rel[1] in ordered.values():
            fail('PPTX_SOURCE', 'Slide list references a missing or repeated slide part')
        ordered[position] = rel[1]
    if not ordered:
        fail('PPTX_SOURCE', 'No slide XML found or too many slides')
    return ordered


def _open_source(source):
    source = Path(source)
    if source.suffix.lower() != '.pptx' or not source.is_file() or source.stat().st_size > _MAX_SOURCE_BYTES:
        fail('PPTX_SOURCE', 'Expected local .pptx file no larger than 30 MiB')
    return source


def extract_slide_text(source):
    """Extract text-bearing PowerPoint shape text only, without rendering/OCR.

    Rejects malicious/oversized ZIP metadata. No external resources, macros or
    relationships are loaded. Text in screenshots/diagrams remains unverified.
    Slides are numbered as PowerPoint shows them; hidden slides are included (see
    ``slide_inventory`` for what is not read: notes, pictures, masters...). Chart data is not part
    of this text: see ``extract_chart_text``.
    """
    source = _open_source(source)
    try:
        with ZipFile(source) as z:
            return {num: _xml_text(safe_xml(z.read(name))) for num, name in _slide_parts(z).items()}
    except (BadZipFile, ElementTree.ParseError, RuntimeError, KeyError, ValueError) as exc:
        fail('PPTX_SOURCE', 'PowerPoint could not be parsed: ' + type(exc).__name__)


def extract_chart_text(source):
    """{slide number: [quotable chart text, ...]} for the charts whose data cache was read
    (``iaf.chart_data``). Empty for a deck without charts."""
    from .chart_data import pptx_charts, texts_by_location
    source = _open_source(source)
    try:
        with ZipFile(source) as z:
            return texts_by_location(pptx_charts(z), 'slide')
    except (BadZipFile, ElementTree.ParseError, RuntimeError, KeyError, ValueError) as exc:
        fail('PPTX_SOURCE', 'PowerPoint could not be parsed: ' + type(exc).__name__)


def slide_inventory(source):
    """What each slide carries beyond its extracted shape text, without reading it.

    Per slide (PowerPoint numbering): hidden flag, speaker-notes text (read here, never used as
    evidence), and counts of content whose text is NOT extracted: pictures (text in images, alt
    text), charts whose data cache could not be read, SmartArt diagrams, embedded objects, media.
    Charts read from their cache are counted under ``charts_read`` (key present only on slides with
    charts, with ``chart_status`` listing each chart's status). Also reports whether slide masters or
    layouts carry their own text outside placeholders (footers, logos), which is not extracted either.
    v1.31: ``text_warnings`` (key present only when there is one) lists text that is extracted and stays
    quotable but is probably not visible on the slide (``iaf.slide_visibility``: off the slide area,
    hidden shape, no fill or the background colour, near-zero font size).
    """
    from .chart_data import READ, slide_charts
    from .slide_visibility import Parts, slide_size, text_warnings
    source = _open_source(source)
    try:
        with ZipFile(source) as z:
            parts = _slide_parts(z)
            styles, size = Parts(z), slide_size(z)
            slides = {}
            for num, name in parts.items():
                root = safe_xml(z.read(name))
                rels = _rels(z, name)
                not_read = defaultdict(int)
                for pic in root.iter(_P + 'pic'):
                    not_read['picture'] += 1
                    descr = pic.find('.//' + _P + 'cNvPr')
                    if descr is not None and (descr.get('descr') or '').strip():
                        not_read['alt_text'] += 1
                for data in root.iter(_A + 'graphicData'):
                    uri = data.get('uri', '')
                    for suffix, kind in _GRAPHIC_KINDS:
                        if uri.endswith(suffix):
                            not_read[kind] += 1
                charts = [c['status'] for c in slide_charts(z, num, name, root)]
                unread_charts = sum(1 for status in charts if status != READ)
                if unread_charts:
                    not_read['chart'] = unread_charts
                for rel_type, _target, _external in rels.values():
                    if rel_type in ('video', 'audio', 'media'):
                        not_read['media'] += 1
                notes, notes_status = '', 'NONE'
                for rel_type, target, external in rels.values():
                    if rel_type == 'notesSlide' and not external:
                        try:
                            info = z.getinfo(target)
                        except KeyError:
                            notes_status = 'UNREADABLE'
                            continue
                        if info.file_size > _MAX_NOTES_XML_BYTES:
                            notes_status = 'TOO_LARGE_NOT_READ'
                            continue
                        notes_root = safe_xml(z.read(target))
                        bodies = [sp for sp in notes_root.iter(_P + 'sp')
                                  if any(ph.get('type') == 'body' for ph in sp.iter(_P + 'ph'))]
                        notes = _normalize(' '.join(_xml_text(sp) for sp in bodies))
                        notes_status = 'PRESENT' if notes else 'NONE'
                slides[num] = {'number': num, 'part': name, 'hidden': root.get('show') in ('0', 'false'),
                               'text_extracted': bool(_xml_text(root)), 'notes': notes, 'notes_status': notes_status,
                               'not_extracted': dict(sorted(not_read.items()))}
                if charts:  # additive: absent on slides without charts
                    slides[num]['charts_read'] = charts.count(READ)
                    slides[num]['chart_status'] = charts
                warnings = text_warnings(z, name, root, size, styles)
                if warnings:  # additive: absent on slides whose text is all plausibly visible
                    slides[num]['text_warnings'] = warnings
            boilerplate = []
            for entry in z.infolist():
                if re.fullmatch(r'ppt/(slideMasters/slideMaster|slideLayouts/slideLayout)[1-9][0-9]*\.xml', entry.filename):
                    if entry.file_size > _MAX_XML_BYTES:
                        fail('PPTX_SOURCE', 'Master or layout XML too large')
                    root = safe_xml(z.read(entry.filename))
                    own = [sp for sp in root.iter(_P + 'sp') if sp.find('.//' + _P + 'ph') is None]
                    if any(_xml_text(sp) for sp in own):
                        boilerplate.append(entry.filename)
            return {'slides': slides, 'master_or_layout_text': sorted(boilerplate)}
    except (BadZipFile, ElementTree.ParseError, RuntimeError, KeyError, ValueError) as exc:
        fail('PPTX_SOURCE', 'PowerPoint could not be parsed: ' + type(exc).__name__)


def inventory_gaps(inventory):
    """Rows of what the intake did not read, for reports. Empty for a text-only deck.
    v1.31: a slide whose extracted text is probably not visible is also a row, with ``text_warnings``
    (that text is still read and quotable: a warning, not a gap)."""
    rows = []
    for num, s in sorted(inventory['slides'].items()):
        kinds = dict(s['not_extracted'])
        if s['notes_status'] != 'NONE':
            kinds['speaker_notes'] = 1
        if s['hidden'] or kinds or not s['text_extracted'] or s.get('text_warnings'):
            rows.append({'slide': num, 'hidden': s['hidden'], 'no_text': not s['text_extracted'],
                         'notes_status': s['notes_status'], 'not_extracted': dict(sorted(kinds.items()))})
            unread = sorted({x for x in s.get('chart_status', []) if x != 'READ'})
            if unread:
                rows[-1]['chart_status'] = unread
            if s.get('text_warnings'):
                rows[-1]['text_warnings'] = s['text_warnings']
    return rows


def _is_gap(row):
    """A gap row in the strict sense (something not read, a hidden slide or no text), not only a warning."""
    return bool(row['hidden'] or row['not_extracted'] or row['no_text'])


def warning_counts(warnings):
    """{kind: count} of a slide's text warnings (preview badges)."""
    counts = defaultdict(int)
    for w in warnings or []:
        counts[w['kind']] += 1
    return dict(sorted(counts.items()))


def hidden_slides(source):
    """Numbers (PowerPoint numbering) of the slides marked hidden (``show="0"``)."""
    source = _open_source(source)
    try:
        with ZipFile(source) as z:
            return sorted(num for num, name in _slide_parts(z).items()
                          if safe_xml(z.read(name)).get('show') in ('0', 'false'))
    except (BadZipFile, ElementTree.ParseError, RuntimeError, KeyError, ValueError) as exc:
        fail('PPTX_SOURCE', 'PowerPoint could not be parsed: ' + type(exc).__name__)


def analyze(data, source):
    """Returns a deterministic evidence report; does not decide architecture validity."""
    validate_assessment(data)
    source = Path(source)
    if not source.is_file() or source.stat().st_size > _MAX_SOURCE_BYTES:
        fail('PPTX_SOURCE', 'Missing or oversized source')
    body = source.read_bytes()
    actual_sha = hashlib.sha256(body).hexdigest()
    if actual_sha != data['source_sha256']:
        # Review F-01: an email is pinned as the intake keeps it, without its Bcc (the file as given is accepted too).
        from .email_documents import fingerprint
        kept_sha = fingerprint(body)
        if kept_sha != data['source_sha256']:
            fail('ASSESSMENT_SOURCE_HASH', 'PowerPoint fingerprint differs from the assessed source'
                 + ('' if kept_sha == actual_sha else ' (an email is pinned without its Bcc: ' + kept_sha + ')'))
        actual_sha = kept_sha
    kind = source_type(source)
    if kind not in ('pptx', 'pdf'):
        return _analyze_document(data, source, kind, actual_sha)
    # v1.30: a PDF source is read page by page (iaf.pdf_text); its evidence cites {"page": N}.
    is_pdf = is_pdf_source(source)
    unit_key = 'page' if is_pdf else 'slide'
    if is_pdf:
        from .pdf_text import page_texts
        slides, charts, hidden = page_texts(source), {}, set()
    else:
        slides = extract_slide_text(source)
        # v1.31: a quotation found on a hidden slide is still QUOTE_PRESENT, marked on_hidden_slide.
        hidden = set(hidden_slides(source))
        # Chart data (read from the chart parts' caches) is a separate text unit per chart: a quotation
        # must lie entirely in the slide's shape text or entirely in one chart's text.
        charts = extract_chart_text(source)
    claims = []
    for c in data['claims']:
        evidence = []
        for item in c['evidence']:
            found_in = None
            if item.get(unit_key) not in slides:
                status = 'INVALID_PAGE' if is_pdf else 'INVALID_SLIDE'
            elif item['kind'] == 'visual':
                status = 'VISUAL_REVIEW_REQUIRED'
            elif _normalize(item['quote']) in slides[item[unit_key]]:
                status = 'QUOTE_PRESENT'
            elif any(_normalize(item['quote']) in text for text in charts.get(item[unit_key], [])):
                status, found_in = 'QUOTE_PRESENT', 'chart'
            else:
                status = 'QUOTE_NOT_FOUND'
            evidence.append({**item, 'status': status, **({'found_in': found_in} if found_in else {}),
                             **({'on_hidden_slide': True} if status == 'QUOTE_PRESENT' and item.get(unit_key) in hidden else {})})
        claims.append(_claim_result(c, evidence))
    source_block = ({'sha256': actual_sha, 'pages': len(slides), 'pages_with_text': sum(1 for t in slides.values() if t),
                     'type': 'pdf'} if is_pdf else {'sha256': actual_sha, 'slides': len(slides), 'type': 'pptx'})
    return _assemble(data, claims, source_block)


def _analyze_document(data, source, kind, actual_sha):
    """v1.31: sources other than PowerPoint and PDF (iaf.documents). Evidence cites the unit with the key of
    the type (section, block, sheet, slide), a sheet citation optionally one row or one cell; the quotation
    must be an exact substring of that unit's (or row's, or cell's) normalized text, or of one chart text of
    the unit. A DOCX section cited with ``slide`` (the key ``llm-assist`` drafts use) is accepted as well."""
    from .documents import UNIT_KEY, evidence_texts, read
    parsed = read(source, kind)
    unit_key = UNIT_KEY[kind]
    views = {}

    def check(item, doc):
        """(status, found_in) of an evidence item against one parsed document (the source or an attachment)."""
        doc_kind = doc['type']
        doc_key = UNIT_KEY[doc_kind]
        if id(doc) not in views:
            views[id(doc)] = evidence_texts(doc)
        texts, charts = views[id(doc)], doc['charts']
        key = doc_key if doc_key in item else ('slide' if doc_kind == 'docx' and 'slide' in item else None)
        number = item.get(key) if key else None
        if 'row' in item:
            location = (number, 'row', item['row'])
        elif 'cell' in item:
            location = (number, 'cell', item['cell'])
        else:
            location = (number,)
        if key is None or (number,) not in texts:
            return 'INVALID_' + doc_key.upper(), None
        if location not in texts:
            return ('INVALID_ROW' if 'row' in item else 'INVALID_CELL'), None
        if item['kind'] == 'visual':
            return 'VISUAL_REVIEW_REQUIRED', None
        if _normalize(item['quote']) in texts[location]:
            return 'QUOTE_PRESENT', None
        if len(location) == 1 and any(_normalize(item['quote']) in text for text in charts.get(number, [])):
            return 'QUOTE_PRESENT', 'chart'
        return 'QUOTE_NOT_FOUND', None
    claims = []
    for c in data['claims']:
        evidence = []
        for item in c['evidence']:
            if 'attachment' in item:
                # v1.32: a unit of an email attachment, checked in that attachment's own document.
                from .email_documents import resolve
                row, doc = resolve(parsed, item['attachment']) if 'attachments' in parsed else (None, None)
                if row is None:
                    status, found_in = 'INVALID_ATTACHMENT', None
                elif doc is None:   # an attachment the intake did not read: nothing in it can be verified
                    status, found_in = ('VISUAL_REVIEW_REQUIRED' if item['kind'] == 'visual' else 'QUOTE_NOT_FOUND'), None
                elif not any(k in item for k in LOCATION_KEYS):
                    status, found_in = 'VISUAL_REVIEW_REQUIRED', None
                else:
                    status, found_in = check(item, doc)
            else:
                status, found_in = check(item, parsed)
            evidence.append({**item, 'status': status, **({'found_in': found_in} if found_in else {})})
        claims.append(_claim_result(c, evidence))
    units = parsed['units']
    return _assemble(data, claims, {'sha256': actual_sha, 'type': kind, 'unit_kind': unit_key, 'units': len(units),
                                    'units_with_text': sum(1 for u in units if u['text'])})


def _claim_result(c, evidence):
    source_status = ('QUOTE_PRESENT' if all(e['status'] == 'QUOTE_PRESENT' for e in evidence)
                     else 'SOURCE_UNVERIFIED')
    # A present quote proves that the sentence exists, not that it supports the claimed
    # value. The value check is a signal for the reviewer; it does not change statuses.
    quotes = [_normalize(e['quote']) for e in evidence if e['status'] == 'QUOTE_PRESENT' and e.get('quote')]
    if not quotes:
        value_check = 'NOT_CHECKED'
    elif any(_normalize(str(c['value'])) in q for q in quotes):
        value_check = 'VALUE_IN_QUOTE'
    else:
        value_check = 'VALUE_NOT_IN_QUOTE'
    return {**c, 'evidence': evidence, 'source_status': source_status, 'value_check': value_check,
            'interpretation': 'HUMAN_ASSERTION_NOT_SEMANTICALLY_VALIDATED'}


def _assemble(data, claims, source_block):
    indexed = {c['id']: c for c in claims}
    grouped = defaultdict(list)
    for c in claims:
        grouped[_fact_key(c)].append(c)
    loose_groups = defaultdict(set)
    for key in grouped:
        loose_groups[_loose_key(key)].add(key)
    near_duplicate_keys = []
    for members in loose_groups.values():
        if len(members) > 1:
            near_duplicate_keys.append({
                'keys': [{'subject': k[0], 'attribute': k[1], 'scope': dict(k[2])} for k in sorted(members)],
                'claim_ids': sorted(c['id'] for k in members for c in grouped[k]),
                'status': 'NEAR_DUPLICATE_FACT_KEYS_REVIEW_REQUIRED'})
    near_duplicate_keys.sort(key=lambda row: row['claim_ids'])
    divergences = []
    for key, rows in sorted(grouped.items()):
        values = {_normalize(c['value']) for c in rows}
        if len(values) > 1:
            status = ('SAME_SCOPE_CLAIM_DIVERGENCE' if all(r['source_status'] == 'QUOTE_PRESENT' for r in rows)
                      and dict(key[2])['boundary'].lower() != 'unknown' else 'POTENTIAL_CONFLICT')
            divergences.append({'id': 'conflict-' + digest(sorted(r['id'] for r in rows))[:16],
                                'status': status, 'subject': key[0], 'attribute': key[1],
                                'scope': dict(key[2]), 'claim_ids': sorted(r['id'] for r in rows),
                                'values': [r['value'] for r in sorted(rows, key=lambda r: r['id'])],
                                'human_decision_required': True})
    reconciliations = []
    for c in data['reconciliations']:
        rows = [indexed[cid] for cid in c['claim_ids']]
        same_scope = len({_fact_key(row) for row in rows}) == 1
        same_value = len({_normalize(row['value']) for row in rows}) == 1
        if not all(row['source_status'] == 'QUOTE_PRESENT' for row in rows):
            outcome = 'SOURCES_UNVERIFIED'
        elif same_scope and not same_value:
            outcome = 'SAME_SCOPE_CLAIM_DIVERGENCE'
        elif not same_scope:
            outcome = 'SCOPE_RECONCILIATION_REQUIRED'
        else:
            outcome = 'CONSISTENT_DECLARATIONS'
        reconciliations.append({**c, 'status': outcome, 'human_decision_required': True})
    controls = []
    for c in data['controls']:
        fact_results = []
        for wanted in c['required_facts']:
            k = (wanted['subject'], wanted['attribute'], tuple(sorted(wanted['scope'].items())))
            matches = grouped.get(k, [])
            if not matches:
                status = 'NOT_DOCUMENTED'
            elif any(m['source_status'] != 'QUOTE_PRESENT' for m in matches):
                status = 'SOURCE_UNVERIFIED'
            elif len({_normalize(m['value']) for m in matches}) > 1:
                status = 'CONFLICTING_DECLARATIONS'
            elif any(m['value_check'] == 'VALUE_NOT_IN_QUOTE' and 'value_confirmation' not in m for m in matches):
                # T-C03: the quote exists but does not contain the declared value. A fact a control
                # depends on needs a named reviewer to confirm the value (paraphrase, unit, visual).
                status = 'VALUE_NOT_IN_QUOTE'
            else:
                status = 'DECLARATION_EVIDENCED'
            fact_results.append({'fact': wanted, 'status': status,
                                 'claim_ids': [m['id'] for m in matches]})
        statuses = {row['status'] for row in fact_results}
        if 'CONFLICTING_DECLARATIONS' in statuses:
            status = 'CONFLICTING_DECLARATIONS'
        elif 'NOT_DOCUMENTED' in statuses:
            status = 'EVIDENCE_GAP'
        elif 'SOURCE_UNVERIFIED' in statuses:
            status = 'SOURCE_UNVERIFIED'
        elif 'VALUE_NOT_IN_QUOTE' in statuses:
            status = 'VALUE_CONFIRMATION_REQUIRED'
        else:
            status = 'EVIDENCE_PRESENT_REVIEW_REQUIRED'
        controls.append({**c, 'status': status, 'facts': fact_results,
                         'compliance': 'NOT_ASSESSED', 'human_decision_required': True})
    material = bool(divergences or any(c['status'] not in {'EVIDENCE_PRESENT_REVIEW_REQUIRED'}
                                    and c['priority'] in {'P0', 'P1'} for c in controls)
                    or any(c['status'] != 'CONSISTENT_DECLARATIONS' and c['priority'] in {'P0', 'P1'}
                           for c in reconciliations))
    return {'schema': 'architecture-assessment-result/0.1', 'engine_version': __version__,
            'id': data['id'], 'title': data['title'], 'classification': data['classification'],
            'source': source_block,
            'assessment_sha256': digest(data), 'status': 'REVISION_REQUIRED' if material else 'REVIEW_REQUIRED',
            'claims': claims, 'divergences': divergences, 'reconciliations': reconciliations,
            'controls': controls, 'human_approval': 'NOT_RECORDED', 'architectural_validity': 'NOT_DECIDED',
            'quality_signals': {
                'assurance': 'VALUE_NOT_IN_QUOTE_BLOCKS_REQUIRED_FACTS_UNLESS_CONFIRMED; NEAR_DUPLICATES_SIGNAL_ONLY',
                'value_not_in_quote': [c['id'] for c in claims if c['value_check'] == 'VALUE_NOT_IN_QUOTE'],
                'value_confirmed_by_reviewer': [c['id'] for c in claims if c['value_check'] == 'VALUE_NOT_IN_QUOTE'
                                                and 'value_confirmation' in c],
                'near_duplicate_keys': near_duplicate_keys},
            'method': 'DETERMINISTIC_CITATION_AND_SCOPE_CHECKS', 'llm': 'DISABLED'}


def render_report(result, gaps=None):
    pdf = result['source'].get('type') == 'pdf'
    other = result['source'].get('type') not in ('pptx', 'pdf', None)   # v1.31: iaf.documents types
    lines = ['# ' + tr('IAF — Evidence review of the General Design'), '', scope_notice(), '',
             '**' + _single(result['title']) + '** — ' + result['status'], '',
             tr('This analysis checks quotations and claims **structured by a human**. '
                'On its own it does not verify their business interpretation, does not declare an architecture valid '
                "and does not replace an architect's decision."), '',
             '- ' + tr('Classification: **{classification}** — keep locally if not synthetic').format(classification=result['classification']),
             '- ' + (tr('Source {type} SHA-256: `{sha256}`').format(type=result['source']['type'].upper(), sha256='{sha256}')
                     if other else tr('Source PDF SHA-256: `{sha256}`') if pdf else tr('Source PPTX SHA-256: `{sha256}`')).format(
                 sha256=result['source']['sha256']),
             '- ' + tr('Assessment input SHA-256: `{sha256}`').format(sha256=result['assessment_sha256']),
             '- ' + (tr('Units ({kind}): {count}; units with readable text: {text}').format(
                 kind=tr(result['source'].get('unit_kind', '')), count=result['source'].get('units'),
                 text=result['source'].get('units_with_text')) if other
                 else tr('PDF pages: {count}; pages with extractable text: {text}').format(
                 count=result['source']['pages'], text=result['source']['pages_with_text']) if pdf
                 else tr('Slides with readable text: {count}').format(count=result['source']['slides'])),
             '- ' + tr('Human decision: **NOT RECORDED**'), '',
             '## ' + tr('Architecture controls'), '',
             tr('| ID | Priority | Documentary status | Owner |'), '|---|---|---|---|']
    for c in result['controls']:
        lines.append('| ' + ' | '.join(_single(c[k]) for k in ('id','priority','status','owner')) + ' |')
    for c in result['controls']:
        lines += ['', '### ' + _single(c['id']) + ' — ' + _single(c['title']), '',
                  tr('**Question:** {question}').format(question=_single(c['question'])), '',
                  tr('Required evidence:')]
        for fact in c['facts']:
            f = fact['fact']
            lines.append('- `' + _single(f['subject']) + '.' + _single(f['attribute']) + '` ('
                         + _single(f['scope']) + ') — **' + fact['status'] + '**'
                         + ('; ' + tr('claims: {ids}').format(ids=', '.join(fact['claim_ids'])) if fact['claim_ids'] else ''))
        lines.append(tr('References (documentation, **not** automatically applicable enterprise policies):'))
        for r in c['references']:
            lines.append('- **' + _single(r['title']) + '** — ' + r['url'] + ' (' + r['relationship'] + ')')
            lines.append('  - ' + tr('Authors: {authors}; locator: {locator}; version: {version}; consulted: {checked_on}').format(
                authors=', '.join(_single(x) for x in r['authors']), locator=_single(r['locator']),
                version=_single(r['source_version']), checked_on=r['checked_on'] or tr('not re-checked')))
            lines.append('  - ' + tr('IAF interpretation: {interpretation}; limits: {limits}').format(
                interpretation=_single(r['interpretation']), limits=_single(r['reuse_limit'])))
    lines += ['', '## ' + tr('Divergent claims on an identical declared scope'), '']
    if not result['divergences']:
        lines.append(tr('No value conflict detected for the same scope keys; this does not demonstrate overall consistency.'))
    for d in result['divergences']:
        lines.append('- **' + d['status'] + '** `' + d['subject'] + '.' + d['attribute']
                     + '`: ' + ', '.join(d['claim_ids']))
    signals = result.get('quality_signals', {})
    lines += ['', '## ' + tr('Value missing from the quotation'), '']
    if signals.get('value_not_in_quote'):
        lines.append(tr('Quotations present but **not containing the claimed value**: {ids}.').format(ids=', '.join(signals['value_not_in_quote'])))
        lines.append(tr('A fact required by a control stays `VALUE_NOT_IN_QUOTE` (control `VALUE_CONFIRMATION_REQUIRED`) until a named '
                        'reviewer has confirmed the value (`value_confirmation`: `by`, `rationale`) — rewording, unit or visual.'))
        if signals.get('value_confirmed_by_reviewer'):
            lines.append(tr('Confirmed by a reviewer (declaration, not verified by IAF): {ids}.').format(ids=', '.join(signals['value_confirmed_by_reviewer'])))
    else:
        lines.append(tr('All verified quotations contain the claimed value (lexical check, not semantic).'))
    lines += ['', '## ' + tr('Signals for the reviewer (no effect on statuses)'), '']
    if not signals.get('near_duplicate_keys'):
        lines.append(tr('No near-identical fact key.'))
    for row in signals.get('near_duplicate_keys', []):
        lines.append('- **' + row['status'] + '**: ' + tr('near-identical fact keys (case, hyphens, spaces)') + ' — '
                     + ' / '.join('`' + _single(k['subject']) + '.' + _single(k['attribute']) + '` ' + _single(k['scope'])
                                  for k in row['keys']) + '; ' + tr('claims: {ids}').format(ids=', '.join(row['claim_ids']))
                     + '. ' + tr('Divergences are not computed between these keys: unify the spelling.'))
    lines += ['', '## ' + tr('Reconciliations between slides'), '']
    for c in result['reconciliations']:
        lines.append('- **' + c['id'] + ': ' + c['status'] + '** — ' + _single(c['question'])
                     + '; ' + tr('owner: {owner}; references: {ids}').format(owner=_single(c['owner']), ids=', '.join(c['claim_ids'])))
    lines += ['', '## ' + tr('Provenance check of the claims'), '',
              (tr('| Claim | Claimed fact | Location | Quotation | Verification | Value in the quotation |') if other else
               tr('| Claim | Claimed fact | Page | Quotation | Verification | Value in the quotation |') if pdf else
               tr('| Claim | Claimed fact | Slide | Quotation | Verification | Value in the quotation |')),
              '|---|---|---:|---|---|---|']
    for c in result['claims']:
        for e in c['evidence']:
            lines.append('| ' + _single(c['id']) + ' | ' + _single(c['subject'] + '.' + c['attribute'])
                         + ' | ' + (location_label(e) if other else str(e.get('slide', e.get('page'))))
                         + ' | ' + _single(e.get('quote', tr('visual')))
                         + ' | ' + e['status'] + (' (' + tr('chart data') + ')' if e.get('found_in') == 'chart' else '')
                         + (' (' + tr('hidden slide') + ')' if e.get('on_hidden_slide') else '')
                         + ' | ' + c.get('value_check', 'NOT_CHECKED') + ' |')
    if gaps and (any(_is_gap(row) for row in gaps.get('slides', [])) or gaps.get('master_or_layout_text')):
        lines += _gap_section(result, gaps)
    if gaps and any(row.get('text_warnings') for row in gaps.get('slides', [])):
        lines += _warning_section(result, gaps)
    if gaps and (gaps.get('pages') or gaps.get('active_content')):
        lines += _pdf_gap_section(result, gaps)
    if gaps and gaps.get('document_intake'):
        lines += _document_gap_section(result, gaps['document_intake'])
    lines += ['', '## ' + tr('Decision'), '',
              tr('**To be investigated by an authorized architect.** No documentary status amounts to approval.'), '']
    return '\n'.join(lines)


def _gap_section(result, gaps):
    """Only rendered when the source carries content the intake did not read (text-only decks: no section)."""
    lines = ['', '## ' + tr('Source content not read by the intake'), '',
             tr('The intake reads the text of slide shapes, groups and tables, and the data cache of charts. The content counted below was **not '
                'extracted**: no quotation can be verified in it and IAF did not interpret it. Check it on the slide itself.'), '',
             tr('| Slide | Hidden | Shape text extracted | Not extracted |'), '|---:|---|---|---|']
    for row in [r for r in gaps.get('slides', []) if _is_gap(r)]:
        kinds = ', '.join(f'{k} x{v}' if v > 1 else k for k, v in row['not_extracted'].items())
        if row['notes_status'] not in ('NONE', 'PRESENT'):
            kinds += ' (' + row['notes_status'] + ')'
        if row.get('chart_status'):
            kinds += ' (' + ', '.join(row['chart_status']) + ')'
        lines.append('| ' + str(row['slide']) + ' | ' + (tr('yes') if row['hidden'] else tr('no')) + ' | '
                     + (tr('no') if row['no_text'] else tr('yes')) + ' | ' + (kinds or '-') + ' |')
    if any(row.get('chart_status') for row in gaps.get('slides', [])):
        lines += ['', tr('Charts are read from the data cache stored in the chart part. A chart counted here could not be read '
                         '(status in brackets; CHART_CACHE_MISSING: no cached data, the embedded workbook is not opened): '
                         'no quotation can be verified in it.')]
    if gaps.get('master_or_layout_text'):
        lines += ['', tr('Slide masters or layouts carry their own text (footers, banners), not extracted: {parts}.').format(
            parts=', '.join('`' + x + '`' for x in gaps['master_or_layout_text']))]
    hidden = {row['slide'] for row in gaps.get('slides', []) if row['hidden']}
    cited = sorted({c['id'] for c in result['claims'] for e in c['evidence'] if e.get('slide') in hidden})
    if hidden:
        lines += ['', tr('Hidden slides are extracted like visible ones; a quotation found there may describe a discarded option. '
                         'Claims citing a hidden slide: {ids}.').format(ids=', '.join(cited) or tr('none'))]
        present = sorted({c['id'] for c in result['claims'] for e in c['evidence'] if e.get('on_hidden_slide')})
        if present:
            lines += ['', tr('Quotations found on a hidden slide are QUOTE_PRESENT and marked `on_hidden_slide` '
                             '(shown "(hidden slide)" above): {ids}.').format(ids=', '.join(present))]
    if any(row['notes_status'] != 'NONE' for row in gaps.get('slides', [])):
        lines += ['', tr('Speaker notes are not evidence text: a quotation taken from the notes is reported QUOTE_NOT_FOUND.')]
    return lines


_WARNING_LABELS = {
    'text_off_slide': 'outside the slide area',
    'text_hidden_shape': 'in a hidden shape',
    'text_invisible_color': 'no fill or the background colour',
    'text_tiny_font': 'font size below 2 pt',
}


def _warning_section(result, gaps):
    """v1.31: text that was extracted (and stays quotable) but is probably not visible on the slide."""
    from .slide_visibility import quote_in_warning
    lines = ['', '## ' + tr('Text probably not visible on the slide'), '',
             tr('This text **was extracted** and quotations in it are verified like any other text, but nobody looking at the '
                'slide is likely to see it: placed outside the slide area, in a hidden shape, without fill or in the colour of '
                'its background, or in a near-zero font size. Check on the slide that it is meant to be part of the design.'), '',
             tr('| Slide | Warning | Shape | Text |'), '|---:|---|---|---|']
    by_slide = {}
    for row in gaps.get('slides', []):
        for w in row.get('text_warnings', []):
            by_slide.setdefault(row['slide'], []).append(w)
            text = w['text'] if len(w['text']) <= 80 else w['text'][:79] + '…'
            lines.append('| ' + str(row['slide']) + ' | ' + w['kind'] + ' (' + tr(_WARNING_LABELS.get(w['kind'], w['kind'])) + ') | '
                         + _single(w['shape'] or '-') + ' | ' + _single(text) + ' |')
    cited = sorted({c['id'] for c in result['claims'] for e in c['evidence']
                    if e.get('status') == 'QUOTE_PRESENT' and quote_in_warning(e.get('quote'), by_slide.get(e.get('slide'), []))})
    lines += ['', tr('Claims quoting such text: {ids}.').format(ids=', '.join(cited) or tr('none'))]
    return lines


def _pdf_gap_section(result, gaps):
    """PDF sources: pages the intake did not (fully) read; only rendered when there is one."""
    lines = ['', '## ' + tr('Source content not read by the intake'), '',
             tr('The PDF intake reads the text that the pages carry (text operators decoded through the fonts). The content '
                'counted below was **not extracted**: no quotation can be verified in it and IAF did not interpret it. '
                'A page without text is most often a scanned page (no OCR is performed). Check it on the page itself.'), '',
             tr('| Page | Text extracted | Likely scanned | Not extracted |'), '|---:|---|---|---|']
    for row in gaps.get('pages', []):
        kinds = ', '.join(f'{k} x{v}' if v > 1 else k for k, v in row['not_extracted'].items())
        lines.append('| ' + str(row['page']) + ' | ' + (tr('no') if row['no_text'] else tr('yes')) + ' | '
                     + (tr('yes') if row['likely_scanned'] else tr('no')) + ' | ' + (kinds or '-') + ' |')
    unread = sorted({c['id'] for c in result['claims'] for e in c['evidence']
                     if e.get('page') in {r['page'] for r in gaps.get('pages', []) if r['no_text']}})
    if unread:
        lines += ['', tr('Claims citing a page without extractable text: {ids}.').format(ids=', '.join(unread))]
    if gaps.get('active_content'):
        lines += ['', tr('Active content present in the PDF and never processed (not executed, not read): {kinds}.').format(
            kinds=', '.join(gaps['active_content']))]
    return lines


def location_label(evidence):
    """``section 3``, ``sheet 2, row 5``, ``sheet 2, cell B3``: the location an evidence item cites (report text)."""
    key = next((k for k in LOCATION_KEYS if k in evidence), None)
    prefix = ''
    if 'attachment' in evidence:   # v1.32: "attachment 2, page 3" (an attachment of an attached email: 2.1)
        path = evidence['attachment'] if isinstance(evidence['attachment'], list) else [evidence['attachment']]
        prefix = tr('attachment') + ' ' + '.'.join(str(n) for n in path)
        if key is None:
            return prefix
        prefix += ', '
    if key is None:
        return '-'
    label = prefix + tr(key) + ' ' + str(evidence[key])
    if 'row' in evidence:
        label += ', ' + tr('row') + ' ' + str(evidence['row'])
    if 'cell' in evidence:
        label += ', ' + tr('cell') + ' ' + str(evidence['cell'])
    return label


def _document_gap_section(result, gaps):
    """Types read by iaf.documents: units carrying content not read, document-level gaps, active content, encoding."""
    if not (gaps.get('units') or gaps.get('document') or gaps.get('active_content') or gaps.get('encoding') == 'cp1252'
            or gaps.get('type') in ('eml', 'msg')):
        return []
    lines = ['', '## ' + tr('Source content not read by the intake'), '',
             tr('The intake reads the text of the document (sections, blocks, slides or sheets, with table cells). The content '
                'counted below was **not extracted**: no quotation can be verified in it and IAF did not interpret it. '
                'Check it in the document itself.')]
    if gaps.get('units'):
        lines += ['', tr('| Location | Hidden | Text extracted | Not extracted |'), '|---|---|---|---|']
        for row in gaps['units']:
            kinds = ', '.join(f'{k} x{v}' if v > 1 else k for k, v in row['not_extracted'].items())
            lines.append('| ' + location_label(row['location']) + ' | ' + (tr('yes') if row['hidden'] else tr('no')) + ' | '
                         + (tr('no') if row['no_text'] else tr('yes')) + ' | ' + (kinds or '-') + ' |')
    if gaps.get('document'):
        lines += ['', tr('Not read in the whole document: {kinds}.').format(
            kinds=', '.join(f'{k} x{v}' if v > 1 else k for k, v in gaps['document'].items()))]
    hidden = [row['location'] for row in gaps.get('units', []) if row['hidden']]
    if hidden:
        lines += ['', tr('Hidden sheets and slides are not read: a quotation cited there is reported QUOTE_NOT_FOUND.')]
    if gaps.get('active_content'):
        lines += ['', tr('Active content present in the document and never processed (not executed, not read): {kinds}.').format(
            kinds=', '.join(gaps['active_content']))]
    if gaps.get('encoding') == 'cp1252':
        lines += ['', tr('The text is not UTF-8: it was decoded as Windows-1252. Check that accented characters read as expected.')]
    if gaps.get('type') in ('eml', 'msg'):
        lines += ['', tr('Email message: part 1 holds the header fields From, To, Cc, Date and Subject, read as document data '
                         '(Bcc is never read); part 2 holds the body. Each attachment is read as its own document and cited '
                         'with its number and its own unit (attachment 2, page 3); an attachment listed as not read cannot '
                         'carry a verified quotation. Encrypted parts are not read.')]
        if gaps.get('document', {}).get('bcc_removed_at_intake'):
            lines += ['', tr('The Bcc was removed at intake, before storage: it is never stored, shown, exported or sent.')]
        if gaps.get('document', {}).get('signature'):
            lines += ['', tr('The message is signed: the signature was **not verified** by IAF. Its presence proves nothing about '
                             'the sender or the integrity of the content.')]
    return lines


def is_pdf_source(source):
    """True for a .pdf source path (the workbench names a stored source by its content)."""
    return Path(source).suffix.lower() == '.pdf'


def source_type(source):
    """Type of a source path from its suffix (v1.31: every iaf.documents type; anything else is read as PPTX)."""
    from .documents import EXTENSIONS
    return EXTENSIONS.get(Path(source).suffix.lower(), 'pptx')


def source_gaps(source):
    """What the intake did not read in a source, in the shape ``render_report`` takes (PPTX, PDF, or
    ``{'document_intake': ...}`` for the other types)."""
    if is_pdf_source(source):
        from .pdf_text import gaps
        return gaps(source)
    kind = source_type(source)
    if kind != 'pptx':
        from .documents import read, report_gaps
        return {'document_intake': report_gaps(read(source, kind))}
    inventory = slide_inventory(source)
    return {'slides': inventory_gaps(inventory), 'master_or_layout_text': inventory['master_or_layout_text']}


def index_source(source, output, classification):
    """Produce an offline authoring aid with extracted slide text, not inferred facts.

    Contains the document's raw textual information. Restricted indexes must
    remain local; never publish in CI or source repositories without approval.
    """
    if classification not in _ALLOWED:
        fail('PPTX_INDEX_CLASSIFICATION', 'Specify synthetic, internal or restricted')
    content = extract_slide_text(source)
    source_path = Path(source)
    artifact = {'schema': 'pptx-text-index/0.1', 'classification': classification,
                'source_sha256': hashlib.sha256(source_path.read_bytes()).hexdigest(),
                'slides': [{'number': number, 'text': text} for number, text in sorted(content.items())],
                'interpretation': 'NOT_PERFORMED', 'visual_content': 'NOT_EXTRACTED'}
    inventory = slide_inventory(source)
    gaps = inventory_gaps(inventory)
    if gaps:  # additive, absent for text-only decks
        artifact['hidden_slides'] = [row['slide'] for row in gaps if row['hidden']]
        artifact['not_extracted'] = gaps
    if inventory['master_or_layout_text']:
        artifact['master_or_layout_text'] = 'NOT_EXTRACTED'
    charts = extract_chart_text(source)
    if charts:  # additive, absent for decks without a readable chart
        artifact['charts'] = [{'slide': number, 'text': text} for number, texts in sorted(charts.items()) for text in texts]
        artifact['chart_data'] = 'READ_FROM_CACHE'
    output = Path(output)
    if output.exists():
        fail('OUTPUT_EXISTS', 'Refusing to overwrite existing slide index')
    atomic_json(output, artifact)
    return {'output': str(output), 'slides': len(content),
            'classification': classification, 'visual_content': 'NOT_EXTRACTED'}


def run(file, source, output):
    input_path = Path(file)
    if not input_path.is_file() or input_path.stat().st_size > _MAX_ASSESSMENT_BYTES:
        fail('ASSESSMENT_LIMIT', 'Assessment file absent or exceeds 2 MiB')
    data = read_json(input_path)
    result = analyze(data, source)
    output = Path(output)
    if output.exists():
        fail('OUTPUT_EXISTS', 'Choose a new evidence assessment output directory')
    output.mkdir(parents=True)
    atomic_json(output / 'result.json', result)
    gaps = source_gaps(source)
    (output / 'REVIEW.md').write_text(render_report(result, gaps=gaps) + '\n', encoding='utf-8', newline='\n')
    (output / 'ADR-DRAFT.md').write_text('# ADR — ' + _single(result['title']) + '\n\n'
                                      'Status: PROPOSED / HUMAN_REVIEW_REQUIRED\n\n'
                                      '## ' + tr('Input data') + '\n\n'
                                      + tr('Source: `{source}`\nAssessment: `{assessment}`').format(
                                          source=result['source']['sha256'], assessment=result['assessment_sha256']) + '\n\n'
                                      '## ' + tr('Arbitration') + '\n\n'
                                      + tr('To be decided by an authorized architect; no pattern choice is imposed by the documentary control.')
                                      + '\n', encoding='utf-8', newline='\n')
    return {'output': str(output), 'status': result['status'],
            'claims': len(result['claims']), 'controls': len(result['controls']),
            'divergences': len(result['divergences']), 'reconciliations': len(result['reconciliations']),
            'human_approval': result['human_approval']}
