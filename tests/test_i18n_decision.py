"""v1.25: decision-review family reports are English by default and French on request."""
import tempfile
import unittest
from pathlib import Path

from iaf import i18n
from iaf.decision_evaluation import run
from iaf.model import read_json
from iaf.technical_benchmark import evaluate_corpus, render as render_bench
from iaf.technical_expert_reviews import blank_template, compare, render as render_experts

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / 'examples'

# report file -> (English heading, French heading)
HEADINGS = {
    'DECISION-REVIEW.md': ('# IAF — Architecture dossier review:', '# IAF — Revue de dossier d\'architecture :'),
    'HLD-DRAFT.md': ('# IAF — High Level Design (draft)', '# IAF — High Level Design (brouillon)'),
    'DETAILED-DESIGN-DRAFT.md': ('## 2. Interface contracts', '## 2. Contrats d’interface'),
    'DESIGN-COVERAGE.md': ('# IAF — Design dossier coverage', '# IAF — Couverture du dossier de conception'),
    'ADR-DRAFT.md': ('* Criterion ', '* Critère '),
    'STRESS-REVIEW.md': ('# IAF — Robustness test of architecture choices', '# IAF — Épreuve de robustesse des choix d’architecture'),
    'DEPENDENCY-REVIEW.md': ('# IAF — Dependencies between design criteria', '# IAF — Dépendances entre critères de conception'),
    'ARCHITECTURE-DESIGN-ANNEX.md': ('# Architecture — design annex from the review', '# Architecture — annexe de conception issue de la revue'),
}


def write_reports(target):
    return run(EX / 'decision/synthetic-order-decision.json', EX / 'evidence/synthetic-orders.pptx',
               EX / 'evidence/synthetic-assessment.json', target,
               stress_file=EX / 'stress/synthetic-order-stress.json',
               dependencies_file=EX / 'decision/synthetic-order-dependencies.json',
               design_details_file=EX / 'decision/synthetic-order-design-details.json')


class DecisionReportLanguageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        write_reports(root / 'en')
        with i18n.language('fr'):
            write_reports(root / 'fr')
        cls.en, cls.fr = root / 'en', root / 'fr'

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_reports_are_english_by_default(self):
        for name, (english, french) in HEADINGS.items():
            text = (self.en / name).read_text(encoding='utf-8')
            self.assertIn(english, text, name)
            self.assertNotIn(french, text, name)
        self.assertIn('## Common criteria matrix', (self.en / 'DECISION-REVIEW.md').read_text(encoding='utf-8'))

    def test_reports_are_french_on_request(self):
        for name, (english, french) in HEADINGS.items():
            text = (self.fr / name).read_text(encoding='utf-8')
            self.assertIn(french, text, name)
            self.assertNotIn(english, text, name)
        self.assertIn('## Matrice commune des critères', (self.fr / 'DECISION-REVIEW.md').read_text(encoding='utf-8'))
        self.assertIn('- Exigences liées :', (self.fr / 'DETAILED-DESIGN-DRAFT.md').read_text(encoding='utf-8'))

    def test_machine_fields_stay_untranslated(self):
        self.assertEqual(read_json(self.en / 'result.json'), read_json(self.fr / 'result.json'))
        self.assertEqual(read_json(self.en / 'DESIGN-DOSSIER.json'), read_json(self.fr / 'DESIGN-DOSSIER.json'))
        fr = (self.fr / 'DECISION-REVIEW.md').read_text(encoding='utf-8')
        self.assertIn('REVISION_REQUIRED', fr)


class TechnicalReportLanguageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base, tech = EX / 'architecture_benchmark', EX / 'technical_warrants'
        cls.bench = evaluate_corpus(read_json(tech / 'manifest.json'), read_json(base / 'manifest.json'), base, tech)
        cls.experts = compare(blank_template(cls.bench), cls.bench)

    def test_technical_reports_switch_language(self):
        self.assertIn('# IAF — Technical bench outside organizational policies', render_bench(self.bench))
        self.assertIn('**Independent architectural validity: NOT ESTABLISHED.**', render_experts(self.experts))
        with i18n.language('fr'):
            self.assertIn('# IAF — Bench technique hors politiques organisationnelles', render_bench(self.bench))
            text = render_experts(self.experts)
            self.assertIn('**Validité architecturale indépendante : NON ÉTABLIE.**', text)
            # Limitations are stored in English in the result and translated only in the rendered text.
            self.assertIn('Aucun constat ne vaut approbation d’architecture.', text)
        self.assertIn('No findings constitute architecture approval.', self.experts['limitations'])


if __name__ == '__main__':
    unittest.main()
