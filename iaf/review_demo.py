"""Synthetic end-to-end design review, decision history and negative approval cases."""
from copy import deepcopy
from pathlib import Path
from . import __version__

from .design import build, revise, verify_document, review_status
from .model import FrameworkError, fail, read_json
from .service import impact, record_decision, run, save
from .store import Store, atomic_json
from .i18n import tr


def synthetic_decision(store, run_ref, identifier):
    if store.config['mode'] != 'demonstration':
        fail('DEMO_ONLY', 'Automated decision examples require a demonstration workspace')
    validation = store.get(store.get(run_ref)['content']['validation'])['content']
    resolutions = {f['rule_id']: 'SYNTHETIC DEMONSTRATION ONLY: accept the archived design assumption, without runtime evidence.'
                   for f in validation['checks'] if f['method'] == 'human' and f['status'] == 'NOT_EVALUATED'}
    return record_decision(store, identifier, run_ref, 'approve',
                           'SYNTHETIC DEMONSTRATION ONLY; no real architecture approval.', resolutions=resolutions)


def execute(output):
    root = Path(output).resolve()
    if root.exists():
        fail('OUTPUT_EXISTS', 'Review demonstration output must be new')
    fixtures = Path(__file__).parent / 'fixtures/design'
    brief = read_json(fixtures / 'need.json')
    profile = read_json(fixtures / 'workato.json')
    options = read_json(fixtures / 'options.json')
    mechanisms = read_json(fixtures / 'justifications.json')
    first = build(brief, profile, root / 'project', classification='synthetic')
    store = Store(root / 'project/workspace')
    refused = None
    try:
        synthetic_decision(store, first['run'], 'must-not-exist')
    except FrameworkError as error:
        refused = error.code
    detailed = revise(root / 'project/design.json', options=options, justifications=mechanisms)
    decision = synthetic_decision(store, detailed['run'], 'synthetic-design-choice')
    changed_options = deepcopy(options)
    changed_options['proposed_option'] = 'direct-request'
    revised = revise(detailed['document'], options=changed_options)
    for path in [root / 'project/design.json', Path(detailed['document']), Path(revised['document'])]:
        verify_document(path)
    # Reproduce the original audit failure with an intentionally weak ordinary policy.
    bad = deepcopy(brief)
    bad['requirements'].append({'id': 'uncovered', 'statement': 'Keep a transaction audit record',
                                'acceptance': 'A record can be retrieved for each command'})
    blocked = build(bad, profile, root / 'blocked', classification='synthetic')
    bad_store = Store(root / 'blocked/workspace')
    with bad_store.transaction():
        policy = save(bad_store, 'RuleSet', 'weak', {'schema': 'rule-bundle/1.0', 'id': 'weak',
            'version': '1', 'owner': 'synthetic', 'rules': [{'id': 'name-only', 'version': '1',
            'description': 'A weak policy cannot bypass design controls', 'owner': 'synthetic',
            'scope': 'generic', 'method': 'deterministic', 'severity': 'error', 'mandatory': True,
            'waivable': False, 'applies': [], 'predicate': {'op': 'nonempty', 'path': 'flow.content.name'}}]})
    document = read_json(root / 'blocked/design.json')
    ordinary = run(bad_store, document['dossier'], [policy])
    ordinary_mode = bad_store.get(bad_store.get(ordinary)['content']['validation'])['content']['mode']
    decision_content = store.get(decision)['content']
    row = next(r for r in impact(store)['decisions'] if r['decision'] == decision)
    closure = store.closure([decision])
    checks = {
        'incomplete_design_cannot_be_approved': refused == 'APPROVAL_BLOCKED',
        'design_creates_an_ordinary_review_run': first['run']['kind'] == 'Run',
        'approval_requires_explicit_human_resolutions': bool(decision_content['resolutions']),
        'decision_pins_options_and_mechanisms': {'urn:iaf:design-options', 'urn:iaf:design-justifications'} <=
            {a['content']['origin'] for a in closure if a['kind'] == 'SourceSnapshot'},
        'synthetic_decision_is_marked_demonstration': decision_content['assurance'] == 'demonstration',
        'changed_choice_creates_new_review': detailed['run'] != revised['run'],
        'previous_decision_is_flagged_for_reconsideration': row['state'] == 'to_reconsider',
        'new_design_does_not_inherit_a_decision': review_status(revised['document'])['decisions'] == [],
        'historical_documents_still_replay': all(verify_document(p)['identical'] for p in
            [root / 'project/design.json', Path(detailed['document']), Path(revised['document'])]),
        'uncovered_requirement_blocks_design': blocked['mode'] == 'Blocked',
        'weak_ordinary_policy_cannot_bypass_design': ordinary_mode == 'Blocked',
        'no_runtime_or_deployment_claim': not read_json(revised['document'])['proposal']['deployment_authorized'],
    }
    if not all(checks.values()):
        fail('REVIEW_DEMO_FAILED', 'A unified review invariant failed')
    summary = {'version': __version__, 'checks': checks, 'passed': len(checks),
               'assurance': 'synthetic demonstration only', 'platform_execution': 'NOT_RUN',
               'real_human_approvals': 0}
    atomic_json(root / 'summary.json', summary)
    (root / 'RESULTATS.md').write_text(tr('# Unified review on synthetic data') + '\n\n'
        + '\n'.join(tr('- {check}: verified').format(check=key) for key in checks)
        + '\n\n' + tr('A single simulated decision, marked demonstration, exercises the workflow. '
                     'No real approval, no platform call and no deployment.') + '\n', encoding='utf-8', newline='\n')
    return summary
