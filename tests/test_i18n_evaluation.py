"""v1.25: evaluation reports (benchmarks, expert metrics, context rules, LLM advisory) are English by default, French on request."""
import unittest

from iaf import i18n
from iaf.context_rule_corpus import render as render_corpus
from iaf.expert_metrics import render as render_metrics
from iaf.llm_review import render as render_advisory
from iaf.semantic_benchmark import render as render_mutations

ADVISORY = {'decision_result_sha256': 'a' * 64, 'request_sha256': 'b' * 64, 'findings': [
    {'id': 'a1', 'option_id': 'opt', 'criterion_id': 'crit', 'kind': 'EVIDENCE_GAP',
     'provenance_check': 'UNVERIFIED_OR_MISSING_EVIDENCE', 'observation': 'gap', 'claim_ids': [],
     'control_ids': [], 'assumptions': [], 'review_question': 'Which owner?', 'proposed_verification': 'Ask'}]}
METRICS = {'result_sha256': 'c' * 64, 'reviewers': [], 'limits': ['limit'],
           'summary': {'records': 0, 'blind_independent_records': 0, 'mean_rappel': None,
                       'mean_precision': None, 'total_apport': 0, 'go_no_go': 'NOT_MEASURABLE'}}
CORPUS = {'synthetic_cases': 1, 'synthetic_expectations_checked': 1, 'software_check': 'MATCH',
          'pairs': [], 'expert_review': 'NOT_PROVIDED'}
MUTATIONS = {'mutations_detected': 1, 'software_checks': 1, 'unrelated_criteria_preserved': 1,
             'cases': [{'case_id': 'c', 'criterion_id': 'k', 'injected_contradiction_detected': True,
                        'unrelated_criterion_not_falsely_flagged': False}]}


class EvaluationReportLanguageTests(unittest.TestCase):
    def test_english_by_default(self):
        text = render_advisory(ADVISORY)
        self.assertIn('# IAF — LLM-assisted review (advisory)', text)
        self.assertIn('Declared quotations: none listed', text)
        self.assertIn('Linked controls: no control', text)
        self.assertIn('# IAF — External review metrics', render_metrics(METRICS))
        self.assertIn('No independent opinion provided', render_corpus(CORPUS))
        mutations = render_mutations(MUTATIONS)
        self.assertIn('| c | k | YES | NO |', mutations)

    def test_french_on_request(self):
        with i18n.language('fr'):
            text = render_advisory(ADVISORY)
            metrics = render_metrics(METRICS)
            corpus = render_corpus(CORPUS)
            mutations = render_mutations(MUTATIONS)
        self.assertIn('# IAF — Revue assistée par LLM (consultative)', text)
        self.assertIn('Citations déclarées : aucune', text)
        self.assertIn('Contrôles liés : aucun', text)
        self.assertIn('## Observations à qualifier', text)
        self.assertIn('# IAF — Métriques de revue externe', metrics)
        self.assertIn('## Limites', metrics)
        self.assertIn('Aucun avis indépendant fourni', corpus)
        self.assertIn('| c | k | OUI | NON |', mutations)
        self.assertIn('# IAF — LLM-assisted review (advisory)', render_advisory(ADVISORY))


if __name__ == '__main__':
    unittest.main()
