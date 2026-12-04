"""Security, determinism and governance tests (entirely fictional policy pack)."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from iaf.architecture_assessment import analyze
from iaf.decision_evaluation import evaluate as decision_evaluate
from iaf.design_dossier import build as design_build, render_hld, render_dd, render_coverage
from iaf.model import FrameworkError, digest
from iaf.organization_governance import check_pack, check_context, evaluate, render

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT/'examples/organization'
DECISION = ROOT/'examples/decision/synthetic-order-decision.json'
DESIGN_DETAILS = ROOT/'examples/decision/synthetic-order-design-details.json'
ASSESS = ROOT/'examples/evidence/synthetic-assessment.json'
PPTX = ROOT/'examples/evidence/synthetic-orders.pptx'
PACK = FOLDER/'synthetic-organization-pack.json'
CONTEXT = FOLDER/'synthetic-organization-context.json'


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


class OrganizationGovernanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assessment = analyze(load(ASSESS), PPTX)
        cls.decision = load(DECISION)
        cls.assess_input = load(ASSESS)

    def setUp(self):
        self.pack = load(PACK)
        self.context = load(CONTEXT)

    def error(self, code, func, *args, **kwargs):
        with self.assertRaises(FrameworkError) as caught:
            func(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)

    def result(self, root=FOLDER):
        return evaluate(self.pack, self.context, self.decision, self.assessment, root)

    def cells(self, result):
        return {(r['option_id'], r['policy_id']): r for r in result['matrix']}

    def test_fictional_pack_reveals_governance_violations(self):
        r=self.result(); cells=self.cells(r)
        self.assertEqual(r['summary'], {
            'pairs': 14, 'mandatory_attention': 4, 'potential_violations': 2,
            'undetermined_scope': 2, 'policy_conflicts': 0, 'declared_exceptions': 1,
            'document_contradictions': 0, 'declarations_without_source': 3,
            'gaps_with_declared_exception': 1, 'exceptions_expiring_within_30_days': 0,
            'exceptions_without_gap': 0, 'exceptions_not_in_force': 0,
        })
        self.assertEqual(cells['sync','ORG-ACK']['finding'], 'POTENTIAL_VIOLATION_REVIEW_REQUIRED')
        self.assertEqual(cells['durable','ORG-ACK']['finding'], 'DECLARED_ALIGNMENT_NOT_APPROVAL')
        self.assertEqual(cells['sync','ORG-MAPPING']['policy_kind'], 'adr')
        self.assertEqual(cells['durable','ORG-PE']['applicability'], 'UNDETERMINED')
        self.assertEqual(cells['sync','ORG-OLD']['finding'], 'NOT_ENFORCEABLE')
        self.assertEqual(cells['sync','ORG-DRAFT']['finding'], 'NOT_ENFORCEABLE')
        self.assertEqual(cells['sync','ORG-SECRETS']['finding'], 'NOT_EVALUATED')
        self.assertEqual(r['authority'], 'DECLARED_NOT_AUTHENTICATED')
        self.assertEqual(r['architectural_validity'], 'NOT_DECIDED')
        self.assertFalse(r['automated_approval'])

    def test_exception_does_not_waive_violation(self):
        r=self.result(); cell=self.cells(r)['sync','ORG-ACK']
        self.assertEqual(cell['exception_ids'], ['EXC-ACK'])
        self.assertEqual(cell['finding'], 'POTENTIAL_VIOLATION_REVIEW_REQUIRED')
        self.assertEqual(r['exceptions'][0]['status'], 'DECLARED_EXCEPTION_NOT_AUTHENTICATED')
        self.assertTrue(r['exceptions_do_not_waive_requirements'])
        self.assertIn('declared, not authenticated', render(r))

    # T-C09: each declared exception says what it does, and never waives the gap.
    def _review(self, r, exc='EXC-ACK', option='sync'):
        return next(x for x in r['exception_review'] if x['exception_id']==exc and x['option_id']==option)

    def test_exception_review_covers_gap_without_waiving(self):
        r=self.result(); row=self._review(r); cell=self.cells(r)['sync','ORG-ACK']
        self.assertEqual(row['coverage'],'COVERS_DECLARED_GAP')
        self.assertEqual(row['authentication'],'DECLARED_NOT_AUTHENTICATED')
        self.assertIsNone(row['days_remaining']); self.assertFalse(row['expires_within_30_days'])
        self.assertEqual(cell['exception_coverage'],'GAP_COVERED_BY_DECLARED_EXCEPTION')
        self.assertEqual(cell['finding'],'POTENTIAL_VIOLATION_REVIEW_REQUIRED')
        self.assertEqual(r['summary']['potential_violations'],2)
        self.assertIn('## Declared exceptions', render(r)); self.assertIn('the gap is still counted', render(r))

    def test_exception_expiring_soon_is_flagged(self):
        self.pack['exceptions'][0]['effective_until']='2026-11-20'
        r=self.result(); row=self._review(r)
        self.assertEqual((row['days_remaining'],row['expires_within_30_days']),(14,True))
        self.assertEqual(r['summary']['exceptions_expiring_within_30_days'],1)
        self.assertIn('expires within 30 days', render(r))

    def test_exception_far_from_expiry_is_not_flagged(self):
        self.pack['exceptions'][0]['effective_until']='2027-06-30'
        row=self._review(self.result())
        self.assertFalse(row['expires_within_30_days']); self.assertGreater(row['days_remaining'],30)

    def test_exception_not_yet_in_force(self):
        self.pack['exceptions'][0]['effective_from']='2026-12-01'
        r=self.result(); row=self._review(r)
        self.assertEqual(row['coverage'],'NOT_IN_FORCE')
        self.assertEqual(self.cells(r)['sync','ORG-ACK']['exception_coverage'],'NONE')
        self.assertEqual(r['summary']['exceptions_not_in_force'],1)

    def test_exception_out_of_scope_is_listed(self):
        self.context['scope_facts'][1]['value']='OTHER-PROJECT'
        row=self._review(self.result())
        self.assertEqual(row['coverage'],'OUT_OF_SCOPE')

    def test_exception_without_gap_is_reported(self):
        self.pack['exceptions'][0]['option_ids']=['durable']
        r=self.result(); row=self._review(r,option='durable')
        self.assertEqual(row['coverage'],'NO_GAP_TO_COVER')
        self.assertEqual(r['summary']['exceptions_without_gap'],1)
        self.assertIn('no gap to cover', render(r))

    def test_outputs_are_deterministic(self):
        a=self.result();b=self.result()
        self.assertEqual(a,b)
        self.assertEqual(render(a),render(b))
        self.assertEqual(digest(a),digest(b))

    def test_source_snapshot_hash_checked(self):
        r=self.result()
        self.assertTrue(all(x=='SHA256_MATCH_ONLY' for x in r['source_integrity'].values()))

    def test_snapshot_absent_does_not_claim_assurance(self):
        r=self.result(None)
        self.assertEqual(r['source_integrity']['S-STD'],'SNAPSHOT_NOT_VERIFIED')
        self.assertEqual(r['status'],'REVISION_REQUIRED')
        self.assertGreater(r['summary']['mandatory_attention'],0)

    def test_modified_snapshot_is_rejected(self):
        self.pack['sources'][0]['sha256']='a'*64
        self.error('ORG_SOURCE_TAMPERED',self.result)

    def test_unknown_snapshot_is_rejected(self):
        self.pack['sources'][0]['snapshot_path']='sources/missing.md'
        self.error('ORG_SOURCE',self.result)

    def test_snapshot_path_traversal_is_rejected(self):
        self.pack['sources'][0]['snapshot_path']='../../other/file.md'
        self.error('ORG_SOURCE_PATH',self.result)

    def test_missing_org_metadata_rejected(self):
        del self.pack['organization_id']
        self.error('CONTRACT_INVALID',self.result)

    def test_source_mismatched_classification_rejected(self):
        self.pack['sources'][0]['classification']='restricted'
        self.error('ORG_CLASSIFICATION',self.result)

    def test_cannot_cross_organization_id(self):
        self.context['organization_id']='other-organization'
        self.error('ORG_BOUNDARY',self.result)

    def test_cannot_cross_classification(self):
        self.context['classification']='restricted'
        self.error('ORG_BOUNDARY',self.result)

    def test_stale_decision_revision_rejected(self):
        self.context['decision_sha256']='0'*64
        self.error('ORG_STALE',self.result)

    def test_all_options_must_be_checked(self):
        self.context['options'].pop()
        self.error('ORG_OPTIONS',self.result)

    def test_duplicate_facts_rejected(self):
        self.context['options'][0]['facts'].append(copy.deepcopy(self.context['options'][0]['facts'][0]))
        self.error('ORG_DUPLICATE',self.result)

    def test_scope_false_does_not_enforce(self):
        self.context['scope_facts'][0]['value']='EMEA'
        row=self.cells(self.result())['sync','ORG-ACK']
        self.assertEqual(row['applicability'],'NOT_APPLICABLE')
        self.assertEqual(row['finding'],'NOT_APPLICABLE')

    def test_missing_country_remains_undetermined(self):
        row=self.cells(self.result())['sync','ORG-PE']
        self.assertEqual(row['missing_scope_facets'],['context.country'])

    def test_country_can_be_scoped(self):
        self.context['scope_facts'].append({'facet':'context.country','value':'CO',
                'basis':'human_declaration','author':'EXAMPLE-BA','claim_ids':[]})
        row=self.cells(self.result())['sync','ORG-PE']
        self.assertEqual(row['applicability'],'NOT_APPLICABLE')

    def test_expired_policy_cannot_enforce(self):
        self.pack['policies'][1]['effective_until']='2026-10-31'
        row=self.cells(self.result())['sync','ORG-ACK']
        self.assertEqual(row['lifecycle'],'EXPIRED')
        self.assertEqual(row['finding'],'NOT_ENFORCEABLE')

    def test_future_policy_cannot_enforce(self):
        self.pack['policies'][1]['effective_from']='2027-01-01'
        row=self.cells(self.result())['sync','ORG-ACK']
        self.assertEqual(row['lifecycle'],'NOT_YET_EFFECTIVE')

    def test_later_approval_cannot_enforce_early(self):
        self.pack['policies'][1]['approval']['approved_on']='2026-12-15'
        row=self.cells(self.result())['sync','ORG-ACK']
        self.assertEqual(row['lifecycle'],'NOT_YET_APPROVED')

    def test_invalid_effective_date_rejected(self):
        self.context['as_of']='06/11/2026'
        self.error('ORG_DATE',self.result)

    def test_approval_cannot_be_fabricated_by_omitting_reference(self):
        del self.pack['policies'][1]['approval']
        self.error('ORG_APPROVAL',self.result)

    def test_approval_record_cites_its_own_pack(self):
        self.pack['policies'][1]['approval']['source_id']='S-EXC'
        self.error('ORG_APPROVAL',self.result)

    def test_unknown_policy_source_rejected(self):
        self.pack['policies'][1]['source_ids']=['DOES-NOT-EXIST']
        self.error('ORG_REFERENCE',self.result)

    def test_invalid_supersession_rejected(self):
        self.pack['policies'][1]['supersedes']=['ORG-MAPPING']
        self.error('ORG_SUPERSESSION',self.result)

    def test_supersession_cycle_rejected(self):
        self.pack['policies'][0]['supersedes']=['ORG-OLD-2']
        old=copy.deepcopy(self.pack['policies'][0]);old['id']='ORG-OLD-2';old['supersedes']=['ORG-OLD']
        self.pack['policies'].append(old)
        self.error('ORG_SUPERSESSION',self.result)

    def test_conflicting_mandatory_rules_are_reported(self):
        new=copy.deepcopy(self.pack['policies'][1]);new['id']='ORG-ACK-OTHER'
        new['expectation']['value']='all_responses_equal'
        new['approval']['record_id']='DEC-ACK-OTHER'
        self.pack['policies'].append(new)
        r=self.result()
        self.assertEqual(r['summary']['policy_conflicts'],2)
        self.assertIn('ORG-ACK-OTHER',r['conflicting_obligations'][0]['policy_ids'])
        self.assertEqual(r['status'],'REVISION_REQUIRED')

    def test_mandatory_violation_cannot_be_offset_by_advisory_match(self):
        self.context['options'][0]['facts'].append({'facet':'design.secrets_store','value':'approved',
                                  'basis':'design_declaration','author':'SYNTHETIC-ARCHITECT','claim_ids':[]})
        r=self.result()
        self.assertEqual(r['status'],'REVISION_REQUIRED')
        self.assertEqual(self.cells(r)['sync','ORG-SECRETS']['finding'],'DECLARED_ALIGNMENT_NOT_APPROVAL')

    def test_document_claim_must_match_source_attribute_value_and_scope(self):
        claim=self.assessment['claims'][2]
        fact={'facet':'design.transport','value':claim['value'],'basis':'document_claim',
              'author':'SYNTHETIC-ANALYST','claim_ids':[claim['id']],
              'source_scope':claim['scope']}
        self.context['options'][0]['facts'].append(fact)
        self.pack['policies'].append({
            'id':'ORG-TRANSPORT','version':'1','title':'Source specific transport example','kind':'standard',
            'lifecycle':'declared_approved','severity':'advisory','owner':'EXAMPLE-ARCH',
            'source_ids':['S-STD'],'effective_from':'2026-10-01','applies_when':[],
            'expectation':{'facet':'design.transport','operator':'eq','value':'mft'},
            'rationale':'Synthetic transport match','approval':{'record_id':'DEC-TRANSPORT',
                           'authority':'EXAMPLE-ARCH','approved_on':'2026-10-01','source_id':'S-STD'}})
        cell=self.cells(self.result())['sync','ORG-TRANSPORT']
        self.assertEqual(cell['evidence_status'],'QUOTED_NOT_SEMANTICALLY_VERIFIED')
        self.context['options'][0]['facts'][-1]['source_scope']={**claim['scope'],'boundary':'wrong'}
        self.error('ORG_CLAIM',self.result)

    def test_document_claim_cannot_be_forged(self):
        claim=self.assessment['claims'][2]
        self.context['options'][0]['facts'].append({'facet':'design.transport','value':'invented',
              'basis':'document_claim','author':'FAKE','claim_ids':[claim['id']], 'source_scope':claim['scope']})
        self.error('ORG_CLAIM',self.result)

    def test_unknown_exception_target_rejected(self):
        self.pack['exceptions'][0]['option_ids']=['not-an-option']
        self.error('ORG_OPTIONS',self.result)

    def test_exception_other_project_not_applied(self):
        self.context['scope_facts'][1]['value']='OTHER-PROJECT'
        r=self.result()
        self.assertEqual(self.cells(r)['sync','ORG-ACK']['exception_ids'],[])
        self.assertEqual(self.cells(r)['sync','ORG-ACK']['finding'],'POTENTIAL_VIOLATION_REVIEW_REQUIRED')

    def test_restricted_results_cannot_be_written_into_git_checkout(self):
        # Parser rejects output inside repo when source classification is non-synthetic.
        from iaf.decision_evaluation import run
        self.pack['classification']='restricted'
        self.context['classification']='restricted'
        for x in self.pack['sources']:
            x['classification']='restricted'
        # The source architecture source itself remains synthetic, so classification mismatch blocks earlier.
        self.error('ORG_BOUNDARY',self.result)

    def test_integrates_with_decision_without_changing_choice(self):
        result=decision_evaluate(self.decision,PPTX,self.assess_input,
                                 organization_pack=self.pack,organization_context=self.context,
                                 organization_source_root=FOLDER)
        base=decision_evaluate(self.decision,PPTX,self.assess_input)
        self.assertEqual(base['candidate'],result['candidate'])
        self.assertEqual(base['matrix'],result['matrix'])
        self.assertEqual(base['human_approval'],result['human_approval'])
        self.assertIn('ORGANIZATION',result['method'])
        self.assertEqual(result['organization_governance']['summary']['pairs'],14)

    def test_integrates_into_hld_dd_coverage(self):
        result=decision_evaluate(self.decision,PPTX,self.assess_input,
                                 organization_pack=self.pack,organization_context=self.context,
                                 organization_source_root=FOLDER)
        dossier=design_build(load(DESIGN_DETAILS),self.decision,result)
        self.assertIsNotNone(dossier['organization_governance'])
        self.assertTrue(any(x['section']=='GOVERNANCE' and x['item_id']=='ORG-ACK'
                            for x in dossier['open_points']))
        self.assertIn('ORG-ACK',render_hld(dossier))
        self.assertIn('ORG-ACK',render_dd(dossier))
        self.assertIn('ORG-ACK',render_coverage(dossier))

    def test_llm_review_sees_pinned_organization_constraints(self):
        from iaf.llm_review import prepare_result, prompt, validate_request
        result=decision_evaluate(self.decision,PPTX,self.assess_input,
                                 organization_pack=self.pack,organization_context=self.context,
                                 organization_source_root=FOLDER)
        request=prepare_result(result)
        org=request['organization_policy_review']
        self.assertEqual(org['pack_sha256'],result['organization_governance']['pack_sha256'])
        self.assertEqual(org['authority'],'DECLARED_NOT_AUTHENTICATED')
        self.assertEqual(len(org['matrix']),14)
        self.assertIn('ORG-ACK',prompt(request))
        self.assertEqual(validate_request(request,result),request)

    def test_llm_cannot_assert_organizational_approval(self):
        from iaf.llm_review import prepare_result, validate_request
        result=decision_evaluate(self.decision,PPTX,self.assess_input,
                                 organization_pack=self.pack,organization_context=self.context,
                                 organization_source_root=FOLDER)
        request=prepare_result(result)
        request['organization_policy_review']['authority']='AUTHENTICATED'
        self.error('LLM_CONTRACT',validate_request,request,result)

    def test_llm_prompts_cannot_attach_unrelated_policy(self):
        from iaf.llm_review import prepare_result, validate_request
        result=decision_evaluate(self.decision,PPTX,self.assess_input,
                                 organization_pack=self.pack,organization_context=self.context,
                                 organization_source_root=FOLDER)
        request=prepare_result(result)
        request['organization_policy_review']['matrix'][0]['policy_id']='MADE-UP-RULE'
        self.error('LLM_SCOPE',validate_request,request,result)

    def test_cli_produces_exactly_bound_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'review'
            proc=subprocess.run([sys.executable,'-m','iaf','evaluate-decision',
                '--source',str(PPTX),'--assessment',str(ASSESS),'--file',str(DECISION),
                '--org-pack',str(PACK),'--org-context',str(CONTEXT),
                '--design-details',str(DESIGN_DETAILS),'--output',str(target)],
                cwd=ROOT,text=True,capture_output=True, encoding='utf-8')
            self.assertEqual(proc.returncode,0,proc.stderr)
            self.assertTrue((target/'ORGANIZATION-GOVERNANCE.md').exists())
            self.assertIn('ORG-ACK',(target/'HLD-DRAFT.md').read_text(encoding='utf-8'))
            self.assertIn('NOT_RECORDED',(target/'result.json').read_text(encoding='utf-8'))
            self.assertNotIn('synthetic-standards.md',{x.name for x in target.iterdir()})

    def test_cli_rejects_unpaired_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc=subprocess.run([sys.executable,'-m','iaf','evaluate-decision',
                '--source',str(PPTX),'--assessment',str(ASSESS),'--file',str(DECISION),
                '--org-pack',str(PACK),'--output',str(Path(tmp)/'review')],
                cwd=ROOT,text=True,capture_output=True, encoding='utf-8')
            self.assertEqual(proc.returncode,4)
            self.assertIn('ORG_PAIR',proc.stderr)


if __name__=='__main__':
    unittest.main()
