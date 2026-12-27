"""Pre-analysis of one or several PowerPoint decks, written from what the user confirmed (ADR-039).

    draft = propose(path, name)                          # preanalysis-confirmation/0.1, TO_CONFIRM
    confirmed = accept(draft, ['ERP'], need=[...])       # the user's act, deck by deck
    blocks = document([subject(path, confirmed)])        # then markdown(blocks) or html(blocks)

A document is a list of blocks made of (origin, text) spans. The origin says where the text comes from: ``deck``,
``given`` (the confirmation), ``rule`` (the rules file), ``count``, ``place`` (slide numbers), ``deduced``, ``todo`` or ``label`` (fixed wording).
Nothing else is ever displayed: no verdict, no completed sentence, no invented value.
"""
from html import escape
from pathlib import Path
import re
import unicodedata

from .architecture_assessment import inventory_gaps, slide_inventory
from .i18n import current, tr
from .interface_inventory import (CHECKS, CONFIRMATION as INVENTORY_CONFIRMATION, ENDS, FIELDS, _plain, _body, _filled, _same, inventory,
                                  numbering, propose as propose_inventory, systems, unlinked)
from .interface_rules import NOT_EVALUATED, VIOLATED, checked, evaluate, unnamed_patterns
from .model import SHA, STR, arr, fail, obj, read_json, validate
from .pptx_tables import NONE, WHOLE, read_tables, read_texts
from .store import atomic_json

CONFIRMATION, SETTINGS = 'preanalysis-confirmation/0.1', 'preanalysis-settings/0.1'
REASONS = ('NO_SUCH_COLUMN', 'NO_REFERENCE_SYSTEM', 'NO_DIRECTION', 'UNREADABLE_ENDS', 'EMPTY_END',
           'REFERENCE_AT_NEITHER_END', 'REFERENCE_AT_BOTH_ENDS', 'UNKNOWN_DIRECTION')
SEVERITIES = {   # in the order of the document
    'blocker': 'Blockers', 'condition': 'Conditions', 'architecture': 'Architecture topics', 'pending': 'Pending',
    'settled': 'Settled', 'documentary': 'Documentary', 'disagreement': 'Open disagreement'}
LABELS = {
    'identifier': 'Identifier', 'source': 'Source', 'target': 'Target', 'object': 'Object', 'direction': 'Direction',
    'pattern': 'Pattern', 'transport': 'API / transport', 'volume': 'Volume'}
SENTENCES = {
    'COUNT_MISMATCH': 'The announced number of interfaces is not the number listed.',
    'DUPLICATE_IDENTIFIER': 'The same identifier is used more than once in the list.',
    'DIVERGENT_VALUES': 'The value differs from one list to another.',
    'EMPTY_FIELD': 'The deck gives no value.',
    'VALUE_TO_SPECIFY': 'The deck says that the value is still to be specified.',
    'DIRECTION_MISMATCH': 'The stated direction contradicts the source and the target.',
    'STRUCK_ROW': 'The row is struck: the interface is not counted as active.',
    'PARTLY_STRUCK_ROW': 'The row is partly struck: what remains valid is to be confirmed.',
    'NO_SUCH_COLUMN': 'Not checked: the table has no such column.',
    'NO_REFERENCE_SYSTEM': 'Not checked: no reference system was named.',
    'NO_DIRECTION': 'Not checked: no direction is stated.',
    'UNREADABLE_ENDS': 'Not checked: source and target cannot be told apart in the cell.',
    'EMPTY_END': 'Not checked: the source or the target is missing.',
    'REFERENCE_AT_NEITHER_END': 'Not checked: the reference system is at neither end.',
    'REFERENCE_AT_BOTH_ENDS': 'Not checked: the reference system is at both ends.',
    'UNKNOWN_DIRECTION': 'Not checked: the wording of the direction is not recognised.'}
RULE_SENTENCES = {
    'MISSING_VALUE': 'no value given', 'SEVERAL_VALUES': 'several values, none tied to the row',
    'CLOSE_VALUE': 'close to a value of the rule, but not the same',
    'VOLUME_UNREADABLE': 'number or unit not readable for certain', 'NO_REFERENCE_SYSTEM': 'no reference system named',
    'REFERENCE_AT_NEITHER_END': 'the reference system is at neither end', 'REFERENCE_AT_BOTH_ENDS': 'the reference system is at both ends'}
UNLINKED = ('Slide {slide}, table {table} and slide {other_slide}, table {other_table} name the same systems but share no '
            'identifier: one list that goes on, or the same interfaces under other identifiers? Check the identifier column.')
