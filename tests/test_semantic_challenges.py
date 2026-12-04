"""v1.16: only bounded, declared semantic contradictions—not a truth oracle."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from iaf.decision_evaluation import evaluate, run
from iaf.model import FrameworkError, digest, read_json
from iaf.semantic_benchmark import evaluate_corpus, validate_manifest
from iaf.semantic_challenges import analyze, check_bridge, render

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'examples/architecture_benchmark'
SPEC=ROOT/'examples/semantic_challenges'
BASELINE=read_json(BASE/'manifest.json')
CORPUS=read_json(SPEC/'manifest.json')
PACK=read_json(BASE/'organization-pack.json')
CASE=BASE/'cases'/'02-event-fanout'
# Case dirs in pinned manifest need not correspond to case IDs.
CASE=BASE/next(x['directory'] for x in BASELINE['cases'] if x['id']=='event-fanout')
BRIDGE=read_json(SPEC/'cases/event-fanout.json')


def event_inputs():
    return (read_json(CASE/'decision.json'),read_json(CASE/'assessment.json'),
            read_json(CASE/'organization-context.json'))


def review(request=None, assessment=None, org=None, bridge=None, pack=None):
    orig_request,orig_assessment,orig_org=event_inputs()
    return evaluate(request or orig_request,CASE/'source.pptx',assessment or orig_assessment,
                    organization_pack=pack or PACK,
                    organization_context=org or orig_org,
                    organization_source_root=BASE,
                    semantic_bridge=bridge or BRIDGE)


class SemanticChallengeTests(unittest.TestCase):
    def error(self, code, fn, *args):
        with self.assertRaises(FrameworkError) as e:
            fn(*args)
        self.assertEqual(e.exception.code,code)

    def test_baseline_not_automatically_confirmed(self):
        r=review();s=r['semantic_challenges']
        self.assertEqual(s['architectural_validity'],'NOT_DECIDED')
        self.assertEqual(s['independent_semantic_accuracy'],'NOT_MEASURED')
        self.assertFalse(s['automatic_approval'])
        self.assertEqual(s['summary']['potential_rating_contradictions'],0)
        self.assertEqual(r['matrix'][0]['semantic_validity'],'NOT_VERIFIED')

    def test_mutated_favorable_vs_policy_is_flagged(self):
        request,assessment,org=event_inputs()
        req=copy.deepcopy(request)
        rating=next(x for x in req['options']['alternatives'][0]['assessments'] if x['criterion_id']=='distribution')
        rating['assessment']='favorable'
        org['decision_sha256']=digest(req)
        bridge=copy.deepcopy(BRIDGE);bridge['decision_sha256']=digest(req)
        result=review(req,assessment,org,bridge)
        findings=[x for x in result['semantic_challenges']['signals'] if x['signal']=='FAVORABLE_VS_DECLARED_MANDATORY_VIOLATION']
        self.assertEqual(len(findings),1)
        self.assertEqual((findings[0]['option_id'],findings[0]['criterion_id'],findings[0]['policy_ids']),('risky','distribution',['P-FANOUT']))
        self.assertEqual(result['architectural_validity'],'NOT_DECIDED')
        self.assertIn('No candidate selected or approved',render(result['semantic_challenges']))

    def test_stale_policy_bridge_rejected(self):
        request,_,_=event_inputs();b=copy.deepcopy(BRIDGE)
        b['organization_pack_sha256']='0'*64
        self.error('SEMANTIC_STALE',check_bridge,b,request,review())

    def test_stale_decision_bridge_rejected(self):
        request,_,_=event_inputs();b=copy.deepcopy(BRIDGE)
        b['decision_sha256']='0'*64
        self.error('SEMANTIC_STALE',check_bridge,b,request,review())

    def test_unknown_policy_fails(self):
        request,_,_=event_inputs();b=copy.deepcopy(BRIDGE)
        b['mappings'][0]['policy_id']='UNKNOWN'
        self.error('SEMANTIC_REFERENCE',check_bridge,b,request,review())

    def test_unknown_criterion_fails(self):
        request,_,_=event_inputs();b=copy.deepcopy(BRIDGE)
        b['mappings'][0]['criterion_ids']=['NOT-CRITERION']
        self.error('SEMANTIC_REFERENCE',check_bridge,b,request,review())

    def test_duplicate_mapping_fails(self):
        request,_,_=event_inputs();b=copy.deepcopy(BRIDGE)
        b['mappings'].append(copy.deepcopy(b['mappings'][0]))
        self.error('SEMANTIC_REFERENCE',check_bridge,b,request,review())

    def test_duplicate_criteria_fails(self):
        request,_,_=event_inputs();b=copy.deepcopy(BRIDGE)
        b['mappings'][0]['criterion_ids']=['distribution','distribution']
        self.error('SEMANTIC_REFERENCE',check_bridge,b,request,review())

    def test_mandatory_to_tradeoff_rejected(self):
        request,_,_=event_inputs();b=copy.deepcopy(BRIDGE)
        b['mappings'][0]['criterion_ids']=['visibility']
        self.error('SEMANTIC_IMPORTANCE',check_bridge,b,request,review())

    def test_unknown_approval_claim_rejected(self):
        request,_,_=event_inputs();b=copy.deepcopy(BRIDGE)
        b['review_status']='APPROVED'
        with self.assertRaises(FrameworkError):
            check_bridge(b,request,review())

    def test_classification_boundary_rejected(self):
        request,_,_=event_inputs();b=copy.deepcopy(BRIDGE)
        b['classification']='restricted'
        self.error('SEMANTIC_CLASSIFICATION',check_bridge,b,request,review())

    def test_unmapped_policy_is_not_cleared_silently(self):
        request,_,_=event_inputs();b=copy.deepcopy(BRIDGE)
        # Another in-pack policy, active for a different scope; still mapped but
        # the applicable fan-out policy is no longer mapped.
        b['mappings'][0]['policy_id']='P-ERP'
        result=review(bridge=b)
        unmapped=[x for x in result['semantic_challenges']['signals'] if x['signal']=='UNMAPPED_MANDATORY_OBLIGATION']
        self.assertTrue(any(x['policy_ids']==['P-FANOUT'] for x in unmapped))

    def test_proposed_policy_is_not_enforced(self):
        r=review()
        self.assertFalse(any('P-PROPOSED' in x['policy_ids'] for x in r['semantic_challenges']['signals']))

    def test_no_semantic_bridge_preserves_v115_result(self):
        r=review()
        a,o,g=event_inputs()
        baseline=evaluate(a,CASE/'source.pptx',o,organization_pack=PACK,organization_context=g,organization_source_root=BASE)
        self.assertNotIn('semantic_challenges',baseline)
        self.assertEqual(r['source'],baseline['source'])
        self.assertEqual(r['matrix'],baseline['matrix'])

    def test_missing_pinned_policy_snapshot_is_not_certified(self):
        request,assessment,org=event_inputs()
        changed=copy.deepcopy(request)
        next(x for x in changed['options']['alternatives'][0]['assessments']
             if x['criterion_id']=='distribution')['assessment']='favorable'
        org['decision_sha256']=digest(changed)
        bridge=copy.deepcopy(BRIDGE);bridge['decision_sha256']=digest(changed)
        r=evaluate(changed,CASE/'source.pptx',assessment,organization_pack=PACK,
                   organization_context=org,semantic_bridge=bridge)
        self.assertTrue(any(x['signal']=='FAVORABLE_WITH_UNVERIFIED_POLICY_SOURCE'
                            for x in r['semantic_challenges']['signals']))
        self.assertEqual(r['architectural_validity'],'NOT_DECIDED')

    def test_favorable_without_valid_documentary_basis_is_flagged(self):
        result=review()
        # Test a transformation of a semantic analysis result; source review never
        # promotes a quote to factual interpretation.
        modified=copy.deepcopy(result)
        row=next(x for x in modified['matrix'] if x['option_id']=='risky' and x['criterion_id']=='distribution')
        row['declared_assessment']='favorable'
        row['evidence_status']='DIVERGENT_DECLARATIONS'
        request,_,_=event_inputs()
        assessment=analyze(BRIDGE,request,modified)
        self.assertTrue(any(x['signal']=='FAVORABLE_WITH_DIVERGENT_DECLARATIONS'
                            for x in assessment['signals']))
        self.assertEqual(assessment['architectural_validity'],'NOT_DECIDED')

    def test_unverified_policy_and_documentary_gap_do_not_count_as_approval(self):
        result=review()
        request,_,_=event_inputs()
        modified=copy.deepcopy(result)
        row=next(x for x in modified['matrix'] if x['option_id']=='guarded' and x['criterion_id']=='ordering')
        row['declared_assessment']='favorable'
        row['evidence_status']='EVIDENCE_GAP'
        checks=analyze(BRIDGE,request,modified)
        self.assertTrue(any(x['signal']=='FAVORABLE_WITH_INSUFFICIENT_EVIDENCE' for x in checks['signals']))
        self.assertFalse(checks['automatic_approval'])

    def test_replay_is_deterministic(self):
        self.assertEqual(review(),review())

    def test_no_org_context_fails(self):
        a,o,_=event_inputs()
        self.error('SEMANTIC_GOVERNANCE',analyze,BRIDGE,a,evaluate(a,CASE/'source.pptx',o))

    def test_cli_emits_separate_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            result=run(CASE/'decision.json',CASE/'source.pptx',CASE/'assessment.json',str(Path(tmp)/'out'),
                organization_pack_file=BASE/'organization-pack.json',
                organization_context_file=CASE/'organization-context.json',
                organization_source_root=BASE,semantic_bridge_file=SPEC/'cases/event-fanout.json')
            self.assertEqual(result['status'], 'REVISION_REQUIRED')
            self.assertIn('semantic_challenges', read_json(Path(tmp)/'out'/'result.json'))
            self.assertTrue((Path(tmp)/'out'/'SEMANTIC-CHALLENGES.md').is_file())

    def test_corpus_has_six_authored_cases(self):
        r=evaluate_corpus(CORPUS,BASELINE,BASE,SPEC)
        self.assertEqual(r['software_matches'],6)
        self.assertEqual(r['mutations_detected'],6)
        self.assertEqual(r['unrelated_criteria_preserved'],6)
        self.assertEqual(r['independent_semantic_accuracy'],'NOT_MEASURED')

    def test_corpus_does_not_claim_independent_reviews(self):
        r=evaluate_corpus(CORPUS,BASELINE,BASE,SPEC)
        self.assertEqual(r['independent_expert_reviews'],0)
        self.assertEqual(r['architectural_validity'],'NOT_DECIDED')

    def test_corpus_manifest_staleness(self):
        m=copy.deepcopy(CORPUS);m['benchmark_manifest_sha256']='0'*64
        self.error('SEMANTIC_CORPUS_STALE',validate_manifest,m,BASELINE)

    def test_corpus_case_must_cover_all_baseline_cases(self):
        m=copy.deepcopy(CORPUS);m['cases'].pop()
        self.error('SEMANTIC_CORPUS_CASES',validate_manifest,m,BASELINE)

    def test_corpus_cannot_claim_expert_reviews(self):
        m=copy.deepcopy(CORPUS);m['independent_expert_reviews']=1
        with self.assertRaises(FrameworkError):
            validate_manifest(m,BASELINE)

    def test_corpus_rejects_unknown_test_oracle(self):
        m=copy.deepcopy(CORPUS);m['cases'][0]['expected_signal']='ARCHITECTURE_APPROVED'
        with self.assertRaises(FrameworkError):
            validate_manifest(m,BASELINE)

    def test_bridge_path_traversal_is_rejected(self):
        m=copy.deepcopy(CORPUS);m['cases'][0]['bridge_path']='../x.json'
        self.error('BENCHMARK_PATH',evaluate_corpus,m,BASELINE,BASE,SPEC)

    def test_corpus_bridge_integrity_checked(self):
        m=copy.deepcopy(CORPUS);m['cases'][0]['bridge_sha256']='0'*64
        self.error('BENCHMARK_TAMPERED',evaluate_corpus,m,BASELINE,BASE,SPEC)

    def test_corpus_inputs_integrity_checked(self):
        m=copy.deepcopy(BASELINE);m['cases'][0]['inputs']['decision.json']='0'*64
        # Re-pin the modified manifest hash so the corpus gate reaches file verification.
        s=copy.deepcopy(CORPUS);s['benchmark_manifest_sha256']=digest(m)
        self.error('BENCHMARK_TAMPERED',evaluate_corpus,s,m,BASE,SPEC)

    def test_cli_benchmark_smoke(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'out'
            p=subprocess.run([sys.executable,'-m','iaf','benchmark-semantic','--corpus',str(SPEC/'manifest.json'),
                '--benchmark',str(BASE/'manifest.json'),'--output',str(target)],
                cwd=ROOT,text=True,capture_output=True,timeout=40, encoding='utf-8')
            self.assertEqual(p.returncode,0,p.stderr)
            data=json.loads(p.stdout)
            self.assertEqual(data['software_matches'],6)
            self.assertTrue((target/'SEMANTIC-BENCHMARK.md').is_file())


if __name__ == '__main__':
    unittest.main()
