"""Platform-neutral behavior declarations and bounded illustrative traces, not a runtime."""
from copy import deepcopy
from .model import STR, ID, SHA, obj, arr, validate, digest, fail
from .i18n import tr

NULLSTR = {'anyOf': [STR, {'type': 'null'}]}
NULLPOS = {'anyOf': [{'type': 'integer', 'minimum': 1}, {'type': 'null'}]}
NULLDELAY = {'anyOf': [{'type': 'integer', 'minimum': 0}, {'type': 'null'}]}
VALUES = obj({
    'timeout_ms': NULLPOS, 'max_attempts': NULLPOS, 'retry_delay_ms': NULLDELAY,
    'correlation_key': NULLSTR, 'correlation_owner': NULLSTR,
    'reconciliation_owner': NULLSTR, 'reconciliation_strategy': NULLSTR,
    'success_definition': NULLSTR,
    'receipt_boundary': {'enum': ['after_durable_persist', 'after_business_success', None]},
    'durability_mechanism': NULLSTR,
})
ANSWERS = obj({'schema': {'const': 'behavior-answers/0.1'}, 'intake_sha256': SHA, 'values': VALUES})
BEHAVIOR = obj({'schema': {'const': 'integration-behavior/0.1'}, 'brief_sha256': SHA,
    'delivery_step': ID, 'pattern': {'enum': ['request-response', 'durable-async']},
    'end_to_end_deadline_ms': NULLPOS, 'declarations': VALUES,
    'assurance': {'const': 'design-declarations-not-runtime-proof'}})
QUESTIONS = {
    'timeout_ms': 'Declared maximum delay for one delivery attempt, in milliseconds?',
    'max_attempts': 'Maximum total number of attempts, first delivery included?',
    'retry_delay_ms': 'Declared fixed delay between attempts, in milliseconds?',
    'correlation_key': 'Which identity links request, processing and business result?',
    'correlation_owner': 'Who guarantees the propagation of this identity?',
    'reconciliation_owner': 'Who handles a lost response after a potential write?',
    'reconciliation_strategy': 'How are success, confirmed absence of effect, conflict and unknown result distinguished?',
    'success_definition': 'Which observable signal means business success, beyond a technical receipt?',
    'receipt_boundary': 'When is the acceptance receipt sent to the producer: after_durable_persist or after_business_success? This receipt is not a consumer offset commit.',
    'durability_mechanism': 'For the asynchronous option, which mechanism is proposed to persist before acknowledgement?',
}
EVENTS = ['valid', 'invalid', 'persisted', 'persistence_failed', 'business_success',
          'permanent_rejection', 'temporary_failure_no_effect', 'response_lost',
          'temporary_failure_unknown_effect', 'matching_record', 'confirmed_no_effect',
          'conflicting_record', 'inconclusive']
TRACE = obj({'schema': {'const': 'behavior-trace/0.1'}, 'behavior_sha256': SHA,
             'events': arr({'enum': EVENTS})})


def new_answers(intake):
    return {'schema': 'behavior-answers/0.1', 'intake_sha256': digest(intake),
            'values': {key: None for key in QUESTIONS}}


def from_answers(brief, intake, answers, values):
    answers = answers if answers is not None else new_answers(intake)
    validate(answers, ANSWERS)
    if answers['intake_sha256'] != digest(intake):
        fail('BEHAVIOR_BASIS', 'Behavior answers belong to another intake')
    result = {'schema': 'integration-behavior/0.1', 'brief_sha256': digest(brief),
        'delivery_step': 'deliver', 'pattern': values['preferred_pattern'],
        'end_to_end_deadline_ms': values['deadline_ms'], 'declarations': deepcopy(answers['values']),
        'assurance': 'design-declarations-not-runtime-proof'}
    check(result, brief)
    return result


def check(behavior, brief=None):
    validate(behavior, BEHAVIOR)
    if brief is not None:
        if behavior['brief_sha256'] != digest(brief):
            fail('BEHAVIOR_BASIS', 'Behavior belongs to another exact brief')
        step = next((s for s in brief['steps'] if s['id'] == behavior['delivery_step']), None)
        if step is None or step['kind'] != 'invoke':
            fail('BEHAVIOR_REFERENCE', 'Delivery behavior must reference an invocation step')
        has_channel = any(s['kind'] == 'emit' for s in brief['steps'])
        if behavior['pattern'] == 'durable-async' and not has_channel:
            fail('BEHAVIOR_REFERENCE', 'Durable asynchronous behavior requires a declared emission step')
    return behavior


