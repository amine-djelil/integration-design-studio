"""Sourced pattern metadata and explicit snapshot export; never automatic policy approval."""
import datetime
from pathlib import Path
from urllib.parse import urlsplit
from .model import STR,ID,BOOL,obj,arr,validate,fail,digest,read_json
from .store import atomic_json

NULLSTR={'anyOf':[STR,{'type':'null'}]}
SOURCE=obj({'id':ID,'authors':arr(STR,1),'title':STR,'url':STR,'locator':STR,'source_version':STR,
    'checked_on':STR,'access_status':{'enum':['accessed','unavailable']},'relationship':{'enum':['conceptual-reference','adaptation','iaf-proposal']},
    'interpretation':STR,'limitations':arr(STR,1),
    'reuse':obj({'mode':{'const':'citation-and-own-paraphrase'},'source_license':STR,'copied_assets':{'const':False}})})
RULE=obj({'id':ID,'kind':{'const':'iaf-adaptation'},'statement':STR,'source_ids':arr(ID,1),
    'scope':{'const':'generic'},'authority':{'const':'project-owner-review-required'},
    'mandatory_by_default':{'const':False},'justification':STR})
# ADR-035: the Studio proposes and evaluates four catalogue patterns beyond its two delivery
# patterns. Only such a pattern is ``studio_selectable``; it then carries a ``studio`` block (need
# signals and the reference controls, called facts, that its review checks). Every other pattern
# keeps ``studio_selectable: false`` and no ``studio`` block.
STUDIO_OPTIONS=['pubsub-fanout','file-transfer','saga-compensation','api-led-layers']
NEED_ANSWERS=['response_required','transformation_required','fan_out','batch_files','multi_step',
    'compensation_possible','system_composition']
STUDIO=obj({'option_id':{'enum':STUDIO_OPTIONS},
    'base_delivery':{'enum':['request-response','durable-async','depends-on-response']},'starter':ID,
    'signals':arr(obj({'answer':{'enum':NEED_ANSWERS},'equals':BOOL,'effect':{'enum':['supports','contradicts']},'reason':STR}),1),
    'facts':arr(obj({'id':{'type':'string','pattern':r'^[a-z][a-z0-9_]{0,47}$'},'title':STR,'question':STR,
        'reference_control':NULLSTR,'source_ids':arr(ID,1)}),1)})
PATTERN=obj({'schema':{'const':'pattern-definition/0.1'},'id':ID,'version':STR,'title':STR,
    'family':{'enum':['integration','microservices','agentic-workflow','agent']},'purpose':STR,
    'preconditions':arr(STR,1),'limits':arr(STR,1),'sources':arr(SOURCE,1),
    'review':obj({'state':{'enum':['proposed','reviewed']},'owner_role':STR,'reviewed_by':NULLSTR,'approval_reference':NULLSTR}),
    'rules':arr(RULE,1),'implementation':obj({'level':{'enum':['reference-only','bounded-model']},
        'component':NULLSTR,'studio_selectable':BOOL,'native_targets':{'const':[]},
        'qualification':{'const':'external-evidence-required'},'evidence_contract':NULLSTR}),
    'studio':STUDIO},
    ['schema','id','version','title','family','purpose','preconditions','limits','sources','review','rules','implementation'])
LIBRARY=obj({'schema':{'const':'pattern-library/0.1'},'id':ID,'version':STR,'patterns':arr(PATTERN,1)})
COMPONENTS={'eip.content-based-router':'router','eip.content-enricher':'enricher','eip.splitter':'splitter','eip.aggregator':'aggregator'}


