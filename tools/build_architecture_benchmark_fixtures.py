"""One-time developer fixture builder. All content is FICTIONAL and public.

Requires python-pptx only while regenerating example PowerPoints; IAF runtime
requires no PowerPoint authoring dependency. The independent-review columns are
intentionally left empty. Developer-annotated expectations are NOT expert labels.
Decks are byte-reproducible with the recorded python-pptx version: fixed fictional core
properties, fixed member timestamps and stored (uncompressed) members.
Option titles describe what each option does, without judging it: the facts that
make an option risky are left for the reviewer to find in the deck and the context.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import re
from pathlib import Path
import sys
from zipfile import ZIP_STORED, ZipFile, ZipInfo

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from iaf.architecture_assessment import analyze
from iaf.model import digest

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'examples' / 'architecture_benchmark'
DATE = '2026-11-06'
# Fixed, fictional PPTX metadata (python-pptx template defaults would leak its author and dates).
PPTX_AUTHOR = 'IAF synthetic benchmark'
PPTX_TIME = dt.datetime(2026, 11, 6, 9, 0, 0)

REF = {
    'ack': ('Request-Reply - Enterprise Integration Patterns','Gregor Hohpe, Bobby Woolf',
            'https://www.enterpriseintegrationpatterns.com/patterns/messaging/RequestReply.html','Request-Reply'),
    'async': ('Asynchronous Request-Reply pattern - Microsoft Learn','Microsoft',
              'https://learn.microsoft.com/en-us/azure/architecture/patterns/async-request-reply','When to use this pattern'),
    'queue': ('Queue-Based Load Leveling pattern - Microsoft Learn','Microsoft',
              'https://learn.microsoft.com/en-us/azure/architecture/patterns/queue-based-load-leveling','When to use this pattern'),
    'pubsub': ('Publish-Subscribe Channel - Enterprise Integration Patterns','Gregor Hohpe, Bobby Woolf',
               'https://www.enterpriseintegrationpatterns.com/patterns/messaging/PublishSubscribeChannel.html','Publish-Subscribe Channel'),
    'router': ('Content-Based Router - Enterprise Integration Patterns','Gregor Hohpe, Bobby Woolf',
               'https://www.enterpriseintegrationpatterns.com/patterns/messaging/ContentBasedRouter.html','Content-Based Router'),
    'catalog': ('Messaging Patterns Overview - Enterprise Integration Patterns','Gregor Hohpe, Bobby Woolf',
                'https://www.enterpriseintegrationpatterns.com/patterns/messaging/','Message Transformation'),
    'sap': ('APIs on SAP Business Accelerator Hub - SAP Help Portal','SAP',
            'https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2628c891a3a04f05a293c7ca5d23e4b6/1e60f14bdc224c2c975c8fa8bcfd7f3f.html','Inbound and Outbound Services'),
    'owasp': ('LLM06:2025 Excessive Agency - OWASP','OWASP GenAI Security Project',
              'https://genai.owasp.org/llmrisk/llm062025-excessive-agency/','Excessive Agency'),
    'secret': ('Secrets Management Cheat Sheet - OWASP','OWASP',
               'https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet','General Secrets Management'),
}

# Each spec below describes a plausible, explicitly fictional General Design.
# All judgements are maintained as a developer oracle for regression, not expert truth.
CASES = [
    dict(id='sap-synchronous-order', title='SAP API: response, identity and order creation',
         topic='Synchronous order entry vs durable intake after a lost ERP response', flow='orders',
         claims=[('response','response-semantics','received_not_committed','erp-inbound'),
                 ('identity-a','idempotency-key','external_order_id','erp-inbound'),
                 ('identity-b','idempotency-key','transmission_id','erp-inbound'),
                 ('api','api-contract','named_endpoint_without_error_schema','erp-inbound')],
         criteria=[('ack','response-semantics','erp-inbound','mandatory','ack'),
                   ('identity','idempotency-key','erp-inbound','mandatory','ack'),
                   ('contract','api-contract','erp-inbound','tradeoff','sap')],
         ratings={'risky':('unfavorable','uncertain','uncertain'),'guarded':('uncertain','uncertain','uncertain')},
         options=('Synchronous REST call to the ERP order API, response used as the confirmation','Order stored in an intake queue with a per-order status, then posted to the ERP and reconciled'),
         context_flag='erp_write', org_facet='design.idempotency_owner', org_risky='integration_platform',org_guarded='erp_owner',
         policy_id='P-ERP', expectation='erp_owner',
         checks=[('divergences','count',1),('matrix','risky:ack:architectural_judgement','POTENTIAL_MANDATORY_CONFLICT'),
                 ('matrix','risky:identity:evidence_status','DIVERGENT_DECLARATIONS'),
                 ('organization','risky:P-ERP:finding','POTENTIAL_VIOLATION_REVIEW_REQUIRED'),
                 ('organization','guarded:P-ERP:finding','DECLARED_ALIGNMENT_NOT_APPROVAL')],
         open_questions=['Which acknowledgement counts as business acceptance?', 'Which business key drives SAP idempotency?']),
    dict(id='event-fanout', title='Event distribution: pub/sub versus chaining',
         topic='A business-object event must reach several independent consumers', flow='stock-events',
         claims=[('event','delivery-pattern','publish_subscribe','broker-consumers'),
                 ('consumers','consumer-count','three_independent_subscribers','broker-consumers'),
                 ('monitor','observability','consumer_lag_metrics_declared','broker-consumers')],
         criteria=[('distribution','delivery-pattern','broker-consumers','mandatory','pubsub'),
                   ('ordering','ordering-contract','broker-consumers','mandatory','pubsub'),
                   ('visibility','observability','broker-consumers','tradeoff','queue')],
         ratings={'risky':('unfavorable','uncertain','favorable'),'guarded':('favorable','uncertain','favorable')},
         options=('One recipe calls the three consumers one after another','Event published to a topic; each of the three consumers has its own subscription'),
         context_flag='event_fanout', org_facet='design.consumer_topology',org_risky='sequential_chain',org_guarded='independent_subscribers',
         policy_id='P-FANOUT',expectation='independent_subscribers',
         checks=[('divergences','count',0),('control','ordering:status','EVIDENCE_GAP'),
                 ('matrix','risky:distribution:architectural_judgement','POTENTIAL_MANDATORY_CONFLICT'),
                 ('organization','risky:P-FANOUT:finding','POTENTIAL_VIOLATION_REVIEW_REQUIRED'),
                 ('organization','guarded:P-FANOUT:finding','DECLARED_ALIGNMENT_NOT_APPROVAL')],
         open_questions=['What ordering is guaranteed per Business Object?', 'How is each consumer replayed and monitored?']),
    dict(id='esb-to-ipaas', title='ESB to iPaaS migration: rule boundaries',
         topic='Retain business rule ownership when moving technical mediation', flow='esb-migration',
         claims=[('legacy','legacy-transform','xslt_mapping','integration-mediator'),
                 ('owner','business-validation-owner','owning_application','business-owner'),
                 ('technical','mapping-scope','format_transformation','integration-mediator')],
         criteria=[('business-owner','business-validation-owner','business-owner','mandatory','router'),
                   ('mapping','mapping-scope','integration-mediator','mandatory','catalog'),
                   ('regression','regression-contract','integration-mediator','tradeoff','catalog')],
         ratings={'risky':('unfavorable','unfavorable','uncertain'),'guarded':('favorable','favorable','uncertain')},
         options=('Functional validation and technical mapping both move into the integration recipes','Functional validation stays in the source application; technical mapping moves to the integration recipes'),
         context_flag='business_validation',org_facet='design.business_validation_owner',org_risky='integration_platform',org_guarded='owning_application',
         policy_id='P-BUSINESS',expectation='owning_application',
         checks=[('control','regression:status','EVIDENCE_GAP'),
                 ('matrix','risky:business-owner:architectural_judgement','POTENTIAL_MANDATORY_CONFLICT'),
                 ('organization','risky:P-BUSINESS:finding','POTENTIAL_VIOLATION_REVIEW_REQUIRED'),
                 ('organization','guarded:P-BUSINESS:finding','DECLARED_ALIGNMENT_NOT_APPROVAL')],
         open_questions=['Which owner authorizes a business validation rule?', 'What regression evidence exists for the mappings?']),
    dict(id='transco-governance',title='Code mapping (transco): ownership and source of truth',
         topic='Choose governed reference data with a local serving copy',flow='transco',
         claims=[('master','source-of-truth','governed_catalog','mapping-boundary'),
                 ('latency','lookup-requirement','local_low_latency','mapping-boundary')],
         criteria=[('master','source-of-truth','mapping-boundary','mandatory','catalog'),
                   ('approval','change-approval','mapping-boundary','mandatory','catalog'),
                   ('latency','lookup-requirement','mapping-boundary','tradeoff','queue')],
         ratings={'risky':('unfavorable','uncertain','favorable'),'guarded':('favorable','uncertain','favorable')},
         options=('Code mapping table maintained and edited directly in the iPaaS, used at runtime','Code mapping maintained in a reference-data catalog, published as versioned copies to the iPaaS for runtime lookup'),
         context_flag='transco',org_facet='design.transco_master',org_risky='local_datatable',org_guarded='governed_catalog',
         policy_id='P-TRANSCO',expectation='governed_catalog',
         checks=[('control','approval:status','EVIDENCE_GAP'),
                 ('matrix','risky:master:architectural_judgement','POTENTIAL_MANDATORY_CONFLICT'),
                 ('organization','risky:P-TRANSCO:finding','POTENTIAL_VIOLATION_REVIEW_REQUIRED'),
                 ('organization','guarded:P-TRANSCO:finding','DECLARED_ALIGNMENT_NOT_APPROVAL')],
         open_questions=['Which functional owner approves the code mapping?', 'What convergence policy applies from the SoT to the local copy?']),
    dict(id='agentic-erp-write',title='AI agent: read tool versus ERP write',
         topic='Prohibit autonomous ERP write without explicit human authorization',flow='agent',
         claims=[('read','agent-tool-scope','read_status_allowed','agent-to-erp'),
                 ('audit','audit-events','tool_call_tracing_declared','agent-to-erp')],
         criteria=[('permission','write-authorization','agent-to-erp','mandatory','owasp'),
                   ('tools','agent-tool-scope','agent-to-erp','mandatory','owasp'),
                   ('audit','audit-events','agent-to-erp','tradeoff','owasp')],
         ratings={'risky':('unfavorable','unfavorable','uncertain'),'guarded':('favorable','favorable','uncertain')},
         options=('LLM agent calls the ERP status-read and ERP write tools directly','LLM agent calls the ERP status-read tool; write requests go through a policy check and a human decision'),
         context_flag='agent_write',org_facet='design.agent_write_approval',org_risky='none',org_guarded='human_gate',
         policy_id='P-AGENT',expectation='human_gate',
         checks=[('control','permission:status','EVIDENCE_GAP'),
                 ('matrix','risky:permission:architectural_judgement','POTENTIAL_MANDATORY_CONFLICT'),
                 ('organization','risky:P-AGENT:finding','POTENTIAL_VIOLATION_REVIEW_REQUIRED'),
                 ('organization','guarded:P-AGENT:finding','DECLARED_ALIGNMENT_NOT_APPROVAL')],
         open_questions=['Which operations may modify a BO?', 'What business approval is required before an irreversible effect?']),
    dict(id='edi-cross-boundary',title='B2B EDI: MFT then API, acknowledgements and secrets',
         topic='Distinguish MFT partner boundary from API to ERP in an EDI order design',flow='edi-orders',
         claims=[('mft','transport','mft','partner-boundary'),
                 ('api','transport','rest','platform-to-erp'),
                 ('format','edi-format','edi_850','partner-boundary'),
                 ('secret','secret-storage','shared_document','external-api')],
         criteria=[('transport','transport','partner-boundary','mandatory','pubsub'),
                   ('ack','acknowledgement','platform-to-erp','mandatory','ack'),
                   ('secrets','secret-storage','external-api','mandatory','secret')],
         ratings={'risky':('favorable','uncertain','unfavorable'),'guarded':('favorable','uncertain','favorable')},
         options=('Partner MFT, then REST to the ERP; API credentials kept in a shared project document','Partner MFT, then REST to the ERP; API credentials kept in a vault, response contract documented'),
         context_flag='external_api',org_facet='design.secret_store',org_risky='shared_document',org_guarded='vault',
         policy_id='P-SECRETS',expectation='vault',
         checks=[('divergences','count',0),('control','ack:status','EVIDENCE_GAP'),
                 ('matrix','guarded:transport:evidence_status','DECLARATIONS_SOURCED_INTERPRETATION_REQUIRED'),
                 ('organization','risky:P-SECRETS:finding','POTENTIAL_VIOLATION_REVIEW_REQUIRED'),
                 ('organization','guarded:P-SECRETS:finding','DECLARED_ALIGNMENT_NOT_APPROVAL')],
         open_questions=['Does the ACK confirm receipt or SAP creation?', 'Is file processing inside or outside the integration platform scope?']),
]


def dump(path:Path,obj:dict):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,indent=2,ensure_ascii=False,sort_keys=True)+'\n',encoding='utf8', newline='\n')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def citation(key):
    title,authors,url,locator=REF[key]
    return dict(title=title,authors=[authors],url=url,locator=locator,
                source_version='Web documentation, snapshot consulted 2026-11-06',checked_on=DATE,
                access_status='accessed',relationship='conceptual-reference',
                interpretation='Illustrative design checklist, not an automatically enforceable policy.',
                reuse_limit='Source explains concepts; suitability, constraints and local rules must be reviewed by an architect.')


def make_ppt(path,title,topic,claims):
    from pptx import Presentation
    from pptx.util import Inches, Pt
    prs=Presentation(); prs.slide_width=Inches(13.333);prs.slide_height=Inches(7.5)
    s=prs.slides.add_slide(prs.slide_layouts[6]);
    txt=s.shapes.add_textbox(Inches(.7),Inches(.5),Inches(11.9),Inches(2)).text_frame
    txt.text='SYNTHETIC — NOT AN ENTERPRISE SOURCE\n'+title+'\n'+topic
    s=prs.slides.add_slide(prs.slide_layouts[6]);
    tb=s.shapes.add_textbox(Inches(.7),Inches(.5),Inches(12),Inches(6.4)).text_frame
    tb.word_wrap=True
    tb.text='SYNTHETIC General Design declarations — may contain deliberate errors'
    for i,(cid,attr,value,boundary) in enumerate(claims):
        p=tb.add_paragraph();p.text=f'{cid} | {attr} | {value} | boundary={boundary}'
        p.font.size=Pt(17)
    core=prs.core_properties
    core.title=title
    core.author=core.last_modified_by=PPTX_AUTHOR
    core.created=core.modified=core.last_printed=PPTX_TIME
    core.revision=1
    core.subject=core.keywords=core.comments=core.category=''
    buffer=io.BytesIO();prs.save(buffer)
    # Rewrite the archive: fixed member timestamps, stored members (no byte depends on the zlib build),
    # and no application name inherited from the python-pptx template.
    with ZipFile(io.BytesIO(buffer.getvalue())) as source, ZipFile(path,'w',ZIP_STORED) as target:
        for info in source.infolist():
            body=source.read(info.filename)
            if info.filename=='docProps/app.xml':
                body=re.sub(rb'<Application>[^<]*</Application>',b'<Application>'+PPTX_AUTHOR.encode()+b'</Application>',body)
            member=ZipInfo(info.filename,PPTX_TIME.timetuple()[:6])
            member.compress_type=ZIP_STORED
            member.external_attr=0o600<<16
            member.create_system=3
            target.writestr(member,body)


def org_pack():
    sdir=DEST/'sources';sdir.mkdir(parents=True,exist_ok=True)
    source=sdir/'fictional-policy-register.md'
    source.write_text('# FICTIONAL organization register\n\nNot adopted by any enterprise; benchmark use only.\n'
                      'Every policy below is an explicit test assumption, not an actual company decision.\n',encoding='utf8', newline='\n')
    flags=[('P-ERP','erp_write','design.idempotency_owner','erp_owner'),
           ('P-FANOUT','event_fanout','design.consumer_topology','independent_subscribers'),
           ('P-BUSINESS','business_validation','design.business_validation_owner','owning_application'),
           ('P-TRANSCO','transco','design.transco_master','governed_catalog'),
           ('P-AGENT','agent_write','design.agent_write_approval','human_gate'),
           ('P-SECRETS','external_api','design.secret_store','vault')]
    policies=[]
    for id,flag,facet,value in flags:
        policies.append(dict(id=id,version='1.0',title='FICTIONAL benchmark rule '+id,kind='standard',
            lifecycle='declared_approved',severity='mandatory',owner='BENCHMARK-POLICY-OWNER',
            source_ids=['BENCH-REG'],effective_from='2026-10-01',
            applies_when=[dict(facet='context.'+flag,operator='eq',value=True)],
            expectation=dict(facet=facet,operator='eq',value=value),
            rationale='Fictional organization assumption to test scope-aware violation detection.',
            approval=dict(record_id='SYNTHETIC-DEC-'+id,authority='FICTIONAL-BOARD',
                          approved_on='2026-10-01',source_id='BENCH-REG')))
    policies.append(dict(id='P-PROPOSED',version='0.1',title='FICTIONAL unapproved blanket queue rule',
        kind='standard',lifecycle='proposed',severity='mandatory',owner='BENCHMARK-POLICY-OWNER',
        source_ids=['BENCH-REG'],effective_from='2026-10-01',applies_when=[],
        expectation=dict(facet='design.always_queue',operator='eq',value=True),
        rationale='This policy must NEVER be enforced because it is a proposal.'))
    pack=dict(schema='organization-policy-pack/0.1',id='benchmark-org-pack',organization_id='benchmark-org',
             version='1.0',classification='synthetic',owner='BENCHMARK-OWNER',
             sources=[dict(id='BENCH-REG',title='Fictional benchmark policy register',kind='standard',
                issuer='Fictional Board',version='1.0',locator='Whole file',sha256=sha(source),
                classification='synthetic',snapshot_path='sources/fictional-policy-register.md')],
             policies=policies,exceptions=[])
    dump(DEST/'organization-pack.json',pack)
    return pack,flags


def main():
    if DEST.exists():
        raise SystemExit('Refusing to overwrite existing benchmark fixtures. Delete explicitly to regenerate.')
    DEST.mkdir(parents=True)
    pack,flags=org_pack()
    manifest=dict(schema='architecture-benchmark/0.1',id='six-integration-architecture-cases',
        classification='synthetic', baseline_provenance='MAINTAINER_AUTHORED_NOT_INDEPENDENT',
        independent_expert_reviews='NOT_PROVIDED',
        objective='Detect benchmark-declared risks, documentary gaps and organization constraints; NOT measure semantic accuracy.',
        organization_pack_sha256=sha(DEST/'organization-pack.json'),cases=[])
    for spec in CASES:
        cdir=DEST/'cases'/spec['id'];cdir.mkdir(parents=True)
        src=cdir/'source.pptx';make_ppt(src,spec['title'],spec['topic'],spec['claims'])
        claims=[]
        for cid,attr,value,boundary in spec['claims']:
            scope=dict(phase='TO_BE',flow=spec['flow'],boundary=boundary,country='XX')
            quote=f'{cid} | {attr} | {value} | boundary={boundary}'
            claims.append(dict(id=cid,subject=spec['flow'],attribute=attr,scope=scope,value=value,
                               evidence=[dict(slide=2,kind='text',quote=quote)]))
        controls=[]
        for cri,attr,boundary,importance,ref in spec['criteria']:
            fact=dict(subject=spec['flow'],attribute=attr,
                      scope=dict(phase='TO_BE',flow=spec['flow'],boundary=boundary,country='XX'))
            controls.append(dict(id=cri,title='Qualify '+cri,priority='P0' if importance=='mandatory' else 'P2',
                owner='SYNTHETIC-ARCHITECT',question='How does the design address '+cri+'?',
                required_facts=[fact],references=[citation(ref)]))
        assessment=dict(schema='architecture-assessment/0.1',id='assess-'+spec['id'],title=spec['title'],
                        classification='synthetic',source_sha256=sha(src),claims=claims,controls=controls,
                        reconciliations=[], notes='Scenario deliberately contains omissions or divergent claims.')
        dump(cdir/'assessment.json',assessment)
        tested=analyze(assessment,src)
        # Pin the REQUEST to the actual evidence assessment, then the org context to the request.
        reqs=[dict(id='req-'+c[0],statement='Qualify '+c[0]+' with the responsible domain owner',
                   acceptance='Explicit ownership, verification plan, and supported contract') for c in spec['criteria']]
        brief=dict(schema='design-brief/0.1',id='brief-'+spec['id'],name=spec['title'],objective=spec['topic'],
                   requirements=reqs,participants=[dict(id='sender',role='System sending data'),
                     dict(id='mediation',role='Integration mediation'),dict(id='target',role='System of record')],
                   contracts=[dict(id='contract',version='synthetic-0.1',format='JSON-or-EDI',
                                   sha256=digest({'synthetic_contract':spec['id']}))],
                   steps=[dict(id='receive',kind='receive',source='sender',target='mediation',
                               contract_ids=['contract'],requirement_ids=[r['id'] for r in reqs]),
                          dict(id='invoke',kind='invoke',source='mediation',target='target',
                               contract_ids=['contract'],requirement_ids=[r['id'] for r in reqs])],
                   dependencies=[dict(before='receive',after='invoke')],constraints=[],
                   unknowns=[dict(id='unknown-'+str(i),question=q,owner='SYNTHETIC-ARCHITECT')
                             for i,q in enumerate(spec['open_questions'],1)])
        options=[]
        for opt_id, opt_name in [('risky',spec['options'][0]),('guarded',spec['options'][1])]:
            assessments=[dict(criterion_id=c[0],assessment=rating,
                     rationale='Maintainer-authored scenario rating, NOT validated architecture advice.')
                     for c,rating in zip(spec['criteria'],spec['ratings'][opt_id])]
            options.append(dict(id=opt_id,title=opt_name,description='Fictional option proposed for review',
                benefits=['Illustrates one potential design direction'],drawbacks=['Needs engineering qualification'],
                assumptions=['No enterprise facts or approvals are asserted'],assessments=assessments))
        decision_options=dict(schema='design-options/0.1',brief_sha256=digest(brief),
            question='What architecture meets these explicitly fictional requirements?',
            criteria=[dict(id=c[0],description='Qualify '+c[0]) for c in spec['criteria']],
            alternatives=options,proposed_option='risky',
            consequences=['No option is approved, even where documentary checks pass.'],
            revisit_when=['Owner resolves open questions and confirms genuine policy authority.'])
        links=[dict(criterion_id=c[0],importance=c[3],requirement_ids=['req-'+c[0]],
                    control_ids=[c[0]],owner='SYNTHETIC-ARCHITECT',question='Verify '+c[0])
                    for c in spec['criteria']]
        evidence=[]
        for opt_id in ('risky','guarded'):
            for cri,attr,boundary,_,ref in spec['criteria']:
                ids=[c['id'] for c in claims if c['attribute']==attr and c['scope']['boundary']==boundary]
                evidence.append(dict(option_id=opt_id,criterion_id=cri,claim_ids=ids,
                    rationale='References establish source declarations only, not design validity.',
                    assumptions=['Human owner must validate semantics'],
                    verification_plan='Check requirements and policy authority with an architect before ADR.'))
        decision=dict(schema='architecture-decision-evaluation/0.1',id='decision-'+spec['id'],
                      title=spec['title'],classification='synthetic',assessment_sha256=digest(assessment),
                      brief=brief,options=decision_options,criterion_links=links,evidence_bindings=evidence)
        dump(cdir/'decision.json',decision)
        scope_facts=[dict(facet='context.'+flag,value=(flag==spec['context_flag']),
                          basis='human_declaration',author='FICTIONAL-BA',claim_ids=[])
                          for _,flag,_,_ in flags]
        context=dict(schema='organization-design-context/0.1',id='org-'+spec['id'],
                     organization_id='benchmark-org',classification='synthetic',
                     decision_sha256=digest(decision),as_of=DATE,
                     scope_facts=scope_facts, options=[dict(option_id=oid,facts=[
                         dict(facet=spec['org_facet'],value=spec['org_'+('risky' if oid=='risky' else 'guarded')],
                              basis='design_declaration',author='FICTIONAL-ARCHITECT',claim_ids=[])])
                         for oid in ('risky','guarded')])
        dump(cdir/'organization-context.json',context)
        expectations=[]
        for kind,selector,expected in spec['checks']:
            expectations.append(dict(kind=kind,selector=selector,equals=expected,
                rationale='Predeclared maintainer baseline; not independent architectural truth.'))
        expectations.append(dict(kind='organization',selector='risky:P-PROPOSED:finding',
                equals='NOT_ENFORCEABLE',rationale='A proposed policy must never be enforced.'))
        expectations.append(dict(kind='global',selector='human_approval',equals='NOT_RECORDED',
                rationale='Architecture acceptance remains a human decision.'))
        files=['source.pptx','assessment.json','decision.json','organization-context.json']
        manifest['cases'].append(dict(id=spec['id'],title=spec['title'],directory='cases/'+spec['id'],
            inputs={name:sha(cdir/name) for name in files},
            expectations=expectations,open_questions=spec['open_questions']))
    dump(DEST/'manifest.json',manifest)
    print('Generated',len(CASES),'fictional architecture dossiers; checks:',sum(len(x['expectations']) for x in manifest['cases']))


if __name__=='__main__':main()
