"""Policy-independent technical warrant checks over human-declared, typed facts.

This engine does NOT understand a system or validate engineering performance.
It identifies discrepancies between a structured project requirement and a
structured design fact, without depending on any organizational rule. Both
statements are provided by a human; source quotes establish presence, NOT truth.
"""
from pathlib import Path

from .i18n import tr
from .model import ID, SHA, STR, arr, digest, fail, obj, read_json, validate

MAX_BYTES = 2 * 1024 * 1024
SCOPE = obj({'system': ID, 'flow': ID, 'environment': ID, 'phase': ID, 'boundary': ID, 'country': ID},
            ['system', 'flow', 'environment'])  # unified scope (v1.19): document scope fields accepted
VALUE = {'anyOf': [
    {'type': 'integer', 'minimum': -1000000000000, 'maximum': 1000000000000},
    {'type': 'boolean'},
    STR,
]}
OBSERVED = obj({
    'state': {'enum': ['DECLARED', 'UNKNOWN']},
    'value': {'anyOf': [*VALUE['anyOf'], {'type': 'null'}]},
    'scope': SCOPE,
    'claim_ids': arr(ID),
    'explanation': STR,
})
CHECK = obj({
    'id': ID,
    'option_id': ID,
    'criterion_id': ID,
    'requirement_id': ID,
    'attribute': ID,
    'unit': {'enum': ['label', 'boolean', 'count', 'ms', 'seconds', 'messages_per_second']},
    'operator': {'enum': ['equals', 'not_equals', 'at_most', 'at_least']},
    'expected': VALUE,
    'expected_scope': SCOPE,
    'observed': OBSERVED,
    'owner': STR,
    'rationale': STR,
})
REQUEST = obj({
    'schema': {'const': 'architecture-technical-warrants/0.1'},
    'id': ID,
    'classification': {'enum': ['synthetic', 'internal', 'restricted']},
    'decision_sha256': SHA,
    'source_assessment_result_sha256': SHA,
    'assurance': {'const': 'HUMAN_ENCODED_REQUIREMENTS_AND_DESIGN_FACTS'},
    'checks': arr(CHECK, 1),
})

LIMITS = (
    'Requirements, engineering facts, scope and their typed comparison are human encoded.',
    'Source quote presence never authenticates the engineering assertion.',
    'A matching declared value does not prove the architecture meets its requirement.',
    'No organization policy or third-party service execution is needed for this check.',
)


def _type_guard(value, unit, operator):
    # Reject Python bool as an integer and ensure no implicit units conversion.
    if unit in ('count', 'ms', 'seconds', 'messages_per_second'):
        if type(value) is not int or value < 0:
            fail('WARRANT_VALUE', 'Numeric attributes require nonnegative integer values')
    elif unit == 'boolean':
        if type(value) is not bool:
            fail('WARRANT_VALUE', 'Boolean attributes require true/false values')
    else:
        if not isinstance(value, str) or not value.strip() or len(value) > 128:
            fail('WARRANT_VALUE', 'Label attributes require a short nonempty string')
    if unit in ('label', 'boolean') and operator not in ('equals', 'not_equals'):
        fail('WARRANT_OPERATOR', 'Ordering operators require numeric attributes')


def check_warrants(warrants, request, result):
    validate(warrants, REQUEST)
    if len(warrants['checks']) > 150:
        fail('WARRANT_LIMIT', 'At most 150 technical checks')
    if warrants['classification'] != request['classification'] or warrants['classification'] != result['classification']:
        fail('WARRANT_CLASSIFICATION', 'Technical checks and decision must have identical classification')
    if (warrants['decision_sha256'] != digest(request)
            or warrants['decision_sha256'] != result['request_sha256']
            or warrants['source_assessment_result_sha256'] != result['source']['assessment_result_sha256']):
        fail('WARRANT_STALE', 'Technical checks must match the pinned decision and source assessment')
    links = {c['criterion_id']: c for c in request['criterion_links']}
    rows = {(r['option_id'], r['criterion_id']): r for r in result['matrix']}
    seen_ids, seen_subjects = set(), set()
    for check in warrants['checks']:
        cid, opt, req = check['criterion_id'], check['option_id'], check['requirement_id']
        if check['id'] in seen_ids:
            fail('WARRANT_REFERENCE', 'Repeated technical check ID')
        seen_ids.add(check['id'])
        if cid not in links or req not in links[cid]['requirement_ids'] or (opt, cid) not in rows:
            fail('WARRANT_REFERENCE', 'Unknown option/criterion or requirement unrelated to criterion')
        subject = (opt, cid, req, check['attribute'], tuple(sorted(check['expected_scope'].items())))
        if subject in seen_subjects:
            fail('WARRANT_REFERENCE', 'Duplicate assessment of the same technical condition')
        seen_subjects.add(subject)
        _type_guard(check['expected'], check['unit'], check['operator'])
        obs = check['observed']
        if obs['state'] == 'UNKNOWN':
            if obs['value'] is not None or obs['claim_ids']:
                fail('WARRANT_VALUE', 'Unknown observation cannot have a value or supporting claims')
        else:
            if obs['value'] is None:
                fail('WARRANT_VALUE', 'Declared observation must carry a value')
            _type_guard(obs['value'], check['unit'], check['operator'])
        if len(set(obs['claim_ids'])) != len(obs['claim_ids']):
            fail('WARRANT_REFERENCE', 'Duplicate source claim references')
        if any(claim not in rows[(opt, cid)]['claim_ids'] for claim in obs['claim_ids']):
            fail('WARRANT_EVIDENCE_SCOPE', 'Observation may only use claims already linked to this option and criterion')
    return warrants


