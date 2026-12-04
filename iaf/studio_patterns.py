"""Studio pattern catalogue beyond the two delivery patterns (ADR-035).

Four sourced pattern definitions of ``iaf/pattern_catalog/patterns.json`` are *Studio
selectable*: publish/subscribe fan-out, file transfer (B2B/EDI batch), saga with compensation
and API-led layers. For them the Studio

- **proposes**: :func:`candidates` explains, from the guided answers, why each of the six
  candidates (the two delivery patterns and these four) fits the need, does not fit it, or
  remains to be qualified. Nothing is chosen automatically; the architect keeps
  ``preferred_pattern``;
- **designs**: :func:`design_inputs` builds the brief of the chosen pattern (participants,
  steps, constraints) and turns each reference control of the pattern (a *fact*) into a
  requirement that is justified only when the architect declares it;
- **evaluates**: :func:`review_findings` adds deterministic pattern checks (need fit,
  expected topology, declared reference controls) and one human review point.

Compatibility rule (ADR-035): a need that answers none of the new questions and keeps one of
the two delivery patterns is *not extended*; every function of the legacy path then produces
exactly what it produced before. Generated sentences are English records; reports and the
API translate them at render time through the catalogue (``tr``).
"""
import re
import unicodedata

from .model import STR, fail, validate
from .i18n import tr

LEGACY = ('request-response', 'durable-async')
NEW = ('pubsub-fanout', 'file-transfer', 'saga-compensation', 'api-led-layers')
OPTIONS = LEGACY + NEW
NULLBOOL = {'anyOf': [{'type': 'boolean'}, {'type': 'null'}]}
NEED_QUESTIONS = {
    'fan_out': 'Must several independent consumers each receive every message? (true/false)',
    'batch_files': 'Is the data exchanged as files or batches, for example with a trading partner? (true/false)',
    'multi_step': 'Does the business transaction span several services that must all complete or be undone? (true/false)',
    'compensation_possible': 'Can each completed step be undone by a compensating business action? (true/false)',
    'system_composition': 'Must one consumer obtain a result composed from several systems of record, without calling them directly? (true/false)',
}
NEED_KEYS = tuple(NEED_QUESTIONS)
# Answers that already exist in the guided entry and also decide a pattern.
LEGACY_QUESTIONS = {
    'response_required': 'Must the requester wait for the business result in the same interaction? (true/false)',
    'transformation_required': 'Is a data transformation needed? (true/false)',
}
MAX_FACT = 4000

