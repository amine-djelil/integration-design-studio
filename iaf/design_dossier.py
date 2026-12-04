"""Deterministic HLD/DD drafts from version-pinned, explicitly authored design detail.

This is a documentation and traceability capability, NOT a solution generator.
No missing technical property is filled by inference. Everything remains a
proposal pending an architect's decision, even if every field is populated.
"""
from html import escape as html_escape
from .model import ID, SHA, STR, arr, digest, fail, obj, validate
from .assurance import SCOPE_NOTICE
from .i18n import tr

CLASS = {'enum': ['synthetic', 'internal', 'restricted']}
DECLARED = {'enum': ['declared', 'open', 'not_applicable']}
MODES = {'enum': ['synchronous', 'asynchronous', 'file', 'event', 'unknown']}
DOMAINS = ('security', 'reliability', 'observability', 'performance', 'privacy', 'governance')

COMPONENT = obj({'participant_id': ID, 'name': STR, 'responsibility': STR,
                 'owner': STR, 'boundary': STR})
EXCHANGE = obj({'step_id': ID, 'contract_id': ID, 'mode': MODES,
                'owner': STR, 'source_claim_ids': arr(ID), 'assumptions': arr(STR),
                'acknowledgement': STR, 'error_handling': STR, 'idempotency': STR,
                'security': STR, 'observability': STR},
               ['step_id', 'contract_id', 'mode', 'owner', 'source_claim_ids', 'assumptions'])
CONTRACT_DETAIL = obj({'contract_id': ID, 'owner': STR,
                       'payload_semantics': STR, 'error_semantics': STR,
                       'compatibility': STR, 'verification_plan': STR,
                       'source_claim_ids': arr(ID)},
                      ['contract_id', 'owner', 'verification_plan', 'source_claim_ids'])
CRITERION_DETAIL = obj({'criterion_id': ID, 'owner': STR, 'design_response': STR,
                        'verification_plan': STR, 'source_claim_ids': arr(ID)})
CROSS_CUTTING = obj({'domain': {'enum': list(DOMAINS)}, 'status': DECLARED,
                     'description': STR, 'owner': STR, 'verification_plan': STR,
                     'requirement_ids': arr(ID), 'control_ids': arr(ID),
                     'source_claim_ids': arr(ID)})
REQUEST = obj({
    'schema': {'const': 'architecture-design-details/0.1'},
    'id': ID, 'title': STR, 'classification': CLASS,
    'decision_request_sha256': SHA, 'candidate_option_id': ID,
    'components': arr(COMPONENT), 'exchanges': arr(EXCHANGE),
    'contracts': arr(CONTRACT_DETAIL), 'criterion_responses': arr(CRITERION_DETAIL),
    'cross_cutting': arr(CROSS_CUTTING),
})
MAX_ROWS = 120


def _idx(rows, field):
    result = {}
    for row in rows:
        key = row[field]
        if key in result:
            fail('DOSSIER_DUPLICATE', 'Duplicate ' + field + ': ' + key)
        result[key] = row
    return result


