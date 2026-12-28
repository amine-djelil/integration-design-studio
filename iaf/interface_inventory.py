"""Interface inventory of a PowerPoint deck, and its checks (ADR-038).

Three plain functions, usable without the interface:

    tables = read_tables(path)                      # iaf.pptx_tables
    proposal = propose(tables, path)                # what the user confirms or corrects
    result = inventory(tables, confirmation)        # interface-inventory/0.1

``propose`` guesses and decides nothing: ``inventory`` runs on what the user confirmed, and records it. A finding
is an observation to confirm. It creates no fact, changes no verdict and approves nothing.
"""
import re
import unicodedata

from .architecture_assessment import _normalize, extract_slide_text
from .model import SHA, STR, arr, fail, obj, validate
from .pptx_tables import NONE, WHOLE

SCHEMA = 'interface-inventory/0.1'
FIELDS = ('source', 'target', 'object', 'direction', 'pattern', 'transport', 'volume')
ENDS = 'source_target'   # one column for both ends, such as "ERP -> CRM"
ROLES = ('identifier',) + FIELDS + (ENDS, 'other')
USES = ('list', 'continues', 'repeats', 'ignore')
CHECKS = ('COUNT_MISMATCH', 'DUPLICATE_IDENTIFIER', 'DIVERGENT_VALUES', 'EMPTY_FIELD', 'VALUE_TO_SPECIFY',
          'DIRECTION_MISMATCH', 'STRUCK_ROW', 'PARTLY_STRUCK_ROW')
_WORDS = {   # header words, accents removed, all words of an entry needed; the first role with a match wins
    'volume': ('volume', 'volumes', 'volumetry', 'volumetrie', 'msgs', 'messages', 'nb', 'load', 'per day', 'par jour'),
    'direction': ('direction', 'dir', 'sens', 'in out', 'i o', 'e s'),
    'source': ('source', 'sender', 'producer', 'emetteur', 'provider', 'publisher', 'from', 'origin', 'origine', 'depart',
               'sending', 'emettrice', 'producteur', 'upstream', 'amont'),
    'target': ('target', 'receiver', 'consumer', 'destination', 'destinataire', 'recepteur', 'subscriber', 'cible',
               'arrivee', 'to', 'vers', 'receiving', 'receptrice', 'consommateur', 'downstream', 'aval'),
    'pattern': ('pattern', 'patterns', 'mode', 'style', 'exchange type', 'type echange', 'integration type', 'type integration',
                'sync async', 'synchrone asynchrone', 'scenario'),
    'transport': ('transport', 'protocol', 'protocole', 'technology', 'technologie', 'channel', 'canal', 'api topic'),
    'object': ('object', 'objet', 'data', 'donnee', 'donnees', 'payload', 'entity', 'entite'),
    'identifier': ('id', 'ref', 'reference', 'identifier', 'identifiant', 'code'),
}
_WEAK_IDENTIFIER = ('interface', 'flow', 'flux', 'n', 'no', 'num', 'numero', 'key')   # an identifier only when no other column is one
_NUMBERING = ('n', 'no', 'num', 'numero')   # a header made of these only numbers the rows: "#", "N°"
_INTERFACE, _NAME = {'interface', 'interfaces', 'flow', 'flows', 'flux'}, {'name', 'nom', 'code', 'id'}
_TO_SPECIFY = ('tbd', 'tbc')
_TO_SPECIFY_PHRASES = ('a definir ', 'a preciser ', 'to be defined ', 'to be confirmed ', 'to be specified ')   # words may follow
_ARROW = re.compile(r'\s*(?<!<)(?:[-=\u2013\u2014]+>|[\u2192\u21d2\u27a1\u2794])\s*|\s+>\s+')
_TOWARDS = re.compile(_ARROW.pattern + r'|\s+(?:to|vers)\s+', re.IGNORECASE)   # a direction written "A to B"
_OUTBOUND, _INBOUND = ('outbound', 'out', 'sortant', 'sortante'), ('inbound', 'in', 'entrant', 'entrante')
_ANNOUNCED = re.compile(r'(?<![\w.,-])(\d{1,3}) (?:[^\W\d]+ )?(?:interfaces|flows|flux)\b'
                        r'|\b(?:number of |nombre d(?:e |\W))(?:interfaces|flows|flux) ?: ?(\d{1,3})(?![\w.,-]*\d)')

