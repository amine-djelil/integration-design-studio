"""Context-scoped architecture rules: applicability is not compliance or approval.

This capability NEVER chooses a pattern or grants organization-policy authority to
external guidance. Facts are declared by a named author; quote presence merely
verifies that certain text exists, not that the fact's interpretation is true.
"""
from datetime import date
from pathlib import Path
import math

from .model import ID, SHA, STR, arr, digest, fail, obj, read_json, validate
from .store import atomic_json
from .assurance import SCOPE_NOTICE
from .i18n import tr

CLASSIFICATIONS = {'synthetic', 'internal', 'restricted'}
MAX_BYTES = 2 * 1024 * 1024
SOURCE = obj({
    'id': ID, 'title': STR, 'authors': arr(STR, 1), 'url': STR, 'locator': STR,
    'source_version': STR, 'checked_on': STR, 'interpretation': STR, 'reuse_limit': STR,
})
PREDICATE = obj({'facet': ID, 'operator': {'enum': ['eq', 'in', 'gte', 'lte']}, 'value': {}})
APPLICABILITY = obj({'all': arr(PREDICATE), 'any': arr(PREDICATE)})
RULE = obj({
    'id': ID, 'version': STR, 'title': STR,
    'authority': {'enum': ['external_guidance', 'organization_policy', 'platform_profile']},
    'governance_status': {'enum': ['draft', 'declared_adopted']},
    'owner': STR, 'severity': {'enum': ['major', 'advisory']},
    'criterion_ids': arr(ID, 1), 'source_ids': arr(ID, 1),
    'applies_when': APPLICABILITY, 'requested_facets': arr(ID, 1),
    'question': STR, 'limitation': STR,
})
RULEBOOK = obj({
    'schema': {'const': 'contextual-rulebook/0.1'}, 'id': ID, 'version': STR,
    'owner': STR, 'classification': {'enum': sorted(CLASSIFICATIONS)},
    'sources': arr(SOURCE, 1), 'rules': arr(RULE, 1),
})
SCOPE = obj({'phase': ID, 'flow': ID, 'boundary': ID, 'country': ID, 'system': ID, 'environment': ID}, ['phase', 'flow', 'boundary'])
FACT = obj({
    'facet': ID, 'value': {}, 'basis': {'enum': ['assumption', 'human_declaration', 'document_claim']},
    'claim_ids': arr(ID), 'author': STR, 'scope': SCOPE,
}, ['facet', 'value', 'basis', 'claim_ids', 'author'])
OPTION = obj({'option_id': ID, 'facts': arr(FACT)})
CONTEXT = obj({
    'schema': {'const': 'contextual-design-context/0.1'}, 'id': ID,
    'classification': {'enum': sorted(CLASSIFICATIONS)},
    'decision_sha256': SHA, 'options': arr(OPTION, 1),
})


def _ids(rows):
    return [x['id'] for x in rows]


def _unique(ids, error='CONTEXT_DUPLICATE'):
    if len(ids) != len(set(ids)):
        fail(error, 'Duplicate identity in contextual rule inputs')


def _scalar(value):
    return (type(value) in (str, int, float, bool) and
            (type(value) is not str or 0 < len(value) <= 256) and
            (type(value) is not float or math.isfinite(value)))


def _predicate_shape(test):
    value = test['value']
    if test['operator'] == 'in':
        if not isinstance(value, list) or not 1 <= len(value) <= 50 or not all(_scalar(x) for x in value):
            fail('RULE_PREDICATE', 'in requires a bounded array of scalar values')
    elif not _scalar(value):
        fail('RULE_PREDICATE', 'A predicate requires a scalar value')
    elif test['operator'] in ('gte', 'lte') and type(value) not in (int, float):
        fail('RULE_PREDICATE', 'Numeric comparison requires a number (not bool)')


