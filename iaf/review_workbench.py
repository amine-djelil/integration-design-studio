"""Local, opt-in General Design review workbench backed by existing IAF engines.

The workbench makes already-authored, version-pinned review inputs accessible from
Studio. It never infers architecture facts, fetches remote resources, invokes a
LLM, grants organizational approval, or executes business integrations.
"""
import base64
from datetime import datetime, timezone
import contextlib
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import secrets
import stat
import shutil
import tempfile
import zipfile

from .architecture_assessment import (analyze as analyze_evidence, extract_chart_text, extract_slide_text, render_report, slide_inventory, validate_assessment, warning_counts)
from .decision_evaluation import run as review_decision
from .model import FrameworkError, canonical, fail, digest, loads, read_json
from .store import atomic_json, replace_with_retry
from .i18n import tr

from .documents import ENTRY_SOURCE_BYTES as MAX_SOURCE  # noqa: E402 - same limit as the Design import (v1.31)
MAX_JSON = 2 * 1024 * 1024
MAX_SOURCES = 30
MAX_SOURCE_TEXT = 1024 * 1024
CASE_ID = re.compile(r'^r-[a-f0-9]{24}$')
SAFE_SOURCE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,110}\.(md|txt)$')
INPUT_FILES = {
    'assessment': 'assessment.json', 'decision': 'decision.json',
    'organization_pack': 'organization-pack.json', 'organization_context': 'organization-context.json',
    'design_details': 'design-details.json', 'stress': 'stress.json',
    'dependencies': 'dependencies.json', 'rulebook': 'rulebook.json',
    'context': 'context.json', 'semantic_bridge': 'semantic-bridge.json',
    'technical_warrants': 'technical-warrants.json',
}
OPTIONAL_PAIRS = (('organization_pack', 'organization_context'), ('rulebook', 'context'))

# Studio provenance (v1.19.1): what the Studio did to the inputs before submission. Recorded
# in metadata.json and inputs/studio-provenance.json so that a repinned or LLM-assisted
# dossier is never indistinguishable from an author-pinned, hand-written one.
MAX_PROVENANCE_ITEMS = 500
_SHA = re.compile(r'^[0-9a-f]{64}$')
_ID = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,95}$')


def check_studio_provenance(value):
    if value is None:
        return {'repin_changes': [], 'llm_applied': []}
    if not isinstance(value, dict) or set(value) != {'repin_changes', 'llm_applied'}:
        fail('REVIEW_INPUT', 'studio_provenance must carry repin_changes and llm_applied')
    changes, applied = value['repin_changes'], value['llm_applied']
    if not isinstance(changes, list) or not isinstance(applied, list) or len(changes) + len(applied) > MAX_PROVENANCE_ITEMS:
        fail('REVIEW_INPUT', 'Invalid studio_provenance lists')
    for c in changes:
        if (not isinstance(c, dict) or set(c) != {'file', 'field', 'from', 'to'} or not isinstance(c['file'], str)
                or not isinstance(c['field'], str) or not (c['from'] is None or isinstance(c['from'], str))
                or not isinstance(c['to'], str) or not _SHA.fullmatch(c['to'])):
            fail('REVIEW_INPUT', 'Invalid repin change record')
    for a in applied:
        # v1.29: a claim adopted from an image after a transcription confirmation also names the image's SHA-256.
        if isinstance(a, dict) and a.get('kind') == 'claim' and 'image_sha256' in a:
            if not isinstance(a['image_sha256'], str) or not _SHA.fullmatch(a['image_sha256']):
                fail('REVIEW_INPUT', 'Invalid LLM application record')
            a = {k: v for k, v in a.items() if k != 'image_sha256'}
        if (not isinstance(a, dict) or set(a) != {'kind', 'id', 'operation', 'request_sha256'}
                or a['kind'] not in ('claim', 'control') or not isinstance(a['id'], str) or not _ID.fullmatch(a['id'])
                or a['operation'] not in ('extract', 'challenge', 'alternatives') or not isinstance(a['request_sha256'], str)
                or not _SHA.fullmatch(a['request_sha256'])):
            fail('REVIEW_INPUT', 'Invalid LLM application record')
    return {'repin_changes': changes, 'llm_applied': applied}


def source_suffix(body, name=None):
    """Stored file suffix of a source, from its content (v1.30: PDF besides PowerPoint; v1.31: every type of
    ``iaf.documents``, the name deciding only between Markdown, plain text and HTML)."""
    if b'%PDF-' in body[:1024]:
        return '.pdf'
    from .documents import suffix_for
    return suffix_for(body, name)


SOURCE_SUFFIXES = ('.pptx', '.pdf', '.docx', '.xlsx', '.ods', '.odt', '.odp', '.md', '.txt', '.html', '.eml', '.msg')
SOURCE_MEMBERS = tuple('inputs/source' + suffix for suffix in SOURCE_SUFFIXES)


def _source(raw):
    from .documents import EXTENSIONS, check_type
    if not isinstance(raw, dict) or set(raw) != {'name', 'content_base64'}:
        fail('REVIEW_SOURCE', 'Provide exactly the source filename and its base64 content')
    if (not isinstance(raw['name'], str) or Path(raw['name']).name != raw['name']
            or not raw['name'].lower().endswith(tuple(EXTENSIONS)) or len(raw['name']) > 180):
        fail('REVIEW_SOURCE', 'Expected one local document: ' + ', '.join(sorted(EXTENSIONS)))
    encoded = raw['content_base64']
    if not isinstance(encoded, str) or len(encoded) > (MAX_SOURCE * 4 // 3 + 8):
        fail('REVIEW_LIMIT', 'PowerPoint exceeds the local workbench limit of 8 MiB')
    try:
        body = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError):
        fail('REVIEW_SOURCE', 'Invalid PowerPoint encoding')
    if not body or len(body) > MAX_SOURCE:
        fail('REVIEW_LIMIT', 'PowerPoint must be at most 8 MiB')
    # Review F-01: an email is kept without its Bcc, removed here at intake, before it is stored, hashed or read.
    from .email_documents import without_bcc
    body = without_bcc(body)[0]
    # The name announces the type; the content must agree (a renamed file is refused, never guessed).
    if raw['name'].lower().endswith(('.pptx', '.pdf')):
        from .documents import detect
        detected = detect(body)
        if (raw['name'].lower().endswith('.pdf') != (source_suffix(body) == '.pdf')
                or detected not in (None, 'text', 'pptx', 'pdf')):
            fail('REVIEW_SOURCE', 'The file content does not match its .pptx or .pdf name')
        return body
    try:
        check_type(raw['name'], body)
    except FrameworkError as exc:
        fail('REVIEW_SOURCE', str(exc))
    return body


def stored_source(inputs):
    """The stored source file of a review's ``inputs`` folder (source.pptx, source.pdf, source.xlsx...)."""
    for suffix in SOURCE_SUFFIXES:
        if (inputs / ('source' + suffix)).is_file():
            return inputs / ('source' + suffix)
    return inputs / 'source.pptx'


def _write_json(folder, name, value):
    if value is None:
        return None
    if not isinstance(value, dict):
        fail('REVIEW_INPUT', name + ' must be a JSON object')
    content = json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True)
    if len(content.encode('utf-8')) > MAX_JSON:
        fail('REVIEW_LIMIT', name + ' exceeds the 2 MiB JSON limit')
    target = folder / INPUT_FILES[name]
    atomic_json(target, value)
    return target


def _validate_sources(sources):
    if not isinstance(sources, dict) or len(sources) > MAX_SOURCES:
        fail('REVIEW_SOURCES', 'At most 30 local organization text snapshots')
    total = 0
    for path, content in sources.items():
        if not isinstance(path, str) or not isinstance(content, str):
            fail('REVIEW_SOURCES', 'Snapshot keys and contents must be strings')
        path_obj = PurePosixPath(path)
        if (path_obj.is_absolute() or len(path_obj.parts) != 2
                or path_obj.parts[0] != 'sources'
                or not SAFE_SOURCE.fullmatch(path_obj.parts[1])):
            fail('REVIEW_SOURCES', 'Use paths of the form sources/approved-snapshot.md')
        total += len(content.encode('utf-8'))
        if total > MAX_SOURCE_TEXT:
            fail('REVIEW_LIMIT', 'Organization snapshots exceed 1 MiB')


