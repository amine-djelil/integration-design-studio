"""v1.25 — governance, evidence, knowledge and style reports: English by default, French on request."""
import json
import tempfile
import unittest
from pathlib import Path

from iaf import i18n
from iaf.architecture_assessment import analyze, render_report, run
from iaf.assurance import SCOPE_NOTICE, scope_notice
from iaf.facets import load as load_facets
from iaf.knowledge import load_index, reference_control_coverage, render_coverage
from iaf.organization_governance import evaluate, render
from iaf.styles import alternatives, load_style, render as render_style

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'examples/organization'
PPTX = ROOT / 'examples/evidence/synthetic-orders.pptx'
ASSESS = ROOT / 'examples/evidence/synthetic-assessment.json'
DECISION = ROOT / 'examples/decision/synthetic-order-decision.json'


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


class GovernanceReportLanguageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assessment = analyze(load(ASSESS), PPTX)
        cls.governance = evaluate(load(FOLDER / 'synthetic-organization-pack.json'),
                                  load(FOLDER / 'synthetic-organization-context.json'),
                                  load(DECISION), cls.assessment, FOLDER)
        index = load_index()
        cls.coverage = reference_control_coverage(index, 'erp-sync-api', [])
        cls.draft = alternatives(load_style('event-fanout'), load(DECISION)['brief'], index)

    def test_organization_governance_english_by_default(self):
        text = render(self.governance)
        self.assertTrue(text.startswith('# IAF — Assessment of organizational rules and decisions\n\n' + SCOPE_NOTICE))
        self.assertIn('## Declared exceptions', text)
        self.assertIn('the gap is still counted', text)
        self.assertNotIn('Dérogations', text)

    def test_organization_governance_in_french(self):
        with i18n.language('fr'):
            text = render(self.governance)
            notice = scope_notice()
        self.assertTrue(text.startswith('# IAF — Évaluation des règles et décisions organisationnelles\n\n' + notice))
        self.assertTrue(notice.startswith('> **Portée de ce document.**'))
        self.assertIn('## Dérogations déclarées', text)
        self.assertIn('| Alternative | Règle/ADR | Applicable | Cycle de vie |', text)
        self.assertIn('l’écart reste compté', text)
        self.assertIn('## Limites', text)

    def test_evidence_review_both_languages(self):
        english = render_report(self.assessment)
        self.assertIn('# IAF — Evidence review of the General Design', english)
        self.assertIn('Human decision: **NOT RECORDED**', english)
        with i18n.language('fr'):
            french = render_report(self.assessment)
        self.assertIn('# IAF — Revue des preuves du General Design', french)
        self.assertIn('Décision humaine : **NON ENREGISTRÉE**', french)
        self.assertIn('## Vérification de provenance des affirmations', french)
        # Machine statuses are never translated.
        self.assertIn(self.assessment['status'], french)

    def test_evidence_adr_draft_follows_language(self):
        with tempfile.TemporaryDirectory() as tmp:
            with i18n.language('fr'):
                run(ASSESS, PPTX, Path(tmp) / 'fr')
            run(ASSESS, PPTX, Path(tmp) / 'en')
            french = (Path(tmp) / 'fr' / 'ADR-DRAFT.md').read_text(encoding='utf-8')
            english = (Path(tmp) / 'en' / 'ADR-DRAFT.md').read_text(encoding='utf-8')
        self.assertIn('## Arbitrage', french)
        self.assertIn('## Arbitration', english)
        self.assertIn('Status: PROPOSED / HUMAN_REVIEW_REQUIRED', french)

    def test_knowledge_coverage_both_languages(self):
        english = render_coverage(self.coverage)
        self.assertIn('# IAF — Reference controls not addressed by the dossier', english)
        self.assertIn('[standard]', english)
        with i18n.language('fr'):
            french = render_coverage(self.coverage)
        self.assertIn('# IAF — Contrôles de référence non adressés par le dossier', french)
        self.assertIn('[norme]', french)
        self.assertIn('(proposée IAF)', french)
        self.assertIn('CONTROL_NOT_ADDRESSED', french)

    def test_style_alternatives_both_languages(self):
        english = render_style(self.draft)
        self.assertIn('# IAF — Candidate alternatives derived from the style', english)
        self.assertIn('Publish/subscribe with independent subscriptions', english)
        self.assertIn('Candidate derived from style event-fanout; references:', english)
        with i18n.language('fr'):
            french = render_style(self.draft)
        self.assertIn('# IAF — Alternatives candidates dérivées du style', french)
        self.assertIn('Publish/subscribe avec abonnements indépendants', french)
        self.assertIn('Candidat dérivé du style event-fanout ; références :', french)
        self.assertIn('Aucun candidat n’est préféré', french)
        # The JSON draft itself stays English.
        self.assertTrue(all('dérivé' not in o['description'] for o in self.draft['options']['alternatives']))

    def test_style_constants_are_english(self):
        from iaf.styles import _CANDIDATES
        letters = set('éèàçêûôùîœâëï')
        for candidates in _CANDIDATES.values():
            for c in candidates:
                for text in [c['title'], *c['benefits'], *c['drawbacks'], *c['assumptions']]:
                    self.assertFalse(letters & set(text), text)
                    with i18n.language('fr'):
                        self.assertNotEqual(i18n.tr(text), text, text)

    def test_facet_report_both_languages(self):
        report = load_facets().report(['ack_semantics', 'made_up_facet'])
        from iaf.facets import render_report as render_facets
        self.assertIn('# IAF — Facet vocabulary', render_facets(report))
        with i18n.language('fr'):
            self.assertIn('# IAF — Vocabulaire des facettes', render_facets(report))


if __name__ == '__main__':
    unittest.main()
