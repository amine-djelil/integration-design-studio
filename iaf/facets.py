"""Versioned facet dictionary: one vocabulary for document claims, policies and warrants.

Facets are canonical attribute identifiers (snake_case) with aliases, a value type and
an optional unit. The dictionary lets the engine relate a document claim such as
`response-semantics`, a policy expectation such as `design.ack_semantics` and a
technical warrant attribute `ack_semantics` without free-text guessing. Unknown
facets are tolerated (the engine fails closed as before) but reported with the
closest known identifiers so that silent `NOT_EVALUATED` outcomes become visible.
"""
import difflib
import re
from pathlib import Path

from .i18n import tr
from .model import ID, STR, arr, fail, obj, read_json, validate

SCHEMA = 'facet-dictionary/0.1'
PACKAGED = Path(__file__).parent / 'knowledge' / 'facets.json'
TYPES = ['label', 'boolean', 'count', 'ms', 'seconds', 'messages_per_second', 'text']
FACET = obj({
    'id': ID, 'family': STR, 'type': {'enum': TYPES}, 'description': STR,
    'aliases': arr(STR), 'values': arr(STR),
}, ['id', 'family', 'type', 'description', 'aliases'])
DICTIONARY = obj({
    'schema': {'const': SCHEMA}, 'id': ID, 'version': STR, 'owner': STR,
    'facets': arr(FACET, 1),
})
_PREFIXES = ('design.', 'context.')


def _norm(text):
    return re.sub(r'[^a-z0-9]+', '_', str(text).strip().casefold()).strip('_')


class FacetDictionary:
    def __init__(self, data):
        validate(data, DICTIONARY)
        ids = [f['id'] for f in data['facets']]
        if len(set(ids)) != len(ids):
            fail('FACET_DUPLICATE', 'Duplicate facet id')
        self.data = data
        self.by_id = {f['id']: f for f in data['facets']}
        self.lookup = {}
        for facet in data['facets']:
            for name in [facet['id'], *facet['aliases']]:
                key = _norm(name)
                if key in self.lookup and self.lookup[key] != facet['id']:
                    fail('FACET_DUPLICATE', 'Alias bound to two facets: ' + name)
                self.lookup[key] = facet['id']

    @property
    def version(self):
        return self.data['version']

    def split_prefix(self, facet):
        for prefix in _PREFIXES:
            if facet.startswith(prefix):
                return prefix, facet[len(prefix):]
        return '', facet

    def canonical(self, facet):
        """Return the canonical id (prefix preserved) or the input unchanged if unknown."""
        prefix, bare = self.split_prefix(str(facet))
        known = self.lookup.get(_norm(bare))
        return prefix + known if known else str(facet)

    def is_known(self, facet):
        return self.lookup.get(_norm(self.split_prefix(str(facet))[1])) is not None

    def suggest(self, facet, n=3):
        bare = _norm(self.split_prefix(str(facet))[1])
        return difflib.get_close_matches(bare, list(self.lookup), n=n, cutoff=0.72)

    def describe(self, facet):
        return self.by_id.get(self.canonical(facet).split('.')[-1])

    def report(self, facets):
        """Classify a list of facet identifiers: known / alias / unknown with suggestions."""
        rows = []
        for facet in sorted(set(map(str, facets))):
            canonical = self.canonical(facet)
            if not self.is_known(facet):
                rows.append({'facet': facet, 'status': 'UNKNOWN', 'canonical': None,
                             'suggestions': [self.lookup[s] for s in self.suggest(facet)]})
            elif canonical != facet:
                rows.append({'facet': facet, 'status': 'ALIAS', 'canonical': canonical, 'suggestions': []})
            else:
                rows.append({'facet': facet, 'status': 'CANONICAL', 'canonical': canonical, 'suggestions': []})
        return {'schema': 'facet-report/0.1', 'dictionary': self.data['id'], 'version': self.version, 'rows': rows,
                'unknown': sum(r['status'] == 'UNKNOWN' for r in rows)}


_DEFAULT = None


def load(path=None):
    global _DEFAULT
    if path is not None:
        return FacetDictionary(read_json(path))
    if _DEFAULT is None:
        _DEFAULT = FacetDictionary(read_json(PACKAGED))
    return _DEFAULT


def collect_facets(assessment=None, decision=None, org_context=None, org_pack=None, rulebook=None,
                   context=None, warrants=None):
    """Gather every facet/attribute identifier used by a dossier's inputs."""
    found = set()
    if assessment:
        found.update(c['attribute'] for c in assessment.get('claims', []))
        found.update(f['attribute'] for c in assessment.get('controls', []) for f in c.get('required_facts', []))
    if org_context:
        found.update(f['facet'] for f in org_context.get('scope_facts', []))
        found.update(f['facet'] for o in org_context.get('options', []) for f in o.get('facts', []))
    if org_pack:
        for policy in org_pack.get('policies', []):
            found.add(policy['expectation']['facet']) if 'facet' in policy.get('expectation', {}) else None
            found.update(p['facet'] for p in policy.get('applies_when', []))
    if rulebook:
        for rule in rulebook.get('rules', []):
            found.update(rule.get('requested_facets', []))
            found.update(p['facet'] for p in rule['applies_when']['all'] + rule['applies_when']['any'])
    if context:
        found.update(f['facet'] for o in context.get('options', []) for f in o.get('facts', []))
    if warrants:
        found.update(c['attribute'] for c in warrants.get('checks', []))
    return sorted(found)


def render_report(report):
    lines = ['# ' + tr('IAF — Facet vocabulary'), '',
             tr('Dictionary `{dictionary}` version {version}; unknown facets: **{unknown}**.').format(
                 dictionary=report['dictionary'], version=report['version'], unknown=report['unknown']), '',
             tr('| Facet used | State | Canonical | Suggestions |'), '|---|---|---|---|']
    for r in report['rows']:
        lines.append(f"| {r['facet']} | {r['status']} | {r['canonical'] or '—'} | {', '.join(r['suggestions']) or '—'} |")
    lines += ['', tr('An unknown facet is not evaluated by the rules that name it: rename it to the canonical id or add it to the dictionary.'), '']
    return '\n'.join(lines)
