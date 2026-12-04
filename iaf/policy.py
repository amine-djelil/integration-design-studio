"""Explicit local governed catalogs. Integrity and declared lifecycle, not SSO trust."""
from datetime import date
from .model import (ID, STR, BOOL, SHA, arr, obj, validate, fail, read_json,
                    digest, canonical, loads)

ORIGIN = 'urn:iaf:governed-catalog'
NULLSTR = {'anyOf': [STR, {'type': 'null'}]}
RULE = obj({
    'id': ID, 'version': STR, 'scope': {'enum': ['generic', 'organization', 'technology']},
    'organization': NULLSTR, 'technology': NULLSTR,
    'status': {'enum': ['draft', 'approved', 'retired']},
    'kind': {'enum': ['recommendation', 'internal_convention', 'requirement']},
    'title': STR, 'owner_role': STR, 'layers': arr(STR, 1),
    'applicability': obj({'mode': {'enum': ['risk_based', 'explicit_profile']},
                          'unknown': {'const': 'requires_review'}}),
    'sources': arr(obj({'url': STR, 'version': STR, 'locator': STR,
        'relationship': STR, 'interpretation': STR, 'verified_on': NULLSTR}), 1),
    'verification': obj({'mode': {'const': 'human_review'}, 'expected_evidence': STR}),
    'review': obj({'validated_by': NULLSTR, 'approval_pr': NULLSTR}),
    'conflicts_with': arr(ID),
    'waiver': obj({'requires_authority': BOOL, 'requires_expiry': BOOL}),
    'valid_from': STR, 'expires_on': STR,
}, ['id', 'version', 'scope', 'status', 'kind', 'title', 'owner_role', 'layers',
    'applicability', 'sources', 'verification', 'review', 'conflicts_with', 'waiver'])
CATALOG = obj({'schema': {'const': 'governed-catalog/0.1'}, 'id': ID,
    'version': STR, 'owner': STR, 'files': arr(STR, 1)})
SNAPSHOT = obj({'schema': {'const': 'governed-snapshot/0.1'}, 'id': ID,
    'version': STR, 'owner': STR, 'assessed_on': STR, 'rules': arr(RULE, 1),
    'assurance': {'const': 'local-declaration-not-authenticated-publication'}})


def day(value):
    try:
        result = date.fromisoformat(value)
    except (ValueError, TypeError):
        fail('POLICY_DATE', 'Policy dates must be YYYY-MM-DD')
    if result.isoformat() != value:
        fail('POLICY_DATE', 'Policy dates must be YYYY-MM-DD')
    return result


def check_rules(rules):
    ids = set()
    for rule in rules:
        validate(rule, RULE)
        if rule['id'] in ids or rule['id'] in rule['conflicts_with']:
            fail('POLICY_CONFLICT', 'Duplicate policy id or self-conflict')
        ids.add(rule['id'])
        scope = rule['scope']
        if scope in ('organization', 'technology') and not rule.get(scope):
            fail('POLICY_SCOPE', 'Contextual policy requires its explicit selector')
        if scope == 'generic' and (rule.get('organization') or rule.get('technology')):
            fail('POLICY_SCOPE', 'Generic policy cannot select an organization or technology')
        if len(set(rule['conflicts_with'])) != len(rule['conflicts_with']):
            fail('POLICY_CONFLICT', 'Duplicate conflict selector')
        if rule['status'] == 'approved':
            if not all(rule['review'].values()) or not rule.get('valid_from') or not rule.get('expires_on'):
                fail('POLICY_APPROVAL', 'Approved policy requires declared approval and validity dates')
            if day(rule['valid_from']) > day(rule['expires_on']):
                fail('POLICY_DATE', 'Policy validity interval is reversed')
            for source in rule['sources']:
                if not source['verified_on'] or 'TO_DEFINE' in canonical(source).decode():
                    fail('POLICY_SOURCE', 'Approved policy requires qualified source references')
                day(source['verified_on'])
    return rules


def prepare(path):
    from pathlib import Path
    from .catalog import contained
    path = Path(path).resolve()
    catalog = read_json(path)
    validate(catalog, CATALOG)
    rules = []
    for relative in catalog['files']:
        file = contained(path.parent, relative)
        if file.stat().st_size > 4 * 1024 * 1024:
            fail('SOURCE_LIMIT', 'Governed rule file exceeds 4 MiB')
        batch = read_json(file)
        if not isinstance(batch, list):
            fail('POLICY_FORMAT', 'Governance kit files must contain arrays of rules')
        rules.extend(batch)
    if not rules:
        fail('POLICY_EMPTY', 'A governed catalog requires rules')
    check_rules(rules)
    value = {'schema': 'governed-snapshot/0.1', 'id': catalog['id'],
        'version': catalog['version'], 'owner': catalog['owner'],
        'rules': rules, 'assessed_on': date.today().isoformat(),
        'assurance': 'local-declaration-not-authenticated-publication'}
    text = canonical(value).decode('utf-8')
    import hashlib
    content = {'origin': ORIGIN, 'owner': catalog['owner'], 'version': catalog['version'],
        'classification': 'internal', 'text': text,
        'text_sha256': hashlib.sha256(text.encode()).hexdigest()}
    return [('policy-' + digest(catalog['id'])[:24], content)], []