_VERB = re.compile(r'\b(?:GET|POST|PUT|PATCH|DELETE)\b')
_HTTP = re.compile(r'\b(?:rest|https?|odata|apis?)\b', re.IGNORECASE)
_OPERATIONS = {'POST': ('create', 'creation', 'creer'), 'PUT or PATCH': ('update', 'modify', 'modification', 'modifier'),
               'DELETE': ('delete', 'deletion', 'suppression', 'supprimer'), 'GET': ('read', 'lecture', 'lire', 'consultation')}
_REQUEST = re.compile(r'\b[A-Z]{2,12}[-_]?\d{3,}\b')
_FLOW = ('object', 'source', 'target')   # what makes one business flow

_N, _FLAG = {'type': 'integer', 'minimum': 1}, {'type': 'boolean'}
_OR_NULL = {'type': 'null'}
CONFIRMATION_CONTRACT = obj({
    'schema': {'const': CONFIRMATION}, 'source_sha256': SHA, 'source_name': STR,
    'status': {'enum': ['TO_CONFIRM', 'CONFIRMED']}, 'reused_from': {'anyOf': [STR, _OR_NULL]},
    'request_id': {'anyOf': [obj({'value': STR, 'slide': {'anyOf': [_N, _OR_NULL]}}), _OR_NULL]},
    'need': arr(obj({'slide': _N, 'quote': STR})), 'need_open': arr(STR),
    'inventory': INVENTORY_CONFIRMATION,
    'read': obj({   # what IAF read, shown to the user; never trusted when the document is written
        'headers': arr(obj({'slide': _N, 'table': _N, 'hidden': _FLAG, 'rows': arr(arr({'type': 'string'}))})),
        'systems': arr(STR), 'announced_in': arr(obj({'slide': _N, 'number': {'type': 'integer', 'minimum': 0}, 'quote': STR})),
        'texts': arr(obj({'number': _N, 'slide': _N, 'text': STR, 'struck': {'enum': [NONE, 'PARTIAL', WHOLE]}, 'hidden': _FLAG}))}),
})
SETTINGS_CONTRACT = obj({'schema': {'const': SETTINGS},
                         'severities': obj({k: {'enum': list(SEVERITIES)} for k in CHECKS + REASONS}, [])})


# ---------------------------------------------------------------- confirmation

def _headers(read, tables):
    by_key = {(t['slide'], t['table']): t for t in read['tables']}
    return [{'slide': c['slide'], 'table': c['table'], 'hidden': by_key[c['slide'], c['table']]['hidden'],
             'rows': [[cell['text'] for cell in by_key[c['slide'], c['table']]['rows'][n - 1]['cells']] for n in c['header_rows']]}
            for c in tables]


def _unread(read, tables):
    """{(slide, table): [(header, its slide)]} of the columns without a role, the ones that number the rows left out.
    A list that goes on without its header has the columns of the previous one."""
    found, last = {}, (None, [])
    for choice, header in sorted(zip(tables, _headers(read, tables)), key=lambda t: (t[0]['slide'], t[0]['table'])):
        if choice['use'] == 'ignore':
            continue
        if header['rows']:   # the lowest cell names the column
            last = choice['slide'], [next((row[n] for row in reversed(header['rows']) if n < len(row) and row[n]), '')
                                     for n in range(len(choice['roles']))]
        labels = last[1] if len(last[1]) == len(choice['roles']) else []
        found[choice['slide'], choice['table']] = [(label, last[0]) for label, role in zip(labels, choice['roles'])
                                                   if role == 'other' and label and not numbering(label)]
    return found


def _reused(read, tables, previous):
    """The table choices of ``previous`` moved to this deck, or None unless every table has the same headers."""
    before = previous['inventory']['tables']
    moved = [{**old, 'slide': new['slide'], 'table': new['table']} for old, new in zip(before, tables)]
    rows = {(t['slide'], t['table']): len(t['rows']) for t in read['tables']}
    if len(before) != len(tables) or any(
            len(old['roles']) != len(new['roles']) or max(old['header_rows'], default=0) > rows[new['slide'], new['table']]
            for old, new in zip(before, tables)):
        return None

    def compared(headers):
        return [(h['hidden'], [[_same(x) for x in row] for row in h['rows']]) for h in headers]
    return moved if compared(_headers(read, moved)) == compared(previous['read']['headers']) else None


