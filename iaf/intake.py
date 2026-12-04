"""Small deterministic guided entry. Pattern candidates are proposals, never approvals."""
from pathlib import Path
from .model import (STR, ID, SHA, BOOL, obj, validate, digest, fail, canonical, FrameworkError)
from .store import atomic_json
from .i18n import tr

INTAKE = obj({'schema': {'const': 'intake/0.1'}, 'id': ID, 'objective': STR})
NULLSTR = {'anyOf': [STR, {'type': 'null'}]}
NULLBOOL = {'anyOf': [BOOL, {'type': 'null'}]}
NULLINT = {'anyOf': [{'type': 'integer', 'minimum': 1}, {'type': 'null'}]}
CONTRACT = obj({'id': ID, 'version': STR, 'format': STR,
                'document': obj({}, [], additional=True)})
VALUES = obj({
    'source': NULLSTR, 'target': NULLSTR, 'business_object': NULLSTR,
    'acceptance': NULLSTR, 'response_required': NULLBOOL,
    'deadline_ms': NULLINT, 'peak_per_minute': NULLINT,
    'contract': {'anyOf': [CONTRACT, {'type': 'null'}]},
    'transformation_required': NULLBOOL,
    'idempotency_owner': NULLSTR, 'idempotency_mechanism': NULLSTR,
    'idempotency_verification': NULLSTR,
    'preferred_pattern': {'enum': ['request-response', 'durable-async', None]},
})
# ADR-035: optional answers and declarations of the Studio pattern catalogue. They are not
# required, so every earlier answer file stays valid; absent means unknown, and a need that uses
# none of them keeps exactly the earlier result (iaf.studio_patterns.is_extended).
VALUES['properties']['preferred_pattern'] = {'enum': ['request-response', 'durable-async', 'pubsub-fanout',
                                                      'file-transfer', 'saga-compensation', 'api-led-layers', None]}
VALUES['properties'].update({key: NULLBOOL for key in ('fan_out', 'batch_files', 'multi_step',
                                                       'compensation_possible', 'system_composition')})
VALUES['properties']['pattern_facts'] = {'anyOf': [obj({}, [], additional=True), {'type': 'null'}]}
ANSWERS = obj({'schema': {'const': 'guided-answers/0.1'}, 'intake_sha256': SHA, 'values': VALUES})
QUESTIONS = {
    'source': 'Which system emits the data?',
    'target': 'Which system must receive it?',
    'business_object': 'Which business object and which operation are concerned?',
    'acceptance': 'Which observable result confirms business success?',
    'response_required': 'Must the requester wait for the business result in the same interaction? (true/false)',
    'deadline_ms': 'What maximum end-to-end delay is required, in milliseconds?',
    'peak_per_minute': 'What peak of messages per minute must be supported?',
    'contract': 'Provide the actual contract: id, version, format and a JSON document containing its specification.',
    'transformation_required': 'Is a data transformation needed? (true/false)',
    'idempotency_owner': 'Who owns the protection against business duplicates?',
    'idempotency_mechanism': 'Which proposed mechanism protects against replay and a lost response?',
    'idempotency_verification': 'Which scenario must verify this mechanism and the content conflict?',
    'preferred_pattern': 'Which option should be proposed to the review: request-response or durable-async?',
}


def new_answers(intake):
    return {'schema': 'guided-answers/0.1', 'intake_sha256': digest(intake),
            'values': {k: None for k in QUESTIONS}}


def make_intake(objective):
    value = {'schema': 'intake/0.1', 'id': 'need-' + digest(objective)[:16], 'objective': objective}
    validate(value, INTAKE)
    return value


