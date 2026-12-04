"""Bounded what-if review of *declared* architecture assessments.

An ATAM-inspired record of sensitivity/tradeoffs, not an implementation of ATAM,
a quantitative ranking, a proof of architectural fitness or an approval.
The input is explicitly authored by a reviewer: the engine never infers the
consequences of a hypothetical scenario from the original PowerPoint.
"""

from html import escape as html_escape
from itertools import combinations

from .model import ID, SHA, STR, arr, digest, fail, obj, validate
from .assurance import SCOPE_NOTICE
from .i18n import tr

ASSESSMENT = {'enum': ['favorable', 'unfavorable', 'uncertain']}
EFFECT = obj({
    'option_id': ID,
    'criterion_id': ID,
    'assessment': ASSESSMENT,
    'rationale': STR,
})
SCENARIO = obj({
    'id': ID,
    'title': STR,
    'trigger': STR,
    'owner': STR,
    'hypotheses': arr(STR, 1),
    'affected_criterion_ids': arr(ID, 1),
    'effects': arr(EFFECT, 1),
})
REQUEST = obj({
    'schema': {'const': 'architecture-stress-cases/0.1'},
    'id': ID,
    'classification': {'enum': ['synthetic', 'internal', 'restricted']},
    'decision_request_sha256': SHA,
    'scenarios': arr(SCENARIO, 1),
})


def _unique(values, code):
    if len(values) != len(set(values)):
        fail(code, 'Identifiers must be unique')


def check(stress, decision, review):
    """Reject stale, partial or cherry-picked scenario comparisons."""
    validate(stress, REQUEST)
    if stress['classification'] != decision['classification'] or stress['classification'] != review['classification']:
        fail('STRESS_CLASSIFICATION', 'Scenario classification must match the exact decision review')
    sha = digest(decision)
    if stress['decision_request_sha256'] != sha or review['request_sha256'] != sha:
        fail('STRESS_STALE_DECISION', 'Scenario and original review must use the exact decision request')
    if len(stress['scenarios']) > 20:
        fail('STRESS_LIMIT', 'At most 20 explicit scenarios per review')
    _unique([x['id'] for x in stress['scenarios']], 'STRESS_DUPLICATE')
    criterion_ids = [x['id'] for x in decision['options']['criteria']]
    option_ids = [x['id'] for x in decision['options']['alternatives']]
    link_ids = [x['criterion_id'] for x in decision['criterion_links']]
    _unique(criterion_ids, 'STRESS_CRITERIA')
    _unique(option_ids, 'STRESS_REFERENCE')
    _unique(link_ids, 'STRESS_CRITERIA')
    criteria = set(criterion_ids)
    options = set(option_ids)
    if criteria != set(link_ids):
        fail('STRESS_CRITERIA', 'Decision criterion links must be complete')
    for scenario in stress['scenarios']:
        affected = scenario['affected_criterion_ids']
        _unique(affected, 'STRESS_DUPLICATE')
        if len(affected) > 30 or set(affected) - criteria:
            fail('STRESS_REFERENCE', 'Unknown or excessive scenario criterion')
        pairs = [(x['option_id'], x['criterion_id']) for x in scenario['effects']]
        _unique(pairs, 'STRESS_DUPLICATE')
        expected = {(o, c) for o in options for c in affected}
        if set(pairs) != expected:
            fail('STRESS_INCOMPLETE', 'Every alternative must be reassessed on EVERY affected criterion')
    return stress


def _direction(before, after):
    # Unknown is epistemic, never a numerical midpoint between favorable and unfavorable.
    if before == after:
        return 'UNCHANGED_DECLARATION'
    if 'uncertain' in (before, after):
        return 'SHIFT_TO_UNCERTAIN' if after == 'uncertain' else 'HYPOTHETICAL_UNCERTAINTY_RESOLUTION'
    return 'DECLARED_REVERSAL_TO_' + after.upper()


def _tradeoffs(options, affected, criterion_links, effects):
    """Report opposed *declared* preferences, never compensate mandatory duties."""
    tradeable = [cid for cid in affected if criterion_links[cid]['importance'] == 'tradeoff']
    result = []
    for first, second in combinations([o['id'] for o in options], 2):
        first_favored, second_favored = [], []
        for cid in tradeable:
            a = effects[(first, cid)]['assessment']
            b = effects[(second, cid)]['assessment']
            if {a, b} != {'favorable', 'unfavorable'}:
                continue  # "uncertain" gives no directional comparison
            (first_favored if a == 'favorable' else second_favored).append(cid)
        if first_favored and second_favored:
            result.append({
                'option_ids': [first, second], 'criteria_declared_favoring_first': first_favored,
                'criteria_declared_favoring_second': second_favored,
                'kind': 'OPPOSED_DECLARED_TRADEOFFS',
                'evidence_verified': False, 'arbitration_required': True,
            })
    return result