# Fit signals of the two delivery patterns (they are not catalogue entries).
LEGACY_SIGNALS = {
    'request-response': [
        {'answer': 'response_required', 'equals': True, 'effect': 'supports',
         'reason': 'The business result is required in the same interaction.'},
        {'answer': 'fan_out', 'equals': True, 'effect': 'contradicts',
         'reason': 'Several independent consumers must receive the message: one direct call reaches one recipient.'},
        {'answer': 'batch_files', 'equals': True, 'effect': 'contradicts',
         'reason': 'The data arrives as files or batches, not as individual calls.'}],
    'durable-async': [
        {'answer': 'response_required', 'equals': False, 'effect': 'supports',
         'reason': 'The requester accepts a deferred business result.'},
        {'answer': 'response_required', 'equals': True, 'effect': 'contradicts',
         'reason': 'An immediate business result conflicts with this purely asynchronous pattern.'}],
}
LEGACY_TEXT = {
    'request-response': {'title': 'Request-response exchange',
                         'description': 'Receive, validate and call the recipient within one interaction.',
                         'benefits': ['Immediate result possible'],
                         'drawbacks': ['Coupling to the delays and availability of the recipient']},
    'durable-async': {'title': 'Durable asynchronous delivery',
                      'description': 'Receive, place in a durable channel, then process and notify the result.',
                      'benefits': ['Availability decoupling possible'],
                      'drawbacks': ['Deferred business result; storage, correlation and operations required']},
}
# Benefits and drawbacks of the four catalogue patterns: IAF paraphrases of their cited sources.
NEW_TEXT = {
    'pubsub-fanout': {'benefits': ['Each subscriber receives its copy and progresses independently',
                                   'A new subscriber can be added without changing the producer'],
                      'drawbacks': ['Ordering holds at best per key; every subscriber must tolerate duplicates',
                                    'No business result returns to the producer by itself'],
                      'resilience': 'Depends on durable subscriptions, retention, dead-letter handling and subscriber idempotency.'},
    'file-transfer': {'benefits': ['Standard partner boundary with agreed formats and acknowledgements',
                                   'Each file can be stored, verified and replayed'],
                      'drawbacks': ['Data is only as fresh as the batch window',
                                    'Integrity, duplicate files and acknowledgements must be designed'],
                      'resilience': 'Depends on durable storage before acknowledgement, integrity checks, duplicate detection and per-file replay.'},
    'saga-compensation': {'benefits': ['Consistent outcome across services without a distributed lock',
                                       'Each failure leads to a recorded, compensated outcome'],
                          'drawbacks': ['Compensations are business actions to design, test and own',
                                        'Intermediate states can be visible before the saga ends'],
                          'resilience': 'Depends on persisted saga state, idempotent steps and compensations, and the handling of a failed compensation.'},
    'api-led-layers': {'benefits': ['Systems of record stay behind their system APIs',
                                    'The process layer can be reused by other consumers'],
                       'drawbacks': ['Each layer adds latency and an owner',
                                     'A composition of reads is not a transactional view'],
                       'resilience': 'Depends on the timeout budget per layer and on the result returned when one system API is unavailable.'},
}
UNCERTAIN_FIT = 'To be qualified: answer the guided questions that decide this pattern.'
NEED_FIT = 'need-fit'
# Words that only prompt a question (never an answer): EN and FR, accents removed.
HINTS = {
    'fan_out': ('subscrib', 'abonn', 'publish', 'publi', 'fan-out', 'fanout', 'several consumers', 'plusieurs consommateurs', 'broadcast', 'diffus'),
    'batch_files': ('file', 'fichier', 'batch', 'lot ', 'edi', 'sftp', 'as2', 'x12', 'edifact', 'interchange'),
    'multi_step': ('saga', 'several services', 'plusieurs services', 'multi-step', 'multi-etape', 'transaction'),
    'compensation_possible': ('compensat', 'rollback', 'undo', 'annul'),
    'system_composition': ('consolidat', 'compos', 'layer', 'couche', 'experience api', 'process api', 'system api', 'api-led'),
}


def catalogue(library=None):
    """``{option_id: pattern definition}`` of the Studio-selectable catalogue patterns."""
    from .patterns import load, check
    library = check(library) if library is not None else load()
    found = {p['studio']['option_id']: p for p in library['patterns'] if p['implementation']['studio_selectable']}
    if set(found) != set(NEW):
        fail('PATTERN_STUDIO', 'The pattern catalogue must define exactly the Studio patterns ' + ', '.join(NEW))
    return found


def is_extended(values):
    """True when the need uses the pattern catalogue: a new answer, a new pattern or a declared fact."""
    return (any(values.get(k) is not None for k in NEED_KEYS) or values.get('preferred_pattern') in NEW
            or bool(values.get('pattern_facts')))


def check_values(values):
    """Bounded validation of the optional catalogue fields (absent means unknown)."""
    facts = values.get('pattern_facts')
    if facts is None:
        return values
    known = {f['id'] for p in catalogue().values() for f in p['studio']['facts']}
    if not isinstance(facts, dict) or len(facts) > 60:
        fail('PATTERN_FACTS', 'Pattern facts must be an object of at most 60 declarations')
    for key, value in facts.items():
        if key not in known:
            fail('PATTERN_FACTS', 'Unknown pattern fact: ' + str(key)[:60])
        if value is not None:
            validate(value, STR, '$.pattern_facts.' + key)
            if len(value) > MAX_FACT:
                fail('PATTERN_FACTS', 'A pattern fact is limited to 4000 characters')
    return values


