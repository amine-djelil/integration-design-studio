"""Contract, scoping, provenance and backward compatibility for v1.9."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from iaf.architecture_assessment import analyze
from iaf.context_rules import (applicability, check_context, check_rulebook,
                               qualify, render)
from iaf.decision_evaluation import evaluate, run
from iaf.model import FrameworkError, digest

ROOT = Path(__file__).resolve().parents[1]
PPTX = ROOT/'examples/evidence/synthetic-orders.pptx'
ASSESSMENT = ROOT/'examples/evidence/synthetic-assessment.json'
DECISION = ROOT/'examples/decision/synthetic-order-decision.json'
BOOK = ROOT/'examples/contextual/synthetic-rulebook.json'
CONTEXT = ROOT/'examples/contextual/synthetic-order-context.json'


class ContextualRuleTests(unittest.TestCase):
    def setUp(self):
        self.book=json.loads(BOOK.read_text(encoding='utf-8'))
        self.ctx=json.loads(CONTEXT.read_text(encoding='utf-8'))
        self.request=json.loads(DECISION.read_text(encoding='utf-8'))
        self.assessment_input=json.loads(ASSESSMENT.read_text(encoding='utf-8'))
        self.assessment=analyze(self.assessment_input,PPTX)
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out=Path(self.temp.name)

    def error(self,code,fn,*args):
        with self.assertRaises(FrameworkError) as e:
            fn(*args)
        self.assertEqual(e.exception.code,code)

    def test_rules_apply_by_option_without_automatic_winner(self):
        result=qualify(self.book,self.ctx,self.request,self.assessment)
        self.assertEqual(result['summary'],{'pairs':12,'applicable':6,'not_applicable':6,
                                          'undetermined':0,'qualification_gaps':4})
        self.assertEqual(result['status'],'REVISION_REQUIRED')
        self.assertEqual(result['architectural_validity'],'NOT_DECIDED')
        self.assertEqual(result['policy_adoption'],'NOT_AUTHENTICATED')
        self.assertFalse(result['automated_pattern_selection'])
        cells={(x['option_id'],x['rule_id']):x for x in result['matrix']}
        self.assertEqual(cells['sync','PEAK-ISOLATION']['applicability'],'NOT_APPLICABLE')
        self.assertEqual(cells['durable','PEAK-ISOLATION']['evidence_status'],'EVIDENCE_GAP')
        self.assertEqual(cells['sync','ACK-SEMANTICS']['missing_facets'],['ack_contract'])

    def test_replay_is_byte_deterministic(self):
        a=qualify(self.book,self.ctx,self.request,self.assessment)
        b=qualify(copy.deepcopy(self.book),copy.deepcopy(self.ctx),self.request,self.assessment)
        self.assertEqual(a,b)
        self.assertEqual(render(a),render(b))

    def test_decision_integration_keeps_existing_matrix(self):
        old=evaluate(self.request,PPTX,self.assessment_input)
        new=evaluate(self.request,PPTX,self.assessment_input,self.book,self.ctx)
        self.assertEqual(len(old['matrix']),len(new['matrix']))
        self.assertNotIn('contextual_rules',old)
        self.assertIn('contextual_rules',new)
        self.assertEqual(new['human_approval'],'NOT_RECORDED')
        self.assertEqual(new['contextual_rules']['summary']['pairs'],12)
        self.assertEqual(new['matrix'][0]['contextual_rule_ids'],['ACK-SEMANTICS'])

    def test_context_rule_files_and_cli(self):
        out=self.out/'qualified'
        cmd=[sys.executable,'-m','iaf','evaluate-decision','--file',str(DECISION),
             '--source',str(PPTX),'--assessment',str(ASSESSMENT), '--rulebook',str(BOOK),
             '--context',str(CONTEXT),'--output',str(out)]
        proc=subprocess.run(cmd,cwd=ROOT,text=True,capture_output=True, encoding='utf-8')
        self.assertEqual(proc.returncode,0,proc.stderr)
        self.assertEqual(json.loads(proc.stdout)['status'],'REVISION_REQUIRED')
        self.assertTrue((out/'CONTEXTUAL-RULES.md').exists())
        self.assertIn('Secrets Management Cheat Sheet',(out/'CONTEXTUAL-RULES.md').read_text(encoding='utf-8'))
        self.assertIn('NOT_AUTHENTICATED',(out/'result.json').read_text(encoding='utf-8'))
        self.assertNotIn('synthetic-orders.pptx',{p.name for p in out.iterdir()})

    def test_context_must_pair_with_rulebook(self):
        self.error('CONTEXT_PAIR',evaluate,self.request,PPTX,self.assessment_input,self.book)
        self.error('CONTEXT_PAIR',run,DECISION,PPTX,ASSESSMENT,self.out/'unused',BOOK)

    def test_changed_decision_invalidates_context(self):
        self.ctx['decision_sha256']='0'*64
        self.error('CONTEXT_STALE_DECISION',check_context,self.ctx,self.request,self.assessment,self.book)

    def test_missing_alternative_is_not_skipped(self):
        self.ctx['options'].pop()
        self.error('CONTEXT_OPTIONS',check_context,self.ctx,self.request,self.assessment,self.book)

    def test_duplicate_option_is_rejected(self):
        self.ctx['options'].append(copy.deepcopy(self.ctx['options'][0]))
        self.error('CONTEXT_DUPLICATE',check_context,self.ctx,self.request,self.assessment,self.book)

    def test_duplicate_facet_is_rejected(self):
        self.ctx['options'][0]['facts'].append(copy.deepcopy(self.ctx['options'][0]['facts'][0]))
        self.error('CONTEXT_DUPLICATE',check_context,self.ctx,self.request,self.assessment,self.book)

    def test_classification_mismatch_refused(self):
        self.ctx['classification']='restricted'
        self.error('CONTEXT_CLASSIFICATION',check_context,self.ctx,self.request,self.assessment,self.book)

    def test_source_must_be_https_and_dated(self):
        self.book['sources'][0]['url']='http://example.com'
        self.error('RULE_SOURCE',check_rulebook,self.book)
        self.book['sources'][0]['url']='https://example.com'
        self.book['sources'][0]['checked_on']='2099-01-01'
        self.error('RULE_SOURCE',check_rulebook,self.book)

    def test_duplicate_sources_and_rule_ids(self):
        self.book['sources'].append(copy.deepcopy(self.book['sources'][0]))
        self.error('CONTEXT_DUPLICATE',check_rulebook,self.book)
        self.book['sources'].pop()
        self.book['rules'].append(copy.deepcopy(self.book['rules'][0]))
        self.error('CONTEXT_DUPLICATE',check_rulebook,self.book)

    def test_external_guidance_cannot_be_claimed_as_policy(self):
        self.book['rules'][0]['governance_status']='declared_adopted'
        self.error('RULE_AUTHORITY',check_rulebook,self.book)

    def test_unknown_rule_source_and_criterion(self):
        self.book['rules'][0]['source_ids']=['fake-source']
        self.error('RULE_SOURCE',check_rulebook,self.book)
        self.book['rules'][0]['source_ids']=['AZ-QUEUE']
        self.book['rules'][0]['criterion_ids']=['fake-criterion']
        self.error('RULE_CRITERION',check_context,self.ctx,self.request,self.assessment,self.book)

    def test_empty_applicability_or_wrong_operator_rejected(self):
        rule=self.book['rules'][0]
        rule['applies_when']={'all':[],'any':[]}
        self.error('RULE_PREDICATE',check_rulebook,self.book)
        rule['applies_when']={'all':[{'facet':'flow_domain','operator':'gte','value':'high'}],'any':[]}
        self.error('RULE_PREDICATE',check_rulebook,self.book)

    def test_strict_numeric_semantics_no_boolean_substitution(self):
        rule=copy.deepcopy(self.book['rules'][0])
        rule['applies_when']={'all':[{'facet':'peak_rps','operator':'gte','value':100}], 'any':[]}
        self.assertEqual(applicability(rule,{'peak_rps':{'value':200}}),'APPLICABLE')
        self.assertEqual(applicability(rule,{'peak_rps':{'value':False}}),'UNDETERMINED')
        self.assertEqual(applicability(rule,{'peak_rps':{'value':2}}),'NOT_APPLICABLE')

    def test_unknown_is_not_false_and_false_can_dominate_unknown(self):
        rule=self.book['rules'][2]
        self.assertEqual(applicability(rule,{}),'UNDETERMINED')
        self.assertEqual(applicability(rule,{'peak_profile':{'value':'stable'}}),'NOT_APPLICABLE')
        self.assertEqual(applicability(rule,{'peak_profile':{'value':'bursty'}}),'UNDETERMINED')

    def test_invalid_scalar_fact_rejected(self):
        self.ctx['options'][0]['facts'][0]['value']={'untrusted':'object'}
        self.error('CONTEXT_FACT',check_context,self.ctx,self.request,self.assessment,self.book)

    def test_document_claim_binding_requires_exact_attribute_value(self):
        fact=next(x for x in self.ctx['options'][0]['facts'] if x['facet']=='interaction')
        fact['basis']='document_claim'
        fact['claim_ids']=['sync-pattern']
        fact['scope']=next(x for x in self.assessment['claims'] if x['id']=='sync-pattern')['scope']
        check_context(self.ctx,self.request,self.assessment,self.book)
        fact['value']='asynchronous'
        self.error('CONTEXT_CLAIM',check_context,self.ctx,self.request,self.assessment,self.book)

    def test_document_claim_refuses_unrelated_quote(self):
        fact=next(x for x in self.ctx['options'][0]['facts'] if x['facet']=='interaction')
        fact['basis']='document_claim'
        fact['claim_ids']=['mft-platform']
        fact['scope']=next(x for x in self.assessment['claims'] if x['id']=='sync-pattern')['scope']
        self.error('CONTEXT_CLAIM',check_context,self.ctx,self.request,self.assessment,self.book)

    def test_document_claim_rejects_wrong_boundary_even_with_same_value(self):
        fact=next(x for x in self.ctx['options'][0]['facts'] if x['facet']=='interaction')
        fact['basis']='document_claim'
        fact['claim_ids']=['sync-pattern']
        fact['scope']=copy.deepcopy(next(x for x in self.assessment['claims'] if x['id']=='sync-pattern')['scope'])
        fact['scope']['boundary']='partner-boundary'
        self.error('CONTEXT_CLAIM',check_context,self.ctx,self.request,self.assessment,self.book)

    def test_document_claim_without_scope_fails_closed(self):
        fact=next(x for x in self.ctx['options'][0]['facts'] if x['facet']=='interaction')
        fact['basis']='document_claim'
        fact['claim_ids']=['sync-pattern']
        self.error('CONTEXT_CLAIM',check_context,self.ctx,self.request,self.assessment,self.book)

    def test_no_forged_citation_assurance_for_assumptions(self):
        fact=next(x for x in self.ctx['options'][0]['facts'] if x['facet']=='interaction')
        fact['claim_ids']=['sync-pattern']
        self.error('CONTEXT_CLAIM',check_context,self.ctx,self.request,self.assessment,self.book)

    def test_quoted_facts_still_need_semantic_review(self):
        rule=self.book['rules'][0]
        rule['requested_facets']=['interaction']
        fact=next(x for x in self.ctx['options'][0]['facts'] if x['facet']=='interaction')
        fact['basis']='document_claim'
        fact['claim_ids']=['sync-pattern']
        fact['scope']=next(x for x in self.assessment['claims'] if x['id']=='sync-pattern')['scope']
        result=qualify(self.book,self.ctx,self.request,self.assessment)
        row=next(x for x in result['matrix'] if x['option_id']=='sync' and x['rule_id']=='ACK-SEMANTICS')
        self.assertEqual(row['evidence_status'],'QUOTE_PRESENT_SEMANTICS_UNVERIFIED')
        self.assertTrue(row['human_decision_required'])

    def test_unverified_quote_does_not_become_qualification(self):
        self.book['rules'][0]['requested_facets']=['interaction']
        fact=next(x for x in self.ctx['options'][0]['facts'] if x['facet']=='interaction')
        fact['basis']='document_claim'
        fact['claim_ids']=['sync-pattern']
        fact['scope']=next(x for x in self.assessment['claims'] if x['id']=='sync-pattern')['scope']
        assessment=copy.deepcopy(self.assessment)
        claim=next(x for x in assessment['claims'] if x['id']=='sync-pattern')
        claim['source_status']='QUOTE_MISSING'
        result=qualify(self.book,self.ctx,self.request,assessment)
        row=next(x for x in result['matrix'] if x['option_id']=='sync' and x['rule_id']=='ACK-SEMANTICS')
        self.assertEqual(row['evidence_status'],'SOURCE_UNVERIFIED')

    def test_unknown_fields_are_rejected(self):
        self.book['rules'][0]['is_approved']=True
        self.error('CONTRACT_INVALID',check_rulebook,self.book)
        self.book['rules'][0].pop('is_approved')
        self.ctx['actor_secret']='leak'
        self.error('CONTRACT_INVALID',check_context,self.ctx,self.request,self.assessment,self.book)

    def test_undetermined_governance_never_forces_pattern(self):
        self.ctx['options'][0]['facts']=[x for x in self.ctx['options'][0]['facts'] if x['facet']!='flow_domain']
        result=qualify(self.book,self.ctx,self.request,self.assessment)
        row=next(x for x in result['matrix'] if x['option_id']=='sync' and x['rule_id']=='ACK-SEMANTICS')
        self.assertEqual(row['applicability'],'UNDETERMINED')
        self.assertEqual(row['evidence_status'],'CONTEXT_UNDETERMINED')
        self.assertEqual(result['status'],'REVISION_REQUIRED')


if __name__=='__main__':
    unittest.main()
