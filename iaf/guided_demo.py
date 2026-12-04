"""Offline first-use and governance demonstration; never records a decision."""
from pathlib import Path
from .intake import guide
from .design import verify_document, revise
from .model import read_json, fail
from .store import Store, atomic_json
from .i18n import tr
from .policy import ORIGIN


def execute(output):
    root = Path(output).resolve()
    if root.exists():
        fail('OUTPUT_EXISTS', 'Demo output must be new')
    fixtures = Path(__file__).parent / 'fixtures'
    intake = read_json(fixtures / 'guided/intake.json')
    answers = read_json(fixtures / 'guided/answers.json')
    initial, _ = guide(root / '01-questions', objective=intake['objective'])
    proposed, _ = guide(root / '02-design', intake=intake, answers=answers, classification='synthetic')
    governed, _ = guide(root / '03-draft-policy', intake=intake, answers=answers, classification='synthetic',
                        catalogs=[str(fixtures / 'governance/generic-catalog.json')])
    plain_path = root / '02-design/project/design.json'
    governed_path = root / '03-draft-policy/project/design.json'
    plain = read_json(plain_path)
    guarded = read_json(governed_path)
    revised = revise(plain_path, profile=read_json(fixtures / 'design/boomi.json'))
    store = Store(governed_path.parent / 'workspace')
    bundle = read_json(governed_path.parent / 'dossier-bundle.json')
    restored = Store.initialize(root / 'restored')
    roots = restored.import_bundle(bundle)
    checks = {
        'phrase_produces_questions': initial['stage'] == 'QUESTIONS_REQUIRED',
        'answers_produce_design': proposed['stage'] == 'DESIGN_PROPOSED',
        'unknown_target_remains_explicit': plain['proposal']['target']['name'] == 'UNBOUND',
        'draft_policy_blocks_review': governed['design']['mode'] == 'Blocked',
        'draft_policy_does_not_change_need': plain['proposal']['intent'] == guarded['proposal']['intent'],
        'design_replays': verify_document(plain_path)['identical'],
        'governed_design_replays': verify_document(governed_path)['identical'],
        'target_revision_preserves_need': read_json(revised['document'])['proposal']['intent'] == plain['proposal']['intent'],
        'policy_is_pinned': any(a['kind'] == 'SourceSnapshot' and a['content']['origin'] == ORIGIN
                                for a in bundle['payload']['artifacts']),
        'bundle_restores_exactly': restored.bundle(roots) == bundle,
        'no_decisions_created': not store.all_refs('ArchitectureDecision'),
        'no_runtime_claim': guarded['proposal']['runtime_validation'] == 'NOT_RUN',
    }
    if not all(checks.values()):
        fail('GUIDED_DEMO_FAILED', 'Guided demonstration invariant failed')
    summary = {'checks': checks, 'passed': len(checks), 'human_approvals': 0,
               'platform_execution': 'NOT_RUN', 'publication_authentication': 'NOT_IMPLEMENTED'}
    atomic_json(root / 'summary.json', summary)
    (root / 'RESULTATS.md').write_text(
        tr('# Guided path: synthetic results') + '\n\n'
        + '\n'.join(tr('- {check}: verified').format(check=k) for k in checks)
        + '\n\n' + tr('02-design/project/DESIGN.md: proposal to be reviewed. '
                     '03-draft-policy/project/DESIGN.md: blocking expected because of draft rules. '
                     'No human approval or platform execution.') + '\n', encoding='utf-8', newline='\n')
    return summary
