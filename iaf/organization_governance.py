"""Version-pinned, organization-specific architecture review (not policy authorization).

This module never adopts policies, approves exceptions, or decides architecture.
Organization packs are independent JSON inputs; rule applicability is three-valued.
Policy applicability, design declarations, source-file integrity and human authority
are deliberately different assertions.
"""
from datetime import date
from pathlib import Path
import hashlib
import math

from .model import ID, SHA, STR, arr, digest, fail, obj, read_json, validate
from .assurance import scope_notice
from .i18n import tr

CLASS = {'enum': ['synthetic', 'internal', 'restricted']}
LIFECYCLE = {'enum': ['proposed', 'declared_approved', 'superseded', 'retired']}
SCALAR = {}
CONDITION = obj({'facet': ID, 'operator': {'enum': ['eq', 'in', 'gte', 'lte']}, 'value': SCALAR})
SOURCE = obj({
    'id': ID, 'title': STR, 'kind': {'enum': ['policy', 'standard', 'constraint', 'adr', 'exception', 'reference']},
    'issuer': STR, 'version': STR, 'locator': STR, 'sha256': SHA,
    'classification': CLASS, 'snapshot_path': STR,
}, ['id', 'title', 'kind', 'issuer', 'version', 'locator', 'sha256', 'classification'])
APPROVAL = obj({'record_id': ID, 'authority': STR, 'approved_on': STR, 'source_id': ID})
COMPOSITE = obj({'all': arr(CONDITION), 'any': arr(CONDITION), 'not': arr(CONDITION)}, [])
EXPECTATION = {'anyOf': [CONDITION, COMPOSITE]}
POLICY = obj({
    'id': ID, 'version': STR, 'title': STR, 'kind': {'enum': ['policy', 'standard', 'constraint', 'adr']},
    'lifecycle': LIFECYCLE, 'severity': {'enum': ['mandatory', 'advisory']},
    'owner': STR, 'source_ids': arr(ID, 1), 'effective_from': STR,
    'effective_until': STR, 'applies_when': arr(CONDITION), 'expectation': EXPECTATION,
    'rationale': STR, 'supersedes': arr(ID), 'approval': APPROVAL,
}, ['id', 'version', 'title', 'kind', 'lifecycle', 'severity', 'owner', 'source_ids',
    'effective_from', 'applies_when', 'expectation', 'rationale'])
EXCEPTION = obj({
    'id': ID, 'policy_id': ID, 'lifecycle': LIFECYCLE, 'reason': STR,
    'owner': STR, 'source_ids': arr(ID, 1), 'effective_from': STR, 'effective_until': STR,
    'applies_when': arr(CONDITION), 'option_ids': arr(ID), 'approval': APPROVAL,
}, ['id', 'policy_id', 'lifecycle', 'reason', 'owner', 'source_ids',
    'effective_from', 'applies_when', 'option_ids'])
PACK = obj({
    'schema': {'const': 'organization-policy-pack/0.1'}, 'id': ID, 'organization_id': ID,
    'version': STR, 'classification': CLASS, 'owner': STR,
    'sources': arr(SOURCE, 1), 'policies': arr(POLICY, 1), 'exceptions': arr(EXCEPTION),
})
FACT = obj({
    'facet': ID, 'value': SCALAR,
    'basis': {'enum': ['design_declaration', 'human_declaration', 'assumption', 'document_claim']},
    'author': STR, 'claim_ids': arr(ID),
    'source_scope': obj({'phase': ID, 'flow': ID, 'boundary': ID, 'country': ID, 'system': ID, 'environment': ID},
                        ['phase', 'flow', 'boundary']),
}, ['facet', 'value', 'basis', 'author', 'claim_ids'])
OPTION = obj({'option_id': ID, 'facts': arr(FACT)})
CONTEXT = obj({
    'schema': {'const': 'organization-design-context/0.1'}, 'id': ID,
    'organization_id': ID, 'classification': CLASS, 'decision_sha256': SHA,
    'as_of': STR, 'scope_facts': arr(FACT), 'options': arr(OPTION, 1),
})
MAX_INPUT_BYTES = 2 * 1024 * 1024
MAX_SNAPSHOT_BYTES = 5 * 1024 * 1024
MAX_POLICIES = 150
MAX_PAIRS = 1500