def _consistent(op, observed, expected):
    return {
        'equals': lambda: observed == expected,
        'not_equals': lambda: observed != expected,
        'at_most': lambda: observed <= expected,
        'at_least': lambda: observed >= expected,
    }[op]()


def analyze(warrants, request, decision_result):
    """Expose typed tensions as review questions; never declare design correctness."""
    check_warrants(warrants, request, decision_result)
    rows = {(row['option_id'], row['criterion_id']): row for row in decision_result['matrix']}
    findings = []
    for check in warrants['checks']:
        obs = check['observed']
        row = rows[(check['option_id'], check['criterion_id'])]
        if obs['scope'] != check['expected_scope']:
            state = 'DIFFERENT_SCOPE_NOT_COMPARED'
        elif obs['state'] == 'UNKNOWN':
            state = 'UNRESOLVED_DESIGN_FACT'
        else:
            state = ('NO_DECLARED_TENSION' if _consistent(check['operator'], obs['value'], check['expected'])
                     else 'DECLARED_REQUIREMENT_TENSION')
        evidence = ('DOCUMENTARY_CLAIM_PRESENT_INTERPRETATION_NOT_VERIFIED'
                    if obs['claim_ids'] and row['evidence_status'] == 'DECLARATIONS_SOURCED_INTERPRETATION_REQUIRED'
                    else 'DECLARED_ONLY_OR_EVIDENCE_UNVERIFIED')
        signal = ('FAVORABLE_WITH_DECLARED_TECHNICAL_TENSION'
                  if state == 'DECLARED_REQUIREMENT_TENSION' and row['declared_assessment'] == 'favorable'
                  else 'DECLARED_TECHNICAL_TENSION'
                  if state == 'DECLARED_REQUIREMENT_TENSION'
                  else 'FAVORABLE_WITH_UNRESOLVED_TECHNICAL_FACT'
                  if state == 'UNRESOLVED_DESIGN_FACT' and row['declared_assessment'] == 'favorable'
                  else None)
        findings.append({
            'check_id': check['id'], 'option_id': check['option_id'], 'criterion_id': check['criterion_id'],
            'requirement_id': check['requirement_id'], 'attribute': check['attribute'], 'unit': check['unit'],
            'operator': check['operator'], 'expected': check['expected'], 'observed': obs['value'],
            'expected_scope': check['expected_scope'], 'observed_scope': obs['scope'],
            'claim_ids': obs['claim_ids'], 'owner': check['owner'], 'rationale': check['rationale'],
            'declared_rating': row['declared_assessment'], 'comparison': state,
            'source_assurance': evidence, 'signal': signal, 'human_review_required': True,
        })
    findings.sort(key=lambda row: (row['option_id'], row['criterion_id'], row['check_id']))
    return {
        'schema': 'architecture-technical-warrant-result/0.1',
        'request_sha256': warrants['decision_sha256'],
        'warrant_sha256': digest(warrants),
        'source_assessment_result_sha256': warrants['source_assessment_result_sha256'],
        'method': 'HUMAN_DECLARED_TYPED_PROJECT_REQUIREMENT_CHECK',
        'findings': findings,
        'summary': {
            'checks': len(findings),
            'declared_tensions': sum(x['comparison'] == 'DECLARED_REQUIREMENT_TENSION' for x in findings),
            'favorable_tensions': sum(x['signal'] == 'FAVORABLE_WITH_DECLARED_TECHNICAL_TENSION' for x in findings),
            'different_scope': sum(x['comparison'] == 'DIFFERENT_SCOPE_NOT_COMPARED' for x in findings),
            'unknown_facts': sum(x['comparison'] == 'UNRESOLVED_DESIGN_FACT' for x in findings),
        },
        'architectural_validity': 'NOT_DECIDED',
        'expert_accuracy': 'NOT_MEASURED',
        'automatic_approval': False,
        'limits': list(LIMITS),
    }


def render(result):
    def esc(x):
        return str(x).replace('|', '\\|').replace('\r', ' ').replace('\n', ' ')
    lines = [
        tr('# IAF — Counter-review of declared technical warrants'), '',
        tr('Comparisons are deterministic, but the values and their relation to the need remain **declared**.'),
        tr('No compliance or approval is deduced from the results.'), '',
        tr('| Option | Criterion | Attribute | Requirement | Declared design | State | Signal |'),
        '|---|---|---|---|---|---|---|',
    ]
    for f in result['findings']:
        lines.append('| ' + ' | '.join(map(esc, [
            f['option_id'], f['criterion_id'], f['attribute'],
            f"{f['operator']} {f['expected']} {f['unit']}", f['observed'], f['comparison'], f['signal'] or '—'
        ])) + ' |')
    lines.extend(['', tr('## Provenance and accountability'), ''])
    for f in result['findings']:
        lines.append(tr('- **{check}**: need `{requirement}`; owner: {owner}; evidence: {claims}; evidence quality: `{assurance}`.').format(
            check=esc(f['check_id']), requirement=esc(f['requirement_id']), owner=esc(f['owner']),
            claims=', '.join(map(esc, f['claim_ids'])) or tr('none recorded'), assurance=esc(f['source_assurance'])))
    lines.extend(['', tr('## Limits'), ''])
    # Limits are stored in English in the result; known ones are translated at render time.
    lines.extend('- ' + tr(x) for x in result['limits'])
    lines.extend(['', tr('Final status: `NOT_DECIDED` — human arbitration required.'), ''])
    return '\n'.join(lines)


def read_warrants(path):
    p = Path(path)
    if not p.is_file() or p.stat().st_size > MAX_BYTES:
        fail('WARRANT_LIMIT', 'Missing or oversized technical warrants (max 2 MiB)')
    return read_json(p)