_N = {'type': 'integer', 'minimum': 1}
_COUNT = {'type': 'integer', 'minimum': 0}
_OR_NULL = {'type': 'null'}
_AT = arr(obj({'slide': _N, 'table': _N, 'row': _N, 'quote': {'type': 'string'}}, ['slide']))   # the slide alone: announced number
CONFIRMATION = obj({
    'tables': arr(obj({'slide': _N, 'table': _N, 'use': {'enum': list(USES)}, 'header_rows': arr(_N),
                       'roles': arr({'enum': list(ROLES)}, 1)})),
    'reference_system': arr(STR),
    'required': arr({'enum': list(FIELDS)}),
    'announced': {'anyOf': [obj({'number': _COUNT, 'slide': _N}), _OR_NULL]},
})
INVENTORY = obj({
    'schema': {'const': SCHEMA}, 'source_sha256': SHA, 'confirmation': CONFIRMATION,
    'interfaces': arr(obj({'identifier': {'anyOf': [STR, _OR_NULL]}, 'status': {'enum': ['ACTIVE', 'STRUCK']},
                           'values': obj({f: {'type': 'string'} for f in FIELDS}, []), 'at': _AT})),
    'counts': obj({'announced': {'anyOf': [_COUNT, _OR_NULL]}, 'active': _COUNT, 'struck': _COUNT,
                   'without_identifier': _COUNT}),
    'findings': arr(obj({'check': {'enum': list(CHECKS)}, 'interface': {'anyOf': [STR, _OR_NULL]},
                         'field': {'anyOf': [{'enum': list(ROLES)}, _OR_NULL]}, 'values': arr(STR), 'at': _AT})),
    'not_evaluated': arr(obj({'check': {'enum': list(CHECKS)}, 'interface': {'anyOf': [STR, _OR_NULL]},
                              'field': {'enum': list(FIELDS)}, 'reason': STR, 'at': _AT})),
    'skipped_rows': _AT,
})


def _plain(text):
    text = ''.join(c for c in unicodedata.normalize('NFKD', text) if not unicodedata.combining(c))
    return re.sub(r'[\W_]+', ' ', text.casefold()).split()


def _same(value):
    """Comparison key of a cell: case, spacing, invisible characters and the kind of dash ignored."""
    text = ''.join(c for c in _normalize(value) if unicodedata.category(c) != 'Cf')
    return ' '.join(re.sub(r'[\u2010-\u2015\u2212]', '-', text).split())


def _volume(value):
    """Comparison key of a volume: a space, comma or point followed by three digits is a thousands separator."""
    return re.sub(r'(?<=\d)[ ,.](?=\d{3}(?!\d))', '', _same(value))


def _to_specify(text):
    words = ' '.join(_plain(text))
    return words in _TO_SPECIFY or (words + ' ').startswith(_TO_SPECIFY_PHRASES) or bool(re.fullmatch(r'[?\s]+', text))


def _filled(cells, role):
    return role in cells and bool(cells[role]['text']) and not _to_specify(cells[role]['text'])


def _words(label):
    return _plain(label.replace('#', ' no '))


def numbering(label):
    """A header such as "#" or "N°"."""
    return bool(_words(label)) and set(_words(label)) <= set(_NUMBERING)


def _role(labels):
    """Role of one column from its header cells, the lowest one first."""
    for label in reversed(labels):
        words = _words(label)
        if all(any(w in _WORDS[end] for w in words) for end in ('source', 'target')):
            return ENDS
        for role, known in _WORDS.items():
            if any(set(entry.split()) <= set(words) for entry in known):
                return role
        if any(w in _WEAK_IDENTIFIER for w in words):
            return 'weak'
    return 'other'


def _identifier_rank(role, labels, texts):
    """Lowest first: an identifier, the name or code of the interface, an identifier made of plain numbers, the rest."""
    words = {w for label in labels for w in _words(label)}
    texts = [t for t in texts if t]
    numbers = all(map(numbering, labels)) or sum(bool(re.fullmatch(r'\d{1,3}[.)]?', t)) for t in texts) * 2 > len(texts)
    named = words & _INTERFACE and (words & _NAME or words <= _INTERFACE | set(_NUMBERING))
    return (0 if role == 'identifier' else 1 if named else 3) if not numbers else 2 if role == 'identifier' else 3


