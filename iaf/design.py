"""Deterministic design proposals using the existing dossier and snapshot store."""
from copy import deepcopy
import hashlib
from pathlib import Path

from .design_contracts import (check_brief, check_profile, check_source,
                               check_options, check_justifications, DOCUMENT)
from .engine import (ENGINE_CHANGED_RESULT_CHANGED, ENGINE_CHANGED_RESULT_IDENTICAL, RESULT_DIVERGENCE_CODES,
                     SAME_ENGINE, fingerprint)
from .model import FrameworkError, canonical, digest, fail, read_json, validate, expect
from .service import make_dossier, save
from .store import Store, atomic_json
from .assurance import SCOPE_NOTICE
from .i18n import tr


def propose(brief, profile, observations=None, options=None, justifications=None, behavior=None, engine=None):
    check_brief(brief); check_profile(profile)
    if observations is not None:
        check_source(observations)
    if options is not None:
        check_options(options, brief)
    if justifications is not None:
        check_justifications(justifications, brief)
    if behavior is not None:
        from .behavior import check
        check(behavior, brief)
    bindings = {b['kind']: b['candidate'] for b in profile['bindings']}
    caps = {c['id']: c for c in profile['capabilities']}
    checks = []
    for requirement in brief['requirements']:
        covered = [s['id'] for s in brief['steps'] if requirement['id'] in s['requirement_ids']]
        checks.append({'id': 'coverage-' + requirement['id'], 'status': 'PASS' if covered else 'FAIL',
                       'scope': requirement['id'], 'evidence': covered,
                       'meaning': 'Declared design coverage only, not runtime acceptance'})
    for constraint in brief['constraints']:
        cap = caps.get(constraint['capability'])
        checks.append({'id': 'capability-' + constraint['id'], 'scope': constraint['id'],
                       'status': 'FAIL' if cap and cap['status'] == 'unsupported' else 'NOT_EVALUATED',
                       'evidence': [cap['evidence']] if cap else [],
                       'meaning': 'Reconcile requirement with target capability and qualify binding'})
    steps = []
    for step in brief['steps']:
        candidate = bindings.get(step['kind'])
        steps.append({**deepcopy(step), 'candidate': candidate,
                      'binding_status': 'UNQUALIFIED' if candidate else 'MISSING'})
        checks.append({'id': 'binding-' + step['id'], 'scope': step['id'],
                       'status': 'NOT_EVALUATED', 'evidence': [candidate] if candidate else [],
                       'meaning': 'Candidate binding requires platform qualification'})
    questions = deepcopy(brief['unknowns'])
    if observations is not None:
        questions.append({'id': 'migration-reconciliation', 'owner': 'architect',
                          'question': 'Relate observed source operations to requirements and approve preservation or redesign; no equivalence established.'})
    if len({q['id'] for q in questions}) != len(questions):
        fail('DESIGN_DUPLICATE', 'User and generated review questions must have distinct identifiers')
    for rule in profile['organization_rules']:
        checks.append({'id': 'organization-' + rule['id'], 'scope': rule['id'],
                       'status': 'NOT_EVALUATED', 'evidence': [rule['statement']],
                       'meaning': 'Organization policy requires its explicit evaluator or human review'})
    return {
        'schema': 'design-proposal/0.3', 'status': 'PROPOSED_REQUIRES_REVIEW',
        'intent': deepcopy(brief), 'intent_sha256': digest(brief),
        'target': {'id': profile['id'], 'name': profile['target'], 'version': profile['version'],
                   'profile_sha256': digest(profile), 'assurance': profile['assurance']},
        'steps': steps, 'dependencies': deepcopy(brief['dependencies']),
        'organization_rules': deepcopy(profile['organization_rules']),
        'source_observations': deepcopy(observations),
        'options': deepcopy(options), 'justifications': deepcopy(justifications),
        'behavior': deepcopy(behavior),
        'checks': checks, 'unknowns': questions,
        'mode': 'Blocked' if any(c['status'] == 'FAIL' for c in checks) else 'Partial',
        'decision_basis_sha256': digest({'brief': brief, 'profile': profile,
                                        'observations': observations, 'options': options,
                                        'justifications': justifications, 'behavior': behavior, 'engine': engine or fingerprint()}),
        'human_approval': 'NOT_RECORDED', 'runtime_validation': 'NOT_RUN',
        'deployment_authorized': False, 'llm': 'DISABLED',
    }


