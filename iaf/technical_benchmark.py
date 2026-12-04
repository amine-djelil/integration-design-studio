"""Maintainer-authored technical counterexample replay, no independent expertise claim."""
from pathlib import Path

from .architecture_benchmark import check_manifest as check_base, _read_checked, _safe_child
from .decision_evaluation import evaluate
from .i18n import tr
from .model import ID, SHA, arr, digest, fail, obj, read_json, validate
from .store import atomic_json
from .technical_warrants import REQUEST as WARRANT_SCHEMA, render as render_warrants

ENTRY = obj({
    'id': ID, 'directory': {'type': 'string', 'minLength': 1},
    'decision_sha256': SHA, 'warrants_sha256': SHA,
    'criterion_id': ID, 'target_option': ID, 'control_option': ID,
    'expected_signal': {'const': 'FAVORABLE_WITH_DECLARED_TECHNICAL_TENSION'},
})
MANIFEST = obj({
    'schema': {'const': 'architecture-technical-warrant-corpus/0.1'},
    'classification': {'const': 'synthetic'},
    'provenance': {'const': 'MAINTAINER_AUTHORED_NOT_INDEPENDENT'},
    'baseline_manifest_sha256': SHA,
    'independent_expert_reviews': {'const': 'NOT_PROVIDED'},
    'cases': arr(ENTRY, 1),
})


def check_manifest(manifest, baseline):
    validate(manifest, MANIFEST)
    check_base(baseline)
    if manifest['baseline_manifest_sha256'] != digest(baseline):
        fail('TECH_BENCH_STALE', 'Baseline benchmark manifest differs from pinned copy')
    entries=manifest['cases']
    reference={x['id'] for x in baseline['cases']}
    if len(entries) != len(reference) or len(set(x['id'] for x in entries)) != len(entries) or {x['id'] for x in entries} != reference:
        fail('TECH_BENCH_CASES', 'Technical benchmark must cover each baseline case exactly once')
    if any(c['target_option']==c['control_option'] for c in entries):
        fail('TECH_BENCH_CASES', 'Target and negative-control alternatives must differ')
    return manifest


def evaluate_corpus(manifest, baseline, base_root, technical_root):
    check_manifest(manifest, baseline)
    base_root=Path(base_root).resolve()
    technical_root=Path(technical_root).resolve()
    source={x['id']:x for x in baseline['cases']}
    rows=[]
    for spec in manifest['cases']:
        base=source[spec['id']]
        base_dir=_safe_child(base_root, base['directory'],True)
        paths={name:_read_checked(_safe_child(base_dir,name),base['inputs'][name]) for name in ('source.pptx','assessment.json')}
        folder=_safe_child(technical_root,spec['directory'],True)
        decision=read_json(_read_checked(_safe_child(folder,'decision.json'),spec['decision_sha256'],2*1024*1024))
        warrants=read_json(_read_checked(_safe_child(folder,'warrants.json'),spec['warrants_sha256'],2*1024*1024))
        validate(warrants,WARRANT_SCHEMA)
        result=evaluate(decision,paths['source.pptx'],read_json(paths['assessment.json']),technical_warrants=warrants)
        table=result['technical_warrants']['findings']
        if not any(x['criterion_id']==spec['criterion_id'] for x in result['matrix']):
            fail('TECH_BENCH_CASES','Missing criterion in the selected benchmark case')
        positive=[x for x in table if x['option_id']==spec['target_option'] and x['criterion_id']==spec['criterion_id']]
        control=[x for x in table if x['option_id']==spec['control_option'] and x['criterion_id']==spec['criterion_id']]
        if len(positive)!=1 or len(control)!=1:
            fail('TECH_BENCH_CASES','Exactly one target and one negative control are required')
        detected=positive[0]['signal']==spec['expected_signal']
        spared=control[0]['comparison']=='NO_DECLARED_TENSION' and control[0]['signal'] is None
        rows.append({
            'case_id':spec['id'],'criterion_id':spec['criterion_id'],
            'seeded_tension_detected':detected, 'negative_control_spared':spared,
            'target_observed_signal':positive[0]['signal'],
            'control_state':control[0]['comparison'],
            'source_assurance':positive[0]['source_assurance'],
            'warrant_sha256':result['technical_warrants']['warrant_sha256'],
            'checks':[{'check_id':f['check_id'],'option_id':f['option_id'],
                       'criterion_id':f['criterion_id'],'flagged':f['comparison']=='DECLARED_REQUIREMENT_TENSION'}
                      for f in table],
            'architectural_validity':'NOT_DECIDED',
        })
    return {
        'schema':'architecture-technical-warrant-benchmark-result/0.1',
        'classification':'synthetic','corpus_sha256':digest(manifest),
        'baseline_manifest_sha256':digest(baseline),
        'cases':rows,
        'seeded_tensions_detected':sum(row['seeded_tension_detected'] for row in rows),
        'negative_controls_spared':sum(row['negative_control_spared'] for row in rows),
        'software_check':'MATCH' if all(row['seeded_tension_detected'] and row['negative_control_spared'] for row in rows) else 'MISMATCH',
        'independent_expert_reviews':0,
        'real_world_false_positive_rate':'NOT_MEASURED',
        'independent_semantic_accuracy':'NOT_MEASURED',
        'architectural_validity':'NOT_DECIDED',
        'human_approval':'NOT_RECORDED',
    }


def render(result):
    lines=[tr('# IAF — Technical bench outside organizational policies'), '',
           tr('**Fictitious** corpus, with requirements, properties and oracles written by the maintainer.'),
           tr('No independent opinion or technical truth is demonstrated.'), '',
           tr('Cases: **{cases}**; seeded tensions detected: **{detected}**; controls spared: **{spared}**.').format(
               cases=len(result['cases']), detected=result['seeded_tensions_detected'], spared=result['negative_controls_spared']), '',
           tr('| Case | Criterion | Seeded tension | Control criterion | Sources |'), '|---|---|---|---|---|']
    for x in result['cases']:
        lines.append(f"| {x['case_id']} | {x['criterion_id']} | {x['seeded_tension_detected']} | {x['negative_control_spared']} | {x['source_assurance']} |")
    lines.extend(['', tr('The results do not cover unstructured technical judgements and do not verify the truth of the data.'),
                  tr('Real false-positive rates and agreement of independent architects remain `NOT_MEASURED`.'), ''])
    return '\n'.join(lines)


def run(corpus_file, baseline_file, output, reviews_file=None):
    cf=Path(corpus_file);bf=Path(baseline_file)
    if any(not p.is_file() or p.stat().st_size>2*1024*1024 for p in (cf,bf)):
        fail('TECH_BENCH_INPUT','Missing or oversized manifest')
    corpus,baseline=read_json(cf),read_json(bf)
    result=evaluate_corpus(corpus,baseline,bf.parent,cf.parent)
    target=Path(output)
    if target.exists():fail('OUTPUT_EXISTS','Benchmark output must be a new directory')
    target.mkdir(parents=True)
    from .technical_expert_reviews import blank_template, compare, read_labels, render as render_experts
    atomic_json(target/'EXPERT-REVIEW-TEMPLATE.json',blank_template(result))
    if reviews_file:
        result['expert_comparison']=compare(read_labels(reviews_file),result)
        (target/'EXPERT-COMPARISON.md').write_text(render_experts(result['expert_comparison']),encoding='utf-8', newline='\n')
    atomic_json(target/'result.json',result)
    (target/'TECHNICAL-BENCHMARK.md').write_text(render(result)+'\n',encoding='utf-8', newline='\n')
    return result
