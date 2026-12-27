"""One list of interfaces, with the same defects, presented in many ways (ADR-038). Everything is fictional.

Standard library only. ``variants()`` gives every deck with what a user would confirm on it; EXPECTED is written by
hand and is the same for all of them: the findings must not depend on the presentation.

Usage: PYTHONPATH=. python tests/deck_variants.py    # prints how often the proposed reading is right as it is
"""
from collections import Counter
from itertools import product
from pathlib import Path
import tempfile
from xml.sax.saxutils import escape
from zipfile import ZipFile

FIELDS = ('identifier', 'source', 'target', 'object', 'direction', 'pattern', 'transport', 'volume')
REQUIRED = list(FIELDS[1:])
EXPECTED = sorted([
    ('COUNT_MISMATCH', '', ''),                    # 8 announced, 7 active
    ('DIRECTION_MISMATCH', 'IF-03', 'direction'),
    ('DIVERGENT_VALUES', 'IF-08', 'volume'),       # 40 in the list, 400 in the later table
    ('DUPLICATE_IDENTIFIER', 'IF-07', 'identifier'),
    ('EMPTY_FIELD', 'IF-02', 'volume'),
    ('PARTLY_STRUCK_ROW', 'IF-06', ''),
    ('STRUCK_ROW', 'IF-05', ''),
    ('VALUE_TO_SPECIFY', 'IF-04', 'pattern'),
])
# identifier, source, target, object, stated as leaving (True) or entering (False) the ERP, pattern, transport, volume
_LINES = (
    ('IF-01', 'ERP', 'WMS', 'Delivery order', True, 'Event', 'Kafka', '12 000'),
    ('IF-02', 'ERP', 'WMS', 'Material master', True, 'Event', 'Kafka', ''),
    ('IF-03', 'ERP', 'WMS', 'Stock snapshot', False, 'File', 'SFTP', '1'),
    ('IF-04', 'WMS', 'ERP', 'Shipment confirmation', False, '?', 'REST', '900'),
    ('IF-05', 'WMS', 'ERP', 'Customer returns', False, 'File', 'SFTP', '50'),
    ('IF-06', 'WMS', 'ERP', 'Stock movement', False, 'Event', 'Kafka', '3000'),
    ('IF-07', 'ERP', 'CRM', 'Price list', True, 'File', 'SFTP', '10'),
    ('IF-08', 'CRM', 'ERP', 'Sales order', False, 'Synchronous API', 'REST', '40'),
    ('IF-07', 'ERP', 'CRM', 'Price list', True, 'File', 'SFTP', '10'),
)
# Headers in the order of FIELDS, one header for both ends, words for leaving and entering, "A to B", announced number.
VOCABULARIES = {
    'en-1': (('ID', 'Source', 'Target', 'Object', 'Direction', 'Pattern', 'Transport', 'Volume/day'),
             'Source -> Target', ('Outbound', 'Inbound'), '{} to {}', 'Design review: 8 interfaces.'),
    'en-2': (('Interface ID', 'Sender', 'Receiver', 'Business object', 'Flow direction', 'Integration pattern', 'Protocol',
              'Daily volume'), 'Sender / Receiver', ('OUT', 'IN'), '{} -> {}', 'The scope covers 8 integration flows.'),
    'en-3': (('Ref', 'From system', 'To system', 'Data exchanged', 'In / Out', 'Exchange type', 'Technology', 'Msgs per day'),
             'From - To', ('Outbound', 'Inbound'), '{} \u2192 {}', 'Number of interfaces: 8'),
    'en-4': (('#', 'Provider', 'Consumer', 'Payload', 'Direction', 'Interaction style', 'Channel', 'Peak load'),
             'Provider -> Consumer', ('Outbound', 'Inbound'), '{} to {}', 'Eight interfaces (8 flows) are in scope.'),
    'fr-1': (('Réf.', 'Émetteur', 'Destinataire', 'Objet métier', 'Sens', 'Mode d’échange', 'Protocole', 'Volume/jour'),
             'Émetteur → Destinataire', ('Sortant', 'Entrant'), '{} vers {}', 'Revue de conception : 8 interfaces.'),
    'fr-2': (('ID', 'Source', 'Cible', 'Objet', 'Sens', 'Pattern', 'Transport', 'Volumétrie'),
             'Source -> Cible', ('Sortant', 'Entrant'), '{} -> {}', 'Le projet compte 8 flux.'),
    'fr-3': (('N° flux', 'Application source', 'Application cible', 'Données échangées', 'Sens du flux', 'Type d’intégration',
              'Technologie', 'Nb messages/jour'), 'Application source / cible', ('Sortant', 'Entrant'), '{} vers {}',
             'Nombre d’interfaces : 8'),
    'fr-4': (('Code interface', 'Système émetteur', 'Système récepteur', 'Entité', 'Direction', 'Type d’échange', 'Canal',
              'Volume max'), 'Émetteur / Récepteur', ('Sortante', 'Entrante'), '{} => {}', '8 interfaces au total.'),
}
ORDERS = {
    'usual': FIELDS,
    'object-first': ('object', 'identifier', 'source', 'target', 'direction', 'pattern', 'transport', 'volume'),
    'target-first': ('identifier', 'direction', 'target', 'source', 'transport', 'pattern', 'object', 'volume'),
    'extra-columns': ('other', 'identifier', 'object', 'volume', 'source', 'target', 'direction', 'transport', 'pattern', 'other'),
}
LAYOUTS = ('plain', 'two-row header', 'merged title', 'merged cells', 'two slides, header repeated', 'two slides, no header',
           'hidden slide', 'grouped table', 'both ends in one column', 'line breaks', 'inherited strike', 'other tables')