def snapshot(store, identifier, origin, value, classification, links=()):
    text = canonical(value).decode('utf-8')
    return save(store, 'SourceSnapshot', identifier, {
        'origin': origin, 'owner': 'project-input', 'version': '0.1',
        'classification': classification, 'text': text,
        'text_sha256': hashlib.sha256(text.encode('utf-8')).hexdigest()}, links)


def support_id(identifier, purpose):
    return identifier[:64] + '-' + purpose + '-' + digest(identifier)[:8]


def render(proposal):
    def safe(value):
        return str(value).replace('|', '\\|').replace('\n', ' ').replace('\r', ' ')
    def text_of(value):
        # Generated sentences are stored in English; tr() shows their French form when one exists.
        return safe(tr(value)) if isinstance(value, str) else safe(value)
    def joined(values):
        return '; '.join(map(text_of, values))
    text = [tr('# Proposed design'), '', tr(SCOPE_NOTICE), '', proposal['intent']['name'], '', proposal['intent']['objective'], '',
            tr('Status: PROPOSED_REQUIRES_REVIEW. No approval or platform execution.'), '',
            tr('## Candidate realisation'), '', tr('| Step | Kind | Source | Destination | Candidate |'),
            '|---|---|---|---|---|']
    for step in proposal['steps']:
        text.append('| ' + ' | '.join(safe(step.get(key) or tr('To be qualified')) for key in
                    ('id', 'kind', 'source', 'target', 'candidate')) + ' |')
    text += ['', tr('## Retained dependencies'), '']
    text += [tr('- {before} before {after}').format(before=safe(e['before']), after=safe(e['after']))
             for e in proposal['dependencies']]
    text += ['', tr('## Architectural options'), '']
    if proposal['options']:
        options = proposal['options']
        text += [text_of(options['question']), '',
                 (tr('Proposed candidate, not approved: {option}').format(option=safe(options['proposed_option']))
                  if options['proposed_option'] else tr('Proposed candidate, not approved: none')), '']
        for option in options['alternatives']:
            text += ['### ' + text_of(option['title']), '', text_of(option['description']), '',
                     tr('Benefits: {items}').format(items=joined(option['benefits'])), '',
                     tr('Drawbacks: {items}').format(items=joined(option['drawbacks'])), '',
                     tr('Assumptions: {items}').format(items=joined(option['assumptions'])), '']
            text += [tr('- {criterion}: {assessment} — {rationale}').format(
                         criterion=safe(a['criterion_id']), assessment=a['assessment'], rationale=text_of(a['rationale']))
                     for a in option['assessments']]
            text.append('')
        text += [tr('Consequences: {items}').format(items=joined(options['consequences'])), '',
                 tr('Revisit when: {items}').format(items=joined(options['revisit_when'])), '']
    else:
        text += [tr('Options and choice criteria to be documented before approval.'), '']
    text += [tr('## Requirement justification'), '']
    if proposal['justifications']:
        for item in proposal['justifications']['items']:
            text += [tr('- {requirement} — owner: {owner}').format(requirement=safe(item['requirement_id']), owner=text_of(item['owner'])),
                     tr('  Mechanism: {mechanism}').format(mechanism=text_of(item['mechanism'])),
                     tr('  Assumptions: {items}').format(items=joined(item['assumptions'])),
                     tr('  Planned verification: {plan}').format(plan=text_of(item['verification_plan']))]
    else:
        text += [tr('Coverage links are not sufficient. Mechanisms and verification plans to be provided.')]
    text += ['', tr('## Controls and arbitrations'), '']
    text += [tr('- {id}: {status} — {meaning}').format(id=safe(c['id']), status=c['status'], meaning=text_of(c['meaning']))
             for c in proposal['checks']]
    text += [tr('- {question} Owner: {owner}').format(question=text_of(q['question']), owner=safe(q['owner']))
             for q in proposal['unknowns']]
    text += ['', tr('## Limits'), '',
             tr('Coverage is declarative. Platform candidates remain to be qualified. '
                'Source observations do not automatically become requirements. '
                'The dossier generates neither importable recipes nor evidence of equivalence.'), '']
    if proposal['behavior'] is not None:
        from .behavior import markdown
        text += ['', markdown(proposal['behavior'])]
    return '\n'.join(text)


