"""Evidence-linked evaluation of architecture alternatives, without a chosen winner.

Deterministic cross-check between a verified General Design, design-brief/0.1,
existing design-options/0.1, and human-curated criterion/evidence links.
No policy, source quotation or declared preference is promoted to approval.
"""
from pathlib import Path

from .architecture_assessment import analyze as assess_document
from .design_contracts import BRIEF, OPTIONS, check_brief, check_options
from .model import ID, SHA, STR, arr, canonical, digest, fail, obj, read_json, validate
from .store import atomic_json
from .assurance import SCOPE_NOTICE
from .i18n import tr

CLASSIFICATIONS = {'synthetic', 'internal', 'restricted'}
MAX_REQUEST_BYTES = 2 * 1024 * 1024

CRITERION_LINK = obj({
    'criterion_id': ID,
    'importance': {'enum': ['mandatory', 'tradeoff']},
    'requirement_ids': arr(ID, 1),
    'control_ids': arr(ID, 1),
    'owner': STR,
    'question': STR,
})
EVIDENCE_BINDING = obj({
    'option_id': ID,
    'criterion_id': ID,
    'claim_ids': arr(ID),
    'rationale': STR,
    'assumptions': arr(STR),
    'verification_plan': STR,
})
REQUEST = obj({
    'schema': {'const': 'architecture-decision-evaluation/0.1'},
    'id': ID,
    'title': STR,
    'classification': {'enum': sorted(CLASSIFICATIONS)},
    'assessment_sha256': SHA,
    'brief': BRIEF,
    'options': OPTIONS,
    'criterion_links': arr(CRITERION_LINK, 1),
    'evidence_bindings': arr(EVIDENCE_BINDING),
})


def _fact_key(item):
    return (item['subject'], item['attribute'], tuple(sorted(item['scope'].items())))


def _index(items):
    return {item['id']: item for item in items}


def validate_request(value, assessment):
    """Fail closed for unrelated citations, dangling IDs and non-pinned inputs."""
    validate(value, REQUEST)
    if value['classification'] != assessment['classification']:
        fail('DECISION_CLASSIFICATION', 'Decision classification must match its source assessment')
    if value['assessment_sha256'] != assessment['assessment_sha256']:
        fail('DECISION_STALE_SOURCE', 'Source assessment changed: explicitly requalify the decision')
    check_brief(value['brief'])
    check_options(value['options'], value['brief'])
    criteria = _index(value['options']['criteria'])
    options = _index(value['options']['alternatives'])
    claims = _index(assessment['claims'])
    controls = _index(assessment['controls'])
    requirements = _index(value['brief']['requirements'])
    links = value['criterion_links']
    link_ids = [row['criterion_id'] for row in links]
    if len(set(link_ids)) != len(link_ids) or set(link_ids) != set(criteria):
        fail('DECISION_CRITERIA', 'Every common comparison criterion requires one unique control link')
    if len(value['evidence_bindings']) > len(criteria) * len(options):
        fail('DECISION_LIMIT', 'Too many evidence bindings')
    for link in links:
        reqids = link['requirement_ids']
        if len(set(reqids)) != len(reqids) or any(x not in requirements for x in reqids):
            fail('DECISION_REFERENCE', 'Unknown or duplicated requirement on criterion')
        ids = link['control_ids']
        if len(set(ids)) != len(ids) or any(x not in controls for x in ids):
            fail('DECISION_REFERENCE', 'Unknown or duplicated architecture control')
    pairs = set()
    by_link = {r['criterion_id']: r for r in links}
    for binding in value['evidence_bindings']:
        pair = (binding['option_id'], binding['criterion_id'])
        if pair in pairs or pair[0] not in options or pair[1] not in criteria:
            fail('DECISION_REFERENCE', 'Unknown or duplicate option/criterion binding')
        pairs.add(pair)
        if len(set(binding['claim_ids'])) != len(binding['claim_ids']) or any(x not in claims for x in binding['claim_ids']):
            fail('DECISION_REFERENCE', 'Unknown or duplicate claim ID')
        linked_controls = [controls[cid] for cid in by_link[pair[1]]['control_ids']]
        expected = {_fact_key(f['fact']) for c in linked_controls for f in c['facts']}
        if any(_fact_key(claims[cid]) not in expected for cid in binding['claim_ids']):
            fail('DECISION_UNRELATED_EVIDENCE', 'Claim scope and subject must match the criterion-controlled fact')
    return value