DIRECTIONS = ('words', 'ends')
_NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
       'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"')


def cell(text='', strike='', inherited=False, **spans):
    """One a:tc. ``strike``: '', 'whole' or 'part' (the last word only); ``inherited``: struck by the list style of the
    cell instead of the runs. A newline in ``text`` is a line break."""
    head, _, last = text.rpartition(' ')
    pieces = [(head + ' ', False), (last, True)] if strike == 'part' else [(text, strike == 'whole')] if text else []
    runs = ''
    for piece, struck in pieces:
        props = (('' if struck else ' strike="noStrike"') if inherited else ' strike="sngStrike"' if struck else '')
        runs += '<a:br/>'.join(f'<a:r><a:rPr lang="en-GB"{props}/><a:t>{escape(part)}</a:t></a:r>' for part in piece.split('\n'))
    style = '<a:lstStyle><a:lvl1pPr><a:defRPr strike="sngStrike"/></a:lvl1pPr></a:lstStyle>' if inherited else '<a:lstStyle/>'
    spans = ''.join(f' {k}="{v}"' for k, v in spans.items())
    return f'<a:tc{spans}><a:txBody><a:bodyPr/>{style}<a:p>{runs}</a:p></a:txBody><a:tcPr/></a:tc>'


def table_xml(rows, grouped=False):
    frame = ('<p:graphicFrame><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table"><a:tbl>'
             + ''.join('<a:tr h="1">' + ''.join(row) + '</a:tr>' for row in rows)
             + '</a:tbl></a:graphicData></a:graphic></p:graphicFrame>')
    return f'<p:grpSp>{frame}</p:grpSp>' if grouped else frame


def write_deck(path, slides):
    """``slides``: [(title, [table XML], hidden)]."""
    with ZipFile(path, 'w') as z:
        for n, (title, tables, hidden) in enumerate(slides, 1):
            body = f'<p:sp><p:txBody><a:p><a:r><a:t>{escape(title)}</a:t></a:r></a:p></p:txBody></p:sp>' + ''.join(tables)
            z.writestr(f'ppt/slides/slide{n}.xml',
                       f'<p:sld {_NS}{" show=" + chr(34) + "0" + chr(34) if hidden else ""}><p:cSld><p:spTree>{body}'
                       '</p:spTree></p:cSld></p:sld>')
    return path


def _plain(rows):
    return [[cell(text) for text in row] for row in rows]


