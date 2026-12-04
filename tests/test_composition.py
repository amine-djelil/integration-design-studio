from copy import deepcopy
from pathlib import Path
import unittest
from iaf.model import FrameworkError,read_json
from iaf.composition import check,run

ROOT=Path(__file__).resolve().parents[1]/'iaf/fixtures/composition'
class CompositionTests(unittest.TestCase):
    def setUp(self):self.design=read_json(ROOT/'design.json');self.input=read_json(ROOT/'input.json')
    def reject(self,code,design=None,witness=None):
        with self.assertRaises(FrameworkError) as ctx:run(design or self.design,witness if witness is not None else self.input)
        self.assertEqual(ctx.exception.code,code)
    def test_four_stages_match_independent_oracle_and_preserve_inputs(self):
        old=deepcopy(self.input);before=deepcopy(self.design)
        result=run(self.design,self.input)
        self.assertEqual(result['result'],read_json(ROOT/'expected.json'))
        self.assertEqual(self.input,old);self.assertEqual(self.design,before)
        self.assertEqual(len(result['trace']),4);self.assertEqual(len(result['references']),4)
        self.assertEqual(result['native_execution'],'NOT_RUN')
        self.assertEqual(result,run(self.design,self.input))
    def test_contract_link_rejected_before_execution(self):
        self.design['steps'][1]['input_contract']['maxItems']=99
        self.reject('COMPOSITION_CONTRACT_LINK')
    def test_input_contract_checked(self):self.reject('COMPOSITION_INPUT',witness=[])
    def test_output_contract_checked(self):
        self.design['steps'][-1]['output_contract']['minItems']=3
        self.reject('COMPOSITION_OUTPUT')
    def test_reference_only_not_executable(self):
        self.design['steps'][1]['pattern']='microservices.saga'
        self.reject('COMPOSITION_PATTERN')
    def test_version_must_match(self):
        self.design['steps'][1]['version']='99';self.reject('COMPOSITION_PATTERN')
    def test_no_implicit_branch_or_nested_split(self):
        self.design['steps'][1]=deepcopy(self.design['steps'][0]);self.design['steps'][1]['id']='nested'
        self.reject('COMPOSITION_TOPOLOGY')
    def test_ids_unique(self):
        self.design['steps'][1]['id']='split';self.reject('COMPOSITION_ID')
    def test_unknown_config_fails(self):
        self.design['steps'][1]['config']['code']='eval';self.reject('CONTRACT_INVALID')
    def test_routing_does_not_overwrite(self):
        self.input['items'][0]['destination']='existing';self.reject('COMPOSITION_OVERWRITE')
    def test_model_errors_propagate(self):
        self.input['items'][0]['region']='UNKNOWN';self.reject('ROUTER_NO_MATCH')
    def test_design_requires_synthetic_classification(self):
        self.design['classification']='internal';self.reject('CONTRACT_INVALID')
