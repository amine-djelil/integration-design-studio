"""Local pilot application service over the versioned architecture engine."""
import base64
import contextlib
import datetime
import hashlib
import html
import io
import os
from pathlib import Path
import re
import shutil
import uuid
import zipfile
from xml.etree import ElementTree

from .intake import VALUES, INTAKE, design_inputs, options as make_options
from .behavior import VALUES as BEHAVIOR_VALUES, from_answers
from .design_contracts import PROFILE
from .engine import ENGINE_CHANGED_RESULT_CHANGED, SAME_ENGINE
from .model import STR, BOOL, ID, obj, arr, validate, digest, canonical, fail, read_json, FrameworkError
from .store import Store, atomic_json, replace_with_retry
from .policy import RULE as POLICY_RULE, check_rules
from .i18n import tr

QUALITY_FIELDS = {
    'security_model': 'Authentication, authorisations and trust boundaries',
    'data_owner': 'Data owner and meaning of the data',
    'operations_owner': 'Operations owner, monitoring and recovery',
    'availability_target': 'Expected availability and dependencies',
    'data_retention': 'Data classification and retention',
    'cost_assumptions': 'Capacity, cost and limit assumptions',
    'rollout_plan': 'Qualification, go-live and rollback',
}
NULLSTR = {'anyOf': [STR, {'type': 'null'}]}
INPUT = obj({'schema': {'const': 'pilot-input/1.0'}, 'objective': STR, 'values': VALUES,
    'behavior_values': BEHAVIOR_VALUES, 'quality': obj({k: NULLSTR for k in QUALITY_FIELDS}),
    'profile': {'anyOf': [PROFILE, {'type': 'null'}]},
    'classification': {'enum': ['internal', 'restricted', 'synthetic']},
    'samples': arr(obj({'label': STR, 'payload': {}, 'expected_valid': BOOL, 'expected_output': {}})),
    'mapping': arr(obj({'source': STR, 'target': STR, 'op': {'enum': ['copy', 'uppercase', 'lowercase']}})),
    'policies': arr(obj({'id': ID, 'version': STR, 'owner': STR, 'rules': arr(POLICY_RULE, 1)})),
    'mapping_owner': NULLSTR, 'output_contract': {'anyOf': [obj({}, [], True), {'type': 'null'}]},
    'source_document': {'anyOf': [obj({'name': STR, 'content_base64': STR}), {'type': 'null'}]},
})
# v1.31: a source document imported from a link carries the identifier of its download record (optional).
INPUT['properties']['source_document']['anyOf'][0] = obj(
    {'name': STR, 'content_base64': STR, 'download_id': {'type': 'string', 'pattern': r'^dl-[0-9a-f]{24}$'}},
    ['name', 'content_base64'])
# v1.32: answers accepted from LLM proposals of a document (iaf.prefill); optional, absent without a pre-fill.
INPUT['properties']['answer_provenance'] = {'anyOf': [arr(obj({}, [], True), 1), {'type': 'null'}]}
# Optional extension preserves existing pilot-input/1.0 fixtures.
INPUT['properties']['composition'] = {'anyOf': [obj({'design': {}, 'witness': {}, 'expected_output': {}}), {'type':'null'}]}


def composition_result(data):
    extension=data.get('composition')
    if extension is None:return None
    if data['classification']!='synthetic':
        fail('COMPOSITION_SYNTHETIC_ONLY','This composition runner accepts synthetic projects only')
    from .composition import run
    result=run(extension['design'],extension['witness'])
    result['expected_output_sha256']=digest(extension['expected_output'])
    result['oracle_match']=canonical(result['result'])==canonical(extension['expected_output'])
    result['relation_to_primary_design']='supplementary-composition-not-primary-topology'
    return result


ORIGIN = 'urn:iaf:pilot-input'


def document_name(raw):
    """T-D03: keep a bare file name only (no directories, no control characters, bounded)."""
    if not isinstance(raw, str):
        fail('DOCUMENT_NAME', 'Document name must be text')
    name = re.sub(r'[\x00-\x1f\x7f]', '', raw.replace('\\', '/').rsplit('/', 1)[-1]).strip()
    if not name or name in ('.', '..') or len(name) > 180:
        fail('DOCUMENT_NAME', 'Provide a plain file name of at most 180 characters')
    return name