def check_rulebook(book, today=None):
    """today: ISO date of the review so that the check is reproducible; defaults to the wall clock."""
    validate(book, RULEBOOK)
    if len(book['rules']) > 100 or len(book['sources']) > 200:
        fail('RULE_LIMIT', 'Too many rules/sources in one qualified rulebook')
    _unique(_ids(book['rules']))
    _unique(_ids(book['sources']))
    sources = set(_ids(book['sources']))
    for ref in book['sources']:
        if not isinstance(ref['url'], str) or not ref['url'].startswith('https://') or len(ref['url']) > 2048:
            fail('RULE_SOURCE', 'Source requires an explicit HTTPS URL')
        try:
            checked = date.fromisoformat(ref['checked_on'])
        except (ValueError, TypeError):
            fail('RULE_SOURCE', 'Source check date must be ISO-8601')
        if checked > (date.fromisoformat(today) if today else date.today()) or checked.isoformat() != ref['checked_on']:
            fail('RULE_SOURCE', 'Source check date cannot be in the future or imprecise')
    for rule in book['rules']:
        if rule['authority'] == 'external_guidance' and rule['governance_status'] == 'declared_adopted':
            fail('RULE_AUTHORITY', 'External guidance cannot be adopted as organization policy by this rulebook')
        _unique(rule['source_ids'])
        _unique(rule['criterion_ids'])
        _unique(rule['requested_facets'])
        if any(s not in sources for s in rule['source_ids']):
            fail('RULE_SOURCE', 'Unknown rule source reference')
        when = rule['applies_when']
        if not (when['all'] or when['any']):
            fail('RULE_PREDICATE', 'Context-specific rules require an explicit applicability expression')
        if len(when['all']) + len(when['any']) > 20:
            fail('RULE_LIMIT', 'Too many conditions on one rule')
        for test in when['all'] + when['any']:
            _predicate_shape(test)
    return book


def _same(value, expected):
    """Strict typed equality, except that int and float compare by value (100 == 100.0);
    booleans never equal numbers and no string coercion is ever attempted."""
    numeric = (int, float)
    if isinstance(value, bool) or isinstance(expected, bool):
        return type(value) is type(expected) and value == expected
    if isinstance(value, numeric) and isinstance(expected, numeric):
        return value == expected
    return type(value) is type(expected) and value == expected


def _test(test, facts):
    fact = facts.get(test['facet'])
    if fact is None or fact['value'] == 'UNBOUND':
        return 'UNKNOWN'
    value = fact['value']
    expected = test['value']
    if test['operator'] == 'eq':
        value_match = _same(value, expected)
    elif test['operator'] == 'in':
        value_match = any(_same(value, x) for x in expected)
    else:
        if type(value) not in (int, float):
            return 'UNKNOWN'
        value_match = value >= expected if test['operator'] == 'gte' else value <= expected
    return 'TRUE' if value_match else 'FALSE'


def _all(values):
    if 'FALSE' in values:
        return 'FALSE'
    if 'UNKNOWN' in values:
        return 'UNKNOWN'
    return 'TRUE'


def _any(values):
    if not values or 'TRUE' in values:
        return 'TRUE'
    if 'UNKNOWN' in values:
        return 'UNKNOWN'
    return 'FALSE'


def applicability(rule, facts):
    when = rule['applies_when']
    all_tests = [_test(x, facts) for x in when['all']]
    any_tests = [_test(x, facts) for x in when['any']]
    state = _all([_all(all_tests), _any(any_tests)])
    return {'TRUE': 'APPLICABLE', 'FALSE': 'NOT_APPLICABLE', 'UNKNOWN': 'UNDETERMINED'}[state]