def propose(source, name, previous=None):
    """The confirmation of one deck, TO_CONFIRM. ``previous`` is a confirmation to reuse when all headers are the same:
    only the reading of the tables and the required fields are taken from it."""
    read, texts = read_tables(source), read_texts(source)
    proposal = propose_inventory(read, source)
    chosen, reused = proposal['confirmation'], None
    if previous is not None:
        validate(previous, CONFIRMATION_CONTRACT)
        tables = _reused(read, chosen['tables'], previous)
        if tables is not None:
            reused = previous['source_name']
            chosen = {**chosen, 'tables': tables, 'required': previous['inventory']['required']}
    texts = [{'number': n, **t} for n, t in enumerate(texts, 1)]
    request = next(({'value': m.group(0), 'slide': t['slide']} for t in texts for m in [_REQUEST.search(t['text'])] if m), None)
    draft = {'schema': CONFIRMATION, 'source_sha256': read['source_sha256'], 'source_name': name, 'status': 'TO_CONFIRM',
             'reused_from': reused, 'request_id': request, 'need': [], 'need_open': [], 'inventory': chosen,
             'read': {'headers': _headers(read, chosen['tables']), 'systems': systems(read, chosen['tables']),
                      'announced_in': proposal['announced_in'], 'texts': texts}}
    validate(draft, CONFIRMATION_CONTRACT)
    return draft


def accept(draft, reference_system, need=()):
    """The draft as the user confirms it for this deck. ``need``: numbers of the texts quoted as the functional need."""
    validate(draft, CONFIRMATION_CONTRACT)
    texts = {t['number']: t for t in draft['read']['texts']}
    if set(need) - set(texts):
        fail('PREANALYSIS_CONFIRMATION', 'No such text number in ' + draft['source_name'])
    return {**draft, 'status': 'CONFIRMED', 'inventory': {**draft['inventory'], 'reference_system': list(reference_system)},
            'need': draft['need'] + [{'slide': texts[n]['slide'], 'quote': texts[n]['text']} for n in need]}


# ---------------------------------------------------------------- content

def _operations(cells):
    """[(HTTP operation, word that gives it)]: a verb in capitals, or a word outside the object."""
    found = {}
    for role, cell in cells:
        for verb in _VERB.findall(cell['text']) if role != 'identifier' else ():
            found.setdefault(verb, verb)
    for role, cell in cells:
        if role in ('other', 'pattern', 'transport'):
            for word in re.findall(r'\w+', cell['text']):
                for operation, known in _OPERATIONS.items():
                    if ' '.join(_plain(word)) in known:
                        found.setdefault(operation, word)
    return list(found.items())


def refreshed(source, confirmation):
    """The confirmation with the headers of the tables as confirmed, so that it can serve another deck."""
    read, tables = read_tables(source), confirmation['inventory']['tables']
    return {**confirmation, 'read': {**confirmation['read'], 'headers': _headers(read, tables), 'systems': systems(read, tables)}}