def collect(intake, answers=None, input_fn=None, write_fn=None):
    """Optional terminal questionnaire; no hashes or topology JSON to edit by hand."""
    from copy import deepcopy
    from .model import read_json
    import sys
    def terminal_input(prompt):
        print(prompt, end='', file=sys.stderr, flush=True)
        return input()
    input_fn = input_fn or terminal_input
    write_fn = write_fn or (lambda message: print(message, file=sys.stderr))
    validate(intake, INTAKE)
    result = deepcopy(answers) if answers is not None else new_answers(intake)
    validate(result, ANSWERS)
    if result['intake_sha256'] != digest(intake):
        fail('INTAKE_BASIS', 'Answers belong to another objective')
    write_fn(tr('Enter or ?: leave unknown. Answers do not constitute an approval.'))
    for key, question in QUESTIONS.items():
        if result['values'][key] is not None:
            continue
        while True:
            raw = input_fn(tr(question) + (tr(' JSON file path: ') if key == 'contract' else ' ')).strip()
            if raw in ('', '?'):
                break
            try:
                if key in ('response_required', 'transformation_required'):
                    choices = {'oui': True, 'yes': True, 'true': True, 'non': False, 'no': False, 'false': False}
                    if raw.lower() not in choices:
                        raise ValueError(tr('Answer yes/no or leave unknown.'))
                    value = choices[raw.lower()]
                elif key in ('deadline_ms', 'peak_per_minute'):
                    value = int(raw)
                    if value < 1:
                        raise ValueError(tr('Enter a strictly positive integer.'))
                elif key == 'preferred_pattern':
                    choices = {'1': 'request-response', '2': 'durable-async',
                               'request-response': 'request-response', 'durable-async': 'durable-async'}
                    if raw not in choices:
                        raise ValueError(tr('Choose 1/request-response or 2/durable-async.'))
                    value = choices[raw]
                    if value == 'durable-async' and result['values']['response_required'] is True:
                        raise ValueError(tr('The requested immediate business result is incompatible with this purely asynchronous option.'))
                elif key == 'contract':
                    document = read_json(raw)
                    value = {'id': input_fn(tr('Contract identifier: ')).strip(),
                             'version': input_fn(tr('Declared contract version: ')).strip(),
                             'format': input_fn(tr('Declared format (e.g. JSON Schema): ')).strip(), 'document': document}
                    validate(value, CONTRACT)
                    if not document:
                        raise ValueError(tr('The contract must contain its specification.'))
                else:
                    value = raw
                result['values'][key] = value
                break
            except (ValueError, FrameworkError) as exc:
                write_fn(str(exc))
    return result


def safe(text):
    return str(text).replace('\n', ' ').replace('\r', ' ').replace('|', '\\|').replace('`', "'")


def options(brief, values):
    """The candidate options: the two delivery patterns, or the six of the catalogue (ADR-035)."""
    from .studio_patterns import is_extended, options as catalogue_options
    if is_extended(values):
        return catalogue_options(brief, values, _delivery_options)
    return _delivery_options(brief, values)


def _delivery_options(brief, values):
    required = values['response_required']
    criteria = [{'id': 'response', 'description': 'Business result in the same interaction'},
                {'id': 'resilience', 'description': 'Recovery after unavailability or a lost response'},
                {'id': 'capacity', 'description': 'End-to-end delay and peak load'}]
    alternatives = []
    for key, title in [('request-response', 'Request-response exchange'), ('durable-async', 'Durable asynchronous delivery')]:
        direct = key == 'request-response'
        alternatives.append({'id': key, 'title': title,
            'description': ('Receive, validate and call the recipient within one interaction.' if direct else
                            'Receive, place in a durable channel, then process and notify the result.'),
            'benefits': ['Immediate result possible' if direct else 'Availability decoupling possible'],
            'drawbacks': ['Coupling to the delays and availability of the recipient' if direct else
                          'Deferred business result; storage, correlation and operations required'],
            'assumptions': ['Capabilities of the systems and the target to be qualified; no runtime guarantee attested'],
            'assessments': [
                {'criterion_id': 'response',
                 'assessment': ('favorable' if direct else 'unfavorable') if required is True else 'uncertain',
                 'rationale': ('The business result is required in the same interaction.' if required is True else
                               'Confirm how the result is returned and whether this is acceptable to the business.')},
                {'criterion_id': 'resilience', 'assessment': 'uncertain',
                 'rationale': 'Depends on acknowledgements, persistence, retries and the duplicate-protection mechanism.'},
                {'criterion_id': 'capacity', 'assessment': 'uncertain',
                 'rationale': 'Requirements collected; sizing and measurements still needed.'}]})
    return {'schema': 'design-options/0.1', 'brief_sha256': digest(brief),
        'question': 'How should the data be routed and the business result returned?',
        'criteria': criteria, 'alternatives': alternatives,
        'proposed_option': values['preferred_pattern'],
        'consequences': ['The choice remains a proposal subject to review of assumptions and guarantees.'],
        'revisit_when': ['Change of delay, volume, availability, contract or recipient guarantee.']}