def _zip_from_folder(folder, *, include_source=False, extra=None):
    blob = io.BytesIO()
    with zipfile.ZipFile(blob, 'w', compression=zipfile.ZIP_DEFLATED) as z:
        for name, data in (extra or {}).items():
            z.writestr(name, data)
        for file in sorted(folder.rglob('*')):
            if not file.is_file() or file.is_symlink() or file.name.endswith('.lock'):
                continue
            relative = file.relative_to(folder).as_posix()
            if relative in SOURCE_MEMBERS and not include_source:
                continue
            z.write(file, relative)
    return blob.getvalue()


def _synthetic_only(raw, demonstration):
    """Network preview accepts only source bytes shipped in synthetic fixtures."""
    if not demonstration:
        return
    root = Path(__file__).parent / 'fixtures'
    known = [root / 'evidence/synthetic-orders.pptx']
    known.extend((root / 'architecture_benchmark/cases').glob('*/source.pptx'))
    known.append(root / 'realistic_deck/source.pptx')  # lot 7: synthetic realistic deck
    known.append(root / 'pdf/synthetic-design.pdf')     # v1.30: synthetic PDF intake fixture
    known.extend(sorted((root / 'documents').glob('spec.*')))   # v1.31: synthetic multi-format intake fixtures
    from .email_documents import fingerprint   # an email fixture is known by its bytes as the intake keeps them
    actual = fingerprint(raw)
    if not any(path.is_file() and fingerprint(path.read_bytes()) == actual for path in known):
        fail('REVIEW_DEMO_ONLY', 'Preview mode accepts only bundled, explicitly synthetic documents')


def example():
    """Synthetic local package. Never reads or exposes any real user's PPTX."""
    root = Path(__file__).parent / 'fixtures'
    file = root / 'evidence/synthetic-orders.pptx'
    sources = {}
    for source in (root / 'organization/sources').glob('*.md'):
        sources['sources/' + source.name] = source.read_text(encoding='utf-8')
    return {
        'source': {'name': 'synthetic-orders.pptx',
                   'content_base64': base64.b64encode(file.read_bytes()).decode('ascii')},
        'assessment': read_json(root / 'evidence/synthetic-assessment.json'),
        'decision': read_json(root / 'decision/synthetic-order-decision.json'),
        'organization_pack': read_json(root / 'organization/synthetic-organization-pack.json'),
        'organization_context': read_json(root / 'organization/synthetic-organization-context.json'),
        'design_details': read_json(root / 'decision/synthetic-order-design-details.json'),
        'dependencies': read_json(root / 'decision/synthetic-order-dependencies.json'),
        'organization_sources': sources,
    }


def import_bundle(package, *, demonstration=False):
    """Open one bounded local workbench export, without running or trusting it."""
    if not isinstance(package, dict) or set(package) != {'content_base64'}:
        fail('REVIEW_BUNDLE', 'Provide the base64 review bundle')
    encoded = package['content_base64']
    if not isinstance(encoded, str) or len(encoded) > 15 * 1024 * 1024:
        fail('REVIEW_LIMIT', 'Review archive exceeds the upload limit')
    try:
        body = base64.b64decode(encoded, validate=True)
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            infos = archive.infolist()
            if len(infos) > 130 or sum(x.file_size for x in infos) > 35 * 1024 * 1024:
                fail('REVIEW_BUNDLE', 'Archive contains too many or oversized entries')
            names = set()
            for info in infos:
                parts = PurePosixPath(info.filename).parts
                if (info.filename.startswith('/') or '\\' in info.filename or
                        not parts or '..' in parts or info.filename in names or
                        stat.S_ISLNK(info.external_attr >> 16)):
                    fail('REVIEW_BUNDLE', 'Archive contains unsafe or duplicate paths')
                names.add(info.filename)
            member = next((m for m in SOURCE_MEMBERS if m in names), 'inputs/source.pptx')
            if member not in names or 'inputs/assessment.json' not in names:
                fail('REVIEW_BUNDLE', 'Replay archive requires inputs/source.pptx (or inputs/source.pdf) and inputs/assessment.json')
            from .email_documents import without_bcc
            original = without_bcc(archive.read(member))[0]   # review F-01 (a bundle exported before the removal)
            if not original or len(original) > MAX_SOURCE:
                fail('REVIEW_LIMIT', 'PowerPoint exceeds the review size limit')
            _synthetic_only(original, demonstration)
            metadata = loads(archive.read('metadata.json').decode('utf-8')) if 'metadata.json' in names else {}
            default = member[len('inputs/'):]
            name = metadata.get('source_name', default) if isinstance(metadata, dict) else default
            result = {'source': {'name': name, 'content_base64': base64.b64encode(original).decode('ascii')}}
            for key, filename in INPUT_FILES.items():
                member = 'inputs/' + filename
                if member in names:
                    info = archive.getinfo(member)
                    if info.file_size > MAX_JSON:
                        fail('REVIEW_LIMIT', 'Imported JSON exceeds the 2 MiB limit')
                    result[key] = loads(archive.read(member).decode('utf-8'))
            org_files = {}
            for name in names:
                if name.startswith('inputs/sources/') and not name.endswith('/'):
                    relative = name[len('inputs/'):]
                    org_files[relative] = archive.read(name).decode('utf-8')
            _validate_sources(org_files)
            if org_files:
                result['organization_sources'] = org_files
            return result
    except (zipfile.BadZipFile, UnicodeError, KeyError, RuntimeError, ValueError) as exc:
        fail('REVIEW_BUNDLE', 'Invalid local review archive: ' + type(exc).__name__)


def _preview_pdf(raw):
    """v1.30: pages instead of slides. A page without extractable text (most often scanned) is listed with
    ``no_text`` and ``not_extracted``; nothing on it was read."""
    from .pdf_text import page_gaps, read
    parsed = read(raw)
    rows = []
    for page in parsed['pages']:
        text = page['text']
        row = {'number': page['number'], 'text': text[:5000], 'truncated': len(text) > 5000}
        gaps = page_gaps(page)
        if gaps:
            row['not_extracted'] = gaps
        if not text:
            row['no_text'] = True
            if page['images'] or page['inline_images']:
                row['likely_scanned'] = True
        rows.append(row)
    answer = {'source_sha256': parsed['sha256'], 'type': 'pdf', 'pages': rows,
              'pages_without_text': [r['number'] for r in rows if r.get('no_text')],
              'visual_content': 'NOT_EXTRACTED', 'interpretation': 'NOT_PERFORMED'}
    if parsed['active_content']:
        answer['active_content'] = parsed['active_content']
    return answer


def preview(document, *, demonstration=False):
    raw = _source(document)
    _synthetic_only(raw, demonstration)
    if source_suffix(raw) == '.pdf':
        return _preview_pdf(raw)
    suffix = source_suffix(raw, document['name'])
    if suffix != '.pptx':
        # v1.31: every other type through iaf.documents: units by kind (sections, blocks, slides, sheets) with gaps.
        from .documents import preview as document_preview, read
        return document_preview(read(raw, suffix[1:]))
    with tempfile.TemporaryDirectory(prefix='iaf-review-index-') as folder:
        source = Path(folder) / 'source.pptx'
        source.write_bytes(raw)
        slides = extract_slide_text(source)
        inventory = slide_inventory(source)['slides']
        charts = extract_chart_text(source)
    rows = []
    for k, v in sorted(slides.items()):
        row = {'number': k, 'text': v[:5000], 'truncated': len(v) > 5000}
        # Additive keys, only when there is something the intake did not read (text-only decks unchanged).
        if inventory[k]['hidden']:
            row['hidden'] = True
        gaps = dict(inventory[k]['not_extracted'])
        if inventory[k]['notes_status'] != 'NONE':
            gaps['speaker_notes'] = 1
        if gaps:
            row['not_extracted'] = gaps
        if charts.get(k):  # chart data read from the chart part's cache (decks without charts unchanged)
            row['charts'] = [text[:5000] for text in charts[k]]
        if inventory[k].get('text_warnings'):  # v1.31: extracted text probably not visible (still quotable)
            row['text_warnings'] = warning_counts(inventory[k]['text_warnings'])
        rows.append(row)
    return {'source_sha256': hashlib.sha256(raw).hexdigest(), 'slides': rows,
            'visual_content': 'NOT_EXTRACTED', 'interpretation': 'NOT_PERFORMED'}