def subject(source, confirmation, settings=None, rules=None):
    """What one deck says once confirmed: plain data, no wording."""
    validate(confirmation, CONFIRMATION_CONTRACT)
    if settings is not None:
        validate(settings, SETTINGS_CONTRACT)
    if confirmation['status'] != 'CONFIRMED':
        fail('PREANALYSIS_CONFIRMATION', 'The reading of ' + confirmation['source_name'] + ' is not confirmed')
    read = read_tables(source)
    if read['source_sha256'] != confirmation['source_sha256']:
        fail('PREANALYSIS_CONFIRMATION', confirmation['source_name'] + ' is not the deck that was confirmed')
    texts = {(t['slide'], t['text']): t for t in read_texts(source)}
    for quote in confirmation['need']:
        if (quote['slide'], quote['quote']) not in texts:
            fail('PREANALYSIS_CONFIRMATION', 'The quotation is not on slide %d of %s' % (quote['slide'], confirmation['source_name']))
    request = confirmation['request_id']
    if request and request['slide'] and not any(slide == request['slide'] and request['value'] in text for slide, text in texts):
        fail('PREANALYSIS_CONFIRMATION', 'The request ID is not on slide %d of %s' % (request['slide'], confirmation['source_name']))

    result = inventory(read, confirmation['inventory'])
    tables = {(t['slide'], t['table']): t for t in read['tables']}
    lines = {(c['slide'], c['table'], row['row']): (row, cells, list(zip(c['roles'], row['cells'])))
             for c in confirmation['inventory']['tables'] if c['use'] != 'ignore'
             for row, cells, _ in _body(tables[c['slide'], c['table']], c)}
    volume_headers = {(h['slide'], h['table']): ' '.join(row[c['roles'].index('volume')] for row in h['rows'])
                      for h, c in zip(_headers(read, confirmation['inventory']['tables']), confirmation['inventory']['tables'])
                      if 'volume' in c['roles']}
    reference = {_same(s) for s in confirmation['inventory']['reference_system']}
    unread = _unread(read, confirmation['inventory']['tables'])
    known = {(c['slide'], c['table']): set(c['roles']) | ({'source', 'target'} if ENDS in c['roles'] else set())
             for c in confirmation['inventory']['tables']}

    def key(field, text):
        return '' if field in ('source', 'target') and _same(text) in reference else _same(text)

    interfaces, flows = [], {}
    for item in result['interfaces']:
        if item['status'] != 'ACTIVE':
            continue
        # Every row counts: an interface on two rows, or in two lists, shows each value the deck gives.
        live = [(a, *lines[a['slide'], a['table'], a['row']][1:]) for a in item['at']
                if lines[a['slide'], a['table'], a['row']][0]['struck'] != WHOLE]
        values = {}
        for _, cells, _ in live:
            for field in FIELDS + (ENDS,):
                if _filled(cells, field):
                    values.setdefault(field, {}).setdefault(key(field, cells[field]['text']), cells[field]['text'])
        values = {field: list(found.values()) for field, found in values.items()}
        pairs = [pair for _, _, row in live for pair in row]
        api = any(_HTTP.search(c['text']) for role, c in pairs if role in ('pattern', 'transport', 'other'))
        # A field without a column of its own may be in a column that was not recognised: say which, not "to specify".
        places = dict.fromkeys((a['slide'], a['table']) for a, _, _ in live)
        columns = {}
        for place in places:
            for label, slide in unread[place]:
                columns.setdefault(label, None if slide in {s for s, _ in places} else slide)
        columns = list(columns.items())
        unknown = {f: columns for f in FIELDS if columns and not any(f in known[place] for place in places)}
        interfaces.append({'identifier': item['identifier'], 'values': values, 'unread': unknown, 'at': item['at'], 'operations': _operations(pairs) if api else [],
                           'http': api or 'transport' not in values,   # False: a transport is given, and it is no API
                           'rows': [{**{f: cells[f]['text'] if _filled(cells, f) else '' for f in ('identifier',) + FIELDS},
                                     'volume_header': volume_headers.get((a['slide'], a['table']), '')} for a, cells, _ in live]})
        whole = [(a, cells) for a, cells, _ in live if all(_filled(cells, f) for f in _FLOW)]
        partial = [a for a, cells, _ in live if not all(_filled(cells, f) for f in _FLOW)]
        if not whole:
            flows[len(interfaces)] = {'values': values, 'unread': unknown, 'interfaces': [{'identifier': item['identifier'], 'at': partial}]}
        for a, cells in whole:
            flow = flows.setdefault(tuple(key(f, cells[f]['text']) for f in _FLOW), {
                'values': {f: [cells[f]['text']] for f in _FLOW}, 'interfaces': []})
            if not flow['interfaces'] or flow['interfaces'][-1]['line'] is not item:
                flow['interfaces'].append({'identifier': item['identifier'], 'at': list(partial), 'line': item})
            flow['interfaces'][-1]['at'].append(a)

    remarks = {}
    severities = (settings or {}).get('severities', {})
    for f in result['findings'] + [{**n, 'check': n['reason'], 'values': []} for n in result['not_evaluated']]:
        remarks.setdefault((f['check'], f['field']), []).append({k: f[k] for k in ('interface', 'values', 'at')})
    order = list(CHECKS + REASONS)
    remarks = [{'check': check, 'field': field, 'severity': severities.get(check, 'pending'), 'items': items}
               for (check, field), items in sorted(remarks.items(), key=lambda r: (order.index(r[0][0]), str(r[0][1])))]
    applied = None if rules is None else {'title': rules['title'], 'version': rules['version'], 'number': len(rules['rules']),
                                          'concerns_no_interface': []}
    for judged in [] if rules is None else evaluate(interfaces, rules, confirmation['inventory']['reference_system']):
        rule, outcomes = judged['rule'], judged['outcomes']
        for outcome, severity in ((VIOLATED, rule['severity']), (NOT_EVALUATED, 'pending')):
            items = [{**o, 'values': [o['value']] if o['value'] else []} for o in outcomes if o['outcome'] == outcome]
            if items:
                remarks.append({'check': 'RULE_' + outcome, 'field': None, 'severity': severity, 'rule': rule, 'items': items})
        if all(o['outcome'] == 'NOT_CONCERNED' for o in outcomes):
            applied['concerns_no_interface'].append(rule['id'])
    if applied:
        applied['unnamed_patterns'] = [(text, [a['slide'] for i in interfaces for a in i['at'] if text in i['values'].get('pattern', [])])
                                       for text in unnamed_patterns(interfaces, rules)]
    return {
        'name': confirmation['source_name'], 'request_id': confirmation['request_id'], 'slides': read['slides'],
        'counts': result['counts'], 'announced': confirmation['inventory']['announced'],
        'reference_system': confirmation['inventory']['reference_system'],
        'used': sorted({c['slide'] for c in confirmation['inventory']['tables'] if c['use'] != 'ignore'}),
        'left_out': sorted({c['slide'] for c in confirmation['inventory']['tables'] if c['use'] == 'ignore'}),
        'not_read': [g['slide'] for g in inventory_gaps(slide_inventory(source)) if g['not_extracted']],
        'need': [{**q, **{k: texts[q['slide'], q['quote']][k] for k in ('struck', 'hidden')}} for q in confirmation['need']],
        'need_open': confirmation['need_open'], 'interfaces': interfaces, 'flows': list(flows.values()),
        'remarks': remarks, 'rules': applied, 'inventory': result}