def evaluate(stress, decision, review):
    """Compare hypothesis matrices with pinned, human-authored baseline ratings.

    Outside affected criteria, original ratings are displayed as *not reassessed*.
    Scenario changes do not update the underlying documentary evidence.
    """
    check(stress, decision, review)
    criteria = {x['criterion_id']: x for x in decision['criterion_links']}
    all_criteria = [x['id'] for x in decision['options']['criteria']]
    baseline = {(o['id'], a['criterion_id']): a['assessment']
                for o in decision['options']['alternatives'] for a in o['assessments']}
    evidence = {(x['option_id'], x['criterion_id']): x for x in review['matrix']}
    candidate = review['candidate']
    rows = []
    scenario_issues = []
    review_tasks = []
    exposures = {option['id']: {
        'option_id': option['id'], 'candidate': option['id'] == candidate,
        'scenarios_with_mandatory_conflict': [], 'scenarios_with_mandatory_uncertainty': [],
        'scenarios_with_documentary_gap': [], 'scenarios_with_declared_reversal': [],
    } for option in decision['options']['alternatives']}
    for scenario in stress['scenarios']:
        affected = set(scenario['affected_criterion_ids'])
        effects = {(e['option_id'], e['criterion_id']): e for e in scenario['effects']}
        options = []
        for option in decision['options']['alternatives']:
            oid = option['id']
            changes = []
            mandatory_conflicts = []
            mandatory_unknowns = []
            documentary_gaps = []
            preexisting_conflicts = []
            scenario_introduced_conflicts = []
            sensitivity_points = []
            for cid in all_criteria:
                base = baseline[(oid, cid)]
                actual = effects[(oid, cid)]['assessment'] if cid in affected else base
                if cid in affected:
                    changes.append({
                        'criterion_id': cid,
                        'baseline_declared': base,
                        'scenario_declared': actual,
                        'changed': actual != base,
                        'rationale': effects[(oid, cid)]['rationale'],
                        'evidence_rechecked': False,
                        'direction': _direction(base, actual),
                    })
                    if actual != base:
                        sensitivity_points.append({
                            'criterion_id': cid, 'from': base, 'to': actual,
                            'direction': _direction(base, actual),
                            'verified_by_source': False,
                        })
                if criteria[cid]['importance'] == 'mandatory':
                    if actual == 'unfavorable':
                        mandatory_conflicts.append(cid)
                        (preexisting_conflicts if base == 'unfavorable'
                         else scenario_introduced_conflicts).append(cid)
                    elif actual == 'uncertain':
                        mandatory_unknowns.append(cid)
                cell = evidence.get((oid, cid))
                if cell is None or cell['evidence_status'] != 'DECLARATIONS_SOURCED_INTERPRETATION_REQUIRED':
                    documentary_gaps.append(cid)
                if cid in affected:
                    # The question and requirement links come from the pinned decision, not generated prose.
                    task_kind = ('POTENTIAL_MANDATORY_CONFLICT' if
                                 criteria[cid]['importance'] == 'mandatory' and actual == 'unfavorable'
                                 else 'MANDATORY_UNCERTAINTY' if
                                 criteria[cid]['importance'] == 'mandatory' and actual == 'uncertain'
                                 else 'DOCUMENTARY_GAP' if cid in documentary_gaps
                                 else 'SENSITIVITY_REVIEW' if actual != base else None)
                    if task_kind:
                        review_tasks.append({
                            'scenario_id': scenario['id'], 'option_id': oid,
                            'criterion_id': cid, 'kind': task_kind,
                            'owner': criteria[cid]['owner'],
                            'question': criteria[cid]['question'],
                            'requirement_ids': criteria[cid]['requirement_ids'],
                            'control_ids': criteria[cid]['control_ids'],
                            'baseline_evidence_status': cell['evidence_status'] if cell else 'MISSING',
                            'source_interpretation': 'NOT_REVERIFIED_FOR_SCENARIO',
                        })
            if mandatory_conflicts:
                state = 'POTENTIAL_MANDATORY_CONFLICT'
            elif mandatory_unknowns:
                state = 'MANDATORY_UNCERTAINTY'
            else:
                state = 'NO_DECLARED_MANDATORY_CONFLICT'
            exposure = exposures[oid]
            if mandatory_conflicts:
                exposure['scenarios_with_mandatory_conflict'].append(scenario['id'])
            if mandatory_unknowns:
                exposure['scenarios_with_mandatory_uncertainty'].append(scenario['id'])
            if documentary_gaps:
                exposure['scenarios_with_documentary_gap'].append(scenario['id'])
            if sensitivity_points:
                exposure['scenarios_with_declared_reversal'].append(scenario['id'])
            if mandatory_conflicts or mandatory_unknowns:
                scenario_issues.append({
                    'scenario_id': scenario['id'], 'option_id': oid,
                    'mandatory_conflicts': mandatory_conflicts,
                    'mandatory_unknowns': mandatory_unknowns,
                    'preexisting_mandatory_conflicts': preexisting_conflicts,
                    'scenario_introduced_mandatory_conflicts': scenario_introduced_conflicts,
                })
            options.append({
                'option_id': oid, 'candidate': oid == candidate,
                'state': state, 'affected_assessments': changes,
                'mandatory_conflicts': mandatory_conflicts,
                'mandatory_unknowns': mandatory_unknowns,
                'preexisting_mandatory_conflicts': preexisting_conflicts,
                'scenario_introduced_mandatory_conflicts': scenario_introduced_conflicts,
                'sensitivity_points': sensitivity_points,
                'documentary_gaps': documentary_gaps,
                'unreassessed_criterion_ids': [c for c in all_criteria if c not in affected],
                'scenario_validity': 'HYPOTHETICAL_NOT_VERIFIED',
                'human_decision_required': True,
            })
        # The same criterion must be considered for *all* alternatives.
        differentiators = []
        for cid in scenario['affected_criterion_ids']:
            declared = {x['option_id']: effects[(x['option_id'], cid)]['assessment'] for x in options}
            if len(set(declared.values())) > 1:
                differentiators.append({'criterion_id': cid, 'declared_values': declared})
        rows.append({
            'scenario_id': scenario['id'], 'title': scenario['title'],
            'trigger': scenario['trigger'], 'owner': scenario['owner'],
            'hypotheses': scenario['hypotheses'],
            'affected_criterion_ids': scenario['affected_criterion_ids'],
            'options': options, 'declared_differentiators': differentiators,
            'declared_tradeoffs': _tradeoffs(decision['options']['alternatives'],
                                             scenario['affected_criterion_ids'], criteria, effects),
            'coverage': 'ALL_ALTERNATIVES_ON_AFFECTED_CRITERIA',
        })
    return {
        'schema': 'architecture-stress-result/0.1',
        'id': stress['id'], 'classification': stress['classification'],
        'decision_request_sha256': digest(decision),
        'decision_result_sha256': digest(review),
        'stress_sha256': digest(stress),
        'source_document_sha256': review['source']['sha256'],
        'candidate': candidate,
        'scenarios': rows, 'issues_to_arbitrate': scenario_issues,
        'review_tasks': review_tasks,
        'option_exposure': list(exposures.values()),
        'exposure_semantics': 'DESCRIPTIVE_SCENARIO_IDS_NOT_SCORES',
        'scenario_count': len(rows), 'affected_option_slices': sum(len(r['options']) for r in rows),
        'status': 'HUMAN_SCENARIO_REVIEW_REQUIRED',
        'evidence_reinterpretation': 'NOT_PERFORMED',
        'contextual_rules_recomputed': False,
        'scenario_dependencies_evaluated': False,
        'architectural_validity': 'NOT_DECIDED',
        'human_approval': 'NOT_RECORDED', 'automated_ranking': False,
        'assurance': 'DECLARED_HYPOTHESES_ONLY',
    }