def evaluate(request, source, assessment_input, rulebook=None, context=None, stress=None, dependencies=None,
             organization_pack=None, organization_context=None, organization_source_root=None, semantic_bridge=None, technical_warrants=None,
             knowledge=None, style=None):
    """Recalculate slide quotes from original PPTX, never trust cached result JSON."""
    if (rulebook is None) != (context is None):
        fail('CONTEXT_PAIR', 'Context and rulebook are required together')
    if (organization_pack is None) != (organization_context is None):
        fail('ORG_PAIR', 'Organization pack and project context are required together')
    assessment = assess_document(assessment_input, source)
    validate_request(request, assessment)
    controls = _index(assessment['controls'])
    claims = _index(assessment['claims'])
    bindings = {(x['option_id'], x['criterion_id']): x for x in request['evidence_bindings']}
    links = {x['criterion_id']: x for x in request['criterion_links']}
    conflicts = set(cid for div in assessment['divergences'] for cid in div['claim_ids'])
    results = []
    risks = []
    for option in request['options']['alternatives']:
        assessments = {x['criterion_id']: x for x in option['assessments']}
        for criterion in request['options']['criteria']:
            cid = criterion['id']
            declared = assessments[cid]
            link = links[cid]
            related = [controls[x] for x in link['control_ids']]
            binding = bindings.get((option['id'], cid))
            claim_ids = binding['claim_ids'] if binding else []
            cited = [claims[x] for x in claim_ids]
            required = {_fact_key(f['fact']) for c in related for f in c['facts']}
            present = {_fact_key(x) for x in cited}
            if binding is None:
                evidence_status = 'JUSTIFICATION_MISSING'
            elif not claim_ids or not required.issubset(present):
                evidence_status = 'EVIDENCE_GAP'
            elif any(x['source_status'] != 'QUOTE_PRESENT' for x in cited):
                evidence_status = 'SOURCE_UNVERIFIED'
            elif any(x in conflicts for x in claim_ids) or any(c['status'] == 'CONFLICTING_DECLARATIONS' for c in related):
                evidence_status = 'DIVERGENT_DECLARATIONS'
            elif any(c['status'] != 'EVIDENCE_PRESENT_REVIEW_REQUIRED' for c in related):
                evidence_status = 'CONTROL_EVIDENCE_GAP'
            else:
                evidence_status = 'DECLARATIONS_SOURCED_INTERPRETATION_REQUIRED'
            if link['importance'] == 'mandatory' and declared['assessment'] == 'unfavorable':
                judgement = 'POTENTIAL_MANDATORY_CONFLICT'
            elif declared['assessment'] == 'uncertain':
                judgement = 'DECLARED_UNCERTAINTY'
            else:
                judgement = 'HUMAN_QUALIFICATION_REQUIRED'
            row = {'option_id': option['id'], 'criterion_id': cid, 'importance': link['importance'],
                   'owner': link['owner'], 'declared_assessment': declared['assessment'],
                   'declared_rationale': declared['rationale'], 'evidence_status': evidence_status,
                   'architectural_judgement': judgement, 'claim_ids': claim_ids,
                   'control_ids': link['control_ids'], 'control_statuses': {c['id']: c['status'] for c in related},
                   'verification_plan': binding['verification_plan'] if binding else None,
                   'binding_rationale': binding['rationale'] if binding else None,
                   'assumptions': binding['assumptions'] if binding else [],
                   'semantic_validity': 'NOT_VERIFIED', 'human_decision_required': True}
            results.append(row)
            if evidence_status != 'DECLARATIONS_SOURCED_INTERPRETATION_REQUIRED' or judgement != 'HUMAN_QUALIFICATION_REQUIRED':
                risks.append({'option_id': option['id'], 'criterion_id': cid, 'owner': link['owner'],
                              'importance': link['importance'], 'issue': judgement if judgement == 'POTENTIAL_MANDATORY_CONFLICT' else evidence_status if evidence_status != 'DECLARATIONS_SOURCED_INTERPRETATION_REQUIRED' else judgement,
                              'verification_plan': row['verification_plan'] or 'Reviewer must provide an explicit plan'})
    comparisons = []
    for criterion in request['options']['criteria']:
        values = {row['option_id']: row['declared_assessment'] for row in results if row['criterion_id'] == criterion['id']}
        if len(set(values.values())) > 1:
            comparisons.append({'criterion_id': criterion['id'], 'declared_values': values,
                                'interpretation': 'DECLARED_TRADEOFF_REQUIRES_HUMAN_EVALUATION'})
    covered_requirements = {reqid for link in links.values() for reqid in link['requirement_ids']}
    unmapped_requirements = [r['id'] for r in request['brief']['requirements']
                             if r['id'] not in covered_requirements]
    covered_controls = {control_id for link in links.values() for control_id in link['control_ids']}
    unmapped_controls = [{'id': c['id'], 'priority': c['priority'], 'status': c['status']}
                         for c in assessment['controls'] if c['id'] not in covered_controls]
    selected = request['options']['proposed_option']
    requires_revision = (not selected or bool(unmapped_requirements) or assessment['status'] == 'REVISION_REQUIRED'
                         or any(c['priority'] in {'P0', 'P1'} for c in unmapped_controls)
                         or any(x['evidence_status'] != 'DECLARATIONS_SOURCED_INTERPRETATION_REQUIRED'
                            or x['architectural_judgement'] != 'HUMAN_QUALIFICATION_REQUIRED'
                            for x in results))
    result = {'schema': 'architecture-decision-evaluation-result/0.1',
            'id': request['id'], 'title': request['title'], 'classification': request['classification'],
            'source': {'sha256': assessment['source']['sha256'],
                       'assessment_sha256': assessment['assessment_sha256'],
                       'assessment_result_sha256': digest(assessment),
                       'engine_version': assessment['engine_version']},
            'request_sha256': digest(request), 'brief_sha256': digest(request['brief']),
            'options_sha256': digest(request['options']), 'candidate': selected,
            'status': 'REVISION_REQUIRED' if requires_revision else 'HUMAN_REVIEW_REQUIRED',
            'source_review_status': assessment['status'],
            'matrix': results, 'risks': risks, 'differentiators': comparisons,
            'unmapped_controls': unmapped_controls,
            'unmapped_requirements': unmapped_requirements,
            'criteria': [dict(x, description=next(c['description'] for c in request['options']['criteria'] if c['id'] == x['criterion_id']))
                         for x in request['criterion_links']],
            'source_references': {c['id']: c['references'] for c in assessment['controls']},
            'revisit_when': request['options']['revisit_when'],
            'consequences': request['options']['consequences'],
            'human_approval': 'NOT_RECORDED', 'architectural_validity': 'NOT_DECIDED',
            'method': 'DOCUMENT_EVIDENCE_TO_DECISION_MATRIX', 'automated_ranking': False, 'llm': 'DISABLED'}
    from .facets import load as _load_facets, collect_facets as _collect
    result['facets'] = _load_facets().report(_collect(assessment=assessment_input, org_context=organization_context,
                                                      org_pack=organization_pack, rulebook=rulebook, context=context,
                                                      warrants=technical_warrants))
    if style is not None:
        # Reference controls from ingested knowledge: what the dossier does NOT ask.
        from .knowledge import load_index, reference_control_coverage
        from .facets import load as load_facets
        from .styles import load_style
        style_doc = style if isinstance(style, dict) else load_style(style)
        index = knowledge if knowledge is not None and hasattr(knowledge, 'controls_for_style') else load_index(knowledge)
        coverage = reference_control_coverage(index, style_doc['style'], assessment['controls'], load_facets())
        coverage['declared_style'] = style_doc
        if not coverage['rows']:
            fail('STYLE_UNKNOWN', 'No reference control is known for integration style ' + str(style_doc['style']))
        result['reference_controls'] = coverage
        if coverage['summary']['not_addressed_p0_p1']:
            result['status'] = 'REVISION_REQUIRED'
        result['method'] += '+REFERENCE_CONTROL_COVERAGE'
    if rulebook is not None:
        from .context_rules import qualify
        qualification = qualify(rulebook, context, request, assessment)
        result['contextual_rules'] = qualification
        for row in result['matrix']:
            rule_rows = [r for r in qualification['matrix'] if r['option_id'] == row['option_id']
                         and row['criterion_id'] in r['criterion_ids']]
            row['contextual_rule_ids'] = [r['rule_id'] for r in rule_rows]
            row['contextual_applicability'] = {r['rule_id']: r['applicability'] for r in rule_rows}
        if qualification['status'] == 'REVISION_REQUIRED':
            result['status'] = 'REVISION_REQUIRED'
        result['method'] += '+CONTEXT_SCOPED_RULES'
    if organization_pack is not None:
        from .organization_governance import evaluate as evaluate_org
        org = evaluate_org(organization_pack, organization_context, request, assessment, organization_source_root)
        result['organization_governance'] = org
        if org['status'] == 'REVISION_REQUIRED':
            result['status'] = 'REVISION_REQUIRED'
        result['method'] += '+ORGANIZATION_DECLARED_RULES_AND_ADRS'
    if semantic_bridge is not None:
        from .semantic_challenges import analyze as check_semantics
        result['semantic_challenges'] = check_semantics(semantic_bridge, request, result)
        result['method'] += '+EXPLICIT_SEMANTIC_CHALLENGES'
    if technical_warrants is not None:
        from .technical_warrants import analyze as check_technical
        result['technical_warrants'] = check_technical(technical_warrants, request, result)
        result['method'] += '+TYPED_TECHNICAL_REQUIREMENT_CROSSCHECK'
    if stress is not None:
        from .decision_stress import evaluate as evaluate_stress
        result['stress_analysis'] = evaluate_stress(stress, request, result)
        result['method'] += '+DECLARED_STRESS_SCENARIOS'
        # The original decision verdict is unchanged by hypothetical scenarios.
    if dependencies is not None:
        from .criterion_dependencies import evaluate as evaluate_dependencies
        result['dependency_analysis'] = evaluate_dependencies(dependencies, request, result)
        result['method'] += '+EXPLICIT_CRITERION_DEPENDENCIES'
    _separate_declared_from_deduced(result)
    return result