def interfaces(data, *, demonstration=False):
    """Interface inventory of a PowerPoint source (ADR-038). ``source`` alone: the tables read and the proposal;
    with ``tables``: the systems these tables name and the tables that share no identifier; with ``confirmation``: the inventory. Nothing is stored."""
    from . import interface_inventory
    from .pptx_tables import read_tables
    if not isinstance(data, dict) or 'source' not in data or not set(data) < {'source', 'tables', 'confirmation'}:
        fail('REQUEST_INVALID', 'Source required, then either the tables or the confirmation')
    raw = _source(data['source'])
    _synthetic_only(raw, demonstration)
    if source_suffix(raw, data['source']['name']) != '.pptx':
        fail('REVIEW_SOURCE', 'The interface inventory reads PowerPoint tables only')
    with tempfile.TemporaryDirectory(prefix='iaf-review-tables-') as folder:
        source = Path(folder) / 'source.pptx'
        source.write_bytes(raw)
        read = read_tables(source)
        if 'confirmation' in data:
            return interface_inventory.inventory(read, data['confirmation'])
        if 'tables' in data:
            return {'systems': interface_inventory.systems(read, data['tables']),
                    'unlinked': interface_inventory.unlinked(read, data['tables'])}
        return {**interface_inventory.propose(read, source),
                'tables': [{'slide': t['slide'], 'table': t['table'], 'hidden': t['hidden'], 'row_count': len(t['rows']),
                            'rows': [[c['text'] for c in r['cells']] for r in t['rows'][:PREVIEW_ROWS]]} for t in read['tables']]}


def preanalysis(data, *, demonstration=False):
    """Pre-analysis of one PowerPoint source (ADR-039). ``source``, with an optional confirmation of another deck to
    reuse in ``previous``: the draft to confirm. With ``confirmation``: the document. Nothing is stored."""
    from . import preanalysis as draft
    if not isinstance(data, dict) or 'source' not in data or not any(
            set(data) <= {'source'} | extra for extra in ({'previous'}, {'confirmation', 'settings', 'rules'})):
        fail('REQUEST_INVALID', 'Source required, then either a confirmation to reuse or the confirmation of this deck')
    raw = _source(data['source'])
    _synthetic_only(raw, demonstration)
    if source_suffix(raw, data['source']['name']) != '.pptx':
        fail('REVIEW_SOURCE', 'The pre-analysis reads PowerPoint tables only')
    with tempfile.TemporaryDirectory(prefix='iaf-review-draft-') as folder:
        source = Path(folder) / 'source.pptx'
        source.write_bytes(raw)
        if 'confirmation' not in data:
            return draft.propose(source, data['source']['name'], data.get('previous'))
        blocks = draft.document([draft.subject(source, data['confirmation'], data.get('settings'), data.get('rules'))])
        return {'markdown': draft.markdown(blocks), 'html': draft.html(blocks),
                'confirmation': draft.refreshed(source, data['confirmation'])}


PREVIEW_ROWS = 8   # rows of each table shown to confirm its header and columns
LLM_CALL_RECORDS = '_llm_call_records'   # internal key of create/replay data, never accepted from the page
LLM_CALLS_FILE = 'llm-call-provenance.json'
SOURCE_DOWNLOAD = '_source_download'      # v1.31: provenance of a source downloaded by this server (internal key)
SOURCE_DOWNLOAD_FILE = 'source-download.json'


def _append_provenance_annex(report_path, provenance, calls=None):
    """Make Studio repinning and LLM-origin items visible in the evidence review itself."""
    if not report_path.is_file():
        return
    lines = ['', tr('## Studio provenance'), '']
    if provenance['repin_changes']:
        lines.append(tr("**Fingerprints recomputed by the Studio: {count}** — the dossier is not pinned "
                        "as the author supplied it; each recomputation is listed in `inputs/studio-provenance.json`.").format(
                        count=len(provenance['repin_changes'])))
        lines.append('')
        lines.append(tr('| File | Field | Previous fingerprint | New fingerprint |'))
        lines.append('|---|---|---|---|')
        for c in provenance['repin_changes']:
            lines.append('| ' + c['file'].replace('|', '/') + ' | ' + c['field'].replace('|', '/') + ' | `' + (c['from'] or tr('(absent)'))[:16]
                         + '…` | `' + c['to'][:16] + '…` |')
    else:
        lines.append(tr('Fingerprints supplied by the author (no recomputation by the Studio).'))
    lines.append('')
    if provenance['llm_applied']:
        claims = sorted(a['id'] for a in provenance['llm_applied'] if a['kind'] == 'claim')
        controls = sorted(a['id'] for a in provenance['llm_applied'] if a['kind'] == 'control')
        lines.append(tr('**Items derived from language-model proposals, validated by the user: {count}.** '
                        'They are counted above as declarations; their origin is a model, not the architect.').format(
                        count=len(provenance['llm_applied'])))
        if claims:
            lines.append(tr('- Claims: {ids}').format(ids=', '.join(claims)))
        if controls:
            lines.append(tr('- Controls: {ids}').format(ids=', '.join(controls)))
    else:
        lines.append(tr('No claim or control derived from a language-model proposal.'))
    if calls:
        lines.append('')
        lines.append(tr('**Model calls made by the local Studio server: {count}** (recorded in `inputs/llm-call-provenance.json`; '
                        'credentials from the server environment, consent given per call).').format(count=len(calls)))
        for c in calls:
            lines.append('- `' + str(c.get('call_id')) + '`: ' + str(c.get('provider')) + ' → ' + str(c.get('endpoint_host'))
                         + ', ' + str(c.get('operation')) + ', ' + str(c.get('classification')) + ', '
                         + tr('request `{sha}`').format(sha=str(c.get('request_sha256'))[:16] + '…'))
    with report_path.open('a', encoding='utf-8', newline='\n') as handle:
        handle.write('\n'.join(lines) + '\n')


RESULT_EXCLUDED_META = ('id', 'created_at', 'origin')
REPRODUCED = ('IDENTICAL', 'IDENTICAL_LEGACY_SCOPE_ORDER')


def _tree(folder, parts=('inputs', 'evidence', 'reports')):
    rows = {}
    for part in parts:
        base = folder / part
        for file in sorted(base.rglob('*')) if base.is_dir() else []:
            if file.is_file() and not file.is_symlink():
                rows[file.relative_to(folder).as_posix()] = hashlib.sha256(file.read_bytes()).hexdigest()
    return rows


def result_fingerprint(folder, meta):
    """Fingerprint of a review's result: every input, evidence and report file plus the derived
    metadata (identity, creation time and origin excluded). Stable across a move of the folder."""
    return digest({'files': _tree(folder), 'metadata': {k: v for k, v in meta.items() if k not in RESULT_EXCLUDED_META}})


def _source_gaps(source):
    """What the intake did not read in this source; empty (no report section) for text-only decks and PDFs."""
    from .architecture_assessment import source_gaps
    return source_gaps(source)