def build(brief, profile, output, observations=None, classification='internal', options=None, justifications=None, catalogs=(), behavior=None):
    check_brief(brief); check_profile(profile)
    proposal = propose(brief, profile, observations, options, justifications, behavior)
    root = Path(output).resolve()
    if root.exists():
        fail('OUTPUT_EXISTS', 'Design output must be a new directory')
    store = Store.initialize(root / 'workspace', demonstration=classification == 'synthetic')
    document, mode = create_review(store, brief, profile, proposal, observations, classification, options, justifications, catalogs=catalogs, behavior=behavior)
    return write_outputs(store, document, mode, root / 'design.json')


def create_review(store, brief, profile, proposal, observations, classification, options, justifications, expected_base=None, catalogs=(), policy_sources=(), retained_rules=(), behavior=None):
    with store.transaction():
        if expected_base is not None and store.latest('IntegrationDossier', brief['id']) != expected_base:
            fail('DESIGN_STALE_BASE', 'Project advanced before the revision could be written')
        brief_ref = snapshot(store, support_id(brief['id'], 'brief'), 'urn:iaf:design-brief', brief, classification)
        profile_ref = snapshot(store, profile['id'], 'urn:iaf:design-profile', profile, classification)
        from .catalog import import_catalogs
        imported_sources, imported_rules = import_catalogs(store, catalogs) if catalogs else ([], [])
        sources = [brief_ref, profile_ref, *policy_sources, *imported_sources]
        if observations is not None:
            sources.append(snapshot(store, support_id(brief['id'], 'source'), 'urn:iaf:source-evidence', observations, classification))
        if options is not None:
            sources.append(snapshot(store, support_id(brief['id'], 'options'), 'urn:iaf:design-options', options, classification))
        if justifications is not None:
            sources.append(snapshot(store, support_id(brief['id'], 'mechanisms'), 'urn:iaf:design-justifications', justifications, classification))
        if behavior is not None:
            sources.append(snapshot(store, support_id(brief['id'], 'behavior'), 'urn:iaf:integration-behavior', behavior, classification))
        requirement = save(store, 'IntegrationRequirement', brief['id'],
                           {'name': brief['name'], 'description': brief['objective']}, [brief_ref])
        flow = save(store, 'IntegrationFlow', brief['id'],
                    {'name': brief['name'], 'pattern': 'orchestration'}, [brief_ref])
        context = save(store, 'ArchitectureContext', brief['id'],
                       {'name': brief['name'], 'platform': profile['target'],
                        'organization': profile.get('organization', 'UNSPECIFIED')},
                       [profile_ref, *policy_sources, *imported_sources])
        proposal_ref = snapshot(store, support_id(brief['id'], 'design'), 'urn:iaf:design-proposal', proposal, classification, sources)
        sources.append(proposal_ref)
        dossier = make_dossier(store, brief['id'], brief['name'], requirement, flow, context, sources)
        from .design_review import baseline_rules
        policy = save(store, 'RuleSet', 'design-review-policy', baseline_rules())
    from .service import run
    review_run = run(store, dossier, [policy, *retained_rules, *imported_rules])
    validation = store.get(store.get(review_run)['content']['validation'])['content']
    document = {'schema': 'design-document/0.3', 'dossier': dossier,
                'proposal_snapshot': proposal_ref, 'run': review_run, 'proposal': proposal}
    return document, validation['mode']


def write_outputs(store, document, mode, path):
    from .report import markdown
    path = Path(path)
    validate(document, DOCUMENT)
    if path.exists():
        fail('OUTPUT_EXISTS', 'Refusing to overwrite a design revision')
    initial = path.name == 'design.json'
    bundle_path = path.parent / ('dossier-bundle.json' if initial else path.stem + '-bundle.json')
    report_path = path.parent / ('DESIGN.md' if initial else path.stem + '.md')
    if bundle_path.exists() or report_path.exists():
        fail('OUTPUT_EXISTS', 'Refusing to overwrite revision outputs')
    atomic_json(path, document)
    atomic_json(bundle_path, store.bundle([document['run']]))
    report_path.write_text(render(document['proposal']) + '\n' + markdown(store, document['run']), encoding='utf-8', newline='\n')
    return {'output': str(path.parent), 'document': str(path), 'mode': mode, 'human_approval': 'NOT_RECORDED',
            'run': document['run'], 'run_token': store.token(document['run']),
            'intent_sha256': document['proposal']['intent_sha256'], 'proposal_snapshot': document['proposal_snapshot']}


