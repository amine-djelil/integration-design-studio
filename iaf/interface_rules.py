"""Rules of an organization applied to the interfaces of a deck (ADR-040).

    outcomes = evaluate(interfaces, pack, reference_system)

A pack (``interface-rules/0.1``) is data: nothing in it is executed. Each rule gives, per interface, RESPECTED,
VIOLATED, NOT_CONCERNED or NOT_EVALUATED. A value that is missing, ambiguous or not readable for certain gives
NOT_EVALUATED with its reason, never RESPECTED.
"""
import re
import unicodedata

from .interface_inventory import FIELDS, _plain, _same, _volume
from .model import STR, arr, fail, obj, validate

SCHEMA = 'interface-rules/0.1'
SEVERITIES = ('blocker', 'condition', 'architecture', 'pending', 'settled', 'documentary', 'disagreement')
RESPECTED, VIOLATED, NOT_CONCERNED, NOT_EVALUATED = 'RESPECTED', 'VIOLATED', 'NOT_CONCERNED', 'NOT_EVALUATED'
REASONS = ('MISSING_VALUE', 'SEVERAL_VALUES', 'CLOSE_VALUE', 'VOLUME_UNREADABLE', 'NO_REFERENCE_SYSTEM', 'REFERENCE_AT_NEITHER_END',
           'REFERENCE_AT_BOTH_ENDS')
_SEVERAL = object()   # the interface gives several values and the row does not say which one
_AROUND_A_VOLUME = {'volume', 'volumes', 'volumetry', 'volumetrie', 'number', 'nombre', 'nb', 'of', 'de', 'per', 'par', 'a', 'max',
                    'peak', 'average', 'moyen', 'message', 'messages', 'msg', 'msgs', 'event', 'events', 'call', 'calls'}

_WORDS, _FIELD = arr(STR, 1), {'enum': list(FIELDS)}
_COMMON = {'id': STR, 'text': STR, 'source': STR, 'owner': STR, 'severity': {'enum': list(SEVERITIES)}}
_KINDS = {
    'required_field': {'patterns': _WORDS, 'field': _FIELD},
    'forbidden': {'systems': arr(STR, 2), 'field': {'enum': ['pattern', 'transport']}, 'values': _WORDS},
    'expected_pattern': {'direction': {'enum': ['outbound', 'inbound']}, 'patterns': _WORDS},
    'volume_limit': {'patterns': _WORDS, 'above': {'type': 'integer', 'minimum': 0}, 'units': _WORDS},
    'allowed_values': {'field': _FIELD, 'values': _WORDS},
    'identifier_format': {'formats': _WORDS},   # masks: # a digit, @ a letter, anything else itself
}
PACK = obj({'schema': {'const': SCHEMA}, 'id': STR, 'version': STR, 'title': STR,
            'classification': {'enum': ['synthetic', 'internal', 'restricted']},
            'rules': arr({'anyOf': [obj({**_COMMON, 'kind': {'const': kind}, **own}) for kind, own in _KINDS.items()]}, 1)})


def checked(pack):
    for n, rule in enumerate(pack.get('rules') or [] if isinstance(pack, dict) else []):
        if isinstance(rule, dict) and rule.get('kind') in _KINDS:   # names the wrong field, which anyOf cannot
            validate(rule, obj({**_COMMON, 'kind': STR, **_KINDS[rule['kind']]}), '$.rules[%d]' % n)
    validate(pack, PACK)
    ids = [r['id'] for r in pack['rules']]
    if len(ids) != len(set(ids)):
        fail('INTERFACE_RULES', 'Two rules have the same id')
    if any(r['kind'] == 'forbidden' and len({_same(s) for s in r['systems']}) != 2 for r in pack['rules']):
        fail('INTERFACE_RULES', 'A forbidden rule names a pair: two different systems')
    return pack


def _number(text, header, units):
    """The volume, when its number and its unit are certain: one number, and no other word than the unit."""
    known = {w for unit in units for w in _plain(unit)}
    number = re.fullmatch(r'(\d+(?:[.,]\d+)?)([^\d<>~+*±≈≤≥]*)', _volume(text))
    if not number:
        return None
    words = set(_plain(number.group(2)))
    where = words if words - _AROUND_A_VOLUME else words | set(_plain(header))
    return float(number.group(1).replace(',', '.')) if where & known and where <= known | _AROUND_A_VOLUME else None


def _matches(text, mask):
    text = ''.join('-' if unicodedata.category(c) == 'Pd' else c for c in text if unicodedata.category(c) != 'Cf')
    return len(text) == len(mask) and all(
        c in '0123456789' if m == '#' else c.isalpha() if m == '@' else c == m for c, m in zip(text, mask))


def _close(text, values):
    """The text holds every word of a value, and others: "WMS Lyon" for "WMS", "Event / File" for "File"."""
    return any(set(_plain(v)) and set(_plain(v)) <= set(_plain(text)) for v in values)