_ENGINE_FINDING = {'JUSTIFICATION_MISSING': 'EVIDENCE_GAP', 'EVIDENCE_GAP': 'EVIDENCE_GAP', 'CONTROL_EVIDENCE_GAP': 'EVIDENCE_GAP',
                   'SOURCE_UNVERIFIED': 'SOURCE_UNVERIFIED', 'DIVERGENT_DECLARATIONS': 'DIVERGENT_DECLARATIONS',
                   'DECLARATIONS_SOURCED_INTERPRETATION_REQUIRED': 'NONE'}


def _separate_declared_from_deduced(result):
    """v1.19 — two columns: what the author declared vs what the engine computed; a discriminating verdict.

    `status` keeps its historical meaning for compatibility. `verdict` discriminates:
    MANDATORY_CONFLICT (declared or deduced on a mandatory criterion/policy), OPEN_POINTS_ONLY
    (uncertainties, gaps, unaddressed reference controls) or NO_FINDING. `uncertain` ratings are
    open points, not risks. A conditional opinion per option is derived from the findings by rules.
    """
    findings, open_points, declared_conflicts = [], [], []
    mandatory_criteria = {c['criterion_id'] for c in result['criteria'] if c['importance'] == 'mandatory'}
    for row in result['matrix']:
        row['declared_rating'] = row['declared_assessment']
        row['engine_finding'] = _ENGINE_FINDING.get(row['evidence_status'], 'NONE')
        if row['engine_finding'] != 'NONE':
            findings.append({'option_id': row['option_id'], 'criterion_id': row['criterion_id'], 'kind': row['engine_finding'],
                             'mandatory': row['criterion_id'] in mandatory_criteria, 'module': 'evidence',
                             'detail': 'Controls: ' + ', '.join(f"{k}={v}" for k, v in row['control_statuses'].items())})
        if row['declared_assessment'] == 'uncertain':
            open_points.append({'option_id': row['option_id'], 'criterion_id': row['criterion_id'], 'kind': 'DECLARED_UNCERTAINTY',
                                'owner': row['owner'], 'detail': row['declared_rationale']})
        if row['architectural_judgement'] == 'POTENTIAL_MANDATORY_CONFLICT':
            declared_conflicts.append({'option_id': row['option_id'], 'criterion_id': row['criterion_id'],
                                       'kind': 'DECLARED_UNFAVORABLE_ON_MANDATORY', 'detail': row['declared_rationale']})
    for rid in result['unmapped_requirements']:
        findings.append({'option_id': None, 'criterion_id': None, 'kind': 'UNMAPPED_REQUIREMENT', 'mandatory': True,
                         'module': 'decision', 'detail': rid})
    for control in result['unmapped_controls']:
        findings.append({'option_id': None, 'criterion_id': None, 'kind': 'UNMAPPED_CONTROL',
                         'mandatory': control['priority'] in ('P0', 'P1'), 'module': 'decision', 'detail': control['id']})
    if 'reference_controls' in result:
        for row in result['reference_controls']['rows']:
            if row['status'] != 'ADDRESSED':
                open_points.append({'option_id': None, 'criterion_id': None, 'kind': 'REFERENCE_CONTROL_NOT_ADDRESSED',
                                    'owner': 'ARCHITECT', 'detail': row['reference_control_id'] + ' (' + row['priority'] + ') — ' + row['question']})
    org = result.get('organization_governance')
    if org:
        for row in org['matrix']:
            if row['finding'] == 'POTENTIAL_VIOLATION_REVIEW_REQUIRED':
                findings.append({'option_id': row['option_id'], 'criterion_id': None, 'kind': 'DECLARED_POLICY_VIOLATION',
                                 'mandatory': row['severity'] == 'mandatory', 'module': 'organization',
                                 'detail': row['policy_id'] + ' (' + row['document_support'] + ')'})
            elif row['finding'] in ('APPLICABILITY_UNDETERMINED', 'NOT_EVALUATED') and row['severity'] == 'mandatory' and row['lifecycle'] == 'ACTIVE_DECLARED':
                open_points.append({'option_id': row['option_id'], 'criterion_id': None, 'kind': 'POLICY_' + row['finding'],
                                    'owner': row['owner'], 'detail': row['policy_id']})
            if row.get('document_support', '').startswith('DOCUMENT_CONTRADICTS') and row['finding'] not in ('NOT_APPLICABLE', 'NOT_ENFORCEABLE'):
                findings.append({'option_id': row['option_id'], 'criterion_id': None, 'kind': 'DOCUMENT_CONTRADICTS_POLICY',
                                 'mandatory': row['severity'] == 'mandatory', 'module': 'organization',
                                 'detail': row['policy_id'] + ' vs ' + ', '.join(row['document_claim_ids_for_facet'])})
            if row.get('declaration_without_source') and row['finding'] == 'DECLARED_ALIGNMENT_NOT_APPROVAL':
                open_points.append({'option_id': row['option_id'], 'criterion_id': None, 'kind': 'DESIGN_DECLARATION_WITHOUT_SOURCE',
                                    'owner': row['owner'], 'detail': row['policy_id'] + ': declared alignment without documentary fact'})
        for conflict in org['conflicting_obligations']:
            findings.append({'option_id': conflict['option_id'], 'criterion_id': None, 'kind': 'POLICY_CONFLICT', 'mandatory': True,
                             'module': 'organization', 'detail': ' vs '.join(conflict['policy_ids']) + ' on ' + conflict['facet']})
    tech = result.get('technical_warrants')
    if tech:
        for row in tech['findings']:
            if row['comparison'] == 'DECLARED_REQUIREMENT_TENSION':
                findings.append({'option_id': row['option_id'], 'criterion_id': row['criterion_id'], 'kind': 'TECHNICAL_TENSION',
                                 'mandatory': row['criterion_id'] in mandatory_criteria, 'module': 'technical',
                                 'detail': f"{row['attribute']} {row['operator']} {row['expected']} {row['unit']} vs {row['observed']}"})
            elif row['comparison'] == 'UNRESOLVED_DESIGN_FACT':
                open_points.append({'option_id': row['option_id'], 'criterion_id': row['criterion_id'], 'kind': 'UNRESOLVED_TECHNICAL_FACT',
                                    'owner': row['owner'], 'detail': row['attribute']})
    sem = result.get('semantic_challenges')
    if sem:
        for signal in sem['signals']:
            if signal['severity'] == 'POTENTIAL_CONTRADICTION':
                findings.append({'option_id': signal['option_id'], 'criterion_id': signal['criterion_id'], 'kind': 'SEMANTIC_CONTRADICTION',
                                 'mandatory': True, 'module': 'semantic', 'detail': signal['signal'] + ' ' + ', '.join(signal['policy_ids'])})
    deduced_blocking = [f for f in findings if f['mandatory'] and f['kind'] in (
        'DECLARED_POLICY_VIOLATION', 'POLICY_CONFLICT', 'TECHNICAL_TENSION', 'DIVERGENT_DECLARATIONS', 'SEMANTIC_CONTRADICTION',
        'DOCUMENT_CONTRADICTS_POLICY', 'UNMAPPED_REQUIREMENT')]
    blocking = declared_conflicts or deduced_blocking
    verdict = 'MANDATORY_CONFLICT' if blocking else 'OPEN_POINTS_ONLY' if (findings or open_points) else 'NO_FINDING'
    result['declared_conflicts'] = declared_conflicts
    result['findings'] = findings
    result['open_points'] = open_points
    result['verdict'] = verdict
    result['verdict_basis'] = ('declared_and_deduced' if declared_conflicts and deduced_blocking
                               else 'declared_only' if declared_conflicts else 'deduced_only' if deduced_blocking else 'none')
    result['conditional_opinion'] = _conditional_opinions(result, findings, open_points, declared_conflicts)