def base_delivery(values):
    """Delivery semantics the bounded behaviour model applies to the chosen pattern."""
    choice = values.get('preferred_pattern')
    if choice in NEW:
        base = catalogue()[choice]['studio']['base_delivery']
        if base == 'depends-on-response':
            return 'request-response' if values.get('response_required') is True else 'durable-async'
        return base
    return choice


def delivery_values(values):
    """The values given to the behaviour model: unchanged for the two delivery patterns."""
    if values.get('preferred_pattern') in NEW:
        return {**values, 'preferred_pattern': base_delivery(values)}
    return values


def signals(option_id, patterns=None):
    if option_id in LEGACY:
        return LEGACY_SIGNALS[option_id]
    return (patterns or catalogue())[option_id]['studio']['signals']


def fit(option_id, values, patterns=None):
    """Deterministic fit with the declared answers: (assessment, supports, contradicts, unanswered)."""
    supports, contradicts, unanswered = [], [], []
    for signal in signals(option_id, patterns):
        answer = values.get(signal['answer'])
        if answer is None:
            if signal['answer'] not in unanswered:
                unanswered.append(signal['answer'])
        elif answer == signal['equals']:
            (supports if signal['effect'] == 'supports' else contradicts).append(signal['reason'])
    assessment = 'unfavorable' if contradicts else 'favorable' if supports else 'uncertain'
    return assessment, supports, contradicts, unanswered


def _response(option_id, required):
    if option_id in ('pubsub-fanout', 'file-transfer'):
        return (('unfavorable', 'The business result is required in the same interaction; this pattern returns it later.')
                if required is True else
                ('uncertain', 'Confirm how the result is returned and whether this is acceptable to the business.'))
    if option_id == 'api-led-layers':
        return (('favorable', 'The business result is required in the same interaction.') if required is True else
                ('uncertain', 'Confirm how the result is returned and whether this is acceptable to the business.'))
    return (('uncertain', 'Confirm that the requester can wait for the final outcome of every step and compensation.')
            if required is True else
            ('uncertain', 'Confirm how the result is returned and whether this is acceptable to the business.'))


def options(brief, values, legacy_options):
    """Extended design-options/0.1: the six candidates assessed on the legacy criteria plus need fit."""
    from .model import digest
    patterns = catalogue()
    legacy = legacy_options(brief, values)
    by_id = {a['id']: a for a in legacy['alternatives']}
    alternatives = []
    for key in OPTIONS:
        assessment, supports, contradicts, _ = fit(key, values, patterns)
        rationale = (contradicts or supports or [UNCERTAIN_FIT])[0]
        fit_row = {'criterion_id': NEED_FIT, 'assessment': assessment, 'rationale': rationale}
        if key in LEGACY:
            row = dict(by_id[key])
            row['assessments'] = [*row['assessments'], fit_row]
        else:
            pattern, text = patterns[key], NEW_TEXT[key]
            response, why = _response(key, values['response_required'])
            row = {'id': key, 'title': pattern['title'], 'description': pattern['purpose'],
                   'benefits': list(text['benefits']), 'drawbacks': list(text['drawbacks']),
                   'assumptions': ['Capabilities of the systems and the target to be qualified; no runtime guarantee attested',
                                   'Sourced pattern definition of the IAF catalogue; its reference controls remain to be qualified'],
                   'assessments': [{'criterion_id': 'response', 'assessment': response, 'rationale': why},
                                   {'criterion_id': 'resilience', 'assessment': 'uncertain', 'rationale': text['resilience']},
                                   {'criterion_id': 'capacity', 'assessment': 'uncertain',
                                    'rationale': 'Requirements collected; sizing and measurements still needed.'},
                                   fit_row]}
        alternatives.append(row)
    return {'schema': 'design-options/0.1', 'brief_sha256': digest(brief),
            'question': 'Which delivery pattern fits the need, and how is the business result returned?',
            'criteria': [*legacy['criteria'], {'id': NEED_FIT, 'description': 'Fit with the declared need (guided answers)'}],
            'alternatives': alternatives, 'proposed_option': values['preferred_pattern'],
            'consequences': [*legacy['consequences'],
                             'The reference controls of the chosen pattern stay open points until they are declared and verified.'],
            'revisit_when': [*legacy['revisit_when'],
                             'Change of an answer about consumers, files, steps, compensation or composed systems.']}