def unnamed_patterns(interfaces, pack):
    """Patterns of the deck that no rule names: a spelling missing from the pack looks like a rule that is respected."""
    named = {_same(v) for r in pack['rules'] for v in r.get('patterns', []) + (r.get('values', []) if r.get('field') == 'pattern' else [])}
    found = {_same(row['pattern']): row['pattern'] for item in interfaces for row in item['rows'] if row['pattern']}
    return [text for value, text in found.items() if value not in named]


def _judge(rule, row, key):
    """(outcome, reason, field) of one rule on one row."""
    kind = rule['kind']

    def one_of(field, values):
        return key(field, row[field]) in {key(field, v) for v in values}

    def unknown(*fields):
        return next(((NOT_EVALUATED, 'SEVERAL_VALUES' if row[f] is _SEVERAL else 'MISSING_VALUE', f)
                     for f in fields if row[f] is _SEVERAL or not row[f]), None)

    if kind in ('required_field', 'volume_limit'):
        if unknown('pattern'):
            return unknown('pattern')
        if not one_of('pattern', rule['patterns']):
            return NOT_CONCERNED, None, None
        if kind == 'required_field':
            return (RESPECTED if row[rule['field']] else VIOLATED), None, rule['field']   # several values are values
        if unknown('volume'):
            return unknown('volume')
        number = _number(row['volume'], row['volume_header'], rule['units'])
        return ((NOT_EVALUATED, 'VOLUME_UNREADABLE', 'volume') if number is None else
                (VIOLATED if number > rule['above'] else RESPECTED, None, 'volume'))
    if kind == 'forbidden':
        known = [f for f in ('source', 'target') if not unknown(f)]
        close = [f for f in known if not one_of(f, rule['systems']) and _close(row[f], rule['systems'])]
        ends = {key(f, row[f]) for f in known if f not in close}
        if ends - {key('source', s) for s in rule['systems']} or (len(known) - len(close) == 2 and len(ends) == 1):
            return NOT_CONCERNED, None, None
        field = rule['field']
        if unknown(field):
            return unknown(field)
        if not one_of(field, rule['values']):
            if not _close(row[field], rule['values']):
                return RESPECTED, None, None
            close.append(field)
        return unknown('source', 'target') or ((NOT_EVALUATED, 'CLOSE_VALUE', close[-1]) if close else (VIOLATED, None, field))
    if kind == 'expected_pattern':
        if not key.reference:
            return NOT_EVALUATED, 'NO_REFERENCE_SYSTEM', None
        if unknown('source', 'target'):
            return unknown('source', 'target')
        ends = [_same(row[f]) in key.reference for f in ('source', 'target')]
        if ends[0] == ends[1]:
            return NOT_EVALUATED, 'REFERENCE_AT_BOTH_ENDS' if ends[0] else 'REFERENCE_AT_NEITHER_END', None
        if ends[0] != (rule['direction'] == 'outbound'):
            return NOT_CONCERNED, None, None
        return unknown('pattern') or ((RESPECTED if one_of('pattern', rule['patterns']) else VIOLATED), None, 'pattern')
    field = 'identifier' if kind == 'identifier_format' else rule['field']
    if unknown(field):
        return unknown(field)
    good = any(_matches(row[field], mask) for mask in rule['formats']) if field == 'identifier' else one_of(field, rule['values'])
    return (RESPECTED if good else VIOLATED), None, field


class _Key:
    """Comparison of values; the confirmed spellings of the reference system are one system."""

    def __init__(self, reference_system):
        self.reference = {_same(s) for s in reference_system}

    def __call__(self, field, text):
        return '' if field in ('source', 'target') and _same(text) in self.reference else _same(text)


def _completed(rows):
    """Rows of one interface, each value a row does not give taken from the others when they agree."""
    out = []
    for row in rows:
        row = dict(row)
        for field in FIELDS:
            if not row[field]:
                others = [r for r in rows if r[field]]
                if len({_same(r[field]) for r in others}) > 1:
                    row[field] = _SEVERAL
                elif others:
                    row[field] = others[0][field]
                    if field == 'volume':
                        row['volume_header'] = others[0]['volume_header']
        out.append(row)
    return out


def evaluate(interfaces, pack, reference_system):
    """[{'rule', 'outcomes': [{'interface', 'at', 'outcome', 'reason', 'field', 'value'}]}], one outcome per interface: the
    worst of its rows. ``interfaces``: {'identifier', 'at', 'rows'}; a row maps 'identifier', every field and 'volume_header' to
    its text, '' when the deck gives none."""
    checked(pack)
    key, results = _Key(reference_system), []
    for rule in pack['rules']:
        outcomes = []
        for item in interfaces:
            judged = [(*_judge(rule, row, key), row) for row in _completed(item['rows'])]
            outcome, reason, field, row = min(judged, key=lambda j: (VIOLATED, NOT_EVALUATED, RESPECTED, NOT_CONCERNED).index(j[0]))
            value = row[field] if field and isinstance(row[field], str) else ''
            outcomes.append({'interface': item['identifier'], 'at': item['at'], 'outcome': outcome, 'reason': reason, 'field': field,
                             'value': value})
        results.append({'rule': rule, 'outcomes': outcomes})
    return results