def _conditional_opinions(result, findings, open_points, declared_conflicts):
    """Rule-generated, per-option conditional statement — no score, no ranking, no approval."""
    opinions = []
    for option in sorted({row['option_id'] for row in result['matrix']}):
        blocked = [f for f in findings if f['option_id'] in (option, None) and f['mandatory'] and f['kind'] in (
            'DECLARED_POLICY_VIOLATION', 'POLICY_CONFLICT', 'TECHNICAL_TENSION', 'DIVERGENT_DECLARATIONS', 'SEMANTIC_CONTRADICTION',
            'DOCUMENT_CONTRADICTS_POLICY', 'UNMAPPED_REQUIREMENT')]
        declared = [d for d in declared_conflicts if d['option_id'] == option]
        gaps = [f for f in findings if f['option_id'] in (option, None) and f['kind'] in ('EVIDENCE_GAP', 'SOURCE_UNVERIFIED', 'UNMAPPED_CONTROL')]
        points = [p for p in open_points if p['option_id'] in (option, None)]
        if blocked or declared:
            state = 'BLOCKED_UNTIL_RESOLVED'
            statement = ('Blocked until these points are resolved (computed finding, not an architecture opinion): ' + '; '.join(sorted({f['kind'] + ' ' + f['detail'] for f in blocked} | {d['kind'] + ' ' + d['criterion_id'] for d in declared}))
                         + '. Resolve each point or document an authenticated exception.')
        elif gaps or points:
            state = 'ACCEPTABLE_IF'
            statement = ('Investigation required before the board: ' + '; '.join(sorted({f['kind'] + ' ' + f['detail'] for f in gaps} | {p['kind'] + ' ' + p['detail'][:80] for p in points}))
                         + ' are investigated with their owners.')
        else:
            state = 'NO_ENGINE_OBJECTION'
            statement = 'No computed objection; architectural validity remains to be judged by the board.'
        opinions.append({'option_id': option, 'state': state, 'blocked_by': [f['kind'] + ': ' + f['detail'] for f in blocked] + [d['kind'] + ': ' + d['criterion_id'] for d in declared],
                         'acceptable_if': [f['kind'] + ': ' + f['detail'] for f in gaps], 'to_verify': [p['kind'] + ': ' + p['detail'] for p in points],
                         'statement': statement, 'method': 'RULES_OVER_FINDINGS_NO_SCORE', 'human_approval': 'NOT_RECORDED'})
    return opinions


