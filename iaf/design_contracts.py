"""Experimental design support contracts; canonical artifact schemas stay at 1.0."""
from .model import ID, SHA, STR, REF, arr, obj, validate, fail, digest
from .review_forms import FORM
from .behavior import BEHAVIOR, ANSWERS as BEHAVIOR_ANSWERS, TRACE

KINDS = ['receive', 'transform', 'invoke', 'emit']
BRIEF = obj({
    'schema': {'const': 'design-brief/0.1'}, 'id': ID, 'name': STR, 'objective': STR,
    'requirements': arr(obj({'id': ID, 'statement': STR, 'acceptance': STR}), 1),
    'participants': arr(obj({'id': ID, 'role': STR}), 2),
    'contracts': arr(obj({'id': ID, 'version': STR, 'sha256': SHA, 'format': STR}), 1),
    'steps': arr(obj({'id': ID, 'kind': {'enum': KINDS}, 'source': ID, 'target': ID,
                     'contract_ids': arr(ID, 1), 'requirement_ids': arr(ID, 1)}), 1),
    'dependencies': arr(obj({'before': ID, 'after': ID})),
    'constraints': arr(obj({'id': ID, 'statement': STR, 'requirement_ids': arr(ID, 1),
                           'capability': ID})),
    'unknowns': arr(obj({'id': ID, 'question': STR, 'owner': STR})),
})
PROFILE_01 = obj({
    'schema': {'const': 'design-profile/0.1'}, 'id': ID, 'version': STR, 'target': STR,
    'assurance': {'const': 'unverified-declaration'},
    'capabilities': arr(obj({'id': ID, 'status': {'enum': ['supported', 'unsupported', 'unknown']},
                            'evidence': STR})),
    'bindings': arr(obj({'kind': {'enum': KINDS}, 'candidate': STR})),
    'organization_rules': arr(obj({'id': ID, 'statement': STR, 'owner': STR})),
})
PROFILE_02 = obj({**PROFILE_01['properties'], 'schema': {'const': 'design-profile/0.2'},
                  'organization': ID})
PROFILE = {'anyOf': [PROFILE_01, PROFILE_02]}
SOURCE = obj({
    'schema': {'const': 'source-evidence/0.1'}, 'origin': STR, 'adapter': STR,
    'input_sha256': SHA, 'original': obj({}, [], additional=True),
    'observations': arr(obj({'id': ID, 'pointer': STR, 'statement': STR,
                              'details': obj({}, [], additional=True)})),
    'qualification': {'const': 'HUMAN_RECONCILIATION_REQUIRED'},
    'equivalence': {'const': 'NOT_RUN'},
})
OPTIONS = obj({
    'schema': {'const': 'design-options/0.1'}, 'brief_sha256': SHA, 'question': STR,
    'criteria': arr(obj({'id': ID, 'description': STR}), 1),
    'alternatives': arr(obj({'id': ID, 'title': STR, 'description': STR,
        'benefits': arr(STR, 1), 'drawbacks': arr(STR, 1), 'assumptions': arr(STR),
        'assessments': arr(obj({'criterion_id': ID,
            'assessment': {'enum': ['favorable', 'unfavorable', 'uncertain']}, 'rationale': STR}), 1)}), 2),
    'proposed_option': {'anyOf': [ID, {'type': 'null'}]},
    'consequences': arr(STR, 1), 'revisit_when': arr(STR, 1),
})
JUSTIFICATIONS = obj({
    'schema': {'const': 'design-justifications/0.1'}, 'brief_sha256': SHA,
    'items': arr(obj({'requirement_id': ID, 'step_ids': arr(ID, 1), 'owner': STR,
                     'mechanism': STR, 'assumptions': arr(STR), 'verification_plan': STR})),
})
PROPOSAL = obj({
    'schema': {'const': 'design-proposal/0.3'}, 'status': {'const': 'PROPOSED_REQUIRES_REVIEW'},
    'intent': BRIEF, 'intent_sha256': SHA,
    'target': obj({'id': ID, 'name': STR, 'version': STR, 'profile_sha256': SHA,
                   'assurance': {'const': 'unverified-declaration'}}),
    'steps': arr(obj({**BRIEF['properties']['steps']['items']['properties'],
                     'candidate': {'anyOf': [STR, {'type': 'null'}]},
                     'binding_status': {'enum': ['UNQUALIFIED', 'MISSING']}}), 1),
    'dependencies': BRIEF['properties']['dependencies'],
    'organization_rules': PROFILE_01['properties']['organization_rules'],
    'source_observations': {'anyOf': [SOURCE, {'type': 'null'}]},
    'options': {'anyOf': [OPTIONS, {'type': 'null'}]},
    'justifications': {'anyOf': [JUSTIFICATIONS, {'type': 'null'}]},
    'behavior': {'anyOf': [BEHAVIOR, {'type': 'null'}]},
    'checks': arr(obj({'id': STR, 'scope': STR, 'status': {'enum': ['PASS', 'FAIL', 'NOT_EVALUATED']},
                       'evidence': arr(STR), 'meaning': STR})),
    'unknowns': BRIEF['properties']['unknowns'], 'mode': {'enum': ['Blocked', 'Partial']},
    'decision_basis_sha256': SHA, 'human_approval': {'const': 'NOT_RECORDED'},
    'runtime_validation': {'const': 'NOT_RUN'}, 'deployment_authorized': {'const': False},
    'llm': {'const': 'DISABLED'},
})
DOCUMENT = obj({'schema': {'const': 'design-document/0.3'}, 'dossier': REF,
                'proposal_snapshot': REF, 'run': REF, 'proposal': PROPOSAL})