def check(request, decision, review):
    """Cross-reference the draft to EXACTLY the reviewed decision and candidate."""
    validate(request, REQUEST)
    if any(len(str(v)) > 4000 for rows in (request['components'], request['exchanges'],
                                         request['contracts'], request['criterion_responses'],
                                         request['cross_cutting']) for row in rows for v in row.values()):
        fail('DOSSIER_LIMIT', 'Design detail field is too large')
    if sum(map(len, (request['components'], request['exchanges'], request['contracts'],
                         request['criterion_responses'], request['cross_cutting']))) > MAX_ROWS:
        fail('DOSSIER_LIMIT', 'At most 120 authored design details')
    if (review['request_sha256'] != digest(decision)
            or request['decision_request_sha256'] != digest(decision)):
        fail('DOSSIER_STALE', 'Design details do not match the reviewed decision')
    if any(request['classification'] != x['classification']
           for x in (decision, review)):
        fail('DOSSIER_CLASSIFICATION', 'Classification mismatch with reviewed evidence')
    candidate = decision['options']['proposed_option']
    if not candidate or request['candidate_option_id'] != candidate or review['candidate'] != candidate:
        fail('DOSSIER_OPTION', 'Only the exact proposed (not approved) option can be detailed')
    brief = decision['brief']
    participants = _idx(brief['participants'], 'id')
    steps = _idx(brief['steps'], 'id')
    contracts = _idx(brief['contracts'], 'id')
    criteria = _idx(decision['criterion_links'], 'criterion_id')
    requirements = _idx(brief['requirements'], 'id')
    controls = {x for row in decision['criterion_links'] for x in row['control_ids']}
    matrix = [x for x in review['matrix'] if x['option_id'] == candidate]
    all_bound_claims = {claim for x in matrix for claim in x['claim_ids']}
    claims_by_criterion = {x['criterion_id']: set(x['claim_ids']) for x in matrix}
    links_by_criterion = {x['criterion_id']: set(x['control_ids']) for x in decision['criterion_links']}
    for row in request['components']:
        if row['participant_id'] not in participants:
            fail('DOSSIER_REFERENCE', 'Undeclared component participant')
    for row in request['exchanges']:
        step = steps.get(row['step_id'])
        if step is None or row['contract_id'] not in step['contract_ids']:
            fail('DOSSIER_REFERENCE', 'Exchange not present in the design brief')
    for row in request['contracts']:
        if row['contract_id'] not in contracts:
            fail('DOSSIER_REFERENCE', 'Contract not present in the design brief')
    for row in request['criterion_responses']:
        if row['criterion_id'] not in criteria:
            fail('DOSSIER_REFERENCE', 'Criterion not present in the decision review')
    for row in request['cross_cutting']:
        if any(r not in requirements for r in row['requirement_ids']):
            fail('DOSSIER_REFERENCE', 'Cross-cutting requirement not present in the brief')
        if any(c not in controls for c in row['control_ids']):
            fail('DOSSIER_REFERENCE', 'Cross-cutting control not present in the review')
        if len(set(row['requirement_ids'])) != len(row['requirement_ids']) or len(set(row['control_ids'])) != len(row['control_ids']):
            fail('DOSSIER_DUPLICATE', 'Duplicate requirement or control in cross-cutting detail')
    for section, field in ((request['components'], 'participant_id'),
                           (request['exchanges'], 'step_id'),
                           (request['contracts'], 'contract_id'),
                           (request['criterion_responses'], 'criterion_id'),
                           (request['cross_cutting'], 'domain')):
        _idx(section, field)
    for row in request['criterion_responses']:
        if not set(row['source_claim_ids']).issubset(claims_by_criterion.get(row['criterion_id'], set())):
            fail('DOSSIER_UNRELATED_EVIDENCE', 'Criterion detail must cite claims bound to that criterion')
    for row in request['cross_cutting']:
        relevant = {claim for cid, claims in claims_by_criterion.items()
                    if links_by_criterion[cid].intersection(row['control_ids']) for claim in claims}
        if not set(row['source_claim_ids']).issubset(relevant):
            fail('DOSSIER_UNRELATED_EVIDENCE', 'Cross-cutting references must match its controls')
    for section in (request['exchanges'], request['contracts'], request['criterion_responses'], request['cross_cutting']):
        for row in section:
            if len(set(row['source_claim_ids'])) != len(row['source_claim_ids']):
                fail('DOSSIER_DUPLICATE', 'Repeated evidence claim reference')
            if any(c not in all_bound_claims for c in row['source_claim_ids']):
                fail('DOSSIER_UNBOUND_CLAIM', 'Only claims already bound to the chosen option can be referenced')
    return True


