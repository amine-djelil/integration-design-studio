"""Mandatory design findings integrated into every ordinary analysis and replay."""
from .design_contracts import check_options, check_justifications
from .model import digest, fail, loads

BRIEF_ORIGIN = 'urn:iaf:design-brief'
PROFILE_ORIGIN = 'urn:iaf:design-profile'
PROPOSAL_ORIGIN = 'urn:iaf:design-proposal'
OPTIONS_ORIGIN = 'urn:iaf:design-options'
JUSTIFICATIONS_ORIGIN = 'urn:iaf:design-justifications'
SOURCE_ORIGIN = 'urn:iaf:source-evidence'
BEHAVIOR_ORIGIN = 'urn:iaf:integration-behavior'


def design_inputs(store, dossier_ref):
    dossier = store.get(dossier_ref)['content']
    indexed = {}
    markers = {BRIEF_ORIGIN, PROFILE_ORIGIN, PROPOSAL_ORIGIN, OPTIONS_ORIGIN,
               JUSTIFICATIONS_ORIGIN, SOURCE_ORIGIN, BEHAVIOR_ORIGIN}
    for ref in dossier['sources']:
        source = store.get(ref)['content']
        if source['origin'].startswith('urn:iaf:design-') and source['origin'] not in markers:
            fail('DESIGN_LINEAGE', 'Unsupported reserved design source origin')
        if source['origin'] in markers:
            if source['origin'] in indexed:
                fail('DESIGN_LINEAGE', 'Ambiguous design snapshot: ' + source['origin'])
            indexed[source['origin']] = (ref, loads(source['text']))
    if not indexed:
        for role in ('requirement', 'flow', 'context'):
            for ref in store.closure([dossier[role]]):
                if ref['kind'] == 'SourceSnapshot' and ref['content']['origin'] in markers:
                    fail('DESIGN_LINEAGE', 'Canonical inputs retain design lineage absent from dossier sources')
        return None
    if BRIEF_ORIGIN not in indexed or PROFILE_ORIGIN not in indexed:
        fail('DESIGN_LINEAGE', 'Design dossiers require a brief and a target profile')
    from .design_contracts import check_brief, check_profile
    brief = check_brief(indexed[BRIEF_ORIGIN][1])
    profile = check_profile(indexed[PROFILE_ORIGIN][1])
    context = store.get(dossier['context'])['content']
    requirement = store.get(dossier['requirement'])['content']
    flow = store.get(dossier['flow'])['content']
    if context['platform'] != profile['target'] or context['organization'] != profile.get('organization', 'UNSPECIFIED'):
        fail('DESIGN_CONTEXT', 'Canonical context differs from the pinned design profile')
    if requirement != {'name': brief['name'], 'description': brief['objective']} or flow != {'name': brief['name'], 'pattern': 'orchestration'}:
        fail('DESIGN_CONTEXT', 'Canonical projections differ from the pinned design brief')
    return indexed


def proposal_from_inputs(indexed, engine=None):
    from .design import propose
    value = lambda origin: indexed[origin][1] if origin in indexed else None
    return propose(value(BRIEF_ORIGIN), value(PROFILE_ORIGIN), value(SOURCE_ORIGIN),
                   value(OPTIONS_ORIGIN), value(JUSTIFICATIONS_ORIGIN), value(BEHAVIOR_ORIGIN), engine=engine)


def findings_for_design(store, dossier_ref, engine=None):
    """``engine`` is the executor pin under which the archived proposal is recomputed (ADR-032)."""
    indexed = design_inputs(store, dossier_ref)
    if indexed is None:
        return []
    proposal = proposal_from_inputs(indexed, engine)
    evidence = [ref for ref, _ in indexed.values()]
    if PROPOSAL_ORIGIN in indexed and indexed[PROPOSAL_ORIGIN][1] != proposal:
        fail('DESIGN_REPLAY', 'Archived design differs from recomputed design')
    findings = []
    def add(key, status, method, message):
        findings.append({'rule_id': 'iaf-design-' + digest(key)[:24],
            'rule_version': '0.5.0' if key.startswith('behavior-') else '0.6.0' if key.startswith('pattern-') else '0.3.0',
            'status': status, 'method': method, 'severity': 'error', 'mandatory': True,
            'waivable': False, 'message': key + ': ' + message, 'evidence': evidence})
    for check in proposal['checks']:
        method = 'deterministic' if check['id'].startswith('coverage-') or check['status'] == 'FAIL' else 'human'
        add(check['id'], check['status'], method, check['meaning'])
    profile = indexed[PROFILE_ORIGIN][1]
    if profile['organization_rules'] and profile.get('organization', 'UNSPECIFIED') == 'UNSPECIFIED':
        add('organization-context', 'NOT_EVALUATED', 'deterministic',
            'Organization policies require an explicit organization in a design-profile/0.2 input.')
    brief = indexed[BRIEF_ORIGIN][1]
    justifications = indexed.get(JUSTIFICATIONS_ORIGIN)
    by_requirement = {}
    if justifications:
        check_justifications(justifications[1], brief)
        by_requirement = {j['requirement_id']: j for j in justifications[1]['items']}
    for requirement in brief['requirements']:
        rid = requirement['id']
        found = rid in by_requirement
        add('mechanism-' + rid, 'PASS' if found else 'NOT_EVALUATED', 'deterministic',
            'A structured mechanism, owner and verification plan are required; a coverage link is insufficient.')
        if found:
            j = by_requirement[rid]
            add('satisfaction-' + rid, 'NOT_EVALUATED', 'human',
                'Review acceptance criterion: ' + requirement['acceptance'] + ' Mechanism: ' + j['mechanism']
                + ' Owner: ' + j['owner'] + ' Verification: ' + j['verification_plan'])
    options = indexed.get(OPTIONS_ORIGIN)
    if not options:
        add('options-record', 'NOT_EVALUATED', 'deterministic',
            'Document alternatives, common criteria, proposed choice, consequences and revision triggers.')
    else:
        content = check_options(options[1], brief)
        candidate = content['proposed_option']
        add('option-selected', 'PASS' if candidate else 'FAIL', 'deterministic',
            'An explicit candidate must be proposed before design approval.')
        if candidate:
            add('option-review', 'NOT_EVALUATED', 'human',
                'Review proposed option ' + candidate + ' for: ' + content['question']
                + ' Consequences: ' + '; '.join(content['consequences'])
                + ' Revisit when: ' + '; '.join(content['revisit_when']))
        # ADR-035: pattern checks of a dossier that uses the Studio pattern catalogue (none otherwise).
        from .studio_patterns import review_findings
        for key, status, method, message in review_findings(brief, content, by_requirement):
            add(key, status, method, message)
    for question in proposal['unknowns']:
        add('question-' + question['id'], 'NOT_EVALUATED', 'human',
            question['question'] + ' Owner: ' + question['owner'])
    if proposal['behavior'] is not None:
        from .behavior import findings as behavior_findings
        for row in behavior_findings(proposal['behavior']):
            add('behavior-' + row['id'], row['status'], row['method'], row['message'])
    return findings


def baseline_rules():
    return {'schema': 'rule-bundle/1.0', 'id': 'design-review-policy', 'version': '0.3.0',
        'owner': 'framework-core', 'rules': [{'id': 'design-review-objective', 'version': '0.3.0',
        'description': 'Confirm objective, scope and acceptance criteria for this exact dossier.',
        'owner': 'framework-core', 'scope': 'generic', 'method': 'human', 'severity': 'error',
        'mandatory': True, 'waivable': False, 'applies': [],
        'predicate': {'op': 'nonempty', 'path': 'requirement.content.description'}}]}