def _requirements(intake, values):
    requirements = [{'id': 'delivery', 'statement': intake['objective'], 'acceptance': values['acceptance']},
                    {'id': 'idempotency', 'statement': 'Qualify the handling of duplicates and lost responses.',
                     'acceptance': 'The expected business behaviour is made explicit with an owner and a verification scenario; no universal duplicate-protection guarantee is assumed.'}]
    for key, unit in [('deadline_ms', 'milliseconds end to end'), ('peak_per_minute', 'messages per minute at peak')]:
        if values[key] is not None:
            requirements.append({'id': key.replace('_', '-'), 'statement': 'Requirement: ' + str(values[key]) + ' ' + unit,
                'acceptance': ('Do not exceed ' if key == 'deadline_ms' else 'Support at least ')
                + str(values[key]) + ' ' + unit + ' according to a documented representative protocol.'})
    return requirements


def design_inputs(intake, values):
    from .studio_patterns import NEW, check_values, design_inputs as catalogue_inputs
    check_values(values)
    if values['preferred_pattern'] in NEW:
        return catalogue_inputs(intake, values, _requirements)
    requirements = _requirements(intake, values)
    contract = values['contract']
    requirements_ids = [r['id'] for r in requirements]
    steps = [{'id': 'receive', 'kind': 'receive', 'source': 'source', 'target': 'integration',
              'contract_ids': [contract['id']], 'requirement_ids': requirements_ids}]
    participants = [{'id': 'source', 'role': values['source']},
                    {'id': 'integration', 'role': 'Proposed mediation component'},
                    {'id': 'target', 'role': values['target']}]
    if values['preferred_pattern'] == 'durable-async':
        participants.append({'id': 'channel', 'role': 'Proposed durable channel; technology and operations to be qualified'})
        steps.extend([
            {'id': 'enqueue', 'kind': 'emit', 'source': 'integration', 'target': 'channel',
             'contract_ids': [contract['id']], 'requirement_ids': requirements_ids},
            {'id': 'consume', 'kind': 'receive', 'source': 'channel', 'target': 'integration',
             'contract_ids': [contract['id']], 'requirement_ids': requirements_ids}])
    if values['transformation_required'] is True:
        steps.append({'id': 'transform', 'kind': 'transform', 'source': 'integration', 'target': 'integration',
                      'contract_ids': [contract['id']], 'requirement_ids': requirements_ids})
    steps.append({'id': 'deliver', 'kind': 'invoke', 'source': 'integration', 'target': 'target',
                  'contract_ids': [contract['id']], 'requirement_ids': requirements_ids})
    unknowns = [{'id': 'qualify-execution', 'owner': 'architect',
        'question': 'Qualify data validation, errors, timeouts, retries, security and evidence on the target.'}]
    for key, question in QUESTIONS.items():
        if values[key] is None:
            unknowns.append({'id': 'answer-' + key.replace('_', '-'), 'question': question, 'owner': 'architect'})
    if values['transformation_required'] is True:
        unknowns.append({'id': 'mapping-contract', 'owner': 'data-owner',
            'question': 'Define the mapping and the output contract; the contract provided does not prove their validity.'})
    if values['preferred_pattern'] == 'durable-async':
        unknowns.append({'id': 'async-result', 'owner': 'architect',
            'question': 'Qualify persistence before acknowledgement, correlation, return of the result, retries and reconciliation.'})
    brief = {'schema': 'design-brief/0.1', 'id': intake['id'],
        'name': values['business_object'], 'objective': intake['objective'],
        'requirements': requirements, 'participants': participants,
        'contracts': [{'id': contract['id'], 'version': contract['version'],
                       'sha256': digest(contract['document']), 'format': contract['format']}],
        'steps': steps, 'dependencies': [{'before': a['id'], 'after': b['id']} for a, b in zip(steps, steps[1:])],
        'constraints': [{'id': 'idempotency', 'statement': 'Qualify the business mechanism against duplicates.',
                         'requirement_ids': ['idempotency'], 'capability': 'business-idempotency'}],
        'unknowns': unknowns}
    justifications = {'schema': 'design-justifications/0.1', 'brief_sha256': digest(brief),
        'items': [{'requirement_id': 'delivery', 'step_ids': [s['id'] for s in steps],
                   'owner': 'architect', 'mechanism': 'Proposed path ' + ' → '.join(s['id'] for s in steps)
                   + '; contracts and guarantees to be qualified.', 'assumptions': ['Systems and capabilities not verified'],
                   'verification_plan': 'Nominal, rejection, unavailability and lost-response tests, to be defined then executed.'}]}
    if all(values[k] for k in ('idempotency_owner', 'idempotency_mechanism', 'idempotency_verification')):
        justifications['items'].append({'requirement_id': 'idempotency', 'step_ids': ['deliver'],
            'owner': values['idempotency_owner'], 'mechanism': values['idempotency_mechanism'],
            'assumptions': ['Mechanism declared by the requester, not tested'],
            'verification_plan': values['idempotency_verification']})
    for requirement in requirements[2:]:
        justifications['items'].append({'requirement_id': requirement['id'],
            'step_ids': [s['id'] for s in steps], 'owner': 'architect',
            'mechanism': 'Proposal: size and instrument the complete path; no measurement result provided.',
            'assumptions': ['Target limits and resources to be qualified'],
            'verification_plan': requirement['acceptance']})
    return brief, options(brief, values), justifications