def build(request, decision, review):
    check(request, decision, review)
    brief = decision['brief']
    candidate = request['candidate_option_id']
    components = _idx(request['components'], 'participant_id')
    exchanges = _idx(request['exchanges'], 'step_id')
    contract_details = _idx(request['contracts'], 'contract_id')
    criterion_details = _idx(request['criterion_responses'], 'criterion_id')
    domains = _idx(request['cross_cutting'], 'domain')
    gaps = []

    def gap(section, item, field, owner, reason):
        gaps.append({'section': section, 'item_id': item, 'field': field,
                     'owner': owner, 'reason': reason, 'state': 'NOT_SPECIFIED'})

    participant_rows = []
    for p in brief['participants']:
        detail = components.get(p['id'])
        if not detail:
            gap('HLD/component', p['id'], 'responsibility_boundary_owner', 'ARCHITECT', 'Participant lacks explicit component qualification')
        participant_rows.append({'participant_id': p['id'], 'role': p['role'],
                                 'detail': detail, 'qualification': 'AUTHORED_UNVERIFIED' if detail else 'NOT_SPECIFIED'})

    contract_rows = []
    for c in brief['contracts']:
        detail = contract_details.get(c['id'])
        if not detail:
            gap('DD/contract', c['id'], 'contract_qualification', 'CONTRACT_OWNER_TO_ASSIGN', 'No explicit payload/error/versioning assessment')
        else:
            for key in ('payload_semantics', 'error_semantics', 'compatibility'):
                if key not in detail:
                    gap('DD/contract', c['id'], key, detail['owner'], 'Contract semantics not documented')
        contract_rows.append({'id': c['id'], 'format': c['format'], 'version': c['version'],
                              'declared_sha256': c['sha256'], 'file_hash_verified': False,
                              'detail': detail, 'qualification': 'AUTHORED_UNVERIFIED' if detail else 'NOT_SPECIFIED'})

    exchange_rows = []
    for step in brief['steps']:
        detail = exchanges.get(step['id'])
        if not detail:
            gap('DD/exchange', step['id'], 'interaction_detail', 'ARCHITECT', 'No explicit interaction specification')
        else:
            for key in ('acknowledgement', 'error_handling', 'idempotency', 'security', 'observability'):
                if key not in detail:
                    gap('DD/exchange', step['id'], key, detail['owner'], 'Operational property not specified')
        exchange_rows.append({'id': step['id'], 'kind': step['kind'], 'source': step['source'],
                              'target': step['target'], 'contract_ids': step['contract_ids'],
                              'requirement_ids': step['requirement_ids'],
                              'detail': detail, 'qualification': 'AUTHORED_UNVERIFIED' if detail else 'NOT_SPECIFIED'})

    matrix = {(x['option_id'], x['criterion_id']): x for x in review['matrix']}
    criterion_rows = []
    for c in decision['criterion_links']:
        detail = criterion_details.get(c['criterion_id'])
        if not detail:
            gap('HLD/quality', c['criterion_id'], 'design_response', c['owner'], 'No proposed response to criterion')
        criterion_rows.append({**c, 'detail': detail,
                               'review': matrix[(candidate, c['criterion_id'])],
                               'qualification': 'AUTHORED_UNVERIFIED' if detail else 'NOT_SPECIFIED'})

    domain_rows = []
    for domain in DOMAINS:
        detail = domains.get(domain)
        if detail is None:
            gap('HLD/cross-cutting', domain, 'applicability_and_measures', 'ARCHITECT', 'Not yet qualified, including possible non-applicability')
        elif detail['status'] == 'open':
            gap('HLD/cross-cutting', domain, 'open_design_point', detail['owner'], detail['description'])
        domain_rows.append({'domain': domain, 'detail': detail,
                            'qualification': 'AUTHORED_UNVERIFIED' if detail else 'NOT_SPECIFIED'})

    traceability = []
    for req in brief['requirements']:
        step_ids = [step['id'] for step in brief['steps'] if req['id'] in step['requirement_ids']]
        criterion_ids = [c['criterion_id'] for c in decision['criterion_links']
                         if req['id'] in c['requirement_ids']]
        control_ids = sorted({cid for c in decision['criterion_links']
                              if c['criterion_id'] in criterion_ids for cid in c['control_ids']})
        if not step_ids:
            gap('TRACEABILITY', req['id'], 'design_steps', 'ARCHITECT', 'Requirement has no declared design step')
        if not criterion_ids:
            gap('TRACEABILITY', req['id'], 'evaluation_criteria', 'ARCHITECT', 'Requirement has no decision criterion')
        traceability.append({'requirement_id': req['id'], 'acceptance': req['acceptance'],
                             'step_ids': step_ids, 'criterion_ids': criterion_ids,
                             'control_ids': control_ids,
                             'evidence_statuses': {
                                 cid: matrix[(candidate, cid)]['evidence_status'] for cid in criterion_ids
                             }, 'human_review': 'REQUIRED'})

    governance = review.get('organization_governance')
    if governance is not None:
        for r in governance['matrix']:
            if r['option_id'] != candidate or r['severity'] != 'mandatory' or r['lifecycle'] != 'ACTIVE_DECLARED':
                continue
            if r['finding'] in ('POTENTIAL_VIOLATION_REVIEW_REQUIRED', 'NOT_EVALUATED', 'APPLICABILITY_UNDETERMINED'):
                gap('GOVERNANCE', r['policy_id'], r['check_facet'], r['owner'],
                    'Applicable organizational obligation requires qualification: ' + r['finding'])
            elif r['applicability'] == 'APPLICABLE' and any(v != 'SHA256_MATCH_ONLY' for v in r['source_integrity'].values()):
                gap('GOVERNANCE', r['policy_id'], 'source_integrity', r['owner'],
                    'Organizational source has not been verified by checksum')
        for conflict in governance['conflicting_obligations']:
            if conflict['option_id'] == candidate:
                gap('GOVERNANCE', '+'.join(conflict['policy_ids']), conflict['facet'], 'POLICY_OWNER',
                    'Conflicting mandatory organizational obligations require human resolution')
    technical = review.get('technical_warrants')
    if technical is not None:
        for row in technical['findings']:
            if row['option_id'] != candidate or row['comparison'] == 'NO_DECLARED_TENSION':
                continue
            gap('TECHNICAL_WARRANT', row['check_id'], row['comparison'], row['owner'],
                'Declared project requirement/design fact requires confirmation: ' + row['comparison'])
    coverage = {'participants': {'documented': len(components), 'total': len(brief['participants'])},
                'exchanges': {'documented': len(exchanges), 'total': len(brief['steps'])},
                'contracts': {'documented': len(contract_details), 'total': len(brief['contracts'])},
                'criteria': {'documented': len(criterion_details), 'total': len(decision['criterion_links'])},
                'cross_cutting': {'documented': len(domains), 'total': len(DOMAINS)},
                'open_points': len(gaps)}
    return {
        'schema': 'architecture-design-dossier-result/0.1', 'id': request['id'],
        'title': request['title'], 'classification': request['classification'],
        'input_sha256': digest(request), 'decision_request_sha256': digest(decision),
        'decision_result_sha256': digest(review), 'source_sha256': review['source']['sha256'],
        'candidate_option_id': candidate,
        'status': ('NEEDS_DESIGN_DETAIL' if gaps else 'REVISION_REQUIRED'
                   if review['status'] == 'REVISION_REQUIRED' else 'READY_FOR_HUMAN_REVIEW'),
        'review_status': review['status'], 'architectural_validity': 'NOT_DECIDED',
        'human_approval': 'NOT_RECORDED', 'no_inferred_technical_decisions': True,
        'scope': {'name': brief['name'], 'objective': brief['objective'],
                  'requirements': brief['requirements'], 'constraints': brief['constraints'],
                  'unknowns': brief['unknowns'], 'dependency_links': brief['dependencies']},
        'candidate': next(x for x in decision['options']['alternatives'] if x['id'] == candidate),
        'alternatives': decision['options']['alternatives'],
        'participants': participant_rows, 'contracts': contract_rows, 'exchanges': exchange_rows,
        'criteria': criterion_rows, 'cross_cutting': domain_rows,
        'risks': review['risks'], 'stress_analysis': review.get('stress_analysis'),
        'dependency_analysis': review.get('dependency_analysis'),
        'contextual_rules': review.get('contextual_rules'),
        'organization_governance': governance,
        'technical_warrants': technical,
        'organization_evaluation_status': governance['status'] if governance else 'NOT_EVALUATED',
        'references': review['source_references'], 'traceability': traceability,
        'coverage': coverage, 'open_points': gaps,
        'source_claims': {r['criterion_id']: {'claim_ids': r['claim_ids'],
                                            'evidence_status': r['evidence_status'],
                                            'semantic_validity': r['semantic_validity']}
                          for r in matrix.values() if r['option_id'] == candidate},
    }