def _unique(values, label):
    if len(set(values)) != len(values):
        fail('ORG_DUPLICATE', 'Duplicate ' + label)


def _iso(value):
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() != value:
            raise ValueError('Not canonical ISO date')
    except (TypeError, ValueError):
        fail('ORG_DATE', 'Dates must use YYYY-MM-DD')
    return parsed


def _scalar(value):
    return (type(value) in (bool, int, float, str)
            and (type(value) is not float or math.isfinite(value))
            and (type(value) is not str or 0 < len(value) <= 256))


def _predicate(test, *, prefixed=None):
    facet = test['facet']
    if prefixed and not facet.startswith(prefixed):
        fail('ORG_FACET', 'Expected scoped facet beginning with ' + prefixed)
    if not prefixed and not facet.startswith(('context.', 'design.')):
        fail('ORG_FACET', 'Applicability condition requires context. or design. prefix')
    expected = test['value']
    if test['operator'] == 'in':
        if not isinstance(expected, list) or not 1 <= len(expected) <= 50 or not all(_scalar(x) for x in expected):
            fail('ORG_PREDICATE', 'in requires a non-empty bounded scalar array')
    elif not _scalar(expected):
        fail('ORG_PREDICATE', 'A condition requires a bounded scalar')
    if test['operator'] in ('gte', 'lte') and type(expected) not in (int, float):
        fail('ORG_PREDICATE', 'Numeric comparison requires a number')


def _safe_source_path(root, relative):
    path = Path(relative)
    if path.is_absolute() or '..' in path.parts or not path.parts or path.parts[0] == '.':
        fail('ORG_SOURCE_PATH', 'Snapshot must be a relative path under source root')
    resolved_root = Path(root).resolve()
    resolved = (resolved_root / path).resolve()
    if not resolved.is_relative_to(resolved_root):
        fail('ORG_SOURCE_PATH', 'Source snapshot escapes source root')
    return resolved


def check_pack(pack, source_root=None):
    validate(pack, PACK)
    if len(pack['policies']) > MAX_POLICIES or len(pack['sources']) > 250 or len(pack['exceptions']) > 150:
        fail('ORG_LIMIT', 'Organization pack exceeds safe limits')
    sources = {x['id']: x for x in pack['sources']}
    policies = {x['id']: x for x in pack['policies']}
    _unique([x['id'] for x in pack['sources']], 'source')
    _unique([x['id'] for x in pack['policies']], 'policy')
    _unique([x['id'] for x in pack['exceptions']], 'exception')
    source_integrity = {}
    for row in pack['sources']:
        if row['classification'] != pack['classification']:
            fail('ORG_CLASSIFICATION', 'All policy sources must match the pack classification')
        if 'snapshot_path' not in row or source_root is None:
            source_integrity[row['id']] = 'SNAPSHOT_NOT_VERIFIED'
            continue
        path = _safe_source_path(source_root, row['snapshot_path'])
        if not path.is_file() or path.stat().st_size > MAX_SNAPSHOT_BYTES:
            fail('ORG_SOURCE', 'Missing or oversized policy snapshot: ' + row['id'])
        if hashlib.sha256(path.read_bytes()).hexdigest() != row['sha256']:
            fail('ORG_SOURCE_TAMPERED', 'Organization source snapshot SHA-256 mismatch: ' + row['id'])
        source_integrity[row['id']] = 'SHA256_MATCH_ONLY'
    for row in [*pack['policies'], *pack['exceptions']]:
        ids = row['source_ids']
        _unique(ids, 'source reference')
        if any(x not in sources for x in ids):
            fail('ORG_REFERENCE', 'Unknown source in policy or exception')
        _iso(row['effective_from'])
        if 'effective_until' in row and _iso(row['effective_until']) < _iso(row['effective_from']):
            fail('ORG_DATE', 'Effective end precedes start')
        if len(row['applies_when']) > 30:
            fail('ORG_LIMIT', 'Too many applicability conditions')
        _unique([x['facet'] for x in row['applies_when']], 'applicability facet')
        for p in row['applies_when']:
            _predicate(p)
        if row['lifecycle'] == 'declared_approved' and 'approval' not in row:
            fail('ORG_APPROVAL', 'Declared approved policies and exceptions require a decision record')
        if 'approval' in row:
            record = row['approval']
            _iso(record['approved_on'])
            if record['source_id'] not in sources or record['source_id'] not in ids:
                fail('ORG_APPROVAL', 'Approval record must refer to a cited source')
    for row in pack['policies']:
        for test in _expectation_conditions(row['expectation']):
            _predicate(test, prefixed='design.')
        if _is_composite(row['expectation']) and not _expectation_conditions(row['expectation']):
            fail('ORG_PREDICATE', 'A composite expectation requires at least one condition')
        ancestors = row.get('supersedes', [])
        _unique(ancestors, 'supersedes reference')
        if row['id'] in ancestors or any(x not in policies for x in ancestors):
            fail('ORG_REFERENCE', 'Invalid policy supersession reference')
        if any(policies[x]['lifecycle'] != 'superseded' for x in ancestors):
            fail('ORG_SUPERSESSION', 'Superseded policies must be explicitly marked superseded')
    # Even historical decisions must have an acyclic provenance chain.
    def _walk(pid, visiting, completed):
        if pid in visiting:
            fail('ORG_SUPERSESSION', 'Policy supersession cycle')
        if pid in completed:
            return
        visiting.add(pid)
        for old_id in policies[pid].get('supersedes', []):
            _walk(old_id, visiting, completed)
        visiting.remove(pid)
        completed.add(pid)
    done = set()
    for pid in policies:
        _walk(pid, set(), done)
    for row in pack['exceptions']:
        if row['policy_id'] not in policies:
            fail('ORG_REFERENCE', 'Exception references an unknown policy')
        _unique(row['option_ids'], 'exception option')
    return source_integrity


