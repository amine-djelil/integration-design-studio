"""T-C01 / T-B01 — every review deliverable and both review screens state the same scope."""
from pathlib import Path
import tempfile
import unittest

from iaf import i18n
from iaf.assurance import SCOPE_NOTICE, scope_notice
from iaf.review_workbench import ReviewWorkbench, example

UI = Path(__file__).resolve().parents[1] / 'iaf' / 'ui'


class ScopeNoticeTests(unittest.TestCase):
    def test_notice_is_english_by_default_and_french_on_request(self):
        # v1.25: SCOPE_NOTICE is the English source; scope_notice() follows the report language.
        self.assertTrue(SCOPE_NOTICE.startswith('> **Scope of this document.**'))
        self.assertEqual(scope_notice(), SCOPE_NOTICE)
        with i18n.language('fr'):
            self.assertTrue(scope_notice().startswith('> **Portée de ce document.**'))
            self.assertIn('Il ne porte aucun jugement d’architecture', scope_notice())

    def test_every_english_workbench_report_carries_the_english_notice_under_its_title(self):
        with tempfile.TemporaryDirectory() as root:
            bench = ReviewWorkbench(root, demonstration=True)
            meta = bench.create(example())
            reports = {k: v for k, v in bench.get(meta['id'])['reports'].items() if k.endswith('.md')}
            folder = Path(root) / 'dossiers' / meta['id']
            reports['evidence/REVIEW.md'] = (folder / 'evidence' / 'REVIEW.md').read_text(encoding='utf-8')
        self.assertGreaterEqual(len(reports), 8)
        for name, text in reports.items():
            with self.subTest(report=name):
                self.assertIn(SCOPE_NOTICE, text)
                head = [l for l in text.splitlines() if l.strip()]
                title = next(i for i, l in enumerate(head) if l.startswith('# '))
                self.assertEqual(head[title + 1], SCOPE_NOTICE)

    def test_studio_screens_state_the_scope_and_no_unfounded_ai_claim(self):
        index = (UI / 'index.html').read_text(encoding='utf-8')
        review = (UI / 'review.html').read_text(encoding='utf-8')
        for page in (index, review):
            self.assertIn('id="scope-notice"', page)
            self.assertIn('it makes no architectural judgement', page)
        self.assertNotIn('IA optionnelle', index)
        self.assertIn('href="/review"', index)

    def test_ui_is_english_with_a_french_catalogue(self):
        # v1.24: English in the code and pages; French comes only from the i18n.js catalogue.
        i18n = (UI / 'i18n.js').read_text(encoding='utf-8')
        self.assertIn('il ne porte aucun jugement d’architecture', i18n)
        for name in ('index.html', 'review.html'):
            page = (UI / name).read_text(encoding='utf-8')
            self.assertIn('<html lang="en">', page)
            self.assertLess(page.index('/i18n.js'), page.index('.js" defer></script><script') + 1)
            self.assertNotIn('il ne porte aucun jugement', page)


if __name__ == '__main__':
    unittest.main()
