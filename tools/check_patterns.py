"""Execute bounded EIP models, provenance gates and one four-pattern composition."""
import argparse
import hashlib
from copy import deepcopy
import itertools
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from iaf.model import FrameworkError,canonical,digest,read_json
from iaf.patterns import load,check,export,COMPONENTS
from iaf.pattern_models import route,enrich,split,Aggregator
from iaf.store import atomic_json,Store
from iaf.catalog import import_catalogs
from iaf.policy import prepare as prepare_policies


def require(value,message):
    if not value:raise AssertionError(message)


def expected_error(code,operation):
    try:operation()
    except FrameworkError as exc:require(exc.code==code,(exc.code,code))
    else:raise AssertionError('Expected rejection '+code)


def run(output):
    output=Path(output)
    if output.exists():raise ValueError('Use a new pattern laboratory directory')
    output.mkdir(parents=True)
    library=load();export(output/'knowledge',library)
    store=Store.initialize(output/'workspace',demonstration=True)
    with store.transaction():sources,rules=import_catalogs(store,[output/'knowledge/catalog.json'])
    require(len(sources)==len(library['patterns']) and not rules,'Knowledge must not activate rules')
    policies,_=prepare_policies(output/'knowledge/draft-policy-catalog.json')
    policy_snapshot=__import__('json').loads(policies[0][1]['text'])
    require(all(r['status']=='draft' for r in policy_snapshot['rules']),'Rules must remain opt-in drafts')
    rows=[]
    def passed(name,pattern,operation):
        operation();rows.append({'case':name,'pattern':pattern,'status':'PASS',
            'pattern_version':'1.0.0','source_ids':['source-'+pattern] if pattern else [],
            'scope':'pure-local-bounded-model'})
    routing=[{'path':'region','equals':'EU','destination':'eu'},{'path':'region','equals':'DZ','destination':'dz'}]
    passed('route-value','eip.content-based-router',lambda:require(route({'region':'EU'},routing)=='eu','Wrong route'))
    passed('route-default','eip.content-based-router',lambda:require(route({'region':'US'},routing,'manual')=='manual','Missing explicit default'))
    passed('route-no-match','eip.content-based-router',lambda:expected_error('ROUTER_NO_MATCH',lambda:route({},routing)))
    passed('route-overlap','eip.content-based-router',lambda:expected_error('ROUTER_AMBIGUOUS',lambda:route({'region':'EU'},routing+[routing[0]])))
    passed('route-bool-not-integer','eip.content-based-router',lambda:expected_error('ROUTER_NO_MATCH',lambda:route({'x':True},[{'path':'x','equals':1,'destination':'integer'}])))
    records=[{'key':'A','value':{'unit':'EA'}}]
    passed('enrich-nominal','eip.content-enricher',lambda:require(enrich({'sku':'A'},'sku',records,'reference','owner')=={'sku':'A','reference':{'unit':'EA'}},'Wrong enrichment'))
    passed('enrich-missing','eip.content-enricher',lambda:expected_error('ENRICHER_NOT_FOUND',lambda:enrich({'sku':'B'},'sku',records,'reference','owner')))
    passed('enrich-ambiguous','eip.content-enricher',lambda:expected_error('ENRICHER_AMBIGUOUS',lambda:enrich({'sku':'A'},'sku',records*2,'reference','owner')))
    passed('enrich-no-overwrite','eip.content-enricher',lambda:expected_error('ENRICHER_OVERWRITE',lambda:enrich({'sku':'A','reference':{}},'sku',records,'reference','owner')))
    passed('enrich-owner','eip.content-enricher',lambda:expected_error('CONTRACT_INVALID',lambda:enrich({'sku':'A'},'sku',records,'reference',' ')))
    message={'id':'G','items':[{'sku':'A'},{'sku':'B'},{'sku':'C'}]}
    fragments=split(message,'items','id')
    passed('split-identities','eip.splitter',lambda:require([(f['index'],f['total'],f['correlation_id']) for f in fragments]==[(0,3,'G'),(1,3,'G'),(2,3,'G')],'Wrong fragment metadata'))
    passed('split-empty','eip.splitter',lambda:expected_error('SPLITTER_ITEMS',lambda:split({'id':'G','items':[]},'items','id')))
    passed('split-missing-group','eip.splitter',lambda:expected_error('SPLITTER_CORRELATION',lambda:split({'items':[1]},'items','id')))
    for order in itertools.permutations(fragments):
        def aggregate(order=order):
            agg=Aggregator('G',3,10)
            for i,f in enumerate(order):agg.accept(f,i)
            require(agg.status()['state']=='COMPLETE' and agg.status()['result']==message['items'],'Aggregate differs under ordering')
        passed('aggregate-order-'+''.join(str(f['index']) for f in order),'eip.aggregator',aggregate)
    def duplicates():
        agg=Aggregator('G',3,10);agg.accept(fragments[0],0);agg.accept(fragments[0],1)
        require(agg.status()['received']==1 and agg.status()['result'] is None,'Duplicate caused false completion')
    passed('aggregate-duplicate','eip.aggregator',duplicates)
    def conflict():
        agg=Aggregator('G',3,10);agg.accept(fragments[0],0)
        changed=deepcopy(fragments[0]);changed['payload']={'different':True};agg.accept(changed,1)
        require(agg.status()['state']=='CONFLICT' and agg.status()['result'] is None,'Conflict was accepted')
    passed('aggregate-conflict','eip.aggregator',conflict)
    def timeout():
        agg=Aggregator('G',3,5);agg.accept(fragments[0],0);require(agg.tick(5)['state']=='TIMED_OUT','Missing timeout')
        expected_error('AGGREGATOR_TERMINAL',lambda:agg.accept(fragments[1],6))
    passed('aggregate-timeout-and-late','eip.aggregator',timeout)
    passed('aggregate-foreign-group','eip.aggregator',lambda:expected_error('AGGREGATOR_CORRELATION',lambda:Aggregator('OTHER',3,10).accept(fragments[0],0)))
    # One deterministic composition, with separately authored expected values.
    source={'id':'ORDER-1','items':[{'sku':'A','region':'EU'},{'sku':'B','region':'DZ'}]}
    reference=[{'key':'A','value':{'unit':'EA'}},{'key':'B','value':{'unit':'KG'}}]
    output_fragments=[]
    for fragment in split(source,'items','id'):
        body=enrich(fragment['payload'],'sku',reference,'reference','synthetic-data-owner')
        body['destination']=route(body,routing)
        output_fragments.append({**fragment,'payload':body})
    agg=Aggregator('ORDER-1',2,10)
    for i,f in enumerate(reversed(output_fragments)):agg.accept(f,i)
    expected=[{'sku':'A','region':'EU','reference':{'unit':'EA'},'destination':'eu'},
              {'sku':'B','region':'DZ','reference':{'unit':'KG'},'destination':'dz'}]
    require(agg.status()['result']==expected,'Four-pattern composition differs from explicit oracle')
    blueprint={'schema':'pattern-lab-composition/0.1','classification':'synthetic','input':source,
        'stages':[{'pattern':id,'version':'1.0.0','source_ids':['source-'+id]} for id in
                  ('eip.splitter','eip.content-enricher','eip.content-based-router','eip.aggregator')],
        'expected':expected,'actual':agg.status(),'native_execution':'NOT_RUN','studio_support':'NOT_IMPLEMENTED',
        'engine':'explicit-Python-laboratory-not-general-graph-runtime'}
    atomic_json(output/'composition.json',blueprint)
    # Provenance invalidity must be rejected, not turned into a qualified reference.
    invalid=[]
    for label,mutate in [
        ('missing-sources',lambda x:x['patterns'][0].update(sources=[])),
        ('missing-locator',lambda x:x['patterns'][0]['sources'][0].update(locator='')),
        ('unavailable-source',lambda x:x['patterns'][0]['sources'][0].update(access_status='unavailable')),
        ('foreign-rule-source',lambda x:x['patterns'][0]['rules'][0].update(source_ids=['missing'])),
        ('false-review',lambda x:x['patterns'][0]['review'].update(state='reviewed')),
        ('false-native-claim',lambda x:x['patterns'][0]['implementation'].update(native_targets=['Workato'])),
        ('reference-claims-code',lambda x:x['patterns'][0]['implementation'].update(component='router'))]:
        modified=deepcopy(library);mutate(modified)
        try:check(modified)
        except FrameworkError as exc:invalid.append({'case':label,'status':'REJECTED','error':exc.code})
        else:raise AssertionError('Invalid provenance accepted: '+label)
    report={'schema':'pattern-lab-report/0.1','library_sha256':digest(library),'model_source_sha256':hashlib.sha256((ROOT/'iaf/pattern_models.py').read_bytes()).hexdigest(),'status':'PASS',
        'referenced_patterns':len(library['patterns']),'bounded_components':len(COMPONENTS),
        'model_checks_passed':len(rows),'composition_checks_passed':1,'provenance_rejections':len(invalid),
        'knowledge_snapshots_imported':len(sources),'activated_rule_sets':len(rules),
        'draft_policies':len(policy_snapshot['rules']),'real_llm_calls':0,'native_platform_execution':'NOT_RUN',
        'human_review':'NOT_RECORDED','studio_pattern_selector':'TWO_DELIVERY_PATTERNS_AND_FOUR_CATALOGUE_PATTERNS',
        'checks':rows,'provenance_checks':invalid}
    atomic_json(output/'pattern-lab-report.json',report)
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True)
    import json
    r=run(p.parse_args().output);print(json.dumps({k:v for k,v in r.items() if k not in ('checks','provenance_checks')},indent=2))