def _facts(rows, prefix, claims):
    mapped = {}
    for item in rows:
        key = item['facet']
        if not key.startswith(prefix) or len(key) <= len(prefix):
            fail('ORG_FACET', 'Fact must be in ' + prefix + ' namespace')
        if key in mapped:
            fail('ORG_DUPLICATE', 'Duplicated architectural/context facet: ' + key)
        if not _scalar(item['value']) or item['value'] == 'UNBOUND':
            fail('ORG_FACT', 'Fact value must be bounded and not UNBOUND')
        _unique(item['claim_ids'], 'claim reference')
        if item['basis'] == 'document_claim':
            if not item['claim_ids'] or 'source_scope' not in item or type(item['value']) is not str:
                fail('ORG_CLAIM', 'Document claims require exact scope and string value')
            for cid in item['claim_ids']:
                claim = claims.get(cid)
                if claim is None or claim['attribute'] != key[len(prefix):] or claim['value'] != item['value'] or claim['scope'] != item['source_scope']:
                    fail('ORG_CLAIM', 'Claim value, attribute and full source scope must match')
        elif item['claim_ids'] or 'source_scope' in item:
            fail('ORG_CLAIM', 'Only document claims may inherit source attribution')
        mapped[key] = item
    return mapped


def check_context(context, pack, decision, assessment):
    validate(context, CONTEXT)
    if (context['organization_id'] != pack['organization_id']
            or context['classification'] != pack['classification']
            or context['classification'] != decision['classification']):
        fail('ORG_BOUNDARY', 'Organization identity and classification must match the decision')
    if context['decision_sha256'] != digest(decision):
        fail('ORG_STALE', 'Organizational context is not pinned to this decision revision')
    _iso(context['as_of'])
    option_ids = {x['id'] for x in decision['options']['alternatives']}
    _unique([x['option_id'] for x in context['options']], 'option')
    if {x['option_id'] for x in context['options']} != option_ids:
        fail('ORG_OPTIONS', 'Every alternative must be evaluated exactly once')
    if (len(context['scope_facts']) > 100 or any(len(x['facts']) > 150 for x in context['options'])
            or len(context['options']) * len(pack['policies']) > MAX_PAIRS):
        fail('ORG_LIMIT', 'Too many context facts or rule/option pairs')
    claims = {x['id']: x for x in assessment['claims']}
    scoped = _facts(context['scope_facts'], 'context.', claims)
    if 'context.organization_id' in scoped:
        fail('ORG_BOUNDARY', 'organization_id is reserved and cannot be overridden')
    for opt in context['options']:
        _facts(opt['facts'], 'design.', claims)
    return True