def fact_requirement(fact_id):
    return 'fact-' + fact_id.replace('_', '-')


# Topology of each catalogue pattern: extra participants, then (id, kind, source, target) steps.
# ``deliver`` is always the invocation of the receiving system (bounded behaviour model).
_TOPOLOGY = {
    'pubsub-fanout': {
        'integration': 'Proposed publication component',
        'participants': [('channel', 'Proposed publish/subscribe channel with durable subscriptions; technology and operations to be qualified'),
                         ('subscribers', 'Other independent subscribers, to be named')],
        'before': [('receive', 'receive', 'source', 'integration')],
        'after': [('publish', 'emit', 'integration', 'channel'), ('deliver', 'invoke', 'channel', 'target'),
                  ('deliver-other-subscribers', 'invoke', 'channel', 'subscribers')],
        'dependencies': 'fan-out',
        'constraints': [('durable-subscription', 'Each subscription is durable for the declared retention period.', 'replay_retention')]},
    'file-transfer': {
        'integration': 'Proposed managed file transfer and translation component',
        'participants': [('file-store', 'Proposed durable file store; technology, retention and operations to be qualified')],
        'before': [('receive-file', 'receive', 'source', 'integration'), ('store-file', 'emit', 'integration', 'file-store')],
        'after': [('deliver', 'invoke', 'integration', 'target'), ('acknowledge', 'emit', 'integration', 'source')],
        'dependencies': 'linear',
        'constraints': [('durable-file-store', 'A received file is stored durably before it is acknowledged or processed.', 'durable_receipt')]},
    'saga-compensation': {
        'integration': 'Proposed saga orchestrator holding the saga state',
        'participants': [('participants', 'Other participating services, to be named')],
        'before': [('receive', 'receive', 'source', 'integration')],
        'after': [('deliver', 'invoke', 'integration', 'target'), ('invoke-next-steps', 'invoke', 'integration', 'participants'),
                  ('record-outcome', 'emit', 'integration', 'source')],
        'dependencies': 'linear',
        'constraints': [('saga-state', 'Saga state is persisted so that a restart resumes or compensates instead of losing the transaction.', 'saga_coordination'),
                        ('compensations', 'Every step completed before the point of no return has a declared compensating action.', 'compensation_actions')]},
    'api-led-layers': {
        'integration': 'Proposed experience API for this consumer',
        'participants': [('process-api', 'Proposed process API, reusable by other experience APIs'),
                         ('system-api', 'Proposed system API in front of the system of record')],
        'before': [('receive', 'receive', 'source', 'integration'), ('compose', 'invoke', 'integration', 'process-api'),
                   ('system-call', 'invoke', 'process-api', 'system-api')],
        'after': [('deliver', 'invoke', 'system-api', 'target')],
        'dependencies': 'linear',
        'constraints': [('layer-isolation', 'Systems of record are reached only through their system APIs.', 'system_isolation')]},
}


