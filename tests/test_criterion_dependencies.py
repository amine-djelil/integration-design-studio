"""Bounded graph impact tests: no inferred causality or approval."""
import copy
import unittest
from iaf.criterion_dependencies import check, evaluate, render, render_design_annex
from iaf.model import FrameworkError, digest


def fixture():
    d = {'classification':'synthetic',
         'options': {'criteria':[{'id':c} for c in ['identity','ack','sla','audit']],
                     'alternatives':[{'id':'sync'}, {'id':'async'}]},
         'criterion_links':[{'criterion_id':c,'importance':'mandatory' if c=='identity' else 'tradeoff',
                            'owner':'architect','question':'Review '+c,
                            'requirement_ids':['req-'+c], 'control_ids':['ctl-'+c]}
                           for c in ['identity','ack','sla','audit']]}
    review={'classification':'synthetic','request_sha256':digest(d),
            'source':{'sha256':'0'*64},'candidate':'sync','criteria':d['criterion_links'],
            'matrix':[{'option_id':'sync','criterion_id':'identity','evidence_status':'EVIDENCE_GAP',
                       'control_ids':['ctl-identity'],'verification_plan':None}],
            'stress_analysis':{'scenarios':[{'scenario_id':'timeout','affected_criterion_ids':['identity']} ]}}
    deps={'schema':'criterion-dependencies/0.1','id':'fixture','classification':'synthetic',
          'decision_request_sha256':digest(d),'edges':[
              {'prerequisite_id':'identity','dependent_id':'ack','reason':'Explicit hypothesis','owner':'architect'},
              {'prerequisite_id':'ack','dependent_id':'sla','reason':'Explicit hypothesis','owner':'architect'}]}
    return deps,d,review


class DependencyTests(unittest.TestCase):
    def reject(self, expected, mutate):
        deps,d,r=fixture()
        mutate(deps,d,r)
        with self.assertRaises(FrameworkError) as error:
            evaluate(deps,d,r)
        self.assertEqual(error.exception.code,expected)

    def test_transitive_review_no_rating_propagation(self):
        deps,d,r=fixture(); output=evaluate(deps,d,r)
        rows=output['scenarios'][0]['indirect_reassessment_tasks']
        self.assertEqual([x['criterion_id'] for x in rows], ['ack','sla'])
        self.assertEqual(rows[1]['path'], ['identity','ack','sla'])
        self.assertEqual(rows[0]['requirement_ids'],['req-ack'])
        self.assertTrue(all(x['status']=='REASSESSMENT_REQUIRED_NOT_EVALUATED' for x in rows))
        self.assertEqual(output['rating_propagation'],'NEVER_PERFORMED')
        self.assertEqual(output['approval'],'NOT_RECORDED')
        self.assertNotIn('assessments',output['scenarios'][0])
        self.assertIn('NOT_EVALUATED',render(output))

    def test_directly_affected_not_repeated_as_indirect(self):
        deps,d,r=fixture();r['stress_analysis']['scenarios'][0]['affected_criterion_ids']=['identity','ack']
        rows=evaluate(deps,d,r)['scenarios'][0]['indirect_reassessment_tasks']
        self.assertEqual([x['criterion_id'] for x in rows],['sla'])

    def test_unrelated_criteria_not_reassessed(self):
        deps,d,r=fixture()
        self.assertNotIn('audit',[x['criterion_id'] for x in evaluate(deps,d,r)['scenarios'][0]['indirect_reassessment_tasks']])

    def test_no_stress_returns_no_invented_scenarios(self):
        deps,d,r=fixture(); del r['stress_analysis']
        self.assertEqual(evaluate(deps,d,r)['scenarios'],[])

    def test_unknown_criterion(self):
        self.reject('DEPENDENCIES_REFERENCE',lambda dep,d,r: dep['edges'][0].update(dependent_id='missing'))

    def test_self_edge(self):
        self.reject('DEPENDENCIES_REFERENCE',lambda dep,d,r: dep['edges'][0].update(dependent_id='identity'))

    def test_cycle(self):
        self.reject('DEPENDENCIES_CYCLE',lambda dep,d,r: dep['edges'].append({'prerequisite_id':'sla','dependent_id':'identity','reason':'no','owner':'architect'}))

    def test_duplicate(self):
        self.reject('DEPENDENCIES_DUPLICATE',lambda dep,d,r: dep['edges'].append(copy.deepcopy(dep['edges'][0])))

    def test_stale_decision(self):
        self.reject('DEPENDENCIES_STALE',lambda dep,d,r: dep.update(decision_request_sha256='0'*64))

    def test_wrong_classification(self):
        self.reject('DEPENDENCIES_CLASSIFICATION',lambda dep,d,r: dep.update(classification='internal'))

    def test_invalid_schema(self):
        deps,d,r=fixture();deps['schema']='wrong'
        with self.assertRaises(FrameworkError): check(deps,d,r)

    def test_invalid_missing_reason(self):
        deps,d,r=fixture();del deps['edges'][0]['reason']
        with self.assertRaises(FrameworkError):check(deps,d,r)

    def test_maximum_size(self):
        deps,d,r=fixture();deps['edges']=deps['edges']*61
        self.reject('DEPENDENCIES_LIMIT',lambda dep,dec,rev:dep.update(edges=deps['edges']))

    def test_render_design_annex_no_auto_approval(self):
        deps,d,r=fixture();r.update({'title':'Orders','request_sha256':digest(d)})
        annex=render_design_annex(dict(r,dependency_analysis=evaluate(deps,d,r)))
        self.assertIn('DRAFT',annex)
        self.assertIn('NOT RECORDED',annex)
        self.assertIn('Detailed Design',annex)
        self.assertIn('DEPENDENCY-REVIEW.md',annex)

    def test_repeated_execution_is_identical(self):
        deps,d,r=fixture()
        self.assertEqual(evaluate(deps,d,r),evaluate(deps,d,r))

if __name__=='__main__':unittest.main()
