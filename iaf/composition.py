"""Bounded linear EIP design and witness runner; no platform execution."""
from copy import deepcopy
from .model import STR,ID,obj,arr,validate,fail,digest,canonical
from .patterns import load,get
from .pattern_models import route,enrich,split,Aggregator
from .payloads import schema_check,validate_payload

STEP=obj({'id':ID,'pattern':ID,'version':STR,'input_contract':{},'output_contract':{},'config':{}})
DESIGN=obj({'schema':{'const':'pattern-composition/0.1'},'id':ID,'version':STR,
            'classification':{'const':'synthetic'},'steps':arr(STEP,2)})
CONFIG={
 'eip.splitter':obj({'items_path':STR,'correlation_path':STR}),
 'eip.content-enricher':obj({'key_path':STR,'records':arr(obj({'key':STR,'value':{}})),'target':ID,'owner':STR}),
 'eip.content-based-router':obj({'rules':arr(obj({'path':STR,'equals':{},'destination':ID}),1),'default':{'anyOf':[STR,{'type':'null'}]},'target':ID}),
 'eip.aggregator':obj({'deadline_tick':{'type':'integer','minimum':1}})}


def check(design):
    validate(design,DESIGN)
    steps=design['steps']
    if len(steps)>20:fail('COMPOSITION_LIMIT','At most 20 linear stages')
    if steps[0]['pattern']!='eip.splitter' or steps[-1]['pattern']!='eip.aggregator':
        fail('COMPOSITION_TOPOLOGY','Exactly one splitter first and aggregator last required')
    seen=set();library=load();refs=[]
    for i,s in enumerate(steps):
        if s['id'] in seen:fail('COMPOSITION_ID','Duplicate stage id')
        seen.add(s['id']);p=get(s['pattern'],library)
        if p['version']!=s['version'] or p['implementation']['level']!='bounded-model':
            fail('COMPOSITION_PATTERN','Exact implemented pattern version required')
        if i not in (0,len(steps)-1) and s['pattern'] not in ('eip.content-enricher','eip.content-based-router'):
            fail('COMPOSITION_TOPOLOGY','Middle stages operate only on fragment payloads')
        validate(s['config'],CONFIG[s['pattern']])
        schema_check(s['input_contract']);schema_check(s['output_contract'])
        if i and canonical(steps[i-1]['output_contract'])!=canonical(s['input_contract']):
            fail('COMPOSITION_CONTRACT_LINK','Adjacent contracts must be identical; no inferred compatibility')
        expected_input='object' if i==0 else 'array'
        if s['input_contract']['type']!=expected_input or s['output_contract']['type']!='array':
            fail('COMPOSITION_SHAPE','Input is an object then fragment arrays; all outputs are arrays')
        refs.append({'stage':s['id'],'pattern':p['id'],'version':p['version'],'sources':deepcopy(p['sources']),
                     'adaptation':'IAF linear synthetic composition; not prescribed by the source'})
    return refs


def run(design,witness):
    refs=check(design);value=deepcopy(witness);trace=[]
    for s in design['steps']:
        errors=validate_payload(value,s['input_contract'])
        if errors:fail('COMPOSITION_INPUT',s['id']+': '+'; '.join(errors))
        before=digest(value);cfg=s['config'];kind=s['pattern']
        if kind=='eip.splitter':value=split(value,**cfg)
        elif kind=='eip.aggregator':
            if not value:fail('COMPOSITION_EMPTY','No fragments to aggregate')
            agg=Aggregator(value[0]['correlation_id'],value[0]['total'],cfg['deadline_tick'])
            for f in value:agg.accept(f,0)
            state=agg.status()
            if state['state']!='COMPLETE':fail('COMPOSITION_INCOMPLETE','Missing or conflicting fragments')
            value=state['result']
        else:
            result=[]
            for f in value:
                # Recheck envelope before processing any declared fragment payload.
                from .pattern_models import FRAGMENT
                validate(f,FRAGMENT);body=deepcopy(f['payload'])
                if kind=='eip.content-enricher':body=enrich(body,**cfg)
                else:
                    validate(body,obj({},[],additional=True))
                    if cfg['target'] in body:fail('COMPOSITION_OVERWRITE','Routing target already exists')
                    body[cfg['target']]=route(body,cfg['rules'],cfg['default'])
                result.append({**f,'payload':body})
            value=result
        errors=validate_payload(value,s['output_contract'])
        if errors:fail('COMPOSITION_OUTPUT',s['id']+': '+'; '.join(errors))
        trace.append({'stage':s['id'],'input_sha256':before,'output_sha256':digest(value)})
    from .engine import fingerprint
    return {'schema':'composition-witness-result/0.1','design_sha256':digest(design),
            'engine':fingerprint(),'catalog_sha256':digest(load()),'input_sha256':digest(witness),
            'result':value,'trace':trace,'references':refs,'assurance':'synthetic-bounded-linear-model',
            'native_execution':'NOT_RUN','human_approval':'NOT_RECORDED'}