def _roles(rows, header_rows):
    roles, identifiers = [], []
    for column in range(max(len(r['cells']) for r in rows)):
        cells = {}
        for n in header_rows:
            if column < len(rows[n - 1]['cells']):
                cell = rows[n - 1]['cells'][column]
                cells[tuple(cell['origin'])] = cell['text']
        labels = list(cells.values())
        role = _role(labels)
        if role in ('identifier', 'weak'):   # chosen below, among all the columns that could be the identifier
            texts = [r['cells'][column]['text'] for r in rows[header_rows[-1]:] if column < len(r['cells'])]
            identifiers.append((_identifier_rank(role, labels, texts), column))
            role = 'other'
        roles.append('other' if role in roles else role)
    if identifiers:
        roles[min(identifiers)[1]] = 'identifier'
    if ENDS in roles:   # the ends are read once: from their two columns when both exist, from the shared one otherwise
        unused = {ENDS} if {'source', 'target'} <= set(roles) else {'source', 'target'}
        roles = ['other' if role in unused else role for role in roles]
    return roles


def _header(rows):
    """(header rows, roles): the one or two rows, among the first four, that name the most columns."""
    best = ([], ['other'] * max(len(r['cells']) for r in rows))
    for height in (1, 2):
        for first in range(1, min(4, len(rows) - height + 1) + 1):
            candidate = list(range(first, first + height))
            roles = _roles(rows, candidate)
            known = sum(r != 'other' for r in roles)
            if known >= 2 and known > sum(r != 'other' for r in best[1]):
                best = (candidate, roles)
    # A header cell merged downwards starts higher: the rows it comes from belong to the header.
    tops = [cell['origin'][0] for n in best[0] for cell in rows[n - 1]['cells']]
    return (list(range(min(tops), best[0][-1] + 1)) if tops else [], best[1])


def _separator(row, headers, cells):
    """A blank row, one cell merged across the whole row (a title such as "Phase 2"), the header repeated, or a total."""
    texts = [_same(c['text']) for c in row['cells']]
    # "Total" may stand in a numbering column, before an empty identifier.
    label = 'identifier' in cells and (cells['identifier']['text'] or row['cells'][0]['text'])
    return (not any(texts) or (len(texts) > 1 and len({tuple(c['origin']) for c in row['cells']}) == 1) or texts in headers
            or (label and _plain(label)[:1] == ['total']
                and not any(cells[role]['text'] for role in ('source', 'target', ENDS) if role in cells)))


def _body(table, choice):
    """[(row, {role: cell}, separator)] of the rows under the header. A column holding both ends gives a
    source and a target cell when it reads "A -> B" or is empty, and stays as it is otherwise."""
    lines, headers = [], [[_same(c['text']) for c in table['rows'][n - 1]['cells']] for n in choice['header_rows']]
    for row in table['rows'][max(choice['header_rows'], default=0):]:
        cells = {role: cell for role, cell in zip(choice['roles'], row['cells']) if role != 'other'}
        parts = []
        if ENDS in cells:   # an empty or "TBD" cell says the same of both ends
            parts = _ARROW.split(cells[ENDS]['text']) if _filled(cells, ENDS) else [cells[ENDS]['text']] * 2
        if len(parts) == 2 and (all(parts) or not any(parts)):
            both = cells.pop(ENDS)
            cells.update({role: {**both, 'text': text} for role, text in zip(('source', 'target'), parts)})
        lines.append((row, cells, _separator(row, headers, cells)))
    return lines


def _shapes(table, roles):
    """{(column, text with its digits masked)}, such as "IF-00", for the identifier and the first column, which may number
    the rows; empty when the columns do not fit."""
    if 'identifier' not in roles or len(roles) != max(len(r['cells']) for r in table['rows']):
        return set()
    texts = [(column, r['cells'][column]['text']) for column in {0, roles.index('identifier')} for r in table['rows']
             if column < len(r['cells'])]
    return {(column, re.sub(r'\d', '0', _same(x))) for column, x in texts if any(c.isdigit() for c in x)}


def systems(read, tables):
    """Source and target values of the tables in use, once per spelling: the user names the reference system among them."""
    known = _checked(read, {'tables': tables, 'reference_system': [], 'required': [], 'announced': None})
    found = {}
    for choice in tables:
        for row, cells, separator in _body(known[choice['slide'], choice['table']], choice) if choice['use'] != 'ignore' else ():
            for role in ('source', 'target'):
                if not separator and _filled(cells, role):
                    found.setdefault(_same(cells[role]['text']), cells[role]['text'])
    return sorted(found.values(), key=str.casefold)


