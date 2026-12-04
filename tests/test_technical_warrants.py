"""v1.17: typed project-level contradictions; no claim of semantic truth."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from iaf.decision_evaluation import evaluate,run
from iaf.model import FrameworkError,digest,read_json
from iaf.technical_benchmark import evaluate_corpus,check_manifest
from iaf.technical_expert_reviews import blank_template,compare,render as render_experts
from iaf.technical_warrants import analyze,check_warrants,render

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'examples/architecture_benchmark'
TECH=ROOT/'examples/technical_warrants'
BASELINE=read_json(BASE/'manifest.json')
CORPUS=read_json(TECH/'manifest.json')
BASE_CASE=BASE/'cases/event-fanout'
CASE=TECH/'cases/event-fanout'


def fixtures():
    return read_json(CASE/'decision.json'),read_json(CASE/'warrants.json')


class TechnicalWarrantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.request,cls.warrants=fixtures()
        cls.source_result=evaluate(cls.request,BASE_CASE/'source.pptx',read_json(BASE_CASE/'assessment.json'))

    def error(self,code,func,*args):
        with self.assertRaises(FrameworkError) as e:
            func(*args)
        self.assertEqual(e.exception.code,code)

    def test_seeded_contradiction_and_negative_control(self):
        r=analyze(self.warrants,self.request,self.source_result)
        self.assertEqual(r['summary']['favorable_tensions'],1)
        self.assertEqual(r['summary']['declared_tensions'],1)
        self.assertEqual([x['comparison'] for x in r['findings']],['NO_DECLARED_TENSION','DECLARED_REQUIREMENT_TENSION'])
        self.assertTrue(any(x['signal']=='FAVORABLE_WITH_DECLARED_TECHNICAL_TENSION' for x in r['findings']))
        self.assertFalse(r['automatic_approval'])
        self.assertIn('NOT_DECIDED',render(r))

    def test_not_using_organization_policy(self):
        r=evaluate(self.request,BASE_CASE/'source.pptx',read_json(BASE_CASE/'assessment.json'),technical_warrants=self.warrants)
        self.assertNotIn('organization_governance',r)
        self.assertEqual(r['technical_warrants']['summary']['favorable_tensions'],1)
        self.assertEqual(r['candidate'],self.source_result['candidate'])
        self.assertEqual(r['matrix'],self.source_result['matrix'])
        self.assertEqual(r['architectural_validity'],'NOT_DECIDED')

    def test_absence_of_warrants_preserves_previous_result(self):
        self.assertNotIn('technical_warrants',self.source_result)

    def test_scope_mismatch_does_not_create_false_tension(self):
        v=copy.deepcopy(self.warrants)
        v['checks'][0]['observed']['scope']['environment']='other-env'
        r=analyze(v,self.request,self.source_result)
        bad=next(x for x in r['findings'] if x['option_id']=='risky')
        self.assertEqual(bad['comparison'],'DIFFERENT_SCOPE_NOT_COMPARED')
        self.assertEqual(bad['signal'],None)

    def test_missing_fact_yields_unknown_not_violation(self):
        v=copy.deepcopy(self.warrants)
        v['checks'][0]['observed'].update({'state':'UNKNOWN','value':None,'claim_ids':[]})
        r=analyze(v,self.request,self.source_result)
        self.assertEqual(r['summary']['unknown_facts'],1)
        self.assertTrue(any(x['signal']=='FAVORABLE_WITH_UNRESOLVED_TECHNICAL_FACT' for x in r['findings']))
        self.assertEqual(r['summary']['declared_tensions'],0)

    def test_declared_only_not_a_verified_fact(self):
        r=analyze(self.warrants,self.request,self.source_result)
        self.assertTrue(all(x['source_assurance']=='DECLARED_ONLY_OR_EVIDENCE_UNVERIFIED' for x in r['findings']))

    def test_nonfavorable_tension_is_still_detected(self):
        value=copy.deepcopy(self.source_result)
        row=next(x for x in value['matrix'] if x['option_id']=='risky' and x['criterion_id']=='distribution')
        row['declared_assessment']='unfavorable'
        r=analyze(self.warrants,self.request,value)
        self.assertTrue(any(x['signal']=='DECLARED_TECHNICAL_TENSION' for x in r['findings']))

    def test_stale_decision_is_rejected(self):
        v=copy.deepcopy(self.warrants);v['decision_sha256']='0'*64
        self.error('WARRANT_STALE',check_warrants,v,self.request,self.source_result)

    def test_stale_assessment_is_rejected(self):
        v=copy.deepcopy(self.warrants);v['source_assessment_result_sha256']='0'*64
        self.error('WARRANT_STALE',check_warrants,v,self.request,self.source_result)

    def test_classification_is_enforced(self):
        v=copy.deepcopy(self.warrants);v['classification']='restricted'
        self.error('WARRANT_CLASSIFICATION',check_warrants,v,self.request,self.source_result)

    def test_unknown_requirement_is_rejected(self):
        v=copy.deepcopy(self.warrants);v['checks'][0]['requirement_id']='not-the-linked-requirement'
        self.error('WARRANT_REFERENCE',check_warrants,v,self.request,self.source_result)

    def test_unknown_option_is_rejected(self):
        v=copy.deepcopy(self.warrants);v['checks'][0]['option_id']='not-an-option'
        self.error('WARRANT_REFERENCE',check_warrants,v,self.request,self.source_result)

    def test_unknown_criterion_is_rejected(self):
        v=copy.deepcopy(self.warrants);v['checks'][0]['criterion_id']='not-a-criterion'
        self.error('WARRANT_REFERENCE',check_warrants,v,self.request,self.source_result)

    def test_duplicate_id_is_rejected(self):
        v=copy.deepcopy(self.warrants);v['checks'][1]['id']=v['checks'][0]['id']
        self.error('WARRANT_REFERENCE',check_warrants,v,self.request,self.source_result)

    def test_duplicate_condition_is_rejected(self):
        v=copy.deepcopy(self.warrants)
        x=copy.deepcopy(v['checks'][0]);x['id']='other-test';v['checks'].append(x)
        self.error('WARRANT_REFERENCE',check_warrants,v,self.request,self.source_result)

    def test_bad_evidence_cross_scope_is_rejected(self):
        v=copy.deepcopy(self.warrants);v['checks'][0]['observed']['claim_ids']=['monitor']
        self.error('WARRANT_EVIDENCE_SCOPE',check_warrants,v,self.request,self.source_result)

    def test_duplicate_evidence_reference_is_rejected(self):
        v=copy.deepcopy(self.warrants);v['checks'][0]['observed']['claim_ids']=['event','event']
        self.error('WARRANT_REFERENCE',check_warrants,v,self.request,self.source_result)

    def test_non_numeric_order_comparison_is_rejected(self):
        v=copy.deepcopy(self.warrants);v['checks'][0].update({'unit':'label','operator':'at_most','expected':'two'})
        v['checks'][0]['observed']['value']='three'
        self.error('WARRANT_OPERATOR',check_warrants,v,self.request,self.source_result)

    def test_string_observed_for_numeric_requirement_rejected(self):
        v=copy.deepcopy(self.warrants);v['checks'][0]['observed']['value']='three'
        self.error('WARRANT_VALUE',check_warrants,v,self.request,self.source_result)

    def test_boolean_is_not_a_count(self):
        v=copy.deepcopy(self.warrants);v['checks'][0]['observed']['value']=True
        self.error('WARRANT_VALUE',check_warrants,v,self.request,self.source_result)

    def test_negative_numeric_value_rejected(self):
        v=copy.deepcopy(self.warrants);v['checks'][0]['observed']['value']=-1
        self.error('WARRANT_VALUE',check_warrants,v,self.request,self.source_result)

    def test_unknown_with_value_rejected(self):
        v=copy.deepcopy(self.warrants);v['checks'][0]['observed']['state']='UNKNOWN'
        self.error('WARRANT_VALUE',check_warrants,v,self.request,self.source_result)

    def test_unknown_with_claims_rejected(self):
        v=copy.deepcopy(self.warrants);v['checks'][0]['observed'].update({'state':'UNKNOWN','value':None,'claim_ids':['event']})
        self.error('WARRANT_VALUE',check_warrants,v,self.request,self.source_result)

    def test_declared_without_value_rejected(self):
        v=copy.deepcopy(self.warrants);v['checks'][0]['observed']['value']=None
        self.error('WARRANT_VALUE',check_warrants,v,self.request,self.source_result)

    def test_unrecognized_approval_assurance_rejected(self):
        v=copy.deepcopy(self.warrants);v['assurance']='INDEPENDENTLY_APPROVED'
        self.error('CONTRACT_INVALID',check_warrants,v,self.request,self.source_result)

    def test_benchmark_six_domains_and_controls(self):
        r=evaluate_corpus(CORPUS,BASELINE,BASE,TECH)
        self.assertEqual(r['seeded_tensions_detected'],6)
        self.assertEqual(r['negative_controls_spared'],6)
        self.assertEqual(r['independent_expert_reviews'],0)
        self.assertEqual(r['real_world_false_positive_rate'],'NOT_MEASURED')
        self.assertEqual(r['software_check'],'MATCH')

    def test_benchmark_stale_manifest_rejected(self):
        v=copy.deepcopy(CORPUS);v['baseline_manifest_sha256']='0'*64
        self.error('TECH_BENCH_STALE',check_manifest,v,BASELINE)

    def test_benchmark_missing_case_rejected(self):
        v=copy.deepcopy(CORPUS);v['cases'].pop()
        self.error('TECH_BENCH_CASES',check_manifest,v,BASELINE)

    def test_benchmark_cannot_claim_expert_reviews(self):
        v=copy.deepcopy(CORPUS);v['independent_expert_reviews']='DONE'
        self.error('CONTRACT_INVALID',check_manifest,v,BASELINE)

    def test_benchmark_path_traversal_rejected(self):
        v=copy.deepcopy(CORPUS);v['cases'][0]['directory']='../private'
        self.error('BENCHMARK_PATH',evaluate_corpus,v,BASELINE,BASE,TECH)

    def test_benchmark_pinned_source_digest_rejected(self):
        v=copy.deepcopy(CORPUS);v['cases'][0]['warrants_sha256']='0'*64
        self.error('BENCHMARK_TAMPERED',evaluate_corpus,v,BASELINE,BASE,TECH)

    def test_cli_writes_technical_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            t=Path(tmp)/'report'
            r=run(CASE/'decision.json',BASE_CASE/'source.pptx',BASE_CASE/'assessment.json',t,
                  technical_warrants_file=CASE/'warrants.json')
            self.assertTrue((t/'TECHNICAL-WARRANTS.md').is_file())
            self.assertIn('technical_warrants',read_json(t/'result.json'))
            self.assertIn('NOT_DECIDED',(t/'TECHNICAL-WARRANTS.md').read_text(encoding='utf-8'))
            self.assertNotEqual(r['human_approval'],'APPROVED')

    def test_cli_benchmark_and_template(self):
        with tempfile.TemporaryDirectory() as tmp:
            t=Path(tmp)/'bm'
            run=subprocess.run([sys.executable,'-m','iaf','benchmark-technical','--corpus',str(TECH/'manifest.json'),
                                '--benchmark',str(BASE/'manifest.json'),'--output',str(t)],
                               text=True,capture_output=True,cwd=ROOT,timeout=50, encoding='utf-8')
            self.assertEqual(run.returncode,0,run.stderr)
            self.assertTrue((t/'TECHNICAL-BENCHMARK.md').is_file())
            template=read_json(t/'EXPERT-REVIEW-TEMPLATE.json')
            self.assertEqual(template['reviews'],[])
            self.assertNotIn('expert_comparison',read_json(t/'result.json'))


class TechnicalExpertReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bench=evaluate_corpus(CORPUS,BASELINE,BASE,TECH)

    def error(self,code,labels):
        with self.assertRaises(FrameworkError) as e:
            compare(labels,self.bench)
        self.assertEqual(e.exception.code,code)

    def test_no_real_reviews_means_no_accuracy_claim(self):
        labels=blank_template(self.bench)
        result=compare(labels,self.bench)
        self.assertIsNone(result['contingency_vs_self_declared_consensus'])
        self.assertEqual(result['insufficient_review_checks'],12)
        self.assertEqual(result['independent_architecture_accuracy'],'NOT_ESTABLISHED')

    def test_two_consistent_self_declared_reviews(self):
        labels=blank_template(self.bench)
        row=self.bench['cases'][0]
        for reviewer in ('pseudonym-one','pseudonym-two'):
            labels['reviews'].append({'case_id':row['case_id'],'check_id':row['checks'][0]['check_id'],
                                      'reviewer_id':reviewer,'reviewed_on':'2026-11-07',
                                      'judgment':'TENSION' if row['checks'][0]['flagged'] else 'NO_TENSION',
                                      'rationale':'The declared values are compared within the same synthetic scope.'})
        result=compare(labels,self.bench)
        self.assertEqual(result['self_declared_consensus_checks'],1)
        self.assertEqual(result['insufficient_review_checks'],11)
        self.assertIn('NOT ESTABLISHED',render_experts(result))

    def test_disagreement_not_automatically_adjudicated(self):
        labels=blank_template(self.bench);row=self.bench['cases'][0]
        for reviewer,j in [('pseudonym-one','TENSION'),('pseudonym-two','NO_TENSION')]:
            labels['reviews'].append({'case_id':row['case_id'],'check_id':row['checks'][0]['check_id'],
                                      'reviewer_id':reviewer,'reviewed_on':'2026-11-07',
                                      'judgment':j,'rationale':'The synthetic scenario should be checked against project constraints.'})
        result=compare(labels,self.bench)
        self.assertEqual(result['reviewer_disagreement_checks'],1)
        self.assertEqual(result['self_declared_consensus_checks'],0)

    def test_duplicate_reviewer_cannot_vote_twice(self):
        labels=blank_template(self.bench);row=self.bench['cases'][0]
        entry={'case_id':row['case_id'],'check_id':row['checks'][0]['check_id'],
               'reviewer_id':'same-person','reviewed_on':'2026-11-07','judgment':'TENSION',
               'rationale':'The linked condition has a declared mismatch in this synthetic case.'}
        labels['reviews']=[entry,copy.deepcopy(entry)]
        self.error('EXPERT_DUPLICATE',labels)

    def test_wrong_corpus_hash_rejected(self):
        labels=blank_template(self.bench);labels['corpus_sha256']='0'*64
        self.error('EXPERT_STALE',labels)

    def test_unknown_case_rejected(self):
        labels=blank_template(self.bench)
        labels['reviews']=[{'case_id':'fake','check_id':'risky-ack_deadline','reviewer_id':'someone',
                            'reviewed_on':'2026-11-07','judgment':'TENSION',
                            'rationale':'The synthetically declared requirement might be incompatible.'}]
        self.error('EXPERT_REFERENCE',labels)

    def test_bad_date_rejected(self):
        labels=blank_template(self.bench);row=self.bench['cases'][0]
        labels['reviews']=[{'case_id':row['case_id'],'check_id':row['checks'][0]['check_id'],
                            'reviewer_id':'someone','reviewed_on':'2026-19-55','judgment':'TENSION',
                            'rationale':'The synthetically declared requirement might be incompatible.'}]
        self.error('EXPERT_DATE',labels)

    def test_short_rationale_rejected(self):
        labels=blank_template(self.bench);row=self.bench['cases'][0]
        labels['reviews']=[{'case_id':row['case_id'],'check_id':row['checks'][0]['check_id'],
                            'reviewer_id':'someone','reviewed_on':'2026-11-07','judgment':'TENSION','rationale':'short'}]
        self.error('EXPERT_RATIONALE',labels)

    def test_unverified_assurance_cannot_be_promoted(self):
        labels=blank_template(self.bench);labels['assurance']='REVIEWERS_VERIFIED_INDEPENDENT'
        self.error('CONTRACT_INVALID',labels)


if __name__=='__main__':unittest.main()
