"""One architecture dossier, two entry points (v1.23, ADR-033 steps 1-2).

*Design* dossiers start from a need (``pilot.Pilot``, the former Studio); *review*
dossiers start from a design document (``review_workbench.ReviewWorkbench``, the former
workbench). Both already speak the same ``design-brief/0.1`` and ``design-options/0.1``
contracts. This module:

* lists every dossier of a project root in one index, with its kind and its origin;
* builds a *seed* to move a dossier from one entry point to the other, pinned to the exact
  source revision, and verifies that pin again when the derived dossier is created.

Since v1.27.0 (ADR-033 step 3) both kinds live in one store, ``<root>/dossiers/<id>``
(:mod:`iaf.dossier_store`), with one decision record format. Folders of the pre-1.27 layout are
listed and read as they are, read-only, until ``iaf migrate-dossiers`` moves them.
"""
from .model import digest, fail

ZERO_SHA = '0' * 64
ORIGIN_SCHEMA = 'iaf-dossier-origin/0.1'


def _sort_key(row):
    return row.get('updated_at') or ''


def index(pilot, workbench):
    """Every active dossier, newest first, as ``{kind, id, title, status, ...}`` rows."""
    rows = []
    for p in pilot.list():
        rows.append({'kind': 'design', 'id': p['id'], 'title': p.get('name') or p['id'],
                     'status': p.get('mode'), 'revision': p.get('revision'),
                     'updated_at': p.get('updated_at'), 'replay': p.get('replay'),
                     'error': p.get('error'), 'origin': p.get('origin'), 'storage': p.get('storage')})
    for c in workbench.list()['cases']:
        rows.append({'kind': 'review', 'id': c['id'], 'title': c.get('title') or c['id'],
                     'status': c.get('status'), 'classification': c.get('classification'),
                     'updated_at': c.get('created_at'), 'origin': (c.get('origin') or {}).get('kind') and
                     {'kind': c['origin']['kind'], 'id': c['origin'].get('project_id')}, 'storage': c.get('storage')})
    rows.sort(key=_sort_key, reverse=True)
    migration = pilot.layout.migration_status()
    return {'dossiers': rows, 'counts': {'design': sum(r['kind'] == 'design' for r in rows),
                                         'review': sum(r['kind'] == 'review' for r in rows)},
            # ADR-033 step 3: one store; legacy folders, if any, are read-only until migrated.
            'storage': 'UNIFIED_WITH_LEGACY_READ_ONLY' if migration['available'] else 'UNIFIED',
            'migration': migration}


def archived(pilot, workbench):
    rows = [{'kind': 'design', **r} for r in pilot.archived()['archived']]
    rows += [{'kind': 'review', **r} for r in workbench.archived()['archived']]
    rows.sort(key=lambda r: r.get('archived_at') or '', reverse=True)
    return {'archived': rows}


# ------------------------------------------------------------------ design -> review

def _design_inputs(pilot, identifier, revision):
    from .pilot import prepare
    from .model import read_json
    path = pilot.project(identifier)
    generation = path / 'generations' / str(revision) / 'input.json'
    if not generation.is_file():
        fail('NOT_FOUND', 'Unknown project revision')
    prepared = prepare(read_json(generation), identifier)
    if prepared is None:
        fail('SEED_INCOMPLETE', 'The need is not qualified enough to derive a brief: '
             'fill source, target, business object, acceptance, contract and proposed pattern first')
    brief, _profile, options, _justifications, _behavior = prepared
    return brief, options


def review_seed(pilot, identifier):
    """Draft decision for a review of a design dossier: its brief and alternatives, unlinked.

    Criterion links and evidence bindings stay empty: they need the assessment of the
    document actually presented, which only the reviewer can build."""
    record = pilot.get(identifier)
    revision = record['revision']
    brief, options = _design_inputs(pilot, identifier, revision)
    data = record['input']
    title = data['values'].get('business_object') or data['objective'] or identifier
    decision = {
        'schema': 'architecture-decision-evaluation/0.1', 'id': 'review-of-' + identifier[:40],
        'title': 'Review — ' + str(title)[:150], 'classification': data['classification'],
        'assessment_sha256': ZERO_SHA, 'brief': brief, 'options': options,
        'criterion_links': [], 'evidence_bindings': []}
    origin = {'schema': ORIGIN_SCHEMA, 'kind': 'design', 'project_id': identifier, 'revision': revision,
              'brief_sha256': digest(brief), 'options_sha256': digest(options)}
    return {'decision': decision, 'origin': origin, 'title': title,
            'next_steps': ['Import the design document presented for review (PPTX).',
                           'Record its facts and controls (step 02).',
                           'Link each criterion to controls and cite evidence (step 03 form).'],
            'carried': ['brief', 'options'], 'not_carried': ['criterion_links', 'evidence_bindings', 'assessment']}