def design_inputs(intake, values, legacy_requirements):
    """Brief, options and justifications of a need whose preferred pattern is a catalogue pattern."""
    from .model import digest
    from .intake import QUESTIONS, options as delivery_options
    patterns = catalogue()
    choice = values['preferred_pattern']
    pattern, topology = patterns[choice], _TOPOLOGY[choice]
    declared = values.get('pattern_facts') or {}
    requirements = legacy_requirements(intake, values)
    facts = pattern['studio']['facts']
    for fact in facts:
        requirements.append({'id': fact_requirement(fact['id']), 'statement': fact['title'], 'acceptance': fact['question']})
    rids = [r['id'] for r in requirements]
    contract = values['contract']
    participants = [{'id': 'source', 'role': values['source']}, {'id': 'integration', 'role': topology['integration']},
                    {'id': 'target', 'role': values['target']},
                    *({'id': i, 'role': role} for i, role in topology['participants'])]
    rows = list(topology['before'])
    if values['transformation_required'] is True:
        rows.append(('transform', 'transform', 'integration', 'integration'))
    rows += topology['after']
    steps = [{'id': i, 'kind': kind, 'source': a, 'target': b, 'contract_ids': [contract['id']], 'requirement_ids': list(rids)}
             for i, kind, a, b in rows]
    if topology['dependencies'] == 'fan-out':
        ordered = [s['id'] for s in steps if s['id'] not in ('deliver', 'deliver-other-subscribers')]
        dependencies = [{'before': a, 'after': b} for a, b in zip(ordered, ordered[1:])]
        dependencies += [{'before': 'publish', 'after': 'deliver'}, {'before': 'publish', 'after': 'deliver-other-subscribers'}]
    else:
        dependencies = [{'before': a['id'], 'after': b['id']} for a, b in zip(steps, steps[1:])]
    constraints = [{'id': 'idempotency', 'statement': 'Qualify the business mechanism against duplicates.',
                    'requirement_ids': ['idempotency'], 'capability': 'business-idempotency'}]
    constraints += [{'id': i, 'statement': statement, 'requirement_ids': [fact_requirement(f)], 'capability': i}
                    for i, statement, f in topology['constraints']]
    unknowns = [{'id': 'qualify-execution', 'owner': 'architect',
                 'question': 'Qualify data validation, errors, timeouts, retries, security and evidence on the target.'}]
    for key, question in QUESTIONS.items():
        if values[key] is None:
            unknowns.append({'id': 'answer-' + key.replace('_', '-'), 'question': question, 'owner': 'architect'})
    for answer in dict.fromkeys(s['answer'] for s in pattern['studio']['signals']):
        if answer in NEED_QUESTIONS and values.get(answer) is None:
            unknowns.append({'id': 'answer-' + answer.replace('_', '-'), 'question': NEED_QUESTIONS[answer], 'owner': 'architect'})
    if values['transformation_required'] is True:
        unknowns.append({'id': 'mapping-contract', 'owner': 'data-owner',
                         'question': 'Define the mapping and the output contract; the contract provided does not prove their validity.'})
    for fact in facts:
        if not declared.get(fact['id']):
            unknowns.append({'id': fact_requirement(fact['id']), 'question': fact['question'], 'owner': 'architect'})
    brief = {'schema': 'design-brief/0.1', 'id': intake['id'], 'name': values['business_object'], 'objective': intake['objective'],
             'requirements': requirements, 'participants': participants,
             'contracts': [{'id': contract['id'], 'version': contract['version'], 'sha256': digest(contract['document']),
                            'format': contract['format']}],
             'steps': steps, 'dependencies': dependencies, 'constraints': constraints, 'unknowns': unknowns}
    step_ids = [s['id'] for s in steps]
    items = [{'requirement_id': 'delivery', 'step_ids': step_ids, 'owner': 'architect',
              'mechanism': 'Proposed path ' + ' → '.join(step_ids) + '; contracts and guarantees to be qualified.',
              'assumptions': ['Systems and capabilities not verified'],
              'verification_plan': 'Nominal, rejection, unavailability and lost-response tests, to be defined then executed.'}]
    if all(values[k] for k in ('idempotency_owner', 'idempotency_mechanism', 'idempotency_verification')):
        items.append({'requirement_id': 'idempotency', 'step_ids': ['deliver'], 'owner': values['idempotency_owner'],
                      'mechanism': values['idempotency_mechanism'], 'assumptions': ['Mechanism declared by the requester, not tested'],
                      'verification_plan': values['idempotency_verification']})
    for requirement in requirements:
        if requirement['id'] in ('deadline-ms', 'peak-per-minute'):
            items.append({'requirement_id': requirement['id'], 'step_ids': step_ids, 'owner': 'architect',
                          'mechanism': 'Proposal: size and instrument the complete path; no measurement result provided.',
                          'assumptions': ['Target limits and resources to be qualified'],
                          'verification_plan': requirement['acceptance']})
    for fact in facts:
        if declared.get(fact['id']):
            items.append({'requirement_id': fact_requirement(fact['id']), 'step_ids': step_ids, 'owner': 'dossier architect',
                          'mechanism': declared[fact['id']], 'assumptions': ['Project declaration to be reviewed'],
                          'verification_plan': 'Verify this requirement with its owner before go-live.'})
    justifications = {'schema': 'design-justifications/0.1', 'brief_sha256': digest(brief), 'items': items}
    return brief, delivery_options(brief, values), justifications