def _build(stage, data, raw, sources, style, provenance):
    """Write the inputs of one review into ``stage`` and compute its evidence and reports.
    Returns the derived metadata (no identity, time or origin). Shared by create and replay."""
    inputs = stage / 'inputs'
    inputs.mkdir(mode=0o700)
    source = inputs / ('source' + source_suffix(raw, data['source']['name']))
    source.write_bytes(raw)
    source.chmod(0o600)
    files = {k: _write_json(inputs, k, data.get(k)) for k in INPUT_FILES}
    for name, content in sources.items():
        loc = inputs / name
        loc.parent.mkdir(exist_ok=True)
        loc.write_text(content, encoding='utf-8', newline='\n')
        loc.chmod(0o600)
    # Check source quotes before allowing any comparison of alternatives. v1.27.0: the evidence
    # report is rendered from the canonical form of the result (as the decision reports already
    # are from the stored files), so it no longer depends on the key order the client sent and a
    # review can be recomputed byte for byte from its stored inputs (ADR-033 step 3).
    assessed = loads(canonical(analyze_evidence(data['assessment'], source)).decode('utf-8'))
    evidence_path = stage / 'evidence'
    evidence_path.mkdir()
    atomic_json(evidence_path / 'result.json', assessed)
    (evidence_path / 'REVIEW.md').write_text(render_report(assessed, gaps=_source_gaps(source)) + '\n', encoding='utf-8', newline='\n')
    status = 'EVIDENCE_ONLY'
    candidate = None
    risks = None
    open_points = None
    summary = {}
    if files['decision'] is not None:
        reports = stage / 'reports'
        kwargs = dict(
            rulebook_file=files['rulebook'], context_file=files['context'],
            stress_file=files['stress'], dependencies_file=files['dependencies'],
            design_details_file=files['design_details'],
            organization_pack_file=files['organization_pack'],
            organization_context_file=files['organization_context'],
            # v1.22: only with a pack; otherwise run() refused every decision review without one.
            organization_source_root=inputs if files['organization_pack'] is not None else None,
            semantic_bridge_file=files['semantic_bridge'],
            technical_warrants_file=files['technical_warrants'],
            style=style, calm_export=True,
        )
        summary = review_decision(files['decision'], source, files['assessment'], reports, **kwargs)
        status = summary['status']
        candidate = summary['candidate']
        risks = summary['risks']
        open_points = summary['design_open_points']
    if style is not None:
        atomic_json(inputs / 'style.json', {'schema': 'integration-style/0.1', 'id': style, 'style': style, 'interaction': 'unknown',
                                            'cardinality': 'unknown', 'qos': {'delivery_guarantee': 'unknown', 'ordering': 'unknown'}})
    classification = data['assessment']['classification']
    meta = {
        'title': data['assessment']['title'], 'source_name': data['source']['name'],
        'classification': classification,
        'status': status, 'candidate': candidate, 'risks': risks,
        'open_points': open_points, 'style': style,
        'reference_controls_not_addressed': (summary.get('reference_controls_not_addressed')
                                             if files['decision'] is not None else None),
        'source_sha256': hashlib.sha256(raw).hexdigest(),
        'assessment_sha256': digest(data['assessment']),
        'decision_sha256': digest(data['decision']) if files['decision'] else None,
        'human_approval': 'NOT_RECORDED',
        'control_count': len(data['assessment']['controls']),
        'review_completeness': ('NO_CONTROLS_AUTHORED' if not data['assessment']['controls']
                                else 'CURATED_CONTROLS_NOT_INDEPENDENTLY_APPROVED'),
        'verified_text_claims': sum(c['source_status'] == 'QUOTE_PRESENT' for c in assessed['claims']),
        'claim_count': len(assessed['claims']),
        'design_generated': (stage / 'reports/HLD-DRAFT.md').is_file(),
        'no_automatic_architecture_approval': True,
        'pin_mode': 'STUDIO_REPINNED' if provenance['repin_changes'] else 'AUTHOR_PINNED',
        'repinned_fields': len(provenance['repin_changes']),
        'llm_applied_items': len(provenance['llm_applied']),
        'llm_applied_claim_ids': sorted(a['id'] for a in provenance['llm_applied'] if a['kind'] == 'claim'),
        'llm_applied_control_ids': sorted(a['id'] for a in provenance['llm_applied'] if a['kind'] == 'control'),
    }
    atomic_json(inputs / 'studio-provenance.json', {'schema': 'studio-provenance/0.1', **provenance,
                                                    'note': 'Declared by the Studio client; items are proposals validated by the user, not facts.'})
    download = data.get(SOURCE_DOWNLOAD)
    if download:   # additive (v1.31): reviews of a local file are unchanged
        atomic_json(inputs / SOURCE_DOWNLOAD_FILE, download)
        meta['source_download'] = {k: download.get(k) for k in ('download_id', 'kind', 'url', 'host', 'fetched_at', 'sha256')}
    calls = data.get(LLM_CALL_RECORDS)
    if calls:   # additive: reviews without a server-side model call are unchanged
        atomic_json(inputs / LLM_CALLS_FILE, {'schema': 'studio-llm-calls/0.1', 'calls': calls,
                                              'note': 'Model calls made by the local Studio server; their responses are proposals, not facts.'})
        meta['llm_call_ids'] = [c['call_id'] for c in calls]
    for report in (stage / 'evidence' / 'REVIEW.md', stage / 'reports' / 'DECISION-REVIEW.md'):
        _append_provenance_annex(report, provenance, calls)
    return meta


def stored_inputs(folder):
    """The inputs of a saved review, as ``create`` received them (for replay)."""
    from .model import FrameworkError as _Error
    meta = read_json(folder / 'metadata.json')
    inputs = folder / 'inputs'
    data = {'source': {'name': meta.get('source_name', 'source.pptx'), 'content_base64': ''}}
    for key, filename in INPUT_FILES.items():
        if (inputs / filename).is_file():
            data[key] = read_json(inputs / filename)
    sources = {}
    for file in sorted((inputs / 'sources').glob('*')) if (inputs / 'sources').is_dir() else []:
        if file.is_file():
            sources['sources/' + file.name] = file.read_text(encoding='utf-8')
    style = read_json(inputs / 'style.json')['style'] if (inputs / 'style.json').is_file() else None
    if (inputs / LLM_CALLS_FILE).is_file():
        data[LLM_CALL_RECORDS] = read_json(inputs / LLM_CALLS_FILE).get('calls')
    if (inputs / SOURCE_DOWNLOAD_FILE).is_file():
        data[SOURCE_DOWNLOAD] = read_json(inputs / SOURCE_DOWNLOAD_FILE)
    provenance = {'repin_changes': [], 'llm_applied': []}
    if (inputs / 'studio-provenance.json').is_file():
        recorded = read_json(inputs / 'studio-provenance.json')
        try:
            provenance = check_studio_provenance({k: recorded.get(k) for k in ('repin_changes', 'llm_applied')})
        except _Error:
            pass
    stored = stored_source(inputs)
    return meta, data, stored.read_bytes(), sources, style, provenance


_SCOPE_LITERAL = re.compile(r"\(\{[^{}()]*\}\)")


def _sorted_scope_literals(text):
    """Before v1.27.0 the evidence report printed each fact scope in the key order the client sent,
    which the stored (canonical) inputs no longer carry. Rewrite every ``({'k': 'v', ...})``
    literal with sorted keys so that such a legacy report can still be compared exactly."""
    import ast

    def ordered(match):
        try:
            value = ast.literal_eval(match.group(0)[1:-1])
        except (ValueError, SyntaxError):
            return match.group(0)
        return '(' + repr(dict(sorted(value.items()))) + ')' if isinstance(value, dict) else match.group(0)
    return _SCOPE_LITERAL.sub(ordered, text)


def _legacy_equivalent(folder, stage, meta, derived):
    """True when the only difference is the scope key order of the legacy evidence report."""
    if {k: v for k, v in meta.items() if k not in RESULT_EXCLUDED_META} != \
            {k: v for k, v in derived.items() if k not in RESULT_EXCLUDED_META}:
        return False
    stored, fresh = _tree(folder), _tree(stage)
    name = 'evidence/REVIEW.md'
    if set(stored) != set(fresh) or any(stored[k] != fresh[k] for k in stored if k != name):
        return False
    return _sorted_scope_literals((folder / name).read_text(encoding='utf-8')) == (stage / name).read_text(encoding='utf-8')


def replay_review(folder):
    """Recompute a saved review from its own inputs and compare the result fingerprint.

    Returns ``{state, stored_sha256, recomputed_sha256, language}``. ``IDENTICAL``: the current
    engine recomputes every input, evidence and report file and the derived metadata byte for
    byte. ``IDENTICAL_LEGACY_SCOPE_ORDER``: a pre-1.27 review whose only difference is the key
    order of the fact scopes printed in its evidence report (every other file and the metadata are
    byte-identical). ``INPUTS_TAMPERED``: an input no longer matches the fingerprints pinned in the
    metadata. ``RESULT_CHANGED``: inputs intact, different result (an edited report, or an engine
    that computes differently: the two cannot be told apart, as in ADR-032)."""
    from .i18n import current as current_language, language as report_language
    meta, data, raw, sources, style, provenance = stored_inputs(folder)
    stored = result_fingerprint(folder, meta)
    if (hashlib.sha256(raw).hexdigest() != meta.get('source_sha256')
            or digest(data.get('assessment')) != meta.get('assessment_sha256')
            or (digest(data['decision']) if data.get('decision') is not None else None) != meta.get('decision_sha256')):
        return {'state': 'INPUTS_TAMPERED', 'stored_sha256': stored, 'recomputed_sha256': None, 'language': None}
    recomputed = None
    first = current_language()
    for lang in [first] + [x for x in ('en', 'fr') if x != first]:
        with tempfile.TemporaryDirectory(prefix='iaf-review-replay-') as temp:
            stage = Path(temp) / 'case'
            stage.mkdir()
            try:
                with report_language(lang):
                    derived = _build(stage, data, raw, sources, style, provenance)
            except FrameworkError as exc:
                return {'state': 'RESULT_CHANGED', 'stored_sha256': stored, 'recomputed_sha256': None,
                        'language': lang, 'error': exc.code}
            value = result_fingerprint(stage, derived)
            legacy = value != stored and _legacy_equivalent(folder, stage, meta, derived)
        recomputed = recomputed or value
        if value == stored:
            return {'state': 'IDENTICAL', 'stored_sha256': stored, 'recomputed_sha256': value, 'language': lang}
        if legacy:
            return {'state': 'IDENTICAL_LEGACY_SCOPE_ORDER', 'stored_sha256': stored, 'recomputed_sha256': value,
                    'language': lang}
    return {'state': 'RESULT_CHANGED', 'stored_sha256': stored, 'recomputed_sha256': recomputed, 'language': None}