def revise(path, *, brief=None, profile=None, observations=None, options=None, justifications=None, catalogs=None, behavior=None):
    inspect_document(path)  # authentic base required; an engine change is what a rerun resolves
    doc = read_json(path)
    store = Store(Path(path).parent / 'workspace')
    if store.latest('IntegrationDossier', doc['dossier']['id']) != doc['dossier']:
        fail('DESIGN_STALE_BASE', 'Revise the latest dossier revision, not a historical document')
    from .design_review import design_inputs
    indexed = design_inputs(store, doc['dossier'])
    def retained(origin, replacement):
        return replacement if replacement is not None else indexed.get(origin, (None, None))[1]
    brief = retained('urn:iaf:design-brief', brief)
    profile = retained('urn:iaf:design-profile', profile)
    observations = retained('urn:iaf:source-evidence', observations)
    options = retained('urn:iaf:design-options', options)
    justifications = retained('urn:iaf:design-justifications', justifications)
    behavior = retained('urn:iaf:integration-behavior', behavior)
    if brief['id'] != doc['proposal']['intent']['id']:
        fail('DESIGN_SCOPE', 'A revision must retain the project identity')
    proposal = propose(brief, profile, observations, options, justifications, behavior)
    if proposal == doc['proposal'] and catalogs is None:
        fail('DESIGN_NO_CHANGE', 'Inputs are unchanged; no revision needed')
    target = Path(path).parent / ('design-r' + str(doc['dossier']['revision'] + 1) + '.json')
    if target.exists() or target.with_suffix('.md').exists() or target.with_name(target.stem + '-bundle.json').exists():
        fail('OUTPUT_EXISTS', 'Revision output already exists')
    classification = store.get(doc['proposal_snapshot'])['content']['classification']
    old_sources = store.get(doc['dossier'])['content']['sources']
    from .design_review import (BRIEF_ORIGIN, PROFILE_ORIGIN, PROPOSAL_ORIGIN, OPTIONS_ORIGIN,
                                JUSTIFICATIONS_ORIGIN, SOURCE_ORIGIN, BEHAVIOR_ORIGIN)
    design_origins = {BRIEF_ORIGIN, PROFILE_ORIGIN, PROPOSAL_ORIGIN, OPTIONS_ORIGIN,
                      JUSTIFICATIONS_ORIGIN, SOURCE_ORIGIN, BEHAVIOR_ORIGIN}
    policy_sources = [r for r in old_sources if store.get(r)['content']['origin'] not in design_origins] if catalogs is None else []
    old_run = store.get(doc['run'])['content']
    retained_rules = [r for r in store.get(old_run['analysis'])['content']['rulesets']
                      if r['id'] != 'design-review-policy'] if catalogs is None else []
    document, mode = create_review(store, brief, profile, proposal, observations, classification, options, justifications,
        doc['dossier'], catalogs or (), policy_sources, retained_rules, behavior)
    return write_outputs(store, document, mode, target)


