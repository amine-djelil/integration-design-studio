from copy import deepcopy
import io
from pathlib import Path
import tempfile
import unittest
import zipfile
from iaf.model import FrameworkError,read_json,loads
from iaf.pilot import Pilot,demo_input
from iaf.composition import run

FIX=Path(__file__).resolve().parents[1]/'iaf/fixtures/composition'
def example():return {'design':read_json(FIX/'design.json'),'witness':read_json(FIX/'input.json'),'expected_output':read_json(FIX/'expected.json')}
class StudioCompositionTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.app=Pilot(self.temp.name,demonstration=True)
 def test_persistence_export_replay_and_new_review_after_revision(self):
  data=demo_input();data['composition']=example();record=self.app.create(data)
  self.assertTrue(record['composition']['oracle_match']);self.assertTrue(record['ready_for_review'])
  self.assertTrue(any('composition' in x['message'] for x in record['findings']))
  self.assertEqual(self.app.get(record['id'])['composition'],record['composition'])
  with zipfile.ZipFile(io.BytesIO(self.app.export(record['id']))) as archive:
   result=loads(archive.read('composition/result.json').decode())
   design=loads(archive.read('composition/design.json').decode())
   witness=loads(archive.read('composition/witness.json').decode())
   self.assertEqual(run(design,witness)['result'],result['result'])
   bundle=loads(archive.read('dossier-bundle.json').decode())
   self.assertIn('pattern-composition/0.1',str(bundle))
   self.assertIn('Supplementary EIP composition',archive.read('DESIGN.md').decode())
  changed=deepcopy(data);changed['composition']['expected_output']=[]
  updated=self.app.update(record['id'],changed,1)
  self.assertEqual(updated['revision'],2);self.assertFalse(updated['ready_for_review'])
  self.assertFalse(updated['composition']['oracle_match']);self.assertNotEqual(record['run'],updated['run'])
  self.assertEqual(updated['decisions'],[])
  self.assertTrue(any('composition' in c['path'] for c in updated['changes']))
 def test_invalid_composition_does_not_publish_revision(self):
  data=demo_input();record=self.app.create(data);data['composition']=example()
  data['composition']['design']['steps'][0]['version']='wrong'
  with self.assertRaises(FrameworkError):self.app.update(record['id'],data,1)
  self.assertEqual(self.app.get(record['id'])['revision'],1)
 def test_extension_can_be_removed_and_prior_input_is_conserved(self):
  data=demo_input();data['composition']=example();record=self.app.create(data)
  del data['composition'];changed=self.app.update(record['id'],data,1)
  self.assertIsNone(changed['composition']);self.assertEqual(changed['revision'],2)
  old=read_json(self.app.project(record['id'])/'generations/1/input.json')
  self.assertIn('composition',old)
 def test_real_classification_cannot_masquerade_as_synthetic_composition(self):
  data=demo_input();data['classification']='internal';data['composition']=example()
  with self.assertRaises(FrameworkError) as ctx:self.app.create(data)
  self.assertEqual(ctx.exception.code,'COMPOSITION_SYNTHETIC_ONLY')