def check_context(context, request, assessment, book):
    validate(context, CONTEXT)
    if context['classification'] != book['classification'] or context['classification'] != request['classification']:
        fail('CONTEXT_CLASSIFICATION', 'The context, rulebook and decision must have identical classifications')
    if context['decision_sha256'] != digest(request):
        fail('CONTEXT_STALE_DECISION', 'Context must be pinned to this exact architecture decision')
    option_ids = {x['id'] for x in request['options']['alternatives']}
    context_ids = [x['option_id'] for x in context['options']]
    _unique(context_ids)
    if set(context_ids) != option_ids:
        fail('CONTEXT_OPTIONS', 'All options must be assessed, exactly once')
    criteria_ids = {x['id'] for x in request['options']['criteria']}
    if any(c not in criteria_ids for r in book['rules'] for c in r['criterion_ids']):
        fail('RULE_CRITERION', 'Rulebook refers to an unknown decision criterion')
    claims = {x['id']: x for x in assessment['claims']}
    for option in context['options']:
        if len(option['facts']) > 150:
            fail('RULE_LIMIT', 'Too many contextual facts in one alternative')
        _unique([x['facet'] for x in option['facts']])
        for fact in option['facts']:
            if not _scalar(fact['value']):
                fail('CONTEXT_FACT', 'Fact value must be a bounded string, number or boolean')
            _unique(fact['claim_ids'])
            if fact['basis'] == 'document_claim':
                if not fact['claim_ids'] or 'scope' not in fact:
                    fail('CONTEXT_CLAIM', 'Document facts require exact scope and at least one cited claim')
                for cid in fact['claim_ids']:
                    if cid not in claims:
                        fail('CONTEXT_CLAIM', 'Unknown claim ID')
                    claim = claims[cid]
                    if (claim['attribute'] != fact['facet'] or type(fact['value']) is not str
                            or claim['value'] != fact['value'] or claim['scope'] != fact['scope']):
                        fail('CONTEXT_CLAIM', 'Claim attribute, value and exact scope must match; no semantic coercion')
            elif fact['claim_ids']:
                fail('CONTEXT_CLAIM', 'Assumptions/declarations cannot inherit citation assurance')
    return context


def _qualification(rule, facts, claims):
    applicable = applicability(rule, facts)
    if applicable == 'NOT_APPLICABLE':
        return ('NOT_APPLICABLE', [], [])
    if applicable == 'UNDETERMINED':
        fields = [p['facet'] for p in rule['applies_when']['all'] + rule['applies_when']['any']
                  if p['facet'] not in facts or facts[p['facet']]['value'] == 'UNBOUND']
        return ('CONTEXT_UNDETERMINED', sorted(set(fields)), [])
    missing = sorted(set(x for x in rule['requested_facets']
                         if x not in facts or facts[x]['value'] == 'UNBOUND'))
    if missing:
        return ('EVIDENCE_GAP', missing, [])
    basis = sorted(set(facts[x]['basis'] for x in rule['requested_facets']))
    if 'assumption' in basis:
        status = 'ASSUMED_NOT_VERIFIED'
    elif 'human_declaration' in basis:
        status = 'DECLARED_NOT_VERIFIED'
    else:
        verified = all(all(claims[cid]['source_status'] == 'QUOTE_PRESENT'
                           for cid in facts[x]['claim_ids']) for x in rule['requested_facets'])
        status = 'QUOTE_PRESENT_SEMANTICS_UNVERIFIED' if verified else 'SOURCE_UNVERIFIED'
    return status, [], basis