def md(value):
    """Plain data in Markdown, not HTML, headings, untrusted links or formatting."""
    v = html_escape(str(value), quote=True).replace('\r', ' ').replace('\n', ' ')
    for char in ('\\', '`', '|', '*', '[', ']', '<', '>', '#'):
        v = v.replace(char, '\\' + char)
    return v


def human(text):
    return md(text) if text is not None else '**NOT_SPECIFIED**'


def _lines(title, result):
    return [f'# {title}', '', tr(SCOPE_NOTICE), '',
            tr('**DRAFT — HUMAN_REVIEW_REQUIRED.** No technical choice or compliance judgement has been inferred.'),
            tr('A declaration repeated here is neither proof of feasibility nor validation of its meaning.'), '',
            tr('- Classification: `{value}`').format(value=result['classification']),
            tr('- Proposed candidate (not approved): `{value}`').format(value=result['candidate_option_id']),
            tr('- Source review: `{value}`').format(value=result['decision_result_sha256']),
            tr('- Source SHA-256: `{value}`').format(value=result['source_sha256']),
            tr('- Entered details SHA-256: `{value}`').format(value=result['input_sha256']),
            tr('- Review status: **{value}**').format(value=result['review_status']),
            tr('- Dossier state: **{value}**').format(value=result['status']),
            tr('- Architecture approved: **NO**'), '']


