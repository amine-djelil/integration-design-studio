"""Ten explicit fault seeds; this is NOT an exhaustive mutation score."""
from copy import deepcopy
from unittest.mock import patch


def run(corpus,directory):
    from iaf.behavior import simulate
    from iaf.pilot import prepare
    from .behavior_oracle import explore
    from .contracts import differential
    from .http_fixture import Destination,run_scenario,execute
    sync=corpus[0];async_case=corpus[1]
    behavior=prepare(sync['input'],'mutation-oracle')[4]
    behavior=deepcopy(behavior);behavior['declarations'].update(max_attempts=1,timeout_ms=100,retry_delay_ms=20)
    behavior['end_to_end_deadline_ms']=10000
    rows=[]
    def killed(name,context,check):
        try:
            with context:check()
        except AssertionError as exc:
            rows.append({'mutation':name,'outcome':'DETECTED','reason':str(exc)[:300]})
        else:raise AssertionError('Fault seed survived: '+name)
    for key,change in [('receipt_acknowledged',lambda x:True),('business_success',lambda x:True),
                       ('attempts',lambda x:x+1),('declared_retry_wait_ms',lambda x:x+1)]:
        def bad(*args,_key=key,_change=change,**kwargs):
            actual=simulate(*args,**kwargs);actual[_key]=_change(actual[_key]);return actual
        killed('alter-'+key,patch('iaf.behavior.simulate',side_effect=bad),lambda:explore(behavior))
    killed('accept-all-payloads',patch('iaf.payloads.validate_payload',return_value=[]),lambda:differential(sync))
    killed('reject-all-payloads',patch('iaf.payloads.validate_payload',return_value=['wrong']),lambda:differential(sync))
    def nominal(case,label):
        return lambda:run_scenario(case,directory/label,'v1',label,[],'COMPLETED',1,1)
    killed('empty-mapping',patch('iaf.payloads.apply_mapping',return_value={}),nominal(sync,'empty-mapping'))
    original_effect=Destination.effect
    def corrupt_effect(self,identity,payload):return original_effect(self,identity,{'corrupted':True})
    killed('wrong-destination-content',patch.object(Destination,'effect',corrupt_effect),nominal(sync,'wrong-content'))
    def premature_ack(*args,**kwargs):
        result=execute(*args,**kwargs)
        result['timeline']=['receipt:acknowledged']+[x for x in result['timeline'] if x!='receipt:acknowledged']
        return result
    killed('ack-before-persistence',patch('evaluation.lab.http_fixture.execute',side_effect=premature_ack),nominal(async_case,'premature-ack'))
    killed('success-without-send',patch('evaluation.lab.http_fixture.execute',return_value={'state':'COMPLETED','timeline':[]}),nominal(sync,'no-send'))
    return rows
