"""v1.24: the UI is written in English; French is a complete catalogue in i18n.js."""
import json
import re
import unittest
from pathlib import Path

UI = Path(__file__).resolve().parents[1] / 'iaf/ui'
SCRIPTS = ('app.js', 'home.js', 'review.js', 'review-forms.js', 'review-forms-org.js', 'review-forms-design.js', 'review-forms-risk.js',
           'dossier-store.js', 'studio-patterns.js', 'source-links.js', 'prefill.js', 'interfaces.js')
SAME_IN_BOTH = {'DOSSIER · VERSION ', 'transformation'}
FRENCH_LETTERS = re.compile(r'[éèàçêûôùîœâëï]')


def catalogue():
    src = (UI / 'i18n.js').read_text(encoding='utf-8')
    start = src.index('const IAF_FR = ') + len('const IAF_FR = ')
    merged = json.loads(src[start:src.index('\n};', start) + 2])
    # v1.27 (T-E03): i18n.js may also hold task blocks merged with Object.assign(IAF_FR, {...}).
    for m in re.finditer(r'Object\.assign\(IAF_FR, (\{.*?\n\})\);', src, re.S):
        extra = json.loads(m.group(1))
        assert not {k for k in extra if k in merged and merged[k] != extra[k]}, sorted(extra)
        merged.update(extra)
    # v1.27: each extra form script merges its own French strings (Object.assign(IAF_FR, {...})).
    for name in SCRIPTS:
        text = (UI / name).read_text(encoding='utf-8')
        m = re.search(r'Object\.assign\(IAF_FR, (\{.*?\n\})\);', text, re.S)
        if m:
            extra = json.loads(m.group(1))
            clash = {k for k in extra if k in merged and merged[k] != extra[k]}
            assert not clash, (name, sorted(clash))
            merged.update(extra)
    return merged


class UiLanguageTests(unittest.TestCase):
    def test_every_translated_call_has_a_french_entry(self):
        fr = catalogue()
        calls = set()
        for name in SCRIPTS:
            for m in re.finditer(r'\btr\(("(?:[^"\\]|\\.)*")\)', (UI / name).read_text(encoding='utf-8')):
                calls.add(json.loads(m.group(1)))
        self.assertGreater(len(calls), 300)
        self.assertEqual(sorted(c for c in calls if c not in fr and c not in SAME_IN_BOTH), [])
        self.assertTrue(all(isinstance(v, str) and v for v in fr.values()))

    def test_no_french_left_in_code_or_pages(self):
        for name in SCRIPTS + ('index.html', 'review.html'):
            text = (UI / name).read_text(encoding='utf-8')
            text = re.sub(r'<script.*?</script>|<style.*?</style>', '', text, flags=re.S)
            text = re.sub(r'Object\.assign\(IAF_FR, \{.*?\n\}\);', '', text, flags=re.S)  # v1.27: a form script's own French block
            leftovers = sorted(set(FRENCH_LETTERS.findall(text)))
            self.assertEqual(leftovers, [], name)

    def test_language_loader_comes_first_and_defaults_to_english(self):
        src = (UI / 'i18n.js').read_text(encoding='utf-8')
        self.assertIn("return lang || 'en';", src)
        for name, first in (('index.html', '/app.js'), ('review.html', '/review.js')):
            page = (UI / name).read_text(encoding='utf-8')
            self.assertLess(page.index('/i18n.js'), page.index(first))


if __name__ == '__main__':
    unittest.main()
