"""The packaged iaf/schemas directory is exactly the output of `python -m iaf schemas`."""
from pathlib import Path
import tempfile
import unittest

from iaf.cli_core import all_schemas, handle_schemas

ROOT = Path(__file__).resolve().parents[1]
PUBLISHED = ROOT / 'iaf' / 'schemas'


class PublishedSchemasTest(unittest.TestCase):
    def test_exported_names_are_unique(self):
        names = [name for group in all_schemas() for name in group]
        self.assertEqual(len(names), len(set(names)))

    def test_published_set_equals_generated_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, code = handle_schemas(type('Args', (), {'output': tmp})())
            self.assertEqual(code, 0)
            generated = {p.name: p.read_bytes() for p in Path(tmp).iterdir()}
        published = {p.name: p.read_bytes() for p in PUBLISHED.iterdir() if p.is_file()}
        self.assertEqual(result['schemas'], len(generated))
        self.assertEqual(sorted(generated), sorted(published),
                         'regenerate with: python -m iaf schemas --output iaf/schemas')
        drift = sorted(name for name in generated if generated[name] != published[name])
        self.assertEqual(drift, [], 'regenerate with: python -m iaf schemas --output iaf/schemas')


if __name__ == '__main__':
    unittest.main()