def mermaid(result):
    """Diagram of DECLARED steps only; no transport or direction inferred beyond brief."""
    nodes = {p['participant_id']: f'n{i}' for i, p in enumerate(result['participants'])}
    lines = ['```mermaid', 'flowchart LR']
    for p in result['participants']:
        name = p['detail']['name'] if p['detail'] else p['participant_id']
        safe_name = html_escape(str(name).replace('"', "'").replace('\n', ' '))[:90]
        lines.append('  ' + nodes[p['participant_id']] + '["' + safe_name + '"]')
    for step in result['exchanges']:
        lines.append('  ' + nodes[step['source']] + ' -->|"' + step['id'] + ' / ' + step['kind'] + '"| ' + nodes[step['target']])
    return '\n'.join(lines + ['```'])


def render_hld(result):
    lines = _lines(tr('IAF — High Level Design (draft)'), result)
    lines += [tr('Organizational governance: **{status}**. Without an organization pack, compliance is not evaluated.').format(status=result['organization_evaluation_status']), '',
              tr('## 1. Objective, scope and needs'), '', human(result['scope']['objective']), '',
              tr('| Requirement | Statement | Declared acceptance criterion |'), '|---|---|---|']
    for r in result['scope']['requirements']:
        lines.append('| ' + md(r['id']) + ' | ' + md(r['statement']) + ' | ' + md(r['acceptance']) + ' |')
    lines += ['', tr('## 2. Declared logical view'), '', mermaid(result), '',
              tr('The diagram above reflects the steps of the need, **not** a validated protocol.'), '',
              tr('| Participant | Declared role | Responsibility / boundary / owner |'), '|---|---|---|']
    for p in result['participants']:
        d = p['detail']
        lines.append('| ' + md(p['participant_id']) + ' | ' + md(p['role']) + ' | ' +
                     (md(d['responsibility']) + ' / ' + md(d['boundary']) + ' / ' + md(d['owner']) if d else 'NOT_SPECIFIED') + ' |')
    lines += ['', tr('## 3. Alternatives and proposed choice'), '',
              tr('Proposed candidate: **{option}** — decision not approved.').format(option=md(result['candidate_option_id'])), '']
    for option in result['alternatives']:
        lines += ['### ' + md(option['id']) + ' — ' + md(option['title']), '',
                  md(option['description']), '', tr('Declared benefits: {items}').format(items='; '.join(map(md, option['benefits']))),
                  tr('Declared drawbacks: {items}').format(items='; '.join(map(md, option['drawbacks']))),
                  tr('Assumptions: {items}').format(items='; '.join(map(md, option['assumptions'])) or tr('none declared')), '']
    lines += [tr('## 4. Qualities and non-functional requirements'), '',
              tr('| Criterion | Importance | Proposed response | Evidence state | Owner |'), '|---|---|---|---|---|']
    for c in result['criteria']:
        d = c['detail']; e = c['review']
        lines.append('| ' + md(c['criterion_id']) + ' | ' + c['importance'] + ' | ' +
                     (md(d['design_response']) if d else '**NOT_SPECIFIED**') + ' | ' +
                     e['evidence_status'] + ' | ' + md((d or c)['owner']) + ' |')
    lines += ['', tr('## 5. Security, reliability, operations and other cross-cutting topics'), '',
              tr('| Domain | Declared applicability | Proposal | Owner |'), '|---|---|---|---|']
    for row in result['cross_cutting']:
        d = row['detail']
        lines.append('| ' + row['domain'] + ' | ' + (d['status'] if d else '**NOT_SPECIFIED**') +
                     ' | ' + (md(d['description']) if d else tr('To be qualified')) +
                     ' | ' + (md(d['owner']) if d else tr('To be assigned')) + ' |')
    if result.get('organization_governance'):
        lines += ['', tr('## Organization-specific governance — rules and ADRs'), '',
                  tr('Rules are declared by their owner; neither their approval nor their interpretation is authenticated automatically.'),
                  tr('| Rule/ADR | Applicability | Status | Declared deviation/alignment | Owner |'),
                  '|---|---|---|---|---|']
        for row in result['organization_governance']['matrix']:
            if row['option_id'] == result['candidate_option_id']:
                lines.append('| ' + md(row['policy_id']) + ' | ' + row['applicability'] +
                             ' | ' + row['lifecycle'] + ' | ' + row['finding'] +
                             ' | ' + md(row['owner']) + ' |')
    if result.get('technical_warrants'):
        lines += ['', tr('## Declared technical warrants — counter-review'), '',
                  tr('A divergence or missing evidence is not proof of actual non-compliance.'),
                  tr('| Criterion | Requirement | Declared design | Signal |'), '|---|---|---|---|']
        for row in result['technical_warrants']['findings']:
            if row['option_id'] == result['candidate_option_id']:
                lines.append('| ' + md(row['criterion_id']) + ' | ' + md(row['expected']) + ' ' + md(row['unit']) +
                             ' | ' + md(row['observed']) + ' | ' + md(row['signal'] or row['comparison']) + ' |')
    lines += ['', tr('## 6. Constraints, assumptions and unknowns'), '']
    for item in result['scope']['constraints']:
        lines.append(tr('- Constraint `{id}`: {statement}').format(id=md(item['id']), statement=md(item['statement'])))
    for item in result['scope']['unknowns']:
        lines.append(tr('- Unknown `{id}`: {question} — {owner}').format(id=md(item['id']), question=md(item['question']), owner=md(item['owner'])))
    if not result['scope']['constraints'] and not result['scope']['unknowns']:
        lines.append(tr('No constraint or unknown entered in the need; completeness not attested.'))
    lines += ['', tr('## 7. Risks, scenarios and arbitration'), '']
    for r in result['risks']:
        lines.append(tr('- `{option}/{criterion}` — {issue} (owner: {owner})').format(
            option=md(r['option_id']), criterion=md(r['criterion_id']), issue=md(r['issue']), owner=md(r['owner'])))
    if result['stress_analysis']:
        lines.append(tr('- Robustness scenarios: see STRESS-REVIEW.md; hypotheses, not demonstrated incidents.'))
    if result['dependency_analysis']:
        lines.append(tr('- Dependency graph: see DEPENDENCY-REVIEW.md; impacts to be reassessed.'))
    lines += ['', tr('## 8. Decision and limits'), '',
              tr('**ADR: PROPOSED.** See ADR-DRAFT.md; no human validation recorded.'),
              tr('Contracts and measures are not certified by their mere presence in this dossier.'),
              tr('See DESIGN-COVERAGE.md for the gaps.')]
    return '\n'.join(lines) + '\n'


