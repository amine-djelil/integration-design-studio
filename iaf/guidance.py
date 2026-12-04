"""Versioned project procedures for assistants, not personal installed skills."""
import hashlib
from pathlib import Path
from .model import PROVIDER, fail
from . import i18n

NAMES = ('integration-review', 'mapping-review', 'transport-review', 'orchestration-review')


def load(name):
    if name not in NAMES:
        fail('GUIDANCE_UNKNOWN', 'Unknown project procedure')
    folder = Path(__file__).parent / 'guidance'
    # v1.25: English by default; the French copy <name>.fr.md is used when the language is fr.
    path = folder / (name + '.md')
    if i18n.current() == 'fr' and (folder / (name + '.fr.md')).is_file():
        path = folder / (name + '.fr.md')
    raw = path.read_bytes()
    return {'id': name, 'version': '1', 'sha256': hashlib.sha256(raw).hexdigest(),
            'instructions': raw.decode('utf-8'), 'output_contract': PROVIDER,
            'status': 'project guidance; not an installed ChatGPT skill'}
