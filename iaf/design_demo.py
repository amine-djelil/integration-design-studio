"""Local semantic portability experiment; no platform or human approval claims."""
from pathlib import Path
from .design import build, verify_document
from .model import read_json, fail
from .store import Store, atomic_json
from .i18n import tr


def execute(output):
    root = Path(output).resolve()
    if root.exists():
        fail('OUTPUT_EXISTS', 'Demo output must be new')
    fixtures = Path(__file__).parent / 'fixtures' / 'design'
    brief = read_json(fixtures / 'need.json')
    a = read_json(fixtures / 'workato.json')
    b = read_json(fixtures / 'boomi.json')
    source = read_json(fixtures / 'migration-plan.synthetic.json')
    from .design_adapters import source_observations
    source = source_observations(source)
    variants = [('new-workato', a, None), ('new-boomi', b, None), ('migration-workato', a, source)]
    documents = []
    for name, profile, plan in variants:
        build(brief, profile, root / name, plan, 'synthetic')
        verify_document(root / name / 'design.json')
        documents.append(read_json(root / name / 'design.json'))
    proposals = [d['proposal'] for d in documents]
    checks = {
        'same_intent_across_three_paths': len({p['intent_sha256'] for p in proposals}) == 1,
        'contracts_preserved': all(p['intent']['contracts'] == brief['contracts'] for p in proposals),
        'dependency_order_preserved': all(p['dependencies'] == brief['dependencies'] for p in proposals),
        'requirements_preserved': all(p['intent']['requirements'] == brief['requirements'] for p in proposals),
        'target_views_differ': proposals[0]['steps'] != proposals[1]['steps'],
        'target_change_requires_new_review': proposals[0]['decision_basis_sha256'] != proposals[1]['decision_basis_sha256'],
        'migration_adds_observations_only': proposals[0]['source_observations'] is None and len(proposals[2]['source_observations']['observations']) == 2,
        'migration_requires_reconciliation': any(q['id'] == 'migration-reconciliation' for q in proposals[2]['unknowns']),
        'no_invented_approval': all(p['human_approval'] == 'NOT_RECORDED' for p in proposals),
        'no_runtime_claim': all(p['runtime_validation'] == 'NOT_RUN' and not p['deployment_authorized'] for p in proposals),
    }
    # Restore the full dossier and sources in a different local store.
    bundle = read_json(root / 'new-workato' / 'dossier-bundle.json')
    imported = Store.initialize(root / 'restored')
    imported.import_bundle(bundle)
    checks['bundle_restores_exact_closure'] = imported.bundle([documents[0]['run']]) == bundle
    if not all(checks.values()):
        fail('DESIGN_EXPERIMENT_FAILED', 'Portability invariants did not hold')
    summary = {'schema': 'design-experiment/0.1', 'checks': checks, 'passed': len(checks),
               'scope': 'Synthetic design data and illustrative target views only',
               'platform_execution': 'NOT_RUN', 'human_approval': 'NOT_RECORDED',
               'intent_sha256': proposals[0]['intent_sha256']}
    atomic_json(root / 'summary.json', summary)
    (root / 'RESULTATS.md').write_text(
        tr('# Portability experiment result') + '\n\n'
        + '\n'.join(tr('- {check}: verified').format(check=k) for k in checks)
        + '\n\n' + tr('The need, the contracts and the dependencies are preserved between two '
                     'illustrative views. This proves neither Workato or Boomi compatibility nor '
                     'business equivalence. Bindings and capabilities remain to be qualified. '
                     'The migration requires a human reconciliation of the observations.') + '\n', encoding='utf-8', newline='\n')
    return summary