# ---------------------------------------------------------------- blocks

def _l(text):
    return 'label', tr(text)


def _todo(text='to specify'):
    return 'todo', tr(text)


_ARCHITECT = 'to be completed by the architect'


def _slides(numbers):
    numbers = sorted(set(numbers))
    text = tr('slide {numbers}') if len(numbers) == 1 else tr('slides {numbers}')
    return 'place', text.format(numbers=', '.join(map(str, numbers)))


def _join(groups, by=', '):
    """Spans of several groups, separated."""
    return [span for n, group in enumerate(groups) for span in ([('label', by)] if n else []) + list(group)]


def _at(items):
    return [a['slide'] for a in items]


def _value(interface, field):
    given, columns = interface['values'].get(field, []), interface.get('unread', {}).get(field)
    if given or not columns:
        return _join([[('deck', v)] for v in given], ' / ') or [_todo()]
    return [_todo('column not recognised' if len(columns) == 1 else 'columns not recognised'), _l(': ')] + _join(
        [[('deck', label)] + ([('label', ' ('), _slides([slide]), ('label', ')')] if slide else []) for label, slide in columns])


def _ends(interface):
    if ENDS in interface['values']:   # a cell where the two ends cannot be told apart, as written
        both = _value(interface, ENDS)
        return both + [('label', ' / ')] + _ends({**interface, 'values': {k: v for k, v in interface['values'].items() if k != ENDS}}) if (
            {'source', 'target'} & set(interface['values'])) else both
    return _value(interface, 'source') + [('label', ' -> ')] + _value(interface, 'target')


def _name(identifier, at):
    if identifier:
        return [('deck', identifier)]
    row = next((a for a in at if 'row' in a), None)   # a row without identifier is named by its place
    return [_todo(), ('label', ' ('), ('place', tr('slide {slide}, row {row}').format(**row)), ('label', ')')] if row else []


def _operation_cell(interface):
    return _join([[('deduced', tr(op)), ('label', ' ('), _l('deduced from'), ('label', ' '), _l('“'), ('deck', word), _l('”'), ('label', ')')]
                  for op, word in interface['operations']]) or [_todo() if interface['http'] else _l('no API named')]


def _remark(remark, counts, announced):
    """(sentence, interfaces, slides) of one remark."""
    rule = remark.get('rule')
    if rule:
        sentence = ([_l('Rule not evaluated'), _l(': ')] if remark['check'] == 'RULE_NOT_EVALUATED' else []) + [
            ('rule', rule['id']), ('label', ' – '), ('rule', rule['text']), ('label', ' ('), _l('source'), _l(': '), ('rule', rule['source']),
            _l('; '), _l('owner'), _l(': '), ('rule', rule['owner']), ('label', ')')]
    else:
        sentence = ([_l(LABELS[remark['field']]), ('label', ' – ')] if remark['field'] else []) + [_l(SENTENCES[remark['check']])]
    if remark['check'] == 'COUNT_MISMATCH':
        sentence += [('label', ' '), _l('Announced:'), ('label', ' '), ('given', str(announced['number'])), ('label', '. '),
                     _l('Active:'), ('label', ' '), ('count', str(counts['active'])), ('label', '.')]
    named = []
    for item in remark['items']:
        name = [] if remark['check'] in ('COUNT_MISMATCH', 'NO_SUCH_COLUMN') else _name(item['interface'], item['at'])
        details = [[_l('“'), ('deck', v), _l('”')] for v in dict.fromkeys(item['values'])]
        if item.get('reason'):
            details.append(([_l(LABELS[item['field']]), _l(': ')] if item['field'] else []) + [_l(RULE_SENTENCES[item['reason']])])
        if name:
            named.append(name + ([('label', ' (')] + _join(details) + [('label', ')')] if details else []))
    return sentence, _join(named), [_slides(a for item in remark['items'] for a in _at(item['at']))]


