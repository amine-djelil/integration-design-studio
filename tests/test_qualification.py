"""Acceptance-oracle and loopback fixture regression tests; never native iPaaS proof."""
from copy import deepcopy
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from iaf.model import read_json
from iaf.pilot import prepare
from evaluation.lab.behavior_oracle import explore
from evaluation.lab.http_fixture import destination,execute,run_scenario,call
from tools.qualify import concurrent_probe

ROOT=Path(__file__).resolve().parents[1]


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.sync=read_json(ROOT/'evaluation/cases/01-sync.json')
        self.async_case=read_json(ROOT/'evaluation/cases/02-async.json')

    def test_finite_oracle_does_not_import_implementation_graph(self):
        behavior=prepare(self.sync['input'],'oracle-test')[4]
        behavior['declarations']['max_attempts']=1
        with patch('iaf.behavior.graph',side_effect=AssertionError('Implementation graph must not define oracle')):
            result=explore(behavior)
        self.assertGreater(result['legal_prefixes'],0)
        self.assertGreater(result['illegal_extensions_rejected'],0)

    def test_lost_response_real_commit_is_reconciled_without_second_post(self):
        for adapter in ('v1','v2'):
            row=run_scenario(self.sync,self.root/adapter,adapter,'lost',['lost-after-commit'],'COMPLETED',1,1)
            self.assertEqual(row['queries'],1)
            self.assertTrue(row['destination_log'][0]['effect'])

    def test_unknown_effect_remains_hold_even_when_a_write_exists(self):
        row=run_scenario(self.sync,self.root/'unknown','v1','unknown',['lost-after-commit'],'HOLD',1,1,True)
        self.assertEqual(row['queries'],1)

    def test_async_persists_before_receipt_and_reopens_storage(self):
        row=run_scenario(self.async_case,self.root/'async','v2','persist',[],'COMPLETED',1,1)
        timeline=row['actual']['timeline']
        self.assertLess(timeline.index('persist:committed'),timeline.index('receipt:acknowledged'))
        self.assertIn('persist:reopened',timeline)

    def test_concurrent_duplicates_and_conflict_have_one_committed_effect(self):
        row=concurrent_probe(self.sync,self.root/'concurrent','v1')
        self.assertEqual(row['created_effects'],1)
        self.assertEqual(row['posts'],21)

    def test_async_same_identity_different_content_is_not_silently_replaced(self):
        case=self.async_case;path=self.root/'outbox';path.mkdir()
        first=deepcopy(case['input']['samples'][0]['payload'])
        changed=deepcopy(first);changed['quantity']+=1
        with destination(path) as (fixture,port):
            self.assertEqual(execute(case,first,port,path)['state'],'COMPLETED')
            self.assertEqual(execute(case,changed,port,path)['state'],'CONFLICT')
            self.assertEqual(fixture.posts,1)
            self.assertEqual(fixture.rows()[0]['payload'],first)

    @unittest.skipUnless(importlib.util.find_spec('jsonschema'),'Qualification extra required')
    def test_differential_contract_probe_uses_external_validator(self):
        from evaluation.lab.contracts import differential
        rows=differential(self.sync)
        self.assertTrue(any(not r['expected_valid'] for r in rows))
        self.assertTrue(any(r['expected_valid'] for r in rows))

    @unittest.skipUnless(importlib.util.find_spec('jsonschema'),'Qualification extra required')
    def test_explicit_mutants_are_detected(self):
        from evaluation.lab.mutations import run
        rows=run([self.sync,self.async_case],self.root/'mutants')
        self.assertEqual(len(rows),10)
        self.assertTrue(all(r['outcome']=='DETECTED' for r in rows))