def _safe(value):
    return str(value).replace('\r', ' ').replace('\n', ' ').replace('|', '\\|')


def render(result):
    lines = [tr('# IAF — Architecture dossier review: {title}').format(title=_safe(result['title'])), '', tr(SCOPE_NOTICE), '',
             (tr('Documentary status: **{status}** · Verdict: **{verdict}** ({basis}). Candidate proposed by the author: **{candidate}**.')
              if result['candidate'] else
              tr('Documentary status: **{status}** · Verdict: **{verdict}** ({basis}). No candidate proposed by the author.')).format(
                 status=result['status'], verdict=result.get('verdict', 'n/a'), basis=_safe(result.get('verdict_basis', '')),
                 candidate=_safe(result['candidate'])),
             tr('No algorithmic preference, approval or implicit semantic validation. The “declared” columns come from the author; “deduced” comes from the engine.'), '',
             tr('Source SHA-256: `{sha}`').format(sha=result['source']['sha256']),
             tr('Source review SHA-256: `{sha}`').format(sha=result['source']['assessment_result_sha256']),
             tr('Decision input SHA-256: `{sha}`').format(sha=result['request_sha256']), '',
             tr('## Common criteria matrix'), '',
             tr('| Option | Criterion | Importance | Declared (author) | Deduced (engine) | Evidence state | Judgement to investigate |'),
             '|---|---|---|---|---|---|---|']
    for row in result['matrix']:
        lines.append('| ' + ' | '.join(_safe(row.get(x, '')) for x in ('option_id', 'criterion_id', 'importance',
                         'declared_assessment', 'engine_finding', 'evidence_status', 'architectural_judgement')) + ' |')
    if 'conditional_opinion' in result:
        lines += ['', tr('## Conditional opinion per option (rules over findings, no score)'), '']
        for op in result['conditional_opinion']:
            lines.append(f"- **{_safe(op['option_id'])}** — `{op['state']}` : {_safe(op['statement'])}")
        lines += ['', tr('## Findings deduced by the engine'), '']
        if not result['findings']:
            lines.append(tr('No deduced finding. This is not a validation.'))
        for f in result['findings']:
            lines.append(f"- `{f['kind']}`{tr(' (mandatory)') if f['mandatory'] else ''} — {_safe(f['option_id'] or 'dossier')}"
                         f"{'/' + _safe(f['criterion_id']) if f['criterion_id'] else ''} : {_safe(f['detail'])} [{f['module']}]")
        lines += ['', tr('## Open points (declared uncertainties, questions not asked)'), '']
        if not result['open_points']:
            lines.append(tr('No declared open point.'))
        for p in result['open_points']:
            lines.append(f"- `{p['kind']}` — {_safe(p['option_id'] or 'dossier')}{'/' + _safe(p['criterion_id']) if p['criterion_id'] else ''} : {_safe(p['detail'])} "
                         + tr('(owner: {owner})').format(owner=_safe(p['owner'])))
    lines += ['', tr('## Expected justifications and qualifications'), '']
    for row in result['matrix']:
        lines += [f"### {_safe(row['option_id'])} / {_safe(row['criterion_id'])}",
                  tr('Declaration: {value}').format(value=_safe(row['declared_rationale'])),
                  tr('Linked claims: {items}').format(items=', '.join(row['claim_ids'])) if row['claim_ids']
                  else tr('Linked claims: none'),
                  tr('Controls: {items}').format(items=', '.join(_safe(x) + '=' + _safe(y) for x,y in row['control_statuses'].items())),
                  tr('Justification: {value}').format(value=_safe(row['binding_rationale'] or tr('MISSING'))),
                  tr('Verification plan: {value}').format(value=_safe(row['verification_plan'] or tr('To be specified'))),
                  tr('Assumptions: {items}').format(items='; '.join(map(_safe, row['assumptions']))) if row['assumptions']
                  else tr('Assumptions: None declared'), '']
    lines += [tr('## Need requirements not linked to criteria'), '']
    if not result['unmapped_requirements']:
        lines.append(tr('All declared requirements of the need are linked to a review criterion.'))
    else:
        lines += ['- ' + _safe(x) for x in result['unmapped_requirements']]
    lines += ['', tr('## Document controls not linked to criteria'), '']
    if not result['unmapped_controls']:
        lines.append(tr('All document controls are linked to a comparison criterion.'))
    else:
        for control in result['unmapped_controls']:
            lines.append('- ' + _safe(control['id']) + ' : ' + _safe(control['priority']) + ' / ' + _safe(control['status']))
    lines += ['', tr('## Declared differences between alternatives'), '']
    if not result['differentiators']:
        lines.append(tr('No declared rating difference; this does not demonstrate equivalence.'))
    for row in result['differentiators']:
        lines.append('- **' + _safe(row['criterion_id']) + '** : '
                     + '; '.join(_safe(k) + '=' + _safe(v) for k, v in row['declared_values'].items()))
    lines += ['', tr('## Risks and reservations for arbitration'), '']
    for row in result['risks']:
        lines.append('- **' + _safe(row['option_id']) + '/' + _safe(row['criterion_id']) + '** — '
                     + _safe(row['issue']) + tr('; owner: {owner}').format(owner=_safe(row['owner'])))
    if not result['risks']:
        lines.append(tr('No documentary reservation deduced from the declared values; an architecture review is still required.'))
    lines += ['', tr('## References and their limits'), '']
    for criterion in result['criteria']:
        lines.append('### ' + _safe(criterion['criterion_id']) + ' — ' + _safe(criterion['question']))
        for control_id in criterion['control_ids']:
            for ref in result['source_references'][control_id]:
                lines.append(tr('- {title} — {url}; authors: {authors}; version: {version}; locator: {locator}; relationship: {relationship}; '
                                'check: {checked} ({access}); interpretation: {interpretation}; limits: {limits}').format(
                    title=_safe(ref['title']), url=_safe(ref['url']), authors=', '.join(map(_safe, ref['authors'])),
                    version=_safe(ref['source_version']), locator=_safe(ref['locator']), relationship=_safe(ref['relationship']),
                    checked=_safe(ref['checked_on'] or tr('not rechecked')), access=_safe(ref['access_status']),
                    interpretation=_safe(ref['interpretation']), limits=_safe(ref['reuse_limit'])))
    if result.get('facets') and result['facets']['rows']:
        from .facets import render_report as render_facets
        lines += ['', '---', '', render_facets(result['facets'])]
    if 'reference_controls' in result:
        from .knowledge import render_coverage
        lines += ['', '---', '', render_coverage(result['reference_controls'])]
    if 'contextual_rules' in result:
        from .context_rules import render as contextual_render
        lines += ['', '---', '', contextual_render(result['contextual_rules']), '']
    if 'organization_governance' in result:
        from .organization_governance import render as render_org
        lines += ['', '---', '', render_org(result['organization_governance']), '']
    if 'semantic_challenges' in result:
        from .semantic_challenges import render as render_semantics
        lines += ['', '---', '', render_semantics(result['semantic_challenges']), '']
    if 'technical_warrants' in result:
        from .technical_warrants import render as render_technical
        lines += ['', '---', '', render_technical(result['technical_warrants']), '']
    if 'stress_analysis' in result:
        from .decision_stress import render as render_stress
        lines += ['', '---', '', render_stress(result['stress_analysis']), '']
    if 'dependency_analysis' in result:
        from .criterion_dependencies import render as render_dependencies
        lines += ['', '---', '', render_dependencies(result['dependency_analysis']), '']
    lines += ['', tr('## Human arbitration'), '',
              tr('Distinguish presence evidence, pattern relevance, accepted risks and recorded decision.'),
              tr('Revisit if: {items}').format(items='; '.join(map(_safe, result['revisit_when']))), '']
    return '\n'.join(lines)