def _section(data):
    """The five parts of one subject, complete on their own."""
    request, counts = data['request_id'], data['counts']
    colon = _l(': ')
    title = [('deck' if request['slide'] else 'given', request['value']), ('label', ' – ')] if request else []
    if request:
        named = title[:1] + ([('label', ' ('), _slides([request['slide']]), ('label', ')')] if request['slide'] else
                             [('label', ' ('), _l('given by the user'), ('label', ')')])
    total = [('count', str(counts['active'])), ('label', ' '), _l('active'), ('label', ', '), ('count', str(counts['struck'])),
             ('label', ' '), _l('struck')]
    if counts['without_identifier']:
        total += [('label', ', '), ('count', str(counts['without_identifier'])), ('label', ' '), _l('without identifier')]
    total += [_l('; '), _l('announced'), colon] + (
        [('given', str(data['announced']['number'])), ('label', ' ('), _slides([data['announced']['slide']]), ('label', ')')]
        if data['announced'] else [_todo()])
    by_severity = [(s, [r for r in data['remarks'] if r['severity'] == s]) for s in SEVERITIES]
    by_severity = [(s, rows) for s, rows in by_severity if rows]
    reading = [_l('reference system'), colon] + (_join([[('given', s)] for s in data['reference_system']]) or [_l('none named')])
    for label, slides in (('tables used', data['used']), ('tables set aside', data['left_out'])):
        if slides:
            reading += [_l('; '), _l(label), colon, _slides(slides)]
    facts = [
        [_l('Request ID'), colon] + (named if request else [_todo()]),
        [_l('Interfaces'), colon] + total,
        [_l('Slides'), colon, ('count', str(data['slides']))],
        [_l('Proposed verdict'), colon, _todo(_ARCHITECT)],
        [_l('Remarks'), colon] + (_join([[_l(SEVERITIES[s]), ('label', ' ('), ('count', str(len(rows))), ('label', ')')] for s, rows in by_severity])
                                  or [('count', '0')]),
        [_l('Confirmed reading'), colon] + reading]
    if data['not_read']:
        facts.append([_l('Pictures, notes or objects not read'), colon, _slides(data['not_read'])])
    blocks = [('h2', title + [('given', data['name'])]), ('h3', [_l('1. Identity')]), ('list', facts),
              ('h3', [_l('2. Functional need')]), ('p', [_l('Attested')]),
              ('list', [[_l('“'), ('deck', q['quote']), _l('”'), ('label', ' ('), _slides([q['slide']]), ('label', ')')]
                        + ([('label', ' – '), _l('text struck in the deck, at least in part')] if q['struck'] != NONE else [])
                        + ([('label', ' – '), _l('from a hidden slide')] if q['hidden'] else [])
                        for q in data['need']] or [[_todo()]]),
              ('p', [_l('Still to specify')]), ('list', [[('given', x)] for x in data['need_open']] or [[_todo()]]),
              ('h3', [_l('3. Business flows')])]
    nothing = ('p', [_l('No active interface in the confirmed tables.')])
    blocks.append(('table', [_l('No.'), _l('Label'), _l('Object'), _l('Source -> target'), _l('Interfaces'), _l('Fictional example'),
                             _l('Slides')],
                   [[[('count', str(n))], [_todo(_ARCHITECT)], _value(flow, 'object'), _ends(flow),
                     _join([_name(i['identifier'], i['at']) for i in flow['interfaces']]), [_todo(_ARCHITECT)],
                     [_slides(s for i in flow['interfaces'] for s in _at(i['at']))]] for n, flow in enumerate(data['flows'], 1)])
                  if data['flows'] else nothing)
    blocks.append(('h3', [_l('4. Technical flows')]))
    blocks.append(('table', [_l('ID'), _l('Source -> target'), _l('Object'), _l('Direction'), _l('Pattern'), _l('API / transport'),
                             _l('HTTP operation'), _l('Slides')],
                   [[_name(i['identifier'], i['at']), _ends(i)] + [_value(i, f) for f in ('object', 'direction', 'pattern', 'transport')]
                    + [_operation_cell(i), [_slides(_at(i['at']))]] for i in data['interfaces']]) if data['interfaces'] else nothing)
    blocks.append(('h3', [_l('5. Remarks')]))
    if data['rules']:
        applied = data['rules']
        blocks.append(('p', [_l('Rules applied'), _l(': '), ('count', str(applied['number'])), ('label', ' – '), ('rule', applied['title']),
                             ('label', ', '), _l('version'), ('label', ' '), ('rule', applied['version'])]))
        if applied['concerns_no_interface']:
            blocks.append(('p', [_l('Rules that concern no interface of this deck'), _l(': ')]
                           + _join([[('rule', x)] for x in applied['concerns_no_interface']])))
        if applied['unnamed_patterns']:
            blocks.append(('p', [_l('Patterns of the deck that no rule names'), _l(': ')] + _join(
                [[_l('“'), ('deck', text), _l('”'), ('label', ' ('), _slides(slides), ('label', ')')] for text, slides in applied['unnamed_patterns']])))
    if not by_severity:
        blocks.append(('p', [_l('No remark on the confirmed tables. This says nothing of the rest of the deck.')]))
    for severity, rows in by_severity:
        blocks.append(('h4', [_l(SEVERITIES[severity])]))
        remarks = [_remark(r, counts, data['announced']) for r in rows]
        if severity == 'blocker':
            blocks.append(('table', [_l('Remark'), _l('Interfaces'), _l('Slides')], [list(r) for r in remarks]))
        else:
            blocks.append(('list', [sentence + ([('label', ' '), _l('Interfaces'), colon] + names if names else [])
                                    + [('label', ' (')] + slides + [('label', ')')] for sentence, names, slides in remarks]))
    return blocks


