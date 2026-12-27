"""Measures the interface findings against an architect's own remarks, on real decks kept outside the repository.

The folder holds, for each deck, DECK.inventory.json (written by ``iaf preanalysis``) and DECK.remarks.csv
(interface, field, type, on_table, minutes; see evaluation/preanalysis-measure/remarks-template.csv).
What it prints holds counts only: no name, no identifier, no text. A match that is not certain is written to
decisions.csv, in the same folder, and is counted only once the architect has answered there.

Usage: python tools/measure_preanalysis.py FOLDER [--synthetic]
"""
import argparse
import csv
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from iaf.interface_inventory import CHECKS, INVENTORY, ROLES, _same  # noqa: E402
from iaf.model import FrameworkError, fail, read_json, validate  # noqa: E402

COLUMNS = {'interface': 'interface', 'field': 'field', 'champ': 'field', 'type': 'type', 'on_table': 'on_table',
           'sur_tableau': 'on_table', 'minutes': 'minutes'}
FIELDS = {**{r: r for r in ROLES}, '': None, 'identifiant': 'identifier', 'cible': 'target', 'objet': 'object', 'sens': 'direction'}
YES, NO = ('yes', 'oui', 'y', 'o'), ('no', 'non', 'n')
RIGHT = ('right', 'juste')
DECISIONS = ('deck', 'remark_interface', 'remark_field', 'remark_type', 'finding_interface', 'finding_field', 'finding_type', 'decision')


def table(path):
    """Rows of a CSV file with commas or semicolons, as Excel saves it in English or French."""
    text = path.read_text(encoding='utf-8-sig')
    first = text.partition('\n')[0]
    return list(csv.DictReader(text.splitlines(), delimiter=';' if first.count(';') > first.count(',') else ','))


def remarks(path, number):
    """The architect's remarks. A refusal names the deck by its rank and the line, never their text."""
    out = []
    for line, row in enumerate(table(path), 2):
        where = 'remarks of deck %d (alphabetical order), line %d: ' % (number, line)
        row = {COLUMNS.get(str(k).strip().casefold()): (v or '').strip() for k, v in row.items() if isinstance(v, str)}
        if not {'interface', 'field', 'type', 'on_table', 'minutes'} <= set(row):
            fail('MEASURE_INPUT', where + 'columns interface, field, type, on_table, minutes expected')
        if not any(v for k, v in row.items() if k):
            continue
        kind, on_table = row['type'].upper(), row['on_table'].casefold()
        if row['field'].casefold() not in FIELDS or kind not in CHECKS + ('OTHER', 'AUTRE') or on_table not in YES + NO:
            fail('MEASURE_INPUT', where + 'unknown field, type or on_table')
        try:
            minutes = float(row['minutes'].replace(',', '.') or 0)
        except ValueError:
            minutes = -1
        if not 0 <= minutes < 10000:
            fail('MEASURE_INPUT', where + 'minutes is not a number')
        out.append({'interface': row['interface'], 'field': FIELDS[row['field'].casefold()], 'type': kind, 'on_table': on_table in YES,
                    'minutes': minutes})
    return out


def _key(deck, remark, finding):
    remark, finding = remark or {}, finding or {}
    return tuple(str(x or '') for x in (deck, remark.get('interface'), remark.get('field'), remark.get('type'),
                                        finding.get('interface'), finding.get('field'), finding.get('check')))


def compare(remark, finding):
    """'certain', 'possible' or None. Certain: same type, same interface, same field, and the remark is about a table."""
    if _same(remark['interface']) != _same(finding['interface'] or ''):
        return None
    same_type, same_field = remark['type'] == finding['check'], remark['field'] == finding['field']
    if same_type and same_field and remark['on_table']:
        return 'certain'
    return 'possible' if same_type or same_field else None