def _structure(choice, brief):
    """(passed, expectation) on the declared topology; generated briefs pass, edited ones may not."""
    steps = brief['steps']
    requester = steps[0]['source']
    deliver = next((s for s in steps if s['id'] == 'deliver'), None)
    if choice == 'pubsub-fanout':
        channels = {s['target'] for s in steps if s['kind'] == 'emit'}
        ok = any(sum(1 for s in steps if s['source'] == c and s['kind'] in ('invoke', 'receive')) >= 2 for c in channels)
        return ok, 'one emission to a channel from which at least two subscribers receive the event.'
    if choice == 'file-transfer':
        ok = (any(s['kind'] == 'emit' and s['target'] == requester for s in steps)
              and any(s['kind'] == 'emit' and s['target'] != requester for s in steps))
        return ok, 'a durable storage step and an acknowledgement returned to the sending partner.'
    if choice == 'saga-compensation':
        ok = (len({s['target'] for s in steps if s['kind'] == 'invoke'}) >= 2
              and any(s['kind'] == 'emit' and s['target'] == requester for s in steps))
        return ok, 'at least two participating services and a recorded outcome returned to the requester.'
    ok = (deliver is not None and sum(1 for s in steps if s['kind'] == 'invoke') >= 3
          and not any(s['source'] == requester and s['target'] == deliver['target'] for s in steps))
    return ok, 'three invocation layers and no step from the consumer straight to the system of record.'


def review_findings(brief, options, justified):
    """Pattern checks of an extended dossier, as (key, status, method, message) rows.

    Computed from the pinned brief, options and justifications only (replayable, ADR-032)."""
    if not any(c['id'] == NEED_FIT for c in options['criteria']):
        return []
    choice = options['proposed_option']
    if choice is None:
        return []
    option = next(a for a in options['alternatives'] if a['id'] == choice)
    fit_row = next((a for a in option['assessments'] if a['criterion_id'] == NEED_FIT), None)
    if fit_row is None:
        return []
    status = {'favorable': 'PASS', 'unfavorable': 'FAIL', 'uncertain': 'NOT_EVALUATED'}[fit_row['assessment']]
    rows = [('pattern-fit', status, 'deterministic',
             'Fit of the proposed pattern ' + choice + ' with the declared need: ' + fit_row['rationale'])]
    if choice not in NEW:
        return rows
    ok, expectation = _structure(choice, brief)
    rows.append(('pattern-structure', 'PASS' if ok else 'FAIL', 'deterministic',
                 'Topology expected by pattern ' + choice + ': ' + expectation))
    facts = [r['id'] for r in brief['requirements'] if r['id'].startswith('fact-')]
    missing = [f for f in facts if f not in justified]
    rows.append(('pattern-controls', 'NOT_EVALUATED' if missing or not facts else 'PASS', 'deterministic',
                 'Reference controls of pattern ' + choice + ' declared: ' + str(len(facts) - len(missing)) + '/' + str(len(facts))
                 + ('; missing: ' + ', '.join(missing) if missing else '') + '. A declaration does not prove that it is applied.'))
    rows.append(('pattern-review', 'NOT_EVALUATED', 'human',
                 'Review pattern ' + choice + ' against its preconditions, limits and cited sources in the pattern catalogue; '
                 'IAF does not qualify it.'))
    return rows


def _fold(text):
    text = unicodedata.normalize('NFKD', text or '').encode('ascii', 'ignore').decode('ascii').lower()
    return re.sub(r'\s+', ' ', text)


def hints(values, objective):
    """Unanswered questions that the need text mentions; a prompt to answer, never an answer."""
    text = _fold(' '.join(str(x) for x in (objective, values.get('business_object'), values.get('acceptance')) if x))
    return [key for key, words in HINTS.items() if values.get(key) is None and any(w in text for w in words)]