def findings(behavior):
    check(behavior)
    values = behavior['declarations']
    rows = []
    def add(identifier, status, method, message):
        rows.append({'id': identifier, 'status': status, 'method': method, 'message': message})
    required = ['timeout_ms', 'max_attempts', 'correlation_key', 'correlation_owner',
                'reconciliation_owner', 'reconciliation_strategy', 'success_definition', 'receipt_boundary']
    if values['max_attempts'] is None or values['max_attempts'] > 1:
        required.append('retry_delay_ms')
    if behavior['pattern'] == 'durable-async':
        required.append('durability_mechanism')
    for key in required:
        add('declared-' + key, 'PASS' if values[key] is not None else 'NOT_EVALUATED',
            'deterministic', QUESTIONS[key] + ' A declaration does not prove that it is applied.')
    boundary = values['receipt_boundary']
    expected = 'after_durable_persist' if behavior['pattern'] == 'durable-async' else 'after_business_success'
    add('receipt-boundary', 'NOT_EVALUATED' if boundary is None else 'PASS' if boundary == expected else 'FAIL',
        'deterministic', 'This bounded pattern expects ' + expected + '; another protocol requires another model.')
    timeout, count, delay = values['timeout_ms'], values['max_attempts'], values['retry_delay_ms']
    deadline = behavior['end_to_end_deadline_ms']
    if deadline is not None and timeout is not None and count is not None and (count == 1 or delay is not None):
        budget = count * timeout + (count - 1) * (delay or 0)
        add('retry-budget', 'FAIL' if budget > deadline else 'PASS', 'deterministic',
            'Declared attempt budget: ' + str(budget) + ' ms for a requirement of '
            + str(deadline) + ' ms. Validation, mapping, queue wait and reconciliation are not measured.')
    else:
        add('retry-budget', 'NOT_EVALUATED', 'human', 'Qualify the end-to-end delay and the attempt budget.')
    add('semantics-review', 'NOT_EVALUATED', 'human',
        'Review the guarantees of persistence, business success, correlation and reconciliation. '
        'A lost response or an unknown effect leads to reconciliation, not to a blind resend. '
        'Durations are design declarations; no runtime measurement provided.')
    return rows


def graph(behavior):
    """Fixed, explicit branches of two supported patterns, with bounded retry guards."""
    check(behavior)
    async_mode = behavior['pattern'] == 'durable-async'
    edges = [
        ('VALIDATE', 'valid', 'PERSIST' if async_mode else 'DELIVER'),
        ('VALIDATE', 'invalid', 'REJECTED'),
        ('DELIVER', 'business_success', 'COMPLETED'),
        ('DELIVER', 'permanent_rejection', 'REJECTED'),
        ('DELIVER', 'response_lost or unknown effect', 'RECONCILE'),
        ('DELIVER', 'temporary failure with no effect', 'RETRY_WAIT'),
        ('RECONCILE', 'matching record', 'COMPLETED'),
        ('RECONCILE', 'conflict or inconclusive result', 'HOLD'),
        ('RECONCILE', 'authoritatively confirmed no effect', 'RETRY_WAIT'),
        ('RETRY_WAIT', 'budget available', 'DELIVER'),
        ('RETRY_WAIT', 'budget exhausted or unspecified', 'HOLD'),
    ]
    if async_mode:
        edges += [('PERSIST', 'persisted', 'DELIVER'), ('PERSIST', 'persistence_failed', 'HOLD')]
    return {'nodes': sorted({a for a, _, _ in edges} | {b for _, _, b in edges}),
            'edges': [{'from': a, 'on': event, 'to': b} for a, event, b in edges],
            'retry_limit': behavior['declarations']['max_attempts'],
            'assurance': 'candidate-state-graph-not-executable-platform-artifact'}


