"""Bounded local acceptance suite: corpus, independent oracles, HTTP/SQLite and boundaries."""
import argparse
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from iaf.model import read_json,digest,FrameworkError,canonical
from iaf.pilot import Pilot,prepare,demo_input
from iaf.engine import fingerprint
from iaf.store import atomic_json
from evaluation.lab.behavior_oracle import explore
from evaluation.lab.http_fixture import destination,execute,call,encode,fingerprint as payload_hash,run_scenario
from evaluation.lab.contracts import differential
from tools.evaluate_cases import evaluate
from tools.validate_calm import validate_architecture
from evaluation.lab.mutations import run as mutation_checks
from evaluation.lab.governance import check as governance_checks

SCENARIOS=[('nominal',[], 'COMPLETED',1,1,False,False),
 ('temporary-no-effect',['503-no-effect'],'COMPLETED',2,1,False,False),
 ('exhausted-no-effect',['503-no-effect']*3,'HOLD',3,0,False,False),
 ('lost-response-after-write',['lost-after-commit'],'COMPLETED',1,1,False,False),
 ('500-with-effect',['500-unknown-effect'],'COMPLETED',1,1,False,False),
 ('unknown-effect-no-retry',['lost-after-commit'],'HOLD',1,1,True,False),
 ('permanent-400',['400'],'REJECTED_DESTINATION',1,0,False,False),
 ('invalid-input',[],'REJECTED_INPUT',0,0,False,True)]


def check(condition,message):
    if not condition:raise AssertionError(message)


def concurrent_probe(case,directory,adapter):
    directory.mkdir(parents=True)
    payload=case['input']['samples'][0]['expected_output'] if case['input']['values']['transformation_required'] else case['input']['samples'][0]['payload']
    identity='synthetic-same-business-identity'
    body={'key':identity,'payload':payload} if adapter=='v1' else {'identity':identity,'data':payload}
    with destination(directory) as (fixture,port):
        with ThreadPoolExecutor(max_workers=8) as pool:
            responses=list(pool.map(lambda _:call(port,'POST','/'+adapter+'/effect',body,adapter),range(20)))
        check(all(status==200 for status,_ in responses),'Concurrent duplicate rejected unexpectedly')
        check(sum(r['created'] for _,r in responses)==1,'Exactly one concurrent request must create an effect')
        check(len(fixture.rows())==1,'Concurrent duplicates created several effects')
        conflict={'key':identity,'payload':{'different_content':True}} if adapter=='v1' else {'identity':identity,'data':{'different_content':True}}
        status,_=call(port,'POST','/'+adapter+'/effect',conflict,adapter)
        check(status==409 and len(fixture.rows())==1,'Conflict did not preserve one original effect')
        return {'status':'PASS','concurrent_requests':20,'created_effects':1,'conflict_status':409,
                'effect_sha256':fixture.rows()[0]['fingerprint'],'posts':fixture.posts,'log':fixture.log}


def duplicate_probe(case,directory,adapter):
    directory.mkdir(parents=True)
    with destination(directory) as (fixture,port):
        payload=case['input']['samples'][0]['payload']
        first=execute(case,payload,port,directory,adapter);second=execute(case,payload,port,directory,adapter)
        check(first['state']==second['state']=='COMPLETED','Duplicate did not complete')
        check(fixture.posts==2 and len(fixture.rows())==1,'Duplicate produced more than one effect')
        return {'name':'business-replay','status':'PASS','first':first,'second':second,'posts':fixture.posts,
                'effects':fixture.rows(),'destination_log':fixture.log}