class ReviewWorkbench:
    def __init__(self, project_root, *, demonstration=False):
        from .dossier_store import Layout
        self.project_root = Path(project_root)
        self.project_root.mkdir(mode=0o700, parents=True, exist_ok=True)
        # ADR-033 step 3: reviews live in <root>/dossiers/r-...; the pre-1.27 folder
        # <root>/review-workbench is read (never written) until `iaf migrate-dossiers`.
        self.layout = Layout(self.project_root)
        self.root = self.layout.base
        self.demonstration = demonstration

    def _audit(self, event, identifier, **details):
        from .audit_log import append
        append(self.project_root, event, identifier, **details)

    def _locate(self, identifier):
        if not isinstance(identifier, str) or not CASE_ID.fullmatch(identifier):
            fail('NOT_FOUND', 'Unknown local review')
        case, legacy = self.layout.locate(identifier, 'review')
        if not case.is_dir() or case.is_symlink():
            fail('NOT_FOUND', 'Unknown local review')
        return case, legacy

    def _case(self, identifier):
        return self._locate(identifier)[0]

    def _writable(self, identifier):
        from .dossier_store import writable
        return writable(*self._locate(identifier))

    def is_legacy(self, identifier):
        return self._locate(identifier)[1]

    def lock(self, folder, *, archiving=False):
        """Per-review lock (same helper as the design dossiers). A concurrent write is REVIEW_BUSY (409)."""
        from .dossier_store import dossier_lock
        return dossier_lock(folder, busy_code='REVIEW_BUSY', busy_message='Another operation on this review is in progress',
                            missing_message='Unknown local review', archiving=archiving)

    def list(self):
        cases = []
        for item, legacy in self.layout.iter_active('review'):
            try:
                meta = read_json(item / 'metadata.json')
                if meta['id'] == item.name:
                    cases.append({**meta, 'storage': 'LEGACY_READ_ONLY' if legacy else 'DOSSIER_STORE'})
            except (FrameworkError, OSError, ValueError, KeyError, TypeError):
                continue
        cases.sort(key=lambda item: item['created_at'], reverse=True)
        return {'cases': cases[:100]}

    ARCHIVE = '_archived'

    def moving(self):
        # T-F06: one move lock for every dossier of the root (see Pilot.moving). Lock order:
        # this lock first, then the review lock, never the reverse.
        return self.layout.moving()

    def archive(self, identifier):
        """T-E06: move a saved review out of the list, reversibly (``dossiers/_archived``)."""
        if not isinstance(identifier, str) or not CASE_ID.fullmatch(identifier):
            fail('NOT_FOUND', 'Unknown local review')
        with self.moving():
            folder = self._writable(identifier)
            target = self.layout.archived(identifier, 'review')
            if target.exists() or self.layout.legacy_archived(identifier, 'review').exists():
                fail('ARCHIVE_EXISTS', 'An archived review with this identity already exists')
            # archiving=True: an archive interrupted after its note was written is completed here.
            with self.lock(folder, archiving=True):
                metadata = read_json(folder / 'metadata.json')
                note = {'schema': 'review-archive/0.1', 'id': identifier, 'title': metadata.get('title', identifier),
                        'archived_at': datetime.now(timezone.utc).isoformat()}
                target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                # Written under the review lock: from here on no writer proceeds on this review.
                atomic_json(folder / 'archived.json', note)
            # Moved after release (Windows refuses to rename a folder holding an open lock file).
            replace_with_retry(folder, target, 'REVIEW_BUSY')
        self._audit('review.archive', identifier)
        return note

    def archived(self):
        rows = []
        for item, legacy in self.layout.iter_archived('review'):
            storage = 'LEGACY_READ_ONLY' if legacy else 'DOSSIER_STORE'
            try:
                rows.append({**read_json(item / 'archived.json'), 'storage': storage})
            except Exception:
                rows.append({'id': item.name, 'title': item.name, 'archived_at': None, 'storage': storage})
        return {'archived': rows}

    def restore(self, identifier):
        from .dossier_store import writable
        if not isinstance(identifier, str) or not CASE_ID.fullmatch(identifier):
            fail('NOT_FOUND', 'Unknown archived review')
        with self.moving():
            source, legacy = self.layout.locate_archived(identifier, 'review')
            if not source.is_dir() or source.is_symlink():
                fail('NOT_FOUND', 'Unknown archived review')
            writable(source, legacy)
            target = self.layout.active(identifier, 'review')
            if target.exists() or self.layout.legacy_active(identifier, 'review').exists():
                fail('ARCHIVE_EXISTS', 'An active review with this identity already exists')
            replace_with_retry(source, target, 'REVIEW_BUSY')
            (target / 'archived.json').unlink(missing_ok=True)
        self._audit('review.restore', identifier)
        return self.get(identifier)

    @staticmethod
    @contextlib.contextmanager
    def vanished_is_not_found(folder):
        """A lock-free read that loses a race with an archive or restore (the folder moved while it
        was being read) is a clean NOT_FOUND (404), never READ_ERROR (422)."""
        try:
            yield
        except FrameworkError as exc:
            if exc.code == 'READ_ERROR' and not (folder / 'metadata.json').is_file():
                fail('NOT_FOUND', 'The review was archived or restored during the request')
            raise

    def get(self, identifier, tolerate_broken_chain=False):
        folder = self._locate(identifier)[0]
        with self.vanished_is_not_found(folder):
            return self._get(identifier, tolerate_broken_chain)

    def _get(self, identifier, tolerate_broken_chain=False):
        """One review. ``tolerate_broken_chain`` (the workbench's read only) reports a broken
        decision-record chain in ``decision_chain`` instead of refusing the review; recording a
        decision keeps refusing it (DOSSIER_INTEGRITY)."""
        from .dossier_store import approval_summary, blocked_approval, decision_chain
        folder, legacy = self._locate(identifier)
        metadata = read_json(folder / 'metadata.json')
        reports = {}
        for file in sorted([*(folder / 'reports').glob('*.md'), *(folder / 'reports').glob('CALM-REVIEW.json')]):
            if file.is_file() and file.stat().st_size <= MAX_JSON:
                reports[file.name] = file.read_text(encoding='utf-8')
        if metadata['status'] == 'EVIDENCE_ONLY':
            reports['EVIDENCE-REVIEW.md'] = (folder / 'evidence' / 'REVIEW.md').read_text(encoding='utf-8')
        records, chain = decision_chain(folder)
        if chain['status'] == 'BROKEN' and not tolerate_broken_chain:
            fail('DOSSIER_INTEGRITY', chain['message'])
        for record in records:
            if record['dossier'] != {'id': identifier, 'kind': 'review'}:
                fail('DOSSIER_INTEGRITY', 'Decision record does not belong to this review')
        approval = approval_summary(records, chain) if chain['status'] != 'BROKEN' else blocked_approval(chain)
        return {'metadata': metadata, 'reports': reports, 'decisions': records, 'approval': approval,
                'decision_chain': chain, 'storage': 'LEGACY_READ_ONLY' if legacy else 'DOSSIER_STORE'}

    def decide(self, identifier, request, signer=None):
        """Record the review's decision or minutes (ADR-033 step 3), in the record format shared
        with design dossiers. Declared by the local OS account, not authenticated; the case
        itself stays immutable. The review is recomputed first: a decision only rests on a
        result the current engine reproduces byte for byte (as ADR-032 requires for designs)."""
        from .dossier_store import append_decision
        if (not isinstance(request, dict) or not {'outcome', 'expected_records', 'confirmed'} <= set(request)
                or not set(request) <= {'outcome', 'rationale', 'minutes', 'exceptions', 'expected_records', 'confirmed'}
                or request['confirmed'] is not True):
            fail('DECISION_CONFIRMATION', 'Explicit user confirmation and the expected number of records are required')
        if not isinstance(identifier, str) or not CASE_ID.fullmatch(identifier):
            fail('NOT_FOUND', 'Unknown local review')
        folder = self._writable(identifier)
        with self.lock(folder):
            meta = read_json(folder / 'metadata.json')
            if self.demonstration and meta.get('classification') != 'synthetic':
                fail('REVIEW_DEMO_ONLY', 'Synthetic-only preview refuses internal or restricted data')
            replayed = replay_review(folder)
            if replayed['state'] not in REPRODUCED:
                fail('REVIEW_RESULT_CHANGED', 'The current engine does not reproduce this review (' + replayed['state']
                     + '); run a new review from its inputs before recording a decision')
            record = append_decision(folder, identifier, 'review', outcome=request['outcome'],
                rationale=request.get('rationale'), minutes=request.get('minutes'),
                exceptions=request.get('exceptions') or [], expected_records=request['expected_records'],
                target={'status': meta['status'], 'candidate': meta.get('candidate'),
                        'source_sha256': meta['source_sha256'], 'assessment_sha256': meta['assessment_sha256'],
                        'decision_sha256': meta.get('decision_sha256'), 'result_sha256': replayed['stored_sha256']},
                signer=signer)
        self._audit('review.decide', identifier, outcome=record['outcome'], seq=record['seq'],
                    result_sha256=record['target']['result_sha256'], supersedes_previous=record['previous'] is not None)
        return self.get(identifier)

    def export(self, identifier, *, include_source=False):
        folder = self._case(identifier)
        from .dossier_store import decision_chain
        from .decision_signing import export_provenance  # ADR-036: signatures and trust files
        records, chain = decision_chain(folder)
        if chain['status'] == 'BROKEN' and chain.get('cause') == 'SIGNATURE_INVALID':
            fail('DOSSIER_INTEGRITY', chain['message'])  # same rule as a design export (ADR-036)
        payload = _zip_from_folder(folder, include_source=include_source,
                                   extra={'decision-signatures.json': canonical(export_provenance(chain, records))})
        self._audit('review.export', identifier, include_source=bool(include_source),
                    bundle_sha256=hashlib.sha256(payload).hexdigest())
        return payload

    def create(self, data):
        from .dossier_store import write_manifest
        if not isinstance(data, dict) or not set(data) <= (set(INPUT_FILES) | {'source', 'organization_sources', 'style', 'studio_provenance', 'origin',
                                                                               'llm_calls', 'source_download'}):
            fail('REVIEW_INPUT', 'Unknown local review fields')
        origin = None
        if data.get('origin') is not None:
            # v1.23: a review seeded from a design dossier keeps a verified pin to it.
            from .dossiers import verify_design_origin
            from .pilot import Pilot
            origin = verify_design_origin(Pilot(self.project_root, demonstration=self.demonstration),
                                          data['origin'], data.get('decision'))
        # v1.30: model calls made by this server for the review (``iaf app --allow-llm-calls``), by identifier;
        # their provenance is read from the server's own call store, never taken from the page.
        from .assist_call import records as call_records
        calls = call_records(self.project_root, data.get('llm_calls'))
        download_id = data.get('source_download')
        data = {k: v for k, v in data.items() if k not in ('origin', 'llm_calls', 'source_download')}
        if calls:
            data[LLM_CALL_RECORDS] = calls
        provenance = check_studio_provenance(data.get('studio_provenance'))
        # LLM-applied identifiers must still exist in the submitted assessment: a provenance
        # record pointing at nothing is either stale or forged.
        if isinstance(data.get('assessment'), dict):
            present = {('claim', c.get('id')) for c in data['assessment'].get('claims', []) if isinstance(c, dict)} | \
                      {('control', c.get('id')) for c in data['assessment'].get('controls', []) if isinstance(c, dict)}
            missing = [a['id'] for a in provenance['llm_applied'] if (a['kind'], a['id']) not in present]
            if missing:
                fail('REVIEW_PROVENANCE', 'LLM provenance refers to absent items: ' + ', '.join(sorted(missing)[:10]))
        style = data.get('style') or None
        if style is not None:
            from .styles import STYLE_IDS
            if not isinstance(style, str) or style not in STYLE_IDS:
                fail('REVIEW_INPUT', 'Unknown integration style')
        if not isinstance(data.get('assessment'), dict):
            fail('REVIEW_INPUT', 'The source assessment JSON is required')
        for left, right in OPTIONAL_PAIRS:
            if (data.get(left) is None) != (data.get(right) is None):
                fail('REVIEW_PAIR', 'Supply both ' + left + ' and ' + right)
        if data.get('decision') is None and any(data.get(x) is not None for x in INPUT_FILES if x != 'assessment'):
            fail('REVIEW_PAIR', 'Advanced inputs require the decision JSON')
        if data.get('organization_pack') is None and (data.get('organization_sources') or data.get('semantic_bridge')):
            fail('REVIEW_PAIR', 'Organization snapshots require an organization pack')
        sources = data.get('organization_sources') or {}
        _validate_sources(sources)
        raw = _source(data.get('source'))
        _synthetic_only(raw, self.demonstration)
        validate_assessment(data['assessment'])
        classification = data['assessment']['classification']
        # Review F-04: a model call attached to the review must have been made at the review's classification.
        for call in data.get(LLM_CALL_RECORDS) or []:
            if call.get('classification') != classification:
                fail('CLASSIFICATION_MISMATCH', 'Model call ' + str(call.get('call_id')) + ' was made as '
                     + str(call.get('classification')) + ', not at the review classification ' + classification)
        if download_id is not None:
            # v1.31: the source came from a link downloaded by this server; its record must pin these exact bytes.
            from .source_links import record_for
            record = record_for(self.project_root, download_id, hashlib.sha256(raw).hexdigest())
            if record['classification'] != classification:
                fail('LINK_CLASSIFICATION', 'The download was consented as ' + record['classification']
                     + '; the assessment is ' + classification)
            data[SOURCE_DOWNLOAD] = record
        if self.demonstration and classification != 'synthetic':
            fail('REVIEW_DEMO_ONLY', 'Synthetic-only preview refuses internal or restricted data')
        # Preserve the existing prohibition against writing classified reviews into Git.
        if classification != 'synthetic' and any((p / '.git').exists() for p in [self.root.resolve(), *self.root.resolve().parents]):
            fail('REVIEW_RESTRICTED_GIT', 'Set a local review root outside a Git checkout for classified documents')
        case_id = 'r-' + secrets.token_hex(12)
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        stage = self.root / ('.staging-' + secrets.token_hex(12))
        stage.mkdir(mode=0o700)
        try:
            derived = _build(stage, data, raw, sources, style, provenance)
            created_at = datetime.now(timezone.utc).isoformat()
            meta = {'id': case_id, 'created_at': created_at, 'origin': origin, **derived}
            atomic_json(stage / 'metadata.json', meta)
            write_manifest(stage, case_id, 'review', created_at)
            replace_with_retry(stage, self.layout.active(case_id, 'review'), 'REVIEW_BUSY')
            self._audit('review.create', case_id, classification=classification, status=str(meta['status']),
                        source_sha256=meta['source_sha256'], assessment_sha256=meta['assessment_sha256'],
                        origin_kind=(origin or {}).get('kind'), origin_id=(origin or {}).get('project_id'),
                        **({'source_download': download_id} if download_id else {}))
            return meta
        finally:
            if stage.exists():
                shutil.rmtree(stage)