def build(path, vocabulary, order, layout, direction):
    """Writes one deck; returns the confirmation a careful user would give."""
    heads, both, words, ends, announced = VOCABULARIES[vocabulary]
    french = vocabulary.startswith('fr')
    roles = list(ORDERS[order])
    label = {**dict(zip(FIELDS, heads)), 'source_target': both, 'other': 'Commentaire' if french else 'Comment'}
    if layout == 'both ends in one column':
        roles = ['source_target' if r == 'source' else r for r in roles if r != 'target']
    columns = len(roles)
    inherited = layout == 'inherited strike'

    def line(values, position):
        key, source, target, _, leaves, *_ = values
        stated = words[not leaves]
        if direction == 'ends':
            stated = ends.format(*((source, target) if leaves == (source == 'ERP') else (target, source)))
        text = {**dict(zip(FIELDS, values)), 'direction': stated, 'source_target': f'{source} -> {target}', 'other': 'ok'}
        if layout == 'line breaks':
            text['object'] = text['object'].replace(' ', '\n')
        out = []
        for role in roles:
            strike = 'whole' if key == 'IF-05' else 'part' if key == 'IF-06' and role == 'object' else ''
            spans, value = {}, text[role]
            if layout == 'merged cells' and role in ('source', 'target') and position < 6:
                spans = {'rowSpan': 3} if position % 3 == 0 else {'vMerge': 1}
                value, strike = (value, '') if position % 3 == 0 else ('', '')
            out.append(cell(value, strike, inherited and bool(strike), **spans))
        return out

    head = [[cell(label[r]) for r in roles]]
    header_rows = [1]
    if layout == 'line breaks':
        head = [[cell(label[r].replace(' ', '\n')) for r in roles]]
    if layout == 'merged title':
        title = 'Interfaces du périmètre' if french else 'Interfaces in scope'
        head.insert(0, [cell(title, gridSpan=columns)] + [cell(hMerge=1)] * (columns - 1))
        header_rows = [2]
    if layout == 'two-row header':   # one group above source and target, the other headers over both rows
        group, top, low = 'Acteurs' if french else 'Systems', [], []
        first = min(roles.index('source'), roles.index('target'))
        for n, role in enumerate(roles):
            if role in ('source', 'target'):
                top.append(cell(group, gridSpan=2) if n == first else cell(hMerge=1))
                low.append(cell(label[role]))
            else:
                top.append(cell(label[role], rowSpan=2))
                low.append(cell(vMerge=1))
        head, header_rows = [top, low], [1, 2]
    body = [line(values, n) for n, values in enumerate(_LINES)]
    name = 'Liste des interfaces' if french else 'Interface list'
    slides, tables = [(announced, [], False)], []

    def add(title, rows, use, header, its_roles, hidden=False):
        slides.append((title, [table_xml(rows, layout == 'grouped table')], hidden))
        tables.append({'slide': len(slides), 'table': 1, 'use': use, 'header_rows': header, 'roles': list(its_roles)})

    if layout == 'other tables':
        add('Acronymes' if french else 'Glossary',
            _plain([['Code', 'Source'], ['WMS', 'Handbook'], ['CRM', 'Handbook']]), 'ignore', [], ['other'] * 2)
        add('Jalons' if french else 'Milestones',
            _plain([['Date', 'Milestone', 'Owner'], ['June', 'Go-live', 'Project']]), 'ignore', [], ['other'] * 3)
    if layout == 'hidden slide':
        add(name + ' (v0)', head + [line(('IF-99', 'ERP', 'WMS', 'Old flow', False, '?', '', ''), 9)], 'ignore', header_rows,
            roles, hidden=True)
    if layout.startswith('two slides'):
        add(name, head + body[:4], 'list', header_rows, roles)
        repeated = layout.endswith('repeated')
        add(name + ' (2)', (head if repeated else []) + body[4:], 'continues', header_rows if repeated else [], roles)
    else:
        add(name, head + body, 'list', header_rows, roles)
    if layout == 'other tables':
        add('Contacts', _plain([['System', 'Team', 'Contact'], ['ERP', 'Core', 'To be named'], ['WMS', 'Logistics', '?']]),
            'ignore', [], ['other'] * 3)
    recap = ('identifier', 'source', 'target', 'volume')
    add('Volumes', _plain([[label[r] for r in recap], ['IF-01', 'ERP', 'WMS', '12000'], ['IF-08', 'CRM', 'ERP', '400']]),
        'repeats', [1], recap)
    write_deck(path, slides)
    return {'tables': tables, 'reference_system': ['ERP'], 'required': REQUIRED, 'announced': {'number': 8, 'slide': 1}}


def variants(folder):
    """((vocabulary, order, layout, direction), path, confirmation) of every deck, written one after the other."""
    path = Path(folder) / 'deck.pptx'
    for names in product(VOCABULARIES, ORDERS, LAYOUTS, DIRECTIONS):
        yield names, path, build(path, *names)


def found(result):
    return sorted((f['check'], f['interface'] or '', f['field'] or '') for f in result['findings'])


