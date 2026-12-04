"""Maintainer-authored, synthetic v1.17 counterexamples. NOT expert ground truth.

Run only when deliberately revising the synthetic fixture. Generated files must be
reviewed, pinned by SHA and committed; CI never rewrites the benchmark labels.
"""
import hashlib
from copy import deepcopy
from pathlib import Path

from iaf.architecture_benchmark import _safe_child
from iaf.decision_evaluation import evaluate
from iaf.model import digest, read_json
from iaf.store import atomic_json

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'examples/architecture_benchmark'
DEST=ROOT/'examples/technical_warrants'
BASELINE=read_json(BASE/'manifest.json')

# Synthetic project-level conditions; not derived from, nor binding on, a real organization.
CASES = {
    'sap-synchronous-order': ('ack', 'req-ack', 'ack_deadline', 'ms', 'at_most', 2000, 5000, 1200),
    'event-fanout': ('distribution', 'req-distribution', 'subscriber_count', 'count', 'at_most', 2, 3, 2),
    'esb-to-ipaas': ('business-owner', 'req-business-owner', 'business_validation_owner', 'label', 'equals', 'backend', 'integration_layer', 'backend'),
    'transco-governance': ('master', 'req-master', 'source_of_truth', 'label', 'equals', 'registry', 'local_copy', 'registry'),
    'agentic-erp-write': ('permission', 'req-permission', 'agent_permission', 'label', 'equals', 'read_only', 'write_erp', 'read_only'),
    'edi-cross-boundary': ('ack', 'req-ack', 'ack_semantics', 'label', 'equals', 'business_confirmation', 'transport_receipt', 'business_confirmation'),
}


def filehash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def generate():
    base_index={case['id']:case for case in BASELINE['cases']}
    entries=[]
    for case_id, (criterion, requirement, attribute, unit, op, expected, bad, good) in CASES.items():
        folder=BASE/_safe_child(BASE,base_index[case_id]['directory'],True).relative_to(BASE)
        request=deepcopy(read_json(folder/'decision.json'))
        found=False
        for alt in request['options']['alternatives']:
            if alt['id']=='risky':
                for rating in alt['assessments']:
                    if rating['criterion_id']==criterion:
                        rating['assessment']='favorable'
                        rating['rationale']='Synthetic deliberately inverted rating, to test typed requirement coherence.'
                        found=True
        assert found,case_id
        outcome=evaluate(request,folder/'source.pptx',read_json(folder/'assessment.json'))
        out=DEST/'cases'/case_id
        out.mkdir(parents=True,exist_ok=True)
        scope={'system':'synthetic-erp','flow':case_id,'environment':'synthetic'}
        checks=[]
        for opt,val in [('risky',bad),('guarded',good)]:
            checks.append({
                'id':f'{opt}-{attribute}', 'option_id':opt, 'criterion_id':criterion,
                'requirement_id':requirement,'attribute':attribute,'unit':unit,'operator':op,
                'expected':expected,'expected_scope':scope,
                'observed':{'state':'DECLARED','value':val,'scope':scope,'claim_ids':[],
                            'explanation':'Maintainer-authored synthetic fact, NOT proven by the source deck.'},
                'owner':'synthetic-architecture-reviewer',
                'rationale':'Explicitly compare the project requirement to each candidate, not an enterprise policy.',
            })
        warrants={
            'schema':'architecture-technical-warrants/0.1', 'id':f'{case_id}-warrants',
            'classification':'synthetic', 'decision_sha256':digest(request),
            'source_assessment_result_sha256':outcome['source']['assessment_result_sha256'],
            'assurance':'HUMAN_ENCODED_REQUIREMENTS_AND_DESIGN_FACTS', 'checks':checks,
        }
        atomic_json(out/'decision.json',request)
        atomic_json(out/'warrants.json',warrants)
        entries.append({
            'id':case_id, 'directory':f'cases/{case_id}',
            'decision_sha256':filehash(out/'decision.json'), 'warrants_sha256':filehash(out/'warrants.json'),
            'criterion_id':criterion, 'target_option':'risky', 'control_option':'guarded',
            'expected_signal':'FAVORABLE_WITH_DECLARED_TECHNICAL_TENSION',
        })
    manifest={
        'schema':'architecture-technical-warrant-corpus/0.1',
        'classification':'synthetic','provenance':'MAINTAINER_AUTHORED_NOT_INDEPENDENT',
        'baseline_manifest_sha256':digest(BASELINE),
        'independent_expert_reviews':'NOT_PROVIDED',
        'cases':entries,
    }
    atomic_json(DEST/'manifest.json',manifest)
    for f in sorted(DEST.rglob('*.json')):
        relative=f.relative_to(DEST)
        target=ROOT/'iaf/fixtures/technical_warrants'/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(f.read_bytes())
    print('Generated',len(entries),'synthetic cases')

if __name__=='__main__':generate()