def render_dd(result):
    lines = _lines(tr('IAF — Detailed Design (draft)'), result)
    lines += [tr('Organizational governance: **{status}**. Without an organization pack, compliance is not evaluated.').format(status=result['organization_evaluation_status']), '',
              tr('## 1. Detailed flows and exchanges'), '']
    not_specified = '**NOT_SPECIFIED**'
    for step in result['exchanges']:
        d = step['detail']
        lines += ['### ' + md(step['id']) + ' — ' + md(step['kind']), '',
                  tr('- Declared direction: `{source}` → `{target}`').format(source=md(step['source']), target=md(step['target'])),
                  tr('- Referenced contract(s): {items}').format(items=', '.join('`' + md(x) + '`' for x in step['contract_ids'])),
                  tr('- Requirements: {items}').format(items=', '.join('`' + md(x) + '`' for x in step['requirement_ids'])),
                  tr('- Communication mode: {value}').format(value=d['mode'] if d else not_specified),
                  tr('- Owner: {value}').format(value=md(d['owner']) if d else not_specified)]
        for key, label in (('acknowledgement', 'Acknowledgement'), ('error_handling', 'Error handling'),
                           ('idempotency', 'Idempotency/reconciliation'), ('security', 'Authentication and security'),
                           ('observability', 'Monitoring and correlation')):
            lines.append(tr('- {label}: {value}').format(label=tr(label), value=human(d.get(key)) if d else not_specified))
        lines += [tr('- Sourced claims: {items}').format(
                      items=', '.join('`' + md(x) + '`' for x in d['source_claim_ids']) if d and d['source_claim_ids'] else tr('none attached')),
                  tr('- Detail assumptions: {items}').format(
                      items='; '.join(map(md, d['assumptions'])) if d and d['assumptions'] else tr('none declared')), '',
                  tr('The items above are **unvalidated human proposals**.'), '']
    lines += [tr('## 2. Interface contracts'), '']
    for row in result['contracts']:
        d = row['detail']
        lines += ['### ' + md(row['id']), '',
                  tr('- Declared version: {version}; format: {format}').format(version=md(row['version']), format=md(row['format'])),
                  tr('- Declared fingerprint: `{sha}` (**file not verified**)').format(sha=row['declared_sha256']),
                  tr('- Data properties: {value}').format(value=human(d.get('payload_semantics')) if d else not_specified),
                  tr('- Error semantics: {value}').format(value=human(d.get('error_semantics')) if d else not_specified),
                  tr('- Compatibility/versioning: {value}').format(value=human(d.get('compatibility')) if d else not_specified),
                  tr('- Verification plan: {value}').format(value=md(d['verification_plan']) if d else not_specified),
                  tr('- Responsible: {value}').format(value=md(d['owner']) if d else not_specified), '']
    lines += [tr('## 3. Cross-cutting items and criteria'), '']
    for row in result['cross_cutting']:
        d = row['detail']
        lines += ['### ' + row['domain'], '',
                  tr('- State: {value}').format(value=d['status'] if d else not_specified),
                  tr('- Declaration: {value}').format(value=md(d['description']) if d else not_specified),
                  tr('- Verification plan: {value}').format(value=md(d['verification_plan']) if d else not_specified),
                  (tr('- Linked requirements: {items}').format(items=', '.join(map(md, d['requirement_ids']))) if d
                   else tr('- Linked requirements: none')),
                  (tr('- Linked controls: {items}').format(items=', '.join(map(md, d['control_ids']))) if d
                   else tr('- Linked controls: none')), '']
    for c in result['criteria']:
        d = c['detail'];r=c['review']
        lines += [tr('### Criterion {id}').format(id=md(c['criterion_id'])), '',
                  tr('- Question: {value}').format(value=md(c['question'])),
                  tr('- Proposed response: {value}').format(value=md(d['design_response']) if d else not_specified),
                  tr('- Evidence: {status}; semantic validity: NOT_VERIFIED').format(status=r['evidence_status']),
                  tr('- Verification: {value}').format(value=md(d['verification_plan']) if d else not_specified),
                  tr('- Controls: {items}').format(items=', '.join(map(md, c['control_ids']))), '']
    lines += [tr('## 4. External references and provenance'), '',
              tr('References come from the existing review; their applicability remains to be qualified.')]
    for cid, refs in result['references'].items():
        for ref in refs:
            lines.append(tr('- Control `{control}`: {title} — {url}; authors: {authors}; version: {version}; locator: {locator}; '
                            'checked: {checked}; interpretation: {interpretation}; limit: {limit}').format(
                control=md(cid), title=md(ref['title']), url=md(ref['url']), authors=', '.join(map(md, ref['authors'])),
                version=md(ref['source_version']), locator=md(ref['locator']),
                checked=md(ref['checked_on'] or tr('not specified')),
                interpretation=md(ref['interpretation']), limit=md(ref['reuse_limit'])))
    if result.get('organization_governance'):
        gov = result['organization_governance']
        lines += ['', tr('## Applicable organizational framework'), '',
                  tr('See ORGANIZATION-GOVERNANCE.md for the evidence, decisions and unratified exceptions.'),
                  tr('Pack: `{sha}`; status: {status}').format(sha=gov['pack_sha256'], status=gov['status']), '',
                  tr('| Rule / ADR | Condition | Declarative finding | Quotations | Sources |'),
                  '|---|---|---|---|---|']
        for r in gov['matrix']:
            if r['option_id'] == result['candidate_option_id']:
                lines.append('| ' + md(r['policy_id']) + ' | ' + r['applicability'] +
                             ' | ' + r['finding'] + ' | ' + ', '.join(map(md, r['document_claim_ids'])) +
                             ' | ' + ', '.join(map(md, r['source_ids'])) + ' |')
    if result.get('technical_warrants'):
        lines += ['', tr('## Project technical checks (human values)'), '',
                  tr('See TECHNICAL-WARRANTS.md; values are declared, not measured.'),
                  tr('| Check | Requirement | Comparison | Evidence |'), '|---|---|---|---|']
        for row in result['technical_warrants']['findings']:
            if row['option_id'] == result['candidate_option_id']:
                lines.append('| ' + md(row['check_id']) + ' | ' + md(row['requirement_id']) +
                             ' | ' + md(row['comparison']) + ' | ' + md(row['source_assurance']) + ' |')
    lines += ['', tr('## 5. Open points and compliance'), '',
              tr('See DESIGN-COVERAGE.md. **No approval, compliance or deployment plan is attested.**')]
    return '\n'.join(lines) + '\n'