def unlinked(read, tables):
    """[{'slide', 'table', 'other_slide', 'other_table'}]: tables in use that share no identifier with an earlier one,
    although they name the same systems (all those of the shorter table). Either one list goes on, or the same interfaces
    have other identifiers and nothing will be compared: the user is told before confirming. Two tables with the same
    headers are one list cut over several slides: no warning."""
    known = _checked(read, {'tables': tables, 'reference_system': [], 'required': [], 'announced': None})
    earlier, found = [], []
    for choice in sorted((c for c in tables if c['use'] != 'ignore'), key=lambda c: (c['slide'], c['table'])):
        table = known[choice['slide'], choice['table']]
        rows = [cells for _, cells, separator in _body(table, choice) if not separator]
        ids = {_same(c['identifier']['text']) for c in rows if _filled(c, 'identifier')}
        ends = {_same(c[role]['text']) for c in rows for role in ('source', 'target') if _filled(c, role)}
        heads = [[_same(c['text']).casefold() for c in table['rows'][n - 1]['cells']] for n in choice['header_rows']]
        near = [other for other, _, others, other_heads in earlier
                if ends and others and (ends <= others or others <= ends) and not (heads and heads == other_heads)]
        if near and not any(ids & other for _, other, _, _ in earlier):
            found.append({'slide': choice['slide'], 'table': choice['table'],
                          'other_slide': near[0]['slide'], 'other_table': near[0]['table']})
        earlier.append((choice, ids, ends, heads))
    return found


def propose(read, source):
    """{'confirmation', 'systems', 'announced_in'}: a starting point for the user. ``reference_system`` is left empty:
    ``systems`` lists the source and target values read. Tables of a hidden slide are proposed as ignored."""
    tables, seen, fields, shapes, listed = [], set(), [], set(), []
    for table in read['tables']:
        if not table['rows'] or not any(r['cells'] for r in table['rows']):
            continue
        header_rows, roles = _header(table['rows'])
        if not header_rows and _shapes(table, listed) & shapes:   # the list goes on without its header
            roles = listed
        choice = {'slide': table['slide'], 'table': table['table'], 'use': 'ignore', 'header_rows': header_rows, 'roles': roles}
        tables.append(choice)
        if (table['hidden'] or 'identifier' not in roles or not {'source', 'target', ENDS} & set(roles)
                or sum(r != 'other' for r in roles) < 3):   # two known columns: more likely a glossary
            continue
        rows = [cells for _, cells, separator in _body(table, choice) if not separator]
        ids = {_same(c['identifier']['text']) for c in rows if _filled(c, 'identifier')}
        choice['use'] = ('list' if not any(t['use'] != 'ignore' for t in tables) else
                         'repeats' if len(ids & seen) * 2 > len(ids) else 'continues')
        seen |= ids
        if choice['use'] != 'repeats':
            listed = roles
            shapes |= _shapes(table, listed)
        fields += [f for r in roles for f in (('source', 'target') if r == ENDS else (r,)) if f in FIELDS]
    announced = [{'slide': n, 'number': int(m.group(1) or m.group(2)), 'quote': m.group(0)}
                 for n, text in extract_slide_text(source).items() for m in _ANNOUNCED.finditer(text)]
    numbers = {a['number'] for a in announced}
    return {'confirmation': {'tables': tables, 'reference_system': [], 'required': [f for f in FIELDS if f in fields],
                             'announced': {k: announced[0][k] for k in ('number', 'slide')}
                             if len(numbers) == 1 else None},
            'systems': systems(read, tables), 'announced_in': announced}