def document(subjects):
    """Blocks of the whole document, in the current language: ('h1'..'h4' or 'p', spans), ('list', [spans]) or
    ('table', head, [[spans of a cell]])."""
    return [('h1', [_l('Pre-analysis')]),
            ('p', [_l('Draft written from tables read and confirmed by the user. Every remark is an observation to confirm; '
                      'nothing here is an approval.')])] + [b for data in subjects for b in _section(data)]


# ---------------------------------------------------------------- rendering

def _md(spans):
    out = ''
    for origin, text in spans:
        text = re.sub(r'([\\`*_\[\]|<])', r'\\\1', text) if origin in ('deck', 'given', 'rule') else text
        out += '_' + text + '_' if origin == 'todo' else text
    return out


def markdown(blocks):
    lines = []
    for kind, *content in blocks:
        if kind == 'table':
            head, rows = content
            lines += ['| ' + ' | '.join(_md([h]) for h in head) + ' |', '|' + ' --- |' * len(head)]
            lines += ['| ' + ' | '.join(_md(cell) for cell in row) + ' |' for row in rows]
        elif kind == 'list':
            lines += ['- ' + _md(item) for item in content[0]]
        else:
            lines.append('#' * int(kind[1]) + ' ' + _md(content[0]) if kind != 'p' else _md(content[0]))
        lines.append('')
    return '\n'.join(lines)


_CSS = ('body{font:14px/1.45 system-ui,sans-serif;max-width:1100px;margin:2em auto;padding:0 1em;color:#1a1a1a}'
        'table{border-collapse:collapse;width:100%;margin:.5em 0 1em}th,td{border:1px solid #999;padding:4px 6px;text-align:left;'
        'vertical-align:top;overflow-wrap:anywhere}th{background:#eee;white-space:nowrap}h2{border-bottom:2px solid #333;margin-top:2em}'
        '.todo{color:#8a4b00;font-style:italic}@media print{body{margin:0;max-width:none;font-size:10pt}'
        'h2:not(:first-of-type){break-before:page}h3,h4{break-after:avoid}tr{break-inside:avoid}}')


def html(blocks):
    def text(spans):
        return ''.join(('<span class="todo">%s</span>' if origin == 'todo' else '%s') % escape(value) for origin, value in spans)
    body = []
    for kind, *content in blocks:
        if kind == 'table':
            head, rows = content
            body.append('<table><thead><tr>' + ''.join('<th scope="col">' + text([h]) + '</th>' for h in head) + '</tr></thead><tbody>'
                        + ''.join('<tr>' + ''.join('<td>' + text(cell) + '</td>' for cell in row) + '</tr>' for row in rows)
                        + '</tbody></table>')
        elif kind == 'list':
            body.append('<ul>' + ''.join('<li>' + text(item) + '</li>' for item in content[0]) + '</ul>')
        else:
            body.append('<%s>%s</%s>' % (kind, text(content[0]), kind))
    return ('<!doctype html>\n<html lang="' + current() + '"><head><meta charset="utf-8"><title>' + escape(tr('Pre-analysis'))
            + '</title><style>' + _CSS + '</style></head><body>\n' + '\n'.join(body) + '\n</body></html>\n')


