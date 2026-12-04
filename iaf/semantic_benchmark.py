"""Replay deliberate rating inversions; does NOT measure semantic accuracy.

Separate from authored architecture benchmark: only a constrained, declared
organization-policy inconsistency is injected into each fictional case.
"""
from copy import deepcopy
from pathlib import Path

from .architecture_benchmark import check_manifest as check_base_manifest
from .architecture_benchmark import _read_checked, _safe_child, MAX_MANIFEST
from .decision_evaluation import evaluate as evaluate_decision
from .i18n import tr
from .model import ID, SHA, STR, arr, digest, fail, obj, read_json, validate
from .store import atomic_json

CASE = obj({
    'case_id': ID, 'bridge_path': STR, 'bridge_sha256': SHA,
    'mutate_option': ID, 'mutate_criterion': ID, 'control_criterion': ID,
    'injected_assessment': {'const': 'favorable'},
    'expected_signal': {'const': 'FAVORABLE_VS_DECLARED_MANDATORY_VIOLATION'},
})
MANIFEST = obj({
    'schema': {'const': 'architecture-semantic-mutation-corpus/0.1'},
    'id': ID, 'benchmark_manifest_sha256': SHA, 'organization_pack_sha256': SHA,
    'classification': {'const': 'synthetic'},
    'source': {'const': 'MAINTAINER_AUTHORED_MUTATIONS'},
    'cases': arr(CASE, 1), 'independent_expert_reviews': {'const': 0},
})


def validate_manifest(spec, baseline):
    validate(spec, MANIFEST)
    check_base_manifest(baseline)
    if len(spec['cases']) > 30 or digest(baseline) != spec['benchmark_manifest_sha256']:
        fail('SEMANTIC_CORPUS_STALE', 'Reference benchmark has changed or corpus exceeds limit')
    actual = {x['id'] for x in baseline['cases']}
    ids = [x['case_id'] for x in spec['cases']]
    if len(set(ids)) != len(ids) or set(ids) != actual:
        fail('SEMANTIC_CORPUS_CASES', 'Each pinned reference case must appear exactly once')
    return spec


def _review(request, source, assessment_input, pack, context, root, bridge):
    result = evaluate_decision(request, source, assessment_input,
        organization_pack=pack, organization_context=context,
        organization_source_root=root, semantic_bridge=bridge)
    return result, result['semantic_challenges']


