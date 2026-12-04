"""v1.25: Studio design dossier, guided entry, behaviour and workbench texts in English by default, French on demand."""
from pathlib import Path
import tempfile
import unittest

from iaf import i18n
from iaf.guidance import NAMES, load
from iaf.intake import guide, collect, QUESTIONS
from iaf.model import read_json
from iaf.pilot import contract_checks, contract_check_lines, demo_input
from iaf.report import markdown
from iaf.store import Store

ROOT = Path(__file__).resolve().parents[1]


class StudioLanguageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.intake = read_json(ROOT / 'examples/guided/intake.json')
        self.answers = read_json(ROOT / 'examples/guided/answers.json')

    def guided(self, name, lang):
        with i18n.language(lang):
            guide(self.root / name, intake=self.intake, answers=self.answers, classification='synthetic')
        return self.root / name

    def test_design_and_guide_are_english_by_default(self):
        folder = self.guided('en', 'en')
        design = (folder / 'project/DESIGN.md').read_text(encoding='utf-8')
        self.assertTrue(design.startswith('# Proposed design'))
        for heading in ('## Architectural options', '## Requirement justification', '## Proposed behaviour',
                        '# Review dossier — ', '## Expected arbitrations'):
            self.assertIn(heading, design)
        self.assertIn('### Durable asynchronous delivery', design)
        guide_text = (folder / 'GUIDE.md').read_text(encoding='utf-8')
        self.assertTrue(guide_text.startswith('# Prepare the design'))
        self.assertNotIn('Préparer', guide_text)

    def test_design_and_guide_render_in_french_on_demand(self):
        folder = self.guided('fr', 'fr')
        design = (folder / 'project/DESIGN.md').read_text(encoding='utf-8')
        self.assertTrue(design.startswith('# Design proposé'))
        for heading in ('## Options architecturales', '## Justification des exigences', '## Comportement proposé',
                        '# Dossier de revue — ', '## Arbitrages attendus'):
            self.assertIn(heading, design)
        # Generated English design data is shown in French through the catalogue.
        self.assertIn('### Remise asynchrone durable', design)
        self.assertIn('Réexaminer si : Changement de délai', design)
        guide_text = (folder / 'GUIDE.md').read_text(encoding='utf-8')
        self.assertTrue(guide_text.startswith('# Préparer le design'))
        self.assertIn('Design proposé : project/DESIGN.md', guide_text)

    def test_stored_results_do_not_depend_on_the_report_language(self):
        english, french = self.guided('a', 'en'), self.guided('b', 'fr')
        for name in ('need.json', 'options.json', 'justifications.json', 'behavior.json'):
            self.assertEqual(read_json(english / name), read_json(french / name), name)
        self.assertEqual(read_json(english / 'project/design.json')['proposal'],
                         read_json(french / 'project/design.json')['proposal'])
        doc = read_json(french / 'project/design.json')
        store = Store(french / 'project/workspace')
        validation = store.get(store.get(doc['run'])['content']['validation'])['content']
        self.assertFalse(any('Une déclaration' in f['message'] for f in validation['checks']))
        with i18n.language('fr'):
            self.assertIn('## Contrôles et analyses', markdown(store, doc['run']))
        self.assertIn('## Controls and analyses', markdown(store, doc['run']))

    def test_pending_questions_are_stored_in_english_and_prompted_in_french(self):
        guide(self.root / 'q', objective='Route an order.')
        stored = read_json(self.root / 'q/questions.json')['questions']
        self.assertEqual(stored[0]['question'], QUESTIONS['source'])
        with i18n.language('fr'):
            text_answers = iter(['?'] * len(QUESTIONS))
            prompts = []
            def ask(prompt):
                prompts.append(prompt)
                return next(text_answers)
            messages = []
            collect(read_json(self.root / 'q/intake.json'), None, ask, messages.append)
        self.assertTrue(prompts[0].startswith('Quel système émet les données ?'))
        self.assertIn('Les réponses ne constituent pas une approbation', messages[0])

    def test_pilot_contract_lines_follow_language_but_records_stay_english(self):
        data = demo_input()
        records = contract_checks(data)
        self.assertIn('Contract compatible with the published subset of the local validator.',
                      [r['message'] for r in records])
        with i18n.language('fr'):
            self.assertEqual(contract_checks(data), records)
            lines = contract_check_lines(data)
        self.assertIn('- PASS : Contrat compatible avec le sous-ensemble publié du validateur local.', lines)
        self.assertIn('- PASS: Contract compatible with the published subset of the local validator.',
                      contract_check_lines(data))

    def test_guidance_has_an_english_default_and_a_french_copy(self):
        for name in NAMES:
            english = load(name)
            with i18n.language('fr'):
                french = load(name)
            self.assertTrue(english['instructions'].startswith('# Procedure ' + name + ' version 1'))
            self.assertTrue(french['instructions'].startswith('# Procédure ' + name + ' version 1'))
            self.assertNotEqual(english['sha256'], french['sha256'])


if __name__ == '__main__':
    unittest.main()