def check(library):
    validate(library,LIBRARY)
    ids=set();options=set();seen_facts=set()
    for p in library['patterns']:
        if p['id'] in ids:fail('PATTERN_CONFLICT','Duplicate pattern identity')
        ids.add(p['id']);refs=set()
        for s in p['sources']:
            if s['id'] in refs:fail('PATTERN_SOURCE','Duplicate source identity')
            refs.add(s['id']);url=urlsplit(s['url'])
            if url.scheme!='https' or not url.hostname or url.username or url.password:
                fail('PATTERN_SOURCE','Use a precise HTTPS source URL without credentials')
            try:day=datetime.date.fromisoformat(s['checked_on'])
            except ValueError:fail('PATTERN_DATE','Source check date must be YYYY-MM-DD')
            if day.isoformat()!=s['checked_on'] or day>datetime.date.today():
                fail('PATTERN_DATE','Source check date is malformed or in the future')
            if s['access_status']!='accessed':fail('PATTERN_SOURCE','Unavailable sources cannot qualify this catalogue')
        rule_ids=set()
        for r in p['rules']:
            if r['id'] in rule_ids or not set(r['source_ids'])<=refs:
                fail('PATTERN_RULE_SOURCE','Missing source reference or duplicate local rule')
            rule_ids.add(r['id'])
        review=p['review']
        if review['state']=='reviewed' and not all(review[k] for k in ('reviewed_by','approval_reference')):
            fail('PATTERN_REVIEW','Reviewed status requires an identified review and reference')
        impl=p['implementation']
        if impl['studio_selectable']!=('studio' in p):
            fail('PATTERN_STUDIO','Only a Studio-selectable pattern carries a studio block, and it must')
        if impl['studio_selectable']:
            studio=p['studio']
            if impl['level']!='reference-only':
                fail('PATTERN_STUDIO','A Studio pattern is evaluated declaratively, never executed')
            if studio['option_id'] in options:fail('PATTERN_STUDIO','Duplicate Studio option')
            options.add(studio['option_id'])
            facts=[f['id'] for f in studio['facts']]
            if len(set(facts))!=len(facts) or set(facts)&seen_facts:
                fail('PATTERN_STUDIO','Studio facts must be unique across the catalogue')
            seen_facts.update(facts)
            if any(not set(f['source_ids'])<=refs for f in studio['facts']):
                fail('PATTERN_RULE_SOURCE','A Studio fact cites a source absent from its pattern')
            if len({(s['answer'],s['equals']) for s in studio['signals']})!=len(studio['signals']):
                fail('PATTERN_STUDIO','Duplicate Studio need signal')
        if impl['level']=='bounded-model':
            if COMPONENTS.get(p['id'])!=impl['component'] or impl['evidence_contract']!='pattern-lab-report/0.1':
                fail('PATTERN_IMPLEMENTATION','Unknown bounded model or unsupported qualification claim')
        elif impl['component'] is not None or impl['evidence_contract'] is not None:
            fail('PATTERN_IMPLEMENTATION','A reference-only pattern cannot claim an executable component')
    return library


def load(path=None):
    return check(read_json(path or Path(__file__).parent/'pattern_catalog/patterns.json'))


def get(identifier,library=None):
    library=check(library) if library is not None else load()
    for p in library['patterns']:
        if p['id']==identifier:return p
    fail('PATTERN_NOT_FOUND','Unknown referenced pattern')


def export(output,library=None,classification="internal"):
    """Publish source snapshots and separate opt-in draft governance policies."""
    library=check(library) if library is not None else load()
    if classification not in ('public','internal','restricted'):fail('PATTERN_CLASSIFICATION','Explicit supported classification required')
    output=Path(output)
    if output.exists():fail('OUTPUT_EXISTS','Use a new pattern export directory')
    output.mkdir(parents=True)
    atomic_json(output/'patterns.json',library)
    sources=[];policies=[]
    for p in library['patterns']:
        filename=p['id']+'.json';atomic_json(output/filename,p)
        sources.append({'id':p['id'],'version':p['version'],'path':filename,
            'origin':'urn:iaf:pattern:'+p['id'],'classification':classification})
        for rule in p['rules']:
            policies.append({'id':rule['id'],'version':p['version'],'scope':'generic','organization':None,
                'status':'draft','kind':'recommendation','title':rule['statement'],'owner_role':p['review']['owner_role'],
                'layers':['architecture','pattern-governance'],
                'applicability':{'mode':'risk_based','unknown':'requires_review'},
                'sources':[{'url':s['url'],'version':s['source_version'],'locator':s['locator'],
                    'relationship':'iaf-adaptation','interpretation':rule['justification'],
                    'verified_on':s['checked_on']} for s in p['sources'] if s['id'] in rule['source_ids']],
                'verification':{'mode':'human_review','expected_evidence':'Qualify the applicability, the mechanism and the tests for the need.'},
                'review':{'validated_by':None,'approval_pr':None},'conflicts_with':[],
                'waiver':{'requires_authority':True,'requires_expiry':True}})
    atomic_json(output/'catalog.json',{'schema':'catalog/1.0','owner':'IAF project pattern notes','sources':sources,'rulesets':[]})
    atomic_json(output/'draft-policies.json',policies)
    atomic_json(output/'draft-policy-catalog.json',{'schema':'governed-catalog/0.1','id':'iaf-pattern-adaptations',
        'version':library['version'],'owner':'IAF project pattern notes','files':['draft-policies.json']})
    return {'output':str(output),'patterns':len(library['patterns']),'library_sha256':digest(library),
        'policies':'DRAFT_OPT_IN_NOT_LOADED_BY_DEFAULT','source_verification':'declared-consultation-not-authenticated-publication'}
