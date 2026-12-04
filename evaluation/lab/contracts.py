"""Differential contract checks against an independent JSON Schema implementation."""
from copy import deepcopy


def cases(payload,schema,path=()):
    yield {'label':'declared-example','path':list(path),'payload':deepcopy(payload)}
    if schema['type']=='object':
        for key in schema.get('required',[]):
            changed=deepcopy(payload);changed.pop(key,None)
            yield {'label':'missing-required-'+key,'path':list(path),'payload':changed}
        if schema.get('additionalProperties') is False:
            changed=deepcopy(payload);changed['__unexpected_field__']=1
            yield {'label':'unexpected-property','path':list(path),'payload':changed}
        for key,value in payload.items():
            child=schema.get('properties',{}).get(key)
            if child:
                for row in cases(value,child,(*path,key)):
                    changed=deepcopy(payload);changed[key]=row['payload']
                    yield {**row,'payload':changed}
    elif schema['type']=='array':
        for key,delta in (('minItems',-1),('maxItems',1)):
            if key in schema and schema[key]+delta>=0:
                n=schema[key]+delta
                if n>200:continue
                item=payload[0] if payload else 'fixture-item'
                yield {'label':key+'-outside','path':list(path),'payload':[deepcopy(item) for _ in range(n)]}
        if payload:
            for row in cases(payload[0],schema['items'],(*path,0)):
                changed=deepcopy(payload);changed[0]=row['payload'];yield {**row,'payload':changed}
    elif schema['type'] in ('integer','number'):
        for key,delta in (('minimum',-1),('maximum',1)):
            if key in schema:
                yield {'label':key+'-outside','path':list(path),'payload':schema[key]+delta}
                yield {'label':key+'-boundary','path':list(path),'payload':schema[key]}
    elif schema['type']=='string':
        for key,delta in (('minLength',-1),('maxLength',1)):
            if key in schema and 0<=schema[key]+delta<=1000:
                yield {'label':key+'-outside','path':list(path),'payload':'X'*(schema[key]+delta)}
        if 'format' in schema:
            for value in ('not-a-date','2023-02-29','2026-13-01T25:00:00Z'):
                yield {'label':'invalid-format','path':list(path),'payload':value}
        if 'pattern' in schema:yield {'label':'pattern-invalid','path':list(path),'payload':'bad reference !'}
    alternatives={'object':[None,[],1], 'array':[None,{},'not-list'], 'string':[None,False,5],
                  'integer':[False,'1',1.25], 'number':[True,'1',None], 'boolean':[0,'false',None], 'null':[0,'',False]}
    for value in alternatives[schema['type']]:
        yield {'label':'wrong-type','path':list(path),'payload':deepcopy(value)}
    if 'enum' in schema:
        yield {'label':'outside-enum','path':list(path),'payload':'__outside_enum__'}
    if 'const' in schema:
        yield {'label':'constant-mismatch','path':list(path),'payload':'__wrong_constant__'}


def differential(case):
    from jsonschema import Draft202012Validator,FormatChecker
    from iaf.payloads import validate_payload
    if 'date-time' not in FormatChecker.checkers:
        raise RuntimeError('Install the qualification extra: date-time reference checker required')
    schema=case['input']['values']['contract']['document']
    reference=Draft202012Validator(schema,format_checker=FormatChecker())
    rows=[]
    for row in cases(case['input']['samples'][0]['payload'],schema):
        expected=reference.is_valid(row['payload']);actual=not validate_payload(row['payload'],schema)
        # Scope deliberately uses ordinary numeric JSON values and RFC3339 uppercase T/Z.
        if expected != actual:
            raise AssertionError({'case':case['id'],'label':row['label'],'expected':expected,'actual':actual,'payload':row['payload']})
        rows.append({**row,'expected_valid':expected,'observed_valid':actual,'status':'PASS'})
    return rows