def simulate(behavior, trace):
    check(behavior)
    validate(trace, TRACE)
    if trace['behavior_sha256'] != digest(behavior):
        fail('BEHAVIOR_TRACE_BASIS', 'Trace belongs to another behavior version')
    if len(trace['events']) > 1000:
        fail('BEHAVIOR_TRACE_LIMIT', 'Illustrative traces are limited to 1000 events')
    unresolved = [r for r in findings(behavior) if r['method'] == 'deterministic' and r['status'] != 'PASS']
    if unresolved:
        fail('BEHAVIOR_INCOMPLETE', 'Complete consistent behavior declarations before tracing')
    state, attempts, receipt, wait_ms = 'VALIDATE', 0, False, 0
    steps = []
    values = behavior['declarations']
    async_mode = behavior['pattern'] == 'durable-async'
    def retry(event):
        nonlocal state, wait_ms
        steps.append({'from': state, 'event': event, 'to': 'RETRY_WAIT'})
        state = 'RETRY_WAIT'
        if attempts < values['max_attempts']:
            wait_ms += values['retry_delay_ms'] or 0
            steps.append({'from': state, 'event': 'declared_budget_available', 'to': 'DELIVER'})
            state = 'DELIVER'
        else:
            steps.append({'from': state, 'event': 'attempt_budget_exhausted', 'to': 'HOLD'})
            state = 'HOLD'
    for event in trace['events']:
        before = state
        if state in ('COMPLETED', 'REJECTED', 'HOLD'):
            fail('BEHAVIOR_TRACE_TERMINAL', 'Events after a terminal state are not consumed')
        if state == 'VALIDATE' and event in ('valid', 'invalid'):
            state = ('PERSIST' if async_mode else 'DELIVER') if event == 'valid' else 'REJECTED'
        elif state == 'PERSIST' and event in ('persisted', 'persistence_failed'):
            state = 'DELIVER' if event == 'persisted' else 'HOLD'
            receipt = event == 'persisted'
        elif state == 'DELIVER' and event in ('business_success', 'permanent_rejection',
                    'temporary_failure_no_effect', 'response_lost', 'temporary_failure_unknown_effect'):
            attempts += 1
            if event == 'business_success':
                state = 'COMPLETED'
                receipt = True
            elif event == 'permanent_rejection':
                state = 'REJECTED'
            elif event in ('response_lost', 'temporary_failure_unknown_effect'):
                state = 'RECONCILE'
            else:
                retry(event)
                continue
        elif state == 'RECONCILE' and event in ('matching_record', 'confirmed_no_effect', 'conflicting_record', 'inconclusive'):
            if event == 'matching_record':
                state = 'COMPLETED'
            elif event == 'confirmed_no_effect':
                retry(event)
                continue
            else:
                state = 'HOLD'
        else:
            fail('BEHAVIOR_TRACE_ORDER', 'Event is incompatible with state ' + state)
        steps.append({'from': before, 'event': event, 'to': state})
    return {'schema': 'behavior-trace-result/0.1', 'state': state, 'attempts': attempts,
            'receipt_acknowledged': receipt, 'business_success': state == 'COMPLETED',
            'declared_retry_wait_ms': wait_ms, 'transitions': steps,
            'assurance': 'illustrative-caller-labelled-events', 'platform_execution': 'NOT_RUN',
            'deployment_authorized': False}


def markdown(behavior):
    check(behavior)
    def safe(value):
        return str(value).replace('|', '\\|').replace('\n', ' ').replace('\r', ' ')
    lines = [tr('## Proposed behaviour'), '', tr('Pattern: {pattern}').format(pattern=safe(behavior['pattern'])), '',
             tr('| Declaration | Value |'), '|---|---|']
    for key, value in behavior['declarations'].items():
        applicable = not (key == 'durability_mechanism' and behavior['pattern'] == 'request-response')
        applicable = applicable and not (key == 'retry_delay_ms' and behavior['declarations']['max_attempts'] == 1)
        display = value if value is not None else (tr('To be qualified') if applicable else tr('Not required by this pattern'))
        lines.append('| ' + key + ' | ' + safe(display) + ' |')
    lines += ['', tr('| State | Event or condition | Next |'), '|---|---|---|']
    for edge in graph(behavior)['edges']:
        lines.append('| ' + ' | '.join(safe(edge[k]) for k in ('from', 'on', 'to')) + ' |')
    lines += ['', tr('The technical receipt and business success are distinct. A simulation validates '
                     'neither the payloads nor the guarantees of a real system. Reconciliation events '
                     'must be qualified: a mere "not found" result does not prove an absence of effect.'), '']
    return '\n'.join(lines)