def match(deck, notes, findings, answers):
    """(state of each remark, state of each finding, pairs to decide)."""
    of_remark, of_finding = {}, {}
    for wanted in ('certain', 'answered'):
        for r, remark in enumerate(notes):
            for f, finding in enumerate(findings):
                if r in of_remark or f in of_finding:
                    continue
                kind = compare(remark, finding)
                if kind == 'certain' == wanted or (kind == 'possible' and wanted == 'answered'
                                                   and answers.get(_key(deck, remark, finding)) in YES):
                    of_remark[r], of_finding[f] = 'found', 'matched'
    pairs = [(r, f) for r, remark in enumerate(notes) for f, finding in enumerate(findings)
             if r not in of_remark and f not in of_finding and compare(remark, finding)]
    asked = [(r, f) for r, f in pairs if answers.get(_key(deck, notes[r], findings[f])) not in NO]
    for r, remark in enumerate(notes):
        of_remark.setdefault(r, 'to_decide' if any(r == p[0] for p in asked) else 'missed' if remark['on_table'] else 'outside_tables')
    for f, finding in enumerate(findings):
        of_finding.setdefault(f, 'to_decide' if any(f == p[1] for p in asked) else
                              'right_but_not_noted' if answers.get(_key(deck, None, finding)) in RIGHT else 'false_alerts')
    return of_remark, of_finding, pairs


def measure(folder):
    """The counts. Writes decisions.csv: the answers already given are kept."""
    folder = Path(folder)
    inventories = sorted(folder.glob('*.inventory.json'))
    if not inventories:
        fail('MEASURE_INPUT', 'No DECK.inventory.json in this folder')
    decisions = folder / 'decisions.csv'
    answers = {tuple(row.get(c) or '' for c in DECISIONS[:-1]): (row.get('decision') or '').strip().casefold()
               for row in (table(decisions) if decisions.exists() else [])}
    unknown = sum(a not in YES + NO + RIGHT + ('',) for a in answers.values())
    if unknown:
        fail('MEASURE_INPUT', '%d answer(s) of decisions.csv are not yes, no or right' % unknown)
    result = {'decks': len(inventories),
              'remarks': dict.fromkeys(('total', 'on_tables', 'found', 'missed', 'to_decide', 'outside_tables'), 0),
              'findings': dict.fromkeys(('total', 'matched', 'to_decide', 'right_but_not_noted', 'false_alerts'), 0),
              'minutes': dict.fromkeys(('total', 'found', 'missed', 'to_decide', 'outside_tables'), 0)}
    kept = {}
    for number, path in enumerate(inventories, 1):
        deck = path.name.removesuffix('.inventory.json')
        notes_path = folder / (deck + '.remarks.csv')
        if not notes_path.exists():
            fail('MEASURE_INPUT', 'Deck %d (alphabetical order) has no DECK.remarks.csv' % number)
        inventory = read_json(path)
        validate(inventory, INVENTORY)
        notes, findings = remarks(notes_path, number), inventory['findings']
        of_remark, of_finding, pairs = match(deck, notes, findings, answers)
        for r, state in of_remark.items():
            for name, by in (('remarks', 1), ('minutes', notes[r]['minutes'])):
                result[name]['total'] += by
                result[name][state] += by
            result['remarks']['on_tables'] += notes[r]['on_table']
        for state in of_finding.values():
            result['findings']['total'] += 1
            result['findings'][state] += 1
        for key in ([_key(deck, notes[r], findings[f]) for r, f in pairs]
                    + [_key(deck, None, findings[f]) for f, state in of_finding.items() if state in ('false_alerts', 'right_but_not_noted')]):
            kept[key] = answers.get(key, '')
        kept.update({key: a for key, a in answers.items() if key[0] == deck and a})
    with decisions.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(DECISIONS)
        writer.writerows([*key, answer] for key, answer in kept.items())
    result['minutes'] = {k: int(v) if v == int(v) else round(v, 2) for k, v in result['minutes'].items()}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('folder', type=Path)
    parser.add_argument('--synthetic', action='store_true', help='The folder holds a fictional example and may be in a Git repository')
    args = parser.parse_args()
    try:
        root = args.folder.resolve()
        if not args.synthetic and any((p / '.git').exists() for p in [root, *root.parents]):
            fail('MEASURE_IN_GIT', 'Real decks are measured outside any Git repository')
        result = measure(root)
    except FrameworkError as exc:
        print(exc.code + ': ' + (str(exc) if exc.code.startswith('MEASURE') else 'an inventory file is not valid'), file=sys.stderr)
        return 4
    except (OSError, UnicodeError, csv.Error) as exc:
        print('MEASURE_INPUT: a file could not be read (' + type(exc).__name__ + ')', file=sys.stderr)
        return 4
    print(json.dumps(result, indent=2))
    if result['remarks']['to_decide']:
        print('Some matches are not certain: answer yes or no in decisions.csv, then run this again.', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