# ---------------------------------------------------------------- v1.19: upstream LLM assistance and repin from the Studio

def semantic_options(semantic):
    """ADR-037: what the Studio shows next to "Search by meaning" (no network call, no credential)."""
    if not semantic:
        return {'available': False}
    from .embeddings import availability
    from .knowledge import load_index
    return availability(semantic['index'], load_index())


def _semantic_retrieval(semantic):
    """Embedding index and embedder configured by ``iaf app --embedding-index``. Ticking the toggle is the
    consent for this call: the query goes to the transfer the index was built with, under its classification rules."""
    from .embeddings import BUILTIN, load as load_vectors, make_embedder
    vindex = load_vectors(semantic['index'])
    recorded = vindex.manifest['embedder']
    name = semantic.get('embedder') or recorded['name']
    if name not in BUILTIN and not semantic.get('embedder'):
        fail('PLUGIN_NOT_NAMED', 'The index was built by a plugin embedder: start the application with --embedder ' + recorded['name'])
    embedder = make_embedder(name, recorded['model'], send=semantic.get('send'))
    return {'vector_index': vindex, 'embedder': embedder, 'allow_private': embedder.transfer == 'private',
            'allow_external': embedder.transfer == 'public'}


def assist_prepare(data, *, demonstration=False, semantic=None, root=None):
    """Build a bounded assistance request from Studio inputs; nothing leaves the machine here, except the
    query embedding of an opted-in search by meaning (``semantic``, ADR-037) under its transfer rules.

    ``root`` (the Studio server): the prepared request is recorded there (hashes and classification only,
    ``assist_call.record_prepared``); a server-side call later takes its classification from that record.
    ``project`` names the saved dossier being edited: its stored classification must be the request's."""
    from .llm_assist import index_document, prepare, prompt
    from .styles import STYLE_IDS
    if not isinstance(data, dict) or not set(data) <= {'op', 'source', 'assessment', 'style', 'organization_pack', 'brief', 'classification',
                                                        'redact', 'acknowledge_restricted', 'visuals', 'allow_unredacted_visuals',
                                                        'semantic', 'project'}:
        fail('REVIEW_INPUT', 'Unknown assistance fields')
    if data.get('project') is not None and root is None:
        fail('REVIEW_INPUT', 'project only applies to a request prepared by the Studio server')
    op = data.get('op')
    style = data.get('style') or None
    if style is not None and style not in STYLE_IDS:
        fail('REVIEW_INPUT', 'Unknown integration style')
    by_meaning = data.get('semantic', False)
    if not isinstance(by_meaning, bool):
        fail('REVIEW_INPUT', 'semantic must be a boolean')
    if by_meaning and op != 'challenge':
        fail('REVIEW_INPUT', 'Search by meaning only applies to missing controls (challenge)')
    if by_meaning and not semantic:
        fail('SEMANTIC_DISABLED', 'No embedding index configured; start the application with --embedding-index')
    # v1.29: the model may also read the visuals (pictures, rendered slides). Default: text only, as before.
    visual_mode = data.get('visuals', 'none')
    if visual_mode not in ('none', 'embedded', 'rendered'):
        fail('REVIEW_INPUT', 'visuals must be none, embedded or rendered')
    if visual_mode != 'none' and op not in ('extract', 'prefill'):
        fail('REVIEW_INPUT', 'Visual reading only applies to fact extraction and answer pre-fill')
    if op == 'prefill' and style is not None:
        fail('REVIEW_INPUT', 'The pre-fill of the need takes no style: the pattern stays the architect\'s choice')
    allow_unredacted = data.get('allow_unredacted_visuals', False)
    if not isinstance(allow_unredacted, bool):
        fail('REVIEW_INPUT', 'allow_unredacted_visuals must be a boolean')
    kwargs = {'classification': data.get('classification')}
    # Redaction patterns typed in the Studio: bounded regexes applied to the document text
    # before it enters the prompt (same semantics as `llm-assist-prepare --redact`).
    redact = data.get('redact', [])
    if not isinstance(redact, list) or len(redact) > 20 or any(not isinstance(x, str) or not 1 <= len(x) <= 200 for x in redact):
        fail('REVIEW_INPUT', 'redact must be a list of at most 20 regex strings (1-200 characters)')
    for pattern in redact:
        try:
            re.compile(pattern)
        except re.error:
            fail('REVIEW_INPUT', 'Invalid redaction regex: ' + pattern[:40])
    kwargs['redact_patterns'] = redact
    if op in ('extract', 'prefill'):   # v1.32: prefill reads the document like extract (Design entry pre-fill)
        raw = _source(data.get('source'))
        _synthetic_only(raw, demonstration)
        # A restricted document is placed in full in the prompt: the user must acknowledge it
        # (the Studio shows the classification banner and asks for confirmation).
        if data.get('classification') == 'restricted' and data.get('acknowledge_restricted') is not True:
            fail('ASSIST_RESTRICTED', 'Restricted document: confirm explicitly that its text may be placed in a prompt (acknowledge_restricted)')
        if (visual_mode != 'none' and redact and (data.get('classification') or 'synthetic') != 'synthetic'
                and not allow_unredacted):
            fail('ASSIST_VISUAL_REDACTION', 'Redaction does not apply to images: choose text only, or confirm that the images leave unredacted')
        with tempfile.TemporaryDirectory(prefix='iaf-assist-') as folder:
            path = Path(folder) / ('source' + source_suffix(raw, data['source']['name']))
            path.write_bytes(raw)
            kwargs['document'] = index_document(path)
            if visual_mode != 'none':
                from .visual_units import collect
                kwargs['visuals'] = collect(path, visual_mode)
                kwargs['allow_unredacted_visuals'] = allow_unredacted
        if op == 'extract':
            kwargs['style'] = style
    elif op == 'challenge':
        if not isinstance(data.get('assessment'), dict):
            fail('REVIEW_INPUT', 'challenge requires the assessment JSON')
        kwargs['assessment'] = data['assessment']
        if style:
            from .styles import load_style
            kwargs['style'] = load_style(style)
        if isinstance(data.get('organization_pack'), dict):
            kwargs['organization_pack'] = data['organization_pack']
        if by_meaning:
            if demonstration and (data.get('classification') or data['assessment'].get('classification') or 'synthetic') != 'synthetic':
                fail('REVIEW_DEMO_ONLY', 'Synthetic-only preview')
            kwargs['retrieval'] = _semantic_retrieval(semantic)
    elif op == 'alternatives':
        if not isinstance(data.get('brief'), dict) or not style:
            fail('REVIEW_INPUT', 'alternatives requires a brief and a style')
        kwargs['brief'] = data['brief']
        kwargs['style'] = style
    else:
        fail('REVIEW_INPUT', 'Unknown assistance operation')
    request = prepare(op, **kwargs)
    if demonstration and request['classification'] != 'synthetic':
        fail('REVIEW_DEMO_ONLY', 'Synthetic-only preview')
    if root is not None:   # review F-04: the classification of a later server-side call comes from this record
        from .assist_call import record_prepared
        record_prepared(root, request, project=data.get('project'))
    from .prompt_safety import scan as scan_untrusted
    answer = {'request': request, 'prompt': prompt(request), 'request_sha256': digest(request), 'external_call': False,
              'untrusted_content_scan': scan_untrusted(request)}
    if 'visuals' in request:
        # The page makes no network call: the images are handed to the user, who attaches them to the
        # LLM tool together with the prompt. Each one is pinned by the SHA-256 listed in the request.
        from .visual_units import file_name
        block = request['visuals']
        answer['visuals'] = {'mode': block['mode'], 'image_count': block['image_count'], 'total_bytes': block['total_bytes'],
                             'render': block['render'], 'not_sent': block['not_sent'],
                             'rule': 'PUBLIC_TOOLS_SYNTHETIC_ONLY; INTERNAL_RESTRICTED_PRIVATE_AUTHORISED_ENDPOINT_ONLY; NO_REDACTION_ON_IMAGES',
                             'images': [{**ref, 'file_name': file_name(ref),
                                         'content_base64': base64.b64encode(unit['data']).decode('ascii')}
                                        for ref, unit in zip(block['images'], kwargs['visuals']['images'])]}
    return answer


