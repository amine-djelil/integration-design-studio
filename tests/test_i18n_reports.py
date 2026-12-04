"""v1.25: English reports by default, French through catalogue fragments in iaf/i18n_fr/."""
import ast
import json
import re
import unittest
from pathlib import Path

from iaf import i18n
from iaf.model import FrameworkError

ROOT = Path(__file__).resolve().parents[1]
FRENCH_LETTERS = re.compile(r'[éèàçêûôùîœâëï]')


def tr_literals():
    """Every string literal passed directly to tr(...) in iaf/*.py."""
    found = {}
    for path in sorted((ROOT / 'iaf').glob('*.py')):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and getattr(node.func, 'id', getattr(node.func, 'attr', None)) == 'tr'
                    and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                found.setdefault(node.args[0].value, path.name)
    return found


class CatalogueTests(unittest.TestCase):
    def test_default_is_english_and_switch_is_scoped(self):
        self.assertEqual(i18n.current(), 'en')
        with i18n.language('fr'):
            self.assertEqual(i18n.current(), 'fr')
        self.assertEqual(i18n.current(), 'en')
        with self.assertRaises(FrameworkError):
            with i18n.language('de'):
                pass

    def test_unknown_text_falls_back_to_english(self):
        with i18n.language('fr'):
            self.assertEqual(i18n.tr('A text nobody translated'), 'A text nobody translated')

    def test_fragments_merge_without_conflict(self):
        catalogue = i18n.load_catalogue()
        for english, french in catalogue.items():
            self.assertTrue(french.strip(), english)

    def test_every_tr_literal_has_a_french_entry(self):
        catalogue = i18n.load_catalogue()
        missing = {k: v for k, v in tr_literals().items() if k not in catalogue}
        self.assertEqual(missing, {})

    def test_placeholders_are_kept_in_translations(self):
        for english, french in i18n.load_catalogue().items():
            self.assertEqual(sorted(re.findall(r'{[a-z_0-9]*}', english)), sorted(re.findall(r'{[a-z_0-9]*}', french)), english)

    def test_catalogue_keys_are_english(self):
        for english in i18n.load_catalogue():
            self.assertFalse(FRENCH_LETTERS.search(english), english)


if __name__ == '__main__':
    unittest.main()
