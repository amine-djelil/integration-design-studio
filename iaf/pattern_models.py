"""Bounded, pure EIP laboratory models. No network, LLM, platform or human action."""
from copy import deepcopy
from .model import STR,ID,obj,arr,validate,canonical,fail

RULE=obj({'path':STR,'equals':{},'destination':ID})
FRAGMENT=obj({'correlation_id':STR,'index':{'type':'integer','minimum':0},
              'total':{'type':'integer','minimum':1},'payload':{}})
MISSING=object()


def lookup(message,path):
    if not isinstance(path,str) or not path or any(not part for part in path.split('.')):
        fail('PATTERN_PATH','Use an explicit nonempty object field path')
    value=message
    for part in path.split('.'):
        if not isinstance(value,dict) or part not in value:return MISSING
        value=value[part]
    return value


def route(message,rules,default=None):
    validate(message,obj({},[],additional=True));validate(rules,arr(RULE,1))
    if len(rules)>100:fail('ROUTER_LIMIT','At most 100 routing rules')
    if default is not None:validate(default,ID)
    matches=[]
    for rule in rules:
        value=lookup(message,rule['path'])
        if value is not MISSING and canonical(value)==canonical(rule['equals']):matches.append(rule['destination'])
    if len(matches)>1:fail('ROUTER_AMBIGUOUS','More than one matching rule; no hidden precedence')
    if matches:return matches[0]
    if default is not None:return default
    fail('ROUTER_NO_MATCH','No matching route and no explicit default')


def enrich(message,key_path,records,target,owner):
    validate(message,obj({},[],additional=True));validate(owner,STR);validate(target,ID)
    if not owner.strip():fail('ENRICHER_OWNER','An explicit data owner is required')
    validate(records,arr(obj({'key':STR,'value':{}})))
    keys=[r['key'] for r in records]
    if len(keys)!=len(set(keys)):fail('ENRICHER_AMBIGUOUS','Reference keys must be unique')
    key=lookup(message,key_path)
    if key is MISSING or not isinstance(key,str) or not key:fail('ENRICHER_KEY','Missing or non-string reference key')
    if target in message:fail('ENRICHER_OVERWRITE','Implicit overwriting is refused')
    found=next((r for r in records if r['key']==key),None)
    if found is None:fail('ENRICHER_NOT_FOUND','No reference record; no invented value')
    result=deepcopy(message);result[target]=deepcopy(found['value']);return result


def split(message,items_path,correlation_path):
    validate(message,obj({},[],additional=True))
    items=lookup(message,items_path);correlation=lookup(message,correlation_path)
    if not isinstance(items,list) or not 1<=len(items)<=1000:fail('SPLITTER_ITEMS','A nonempty list of at most 1000 elements is required')
    if not isinstance(correlation,str) or not correlation.strip():fail('SPLITTER_CORRELATION','A stable correlation identity is required')
    return [{'correlation_id':correlation,'index':i,'total':len(items),'payload':deepcopy(value)} for i,value in enumerate(items)]


class Aggregator:
    """One correlation group; wait-for-all, immutable completion, logical deadline."""
    def __init__(self,correlation_id,total,deadline_tick):
        validate(correlation_id,STR)
        if not correlation_id.strip() or type(total) is not int or not 1<=total<=1000 or type(deadline_tick) is not int or deadline_tick<1:
            fail('AGGREGATOR_CONFIG','Explicit group, count 1..1000 and positive logical deadline required')
        self.correlation=correlation_id;self.total=total;self.deadline=deadline_tick
        self.items={};self.state='OPEN';self.last_tick=0

    def tick(self,now):
        if type(now) is not int or now<self.last_tick:fail('AGGREGATOR_TIME','Logical time must be nonnegative and monotonic')
        self.last_tick=now
        if self.state=='OPEN' and now>=self.deadline:self.state='TIMED_OUT'
        return self.status()

    def accept(self,fragment,now):
        validate(fragment,FRAGMENT)
        if fragment['correlation_id']!=self.correlation:fail('AGGREGATOR_CORRELATION','Fragment belongs to another group')
        if fragment['total']!=self.total or not 0<=fragment['index']<self.total:fail('AGGREGATOR_SEQUENCE','Fragment count or index differs from the group')
        self.tick(now);i=fragment['index'];value=fragment['payload']
        if i in self.items and canonical(self.items[i])==canonical(value):return self.status()
        if self.state!='OPEN':fail('AGGREGATOR_TERMINAL','No new or conflicting fragment after termination')
        if i in self.items:
            self.state='CONFLICT';return self.status()
        self.items[i]=deepcopy(value)
        if len(self.items)==self.total:self.state='COMPLETE'
        return self.status()

    def status(self):
        return {'state':self.state,'received':len(self.items),'missing':[i for i in range(self.total) if i not in self.items],
                'result':deepcopy([self.items[i] for i in range(self.total)]) if self.state=='COMPLETE' else None,
                'assurance':'bounded-pure-model-not-platform-execution'}
