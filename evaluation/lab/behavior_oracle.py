"""Independent finite acceptance oracle, from the published two-pattern contract.

No call to iaf.behavior.graph/simulate and no imported transition table.
The oracle is a test specification, not a platform runtime.
"""
from collections import deque

EVENTS = ('valid', 'invalid', 'persisted', 'persistence_failed', 'business_success',
          'permanent_rejection', 'temporary_failure_no_effect', 'response_lost',
          'temporary_failure_unknown_effect', 'matching_record', 'confirmed_no_effect',
          'conflicting_record', 'inconclusive')
TERMINAL = {'COMPLETED', 'REJECTED', 'HOLD'}


def step(state, event, asynchronous, limit, delay):
    phase, attempts, receipt, wait = state
    if phase in TERMINAL:
        return None
    if phase == 'VALIDATE':
        if event == 'invalid': return ('REJECTED', 0, False, 0)
        if event == 'valid': return ('PERSIST' if asynchronous else 'DELIVER', 0, False, 0)
    elif phase == 'PERSIST':
        if event == 'persisted': return ('DELIVER', 0, True, 0)
        if event == 'persistence_failed': return ('HOLD', 0, False, 0)
    elif phase == 'DELIVER':
        if event == 'business_success': return ('COMPLETED', attempts+1, True, wait)
        if event == 'permanent_rejection': return ('REJECTED', attempts+1, receipt, wait)
        if event in ('response_lost', 'temporary_failure_unknown_effect'):
            return ('RECONCILE', attempts+1, receipt, wait)
        if event == 'temporary_failure_no_effect':
            return ('DELIVER', attempts+1, receipt, wait+delay) if attempts+1 < limit else ('HOLD', attempts+1, receipt, wait)
    elif phase == 'RECONCILE':
        if event == 'matching_record': return ('COMPLETED', attempts, receipt, wait)
        if event in ('conflicting_record', 'inconclusive'): return ('HOLD', attempts, receipt, wait)
        if event == 'confirmed_no_effect':
            return ('DELIVER', attempts, receipt, wait+delay) if attempts < limit else ('HOLD', attempts, receipt, wait)
    return None


def explore(behavior):
    """Enumerate ALL legal prefixes and every illegal next event for a fixed budget."""
    from iaf.behavior import simulate
    from iaf.model import digest, FrameworkError
    asynchronous = behavior['pattern'] == 'durable-async'
    limit = behavior['declarations']['max_attempts']
    delay = behavior['declarations']['retry_delay_ms'] or 0
    if limit not in (1, 2, 3, 4, 5): raise ValueError('This finite qualification is bounded to attempts 1..5')
    queue = deque([((), ('VALIDATE', 0, False, 0))])
    valid, invalid, terminals, maximum_length = 0, 0, 0, 0
    transitions = set()
    while queue:
        events, expected = queue.popleft()
        maximum_length = max(maximum_length, len(events))
        trace = {'schema': 'behavior-trace/0.1', 'behavior_sha256': digest(behavior), 'events': list(events)}
        actual = simulate(behavior, trace)
        observed = (actual['state'], actual['attempts'], actual['receipt_acknowledged'], actual['declared_retry_wait_ms'])
        if observed != expected or actual['business_success'] != (expected[0] == 'COMPLETED'):
            raise AssertionError({'events': events, 'expected': expected, 'actual': observed})
        valid += 1
        if expected[0] in TERMINAL: terminals += 1
        for event in EVENTS:
            nxt = step(expected, event, asynchronous, limit, delay)
            if nxt is None:
                try: simulate(behavior, {**trace, 'events': [*events, event]})
                except FrameworkError as exc:
                    code = 'BEHAVIOR_TRACE_TERMINAL' if expected[0] in TERMINAL else 'BEHAVIOR_TRACE_ORDER'
                    if exc.code != code: raise AssertionError((event, exc.code, code))
                else: raise AssertionError('Illegal event accepted: '+str((events, event)))
                invalid += 1
            else:
                transitions.add((expected[0], event, nxt[0]))
                queue.append(((*events, event), nxt))
    return {'pattern': behavior['pattern'], 'attempt_limit': limit, 'status': 'PASS',
            'legal_prefixes': valid, 'illegal_extensions_rejected': invalid,
            'terminal_paths': terminals, 'max_trace_length': maximum_length,
            'observed_transition_classes': [list(x) for x in sorted(transitions)],
            'coverage_domain': 'all legal prefixes and all next events in the 13-event alphabet for this fixed budget',
            'platform_execution': 'NOT_RUN'}