def snapshots(store, dossier):
    content = store.get(dossier)['content']
    refs = list(content['sources'])
    declared = {canonical(r) for r in refs}
    for role in ('requirement', 'flow', 'context'):
        for artifact in store.closure([content[role]]):
            if artifact['kind'] == 'SourceSnapshot' and artifact['content']['origin'] == ORIGIN:
                from .model import ref_of
                if canonical(ref_of(artifact)) not in declared:
                    fail('POLICY_LINEAGE', 'Governed policy cannot be removed from its design dossier')
    found = []
    seen = set()
    for ref in refs:
        source = store.get(ref)['content']
        if source['origin'] != ORIGIN:
            continue
        value = loads(source['text'])
        validate(value, SNAPSHOT)
        day(value['assessed_on'])
        check_rules(value['rules'])
        for rule in value['rules']:
            if rule['id'] in seen:
                fail('POLICY_CONFLICT', 'Duplicate governed policy across catalogs')
            seen.add(rule['id'])
        found.append((ref, value))
    return found


def applies(rule, context):
    scope = rule['scope']
    if scope == 'generic':
        return 'YES'
    value = context.get('organization' if scope == 'organization' else 'platform')
    if not value or value in ('UNBOUND', 'UNSPECIFIED'):
        return 'UNKNOWN'
    return 'YES' if value == rule[scope] else 'NO'


def valid_on(rule, on):
    return (rule['status'] == 'approved' and
            day(rule['valid_from']) <= on <= day(rule['expires_on']) and
            all(day(s['verified_on']) <= on for s in rule['sources']))


def check_current(store, dossier, on=None):
    """Recheck validity on new analyses and approvals, without changing historical replay."""
    on = on or date.today()
    context = store.get(store.get(dossier)['content']['context'])['content']
    for _, value in snapshots(store, dossier):
        for rule in value['rules']:
            if (applies(rule, context) != 'NO' and rule['status'] == 'approved'
                    and not valid_on(rule, on)):
                fail('POLICY_EXPIRED', 'Policy is not valid on the current date: ' + rule['id'])


def findings_for_policies(store, dossier):
    context = store.get(store.get(dossier)['content']['context'])['content']
    rows = [(rule, ref, day(value['assessed_on'])) for ref, value in snapshots(store, dossier)
            for rule in value['rules']]
    by_id = {r['id']: (r, ref, on) for r, ref, on in rows}
    findings = []
    def add(key, rule, ref, status, method, message, mandatory=True):
        findings.append({'rule_id': 'iaf-policy-' + digest(key)[:24],
            'rule_version': rule['version'], 'status': status, 'method': method,
            'severity': 'error' if mandatory else 'warning', 'mandatory': mandatory,
            'waivable': False, 'message': rule['id'] + ': ' + message, 'evidence': [ref]})
    pairs = set()
    for rule, ref, on in rows:
        state = applies(rule, context)
        status = ('NOT_APPLICABLE' if state == 'NO' else 'NOT_EVALUATED' if state == 'UNKNOWN'
                  else 'PASS' if valid_on(rule, on) else 'FAIL')
        add('lifecycle-' + rule['id'], rule, ref, status, 'deterministic',
            'Declared lifecycle and context checked as of ' + on.isoformat()
            + '; authenticated publication is not established.')
        add('review-' + rule['id'], rule, ref,
            'NOT_APPLICABLE' if state == 'NO' else 'NOT_EVALUATED',
            'human' if state == 'YES' else 'deterministic',
            rule['title'] + '. Review applicability and evidence: '
            + rule['verification']['expected_evidence'], rule['kind'] != 'recommendation')
        for other_id in rule['conflicts_with']:
            pair = tuple(sorted((rule['id'], other_id)))
            if pair in pairs or state == 'NO':
                continue
            pairs.add(pair)
            other = by_id.get(other_id)
            other_state = applies(other[0], context) if other else 'UNKNOWN'
            conflict = ('NOT_APPLICABLE' if other_state == 'NO' else
                        'FAIL' if state == other_state == 'YES' else 'NOT_EVALUATED')
            add('conflict-' + '|'.join(pair), rule, ref, conflict, 'deterministic',
                'Declared conflict with ' + other_id + '; qualify or revise policy selection.')
    return findings