def qualify(output):
    output=Path(output).resolve()
    if output.exists():raise ValueError('Use a new output directory')
    output.mkdir(parents=True)
    design=evaluate(output/'designs')
    corpus=[read_json(p) for p in sorted((ROOT/'evaluation/cases').glob('*.json'))]
    http_rows=[];contract_rows=[];calm_rows=[]
    for case in corpus:
        directory=output/'http'/case['id'];directory.mkdir(parents=True)
        contracts=differential(case);atomic_json(directory/'contract-differential.json',contracts)
        contract_rows.append({'case':case['id'],'status':'PASS','checks':len(contracts)})
        variants={}
        for adapter in ('v1','v2'):
            rows=[]
            runtime=deepcopy(case)
            limit=runtime['input']['behavior_values']['max_attempts']
            for name,plan,state,posts,effects,opaque,invalid in SCENARIOS:
                if name=='exhausted-no-effect':
                    plan=['503-no-effect']*limit;posts=limit
                rows.append(run_scenario(runtime,directory/adapter/name,adapter,name,plan,state,posts,effects,opaque,invalid))
            rows.append(duplicate_probe(runtime,directory/adapter/'business-replay',adapter))
            atomic_json(directory/(adapter+'-results.json'),rows)
            variants[adapter]=rows
        for left,right in zip(variants['v1'],variants['v2']):
            check(left['actual']['state']==right['actual']['state'] if 'actual' in left else left['second']['state']==right['second']['state'],'Adapter outcomes differ')
            check([r['payload'] for r in left['effects']]==[r['payload'] for r in right['effects']],'Adapter effects differ')
        http_rows.append({'case':case['id'],'status':'PASS','adapter_scenarios':sum(map(len,variants.values())),
                          'effect_equivalence':'PASS','scope':'two synthetic HTTP wire protocols, not two iPaaS'})
        architecture=read_json(output/'designs'/case['id']/'architecture.calm.json')
        errors=validate_architecture(architecture);check(not errors,str(errors))
        calm_rows.append({'case':case['id'],'status':'PASS','schema':'CALM 1.2'})
        if 'normalized_observations' in case:
            errors=validate_architecture(read_json(output/'designs'/case['id']/'migration.calm.json'))
            check(not errors,str(errors));calm_rows.append({'case':case['id']+'-migration','status':'PASS','schema':'CALM 1.2'})
    revisions=[]
    from tools.evaluate_cases import review_request
    app=Pilot(output/'designs/projects',demonstration=True)
    from iaf.store import Store
    from iaf.service import replay
    for row in design['cases']:
        record=app.get(row['project_id'])
        request=review_request(record);request['rationale']='SYNTHETIC REVISION TEST ONLY, no real approval'
        record=app.decide(record['id'],request)
        check(record['decisions'][0]['content']['assurance']=='demonstration','Wrong decision assurance')
        changed=deepcopy(record['input']);changed['quality']['rollout_plan']+=' Synthetic revision qualification.'
        revised=app.update(record['id'],changed,1)
        check(not revised['decisions'] and revised['run']!=record['run'],'A revision inherited a decision')
        import zipfile,io
        with zipfile.ZipFile(io.BytesIO(app.export(record['id']))) as archive:
            from iaf.model import loads
            bundle=loads(archive.read('dossier-bundle.json').decode())
        restored=Store.initialize(output/'replays'/row['case'],demonstration=True);restored.import_bundle(bundle)
        for ref in restored.all_refs('Run'):check(replay(restored,ref)['identical'],'Replay differed')
        revisions.append({'case':row['case'],'status':'PASS','new_review':True,'inherited_decisions':0,'runs_replayed':len(restored.all_refs('Run')),'decision_assurance':'demonstration'})
    atomic_json(output/'revision-results.json',revisions)
    governance=governance_checks(output/'governance-projects')
    atomic_json(output/'governance-results.json',governance)
    model=[]
    for pattern in ('request-response','durable-async'):
        data=demo_input();data['values']['preferred_pattern']=pattern
        data['behavior_values']['receipt_boundary']='after_business_success' if pattern=='request-response' else 'after_durable_persist'
        behavior=prepare(data,'bounded-oracle')[4]
        for limit in range(1,6):
            spec=deepcopy(behavior);spec['declarations'].update(timeout_ms=100,max_attempts=limit,retry_delay_ms=20)
            spec['end_to_end_deadline_ms']=10000
            model.append(explore(spec))
    atomic_json(output/'exhaustive-behavior.json',model)
    boundary=[];app=Pilot(output/'unsupported-projects',demonstration=True)
    for pattern in ('fan-out','fan-in','saga','conditional-routing','batch-scheduler','stream-window','distributed-transaction','human-task'):
        data=demo_input();data['values']['preferred_pattern']=pattern
        try:app.create(data)
        except FrameworkError as exc:
            check(exc.code=='CONTRACT_INVALID','Unexpected boundary error')
            boundary.append({'requested_pattern':pattern,'outcome':'REJECTED_AS_UNSUPPORTED','error':exc.code})
        else:raise AssertionError('Unsupported pattern accepted: '+pattern)
    concurrency=[]
    for adapter in ('v1','v2'):
        concurrency.append({'adapter':adapter,**concurrent_probe(corpus[0],output/'concurrency'/adapter,adapter)})
    atomic_json(output/'contract-results.json',contract_rows);atomic_json(output/'http-results.json',http_rows)
    atomic_json(output/'calm-results.json',calm_rows);atomic_json(output/'unsupported-results.json',boundary)
    atomic_json(output/'concurrency-results.json',concurrency)
    mutations=mutation_checks(corpus,output/'mutation-checks')
    atomic_json(output/'mutation-results.json',mutations)
    summary={'schema':'iaf-bounded-qualification/0.1','engine':fingerprint(),'status':'PASS',
       'business_cases':len(corpus),'revision_cases':len(revisions),'governance_scenarios':len(governance),'patterns':2,'wire_adapters':2,
       'http_scenarios':sum(r['adapter_scenarios'] for r in http_rows),
       'differential_contract_checks':sum(r['checks'] for r in contract_rows),
       'behavior_configurations':len(model),'exhaustive_legal_prefixes':sum(r['legal_prefixes'] for r in model),
       'illegal_event_extensions_rejected':sum(r['illegal_extensions_rejected'] for r in model),
       'calm_views_validated':len(calm_rows),'unsupported_patterns_rejected':len(boundary),
       'explicit_fault_seeds_detected':len(mutations),
       'concurrent_requests':sum(r['concurrent_requests'] for r in concurrency),
       'design_fault_probes':sum(r['fault_probes_passed'] for r in design['cases']),
       'platform_scope':'REAL_LOOPBACK_HTTP_AND_SQLITE_SYNTHETIC_FIXTURES',
       'native_ipaas_execution':'NOT_RUN','business_owner_acceptance':'PENDING_USER_VALIDATION',
       'exhaustive_scope':'13 event symbols; both supported patterns; all legal prefixes and illegal next events; attempt budgets 1..5',
       'out_of_scope':['arbitrary integration topologies','native platform semantics','business judgment','production SLA','market superiority']}
    criteria=read_json(ROOT/'qualification/coverage-matrix.json')['criteria']
    matrix=[]
    for criterion in criteria:
        value=summary[criterion['summary_key']]
        check(value>=criterion['minimum_expected'],criterion['id']+' incomplete')
        matrix.append({**criterion,'observed':value,'status':'PASS'})
    import hashlib
    suite_files=[*sorted((ROOT/'evaluation').rglob('*.py')),*sorted((ROOT/'evaluation/cases').glob('*.json')),ROOT/'tools/qualify.py',ROOT/'tools/evaluate_cases.py',ROOT/'tools/validate_calm.py',ROOT/'qualification/scope.json',ROOT/'qualification/coverage-matrix.json']
    summary['suite_files_sha256']={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in suite_files}
    summary['scope_sha256']=digest(read_json(ROOT/'qualification/scope.json'))
    summary['acceptance_criteria_passed']=len(matrix)
    summary['acceptance_criteria_total']=len(criteria)
    atomic_json(output/'requirements-evidence.json',matrix)
    atomic_json(output/'qualification-summary.json',summary)
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True)
    print(json.dumps(qualify(parser.parse_args().output),ensure_ascii=False,indent=2))