def verify_design_origin(pilot, origin, decision):
    """Re-check a design -> review pin at creation time. Returns the origin to record."""
    if not isinstance(origin, dict) or origin.get('schema') != ORIGIN_SCHEMA or origin.get('kind') != 'design':
        fail('ORIGIN_INVALID', 'Unknown dossier origin')
    if type(origin.get('revision')) is not int or not isinstance(origin.get('project_id'), str):
        fail('ORIGIN_INVALID', 'Origin needs a project and a revision')
    brief, options = _design_inputs(pilot, origin['project_id'], origin['revision'])
    if digest(brief) != origin.get('brief_sha256') or digest(options) != origin.get('options_sha256'):
        fail('ORIGIN_STALE', 'The design dossier no longer yields the seeded brief and alternatives')
    current = pilot.get(origin['project_id'])['revision']
    return {**{k: origin[k] for k in ('schema', 'kind', 'project_id', 'revision', 'brief_sha256', 'options_sha256')},
            'verified': True,
            'brief': 'AS_SEEDED' if decision and digest(decision.get('brief')) == origin['brief_sha256'] else 'EDITED_AFTER_SEED',
            'options': 'AS_SEEDED' if decision and digest(decision.get('options')) == origin['options_sha256'] else 'EDITED_AFTER_SEED',
            'source_revision_is_latest': current == origin['revision']}


# ------------------------------------------------------------------ review -> design

def design_seed(workbench, identifier):
    """Studio values recovered from a review's brief. Lossy on purpose: anything the brief
    does not state stays empty, i.e. an explicit unknown in the design dossier."""
    from .model import read_json
    folder = workbench._case(identifier)
    with workbench.vanished_is_not_found(folder):
        meta = read_json(folder / 'metadata.json')
    path = folder / 'inputs' / 'decision.json'
    if not path.is_file():
        fail('SEED_INCOMPLETE', 'This review has no decision dossier to redesign from')
    decision = read_json(path)
    brief = decision['brief']
    roles = {p['id']: p['role'] for p in brief['participants']}
    first = brief['steps'][0] if brief['steps'] else {}
    last = brief['steps'][-1] if brief['steps'] else {}
    requirement = brief['requirements'][0] if brief['requirements'] else {}
    # End to end: the emitter of the first step and the receiver of the last one.
    values = {'source': roles.get(first.get('source')), 'target': roles.get(last.get('target')),
              'business_object': brief.get('name') or None, 'acceptance': requirement.get('acceptance')}
    origin = {'schema': ORIGIN_SCHEMA, 'kind': 'review', 'case_id': identifier,
              'decision_sha256': meta.get('decision_sha256'), 'status': meta.get('status')}
    return {'objective': brief.get('objective') or '', 'values': values, 'classification': meta['classification'],
            'origin': origin,
            'carried': [k for k, v in values.items() if v] + (['objective'] if brief.get('objective') else []),
            'left_unknown': ['contract', 'pattern', 'retries', 'idempotency', 'samples', 'mapping'],
            'unknowns_from_review': [u.get('question') for u in brief.get('unknowns', []) if u.get('question')][:20]}


def verify_review_origin(workbench, origin):
    from .model import read_json
    if not isinstance(origin, dict) or origin.get('schema') != ORIGIN_SCHEMA or origin.get('kind') != 'review':
        fail('ORIGIN_INVALID', 'Unknown dossier origin')
    if not isinstance(origin.get('case_id'), str):
        fail('ORIGIN_INVALID', 'Origin needs a review identifier')
    folder, legacy = workbench._locate(origin['case_id'])
    if legacy:  # read-only legacy review: nothing can move it, no lock to take (none is written)
        meta = read_json(folder / 'metadata.json')
    else:
        # Create-from under the review's lock: a concurrent archive or decision is REVIEW_BUSY.
        with workbench.vanished_is_not_found(folder), workbench.lock(folder):
            meta = read_json(folder / 'metadata.json')
    if meta.get('decision_sha256') != origin.get('decision_sha256'):
        fail('ORIGIN_STALE', 'The review no longer matches the seeded decision')
    return {'schema': ORIGIN_SCHEMA, 'kind': 'review', 'case_id': origin['case_id'],
            'decision_sha256': origin['decision_sha256'], 'review_status': meta.get('status'), 'verified': True}
