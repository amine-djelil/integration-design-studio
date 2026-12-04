"""No company data, no expert judgments. Expected labels are authored by maintainers."""
import copy
import shutil
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from iaf.architecture_benchmark import check_manifest, evaluate_corpus, report, expert_review_form, expert_briefs
from iaf.model import FrameworkError

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT/'examples'/'architecture_benchmark'
MANIFEST = FIXTURES/'manifest.json'


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


class ArchitectureBenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = load(MANIFEST)
        cls.observed = evaluate_corpus(cls.manifest,FIXTURES)

    def test_six_distinct_synthetic_cases_match_maintainer_assertions(self):
        r=self.observed
        self.assertEqual(len(r['cases']),6)
        self.assertEqual(r['synthetic_checks'],39)
        self.assertEqual(r['synthetic_matches'],39)
        self.assertEqual(r['synthetic_mismatches'],0)
        self.assertEqual(r['software_check'],'MATCH')
        self.assertEqual({x['id'] for x in r['cases']}, {
            'sap-synchronous-order','event-fanout','esb-to-ipaas','transco-governance',
            'agentic-erp-write','edi-cross-boundary'})

    def test_software_checks_not_mislabelled_as_expert_validation(self):
        r=self.observed
        self.assertEqual(r['independent_architectural_validation'],'NOT_PERFORMED')
        self.assertEqual(r['baseline_provenance'],'MAINTAINER_AUTHORED_NOT_INDEPENDENT')
        self.assertTrue(all(c['expert_verdict']=='NOT_PROVIDED' for c in r['cases']))
        self.assertNotIn('architectural_accuracy',r)
        self.assertIn('NOT ASSESSED',report(r))

    def test_source_cross_boundary_is_not_supposed_document_divergence(self):
        c=next(x for x in self.observed['cases'] if x['id']=='edi-cross-boundary')
        self.assertEqual(c['documentary_divergences'],0)
        self.assertEqual(c['org_potential_violations'],1)

    def test_same_scope_conflict_is_reported(self):
        c=next(x for x in self.observed['cases'] if x['id']=='sap-synchronous-order')
        self.assertEqual(c['documentary_divergences'],1)
        self.assertGreater(c['mandatory_potential_conflicts'],0)

    def test_mandatory_organization_conflict_each_case(self):
        for c in self.observed['cases']:
            with self.subTest(case=c['id']):
                self.assertEqual(c['org_potential_violations'],1)

    def test_projected_rule_is_never_enforced(self):
        expected=[x for x in self.observed['checks'] if x['selector']=='risky:P-PROPOSED:finding']
        self.assertEqual(len(expected),6)
        self.assertTrue(all(x['actual']=='NOT_ENFORCEABLE' for x in expected))

    def test_repeated_replay_is_identical(self):
        self.assertEqual(self.observed,evaluate_corpus(self.manifest,FIXTURES))

    def test_bad_expected_label_does_not_pass_as_a_true_positive(self):
        changed=copy.deepcopy(self.manifest)
        changed['cases'][0]['expectations'][0]['equals']=999
        r=evaluate_corpus(changed,FIXTURES)
        self.assertEqual(r['software_check'],'MISMATCH')
        self.assertEqual(r['synthetic_mismatches'],1)

    def test_manifest_and_inputs_are_integrity_pinned(self):
        changed=copy.deepcopy(self.manifest)
        changed['cases'][0]['inputs']['source.pptx']='0'*64
        with self.assertRaises(FrameworkError) as e:
            evaluate_corpus(changed,FIXTURES)
        self.assertEqual(e.exception.code,'BENCHMARK_TAMPERED')

    def test_pack_tampered_rejected(self):
        changed=copy.deepcopy(self.manifest)
        changed['organization_pack_sha256']='0'*64
        with self.assertRaises(FrameworkError) as e:
            evaluate_corpus(changed,FIXTURES)
        self.assertEqual(e.exception.code,'BENCHMARK_TAMPERED')

    def test_directory_traversal_rejected(self):
        changed=copy.deepcopy(self.manifest)
        changed['cases'][0]['directory']='../../../../../tmp'
        with self.assertRaises(FrameworkError) as e:
            evaluate_corpus(changed,FIXTURES)
        self.assertEqual(e.exception.code,'BENCHMARK_PATH')

    def test_absolute_source_rejected(self):
        changed=copy.deepcopy(self.manifest)
        changed['cases'][0]['directory']='/tmp'
        with self.assertRaises(FrameworkError) as e:
            evaluate_corpus(changed,FIXTURES)
        self.assertEqual(e.exception.code,'BENCHMARK_PATH')

    def test_unapproved_organizational_pack_cannot_claim_real_authority(self):
        self.assertEqual(self.observed['source_type'],'ALL_SYNTHETIC')
        self.assertEqual(self.observed['conclusion'],'NO CLAIM OF ARCHITECTURAL ACCURACY OR APPROVAL')

    def test_invalid_manifest_schema_rejected(self):
        changed=copy.deepcopy(self.manifest)
        changed['independent_expert_reviews']='VALIDATED'
        with self.assertRaises(FrameworkError) as e:
            check_manifest(changed)
        self.assertEqual(e.exception.code,'BENCHMARK_SCHEMA')

    def test_duplicate_check_rejected(self):
        changed=copy.deepcopy(self.manifest)
        changed['cases'][0]['expectations'].append(copy.deepcopy(changed['cases'][0]['expectations'][0]))
        with self.assertRaises(FrameworkError) as e:
            check_manifest(changed)
        self.assertEqual(e.exception.code,'BENCHMARK_SCHEMA')

    def test_review_form_is_blind_to_expected_values(self):
        form=expert_review_form(self.manifest)
        self.assertIn('BEFORE',form)
        self.assertNotIn('POTENTIAL_MANDATORY_CONFLICT',form)
        self.assertNotIn('DECLARED_ALIGNMENT_NOT_APPROVAL',form)

    def test_expert_briefs_hide_maintainer_ratings_and_expected_outcomes(self):
        briefs=expert_briefs(self.manifest,FIXTURES)
        serialized=json.dumps(briefs,ensure_ascii=False)
        self.assertEqual(len(briefs['cases']),6)
        for forbidden in ('synthetic_matches','evidence_bindings','architectural_judgement',
                          'POTENTIAL_VIOLATION_REVIEW_REQUIRED','DECLARED_ALIGNMENT_NOT_APPROVAL',
                          '"assessments"','"expectations"','"risky"','"guarded"'):
            self.assertNotIn(forbidden,serialized)
        self.assertIn('organization_context',serialized)

    def test_cli_runs_full_campaign_without_external_services(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'report'
            run=subprocess.run([sys.executable,'-m','iaf','benchmark-architectures',
                   '--manifest',str(MANIFEST),'--output',str(out)],
                   cwd=ROOT,text=True,capture_output=True,timeout=40, encoding='utf-8')
            self.assertEqual(run.returncode,0,run.stderr)
            r=json.loads(run.stdout)
            self.assertEqual(r['synthetic_checks'],39)
            self.assertEqual(r['software_check'],'MATCH')
            self.assertTrue((out/'BENCHMARK-REPORT.md').is_file())
            self.assertTrue((out/'EXPERT-REVIEW-FORM.md').is_file())
            self.assertTrue((out/'EXPERT-BRIEFS.json').is_file())
            self.assertTrue((out/'result.json').is_file())

    def test_blind_zip_excludes_predictions_and_answer_key(self):
        from tools.make_blind_review_kit import build
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'blind.zip'
            result=build(MANIFEST,target)
            self.assertEqual(result['cases'],6)
            with ZipFile(target) as zipf:
                names=zipf.namelist()
                self.assertFalse(any('manifest.json' in n or 'decision.json' in n or
                     'assessment.json' in n or 'result.json' in n for n in names))
                text=zipf.read('EXPERT-BRIEFS.json').decode()
                self.assertNotIn('POTENTIAL_VIOLATION_REVIEW_REQUIRED',text)
                self.assertNotIn('"assessments"',text)
                self.assertEqual(sum(n.endswith('.pptx') for n in names),6)

    def test_unexpected_outcome_cli_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'fixtures'
            shutil.copytree(FIXTURES,source)
            changed=load(source/'manifest.json')
            changed['cases'][0]['expectations'][0]['equals']=999
            (source/'manifest.json').write_text(json.dumps(changed,indent=2),encoding='utf8', newline='\n')
            out=Path(tmp)/'bad-result'
            proc=subprocess.run([sys.executable,'-m','iaf','benchmark-architectures',
                    '--manifest',str(source/'manifest.json'),'--output',str(out)],
                    cwd=ROOT,text=True,capture_output=True,timeout=40, encoding='utf-8')
            self.assertEqual(proc.returncode,3,proc.stderr)
            self.assertEqual(json.loads(proc.stdout)['software_check'],'MISMATCH')
            self.assertTrue((out/'result.json').is_file())



if __name__=='__main__':unittest.main()
