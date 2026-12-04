"""Local declared policy lifecycle/scoping checks; no enterprise identity claim."""
from copy import deepcopy
from pathlib import Path
from iaf.pilot import Pilot,demo_input
from iaf.model import read_json,FrameworkError


def check(output):
    app=Pilot(output,demonstration=True)
    root=Path(__file__).resolve().parents[2]
    original=read_json(root/'iaf/fixtures/governance/generic-rules.json')[0]
    approved=deepcopy(original);approved.update(status='approved',valid_from='2020-01-01',expires_on='2099-01-01')
    approved['review']={'validated_by':'SYNTHETIC DECLARED ROLE','approval_pr':'synthetic://not-authenticated/1'}
    for s in approved['sources']:s['verified_on']='2020-01-01'
    scenarios=[]
    scenarios.append(('draft-policy',[original],None,False,None))
    scenarios.append(('approved-local-declaration',[approved],None,True,None))
    expired=deepcopy(approved);expired['expires_on']='2020-12-31'
    scenarios.append(('expired-policy',[expired],None,False,'POLICY_EXPIRED'))
    organization=deepcopy(approved);organization.update(scope='organization',organization='org-b')
    profile={'schema':'design-profile/0.2','id':'lab-profile','version':'1','target':'LAB','organization':'org-a',
             'assurance':'unverified-declaration','capabilities':[],'bindings':[],'organization_rules':[]}
    scenarios.append(('other-organization',[organization],profile,True,None))
    scenarios.append(('organization-unknown',[organization],None,False,None))
    left=deepcopy(approved);right=deepcopy(approved);left['id']='SYNTH-A';right['id']='SYNTH-B'
    left['conflicts_with']=['SYNTH-B'];right['conflicts_with']=['SYNTH-A']
    scenarios.append(('declared-conflict',[left,right],None,False,None))
    rows=[]
    for name,rules,profile,ready,expected_error in scenarios:
        data=demo_input();data['profile']=profile
        data['policies']=[{'id':'synthetic-policy','version':'1','owner':'SYNTHETIC','rules':rules}]
        try:record=app.create(data)
        except FrameworkError as exc:
            if exc.code!=expected_error:raise
            rows.append({'scenario':name,'status':'PASS','expected_error':expected_error})
        else:
            if expected_error or record['ready_for_review']!=ready:raise AssertionError((name,record['mode']))
            rows.append({'scenario':name,'status':'PASS','mode':record['mode'],'ready_for_human_review':ready})
    return rows