def _source_view(pattern):
    return [{'title': s['title'], 'url': s['url'], 'locator': s['locator'], 'authors': s['authors'],
             'checked_on': s['checked_on']} for s in pattern['sources']]


def candidates(values, objective=''):
    """Proposal view for the Studio: every candidate, why it fits or not, and what is missing.

    Texts are rendered in the current language; ``id``/``verdict`` stay machine values."""
    if not isinstance(values, dict):
        fail('REQUEST_INVALID', 'Values required')
    for key in (*NEED_KEYS, *LEGACY_QUESTIONS):
        if values.get(key) is not None and type(values[key]) is not bool:
            fail('REQUEST_INVALID', 'Answer true, false or leave unknown: ' + key)
    patterns = catalogue()
    verdicts = {'favorable': 'fits', 'unfavorable': 'does-not-fit', 'uncertain': 'to-qualify'}
    rows = []
    for key in OPTIONS:
        assessment, supports, contradicts, unanswered = fit(key, values, patterns)
        questions = {**NEED_QUESTIONS, **LEGACY_QUESTIONS}
        specific = sum(1 for sg in signals(key, patterns) if sg['effect'] == 'supports' and sg['answer'] in NEED_KEYS
                       and values.get(sg['answer']) == sg['equals'])
        row = {'id': key, 'verdict': verdicts[assessment], '_rank': specific,
               'supports': [tr(x) for x in supports], 'contradicts': [tr(x) for x in contradicts],
               'unanswered': [{'id': k, 'question': tr(questions[k])} for k in unanswered]}
        if key in LEGACY:
            row.update({'title': tr(LEGACY_TEXT[key]['title']), 'description': tr(LEGACY_TEXT[key]['description']),
                        'pattern': None, 'facts': [], 'sources': [], 'limits': [], 'starter': None})
        else:
            p = patterns[key]
            row.update({'title': tr(p['title']), 'description': tr(p['purpose']),
                        'pattern': {'id': p['id'], 'version': p['version']},
                        'facts': [{'id': f['id'], 'title': tr(f['title']), 'question': tr(f['question']),
                                   'reference_control': f['reference_control']} for f in p['studio']['facts']],
                        'preconditions': [tr(x) for x in p['preconditions']], 'limits': [tr(x) for x in p['limits']],
                        'sources': _source_view(p), 'starter': p['studio']['starter']})
        rows.append(row)
    rank = {'fits': 0, 'to-qualify': 1, 'does-not-fit': 2}
    # Verdict first; among fitting candidates, those supported by a pattern-specific answer first;
    # the sort is stable, so the catalogue order decides the rest.
    rows.sort(key=lambda r: (rank[r['verdict']], -r['_rank']))
    for row in rows:
        del row['_rank']
    return {'schema': 'studio-pattern-candidates/0.1', 'candidates': rows,
            'proposed': [r['id'] for r in rows if r['verdict'] == 'fits'],
            'chosen': values.get('preferred_pattern'),
            'hints': [{'id': k, 'question': tr(NEED_QUESTIONS[k])} for k in hints(values, objective)],
            'assurance': 'proposal-not-a-choice', 'human_approval': 'NOT_RECORDED',
            'notice': tr('A proposal from the declared answers only: the architect chooses, and the review evaluates the choice.')}


def view():
    """The guided questions and the Studio patterns with their facts, in the current language."""
    patterns = catalogue()
    return {'schema': 'studio-pattern-catalogue/0.1',
            'questions': [{'id': k, 'question': tr(q)} for k, q in NEED_QUESTIONS.items()],
            'patterns': [{'id': key, 'title': tr(patterns[key]['title']), 'pattern': patterns[key]['id'],
                          'starter': patterns[key]['studio']['starter'],
                          'facts': [{'id': f['id'], 'title': tr(f['title']), 'question': tr(f['question']),
                                     'reference_control': f['reference_control']} for f in patterns[key]['studio']['facts']]}
                         for key in NEW]}
