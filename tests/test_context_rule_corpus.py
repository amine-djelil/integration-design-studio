"""Synthetic corpus and declared expert-label protocol; no simulated expert approval."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from iaf.context_rule_corpus import check_corpus, evaluate_corpus, run
from iaf.model import FrameworkError, digest

ROOT=Path(__file__).resolve().parents[1]
BOOK=ROOT/'examples/contextual/synthetic-rulebook.json'
CORPUS=ROOT/'examples/contextual/synthetic-corpus.json'


class CorpusTests(unittest.TestCase):
    def setUp(self):
        self.book=json.loads(BOOK.read_text(encoding='utf-8'))
        self.corpus=json.loads(CORPUS.read_text(encoding='utf-8'))
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out=Path(self.temp.name)

    def error(self,code,fn,*args):
        with self.assertRaises(FrameworkError) as e:
            fn(*args)
        self.assertEqual(e.exception.code,code)

    def test_nine_contrasting_cases_and_54_hand_authored_expectations(self):
        result=evaluate_corpus(self.book,self.corpus)
        self.assertEqual(result['software_check'],'MATCH')
        self.assertEqual(result['synthetic_cases'],9)
        self.assertEqual(result['synthetic_expectations_checked'],54)
        self.assertEqual(result['expert_review'],'NOT_PROVIDED')
        self.assertEqual(result['architectural_validity'],'NOT_DECIDED')

    def test_tampered_expected_label_is_reported_not_masked(self):
        expected=self.corpus['cases'][0]['expected'][0]
        expected['applicability']='NOT_APPLICABLE'
        result=evaluate_corpus(self.book,self.corpus)
        self.assertEqual(result['software_check'],'MISMATCH')
        self.assertEqual(len(result['synthetic_mismatches']),1)

    def test_rules_changed_after_oracle_review_is_detected(self):
        self.corpus['rulebook_sha256']='0'*64
        self.error('CORPUS_STALE_RULEBOOK',check_corpus,self.corpus,self.book)

    def test_missing_rule_oracle_is_rejected(self):
        self.corpus['cases'][0]['expected'].pop()
        self.error('CORPUS_EXPECTED',check_corpus,self.corpus,self.book)

    def test_duplicate_scenario_id_is_rejected(self):
        self.corpus['cases'].append(copy.deepcopy(self.corpus['cases'][0]))
        self.error('CONTEXT_DUPLICATE',check_corpus,self.corpus,self.book)

    def test_case_classification_covered(self):
        self.corpus['classification']='internal'
        self.error('CORPUS_CLASSIFICATION',check_corpus,self.corpus,self.book)

    def test_label_with_one_reviewer_is_incomplete(self):
        labels={'schema':'contextual-expert-labels/0.1','corpus_sha256':digest(self.corpus),
                'reviews':[{'case_id':'01-erp-sync','rule_id':'ACK-SEMANTICS','reviewer_id':'architect-a',
                            'reviewed_on':'2026-11-06','applicability':'APPLICABLE','rationale':'Declared individual assessment'}]}
        r=evaluate_corpus(self.book,self.corpus,labels)['expert_review']
        self.assertEqual(r['state'],'REVIEW_INCOMPLETE')
        self.assertEqual(r['reviewer_identity_assurance'],'NOT_AUTHENTICATED')
        self.assertEqual(r['reviewer_independence_assurance'],'NOT_AUTHENTICATED')
        self.assertTrue(r['pairs_without_two_reviewers'])

    def test_conflicting_expert_votes_are_visible(self):
        labels={'schema':'contextual-expert-labels/0.1','corpus_sha256':digest(self.corpus),
                'reviews':[{'case_id':'01-erp-sync','rule_id':'ACK-SEMANTICS',
                            'reviewer_id':name,'reviewed_on':'2026-11-06','applicability':value,
                            'rationale':'Synthetic example, not a person'}
                           for name,value in [('reviewer-one','APPLICABLE'),('reviewer-two','NOT_APPLICABLE')]]}
        r=evaluate_corpus(self.book,self.corpus,labels)['expert_review']
        self.assertEqual(len(r['disagreements']),1)
        self.assertEqual(len(r['pairs_without_two_reviewers']),53)
        self.assertEqual(r['validation_claim'],'NONE')

    def test_two_identical_labels_do_not_authenticate_experts(self):
        labels={'schema':'contextual-expert-labels/0.1','corpus_sha256':digest(self.corpus),
                'reviews':[{'case_id':'01-erp-sync','rule_id':'ACK-SEMANTICS',
                            'reviewer_id':name,'reviewed_on':'2026-11-06','applicability':'APPLICABLE',
                            'rationale':'Test label'} for name in ['a','b']]}
        r=evaluate_corpus(self.book,self.corpus,labels)['expert_review']
        self.assertEqual(len(r['consensus']),1)
        self.assertEqual(r['consensus'][0]['engine_agrees'],True)
        self.assertEqual(r['reviewer_identity_assurance'],'NOT_AUTHENTICATED')

    def test_unknown_reviewer_pair_and_duplicate_votes_rejected(self):
        vote={'case_id':'no-case','rule_id':'ACK-SEMANTICS','reviewer_id':'a',
              'reviewed_on':'2026-11-06','applicability':'APPLICABLE','rationale':'test'}
        labels={'schema':'contextual-expert-labels/0.1','corpus_sha256':digest(self.corpus), 'reviews':[vote]}
        self.error('CORPUS_LABEL',evaluate_corpus,self.book,self.corpus,labels)
        vote['case_id']='01-erp-sync'
        labels['reviews'].append(copy.deepcopy(vote))
        self.error('CORPUS_LABEL',evaluate_corpus,self.book,self.corpus,labels)

    def test_stale_label_pin_rejected(self):
        labels={'schema':'contextual-expert-labels/0.1','corpus_sha256':'0'*64,'reviews':[]}
        self.error('CORPUS_STALE_LABELS',evaluate_corpus,self.book,self.corpus,labels)

    def test_future_label_date_rejected(self):
        labels={'schema':'contextual-expert-labels/0.1','corpus_sha256':digest(self.corpus),
                'reviews':[{'case_id':'01-erp-sync','rule_id':'ACK-SEMANTICS','reviewer_id':'a',
                            'reviewed_on':'2099-01-01','applicability':'APPLICABLE','rationale':'test'}]}
        self.error('CORPUS_LABEL',evaluate_corpus,self.book,self.corpus,labels)

    def test_corpus_replay_and_cli(self):
        r=evaluate_corpus(self.book,self.corpus)
        self.assertEqual(r,evaluate_corpus(copy.deepcopy(self.book),copy.deepcopy(self.corpus)))
        out=self.out/'report'
        run(BOOK,CORPUS,out)
        self.assertTrue((out/'EXPERT-REVIEW-FORM.md').exists())
        self.assertEqual(json.loads((out/'EXPERT-LABELS-TEMPLATE.json').read_text(encoding='utf-8'))['reviews'],[])
        self.assertIn('No independent opinion provided',(out/'CORPUS-REPORT.md').read_text(encoding='utf-8'))
        self.error('OUTPUT_EXISTS',run,BOOK,CORPUS,out)


if __name__=='__main__':
    unittest.main()