DESIGN_SCHEMAS = {'design-brief': BRIEF, 'design-profile': PROFILE, 'source-evidence': SOURCE,
                  'design-options': OPTIONS, 'design-justifications': JUSTIFICATIONS,
                  'design-proposal': PROPOSAL, 'design-document': DOCUMENT, 'review-resolutions': FORM,
                  'integration-behavior': BEHAVIOR, 'behavior-answers': BEHAVIOR_ANSWERS, 'behavior-trace': TRACE}


def check_options(options, brief):
    validate(options, OPTIONS)
    if options['brief_sha256'] != digest(brief):
        fail('DESIGN_BASIS', 'Options belong to a different requirement brief')
    criteria = indexed(options['criteria'], 'criteria')
    alternatives = indexed(options['alternatives'], 'alternatives')
    if options['proposed_option'] is not None and options['proposed_option'] not in alternatives:
        fail('DESIGN_REFERENCE', 'Selected option is absent from alternatives')
    for option in options['alternatives']:
        ids = [a['criterion_id'] for a in option['assessments']]
        if len(set(ids)) != len(ids) or set(ids) != set(criteria):
            fail('DESIGN_COMPARISON', 'Every alternative must assess exactly the same criteria')
    return options


def check_justifications(justifications, brief):
    validate(justifications, JUSTIFICATIONS)
    if justifications['brief_sha256'] != digest(brief):
        fail('DESIGN_BASIS', 'Justifications belong to a different requirement brief')
    requirements = {r['id'] for r in brief['requirements']}
    steps = {s['id']: s for s in brief['steps']}
    seen = set()
    for item in justifications['items']:
        rid = item['requirement_id']
        if rid not in requirements or rid in seen:
            fail('DESIGN_REFERENCE', 'Unknown or duplicate justified requirement')
        seen.add(rid)
        if len(set(item['step_ids'])) != len(item['step_ids']):
            fail('DESIGN_DUPLICATE', 'Duplicate justified step')
        if any(sid not in steps or rid not in steps[sid]['requirement_ids'] for sid in item['step_ids']):
            fail('DESIGN_REFERENCE', 'Justification must refer to declared requirement coverage')
    return justifications


def check_source(source):
    validate(source, SOURCE)
    indexed(source['observations'], 'observations')
    if digest(source['original']) != source['input_sha256']:
        fail('SOURCE_INTEGRITY', 'Source input fingerprint does not match archived original')
    return source


def indexed(rows, name):
    result = {row['id']: row for row in rows}
    if len(result) != len(rows):
        fail('DESIGN_DUPLICATE', 'Duplicate identifier in ' + name)
    return result


def check_brief(brief):
    validate(brief, BRIEF)
    groups = {key: indexed(brief[key], key) for key in
              ('requirements', 'participants', 'contracts', 'steps', 'constraints', 'unknowns')}
    for step in brief['steps']:
        if step['source'] not in groups['participants'] or step['target'] not in groups['participants']:
            fail('DESIGN_REFERENCE', 'Unknown participant in ' + step['id'])
        if set(step['contract_ids']) - groups['contracts'].keys():
            fail('DESIGN_REFERENCE', 'Unknown contract in ' + step['id'])
        if len(set(step['contract_ids'])) != len(step['contract_ids']):
            fail('DESIGN_DUPLICATE', 'Duplicate contract reference')
    for row in brief['steps'] + brief['constraints']:
        if set(row['requirement_ids']) - groups['requirements'].keys():
            fail('DESIGN_REFERENCE', 'Unknown requirement in ' + row['id'])
        if len(set(row['requirement_ids'])) != len(row['requirement_ids']):
            fail('DESIGN_DUPLICATE', 'Duplicate requirement reference')
    edges = set()
    children = {key: [] for key in groups['steps']}
    indegree = {key: 0 for key in children}
    for edge in brief['dependencies']:
        a, b = edge['before'], edge['after']
        if a not in children or b not in children:
            fail('DESIGN_REFERENCE', 'Unknown step in dependency')
        if (a, b) in edges:
            fail('DESIGN_DUPLICATE', 'Duplicate dependency')
        edges.add((a, b)); children[a].append(b); indegree[b] += 1
    queue = [key for key, n in indegree.items() if n == 0]
    visited = 0
    while queue:
        key = queue.pop(); visited += 1
        for child in children[key]:
            indegree[child] -= 1
            if indegree[child] == 0:
                queue.append(child)
    if visited != len(children):
        fail('DESIGN_CYCLE', 'This design contract supports acyclic dependencies only')
    return brief


def check_profile(profile):
    validate(profile, PROFILE)
    indexed(profile['capabilities'], 'capabilities')
    indexed(profile['organization_rules'], 'organization_rules')
    if len({b['kind'] for b in profile['bindings']}) != len(profile['bindings']):
        fail('DESIGN_DUPLICATE', 'Duplicate binding kind')
    return profile
