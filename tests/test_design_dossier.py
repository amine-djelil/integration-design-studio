"""Contract and integrity tests for version-pinned human-authored HLD/DD drafts."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from iaf.design_dossier import REQUEST, build, check, md, mermaid, render_hld, render_dd, render_coverage
from iaf.decision_evaluation import run
from iaf.model import FrameworkError, digest, validate

ROOT = Path(__file__).resolve().parents[1]


def fixture():
    decision = json.loads((ROOT/'examples/decision/synthetic-order-decision.json').read_text(encoding='utf-8'))
    details = json.loads((ROOT/'examples/decision/synthetic-order-design-details.json').read_text(encoding='utf-8'))
    review = {
        'request_sha256': digest(decision), 'classification': 'synthetic',
        'candidate': 'sync', 'source': {'sha256': 'a'*64},
        'status': 'REVISION_REQUIRED', 'risks': [], 'source_references': {},
        'matrix': [
            {'option_id':'sync','criterion_id':cid,'claim_ids':(['api'] if cid=='service' else []),
             'evidence_status':'EVIDENCE_GAP','semantic_validity':'NOT_VERIFIED'}
            for cid in ('acceptance','idempotency','service')]
    }
    return details, decision, review


class DesignDossierTests(unittest.TestCase):
    def assert_rejected(self, code, mutate):
        details, decision, review = fixture()
        mutate(details, decision, review)
        with self.assertRaises(FrameworkError) as caught:
            build(details, decision, review)
        self.assertEqual(caught.exception.code, code)

    def test_contract_schema_version_and_open_contract(self):
        details, decision, review = fixture()
        validate(details, REQUEST)
        self.assertEqual(build(details, decision, review)['schema'], 'architecture-design-dossier-result/0.1')

    def test_built_outputs_have_draft_not_approval(self):
        details, decision, review = fixture()
        result = build(details, decision, review)
        self.assertEqual(result['human_approval'], 'NOT_RECORDED')
        self.assertEqual(result['architectural_validity'], 'NOT_DECIDED')
        self.assertEqual(result['candidate_option_id'], 'sync')
        self.assertIn('HUMAN_REVIEW_REQUIRED', render_hld(result))
        self.assertNotIn('architecture validated', render_hld(result).lower())

    def test_known_fields_are_not_treated_as_verified_contract_files(self):
        details, decision, review = fixture()
        result=build(details, decision, review)
        self.assertFalse(result['contracts'][0]['file_hash_verified'])
        self.assertIn('file not verified', render_dd(result))

    def test_missing_elements_are_explicit(self):
        details, decision, review = fixture()
        details['exchanges'] = details['exchanges'][:1]
        details['components'] = details['components'][:2]
        result = build(details, decision, review)
        self.assertTrue(any(g['item_id']=='invoke' for g in result['open_points']))
        self.assertTrue(any(g['item_id']=='erp' for g in result['open_points']))
        self.assertIn('NOT_SPECIFIED', render_dd(result))
        self.assertIn('NOT_SPECIFIED', render_coverage(result))

    def test_traceability_chain_covers_each_requirement(self):
        result=build(*fixture())
        self.assertEqual({x['requirement_id'] for x in result['traceability']},
                         {'order-acceptance','order-identity','erp-contract'})
        erp=next(x for x in result['traceability'] if x['requirement_id']=='erp-contract')
        self.assertEqual(erp['step_ids'],['invoke'])
        self.assertEqual(erp['criterion_ids'],['service'])
        self.assertEqual(erp['control_ids'],['service'])
        self.assertIn('api',result['source_claims']['service']['claim_ids'])
        self.assertIn('Traceability requirements',render_coverage(result))

    def test_undocumented_requirement_path_is_not_silently_covered(self):
        details,decision,review=fixture()
        decision['brief']['steps'][0]['requirement_ids']=['order-identity']
        decision['brief']['steps'][1]['requirement_ids']=['order-identity','erp-contract']
        review['request_sha256']=details['decision_request_sha256']=digest(decision)
        result=build(details,decision,review)
        self.assertTrue(any(g['item_id']=='order-acceptance' and g['field']=='design_steps'
                            for g in result['open_points']))

    def test_output_preserves_expected_open_points(self):
        result=build(*fixture())
        self.assertEqual(result['coverage']['open_points'], 5)
        self.assertEqual(result['status'], 'NEEDS_DESIGN_DETAIL')
        self.assertEqual({g['field'] for g in result['open_points']},
                         {'compatibility','acknowledgement','idempotency','open_design_point'})

    def test_no_gaps_never_equates_to_valid_architecture(self):
        details, decision, review=fixture()
        details['contracts'][0]['compatibility']='Synthetic v0 contract evolution must be reviewed'
        details['exchanges'][1]['acknowledgement']='Pending acceptance definition'
        details['exchanges'][1]['idempotency']='Pending business key specification'
        for r in details['cross_cutting']:
            if r['status']=='open':r['status']='declared'
        result=build(details, decision, review)
        self.assertEqual(result['status'],'REVISION_REQUIRED')
        self.assertEqual(result['human_approval'],'NOT_RECORDED')
        self.assertEqual(result['architectural_validity'],'NOT_DECIDED')

    def test_integrity_stale_decision(self):
        self.assert_rejected('DOSSIER_STALE', lambda d,_,__:d.update(decision_request_sha256='0'*64))

    def test_integrity_stale_review(self):
        self.assert_rejected('DOSSIER_STALE', lambda d,_,r:r.update(request_sha256='0'*64))

    def test_classification_downgrade(self):
        self.assert_rejected('DOSSIER_CLASSIFICATION', lambda d,_,__:d.update(classification='internal'))

    def test_different_candidate(self):
        self.assert_rejected('DOSSIER_OPTION', lambda d,_,__:d.update(candidate_option_id='durable'))

    def test_no_candidate(self):
        details,decision,review=fixture()
        decision['options']['proposed_option']=None
        review['request_sha256']=details['decision_request_sha256']=digest(decision)
        with self.assertRaises(FrameworkError) as caught:
            build(details,decision,review)
        self.assertEqual(caught.exception.code,'DOSSIER_OPTION')

    def test_undeclared_participant(self):
        self.assert_rejected('DOSSIER_REFERENCE', lambda d,_,__:d['components'][0].update(participant_id='other'))

    def test_undeclared_step(self):
        self.assert_rejected('DOSSIER_REFERENCE', lambda d,_,__:d['exchanges'][0].update(step_id='missing'))

    def test_contract_must_be_declared_on_step(self):
        self.assert_rejected('DOSSIER_REFERENCE', lambda d,_,__:d['exchanges'][0].update(contract_id='unknown'))

    def test_undeclared_criterion(self):
        self.assert_rejected('DOSSIER_REFERENCE', lambda d,_,__:d['criterion_responses'][0].update(criterion_id='unknown'))

    def test_undeclared_cross_cutting_control(self):
        self.assert_rejected('DOSSIER_REFERENCE', lambda d,_,__:d['cross_cutting'][0].update(control_ids=['unknown']))

    def test_undeclared_cross_cutting_requirement(self):
        self.assert_rejected('DOSSIER_REFERENCE', lambda d,_,__:d['cross_cutting'][0].update(requirement_ids=['unknown']))

    def test_duplicate_component(self):
        self.assert_rejected('DOSSIER_DUPLICATE', lambda d,_,__:d['components'].append(copy.deepcopy(d['components'][0])))

    def test_duplicate_step(self):
        self.assert_rejected('DOSSIER_DUPLICATE', lambda d,_,__:d['exchanges'].append(copy.deepcopy(d['exchanges'][0])))

    def test_duplicate_control(self):
        self.assert_rejected('DOSSIER_DUPLICATE', lambda d,_,__:d['cross_cutting'][0].update(control_ids=['service','service']))

    def test_unbound_evidence_claim(self):
        self.assert_rejected('DOSSIER_UNBOUND_CLAIM', lambda d,_,__:d['contracts'][0].update(source_claim_ids=['not-in-review']))

    def test_duplicate_evidence_claim(self):
        self.assert_rejected('DOSSIER_DUPLICATE', lambda d,_,__:d['contracts'][0].update(source_claim_ids=['api','api']))

    def test_criterion_cannot_reuse_unrelated_source_claim(self):
        self.assert_rejected('DOSSIER_UNRELATED_EVIDENCE', lambda d,_,__:d['criterion_responses'][0].update(source_claim_ids=['api']))

    def test_cross_cutting_claim_must_match_declared_control(self):
        self.assert_rejected('DOSSIER_UNRELATED_EVIDENCE', lambda d,_,__:d['cross_cutting'][0].update(source_claim_ids=['api'],control_ids=['ack']))

    def test_new_field_fails_closed(self):
        details,decision,review=fixture()
        details['machine_approved']=True
        with self.assertRaises(FrameworkError) as caught: check(details,decision,review)
        self.assertEqual(caught.exception.code,'CONTRACT_INVALID')

    def test_unrecognized_mode_fails_closed(self):
        details,decision,review=fixture()
        details['exchanges'][0]['mode']='magic-agent'
        with self.assertRaises(FrameworkError):check(details,decision,review)

    def test_too_many_items(self):
        details,decision,review=fixture()
        details['components'] *= 80
        with self.assertRaises(FrameworkError) as caught:check(details,decision,review)
        self.assertEqual(caught.exception.code,'DOSSIER_LIMIT')

    def test_md_and_diagram_escapes_untrusted_text(self):
        details,decision,review=fixture()
        details['components'][0]['name']='Evil\"]\nclick n0 "https://example.org"'
        details['exchanges'][0]['acknowledgement']='hello\n## injected <img onerror="x">'
        result=build(details,decision,review)
        diagram=mermaid(result)
        self.assertNotIn('\nclick n0', diagram)
        self.assertNotIn('<img ',render_dd(result))
        self.assertNotIn('\n## injected',render_dd(result))
        self.assertIn('Evil',diagram)
        self.assertIn('\\#',md('#'))

    def test_deterministic_bitwise_replay(self):
        details,decision,review=fixture()
        a=build(details,decision,review); b=build(details,decision,review)
        self.assertEqual(a,b)
        self.assertEqual(render_hld(a),render_hld(b))
        self.assertEqual(render_dd(a),render_dd(b))
        self.assertEqual(render_coverage(a),render_coverage(b))

    def test_workflow_integration_produces_real_four_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'review'
            result=run(ROOT/'examples/decision/synthetic-order-decision.json',
                       ROOT/'examples/evidence/synthetic-orders.pptx',
                       ROOT/'examples/evidence/synthetic-assessment.json',out,
                       design_details_file=ROOT/'examples/decision/synthetic-order-design-details.json')
            self.assertEqual(result['design_dossier_status'],'NEEDS_DESIGN_DETAIL')
            self.assertEqual(result['design_open_points'],5)
            for name in ('DESIGN-DOSSIER.json','HLD-DRAFT.md','DETAILED-DESIGN-DRAFT.md','DESIGN-COVERAGE.md'):
                self.assertTrue((out/name).is_file(),name)
            value=json.loads((out/'DESIGN-DOSSIER.json').read_text(encoding='utf-8'))
            self.assertEqual(value['source_sha256'],json.loads((out/'result.json').read_text(encoding='utf-8'))['source']['sha256'])

    def test_invalid_details_do_not_create_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad=Path(tmp)/'bad.json'; out=Path(tmp)/'review'
            details,_,_=fixture();details['decision_request_sha256']='0'*64
            bad.write_text(json.dumps(details), encoding='utf-8', newline='\n')
            with self.assertRaises(FrameworkError):
                run(ROOT/'examples/decision/synthetic-order-decision.json',
                    ROOT/'examples/evidence/synthetic-orders.pptx',
                    ROOT/'examples/evidence/synthetic-assessment.json',out,design_details_file=bad)
            self.assertFalse(out.exists())

    def test_unmodified_cli_retains_backward_compatibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'review'
            result=run(ROOT/'examples/decision/synthetic-order-decision.json',
                       ROOT/'examples/evidence/synthetic-orders.pptx',
                       ROOT/'examples/evidence/synthetic-assessment.json',out)
            self.assertEqual(result['design_dossier_status'],'NOT_REQUESTED')
            self.assertFalse((out/'HLD-DRAFT.md').exists())

if __name__=='__main__': unittest.main()