def extract_document(document):
    if document is None:
        return None
    try:
        raw = base64.b64decode(document['content_base64'], validate=True)
    except (ValueError, TypeError):
        fail('DOCUMENT_ENCODING', 'Invalid document encoding')
    from .email_documents import without_bcc
    raw = without_bcc(raw)[0]   # review F-01: an email is read (and kept) without its Bcc
    from .documents import ENTRY_SOURCE_BYTES
    if len(raw) > ENTRY_SOURCE_BYTES:   # v1.31: the limit of a review source (it was 1 MiB)
        fail('DOCUMENT_LIMIT', 'Document limit: 8 MiB')
    name = document_name(document['name'])
    suffix = Path(name).suffix.lower()
    extra = {}
    if suffix in ('.txt', '.md'):
        try:
            text = raw.decode('utf-8')
        except UnicodeError:
            # v1.31: a text that is not UTF-8 is read as Windows-1252, and the answer says so.
            from .documents import decode_text
            text, encoding = decode_text(raw)
            extra['encoding'] = encoding
    elif suffix == '.docx':
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                if sum(x.file_size for x in archive.infolist()) > 64 * 1024 * 1024:
                    fail('DOCUMENT_LIMIT', 'Expanded document exceeds 64 MiB')
                xml = archive.read('word/document.xml')
            xml_text = xml.decode('utf-8-sig')
            if '<!DOCTYPE' in xml_text or '<!ENTITY' in xml_text:
                fail('DOCUMENT_FORMAT', 'DTD/entities are unsupported')
            root = ElementTree.fromstring(xml_text)
            text = '\n'.join(''.join(p.itertext()) for p in root.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t'))
        except (zipfile.BadZipFile, KeyError, ElementTree.ParseError, UnicodeError, RuntimeError):
            from .documents import detect
            found = detect(raw)
            if found not in (None, 'docx', 'text'):   # v1.31: a renamed file is named as such
                fail('DOCUMENT_FORMAT', 'The file content does not match its name (docx expected, ' + found + ' found)')
            fail('DOCUMENT_FORMAT', 'Unreadable DOCX document')
    else:
        # v1.31: every other specification format through iaf.documents (type checked against the content).
        # The text is shown with its unit locations and what was not read; nothing is mapped into the need.
        from .documents import EXTENSIONS, check_type, plain_text, read, report_gaps
        if suffix not in EXTENSIONS:
            fail('DOCUMENT_FORMAT', 'Supported documents: ' + ', '.join(sorted(EXTENSIONS)))
        try:
            kind = check_type(name, raw)
            parsed = read(raw, kind)
        except FrameworkError as exc:
            fail('DOCUMENT_FORMAT', str(exc))
        text = plain_text(parsed)
        gaps = report_gaps(parsed)
        extra = {'type': kind, 'unit_kind': parsed['unit_kind'], 'units': len(parsed['units'])}
        if gaps['units']:
            extra['not_read'] = gaps['units']
        if gaps['document']:
            extra['document_not_read'] = gaps['document']
        if gaps['active_content']:
            extra['active_content'] = gaps['active_content']
        if gaps['encoding'] and gaps['encoding'] != 'utf-8':
            extra['encoding'] = gaps['encoding']
    return {'name': name, 'original_sha256': __import__('hashlib').sha256(raw).hexdigest(),
            'text': text, 'assurance': 'extracted-text-not-approved-facts', **extra}


def without_bcc_source(data):
    """Review F-01: the input with its source document as it is kept: an email without its Bcc, removed here at
    intake, before anything is stored, hashed or exported (any other document unchanged)."""
    document = data.get('source_document') if isinstance(data, dict) else None
    if not isinstance(document, dict) or not isinstance(document.get('content_base64'), str):
        return data
    try:
        raw = base64.b64decode(document['content_base64'], validate=True)
    except (ValueError, TypeError):
        return data           # refused by the document check
    from .email_documents import without_bcc
    kept, removed = without_bcc(raw)
    if not removed:
        return data
    return {**data, 'source_document': {**document, 'content_base64': base64.b64encode(kept).decode('ascii')}}


def prepare(data, project_id):
    validate(data, INPUT)
    composition_result(data)
    if len(data['samples']) > 100 or len(data['mapping']) > 200:
        fail('PILOT_LIMIT', 'At most 100 contract witnesses and 200 mapping declarations')
    if len(data['policies']) > 20:
        fail('PILOT_LIMIT', 'At most 20 local policy catalogs')
    seen_policies = set()
    for policy in data['policies']:
        check_rules(policy['rules'])
        if policy['id'] in seen_policies:
            fail('POLICY_CONFLICT', 'Duplicate local policy catalog')
        seen_policies.add(policy['id'])
    extract_document(data['source_document'])
    from .prefill import check_provenance
    check_provenance(data)   # v1.32: answers accepted from a document pre-fill still hold their accepted value
    values = data['values']
    from .studio_patterns import check_values
    check_values(values)  # ADR-035: declared pattern facts are bounded even in a draft
    if values['response_required'] is True and values['preferred_pattern'] == 'durable-async':
        fail('INTAKE_CONFLICT', 'An immediate business result conflicts with this purely asynchronous pattern')
    essential = ('source', 'target', 'business_object', 'acceptance', 'contract', 'preferred_pattern')
    if any(values[k] is None for k in essential):
        return None
    intake = {'schema': 'intake/0.1', 'id': project_id, 'objective': data['objective']}
    validate(intake, INTAKE)
    brief, _, justifications = design_inputs(intake, values)
    for step in brief['steps']:
        step['requirement_ids'] = list(step['requirement_ids'])
    for key, label in QUALITY_FIELDS.items():
        if data['quality'][key] is not None:
            rid = 'scope-' + key.replace('_', '-')
            brief['requirements'].append({'id': rid, 'statement': label,
                                           'acceptance': data['quality'][key]})
            for step in brief['steps']:
                step['requirement_ids'].append(rid)
            justifications['items'].append({'requirement_id': rid,
                'step_ids': [s['id'] for s in brief['steps']], 'owner': 'dossier architect',
                'mechanism': data['quality'][key], 'assumptions': ['Project declaration to be reviewed'],
                'verification_plan': 'Verify this requirement with its owner before go-live.'})
    justifications['brief_sha256'] = digest(brief)
    choices = make_options(brief, values)
    from .studio_patterns import delivery_values
    behavior = from_answers(brief, intake, {'schema': 'behavior-answers/0.1',
        'intake_sha256': digest(intake), 'values': data['behavior_values']}, delivery_values(values))
    profile = data['profile'] or {'schema': 'design-profile/0.1', 'id': 'unbound-target',
        'version': '1', 'target': 'UNBOUND', 'assurance': 'unverified-declaration',
        'capabilities': [], 'bindings': [], 'organization_rules': []}
    return brief, profile, choices, justifications, behavior


def _contract_rows(data):
    """Contract check rows with an English message template and its values.

    The stored message (``contract_checks``) is the formatted English sentence; reports
    render ``tr(template).format(**values)`` so that the French form stays available."""
    from .payloads import schema_check, validate_payload, apply_mapping
    from .model import FrameworkError
    rows = []
    def add(key, status, template, **values):
        rows.append({'id': key, 'status': status, 'template': template, 'values': values})
    composition=composition_result(data)
    if composition is not None:
        add('composition-witness', 'PASS' if composition['oracle_match'] else 'FAIL',
            'Supplementary EIP composition: comparison with the explicit expected result, synthetic model only.')
    contract = data['values']['contract']
    if contract is None:
        add('contract', 'NOT_EVALUATED', 'A data contract is required.')
        return rows
    try:
        schema_check(contract['document'])
    except FrameworkError as exc:
        add('contract-support', 'FAIL', '{error}', error=str(exc))
        return rows
    add('contract-support', 'PASS', 'Contract compatible with the published subset of the local validator.')
    add('positive-witness', 'PASS' if any(x['expected_valid'] for x in data['samples']) else 'NOT_EVALUATED',
        'Provide at least one example expected to be valid.')
    add('negative-witness', 'PASS' if any(not x['expected_valid'] for x in data['samples']) else 'NOT_EVALUATED',
        'Provide at least one example expected to be invalid.')
    transformation = data['values']['transformation_required'] is True
    mapping_ready = bool(data['mapping'] and data['mapping_owner'] and data['output_contract'])
    if transformation:
        add('mapping-defined', 'PASS' if mapping_ready else 'NOT_EVALUATED',
            'An explicit mapping, its owner and the output contract are required.')
        if mapping_ready:
            try:
                schema_check(data['output_contract'])
            except FrameworkError as exc:
                add('output-contract', 'FAIL', '{error}', error=str(exc))
                mapping_ready = False
    for i, sample in enumerate(data['samples']):
        errors = validate_payload(sample['payload'], contract['document'])
        passed = (not errors) == sample['expected_valid']
        add('sample-' + str(i + 1), 'PASS' if passed else 'FAIL',
            '{label}: expectation compared with the result of the local validator. {errors}',
            label=sample['label'], errors='; '.join(errors))
        if transformation and mapping_ready and sample['expected_valid'] and not errors:
            if sample['expected_output'] is None:
                add('mapping-' + str(i + 1), 'NOT_EVALUATED', 'Expected transformation result to be provided.')
                continue
            try:
                result = apply_mapping(sample['payload'], data['mapping'])
                output_errors = validate_payload(result, data['output_contract'])
                same = canonical(result) == canonical(sample['expected_output'])
                add('mapping-' + str(i + 1), 'PASS' if same and not output_errors else 'FAIL',
                    'Comparison of the mapping and the target contract on this example only. {errors}',
                    errors='; '.join(output_errors))
            except FrameworkError as exc:
                add('mapping-' + str(i + 1), 'FAIL', '{error}', error=str(exc))
    return rows


def contract_checks(data):
    """Stored and exported rows: the message is the English sentence (machine record)."""
    return [{'id': r['id'], 'status': r['status'], 'message': r['template'].format(**r['values'])}
            for r in _contract_rows(data)]


def contract_check_lines(data):
    """Rendered rows in the current report language."""
    return [tr('- {status}: {message}').format(status=r['status'], message=tr(r['template']).format(**r['values']))
            for r in _contract_rows(data)]


def findings(store, dossier_ref):
    from .design_review import BRIEF_ORIGIN
    sources = [a for a in store.closure([dossier_ref]) if a['kind'] == 'SourceSnapshot' and a['content']['origin'] == ORIGIN]
    if not sources:
        return []
    if len(sources) != 1:
        fail('PILOT_LINEAGE', 'Ambiguous application input')
    from .model import loads, ref_of
    data = loads(sources[0]['content']['text'])
    validate(data, INPUT)
    dossier = store.get(dossier_ref)['content']
    prepared = prepare(data, dossier_ref['id'])
    if prepared is None:
        fail('PILOT_LINEAGE', 'A reviewed pilot input must describe a complete basic need')
    briefs = [store.get(r) for r in dossier['sources'] if store.get(r)['content']['origin'] == BRIEF_ORIGIN]
    if len(briefs) != 1 or loads(briefs[0]['content']['text']) != prepared[0]:
        fail('PILOT_LINEAGE', 'Need differs from frozen application input')
    rows = contract_checks(data)
    rows += [{'id': key, 'status': 'PASS' if data['values'][key] is not None else 'NOT_EVALUATED',
              'message': key + ' must be explicitly qualified for this pilot.'}
             for key in ('response_required', 'transformation_required', 'deadline_ms', 'peak_per_minute')]
    rows += [{'id': key, 'status': 'PASS' if value is not None else 'NOT_EVALUATED',
              'message': QUALITY_FIELDS[key] + ' to be made explicit.'} for key, value in data['quality'].items()]
    return [{'rule_id': 'iaf-pilot-' + digest(row['id'])[:24], 'rule_version': '1.0.0',
             'status': row['status'], 'method': 'deterministic', 'severity': 'error',
             'mandatory': True, 'waivable': False, 'message': row['id'] + ': ' + row['message'],
             'evidence': [ref_of(sources[0])]} for row in rows]


class Pilot:
    def __init__(self, root, demonstration=False):
        from .dossier_store import Layout
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.demonstration = demonstration
        # ADR-033 step 3: design dossiers live in <root>/dossiers/p-...; the pre-1.27 layout
        # (<root>/p-...) stays readable and is never written (MIGRATION_REQUIRED).
        self.layout = Layout(self.root)

    @staticmethod
    def _identity(identifier):
        if not isinstance(identifier, str) or not re.fullmatch(r'p-[0-9a-f]{32}', identifier):
            fail('PROJECT_ID', 'Invalid project identity')
        return identifier

    def project(self, identifier):
        path, _legacy = self.layout.locate(self._identity(identifier), 'design')
        if not path.resolve().is_relative_to(self.root) or path.is_symlink():
            fail('PROJECT_PATH', 'Invalid project directory')
        return path

    def _writable(self, identifier):
        from .dossier_store import writable
        path, legacy = self.layout.locate(self._identity(identifier), 'design')
        if not path.resolve().is_relative_to(self.root) or path.is_symlink():
            fail('PROJECT_PATH', 'Invalid project directory')
        return writable(path, legacy)

    def is_legacy(self, identifier):
        return self.layout.locate(self._identity(identifier), 'design')[1]

    @contextlib.contextmanager
    def lock(self, path, *, archiving=False):
        # OS locks are released by the OS after a process interruption; the lock file is kept.
        # T-F06: archive() marks the project under this lock, then moves the folder; a writer
        # that obtains the lock afterwards refuses to write into a folder about to move.
        from .dossier_store import dossier_lock
        with dossier_lock(path, busy_code='PROJECT_BUSY', busy_message='Another project operation is in progress',
                          missing_message='Unknown project', archiving=archiving):
            yield

    def create(self, data, *, origin=None):
        """``origin``: an already verified dossier origin (v1.23, :mod:`iaf.dossiers`). It is
        recorded beside the project, outside the input, so input digests are unchanged."""
        from .dossier_store import write_manifest
        identifier = 'p-' + uuid.uuid4().hex
        prepare(data, identifier)
        if self.demonstration and data['classification'] != 'synthetic':
            fail('DEMO_ONLY', 'The demonstration server accepts synthetic projects only')
        path = self.layout.active(identifier, 'design')
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.mkdir(mode=0o700)
        with self.lock(path):
            write_manifest(path, identifier, 'design')
            self._save(path, identifier, data, [])
            if origin is not None:
                atomic_json(path / 'origin.json', origin)
        result = self.get(identifier)
        self._audit('project.create', identifier, revision=result['revision'], classification=data['classification'],
                    origin_kind=(origin or {}).get('kind'))
        return result

    def _audit(self, event, identifier, **details):
        from .audit_log import append
        append(self.root, event, identifier, **details)

    def _save(self, path, identifier, data, history, note=None):
        data = without_bcc_source(data)
        prepared = prepare(data, identifier)
        number = len(history) + 1
        # Prepare a complete generation before publishing its metadata pointer.
        # Interrupted staging generations stay inspectable and never replace history.
        document_source = data.get('source_document') or {}
        record = None
        if document_source.get('download_id'):
            # v1.31: provenance of a document downloaded by this server, pinned to the bytes kept in the input.
            from .source_links import record_for
            raw = base64.b64decode(document_source['content_base64'], validate=True)
            record = record_for(self.root, document_source['download_id'], hashlib.sha256(raw).hexdigest())
            if record['classification'] != data['classification']:
                fail('LINK_CLASSIFICATION', 'The download was consented as ' + record['classification']
                     + '; the dossier is ' + data['classification'])
        # v1.32: which answers came from an accepted LLM proposal (document, request, response, call, quotation).
        from .prefill import generation_record
        answer_record = generation_record(self.root, data)
        stage = path / ('staging-' + uuid.uuid4().hex)
        stage.mkdir(mode=0o700)
        atomic_json(stage / 'input.json', data)
        if record is not None:
            atomic_json(stage / 'source-download.json', record)
        if answer_record is not None:
            atomic_json(stage / 'answer-provenance.json', answer_record)
        document = None
        if prepared:
            brief, profile, choices, mechanisms, behavior = prepared
            catalog_root = stage / 'catalog'
            catalog_root.mkdir()
            text = canonical(data).decode('utf-8')
            (catalog_root / 'input.txt').write_text(text, encoding='utf-8', newline='\n')
            catalog = {'schema': 'catalog/1.0', 'owner': 'project-input',
                'sources': [{'id': 'pilot-' + identifier, 'version': str(number), 'path': 'input.txt',
                             'origin': ORIGIN, 'classification': data['classification']}], 'rulesets': []}
            atomic_json(catalog_root / 'catalog.json', catalog)
            catalog_paths = [str(catalog_root / 'catalog.json')]
            for i, policy in enumerate(data['policies']):
                directory = stage / ('policy-' + str(i))
                directory.mkdir()
                atomic_json(directory / 'rules.json', policy['rules'])
                atomic_json(directory / 'catalog.json', {'schema': 'governed-catalog/0.1',
                    'id': policy['id'], 'version': policy['version'], 'owner': policy['owner'], 'files': ['rules.json']})
                catalog_paths.append(str(directory / 'catalog.json'))
            from .design import build, revise
            previous = next((h['document'] for h in reversed(history) if h['document']), None)
            if previous:
                previous_path = path / previous
                shutil.copytree(previous_path.parent, stage / 'design')
                built = revise(stage / 'design' / previous_path.name, brief=brief, profile=profile,
                    options=choices, justifications=mechanisms, behavior=behavior,
                    catalogs=catalog_paths)
            else:
                built = build(brief, profile, stage / 'design', classification=data['classification'],
                    options=choices, justifications=mechanisms, behavior=behavior,
                    catalogs=catalog_paths)
            document = 'generations/' + str(number) + '/design/' + Path(built['document']).name
        generations = path / 'generations'
        generations.mkdir(exist_ok=True)
        destination = generations / str(number)
        if destination.exists():
            replace_with_retry(destination, path / ('unpublished-' + uuid.uuid4().hex), 'PROJECT_BUSY')
        replace_with_retry(stage, destination, 'PROJECT_BUSY')
        entry = {'revision': number, 'input_sha256': digest(data), 'document': document,
                 'saved_at': datetime.datetime.now(datetime.timezone.utc).isoformat()}
        if note:
            entry.update(note)
        history = [*history, entry]
        atomic_json(path / 'project.json', {'id': identifier, 'history': history})

    def update(self, identifier, data, expected_revision):
        path = self._writable(identifier)
        with self.lock(path):
            meta = read_json(path / 'project.json')
            if type(expected_revision) is not int or len(meta['history']) != expected_revision:
                fail('PROJECT_STALE', 'Project changed; reload before saving')
            old = read_json(path / 'generations' / str(expected_revision) / 'input.json')
            prepare(data, identifier)
            if self.demonstration and data['classification'] != 'synthetic':
                fail('DEMO_ONLY', 'The demonstration server accepts synthetic projects only')
            if old['classification'] != data['classification']:
                fail('PROJECT_CLASSIFICATION', 'Create a new project to change classification')
            if digest(old) == digest(data):
                fail('PROJECT_NO_CHANGE', 'No input changed; no new revision is needed')
            self._save(path, identifier, data, meta['history'])
        result = self.get(identifier)
        self._audit('project.update', identifier, revision=result['revision'], previous_revision=expected_revision)
        return result

    def get(self, identifier, tolerate_broken_chain=False):
        """One design dossier, fully verified. ``tolerate_broken_chain`` (the Studio's read only)
        reports a broken decision-record chain in ``decision_chain`` instead of refusing the
        dossier; every write, rerun and export keeps refusing it (DOSSIER_INTEGRITY)."""
        path, legacy = self.layout.locate(self._identity(identifier), 'design')
        if path.is_symlink() or not path.resolve().is_relative_to(self.root):
            fail('PROJECT_PATH', 'Invalid project directory')
        result = self.read(path, identifier, tolerate_broken_chain=tolerate_broken_chain)
        result['storage'] = 'LEGACY_READ_ONLY' if legacy else 'DOSSIER_STORE'
        return result

    def read(self, path, identifier, tolerate_broken_chain=False):
        """Full verification of one design dossier folder (replay included, ADR-032), wherever it is:
        active, archived, legacy, or a migration staging copy."""
        if not (path / 'project.json').is_file():
            fail('NOT_FOUND', 'Unknown project')
        meta = read_json(path / 'project.json')
        revision = len(meta['history'])
        if meta.get('id') != identifier or not revision:
            fail('PROJECT_INTEGRITY', 'Invalid project journal')
        for i, item in enumerate(meta['history'], 1):
            if item['revision'] != i or digest(read_json(path / 'generations' / str(i) / 'input.json')) != item['input_sha256']:
                fail('PROJECT_INTEGRITY', 'Historical input fingerprint mismatch')
            if item['document'] and not re.fullmatch(r'generations/[0-9]+/design/design(?:-r[0-9]+)?\.json', item['document']):
                fail('PROJECT_INTEGRITY', 'Invalid document location')
        data = read_json(path / 'generations' / str(revision) / 'input.json')
        if self.demonstration and data['classification'] != 'synthetic':
            fail('DEMO_ONLY', 'The demonstration server cannot read non-synthetic projects')
        if digest(data) != meta['history'][-1]['input_sha256']:
            fail('PROJECT_INTEGRITY', 'Saved input fingerprint mismatch')
        result = {'id': identifier, 'revision': revision, 'input': data, 'history': meta['history'],
                  'mode': 'Draft', 'ready_for_review': False, 'findings': [], 'questions': [], 'decisions': []}
        if (path / 'origin.json').is_file():
            result['origin'] = read_json(path / 'origin.json')
        download = path / 'generations' / str(revision) / 'source-download.json'
        if download.is_file():   # v1.31: the source document came from a consented download
            result['source_download'] = read_json(download)
        answers = path / 'generations' / str(revision) / 'answer-provenance.json'
        if answers.is_file():   # v1.32: answers accepted from LLM proposals of a document
            result['answer_provenance'] = read_json(answers)
        changes = []
        if revision > 1:
            old = read_json(path / 'generations' / str(revision - 1) / 'input.json')
            def summary(value):
                if isinstance(value, (dict, list)):
                    return {'entries': len(value), 'sha256': digest(value)[:16]}
                return value[:220] + '…' if isinstance(value, str) and len(value) > 220 else value
            def compare(a, b, key):
                if a == b or len(changes) >= 200:
                    return
                if isinstance(a, dict) and isinstance(b, dict):
                    for name in sorted(set(a) | set(b)):
                        compare(a.get(name), b.get(name), key + '.' + name)
                else:
                    changes.append({'path': key, 'before': summary(a), 'after': summary(b)})
            compare(old, data, 'dossier')
        result['changes'] = changes
        result['composition'] = composition_result(data)
        document = meta['history'][-1]['document']
        if document:
            from .design import inspect_document, review_status
            # Reading never requires the original executor (ADR-032); tampering still raises.
            verified = inspect_document(path / document)
            result['replay'] = {'state': verified['replay'], 'recorded_engine': verified['recorded_engine'],
                                'current_engine': verified['current_engine'],
                                'rerun_required': verified['replay'] == ENGINE_CHANGED_RESULT_CHANGED,
                                **({'divergence': verified['divergence']} if 'divergence' in verified else {})}
            doc = read_json(path / document)
            store = Store((path / document).parent / 'workspace')
            review = store.get(doc['run'])['content']
            validation = store.get(review['validation'])['content']
            questions = [store.get(r)['content'] for r in review['arbitrations']]
            result.update({'mode': validation['mode'], 'findings': validation['checks'], 'questions': questions,
                'run': doc['run'], 'proposal': doc['proposal'],
                'ready_for_review': verified['replay'] != ENGINE_CHANGED_RESULT_CHANGED and not any(f['mandatory'] and f['method'] != 'human' and f['status'] in ('FAIL', 'NOT_EVALUATED', 'ADVISORY') for f in validation['checks']),
                'decisions': review_status(path / document, verified=verified)['decisions']})
            result['decision_history'] = [store.get(r)['content'] for r in store.all_refs('ArchitectureDecision')]
            for row in result['decisions']:
                row['content'] = store.get(row['decision'])['content']
        result.update(self._decision_records(path, identifier, meta, tolerate_broken_chain))
        return result

    def _canonical_decisions(self, path, meta):
        """ArchitectureDecision refs of the latest store (it carries every earlier revision's)."""
        document = meta['history'][-1]['document'] if meta['history'] else None
        if not document:
            return None, []
        store = Store((path / document).parent / 'workspace')
        refs = store.all_refs('ArchitectureDecision')
        refs.sort(key=lambda r: (store.get(r)['created_at'], r['id']))
        return store, refs

    def _decision_records(self, path, identifier, meta, tolerate_broken_chain=False):
        """ADR-033 step 3: the unified decision records (iaf-dossier-decision/0.1). Each one points
        at the canonical ArchitectureDecision it declares; a canonical decision without a record
        (pre-1.27 dossier, interrupted write) is listed as missing, never invented.

        ``decision_chain`` states whether the SHA-256 chain is INTACT, EMPTY or BROKEN; a broken
        chain is an integrity error unless the caller only displays the dossier, in which case
        the verified prefix is returned and nothing is declared from it."""
        from .dossier_store import SIGNATURE_SCHEMA, approval_summary, blocked_approval, decision_chain
        from .model import canonical as canon
        records, chain = decision_chain(path)
        if chain['status'] == 'BROKEN' and not tolerate_broken_chain:
            fail('DOSSIER_INTEGRITY', chain['message'])
        store, refs = self._canonical_decisions(path, meta)
        declared = set()
        for record in records:
            if record['schema'] == SIGNATURE_SCHEMA:  # ADR-036 attestation of an earlier record
                if record['dossier'] != {'id': identifier, 'kind': 'design'}:
                    fail('DOSSIER_INTEGRITY', 'Decision record does not belong to this design dossier')
                continue
            ref = (record.get('target') or {}).get('architecture_decision')
            if record['dossier'] != {'id': identifier, 'kind': 'design'} or ref is None or store is None:
                fail('DOSSIER_INTEGRITY', 'Decision record does not belong to this design dossier')
            store.get(ref)  # missing or altered canonical decision: integrity error
            declared.add(canon(ref))
        missing = [r for r in refs if canon(r) not in declared]
        markers = []
        if chain['status'] != 'BROKEN':  # behind a broken chain, "missing" cannot be told apart
            for ref in missing:
                artifact = store.get(ref)
                content = artifact['content']
                markers.append({'architecture_decision': ref, 'outcome': content['outcome'],
                                'rationale': content['rationale'], 'decided_at': artifact['created_at'],
                                'run': content['run'], 'record': 'MISSING'})
        approval = approval_summary(records, chain) if chain['status'] != 'BROKEN' else blocked_approval(chain)
        return {'dossier_decisions': records, 'approval': approval, 'decision_chain': chain,
                'missing_decision_records': markers,
                'decision_records': {'complete': not missing and chain['status'] != 'BROKEN', 'missing': len(missing)}}

    def backfill_records(self, path, identifier):
        """Write the missing unified records for canonical decisions, oldest first. Under the lock."""
        from .dossier_store import append_decision, read_decisions
        from .model import canonical as canon
        meta = read_json(path / 'project.json')
        store, refs = self._canonical_decisions(path, meta)
        declared = {canon((r.get('target') or {}).get('architecture_decision')) for r in read_decisions(path)}
        written = []
        for ref in refs:
            if canon(ref) in declared:
                continue
            artifact = store.get(ref)
            content = artifact['content']
            written.append(append_decision(path, identifier, 'design', outcome=content['outcome'],
                rationale=content['rationale'], exceptions=list(content['exceptions']),
                target={'run': content['run'], 'architecture_decision': ref, 'revision': None},
                recorded_at=artifact['created_at'], migrated_from='canonical-store'))
        return written

    LIST_CACHE = 'list-cache.json'

    def _list_signature(self, path):
        """Cheap fingerprint of everything a list row depends on (T-A03).

        Every file of the project (path, size, mtime) plus the current engine and the server
        mode: any write, restore, tampering or upgrade changes it and forces a full get().
        Lock and temporary files, and the cache itself, are excluded."""
        from .engine import fingerprint
        entries = []
        for directory, dirs, files in os.walk(path):
            dirs.sort()
            for name in sorted(files):
                if name == self.LIST_CACHE or name.endswith('.lock') or name.startswith('.iaf-'):
                    continue
                stat = os.stat(os.path.join(directory, name))
                entries.append((os.path.relpath(os.path.join(directory, name), path), stat.st_size, stat.st_mtime_ns))
        return digest({'engine': fingerprint(), 'demonstration': self.demonstration, 'files': entries})

    def list(self):
        """Project rows for the sidebar. A row is recomputed with a full get() (replay included)
        only when the project's files, the engine or the server mode changed since it was last
        computed; opening a project always re-verifies it in full."""
        rows = []
        for path, legacy in self.layout.iter_active('design', 'project.json'):
            storage = 'LEGACY_READ_ONLY' if legacy else 'DOSSIER_STORE'
            try:
                signature = self._list_signature(path)
                cache = path / self.LIST_CACHE
                try:
                    cached = read_json(cache) if cache.is_file() else None
                except (FrameworkError, OSError, ValueError):
                    cached = None
                if isinstance(cached, dict) and cached.get('signature') == signature and isinstance(cached.get('row'), dict) \
                        and cached['row'].get('id') == path.name:
                    rows.append({**cached['row'], 'cached': True, 'storage': storage})
                    continue
                record = self.read(path, path.name)
                row = {'id': record['id'], 'name': record['input']['values']['business_object'] or record['input']['objective'],
                       'revision': record['revision'], 'mode': record['mode'], 'ready_for_review': record['ready_for_review'],
                       'replay': record.get('replay', {}).get('state'),
                       'updated_at': (record['history'][-1].get('saved_at') if record['history'] else None),
                       'origin': ({'kind': record['origin']['kind'], 'id': record['origin'].get('case_id')}
                                  if record.get('origin') else None)}
                # Store only if nothing moved while the project was being verified; a legacy
                # (read-only) folder is never written, not even its cache.
                if not legacy and self._list_signature(path) == signature:
                    try:
                        atomic_json(cache, {'schema': 'pilot-list-cache/0.1', 'signature': signature, 'row': row})
                    except OSError:
                        pass
                rows.append({**row, 'cached': False, 'storage': storage})
            except FrameworkError as exc:
                # T-A06: report the actual cause instead of a generic corruption label.
                rows.append({'id': path.name, 'name': path.name, 'mode': 'IntegrityError', 'revision': None, 'ready_for_review': False,
                             'error': {'code': exc.code, 'message': str(exc)[:300]}, 'storage': storage})
            except (OSError, ValueError) as exc:
                rows.append({'id': path.name, 'name': path.name, 'mode': 'IntegrityError', 'revision': None, 'ready_for_review': False,
                             'error': {'code': 'READ_ERROR', 'message': type(exc).__name__}, 'storage': storage})
        return rows

    ARCHIVE = '_archived'

    def archive(self, identifier, expected_revision):
        """T-E06: move a project out of the active list, reversibly. Nothing is deleted:
        the folder moves to ``<root>/_archived/<id>`` with an ``archived.json`` note."""
        self._identity(identifier)
        with self.moving():
            path = self._writable(identifier)
            return self._archive(path, identifier, expected_revision)

    def moving(self):
        # T-F06: archive and restore move folders; one lock for the whole dossier store (design
        # and review) makes concurrent moves sequential, so the loser sees NOT_FOUND instead of a
        # storage error. Order: this lock first, then the dossier lock, never the reverse.
        return self.layout.moving()

    def _archive(self, path, identifier, expected_revision):
        if not (path / 'project.json').is_file():
            fail('NOT_FOUND', 'Unknown project')
        with self.lock(path, archiving=True):
            meta = read_json(path / 'project.json')
            revision = meta['history'][-1]['revision'] if meta['history'] else 0
            if type(expected_revision) is not int or revision != expected_revision:
                fail('PROJECT_STALE', 'Project changed; reload before archiving')
            try:
                data = read_json(path / 'generations' / str(revision) / 'input.json') if revision else {}
                name = (data.get('values') or {}).get('business_object') or data.get('objective') or identifier
            except FrameworkError:
                name = identifier
            note = {'schema': 'pilot-archive/0.1', 'id': identifier, 'name': str(name)[:200], 'revision': revision,
                    'archived_at': datetime.datetime.now(datetime.timezone.utc).isoformat()}
            target = self.layout.archived(identifier, 'design')
            if target.exists() or self.layout.legacy_archived(identifier, 'design').exists():
                fail('ARCHIVE_EXISTS', 'An archived project with this identity already exists')
            target.parent.mkdir(mode=0o700, exist_ok=True)
            # The note is written while the lock is held: from here on, no writer proceeds.
            atomic_json(path / 'archived.json', note)
        # The move happens after release, because Windows refuses to rename a folder that
        # holds an open lock file. An interrupted move leaves the note in place; archiving
        # again completes it.
        replace_with_retry(path, target, 'PROJECT_BUSY')
        self._audit('project.archive', identifier, revision=revision)
        return note

    def archived(self):
        rows = []
        for path, legacy in self.layout.iter_archived('design'):
            storage = 'LEGACY_READ_ONLY' if legacy else 'DOSSIER_STORE'
            try:
                rows.append({**read_json(path / 'archived.json'), 'storage': storage})
            except (FrameworkError, OSError, ValueError):
                rows.append({'id': path.name, 'name': path.name, 'archived_at': None, 'storage': storage})
        return {'archived': rows}

    def restore(self, identifier):
        if not isinstance(identifier, str) or not re.fullmatch(r'p-[0-9a-f]{32}', identifier):
            fail('PROJECT_ID', 'Invalid project identity')
        from .dossier_store import writable
        with self.moving():
            source, legacy = self.layout.locate_archived(identifier, 'design')
            if not source.is_dir() or source.is_symlink():
                fail('NOT_FOUND', 'Unknown archived project')
            writable(source, legacy)
            target = self.layout.active(identifier, 'design')
            if target.exists() or self.layout.legacy_active(identifier, 'design').exists():
                fail('ARCHIVE_EXISTS', 'An active project with this identity already exists')
            # The note goes only once the move succeeded (review N-05): a move refused as busy keeps the archive intact.
            replace_with_retry(source, target, 'PROJECT_BUSY')
            (target / 'archived.json').unlink(missing_ok=True)
        result = self.get(identifier)
        self._audit('project.restore', identifier, revision=result.get('revision'))
        return result

    def rerun(self, identifier, expected_revision):
        """Recompute the latest revision with the current engine, as a new traceable revision.

        Only meaningful after an engine change (ADR-032): the inputs are unchanged, the history
        entry records ``reason: ENGINE_RERUN`` and the executor it replaces. Earlier revisions
        and their decisions stay readable and untouched."""
        path = self._writable(identifier)
        with self.lock(path):
            current = self.get(identifier)
            if type(expected_revision) is not int or current['revision'] != expected_revision:
                fail('PROJECT_STALE', 'Project changed; reload before rerunning')
            if 'replay' not in current:
                fail('PROJECT_DRAFT', 'Complete the basic need before rerunning a review')
            if current['replay']['state'] == SAME_ENGINE:
                fail('PROJECT_NO_CHANGE', 'The review was produced by the current engine; no rerun is needed')
            meta = read_json(path / 'project.json')
            self._save(path, identifier, current['input'], meta['history'],
                       note={'reason': 'ENGINE_RERUN', 'previous_engine': current['replay']['recorded_engine'],
                             'previous_replay_state': current['replay']['state']})
        result = self.get(identifier)
        self._audit('project.rerun', identifier, revision=result['revision'], previous_revision=expected_revision,
                    previous_replay_state=current['replay']['state'])
        return result

    def decide(self, identifier, request, signer=None):
        if not isinstance(request, dict) or set(request) != {'run', 'outcome', 'rationale', 'resolutions', 'confirmed'} or request['confirmed'] is not True:
            fail('DECISION_CONFIRMATION', 'Explicit user confirmation is required')
        path = self._writable(identifier)
        with self.lock(path):
            current = self.get(identifier)
            if current.get('run') != request['run']:
                fail('PROJECT_STALE', 'Decision targets another exact review')
            if not isinstance(request['resolutions'], dict):
                fail('RESOLUTION_INVALID', 'Invalid human resolutions')
            from .service import record_decision
            from .model import canonical as canon
            store = Store((path / current['history'][-1]['document']).parent / 'workspace')
            all_decisions = store.all_refs('ArchitectureDecision')
            previous_refs = {canon(store.get(r)['content']['previous']) for r in all_decisions if store.get(r)['content']['previous']}
            active = [r for r in all_decisions if canon(r) not in previous_refs]
            if len(active) > 1:
                fail('DECISION_CONFLICT', 'Multiple active decisions require explicit reconciliation')
            # A record left missing by an interrupted earlier write is completed first.
            self.backfill_records(path, identifier)
            decision_ref = record_decision(store, 'decision-' + uuid.uuid4().hex[:20], request['run'], request['outcome'],
                request['rationale'], previous=active[0] if active else None, resolutions=request['resolutions'])
            # ADR-033 step 3: the same decision, in the record format shared with review dossiers.
            from .dossier_store import append_decision
            decision = store.get(decision_ref)['content']
            append_decision(path, identifier, 'design', outcome=decision['outcome'], rationale=decision['rationale'],
                            exceptions=list(decision['exceptions']),
                            target={'run': request['run'], 'architecture_decision': decision_ref,
                                    'revision': current['revision']}, signer=signer)
        result = self.get(identifier)
        self._audit('project.decide', identifier, revision=result['revision'], outcome=str(request['outcome'])[:40],
                    run_sha256=digest(request['run']), supersedes_previous=bool(active))
        return result

    def export(self, identifier):
        current = self.get(identifier)
        if 'run' not in current:
            fail('PROJECT_DRAFT', 'Complete the basic need before exporting a design')
        path = self.project(identifier)
        store = Store((path / current['history'][-1]['document']).parent / 'workspace')
        from .report import markdown
        from .design import render
        roots = [*store.all_refs('Run'), *store.all_refs('ArchitectureDecision')]
        report = render(current['proposal']) + '\n' + markdown(store, current['run'])
        replay_state = current['replay']['state']
        report += '\n' + tr('## Replay by the current engine') + '\n\n' + tr({
            'IDENTICAL': 'Result produced by the current engine (identical fingerprint).',
            'IDENTICAL_UNDER_CURRENT_ENGINE': 'Result produced by an earlier engine; the current engine recomputes it identically.',
            'CHANGED_UNDER_CURRENT_ENGINE': 'Archived result as recorded by an earlier engine: **the current engine computes a different result**. '
                                            'This dossier cannot carry a new decision before a rerun (new revision).',
        }[replay_state]) + '\n\n' + tr('Recorded fingerprint: `{recorded}…` · current fingerprint: `{current}…`').format(
            recorded=current['replay']['recorded_engine'][:16], current=current['replay']['current_engine'][:16]) + '\n'
        if current.get('answer_provenance'):
            report += '\n' + prefill_report(current['answer_provenance'])
        report += '\n' + tr('## Local contract controls') + '\n\n'
        report += '\n'.join(contract_check_lines(current['input']))
        if current['composition'] is not None:
            report += '\n' + tr('## Supplementary EIP composition') + '\n\n' + tr(
                'Synthetic model; it replaces neither the primary topology nor its CALM projection.') + '\n'
            report += tr('Oracle: {result}').format(result='PASS' if current['composition']['oracle_match'] else 'FAIL') + '\n'
            for reference in current['composition']['references']:
                report += '\n' + tr('- {stage}: {pattern}@{version}').format(
                    stage=reference['stage'], pattern=reference['pattern'], version=reference['version'])
                for source in reference['sources']:
                    report += '\n  ' + tr('Source: {title} — {url} — {locator}').format(
                        title=source['title'], url=source['url'], locator=source['locator'])
        from .i18n import current as current_language
        printable = ('<!doctype html><html lang="' + current_language() + '"><meta charset="utf-8"><title>' + html.escape(tr('IAF dossier'))
                     + '</title><style>body{font:12pt system-ui;max-width:1000px;margin:40px auto;padding:20px}pre{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.5}@media print{body{margin:0;max-width:none}}</style><h1>'
                     + html.escape(tr('Design and review dossier')) + '</h1><p>'
                     + html.escape(tr('Local assurance — no implicit evidence of platform execution.')) + '</p><pre>' + html.escape(report) + '</pre></html>')
        from .calm import project
        calm_architecture, calm_report = project(current['proposal'])
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as archive:
            if current['composition'] is not None:
                archive.writestr('composition/design.json',canonical(current['input']['composition']['design']))
                archive.writestr('composition/witness.json',canonical(current['input']['composition']['witness']))
                archive.writestr('composition/expected-output.json',canonical(current['input']['composition']['expected_output']))
                archive.writestr('composition/result.json',canonical(current['composition']))
            archive.writestr('architecture.calm.json' , canonical(calm_architecture))
            archive.writestr('calm-projection.json', canonical(calm_report))
            archive.writestr('DESIGN.md', report)
            archive.writestr('DESIGN.html', printable)
            archive.writestr('dossier-bundle.json', canonical(store.bundle(roots)))
            archive.writestr('contract-tests.json', canonical(contract_checks(current['input'])))
            archive.writestr('input.json', canonical(current['input']))
            if current.get('answer_provenance'):
                archive.writestr('answer-provenance.json', canonical(current['answer_provenance']))
            archive.writestr('project-history.json', canonical(current['history']))
            archive.writestr('dossier-decisions.json', canonical(current['dossier_decisions']))
            from .decision_signing import export_provenance  # ADR-036: signatures and trust files
            archive.writestr('decision-signatures.json', canonical(export_provenance(current['decision_chain'], current['dossier_decisions'])))
        payload = stream.getvalue()
        self._audit('project.export', identifier, revision=current['revision'], bundle_sha256=hashlib.sha256(payload).hexdigest(),
                    classification=current['input'].get('classification'))
        return payload


def prefill_report(record):
    """DESIGN.md section of a dossier whose answers were pre-filled from a document (v1.32)."""
    def safe(value):
        return str(value).replace('|', '\\|').replace('\n', ' ')
    lines = [tr('## Answers accepted from document proposals'), '',
             tr('These answers were proposed by an LLM from the dossier document and declared accepted one by one by the user '
                'in this tool (declared, not authenticated). The server checked that the document is the one kept in the dossier, '
                'that each quotation marked as found is at its location, and that the request is the one it prepares for that '
                'document; a pasted model response cannot be verified. The other answers were typed by hand.'), '',
             tr('| Question | Value | Decision | Quotation | Location | Quotation state | Override |'), '|---|---|---|---|---|---|---|']
    for session in record['sessions']:
        for row in session['accepted']:
            location = ', '.join(k + ' ' + str(v) for k, v in row['location'].items())
            lines.append('| ' + ' | '.join(safe(x) for x in (row['question_id'], row['value'], row['decision'], row['quote'], location,
                                                            row['quote_status'], row['override'] or '—')) + ' |')
    for session in record['sessions']:
        lines += ['', tr('Document {name} (SHA-256 `{document}…`), request `{request}…`, response `{response}…`; model call: {call}; '
                         'rejected proposals: {rejected}.').format(
                      name=safe(session['document_name']), document=session['document_sha256'][:16],
                      request=session['request_sha256'][:16], response=session['response_sha256'][:16],
                      call=(session['call_id'] + ' (' + tr('server call record matched') + ')') if session['call_id']
                      else tr('none (response pasted by the architect, not verified)'), rejected=len(session['rejected']))]
    return '\n'.join(lines) + '\n'


def demo_input():
    root = Path(__file__).parent / 'fixtures'
    values = read_json(root / 'guided/answers.json')['values']
    return {'schema': 'pilot-input/1.0', 'objective': 'Create an order in a fictional ERP, with controlled recovery and a traceable result.',
        'values': values, 'behavior_values': read_json(root / 'behavior/answers.json')['values'],
        'quality': {'security_model': 'Distinct technical identities; authentication and permissions to be qualified before production.',
                    'data_owner': 'Fictional order owner; order_id and revision identify the order.',
                    'operations_owner': 'Fictional integration team; monitoring, alerting and reconciliation documented.',
                    'availability_target': 'Availability target to be validated; do not declare a system guarantee.',
                    'data_retention': 'Synthetic data without personal identifiers; retention limited to the pilot.',
                    'cost_assumptions': '120 messages/minute; consumption and capacity to be measured on a real target.',
                    'rollout_plan': 'Test nominal, rejections, duplicates and lost response; cutover and rollback to be approved.'},
        'profile': None, 'classification': 'synthetic',
        'samples': [{'label': 'Valid order', 'payload': {'order_id': 'A-1', 'revision': 1}, 'expected_valid': True, 'expected_output': None},
                    {'label': 'Missing identity', 'payload': {'revision': 1}, 'expected_valid': False, 'expected_output': None}],
        'policies': [], 'mapping': [], 'mapping_owner': None, 'output_contract': None, 'source_document': None}