def _pred_state(test, facts):
    fact = facts.get(test['facet'])
    if fact is None:
        return 'UNKNOWN'
    actual, target = fact['value'], test['value']
    if test['operator'] == 'eq':
        result = type(actual) is type(target) and actual == target
    elif test['operator'] == 'in':
        result = any(type(actual) is type(x) and actual == x for x in target)
    else:
        if type(actual) not in (int, float):
            return 'UNKNOWN'
        result = actual >= target if test['operator'] == 'gte' else actual <= target
    return 'TRUE' if result else 'FALSE'


def _applicability(conditions, facts):
    statuses = [_pred_state(p, facts) for p in conditions]
    if 'FALSE' in statuses:
        return 'NOT_APPLICABLE', []
    unknown = sorted({p['facet'] for p, state in zip(conditions, statuses) if state == 'UNKNOWN'})
    return ('UNDETERMINED', unknown) if unknown else ('APPLICABLE', [])


def _lifecycle(row, as_of):
    if row['lifecycle'] != 'declared_approved':
        return row['lifecycle'].upper()
    today = _iso(as_of)
    if today < _iso(row['approval']['approved_on']):
        return 'NOT_YET_APPROVED'
    if today < _iso(row['effective_from']):
        return 'NOT_YET_EFFECTIVE'
    if 'effective_until' in row and today > _iso(row['effective_until']):
        return 'EXPIRED'
    return 'ACTIVE_DECLARED'


def _evidence(fact, claims):
    if fact is None:
        return 'NOT_PROVIDED'
    if fact['basis'] == 'assumption':
        return 'ASSUMPTION_ONLY'
    if fact['basis'] in ('human_declaration', 'design_declaration'):
        return 'DECLARED_NOT_VERIFIED'
    if all(claims[c]['source_status'] == 'QUOTE_PRESENT' for c in fact['claim_ids']):
        return 'QUOTED_NOT_SEMANTICALLY_VERIFIED'
    return 'SOURCE_QUOTE_NOT_VERIFIED'


def _is_composite(expectation):
    return isinstance(expectation, dict) and 'facet' not in expectation


def _expectation_conditions(expectation):
    if _is_composite(expectation):
        return [*expectation.get('all', []), *expectation.get('any', []), *expectation.get('not', [])]
    return [expectation]


def _expectation_facets(expectation):
    return sorted({c['facet'] for c in _expectation_conditions(expectation)})


def _expectation_state(expectation, facts):
    """Three-valued evaluation of a scalar or composite (all/any/not) expectation."""
    if not _is_composite(expectation):
        return _pred_state(expectation, facts)
    states = []
    for test in expectation.get('all', []):
        states.append(_pred_state(test, facts))
    any_states = [_pred_state(test, facts) for test in expectation.get('any', [])]
    if any_states:
        states.append('TRUE' if 'TRUE' in any_states else 'UNKNOWN' if 'UNKNOWN' in any_states else 'FALSE')
    for test in expectation.get('not', []):
        inner = _pred_state(test, facts)
        states.append({'TRUE': 'FALSE', 'FALSE': 'TRUE', 'UNKNOWN': 'UNKNOWN'}[inner])
    if 'FALSE' in states:
        return 'FALSE'
    if 'UNKNOWN' in states:
        return 'UNKNOWN'
    return 'TRUE'


def _interval(cond):
    if cond['operator'] == 'gte':
        return (cond['value'], math.inf)
    if cond['operator'] == 'lte':
        return (-math.inf, cond['value'])
    if cond['operator'] == 'eq' and type(cond['value']) in (int, float):
        return (cond['value'], cond['value'])
    return None


def _compatible(p, q):
    """Logical compatibility of two scalar conditions on one facet: True, False or None (unknown).

    eq/in on labels: compatible if the value sets intersect. Numeric gte/lte/eq: compatible if
    the intervals intersect (v1.19: numeric conflicts such as <=200 and >=500 are detected).
    """
    if p['operator'] in ('eq', 'in') and q['operator'] in ('eq', 'in'):
        left = p['value'] if p['operator'] == 'in' else [p['value']]
        right = q['value'] if q['operator'] == 'in' else [q['value']]
        return any(type(a) is type(b) and a == b for a in left for b in right)
    left, right = _interval(p), _interval(q)
    if left is None or right is None:
        return None
    return max(left[0], right[0]) <= min(left[1], right[1])