def render_coverage(result):
    lines = _lines(tr('IAF — Design dossier coverage'), result)
    lines += [tr('Organizational evaluation: **{status}** (the absence of a pack does not mean compliance).').format(status=result['organization_evaluation_status']), '',
              tr('## Declarative coverage (not an architectural validity score)'), '',
              tr('| Domain | Details provided | Expected items |'), '|---|---:|---:|']
    for domain, figures in result['coverage'].items():
        if domain != 'open_points':
            lines.append('| ' + md(domain) + ' | ' + str(figures['documented']) + ' | ' + str(figures['total']) + ' |')
    lines += ['', tr('## Traceability requirements → design → criteria → controls → evidence'), '',
              tr('| Requirement | Declared steps | Criteria | Controls | Evidence state (candidate option) |'),
              '|---|---|---|---|---|']
    for row in result['traceability']:
        lines.append('| ' + md(row['requirement_id']) + ' | ' +
                     ', '.join(map(md, row['step_ids'])) + ' | ' +
                     ', '.join(map(md, row['criterion_ids'])) + ' | ' +
                     ', '.join(map(md, row['control_ids'])) + ' | ' +
                     '; '.join(md(k) + '=' + md(v) for k,v in row['evidence_statuses'].items()) + ' |')
    lines += ['', tr('## Reservations from the decision review'), '',
              tr('Review status: **{status}**; reservations: {count}.').format(status=result['review_status'], count=len(result['risks'])),
              tr('Documentary coverage does not close the conflicts and evidence gaps already found.'),
              '', tr('## Unspecified points and owners'), '',
              tr('| Section | Item | Element to complete | Owner | Justification |'), '|---|---|---|---|---|']
    for row in result['open_points']:
        lines.append('| ' + ' | '.join(md(row[x]) for x in ('section', 'item_id', 'field', 'owner', 'reason')) + ' |')
    if not result['open_points']:
        lines.append(tr('| — | — | No required field missing; relevance to be reviewed by a human | ARCHITECT | — |'))
    if result.get('organization_governance'):
        gov = result['organization_governance']
        lines += ['', tr('## Organizational governance: coverage and reservations'), '',
                  tr('Pack: `{pack}`; decision: `{decision}`').format(pack=gov['pack_sha256'], decision=gov['decision_request_sha256']),
                  tr('Organization approval: **NOT AUTHENTICATED**; exceptions: **not validated automatically**.'),
                  tr('| Rule | Applicability | Result | Owner |'), '|---|---|---|---|']
        for row in gov['matrix']:
            if row['option_id'] == result['candidate_option_id']:
                lines.append('| ' + md(row['policy_id']) + ' | ' + row['applicability'] +
                             ' | ' + row['finding'] + ' | ' + md(row['owner']) + ' |')
    if result.get('technical_warrants'):
        lines += ['', tr('## Technical warrants counter-review'), '',
                  tr('Encoded requirements, values and scopes are declared, not independently validated.')]
        for row in result['technical_warrants']['findings']:
            if row['option_id'] == result['candidate_option_id']:
                lines.append(tr('- `{check}`: {comparison}; review: {owner}.').format(
                    check=md(row['check_id']), comparison=md(row['comparison']), owner=md(row['owner'])))
    lines += ['', tr('## Reading rules'), '',
              tr('- `documented` means **declared**, not validated by expertise.'),
              tr('- `NOT_SPECIFIED` implies a question to investigate, not necessarily a non-compliance.'),
              tr('- The option remains **proposed**; every arbitration requires a human decision.'),
              tr('- Text quotations demonstrate the presence of statements, not their business truth.')]
    return '\n'.join(lines) + '\n'