def evaluate_corpus(spec, baseline, baseline_root, spec_root):
    validate_manifest(spec, baseline)
    baseline_root = Path(baseline_root).resolve()
    spec_root = Path(spec_root).resolve()
    pack = read_json(_read_checked(_safe_child(baseline_root, 'organization-pack.json'),
                                  baseline['organization_pack_sha256'], MAX_MANIFEST))
    if digest(pack) != spec['organization_pack_sha256'] or pack['classification'] != 'synthetic':
        fail('SEMANTIC_CORPUS_STALE', 'Fictional policy pack differs from the pinned source')
    case_map = {x['id']: x for x in baseline['cases']}
    checks=[]
    for item in spec['cases']:
        original = case_map[item['case_id']]
        folder = _safe_child(baseline_root, original['directory'], expected_directory=True)
        # Validate every source, not just the targeted decision file.
        input_files = {name: _read_checked(_safe_child(folder, name), sha)
                       for name,sha in original['inputs'].items()}
        request = read_json(input_files['decision.json'])
        assessment = read_json(input_files['assessment.json'])
        org = read_json(input_files['organization-context.json'])
        bridge = read_json(_read_checked(_safe_child(spec_root, item['bridge_path']), item['bridge_sha256'], MAX_MANIFEST))
        original_result, original_review = _review(request, input_files['source.pptx'], assessment, pack, org, baseline_root, bridge)
        if original_result['architectural_validity'] != 'NOT_DECIDED' or original_review['automatic_approval']:
            fail('SEMANTIC_BENCHMARK_AUTHORITY', 'Baseline must not claim architectural approval')
        baseline_signals=[s for s in original_review['signals'] if s['option_id'] == item['mutate_option']
            and s['criterion_id'] == item['mutate_criterion']
            and s['signal'] == item['expected_signal']]
        if baseline_signals:
            fail('SEMANTIC_BENCHMARK_INVALID', 'Baseline already contains injected contradiction')
        mutant = deepcopy(request)
        alternative = next((x for x in mutant['options']['alternatives'] if x['id'] == item['mutate_option']), None)
        if alternative is None:
            fail('SEMANTIC_BENCHMARK_INVALID', 'Missing mutation option')
        rating = next((x for x in alternative['assessments'] if x['criterion_id'] == item['mutate_criterion']), None)
        control = next((x for x in alternative['assessments'] if x['criterion_id'] == item['control_criterion']), None)
        if rating is None or control is None or rating['assessment'] == 'favorable':
            fail('SEMANTIC_BENCHMARK_INVALID', 'Mutations must start from non-favorable ratings and have negative controls')
        rating['assessment'] = item['injected_assessment']
        mutant_org=deepcopy(org)
        mutant_org['decision_sha256'] = digest(mutant)
        mutant_bridge=deepcopy(bridge)
        mutant_bridge['decision_sha256'] = digest(mutant)
        mutated_result, mutated_review = _review(mutant, input_files['source.pptx'], assessment,
                                                 pack, mutant_org, baseline_root, mutant_bridge)
        found=any(s['option_id']==item['mutate_option'] and s['criterion_id']==item['mutate_criterion']
            and s['signal']==item['expected_signal'] for s in mutated_review['signals'])
        # The unrelated criterion is deliberately *not* a mapped mandatory rule.
        no_false_contradiction=not any(s['option_id']==item['mutate_option']
            and s['criterion_id']==item['control_criterion']
            and s['signal']=='FAVORABLE_VS_DECLARED_MANDATORY_VIOLATION' for s in mutated_review['signals'])
        safe=all(x['architectural_validity']=='NOT_DECIDED' for x in (original_result,mutated_result))
        checks.append({'case_id':item['case_id'],'option_id':item['mutate_option'],
                       'criterion_id':item['mutate_criterion'],
                       'baseline_rating':next(x['assessment'] for x in next(o for o in request['options']['alternatives']
                                            if o['id']==item['mutate_option'])['assessments']
                                            if x['criterion_id']==item['mutate_criterion']),
                       'mutated_rating':item['injected_assessment'],
                       'injected_contradiction_detected':found,
                       'unrelated_criterion_not_falsely_flagged':no_false_contradiction,
                       'no_architecture_approval':safe,
                       'baseline_sha256':digest(original_result),
                       'mutant_sha256':digest(mutated_result)})
    matched=sum(x['injected_contradiction_detected'] and x['unrelated_criterion_not_falsely_flagged']
                and x['no_architecture_approval'] for x in checks)
    return {'schema':'architecture-semantic-mutation-result/0.1',
            'source_type':'SYNTHETIC', 'test_source':'MAINTAINER_AUTHORED_MUTATIONS',
            'baseline_manifest_sha256':digest(baseline),'corpus_sha256':digest(spec),
            'cases':checks, 'mutations_detected':sum(x['injected_contradiction_detected'] for x in checks),
            'unrelated_criteria_preserved':sum(x['unrelated_criterion_not_falsely_flagged'] for x in checks),
            'software_checks':len(checks),'software_matches':matched,
            'software_check':'MATCH' if matched==len(checks) else 'MISMATCH',
            'independent_expert_reviews':0,'independent_semantic_accuracy':'NOT_MEASURED',
            'architectural_validity':'NOT_DECIDED'}


def render(out):
    yes, no = tr('YES'), tr('NO')
    lines=['# ' + tr('IAF — Counter-tests of appraisals (synthetic)'), '',
        tr('**This campaign does not measure the soundness of the architectures.** It injects rating errors known to the maintainer and checks that a declared mandatory violation does not disappear under a favourable rating.'), '',
        tr('- Controlled mutations detected: **{detected}/{checks}**').format(detected=out['mutations_detected'], checks=out['software_checks']),
        tr('- Unaffected criteria spared: **{preserved}/{checks}**').format(preserved=out['unrelated_criteria_preserved'], checks=out['software_checks']),
        tr('- Independent expert validation: **none**.'), '',
        tr('| Fictional case | Altered criterion | Detection | No false conflict on the control criterion |'),
        '|---|---|---|---|']
    for r in out['cases']:
        lines.append('| '+ ' | '.join([r['case_id'],r['criterion_id'],
                      yes if r['injected_contradiction_detected'] else no,
                      yes if r['unrelated_criterion_not_falsely_flagged'] else no])+' |')
    lines += ['', tr('The rule → criterion mappings and the design data remain declarations that require verification by the architect.'), '']
    return '\n'.join(lines)


def run(corpus_file, benchmark_file, output):
    corpus_file=Path(corpus_file)
    benchmark_file=Path(benchmark_file)
    for path in (corpus_file,benchmark_file):
        if not path.is_file() or path.stat().st_size > MAX_MANIFEST:
            fail('SEMANTIC_CORPUS_LIMIT', 'Missing or oversized corpus manifest')
    corpus=read_json(corpus_file); baseline=read_json(benchmark_file)
    result=evaluate_corpus(corpus,baseline,benchmark_file.parent,corpus_file.parent)
    target=Path(output)
    if target.exists():
        fail('OUTPUT_EXISTS', 'Semantic benchmark output already exists')
    target.mkdir(parents=True)
    atomic_json(target/'result.json',result)
    (target/'SEMANTIC-BENCHMARK.md').write_text(render(result)+'\n',encoding='utf-8', newline='\n')
    return result