def verify_document(path, *, allow_engine_change=False):
    """Recompute from archived inputs; hash presence alone is insufficient.

    Strict by default: the executor must be the one that produced the document. With
    ``allow_engine_change`` a newer executor is accepted when it reproduces exactly the
    archived proposal and review run (state ``IDENTICAL_UNDER_CURRENT_ENGINE``)."""
    path = Path(path)
    doc = read_json(path)
    validate(doc, DOCUMENT)
    expect(doc['dossier'], 'IntegrationDossier')
    expect(doc['proposal_snapshot'], 'SourceSnapshot')
    expect(doc['run'], 'Run')
    store = Store(path.parent / 'workspace')
    store.closure([doc['proposal_snapshot']])
    archived = read_json_text(store.get(doc['proposal_snapshot'])['content']['text'])
    if archived != doc['proposal']:
        fail('DESIGN_TAMPERED', 'Design differs from archived proposal')
    proposal_artifact = store.get(doc['proposal_snapshot'])
    dossier = store.get(doc['dossier'])['content']
    if doc['proposal_snapshot'] not in dossier['sources']:
        fail('DESIGN_LINEAGE', 'Dossier does not pin the declared design')
    sources = [store.get(ref)['content'] for ref in dossier['sources']]
    def input_of(origin):
        matches = [s for s in sources if s['origin'] == origin]
        if len(matches) != 1:
            fail('DESIGN_LINEAGE', 'Expected one input: ' + origin)
        return read_json_text(matches[0]['text'])
    brief = input_of('urn:iaf:design-brief'); profile = input_of('urn:iaf:design-profile')
    source = [s for s in sources if s['origin'] == 'urn:iaf:source-evidence']
    if len(source) > 1:
        fail('DESIGN_LINEAGE', 'Multiple migration sources are unsupported')
    observations = None
    if source:
        observations = check_source(read_json_text(source[0]['text']))
    optional = lambda origin: input_of(origin) if any(s['origin'] == origin for s in sources) else None
    review_run = store.get(doc['run'])['content']
    if review_run['dossier'] != doc['dossier']:
        fail('DESIGN_LINEAGE', 'Review run belongs to a different dossier')
    recorded = review_run['engine']
    changed = recorded != fingerprint()
    if changed and not allow_engine_change:
        fail('DESIGN_REPLAY', 'Design or executor changed; review a new proposal')
    # The proposal pins its executor inside decision_basis_sha256: recompute under the
    # recorded pin so that only the design content is compared.
    if propose(brief, profile, observations, optional('urn:iaf:design-options'), optional('urn:iaf:design-justifications'),
               optional('urn:iaf:integration-behavior'), engine=recorded) != archived:
        if changed:
            fail('ENGINE_RESULT_CHANGED', 'The current engine proposes a different design for these inputs; rerun the dossier')
        fail('DESIGN_REPLAY', 'Design or executor changed; review a new proposal')
    from .service import replay
    result = replay(store, doc['run'], allow_engine_change=allow_engine_change)
    return {'identical': True, 'mode': result['mode'], 'approval': 'NOT_INFERRED', 'run': doc['run'],
            'replay': result['replay'], 'recorded_engine': recorded, 'current_engine': fingerprint()}


def inspect_document(path):
    """Read-side check (ADR-032): never blocks on an engine change, always on tampering.

    Returns ``replay`` = IDENTICAL, IDENTICAL_UNDER_CURRENT_ENGINE or
    CHANGED_UNDER_CURRENT_ENGINE. The last one means the archived result is shown as
    recorded but the current code computes something else: it cannot carry a new decision
    until the dossier is rerun. Any divergence with an unchanged engine is an integrity
    failure and raises."""
    try:
        return verify_document(path, allow_engine_change=True)
    except FrameworkError as exc:
        if exc.code not in RESULT_DIVERGENCE_CODES:
            raise
        doc = read_json(Path(path))
        store = Store(Path(path).parent / 'workspace')
        run = store.get(doc['run'])['content']
        if run['engine'] == fingerprint():
            raise
        validation = store.get(run['validation'])['content']
        return {'identical': False, 'mode': validation['mode'], 'approval': 'NOT_INFERRED', 'run': doc['run'],
                'replay': ENGINE_CHANGED_RESULT_CHANGED, 'recorded_engine': run['engine'], 'current_engine': fingerprint(),
                'divergence': {'code': exc.code, 'message': str(exc)}}


def review_status(path, *, verified=None):
    """Decisions bound to the document's run. ``verified`` reuses an inspect_document()
    result (avoids a second full replay); without it the document is inspected here."""
    verified = verified or inspect_document(path)
    doc = read_json(path)
    store = Store(Path(path).parent / 'workspace')
    from .service import impact
    rows = [row for row in impact(store)['decisions']
            if store.get(row['decision'])['content']['run'] == doc['run']]
    reproduced = verified['replay'] != ENGINE_CHANGED_RESULT_CHANGED
    if not reproduced:
        for row in rows:
            row['approval_applies'] = False
            row['engine_note'] = 'The current engine no longer reproduces the reviewed result; rerun before relying on this decision'
    return {'run': doc['run'], 'decisions': rows, 'replay': verified['replay'],
            'approval_applies': reproduced and any(row['approval_applies'] for row in rows),
            'runtime_validation': 'NOT_RUN', 'deployment_authorized': False}


def read_json_text(text):
    from .model import loads
    return loads(text)
