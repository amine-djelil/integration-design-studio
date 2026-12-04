"""Declarative starter briefs for common topologies (v1.27, audit finding T-E03).

``iaf/brief_catalog/*.json`` holds versioned ``brief-catalog/0.1`` catalogues. Each entry is a
*starter*: a ``design-brief/0.1`` (requirements, participants, contracts, steps, unknowns) plus
the few Studio need fields it can seed. Entries cite public references by title, URL and
section only; no claim of a source is reproduced or certified.

Limits, stated on purpose:
- a starter structures the need; it is not a design, a recommendation or an approval;
- ADR-035: an entry names the matching Studio catalogue pattern (``studio.pattern``) and the
  guided answers it implies (``studio.need``); the Studio proposes that pattern among its
  candidates, it never chooses it;
- contract fingerprints are placeholders until the real contracts are provided.
"""
from pathlib import Path

from .model import BOOL, ID, STR, arr, fail, obj, read_json, validate
from .design_contracts import BRIEF, check_brief

SCHEMA = 'brief-catalog/0.1'
DIRECTORY = Path(__file__).parent / 'brief_catalog'
NULL = {'type': 'null'}
REFERENCE = obj({'title': STR, 'url': {'type': 'string', 'pattern': r'^https://[^\s]+$'}, 'section': STR,
                 'publisher': STR})
STUDIO = obj({'objective': STR, 'business_object': STR, 'acceptance': STR, 'source_hint': STR, 'target_hint': STR,
              'response_required': {'anyOf': [BOOL, NULL]}, 'transformation_required': {'anyOf': [BOOL, NULL]},
              'pattern': ID, 'need': obj({key: {'anyOf': [BOOL, NULL]} for key in
                                          ('fan_out', 'batch_files', 'multi_step', 'compensation_possible', 'system_composition')}, [])},
             ['objective', 'business_object', 'acceptance', 'source_hint', 'target_hint', 'response_required',
              'transformation_required'])
ENTRY = obj({'id': ID, 'version': STR, 'topology': STR, 'title': STR, 'summary': STR,
             'review_style': {'anyOf': [ID, NULL]}, 'studio': STUDIO, 'brief': BRIEF,
             'references': arr(REFERENCE, 1), 'limits': arr(STR, 1)})
CATALOG = obj({'schema': {'const': SCHEMA}, 'id': ID, 'version': STR, 'owner': STR,
               'assurance': {'const': 'starter-not-a-design'}, 'checked_on': {'type': 'string', 'pattern': r'^\d{4}-\d{2}-\d{2}$'},
               'scope': STR, 'entries': arr(ENTRY, 1)})


def check_catalog(catalog):
    """Validate a catalogue: schema, unique ids, every brief accepted by ``check_brief``."""
    from .styles import STYLE_IDS
    validate(catalog, CATALOG)
    seen = set()
    for entry in catalog['entries']:
        if entry['id'] in seen:
            fail('CATALOG_DUPLICATE', 'Duplicate starter brief: ' + entry['id'])
        seen.add(entry['id'])
        if entry['review_style'] is not None and entry['review_style'] not in STYLE_IDS:
            fail('CATALOG_REFERENCE', 'Unknown review style in ' + entry['id'])
        check_brief(entry['brief'])
        if entry['studio']['objective'] != entry['brief']['objective']:
            fail('CATALOG_CONSISTENCY', 'Studio objective differs from the brief objective in ' + entry['id'])
        if 'pattern' in entry['studio']:
            from .studio_patterns import catalogue
            pattern = catalogue().get(entry['studio']['pattern'])
            if pattern is None or pattern['studio']['starter'] != entry['id']:
                fail('CATALOG_REFERENCE', 'Starter and Studio pattern do not name each other in ' + entry['id'])
    return catalog


def load(directory=DIRECTORY):
    """Every catalogue file, validated, merged in file-name order (entry ids unique overall)."""
    catalogs = [check_catalog(read_json(path)) for path in sorted(Path(directory).glob('*.json'))]
    entries, seen = [], set()
    for catalog in catalogs:
        for entry in catalog['entries']:
            if entry['id'] in seen:
                fail('CATALOG_DUPLICATE', 'Duplicate starter brief across catalogues: ' + entry['id'])
            seen.add(entry['id'])
            entries.append({**entry, 'catalog': {'id': catalog['id'], 'version': catalog['version'],
                                                 'checked_on': catalog['checked_on']}})
    return {'schema': SCHEMA, 'assurance': 'starter-not-a-design',
            'scope': catalogs[0]['scope'] if catalogs else '', 'entries': entries}