def qualify(book, context, request, assessment):
    check_rulebook(book)
    check_context(context, request, assessment, book)
    claims = {x['id']: x for x in assessment['claims']}
    sources = {x['id']: x for x in book['sources']}
    matrix = []
    for option in context['options']:
        facts = {x['facet']: x for x in option['facts']}
        for rule in book['rules']:
            state = applicability(rule, facts)
            status, missing, bases = _qualification(rule, facts, claims)
            matrix.append({
                'option_id': option['option_id'], 'rule_id': rule['id'],
                'criterion_ids': rule['criterion_ids'], 'authority': rule['authority'],
                'governance_status': rule['governance_status'], 'owner': rule['owner'],
                'severity': rule['severity'], 'applicability': state,
                'evidence_status': status, 'missing_facets': missing, 'fact_bases': bases,
                'source_ids': rule['source_ids'], 'question': rule['question'],
                'limitation': rule['limitation'],
                'fact_evidence': [{
                    'facet': facet, 'basis': facts[facet]['basis'],
                    'claim_ids': facts[facet]['claim_ids'],
                    'scope': facts[facet].get('scope'),
                    'quote_statuses': {cid: claims[cid]['source_status'] for cid in facts[facet]['claim_ids']},
                } for facet in rule['requested_facets'] if facet in facts],
                'human_decision_required': True,
            })
    gaps = sum(x['evidence_status'] in ('EVIDENCE_GAP', 'CONTEXT_UNDETERMINED',
                                       'ASSUMED_NOT_VERIFIED', 'SOURCE_UNVERIFIED') for x in matrix)
    return {
        'schema': 'contextual-rule-qualification-result/0.1',
        'rulebook_sha256': digest(book), 'context_sha256': digest(context),
        'decision_sha256': digest(request), 'classification': context['classification'],
        'matrix': matrix, 'sources': sources,
        'summary': {
            'pairs': len(matrix),
            'applicable': sum(x['applicability'] == 'APPLICABLE' for x in matrix),
            'not_applicable': sum(x['applicability'] == 'NOT_APPLICABLE' for x in matrix),
            'undetermined': sum(x['applicability'] == 'UNDETERMINED' for x in matrix),
            'qualification_gaps': gaps,
        },
        'status': 'REVISION_REQUIRED' if gaps else 'HUMAN_REVIEW_REQUIRED',
        'architectural_validity': 'NOT_DECIDED', 'policy_adoption': 'NOT_AUTHENTICATED',
        'automated_pattern_selection': False,
    }


def render(assessment):
    none = tr('none listed')
    lines = ['# ' + tr('IAF — Contextual qualification of the rules'), '', tr(SCOPE_NOTICE), '',
             tr('Rules are neither compliance verdicts nor approvals.'),
             tr('Governance declarations and references are not authenticated by this engine.'), '',
             tr('Status: **{status}**; rules: **{pairs}** option/rule pairs.').format(
                 status=assessment['status'], pairs=assessment['summary']['pairs']),
             tr('Rules SHA-256: `{rules}`; context SHA-256: `{context}`').format(
                 rules=assessment['rulebook_sha256'], context=assessment['context_sha256']), '',
             tr('| Option | Rule | Authority | Applicability | Evidence |'),
             '|---|---|---|---|---|']
    for row in assessment['matrix']:
        lines.append('| ' + ' | '.join(str(row[k]).replace('|', '\\|').replace('\n', ' ')
                                     for k in ('option_id','rule_id','authority','applicability','evidence_status')) + ' |')
    lines += ['', '## ' + tr('Questions and sources to qualify'), '']
    for row in assessment['matrix']:
        if row['applicability'] == 'NOT_APPLICABLE':
            continue
        lines += [f"### {row['option_id']} / {row['rule_id']}", row['question'],
                  tr('Unknown properties: {items}').format(items=', '.join(row['missing_facets']) or none),
                  tr('Limits: {text}').format(text=row['limitation'])]
        for fact in row['fact_evidence']:
            lines.append(tr('Fact used: {facet} — {basis}; claims: {claims}; scope: {scope}; quotation presence: {quotes}').format(
                facet=fact['facet'], basis=fact['basis'], claims=', '.join(fact['claim_ids']) or none,
                scope=str(fact['scope'] or tr('not provided')), quotes=str(fact['quote_statuses'])))
        for sid in row['source_ids']:
            ref = assessment['sources'][sid]
            lines.append(tr('- {title} — {url}; locator: {locator}; declared consultation: {checked_on}; '
                            'interpretation: {interpretation}; reuse limits: {reuse_limit}').format(
                title=ref['title'], url=ref['url'], locator=ref['locator'], checked_on=ref['checked_on'],
                interpretation=ref['interpretation'], reuse_limit=ref['reuse_limit']))
        lines.append('')
    lines += ['## ' + tr('Decision'), '',
              tr('No approval recorded. An architect must qualify the assumptions, requirements and trade-offs.'), '']
    return '\n'.join(lines)


def read_input(path):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        fail('RULE_LIMIT', 'Missing or oversized rulebook/context (max 2 MiB)')
    return read_json(path)