def _checked(read, confirmation):
    """{(slide, table): table} after checking the confirmation against the tables read."""
    validate(confirmation, CONFIRMATION)
    known = {(t['slide'], t['table']): t for t in read['tables']}
    seen, started = set(), False
    for choice in confirmation['tables']:
        key = (choice['slide'], choice['table'])
        if key not in known or key in seen:
            fail('INVENTORY_CONFIRMATION', 'Unknown or repeated table: slide %d, table %d' % key)
        seen.add(key)
        rows, roles, head = known[key]['rows'], choice['roles'], choice['header_rows']
        named = [r for r in roles if r != 'other']
        if ENDS in named and {'source', 'target'} & set(named):
            fail('INVENTORY_CONFIRMATION', 'One column holds both ends: slide %d, table %d' % key)
        if (len(roles) != max((len(r['cells']) for r in rows), default=0) or len(named) != len(set(named))
                or head != sorted(set(head)) or (head and head[-1] > len(rows))):
            fail('INVENTORY_CONFIRMATION', 'Roles or header rows do not fit: slide %d, table %d' % key)
        if choice['use'] == 'ignore':
            continue
        if 'identifier' not in roles:
            fail('INVENTORY_CONFIRMATION', 'A list needs an identifier column: slide %d, table %d' % key)
        if choice['use'] in ('continues', 'repeats') and not started:
            fail('INVENTORY_CONFIRMATION', 'No earlier list to continue or repeat: slide %d, table %d' % key)
        started = True
    if confirmation['announced'] and confirmation['announced']['slide'] > read['slides']:
        fail('INVENTORY_CONFIRMATION', 'The announced number cites a slide that does not exist')
    return known


def inventory(read, confirmation):
    """The ``interface-inventory/0.1`` of the confirmed tables. Tables left out of ``confirmation`` are ignored."""
    known = _checked(read, confirmation)
    reference = {_same(s) for s in confirmation['reference_system']}
    findings, open_checks, skipped, lines, group = [], [], [], [], 0

    def cite(line, field=None):
        """The row, then the row holding the value when the cell is covered by a merge."""
        rows = [line['row']]
        if field and line['cells'][field]['merged']:
            rows.append(line['table']['rows'][line['cells'][field]['origin'][0] - 1])
        return [{'slide': line['table']['slide'], 'table': line['table']['table'], 'row': r['row'], 'quote': r['quote']}
                for n, r in enumerate(rows) if r not in rows[:n]]

    def key(field, text):
        """The confirmed spellings of the reference system are one system."""
        if field in ('source', 'target') and _same(text) in reference:
            return None
        return _volume(text) if field == 'volume' else _same(text)

    def add(check, line_id, field, at, values=()):
        findings.append({'check': check, 'interface': line_id, 'field': field, 'values': list(values), 'at': at})

    def leave_open(check, line_id, field, reason, at):
        open_checks.append({'check': check, 'interface': line_id, 'field': field, 'reason': reason, 'at': at})

    for choice in sorted(confirmation['tables'], key=lambda c: (c['slide'], c['table'])):
        if choice['use'] == 'ignore':
            continue
        table = known[choice['slide'], choice['table']]
        group += choice['use'] != 'continues'
        head = [{'slide': table['slide'], 'table': table['table'], 'row': n, 'quote': table['rows'][n - 1]['quote']}
                for n in choice['header_rows']] or [{'slide': table['slide']}]
        if choice['use'] != 'repeats':
            for field in confirmation['required']:
                if field not in choice['roles'] and not (field in ('source', 'target') and ENDS in choice['roles']):
                    leave_open('EMPTY_FIELD', None, field, 'NO_SUCH_COLUMN', head)
            if 'direction' not in choice['roles']:
                leave_open('DIRECTION_MISMATCH', None, 'direction', 'NO_SUCH_COLUMN', head)
        for row, cells, separator in _body(table, choice):
            line = {'table': table, 'row': row, 'cells': cells, 'group': group,
                    'id': cells['identifier']['text'] if _filled(cells, 'identifier') else None}
            if separator:
                skipped.extend(cite(line))
            else:
                lines.append(line)
    if reference - {_same(s) for s in systems(read, confirmation['tables'])}:
        fail('INVENTORY_CONFIRMATION', 'The reference system is not a source or target of the confirmed tables')

    by_id = {}
    for line in lines:
        by_id.setdefault(_same(line['id']) if line['id'] else ('row', id(line)), []).append(line)
    interfaces = []
    for rows in by_id.values():
        live = [x for x in rows if x['row']['struck'] != WHOLE]
        name = rows[0]['id']
        values = {}
        for line in live or rows:
            for field in FIELDS:
                if _filled(line['cells'], field):
                    values.setdefault(field, line['cells'][field]['text'])
        interfaces.append({'identifier': name, 'status': 'ACTIVE' if live else 'STRUCK', 'values': values,
                           'at': [c for x in rows for c in cite(x)]})
        for line in rows:
            if line['row']['struck'] != NONE:
                add('STRUCK_ROW' if line['row']['struck'] == WHOLE else 'PARTLY_STRUCK_ROW', name, None, cite(line))
        if not name:
            for line in live:
                text = line['cells']['identifier']['text'] if 'identifier' in line['cells'] else ''
                add('VALUE_TO_SPECIFY' if text else 'EMPTY_FIELD', None, 'identifier', cite(line), [text] if text else ())
        for number in sorted({x['group'] for x in live}):
            same = [x for x in live if x['group'] == number]
            # Rows under one merged identifier cell are one interface, not a repetition.
            if len({(x['table']['slide'], x['table']['table'], x['cells']['identifier']['origin'][0]) for x in same}) > 1:
                add('DUPLICATE_IDENTIFIER', name, 'identifier', [c for x in same for c in cite(x)])
        for field in FIELDS:
            filled = [x for x in live if _filled(x['cells'], field)]
            by_list = {}
            for x in filled:
                by_list.setdefault(x['group'], set()).add(key(field, x['cells'][field]['text']))
            if len(set(map(frozenset, by_list.values()))) > 1:
                add('DIVERGENT_VALUES', name, field, [c for x in filled for c in cite(x, field)],
                    [x['cells'][field]['text'] for x in filled])
        for field in confirmation['required']:
            missing = [x for x in live if field in x['cells'] and not _filled(x['cells'], field)]
            for check, some in (('EMPTY_FIELD', [x for x in missing if not x['cells'][field]['text']]),
                                ('VALUE_TO_SPECIFY', [x for x in missing if x['cells'][field]['text']])):
                if some:
                    add(check, name, field, [c for x in some for c in cite(x, field)],
                        [x['cells'][field]['text'] for x in some if x['cells'][field]['text']])
        for line in live:
            _direction(line, reference, key, name, cite, add, leave_open)

    active = sum(i['status'] == 'ACTIVE' for i in interfaces)
    announced = confirmation['announced'] or {'number': None}
    counts = {'announced': announced['number'], 'active': active, 'struck': len(interfaces) - active,
              'without_identifier': sum(i['identifier'] is None for i in interfaces)}
    if counts['announced'] is not None and counts['announced'] != active:
        add('COUNT_MISMATCH', None, None, [{'slide': announced['slide']}])
    result = {'schema': SCHEMA, 'source_sha256': read['source_sha256'], 'confirmation': confirmation,
              'interfaces': interfaces, 'counts': counts, 'findings': findings, 'not_evaluated': open_checks,
              'skipped_rows': skipped}
    validate(result, INVENTORY)
    return result


