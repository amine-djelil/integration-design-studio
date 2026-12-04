"""Synthetic project roots in the pre-1.27 dossier layout, built from the demos (ADR-033 step 3).

``build(root)`` creates, with the current code: a design dossier with two revisions and a recorded
decision, an archived design, a design derived from a review (origin), a full review, a review
derived from a design (origin) and an archived evidence-only review. ``legacyize(root)`` then moves
them to where v1.26 kept them and removes what the unified store adds (``dossier.json``,
``decisions/``), so the trees are those an earlier version wrote. One evidence report gets its fact
scopes printed in the client's key order, as before v1.27.0.

Command line (used by the jsdom e2e): ``python tests/dossier_fixtures.py <root>``.
"""
import copy
import json
import os
from pathlib import Path
import re
import shutil
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from iaf import dossiers  # noqa: E402
from iaf.model import digest  # noqa: E402
from iaf.pilot import Pilot, demo_input  # noqa: E402
from iaf.review_workbench import ReviewWorkbench, example  # noqa: E402


def build(root):
    pilot, bench = Pilot(root, demonstration=True), ReviewWorkbench(root, demonstration=True)
    a = pilot.create(demo_input())
    data = demo_input()
    data['objective'] += ' Second revision.'
    a = pilot.update(a['id'], data, 1)
    pilot.decide(a['id'], {'run': a['run'], 'outcome': 'defer', 'confirmed': True, 'resolutions': {},
                           'rationale': 'SYNTHETIC TEST ONLY: deferred.'})
    b = pilot.create(demo_input())
    pilot.archive(b['id'], b['revision'])
    e = example()
    r1 = bench.create(e)
    seed = dossiers.review_seed(pilot, a['id'])
    d = copy.deepcopy(seed['decision'])
    req = d['brief']['requirements'][0]['id']
    d['criterion_links'] = [{'criterion_id': c['id'], 'importance': 'mandatory', 'requirement_ids': [req],
                             'control_ids': ['service'], 'owner': 'synthetic-reviewer',
                             'question': 'Is the service contract described for ' + c['id'] + '?'}
                            for c in d['options']['criteria']]
    d['assessment_sha256'] = digest(e['assessment'])
    r2 = bench.create({'source': e['source'], 'assessment': e['assessment'], 'decision': d, 'origin': seed['origin']})
    r3 = bench.create({'source': e['source'], 'assessment': e['assessment']})
    bench.archive(r3['id'])
    ds = dossiers.design_seed(bench, r1['id'])
    c = pilot.create(demo_input(), origin=dossiers.verify_review_origin(bench, ds['origin']))
    return {'design_decided': a['id'], 'design_archived': b['id'], 'design_from_review': c['id'],
            'review_full': r1['id'], 'review_from_design': r2['id'], 'review_archived': r3['id']}


def _unsorted_scopes(text):
    def reverse(match):
        import ast
        value = ast.literal_eval(match.group(0)[1:-1])
        return '(' + repr(dict(reversed(list(value.items())))) + ')'
    return re.sub(r"\(\{[^{}()]*\}\)", reverse, text)


def legacyize(root):
    root = Path(root)
    base = root / 'dossiers'
    for archived in (False, True):
        folder = base / '_archived' if archived else base
        for item in sorted(folder.glob('[pr]-*')):
            if item.name.startswith('p-'):
                target = (root / '_archived' if archived else root) / item.name
            else:
                target = root / 'review-workbench' / ('_archived' if archived else '') / item.name
            target.parent.mkdir(parents=True, exist_ok=True)
            (item / 'dossier.json').unlink(missing_ok=True)
            shutil.rmtree(item / 'decisions', ignore_errors=True)
            (item / 'list-cache.json').unlink(missing_ok=True)
            os.replace(item, target)
    shutil.rmtree(base)
    # One review as v1.26 rendered it: fact scopes in the client's key order.
    reviews = sorted((root / 'review-workbench').glob('r-*'))
    report = reviews[0] / 'evidence' / 'REVIEW.md'
    report.write_text(_unsorted_scopes(report.read_text(encoding='utf-8')), encoding='utf-8', newline='\n')
    return root


def snapshot(root, exclude=('dossiers', 'dossier-migration', 'audit-log.jsonl', '.audit-log.lock')):
    """Every path under root (dirs, files with SHA-256 and mode), outside the excluded top-level names."""
    import hashlib
    rows = {}
    root = Path(root)
    for path in sorted(root.rglob('*')):
        relative = path.relative_to(root).as_posix()
        if relative.split('/', 1)[0] in exclude:
            continue
        if path.is_dir():
            rows[relative] = 'DIR'
        else:
            rows[relative] = hashlib.sha256(path.read_bytes()).hexdigest() + ' ' + oct(path.stat().st_mode & 0o777)
    return rows


if __name__ == '__main__':
    target = Path(sys.argv[1])
    ids = build(target)
    legacyize(target)
    print(json.dumps(ids))