def assist_visual_capabilities():
    from .visual_units import capabilities
    return capabilities()


def assist_import(data):
    from .llm_assist import validate_response, render, controls_draft
    from .knowledge import load_index
    if not isinstance(data, dict) or set(data) != {'request', 'response'}:
        fail('REVIEW_INPUT', 'Provide the request and the model response')
    request = data['request']
    if not isinstance(request, dict) or request.get('schema') != 'architecture-llm-assist-request/0.1':
        fail('REVIEW_INPUT', 'Not an assistance request')
    response = data['response']
    if isinstance(response, str):
        response = loads(response)
    proposals = validate_response(request, response)
    answer = {'proposals': proposals, 'markdown': render(proposals)}
    if request['operation'] == 'prefill':   # v1.32: pinned in the dossier's answer provenance when a proposal is accepted
        answer['response_sha256'] = digest(response)
    if request['operation'] == 'challenge':
        answer['controls_draft'] = controls_draft(proposals, load_index())
    return answer


def repin_inputs(data):
    """Recompute chained pins over in-memory Studio inputs (no file is written)."""
    from .repin import repin
    if not isinstance(data, dict) or not set(data) <= (set(INPUT_FILES) | {'source', 'allow_source_repin'}):
        fail('REVIEW_INPUT', 'Unknown repin fields')
    allow_source = data.pop('allow_source_repin', False)
    if not isinstance(allow_source, bool):
        fail('REVIEW_INPUT', 'allow_source_repin must be a boolean')
    with tempfile.TemporaryDirectory(prefix='iaf-repin-') as folder:
        root = Path(folder)
        source = None
        if data.get('source'):
            raw = _source(data['source'])
            source = root / ('source' + source_suffix(raw, data['source']['name']))
            source.write_bytes(raw)
            # The PowerPoint fingerprint is the anchor of the whole chain: it is never silently
            # recomputed from the Studio. A mismatch means the document changed; the user must
            # confirm explicitly (allow_source_repin) that the new file is the one to review.
            declared = data.get('assessment', {}).get('source_sha256') if isinstance(data.get('assessment'), dict) else None
            actual = hashlib.sha256(raw).hexdigest()
            if declared != actual and not allow_source:
                fail('REPIN_SOURCE_MISMATCH', 'The loaded PowerPoint differs from assessment.source_sha256; confirm the new source explicitly')
        for key, name in INPUT_FILES.items():
            if isinstance(data.get(key), dict):
                atomic_json(root / name, data[key])
        report = repin(root, source, write=True)
        updated = {key: read_json(root / name) for key, name in INPUT_FILES.items() if (root / name).is_file()}
    return {'changes': report['changes'], 'inputs': updated, 'decision_sha256': report['decision_sha256']}