def wrong_parts(proposed, truth):
    """What the user has to correct in a proposal; the reference system is always theirs to name."""
    wrong = set()
    for mine, right in zip(proposed['tables'], truth['tables']):
        if mine['use'] != right['use']:
            wrong.add('use')
        elif right['use'] != 'ignore':
            wrong |= {k for k in ('header_rows', 'roles') if mine[k] != right[k]}
    if len(proposed['tables']) != len(truth['tables']):
        wrong.add('use')
    return wrong | {k for k in ('required', 'announced') if proposed[k] != truth[k]}


# Headers written after the reader and never used to adjust it: the honest figure for a deck it has not seen.
UNSEEN_HEADERS = (
    ('Interface code', 'Calling application', 'Called application', 'Resource', 'Way', 'Integration mode', 'Access', 'Calls per hour'),
    ('Flow ref.', 'Source component', 'Target component', 'Information exchanged', 'Direction', 'Exchange mode', 'Transport layer', 'Expected volume'),
    ('Interface #', 'System A (source)', 'System B (target)', 'Business data', 'Inbound / Outbound', 'Pattern ID', 'Protocol', 'Size'),
    ('ID', 'Publisher', 'Subscriber', 'Event', 'Flow', 'Delivery mode', 'Broker', 'Events/day'),
    ('N°', 'Application émettrice', 'Application destinataire', 'Libellé', 'Sens', 'Mode de communication', 'Protocole réseau', 'Volume estimé'),
    ('Interface', 'SI source', 'SI cible', 'Objet fonctionnel', 'Entrant / Sortant', 'Pattern retenu', 'Support', 'Volumes'),
    ('Code flux', 'Expéditeur', 'Destinataire', 'Message', 'Sens', 'Mode de déclenchement', 'Techno', 'Pic horaire'),
    ('Identifiant', 'Origine', 'Destination', 'Donnée métier', 'Direction', 'Temps réel / batch', 'API / fichier', 'Quantité'),
)


def unseen_headers():
    """(columns recognised, columns, lists recognised as a list, lists) on UNSEEN_HEADERS."""
    from iaf.interface_inventory import propose
    from iaf.pptx_tables import read_tables
    columns = lists = 0
    with tempfile.TemporaryDirectory() as folder:
        for heads in UNSEEN_HEADERS:
            path = write_deck(Path(folder) / 'deck.pptx', [('Interfaces', [table_xml(
                _plain([heads, ['IF-01', 'ERP', 'WMS', 'Order', 'Outbound', 'Event', 'Kafka', '12']]))], False)])
            proposed = propose(read_tables(path), path)['confirmation']['tables'][0]
            columns += sum(mine == right for mine, right in zip(proposed['roles'], FIELDS))
            lists += proposed['use'] == 'list'
    return columns, len(UNSEEN_HEADERS) * len(FIELDS), lists, len(UNSEEN_HEADERS)


def measure():
    from iaf.interface_inventory import inventory, propose
    from iaf.pptx_tables import read_tables
    out = {'decks': 0, 'missed': 0, 'false': 0, 'not_evaluated': 0, 'exact': 0, 'wrong': Counter(), 'by': {}}
    with tempfile.TemporaryDirectory() as folder:
        for names, path, truth in variants(folder):
            read = read_tables(path)
            result = inventory(read, truth)
            got, expected = Counter(found(result)), Counter(EXPECTED)
            wrong = wrong_parts(propose(read, path)['confirmation'], truth)
            out['decks'] += 1
            out['missed'] += sum((expected - got).values())
            out['false'] += sum((got - expected).values())
            out['not_evaluated'] += len(result['not_evaluated'])
            out['exact'] += not wrong
            out['wrong'].update(wrong)
            for name in names:
                right, total = out['by'].get(name, (0, 0))
                out['by'][name] = (right + (not wrong), total + 1)
    return out


if __name__ == '__main__':
    result = measure()
    print('{decks} decks: {missed} finding(s) missed, {false} false alert(s), {not_evaluated} check(s) not evaluated'.format(**result))
    print('proposal right without correction: {exact} of {decks}'.format(**result))
    print('to correct:', ', '.join(f'{k} {n}' for k, n in result['wrong'].most_common()) or 'nothing')
    print('headers never used to adjust the reader: {} of {} columns, {} of {} lists recognised'.format(*unseen_headers()))
    for name, (right, total) in result['by'].items():
        print(f'  {name:32} {right}/{total}')