def _document_support(expectation, claims, facets):
    """Compare the expectation to DOCUMENT claims (not declarations) through the facet dictionary."""
    if _is_composite(expectation):
        return {'status': 'NOT_COMPARABLE', 'claim_ids': []}
    wanted = facets.canonical(expectation['facet']).split('.', 1)[-1]
    matching = [c for c in claims.values() if facets.canonical(c['attribute']) == wanted]
    if not matching:
        return {'status': 'NO_DOCUMENT_FACT', 'claim_ids': []}
    states = set()
    for claim in matching:
        state = _pred_state(expectation, {expectation['facet']: {'value': claim['value']}})
        states.add(state)
    verified = all(c['source_status'] == 'QUOTE_PRESENT' for c in matching)
    if states == {'TRUE'}:
        status = 'DOCUMENT_SUPPORTS'
    elif 'FALSE' in states and 'TRUE' in states:
        status = 'DOCUMENT_DIVERGENT'
    elif 'FALSE' in states:
        status = 'DOCUMENT_CONTRADICTS'
    else:
        status = 'NOT_COMPARABLE'
    return {'status': status + ('' if verified else '_QUOTE_UNVERIFIED'), 'claim_ids': sorted(c['id'] for c in matching)}


def evaluate(pack, context, decision, assessment, source_root=None):
    source_integrity = check_pack(pack, source_root)
    check_context(context, pack, decision, assessment)
    claims = {x['id']: x for x in assessment['claims']}
    sources = {x['id']: x for x in pack['sources']}
    from .facets import load as _load_facets
    facets_dictionary = _load_facets()
    context_facts = _facts(context['scope_facts'], 'context.', claims)
    context_facts['context.organization_id'] = {
        'value': context['organization_id'], 'basis': 'human_declaration', 'claim_ids': [], 'author': 'IAF_CONTEXT'
    }
    matrix, conflicts, exceptions_report, exception_review = [], [], [], []
    option_ids = {o['option_id'] for o in context['options']}
    for exc in pack['exceptions']:
        if any(x not in option_ids for x in exc['option_ids']):
            fail('ORG_OPTIONS', 'Exception references an unknown alternative')
    for option in context['options']:
        design_facts = _facts(option['facts'], 'design.', claims)
        facts = {**context_facts, **design_facts}
        active_applicable = []
        for policy in pack['policies']:
            life = _lifecycle(policy, context['as_of'])
            applicable, missing = _applicability(policy['applies_when'], facts)
            expectation = policy['expectation']
            facet_ids = _expectation_facets(expectation)
            fact = design_facts.get(facet_ids[0]) if len(facet_ids) == 1 else None
            composite_known = all(f in design_facts for f in facet_ids)
            integrity = {sid: source_integrity[sid] for sid in policy['source_ids']}
            evidence = _evidence(fact, claims) if not _is_composite(expectation) else (
                'DECLARED_NOT_VERIFIED' if composite_known else 'NOT_PROVIDED')
            state = _expectation_state(expectation, design_facts)
            if life != 'ACTIVE_DECLARED':
                finding = 'NOT_ENFORCEABLE'
            elif applicable == 'NOT_APPLICABLE':
                finding = 'NOT_APPLICABLE'
            elif applicable == 'UNDETERMINED':
                finding = 'APPLICABILITY_UNDETERMINED'
            elif (not _is_composite(expectation) and fact is None) or state == 'UNKNOWN':
                finding = 'NOT_EVALUATED'
            elif state == 'FALSE':
                finding = 'POTENTIAL_VIOLATION_REVIEW_REQUIRED'
            else:
                finding = 'DECLARED_ALIGNMENT_NOT_APPROVAL'
            # The source document describes the proposed candidate; other alternatives are compared to it only
            # when their design fact is itself a document claim.
            if option['option_id'] == decision['options']['proposed_option'] or (fact is not None and fact['basis'] == 'document_claim'):
                support = _document_support(expectation, claims, facets_dictionary)
            else:
                support = {'status': 'OPTION_NOT_DOCUMENTED', 'claim_ids': []}
            declaration_without_source = bool(fact is not None and fact['basis'] in ('design_declaration', 'human_declaration')
                                              and support['status'] == 'NO_DOCUMENT_FACT')
            if life == 'ACTIVE_DECLARED' and applicable == 'APPLICABLE' and policy['severity'] == 'mandatory':
                active_applicable.append(policy)
            matched_exceptions = []
            is_gap = (life == 'ACTIVE_DECLARED' and policy['severity'] == 'mandatory'
                      and finding in ('POTENTIAL_VIOLATION_REVIEW_REQUIRED', 'NOT_EVALUATED', 'APPLICABILITY_UNDETERMINED'))
            for exc in pack['exceptions']:
                if exc['policy_id'] != policy['id'] or (exc['option_ids'] and option['option_id'] not in exc['option_ids']):
                    continue
                exc_life = _lifecycle(exc, context['as_of'])
                exc_app, _ = _applicability(exc['applies_when'], facts)
                until = exc.get('effective_until')
                days_left = (_iso(until) - _iso(context['as_of'])).days if until else None
                # T-C09: say what each declared exception does for this option, without ever waiving the gap.
                if exc_life != 'ACTIVE_DECLARED':
                    coverage = 'NOT_IN_FORCE'
                elif exc_app != 'APPLICABLE':
                    coverage = 'OUT_OF_SCOPE' if exc_app == 'NOT_APPLICABLE' else 'SCOPE_UNDETERMINED'
                elif is_gap:
                    coverage = 'COVERS_DECLARED_GAP'
                else:
                    coverage = 'NO_GAP_TO_COVER'
                exception_review.append({'exception_id': exc['id'], 'policy_id': policy['id'], 'option_id': option['option_id'],
                                         'lifecycle': exc_life, 'applicability': exc_app, 'coverage': coverage,
                                         'effective_until': until, 'days_remaining': days_left,
                                         'expires_within_30_days': bool(coverage == 'COVERS_DECLARED_GAP' and days_left is not None and days_left <= 30),
                                         'owner': exc['owner'], 'reason': exc['reason'], 'source_ids': exc['source_ids'],
                                         'authentication': 'DECLARED_NOT_AUTHENTICATED'})
                if exc_life == 'ACTIVE_DECLARED' and exc_app == 'APPLICABLE':
                    matched_exceptions.append(exc['id'])
                    exceptions_report.append({'exception_id': exc['id'], 'policy_id': policy['id'],
                                              'option_id': option['option_id'],
                                              'status': 'DECLARED_EXCEPTION_NOT_AUTHENTICATED',
                                              'coverage': coverage, 'effective_until': until, 'days_remaining': days_left,
                                              'source_ids': exc['source_ids']})
            matrix.append({
                'option_id': option['option_id'], 'policy_id': policy['id'], 'policy_kind': policy['kind'],
                'severity': policy['severity'], 'owner': policy['owner'], 'lifecycle': life,
                'applicability': applicable, 'missing_scope_facets': missing,
                'check_facet': expectation['facet'] if not _is_composite(expectation) else '+'.join(facet_ids),
                'check_operator': expectation['operator'] if not _is_composite(expectation) else 'composite',
                'finding': finding, 'evidence_status': evidence,
                'document_support': support['status'], 'document_claim_ids_for_facet': support['claim_ids'],
                'declaration_without_source': declaration_without_source,
                'design_fact_basis': fact['basis'] if fact else None,
                'document_claim_ids': fact['claim_ids'] if fact else [],
                'source_integrity': integrity, 'exception_ids': matched_exceptions,
                'exception_coverage': 'GAP_COVERED_BY_DECLARED_EXCEPTION' if (is_gap and matched_exceptions) else 'NONE',
                'source_ids': policy['source_ids'], 'human_approval': 'NOT_RECORDED',
            })
        for i, p in enumerate(active_applicable):
            for q in active_applicable[i+1:]:
                if _is_composite(p['expectation']) or _is_composite(q['expectation']):
                    continue
                if p['expectation']['facet'] == q['expectation']['facet'] and _compatible(p['expectation'], q['expectation']) is False:
                    conflicts.append({'option_id': option['option_id'], 'policy_ids': sorted([p['id'], q['id']]),
                                      'facet': p['expectation']['facet'],
                                      'status': 'CONFLICTING_MANDATORY_RULES_REQUIRES_OWNER'})
    # Unknown scope can never be treated as policy clearance.
    mandatory_gaps = [r for r in matrix if r['severity'] == 'mandatory' and r['lifecycle'] == 'ACTIVE_DECLARED'
                      and (r['finding'] in ('POTENTIAL_VIOLATION_REVIEW_REQUIRED', 'NOT_EVALUATED', 'APPLICABILITY_UNDETERMINED')
                           or any(v != 'SHA256_MATCH_ONLY' for v in r['source_integrity'].values()))]
    status = 'REVISION_REQUIRED' if mandatory_gaps or conflicts else 'HUMAN_REVIEW_REQUIRED'
    summary = {'pairs': len(matrix), 'mandatory_attention': len(mandatory_gaps),
               'potential_violations': sum(r['finding'] == 'POTENTIAL_VIOLATION_REVIEW_REQUIRED' for r in matrix),
               'undetermined_scope': sum(r['finding'] == 'APPLICABILITY_UNDETERMINED' for r in matrix),
               'policy_conflicts': len(conflicts), 'declared_exceptions': len(exceptions_report),
               'gaps_with_declared_exception': sum(r['exception_coverage'] != 'NONE' for r in matrix),
               'exceptions_expiring_within_30_days': sum(r['expires_within_30_days'] for r in exception_review),
               'exceptions_without_gap': sum(r['coverage'] == 'NO_GAP_TO_COVER' for r in exception_review),
               'exceptions_not_in_force': sum(r['coverage'] == 'NOT_IN_FORCE' for r in exception_review),
               'document_contradictions': sum(r['document_support'].startswith('DOCUMENT_CONTRADICTS') for r in matrix
                                              if r['finding'] not in ('NOT_APPLICABLE', 'NOT_ENFORCEABLE')),
               'declarations_without_source': sum(r['declaration_without_source'] for r in matrix
                                                  if r['finding'] not in ('NOT_APPLICABLE', 'NOT_ENFORCEABLE'))}
    return {
        'schema': 'organization-governance-evaluation/0.1', 'organization_id': pack['organization_id'],
        'classification': pack['classification'], 'policy_pack_id': pack['id'], 'policy_pack_version': pack['version'],
        'pack_sha256': digest(pack), 'context_sha256': digest(context),
        'decision_request_sha256': digest(decision), 'evaluated_as_of': context['as_of'],
        'source_integrity': source_integrity,
        'sources': {x['id']: {'title': x['title'], 'issuer': x['issuer'], 'version': x['version'],
                             'locator': x['locator'], 'sha256': x['sha256']} for x in sources.values()},
        'policies': {x['id']: {'title': x['title'], 'rationale': x['rationale'], 'version': x['version'],
                               'kind': x['kind'], 'approval_record': x.get('approval'), 'source_ids': x['source_ids'],
                               'expectation': x['expectation'], 'applies_when': x['applies_when']}
                     for x in pack['policies']},
        'matrix': matrix, 'conflicting_obligations': conflicts, 'exceptions': exceptions_report,
        'exception_review': exception_review,
        'summary': summary, 'status': status, 'authority': 'DECLARED_NOT_AUTHENTICATED',
        'human_approval': 'NOT_RECORDED', 'architectural_validity': 'NOT_DECIDED',
        'exceptions_do_not_waive_requirements': True, 'automated_approval': False,
    }