def run(file, source, assessment_file, output, rulebook_file=None, context_file=None, stress_file=None, dependencies_file=None, design_details_file=None,
        organization_pack_file=None, organization_context_file=None, organization_source_root=None, semantic_bridge_file=None, technical_warrants_file=None,
        knowledge_dirs=None, style=None, calm_export=False):
    path = Path(file)
    assessed = Path(assessment_file)
    if (not path.is_file() or path.stat().st_size > MAX_REQUEST_BYTES
            or not assessed.is_file() or assessed.stat().st_size > MAX_REQUEST_BYTES):
        fail('DECISION_LIMIT', 'Missing or oversized review/assessment JSON (max 2 MiB each)')
    if bool(rulebook_file) != bool(context_file):
        fail('CONTEXT_PAIR', 'Context and rulebook must be supplied together')
    if bool(organization_pack_file) != bool(organization_context_file):
        fail('ORG_PAIR', 'Organization pack and organization context must be supplied together')
    if organization_source_root and not organization_pack_file:
        fail('ORG_PAIR', 'Source root cannot be supplied without an organization pack')
    data = read_json(path)
    assessment_input = read_json(assessed)
    if rulebook_file:
        from .context_rules import read_input
        book, context = read_input(rulebook_file), read_input(context_file)
    else:
        book, context = None, None
    if stress_file:
        stress_path = Path(stress_file)
        if not stress_path.is_file() or stress_path.stat().st_size > MAX_REQUEST_BYTES:
            fail('STRESS_LIMIT', 'Missing or oversized stress JSON (max 2 MiB)')
        stress = read_json(stress_path)
    else:
        stress = None
    if dependencies_file:
        dep_path = Path(dependencies_file)
        if not dep_path.is_file() or dep_path.stat().st_size > MAX_REQUEST_BYTES:
            fail('DEPENDENCIES_LIMIT', 'Missing or oversized dependency JSON (max 2 MiB)')
        dependencies = read_json(dep_path)
    else:
        dependencies = None
    org_pack, org_context, org_root = None, None, None
    if organization_pack_file:
        from .organization_governance import read_input as read_org
        org_pack = read_org(organization_pack_file)
        org_context = read_org(organization_context_file)
        org_root = Path(organization_source_root) if organization_source_root else Path(organization_pack_file).parent
    if semantic_bridge_file and not organization_pack_file:
        fail('SEMANTIC_GOVERNANCE', 'A semantic bridge requires an organization pack and context')
    if semantic_bridge_file:
        from .semantic_challenges import read_bridge
        semantic_bridge = read_bridge(semantic_bridge_file)
    else:
        semantic_bridge = None
    if technical_warrants_file:
        from .technical_warrants import read_warrants
        technical_warrants = read_warrants(technical_warrants_file)
    else:
        technical_warrants = None
    if knowledge_dirs and not style:
        fail('STYLE_REQUIRED', 'Knowledge directories require --style to select reference controls')
    result = evaluate(data, source, assessment_input, book, context, stress, dependencies,
                      org_pack, org_context, org_root, semantic_bridge, technical_warrants,
                      knowledge=list(knowledge_dirs or []) if style else None, style=style)
    dossier = None
    if design_details_file:
        details_path = Path(design_details_file)
        if not details_path.is_file() or details_path.stat().st_size > MAX_REQUEST_BYTES:
            fail('DOSSIER_LIMIT', 'Missing or oversized design-details JSON (max 2 MiB)')
        from .design_dossier import build as build_dossier
        dossier = build_dossier(read_json(details_path), data, result)
    target = Path(output)
    if target.exists():
        fail('OUTPUT_EXISTS', 'Decision review output directory already exists')
    # Restricted facts should not accidentally become source-controlled review outputs.
    if result['classification'] != 'synthetic' and any((parent / '.git').exists() for parent in [target.resolve(), *target.resolve().parents]):
        fail('DECISION_RESTRICTED_GIT', 'Do not output internal/restricted reviews inside a Git checkout')
    target.mkdir(parents=True)
    atomic_json(target / 'result.json', result)
    if 'reference_controls' in result:
        from .knowledge import render_coverage
        (target / 'REFERENCE-CONTROLS.md').write_text(render_coverage(result['reference_controls']), encoding='utf-8', newline='\n')
    if 'contextual_rules' in result:
        from .context_rules import render as contextual_render
        (target / 'CONTEXTUAL-RULES.md').write_text(contextual_render(result['contextual_rules']) + '\n', encoding='utf-8', newline='\n')
    if 'organization_governance' in result:
        from .organization_governance import render as render_org
        (target / 'ORGANIZATION-GOVERNANCE.md').write_text(
            render_org(result['organization_governance']) + '\n', encoding='utf-8', newline='\n')
    if 'semantic_challenges' in result:
        from .semantic_challenges import render as render_semantics
        (target / 'SEMANTIC-CHALLENGES.md').write_text(render_semantics(result['semantic_challenges']) + '\n', encoding='utf-8', newline='\n')
    if 'technical_warrants' in result:
        from .technical_warrants import render as render_technical
        (target / 'TECHNICAL-WARRANTS.md').write_text(render_technical(result['technical_warrants']) + '\n', encoding='utf-8', newline='\n')
    if 'stress_analysis' in result:
        from .decision_stress import render as render_stress
        (target / 'STRESS-REVIEW.md').write_text(render_stress(result['stress_analysis']) + '\n', encoding='utf-8', newline='\n')
    if 'dependency_analysis' in result:
        from .criterion_dependencies import render as render_dependencies
        (target / 'DEPENDENCY-REVIEW.md').write_text(render_dependencies(result['dependency_analysis']) + '\n', encoding='utf-8', newline='\n')
    from .criterion_dependencies import render_design_annex
    (target / 'ARCHITECTURE-DESIGN-ANNEX.md').write_text(render_design_annex(result) + '\n', encoding='utf-8', newline='\n')
    if dossier is not None:
        from .design_dossier import render_hld, render_dd, render_coverage
        atomic_json(target / 'DESIGN-DOSSIER.json', dossier)
        (target / 'HLD-DRAFT.md').write_text(render_hld(dossier), encoding='utf-8', newline='\n')
        (target / 'DETAILED-DESIGN-DRAFT.md').write_text(render_dd(dossier), encoding='utf-8', newline='\n')
        (target / 'DESIGN-COVERAGE.md').write_text(render_coverage(dossier), encoding='utf-8', newline='\n')
    (target / 'DECISION-REVIEW.md').write_text(render(result) + '\n', encoding='utf-8', newline='\n')
    from .review_outputs import render_madr, calm_projection
    (target / 'ADR-DRAFT.md').write_text(render_madr(data, result) + '\n', encoding='utf-8', newline='\n')
    if calm_export:
        atomic_json(target / 'CALM-REVIEW.json', calm_projection(data, result))
    return {'output': str(target), 'status': result['status'], 'candidate': result['candidate'],
            'matrix_rows': len(result['matrix']), 'risks': len(result['risks']),
            'reference_controls_not_addressed': (result['reference_controls']['summary']['not_addressed']
                                                 if 'reference_controls' in result else None),
            'human_approval': result['human_approval'],
            'design_dossier_status': dossier['status'] if dossier is not None else 'NOT_REQUESTED',
            'design_open_points': len(dossier['open_points']) if dossier is not None else None}
