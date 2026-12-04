"""Synthetic behavior scenarios, graph and unified review; no platform execution."""
from copy import deepcopy
from pathlib import Path
from .behavior import simulate, graph
from .intake import guide
from .design import verify_document, revise
from .model import read_json, digest, fail
from .store import Store, atomic_json
from .i18n import tr


def execute(output):
    root = Path(output).resolve()
    if root.exists():
        fail('OUTPUT_EXISTS', 'Behavior demonstration output must be new')
    fixtures = Path(__file__).parent / 'fixtures'
    intake = read_json(fixtures / 'guided/intake.json')
    answers = read_json(fixtures / 'guided/answers.json')
    behavior_answers = read_json(fixtures / 'behavior/answers.json')
    result, _ = guide(root / 'guided', intake=intake, answers=answers, classification='synthetic',
                      behavior_answers=behavior_answers)
    behavior = read_json(root / 'guided/behavior.json')
    atomic_json(root / 'state-graph.json', graph(behavior))
    cases = {
        'nominal': (['valid', 'persisted', 'business_success'], 'COMPLETED', 1),
        'invalid_input': (['invalid'], 'REJECTED', 0),
        'persistence_failure': (['valid', 'persistence_failed'], 'HOLD', 0),
        'temporary_failure_no_effect': (['valid', 'persisted', 'temporary_failure_no_effect', 'business_success'], 'COMPLETED', 2),
        'attempt_budget_exhausted': (['valid', 'persisted'] + ['temporary_failure_no_effect'] * 3, 'HOLD', 3),
        'lost_response_unknown': (['valid', 'persisted', 'response_lost', 'inconclusive'], 'HOLD', 1),
        'lost_response_matching_record': (['valid', 'persisted', 'response_lost', 'matching_record'], 'COMPLETED', 1),
        'confirmed_no_effect_before_resend': (['valid', 'persisted', 'response_lost', 'confirmed_no_effect', 'business_success'], 'COMPLETED', 2),
        'permanent_rejection': (['valid', 'persisted', 'permanent_rejection'], 'REJECTED', 1),
        'conflicting_record': (['valid', 'persisted', 'response_lost', 'conflicting_record'], 'HOLD', 1),
        'unknown_side_effect': (['valid', 'persisted', 'temporary_failure_unknown_effect', 'inconclusive'], 'HOLD', 1),
    }
    checks = {}
    for name, (events, expected_state, attempts) in cases.items():
        trace = {'schema': 'behavior-trace/0.1', 'behavior_sha256': digest(behavior), 'events': events}
        actual = simulate(behavior, trace)
        atomic_json(root / 'traces' / (name + '-input.json'), trace)
        atomic_json(root / 'traces' / (name + '-result.json'), actual)
        checks[name] = actual['state'] == expected_state and actual['attempts'] == attempts
    broken = deepcopy(behavior_answers)
    broken['values']['timeout_ms'] = 15000
    rejected, _ = guide(root / 'budget-conflict', intake=intake, answers=answers,
                         behavior_answers=broken, classification='synthetic')
    checks['inconsistent_budget_blocks_review'] = rejected['design']['mode'] == 'Blocked'
    old_path = root / 'guided/project/design.json'
    revised_behavior = deepcopy(behavior)
    revised_behavior['declarations']['correlation_owner'] = 'Another synthetic integration owner'
    revised = revise(old_path, behavior=revised_behavior)
    checks['behavior_revision_preserves_business_need'] = read_json(revised['document'])['proposal']['intent'] == read_json(old_path)['proposal']['intent']
    checks['original_and_revision_replay'] = verify_document(old_path)['identical'] and verify_document(revised['document'])['identical']
    store = Store(old_path.parent / 'workspace')
    bundle = read_json(old_path.parent / 'dossier-bundle.json')
    restored = Store.initialize(root / 'restored')
    roots = restored.import_bundle(bundle)
    checks['bundle_retains_behavior_and_sources'] = restored.bundle(roots) == bundle
    checks['no_decision_or_platform_claim'] = not store.all_refs('ArchitectureDecision') and result['design']['human_approval'] == 'NOT_RECORDED'
    if not all(checks.values()):
        fail('BEHAVIOR_DEMO_FAILED', 'A behavior demonstration invariant failed')
    summary = {'version': '0.5.0', 'checks': checks, 'passed': len(checks),
               'assurance': 'synthetic event traces only', 'platform_execution': 'NOT_RUN', 'human_approvals': 0}
    atomic_json(root / 'summary.json', summary)
    (root / 'RESULTATS.md').write_text(tr('# Design behaviours on synthetic events') + '\n\n'
        + '\n'.join(tr('- {check}: verified').format(check=key) for key in checks)
        + '\n\n' + tr('Read guided/project/DESIGN.md and the traces/*.json files. '
                     'Events are labelled by the scenario: they do not result from ERP calls. '
                     'A "confirmed absence of effect" reconciliation does not mean a mere "not found". '
                     'Delays are not measured; no approval or runtime guarantee is created.') + '\n', encoding='utf-8', newline='\n')
    return summary