def _safe(v):
    return html_escape(str(v).replace('\r', ' ').replace('\n', ' '), quote=False).replace('|', '\\|').replace('`', '\\`')


def render(result):
    lines = [
        tr('# IAF — Robustness test of architecture choices'), '', tr(SCOPE_NOTICE), '',
        tr('**Status: HUMAN_SCENARIO_REVIEW_REQUIRED.** Hypothetical scenarios written by humans;'),
        tr('no simulation of the system, reinterpretation of evidence or architecture validation.'),
        tr('No automatic ranking and no approval. Criteria not concerned'),
        tr('keep a historical declaration but are **not** reassessed.'),
        tr('Scenario changes trigger neither a recomputation of contextual rules'),
        tr('nor an evaluation of dependencies between criteria. Owners are declared, not authenticated.'), '',
        tr('Source decision: `{sha}`').format(sha=result['decision_request_sha256']),
        tr('Documentary review: `{sha}`').format(sha=result['decision_result_sha256']),
        tr('Scenarios: `{sha}`').format(sha=result['stress_sha256']), '',
    ]
    for scenario in result['scenarios']:
        lines.extend([
            '## ' + _safe(scenario['scenario_id']) + ' — ' + _safe(scenario['title']), '',
            tr('Trigger: {value}').format(value=_safe(scenario['trigger'])),
            tr('Owner: {value}').format(value=_safe(scenario['owner'])),
            tr('Declared hypotheses: {items}').format(items='; '.join(map(_safe, scenario['hypotheses']))), '',
            tr('| Alternative | Declarative state | Potential mandatory conflicts | Undetermined obligations | Incomplete documentary evidence |'),
            '|---|---|---|---|---|',
        ])
        for opt in scenario['options']:
            lines.append('| ' + ' | '.join([
                _safe(opt['option_id']), _safe(opt['state']),
                ', '.join(map(_safe, opt['mandatory_conflicts'])) or '—',
                ', '.join(map(_safe, opt['mandatory_unknowns'])) or '—',
                ', '.join(map(_safe, opt['documentary_gaps'])) or '—',
            ]) + ' |')
        lines.extend(['', tr('### Declared hypotheses and sensitivities'), ''])
        for opt in scenario['options']:
            for change in opt['affected_assessments']:
                lines.append(tr('- **{option}/{criterion}**: {before} → {after} ({direction}); declared reason: {rationale}').format(
                    option=_safe(opt['option_id']), criterion=_safe(change['criterion_id']),
                    before=_safe(change['baseline_declared']), after=_safe(change['scenario_declared']),
                    direction=_safe(change['direction']), rationale=_safe(change['rationale'])))
            if opt['unreassessed_criterion_ids']:
                lines.append(tr('- {option} — criteria not reassessed: {items}').format(
                    option=_safe(opt['option_id']), items=', '.join(map(_safe, opt['unreassessed_criterion_ids']))))
            else:
                lines.append(tr('- {option} — criteria not reassessed: none').format(option=_safe(opt['option_id'])))
        lines.extend(['', tr('### Opposed tradeoffs between alternatives (declarations only)'), ''])
        if scenario['declared_tradeoffs']:
            for tradeoff in scenario['declared_tradeoffs']:
                lines.append(tr('- **{first} / {second}**: criteria favoring the first: {first_items}; the second: {second_items}. '
                                'No compensation of mandatory obligations.').format(
                    first=_safe(tradeoff['option_ids'][0]), second=_safe(tradeoff['option_ids'][1]),
                    first_items=', '.join(map(_safe, tradeoff['criteria_declared_favoring_first'])),
                    second_items=', '.join(map(_safe, tradeoff['criteria_declared_favoring_second']))))
        else:
            lines.append(tr('No opposed tradeoff verifiable from the declared categories alone.'))
        lines.append('')
    lines.extend([tr('## Exposure per alternative (descriptive inventory, not a score)'), ''])
    for exposure in result['option_exposure']:
        lines.append(tr('- **{option}**: possible conflicts in {conflicts}; unknowns in {unknowns}.').format(
            option=_safe(exposure['option_id']),
            conflicts=', '.join(map(_safe, exposure['scenarios_with_mandatory_conflict'])) or tr('no scenario'),
            unknowns=', '.join(map(_safe, exposure['scenarios_with_mandatory_uncertainty'])) or tr('no scenario')))
    lines.extend(['', tr('## Traceable review requests'), '',
                  tr('| Scenario | Option | Criterion | Reason | Declared owner | Requirement(s) | Control(s) | Source question |'),
                  '|---|---|---|---|---|---|---|---|'])
    for task in result['review_tasks']:
        lines.append('| ' + ' | '.join([
            _safe(task['scenario_id']), _safe(task['option_id']), _safe(task['criterion_id']),
            _safe(task['kind']), _safe(task['owner']),
            ', '.join(map(_safe, task['requirement_ids'])),
            ', '.join(map(_safe, task['control_ids'])), _safe(task['question'])]) + ' |')
    lines.extend(['',
        tr('## Questions for arbitration'), '',
        tr('1. Validate the realism and limits of the scenarios with the business and technical owners.'),
        tr('2. Review the conflicting or undetermined mandatory criteria, without deducing compliance from the absence of conflict.'),
        tr('3. Document the missing evidence before selecting an alternative.'),
        tr('4. Then record a decision and its revision conditions in a separate ADR.'), '',
    ])
    return '\n'.join(lines)