def _between(text, source, target, key):
    """[True, False] for a direction written "source to target", [False, True] for "target to source", else None."""
    ends = [key('source', source), key('target', target)]
    for sign in _TOWARDS.finditer(text):
        stated = [key('source', text[:sign.start()]), key('target', text[sign.end():])]
        if ends[0] != ends[1] and sorted(stated, key=str) == sorted(ends, key=str):
            return [stated == ends, stated != ends]
    return None


def _direction(line, reference, key, name, cite, add, leave_open):
    """Outbound when the reference system is the source, inbound when it is the target. "A to B" is compared with the two
    systems of the row, and needs no reference system."""
    cells = line['cells']
    if 'direction' not in cells:
        return   # stated once for the table
    ends = [role in cells and _same(cells[role]['text']) in reference for role in ('source', 'target')]
    words = _plain(cells['direction']['text'])
    stated = [any(w in known for w in words) for known in (_OUTBOUND, _INBOUND)]
    if all(_filled(cells, role) for role in ('source', 'target', 'direction')):
        between = _between(cells['direction']['text'], cells['source']['text'], cells['target']['text'], key)
        if between:
            stated, ends, reference = between, [True, False], True
    reason = ('NO_DIRECTION' if not _filled(cells, 'direction') else 'NO_REFERENCE_SYSTEM' if not reference else
              'UNREADABLE_ENDS' if ENDS in cells else
              'EMPTY_END' if not all(_filled(cells, role) for role in ('source', 'target')) else
              'REFERENCE_AT_NEITHER_END' if not any(ends) else 'REFERENCE_AT_BOTH_ENDS' if all(ends) else
              'UNKNOWN_DIRECTION' if stated[0] == stated[1] else None)
    if reason:
        leave_open('DIRECTION_MISMATCH', name, 'direction', reason, cite(line, 'direction'))
    elif stated != ends:
        at = cite(line, 'source') + cite(line, 'target')
        add('DIRECTION_MISMATCH', name, 'direction', [c for n, c in enumerate(at) if c not in at[:n]],
            [cells['direction']['text']])
