"""Replay independent, synthetic expectation fixtures against decision_stress.

All expectations are hand-authored and checked in. This is software regression
verification, NOT evidence of architectural accuracy or expert review.
"""
import argparse
import json
from pathlib import Path

from iaf.decision_stress import evaluate
from iaf.model import digest, fail
from iaf.store import atomic_json

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / 'examples' / 'stress' / 'synthetic-architecture-corpus.json'


def replay(corpus):
    if corpus.get('schema') != 'synthetic-architecture-stress-corpus/0.1':
        fail('STRESS_CORPUS', 'Unsupported fixture schema')
    cases = corpus.get('cases')
    if not isinstance(cases, list) or not 1 <= len(cases) <= 20:
        fail('STRESS_CORPUS', 'Expected 1..20 authored cases')
    ids = [case['id'] for case in cases]
    if len(ids) != len(set(ids)):
        fail('STRESS_CORPUS', 'Duplicate fixture ID')
    reports = []
    for case in cases:
        criteria = case['criteria']
        baseline = case['baseline']
        effects = case['scenario']['effects']
        if not set(criteria) or not set(baseline) or set(baseline) != set(effects):
            fail('STRESS_CORPUS', 'Incomplete baseline or scenario option set')
        if any(set(x) != set(criteria) for x in baseline.values()):
            fail('STRESS_CORPUS', 'Incomplete baseline criteria')
        affected = case['scenario']['affected']
        if any(set(x) != set(affected) for x in effects.values()):
            fail('STRESS_CORPUS', 'Incomplete effect criteria')
        decision = {
            'classification': 'synthetic',
            'options': {
                'criteria': [{'id': x} for x in criteria],
                'alternatives': [{'id': option, 'assessments': [
                    {'criterion_id': criterion, 'assessment': value}
                    for criterion, value in vals.items()]}
                    for option, vals in baseline.items()],
            },
            'criterion_links': [{'criterion_id': criterion, 'importance': importance,
                                 'owner': 'fictional-architecture-owner',
                                 'question': 'Review ' + criterion,
                                 'requirement_ids': ['req-' + criterion],
                                 'control_ids': ['control-' + criterion]}
                                for criterion, importance in criteria.items()],
        }
        review = {
            'classification': 'synthetic', 'request_sha256': digest(decision),
            'source': {'sha256': '0' * 64}, 'candidate': next(iter(baseline)),
            'matrix': [{'option_id': option, 'criterion_id': criterion,
                        'evidence_status': 'EVIDENCE_GAP'}
                       for option in baseline for criterion in criteria],
        }
        stress = {
            'schema': 'architecture-stress-cases/0.1', 'id': case['id'],
            'classification': 'synthetic', 'decision_request_sha256': digest(decision),
            'scenarios': [{
                'id': 'hypothetical-change', 'title': case['description'],
                'trigger': case['scenario']['trigger'], 'owner': 'fictional-architecture-owner',
                'hypotheses': ['No operational or source verification; synthetic fixture'],
                'affected_criterion_ids': affected,
                'effects': [{'option_id': o, 'criterion_id': c, 'assessment': value,
                             'rationale': 'Fixed hypothetical assessment; not a proven outcome'}
                            for o, values in effects.items() for c, value in values.items()],
            }],
        }
        report = evaluate(stress, decision, review)
        rows = {o['option_id']: o for o in report['scenarios'][0]['options']}
        expected = case['expected']
        mismatches = []
        for measure in ('mandatory_conflicts', 'mandatory_unknowns'):
            for option in baseline:
                observed = rows[option][measure]
                required = expected[measure][option]
                if observed != required:
                    mismatches.append(f'{measure}/{option}: expected {required}, got {observed}')
        tradeoffs = len(report['scenarios'][0]['declared_tradeoffs'])
        if tradeoffs != expected['declared_tradeoffs']:
            mismatches.append(f'declared_tradeoffs expected {expected["declared_tradeoffs"]}, got {tradeoffs}')
        reports.append({'id': case['id'], 'result': 'MATCH' if not mismatches else 'MISMATCH',
                        'expected': expected,
                        'observed': {
                            'mandatory_conflicts': {o: rows[o]['mandatory_conflicts'] for o in baseline},
                            'mandatory_unknowns': {o: rows[o]['mandatory_unknowns'] for o in baseline},
                            'declared_tradeoffs': tradeoffs},
                        'issues': mismatches,
                        'decision_sha256': report['decision_request_sha256'],
                        'stress_sha256': report['stress_sha256']})
    return {
        'schema': 'synthetic-stress-corpus-report/0.1',
        'status': 'MATCH' if all(r['result'] == 'MATCH' for r in reports) else 'MISMATCH',
        'scope': 'SYNTHETIC_REGRESSION_ONLY_NOT_EXPERT_ARCHITECTURE_VALIDATION',
        'cases': reports, 'count': len(reports), 'expected_checks': sum(
            2*len(c['baseline']) + 1 for c in cases),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--corpus', type=Path, default=DEFAULT)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = replay(json.loads(args.corpus.read_text(encoding='utf-8')))
    if args.output.exists():
        fail('OUTPUT_EXISTS', 'Refusing to overwrite report')
    atomic_json(args.output, result)
    print(json.dumps({'status': result['status'], 'cases': result['count'],
                      'expectations': result['expected_checks']}, indent=2))
    raise SystemExit(0 if result['status'] == 'MATCH' else 3)


if __name__ == '__main__':
    main()