def decision_skeleton_inputs(data):
    """Studio: draft a decision JSON from style + brief + current assessment (no ratings, no bindings)."""
    from .review_outputs import decision_skeleton
    from .styles import load_style, STYLE_IDS
    from .knowledge import load_index
    from .facets import load as load_facets
    from .design_contracts import check_brief
    if not isinstance(data, dict) or set(data) != {'style', 'brief', 'assessment', 'id', 'title'}:
        fail('REVIEW_INPUT', 'Provide style, brief, assessment, id and title')
    if data['style'] not in STYLE_IDS:
        fail('REVIEW_INPUT', 'Unknown integration style')
    assessment = validate_assessment(data['assessment'])
    brief = check_brief(data['brief'])
    if not isinstance(data['id'], str) or not isinstance(data['title'], str):
        fail('REVIEW_INPUT', 'id and title must be strings')
    return decision_skeleton(load_style(data['style']), brief, assessment, load_index(), load_facets(),
                             decision_id=data['id'], title=data['title'], classification=assessment['classification'])


# ---------------------------------------------------------------- v1.22: live validation of Studio editors (T-E01)

VALIDATED_FIELDS = ('assessment', 'decision', 'stress', 'dependencies', 'technical_warrants',
                    'organization_pack', 'organization_context', 'design_details')


def _assessment_view(raw):
    """What ``validate_request`` reads from an analysed assessment, rebuilt without the source:
    the decision references (claims, controls, required fact keys, pin) do not need quotes."""
    from .model import digest
    return {'classification': raw['classification'], 'assessment_sha256': digest(raw), 'claims': raw['claims'],
            'controls': [{**c, 'facts': [{'fact': f} for f in c['required_facts']]} for c in raw['controls']]}


def validate_inputs(data, *, demonstration=False):
    """Check each Studio editor separately and say which one is wrong (T-E01).

    Nothing is written or saved. A check that needs another valid input (or the source
    document) is reported ``NOT_CHECKED`` with the missing prerequisite, never as valid."""
    if not isinstance(data, dict) or not set(data) <= set(VALIDATED_FIELDS) | {'source', 'organization_sources'}:
        fail('REVIEW_INPUT', 'Unknown validation fields')
    report = {}

    def run(field, check):
        try:
            check()
            report[field] = {'status': 'VALID'}
            return True
        except FrameworkError as exc:
            report[field] = {'status': 'INVALID', 'code': exc.code, 'message': str(exc)[:400]}
        except (KeyError, TypeError, ValueError, AttributeError, IndexError) as exc:
            report[field] = {'status': 'INVALID', 'code': 'INPUT_MALFORMED',
                             'message': type(exc).__name__ + ': ' + str(exc)[:200]}
        return False

    def skip(field, reason):
        report[field] = {'status': 'NOT_CHECKED', 'code': reason}

    present = {k for k in VALIDATED_FIELDS if data.get(k) is not None}
    for k in present:
        if not isinstance(data[k], dict):
            report[k] = {'status': 'INVALID', 'code': 'INPUT_MALFORMED', 'message': 'Expected a JSON object'}
    present = {k for k in present if k not in report}
    with tempfile.TemporaryDirectory(prefix='iaf-validate-') as folder:
        root = Path(folder)
        source = None
        if data.get('source'):
            try:
                raw = _source(data['source'])
                _synthetic_only(raw, demonstration)
                source = root / ('source' + source_suffix(raw, data['source']['name']))
                source.write_bytes(raw)
            except FrameworkError as exc:
                report['source'] = {'status': 'INVALID', 'code': exc.code, 'message': str(exc)[:400]}
        assessment_ok = False
        if 'assessment' in present:
            if source is not None:
                assessment_ok = run('assessment', lambda: analyze_evidence(data['assessment'], source))
            else:
                assessment_ok = run('assessment', lambda: validate_assessment(data['assessment']))
                if assessment_ok:
                    report['assessment']['scope'] = 'STRUCTURE_ONLY_SOURCE_NOT_LOADED'
        decision_ok = False
        if 'decision' in present:
            if not assessment_ok:
                skip('decision', 'ASSESSMENT_REQUIRED')
            else:
                from .decision_evaluation import validate_request
                decision_ok = run('decision', lambda: validate_request(data['decision'], _assessment_view(data['assessment'])))
        base = None
        if decision_ok and source is not None:
            from .decision_evaluation import evaluate
            try:
                base = evaluate(data['decision'], source, data['assessment'])
            except FrameworkError as exc:
                report['decision'] = {'status': 'INVALID', 'code': exc.code, 'message': str(exc)[:400]}
        dependent = [k for k in ('stress', 'dependencies', 'technical_warrants', 'design_details') if k in present]
        org = [k for k in ('organization_pack', 'organization_context') if k in present]
        reason = ('DECISION_REQUIRED' if not decision_ok else 'SOURCE_REQUIRED')
        if base is None:
            for k in dependent:
                skip(k, reason)
        else:
            from .decision_evaluation import evaluate
            for k, kw in (('stress', 'stress'), ('dependencies', 'dependencies'),
                          ('technical_warrants', 'technical_warrants')):
                if k in dependent:
                    run(k, lambda kw=kw, k=k: evaluate(data['decision'], source, data['assessment'], **{kw: data[k]}))
            if 'design_details' in dependent:
                from .design_dossier import build as build_dossier
                run('design_details', lambda: build_dossier(data['design_details'], data['decision'], base))
        if org:
            sources = data.get('organization_sources') or {}
            try:
                _validate_sources(sources)
                for name, content in sources.items():
                    (root / name).parent.mkdir(exist_ok=True)
                    (root / name).write_text(content, encoding='utf-8', newline='\n')
            except FrameworkError as exc:
                report['organization_sources'] = {'status': 'INVALID', 'code': exc.code, 'message': str(exc)[:400]}
            from .organization_governance import check_pack
            pack_ok = 'organization_pack' in present and run('organization_pack', lambda: check_pack(data['organization_pack'], root))
            if 'organization_context' in present:
                if 'organization_pack' not in present:
                    skip('organization_context', 'ORGANIZATION_PACK_REQUIRED')
                elif not pack_ok:
                    skip('organization_context', 'ORGANIZATION_PACK_INVALID')
                elif base is None:
                    skip('organization_context', reason)
                else:
                    from .decision_evaluation import evaluate
                    run('organization_context', lambda: evaluate(
                        data['decision'], source, data['assessment'], organization_pack=data['organization_pack'],
                        organization_context=data['organization_context'], organization_source_root=root))
            elif pack_ok:
                report['organization_pack']['pair'] = 'ORGANIZATION_CONTEXT_MISSING'
    return {'fields': report, 'saved': False,
            'note': 'Contract and reference checks only: a valid input is well-formed, not approved.'}