_EXCEPTION_COVERAGE = {
    'COVERS_DECLARED_GAP': 'covers a declared gap (the gap is still counted)', 'NO_GAP_TO_COVER': 'no gap to cover',
    'NOT_IN_FORCE': 'not in force', 'OUT_OF_SCOPE': 'out of scope', 'SCOPE_UNDETERMINED': 'scope undetermined'}


def render(result):
    def safe(x):
        return str(x).replace('\\', '\\\\').replace('`', '\\`').replace('|', '\\|').replace('\n', ' ').replace('\r', ' ')
    lines = ['# ' + tr('IAF — Assessment of organizational rules and decisions'), '', scope_notice(), '',
             tr('**Draft, human approval required.** Adoption states are declared, not authenticated.'),
             tr('A match with a rule does not demonstrate architectural validity.'), '',
             '- ' + tr('Organization: `{value}`').format(value=safe(result['organization_id'])),
             '- ' + tr('Versioned pack: `{value}`').format(value=safe(result['policy_pack_id']) + '@' + safe(result['policy_pack_version'])),
             '- ' + tr('Pack SHA-256: `{value}`').format(value=result['pack_sha256']),
             '- ' + tr('Decision SHA-256: `{value}`').format(value=result['decision_request_sha256']),
             '- ' + tr('Effective date assessed: `{value}`').format(value=result['evaluated_as_of']),
             '- ' + tr('Review status: **{value}**').format(value=result['status']), '',
             tr('| Alternative | Rule/ADR | Applicable | Lifecycle | Severity | Declared gap | Evidence | Document | Exception (declared) |'),
             '|---|---|---|---|---|---|---|---|---|']
    for row in result['matrix']:
        lines.append('| ' + ' | '.join(safe(x) for x in (
            row['option_id'], row['policy_id'], row['applicability'], row['lifecycle'],
            row['severity'], row['finding'], row['evidence_status'],
            row['document_support'] + (' ⚠ ' + tr('declaration without source') if row['declaration_without_source'] else ''),
            (', '.join(row['exception_ids']) + (' — ' + tr('covers the gap (not lifted)') if row.get('exception_coverage', 'NONE') != 'NONE' else '')) or '—')) + ' |')
    lines += ['', '## ' + tr('Declared exceptions'), '']
    if not result.get('exception_review'):
        lines.append(tr('No exception declared for these rules and alternatives.'))
    for row in result.get('exception_review', []):
        if row['effective_until']:
            validity = tr('valid until {date} ({days} d)').format(date=safe(row['effective_until']), days=row['days_remaining'])
        else:
            validity = tr('no end date')
        lines.append('- **' + safe(row['exception_id']) + '** ('
                     + tr('rule {policy}, alternative {option}').format(policy=safe(row['policy_id']), option=safe(row['option_id']))
                     + '): ' + tr(_EXCEPTION_COVERAGE[row['coverage']])
                     + '; ' + tr('lifecycle {lifecycle}').format(lifecycle=safe(row['lifecycle']))
                     + '; ' + validity
                     + (' — **' + tr('expires within 30 days') + '**' if row['expires_within_30_days'] else '')
                     + '; ' + tr('owner {owner}; approval declared, not authenticated.').format(owner=safe(row['owner'])))
    lines += ['', '## ' + tr('Policy decisions and sources'), '']
    for pid, p in result['policies'].items():
        lines += ['### ' + safe(pid) + ' — ' + safe(p['title']),
                  tr('Type: {kind}; version: {version}').format(kind=safe(p['kind']), version=safe(p['version'])),
                  tr('Declared rationale: {rationale}').format(rationale=safe(p['rationale']))]
        if p['approval_record']:
            lines.append(tr('Approval **declared, not authenticated**: {record}').format(record=safe(p['approval_record']['record_id'])))
        for sid in p['source_ids']:
            src = result['sources'][sid]
            lines.append('- ' + safe(src['title']) + ' / ' + safe(src['issuer']) + ' / ' + safe(src['version']) +
                         ' / ' + safe(src['locator']) + ' — SHA256: `' + src['sha256'] +
                         '`; ' + tr('integrity: {status}').format(status=result['source_integrity'][sid]))
        lines.append('')
    lines += ['## ' + tr('Conflicts between obligations'), '']
    for conflict in result['conflicting_obligations']:
        lines.append('- ' + safe(conflict['option_id']) + ': ' + ', '.join(map(safe, conflict['policy_ids'])) + ' '
                     + tr('on {facet} — arbitration by the owners required').format(facet=safe(conflict['facet'])))
    if not result['conflicting_obligations']:
        lines.append(tr('No logical conflict demonstrated under the conditions that actually apply (not an exhaustive guarantee).'))
    lines += ['', '## ' + tr('Limits'), '',
              '- ' + tr('Document column: the expectation is compared with **documentary** claims (through the facet dictionary); a design declaration without a documentary fact is flagged, not refuted.'),
              '- ' + tr('Matching source SHA-256 = unchanged file, not authenticated adoption nor proven interpretation.'),
              '- ' + tr('Design facts are declarative; quotations only demonstrate their presence.'),
              '- ' + tr('A declared exception never erases a gap: approval and scope must be authenticated.'),
              '- ' + tr('Proposed, superseded, expired or out-of-scope rules are not enforced.'),
              '- ' + tr('No approved architecture and no automatic selection.'), '']
    return '\n'.join(lines)


def read_input(path):
    f = Path(path)
    if not f.is_file() or f.stat().st_size > MAX_INPUT_BYTES:
        fail('ORG_LIMIT', 'Missing or oversized organization policy/context JSON (max 2 MiB)')
    return read_json(f)