# ---------------------------------------------------------------- command line

def _by_deck(pairs, names, option):
    """{'deck.pptx': [values]} from repeated DECK=VALUE options."""
    found = {}
    for pair in (unicodedata.normalize('NFC', p) for p in pairs):   # macOS lists accented file names decomposed
        name = next((n for n in names if pair.startswith(unicodedata.normalize('NFC', n) + '=')), None)
        value = pair[len(unicodedata.normalize('NFC', name)) + 1:] if name else ''
        if name is None:
            fail('PREANALYSIS_INPUT', option + ' takes DECK.pptx=VALUE, with a deck given by --source: ' + pair)
        found.setdefault(name, []).extend([value] if value else [])
    return found


def run(sources, output, classification, accepted=(), need=(), reuse=None, settings=None, rules=None):
    """(answer, exit code). Without a confirmation for every deck, writes the ones to read and stops (code 2)."""
    from .source_links import _in_git
    output, paths = Path(output), {Path(s).name: Path(s) for s in sources}
    if classification != 'synthetic' and _in_git(output):
        fail('OUTPUT_IN_GIT', 'A pre-analysis is not written in a Git repository unless the deck is declared synthetic')
    files = {name: output / (Path(name).stem + '.confirmation.json') for name in paths}
    if len(paths) != len(sources) or len({f.name.casefold() for f in files.values()}) != len(files):
        fail('PREANALYSIS_INPUT', 'Two decks have the same file name')
    written = [output / ('preanalysis.' + kind) for kind in ('md', 'html')]
    if any(f.exists() for f in written):
        fail('OUTPUT_EXISTS', 'The output folder already holds a pre-analysis, perhaps completed by hand: choose another one')
    accepted = _by_deck(accepted, paths, '--accept')
    need = _by_deck(need, paths, '--need')
    settings = None if settings is None else read_json(settings)
    if settings is not None:
        validate(settings, SETTINGS_CONTRACT)
    if any(not n.isdigit() for numbers in need.values() for n in numbers) or set(need) - set(accepted):
        fail('PREANALYSIS_INPUT', '--need takes the number of a text, for a deck accepted by the same command')
    for name in accepted:
        if not files[name].exists():
            fail('PREANALYSIS_CONFIRMATION', 'Nothing to accept yet for ' + name + ': run the command without --accept and read the file')
    if rules is not None:
        folder, rules = Path(rules).parent, checked(read_json(rules))
        if rules['classification'] != 'synthetic' and _in_git(folder):
            fail('RULES_IN_GIT', 'The rules of an organization are kept outside any Git repository')
    previous = read_json(reuse) if reuse else None
    ready, waiting = {}, []
    for name, path in paths.items():
        if files[name].exists():
            confirmation = read_json(files[name])
            validate(confirmation, CONFIRMATION_CONTRACT)
            if name in accepted:
                confirmation = accept(confirmation, accepted[name], [int(n) for n in need.get(name, [])])
        else:
            confirmation = propose(path, name, previous)
            atomic_json(files[name], confirmation)
        if confirmation['status'] == 'CONFIRMED':
            ready[name] = confirmation, subject(path, confirmation, settings, rules)
        else:
            waiting.append({'deck': name, 'read': str(files[name]), 'reused_from': confirmation['reused_from'],
                            'systems': confirmation['read']['systems'],
                            'warnings': [tr(UNLINKED).format(**u) for u in unlinked(read_tables(path), confirmation['inventory']['tables'])],
                            'then': '--accept "' + name + '=<reference system>"'})
    for name in accepted:   # recorded only once the deck was checked with it
        atomic_json(files[name], refreshed(paths[name], ready[name][0]))
    if waiting:
        return {'status': 'TO_CONFIRM', 'to_confirm': waiting, 'confirmed': sorted(ready)}, 2
    for name, (_, data) in ready.items():
        atomic_json(output / (Path(name).stem + '.inventory.json'), data['inventory'])
    blocks = document([data for _, data in ready.values()])
    for path, text in zip(written, (markdown(blocks), html(blocks))):
        path.write_text(text, encoding='utf-8', newline='\n')
    return {'status': 'WRITTEN', 'files': [str(f) for f in written], 'subjects': len(ready),
            'remarks': sum(len(data['remarks']) for _, data in ready.values())}, 0
