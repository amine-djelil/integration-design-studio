"""Sourcing is mandatory; pattern metadata is distinct from policy authority or execution."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from iaf.model import FrameworkError,read_json
from iaf.patterns import load,check,get,export
from iaf.pattern_models import route,enrich,split,Aggregator
from iaf.catalog import prepare_catalog
from tools.check_patterns import run


class PatternLibraryTests(unittest.TestCase):
    def setUp(self):
        self.library=load()
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)

    def test_catalogue_has_primary_sources_and_distinct_implementation_levels(self):
        # ADR-035: 20 reference patterns plus 4 Studio-selectable catalogue patterns.
        self.assertEqual(len(self.library['patterns']),24)
        self.assertEqual(sum(p['implementation']['level']=='bounded-model' for p in self.library['patterns']),4)
        studio=[p['id'] for p in self.library['patterns'] if p['implementation']['studio_selectable']]
        self.assertEqual(studio,['studio.pubsub-fanout','studio.file-transfer','studio.saga-compensation','studio.api-led-layers'])
        for p in self.library['patterns']:
            self.assertTrue(p['sources']);self.assertEqual(p['implementation']['studio_selectable'],'studio' in p)
            if p['implementation']['studio_selectable']:self.assertEqual(p['implementation']['level'],'reference-only')
            self.assertEqual(p['review']['state'],'proposed')
            self.assertTrue(all(not r['mandatory_by_default'] for r in p['rules']))

    def test_no_missing_reference_or_false_review_can_pass(self):
        for key,value in [('url',''),('authors',[]),('locator',''),('source_version',''),('checked_on','2099-01-01')]:
            data=deepcopy(self.library);data['patterns'][0]['sources'][0][key]=value
            with self.subTest(key=key),self.assertRaises(FrameworkError):check(data)
        data=deepcopy(self.library);data['patterns'][0]['review']['state']='reviewed'
        with self.assertRaises(FrameworkError):check(data)

    def test_source_urls_cannot_be_script_or_embedded_credentials(self):
        for url in ('javascript:alert(1)','https://user:secret@example.com/','http://example.com/'):
            data=deepcopy(self.library);data['patterns'][0]['sources'][0]['url']=url
            with self.subTest(url=url),self.assertRaises(FrameworkError):check(data)

    def test_duplicate_patterns_and_unresolvable_rule_provenance_are_rejected(self):
        data=deepcopy(self.library);data['patterns'].append(data['patterns'][0])
        with self.assertRaises(FrameworkError):check(data)
        data=deepcopy(self.library);data['patterns'][0]['rules'][0]['source_ids']=['foreign']
        with self.assertRaises(FrameworkError):check(data)

    def test_reference_does_not_become_native_qualification(self):
        data=deepcopy(self.library);data['patterns'][0]['implementation']['native_targets']=['SAP']
        with self.assertRaises(FrameworkError):check(data)
        data=deepcopy(self.library);data['patterns'][0]['implementation']['component']='router'
        with self.assertRaises(FrameworkError):check(data)

    def test_get_returns_sources_or_explicit_missing_error(self):
        self.assertEqual(get('microservices.saga')['family'],'microservices')
        with self.assertRaises(FrameworkError):get('missing')

    def test_export_snapshots_is_separate_from_opt_in_draft_policies(self):
        directory=self.root/'export';export(directory)
        sources,rules=prepare_catalog(directory/'catalog.json')
        self.assertEqual(len(sources),24);self.assertEqual(rules,[])  # ADR-035: 20 references + 4 Studio patterns
        self.assertTrue(all(s['classification']=='internal' for _,s in sources))
        self.assertTrue(all(r['status']=='draft' for r in read_json(directory/'draft-policies.json')))
        with self.assertRaises(FrameworkError):export(directory)

    def test_model_lab_and_provenance_rejections(self):
        report=run(self.root/'lab')
        self.assertEqual(report['model_checks_passed'],23)
        self.assertEqual(report['provenance_rejections'],7)
        self.assertEqual(report['composition_checks_passed'],1)
        self.assertEqual(report['activated_rule_sets'],0)


class PatternModelTests(unittest.TestCase):
    def test_lookup_and_routing_are_fail_closed(self):
        rule=[{'path':'nested.kind','equals':None,'destination':'nil'}]
        with self.assertRaises(FrameworkError):route({},rule)
        self.assertEqual(route({'nested':{'kind':None}},rule),'nil')
        with self.assertRaises(FrameworkError):route({},[{'path':'bad..path','equals':1,'destination':'x'}])

    def test_enrichment_and_split_do_not_mutate_inputs(self):
        message={'id':'G','items':[{'key':'a'}]};original=deepcopy(message)
        fragments=split(message,'items','id');fragments[0]['payload']['key']='changed'
        self.assertEqual(message,original)
        refs=[{'key':'a','value':{'v':[1]}}]
        result=enrich({'key':'a'},'key',refs,'data','owner');result['data']['v'].append(2)
        self.assertEqual(refs[0]['value']['v'],[1])

    def test_split_rejects_missing_nonlist_and_excessive_inputs(self):
        for items in (None,[],{},[0]*1001):
            with self.subTest(items_type=type(items).__name__),self.assertRaises(FrameworkError):split({'id':'G','items':items},'items','id')

    def test_aggregate_configuration_and_logical_time_are_explicit(self):
        for total,deadline in ((0,1),(1001,1),(True,1),(1,0)):
            with self.assertRaises(FrameworkError):Aggregator('G',total,deadline)
        agg=Aggregator('G',2,5);agg.tick(2)
        with self.assertRaises(FrameworkError):agg.tick(1)

    def test_completed_aggregate_is_immutable_and_duplicate_safe(self):
        f={'correlation_id':'G','index':0,'total':1,'payload':{'a':1}}
        agg=Aggregator('G',1,5);agg.accept(f,0)
        status=agg.status();status['result'][0]['a']=99
        self.assertEqual(agg.status()['result'],[{'a':1}])
        self.assertEqual(agg.accept(f,1)['state'],'COMPLETE')
        with self.assertRaises(FrameworkError):agg.accept({**f,'payload':{'a':2}},2)
        self.assertEqual(agg.status()['result'],[{'a':1}])

    def test_aggregate_rejects_bad_sequence_without_publishing(self):
        agg=Aggregator('G',2,5)
        for index,total in ((2,2),(0,3)):
            with self.assertRaises(FrameworkError):agg.accept({'correlation_id':'G','index':index,'total':total,'payload':1},0)
        self.assertEqual(agg.status()['received'],0)