def guide(output, *, objective=None, intake=None, answers=None, profile=None,
          catalogs=(), classification='internal', behavior_answers=None):
    if (objective is None) == (intake is None):
        fail('INTAKE_INPUT', 'Provide either an objective or an existing intake')
    intake = intake or make_intake(objective)
    validate(intake, INTAKE)
    answers = answers if answers is not None else new_answers(intake)
    validate(answers, ANSWERS)
    if answers['intake_sha256'] != digest(intake):
        fail('INTAKE_BASIS', 'Answers belong to another objective')
    values = answers['values']
    from .behavior import ANSWERS as BEHAVIOR_ANSWERS, new_answers as new_behavior_answers, QUESTIONS as BEHAVIOR_QUESTIONS
    behavior_answers = behavior_answers if behavior_answers is not None else new_behavior_answers(intake)
    validate(behavior_answers, BEHAVIOR_ANSWERS)
    if behavior_answers['intake_sha256'] != digest(intake):
        fail('BEHAVIOR_BASIS', 'Behavior answers belong to another intake')
    if values['response_required'] is True and values['preferred_pattern'] == 'durable-async':
        fail('INTAKE_CONFLICT', 'A purely asynchronous path cannot provide the business result in the same interaction; clarify the requirement or choose another pattern')
    if values['contract'] is not None and not values['contract']['document']:
        fail('INTAKE_CONTRACT', 'A contract requires actual specification content, not an empty placeholder')
    if classification not in ('internal', 'restricted', 'synthetic'):
        fail('INTAKE_CLASSIFICATION', 'Unsupported classification')
    if profile is not None:
        from .design_contracts import check_profile
        check_profile(profile)
    root = Path(output).resolve()
    if root.exists():
        fail('OUTPUT_EXISTS', 'Guide output must be a new directory')
    root.mkdir(parents=True)
    atomic_json(root / 'intake.json', intake)
    atomic_json(root / 'answers.json', answers)
    atomic_json(root / 'behavior-answers.json', behavior_answers)
    from .studio_patterns import base_delivery, delivery_values
    behavior_pending = [{'id': k, 'question': q} for k, q in BEHAVIOR_QUESTIONS.items()
        if behavior_answers['values'][k] is None
        and not (k == 'durability_mechanism' and base_delivery(values) == 'request-response')
        and not (k == 'retry_delay_ms' and behavior_answers['values']['max_attempts'] == 1)]
    atomic_json(root / 'behavior-questions.json', {'questions': behavior_pending})
    pending = [{'id': k, 'question': q} for k, q in QUESTIONS.items() if values[k] is None]
    atomic_json(root / 'questions.json', {'questions': pending, 'approval': 'NOT_RECORDED'})
    lines = [tr('# Prepare the design'), '', tr('Objective: {objective}').format(objective=safe(intake['objective'])), '',
             tr('Two candidate options:'), '',
             tr('| Option | To be qualified |'), '|---|---|',
             tr('| Request-response | Immediate result, timeouts, availability, recovery and duplicates |'),
             tr('| Durable asynchronous | Persistence, deferred result, correlation, recovery and operations |'), '',
             tr('These options do not cover every possible architecture. No automatic choice.'), '',
             tr('Complete answers.json and behavior-answers.json; leave null whatever remains unknown. Fingerprints are managed by the tool.'), '']
    lines.extend(tr('- {id}: {question}').format(id=q['id'], question=tr(q['question'])) for q in pending)
    if behavior_pending:
        lines += ['', tr('## Behaviour to be qualified'), '']
        lines.extend(tr('- {id}: {question}').format(id=q['id'], question=tr(q['question'])) for q in behavior_pending)
    essentials = ('source', 'target', 'business_object', 'acceptance', 'contract', 'preferred_pattern')
    result = {'stage': 'QUESTIONS_REQUIRED', 'output': str(root), 'pending_questions': len(pending),
              'pending_behavior_questions': len(behavior_pending),
              'total_pending_questions': len(pending) + len(behavior_pending),
              'human_approval': 'NOT_RECORDED', 'runtime_validation': 'NOT_RUN'}
    if all(values[k] is not None for k in essentials):
        from .design import build
        brief, choices, mechanisms = design_inputs(intake, values)
        from .behavior import from_answers
        behavior = from_answers(brief, intake, behavior_answers, delivery_values(values))
        for name, value in [('need', brief), ('options', choices), ('justifications', mechanisms)]:
            atomic_json(root / (name + '.json'), value)
        atomic_json(root / 'behavior.json', behavior)
        # Preserve the exact objective, answers and contract content as ordinary pinned evidence.
        evidence_dir = root / 'evidence-input'
        evidence_dir.mkdir()
        evidence = {'intake': intake, 'answers': answers, 'behavior_answers': behavior_answers,
                    'assurance': 'user-declarations-not-verified'}
        (evidence_dir / 'intake.txt').write_text(canonical(evidence).decode(), encoding='utf-8', newline='\n')
        evidence_catalog = {'schema': 'catalog/1.0', 'owner': 'project-input',
            'sources': [{'id': 'guided-' + digest(intake)[:24], 'version': '0.1',
                         'path': 'intake.txt', 'origin': 'urn:iaf:guided-input', 'classification': classification}],
            'rulesets': []}
        atomic_json(evidence_dir / 'catalog.json', evidence_catalog)
        profile = profile or {'schema': 'design-profile/0.1', 'id': 'unbound-target', 'version': '0.1',
            'target': 'UNBOUND', 'assurance': 'unverified-declaration', 'capabilities': [],
            'bindings': [], 'organization_rules': []}
        built = build(brief, profile, root / 'project', classification=classification,
            options=choices, justifications=mechanisms,
            catalogs=[str(evidence_dir / 'catalog.json'), *catalogs], behavior=behavior)
        result.update({'stage': 'DESIGN_PROPOSED', 'design': built})
        lines += ['', tr('Proposed design: project/DESIGN.md. Outcome: {mode}.').format(mode=built['mode']),
                  tr('Quantified requirements are retained; no measurement or approval is created.')]
    else:
        lines += ['', tr('The detailed design awaits the systems, the business object, the success criterion, a contract and the explicit choice of an option.')]
    (root / 'GUIDE.md').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    atomic_json(root / 'summary.json', result)
    code = 3 if result.get('design', {}).get('mode') == 'Blocked' else 2
    return result, code
