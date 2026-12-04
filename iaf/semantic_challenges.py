"""Bounded semantic *challenges* to declared architecture ratings.

This is NOT a semantic truth oracle. An explicitly reviewed bridge maps organization
obligations to decision criteria; the engine then checks for internal disagreements
between declared ratings, source evidence and declared organization governance.
No policy adoption, exception approval or correctness is inferred from these signals.
"""
from pathlib import Path

from .model import ID, SHA, STR, arr, digest, fail, obj, read_json, validate
from .assurance import SCOPE_NOTICE
from .i18n import tr

MAX_FILE_BYTES = 2 * 1024 * 1024
MAPPING = obj({
    'policy_id': ID, 'criterion_ids': arr(ID, 1),
    'owner': STR, 'rationale': STR,
})
BRIDGE = obj({
    'schema': {'const': 'architecture-semantic-bridge/0.1'},
    'id': ID, 'classification': {'enum': ['synthetic', 'internal', 'restricted']},
    'decision_sha256': SHA, 'organization_pack_sha256': SHA,
    'mappings': arr(MAPPING, 1),
    'review_status': {'const': 'HUMAN_MAPPING_NOT_AUTHENTICATED'},
})


def check_bridge(bridge, request, decision_result):
    validate(bridge, BRIDGE)
    if len(bridge['mappings']) > 150:
        fail('SEMANTIC_LIMIT', 'At most 150 policy-to-criterion mappings')
    if bridge['classification'] != request['classification'] or bridge['classification'] != decision_result['classification']:
        fail('SEMANTIC_CLASSIFICATION', 'Bridge classification must match the decision')
    if bridge['decision_sha256'] != digest(request) or bridge['decision_sha256'] != decision_result['request_sha256']:
        fail('SEMANTIC_STALE', 'Bridge must be pinned to the exact decision request')
    governance = decision_result.get('organization_governance')
    if not governance:
        fail('SEMANTIC_GOVERNANCE', 'Organization governance result is required for the bridge')
    if bridge['organization_pack_sha256'] != governance['pack_sha256']:
        fail('SEMANTIC_STALE', 'Bridge must be pinned to the exact organization policy pack')
    if governance['decision_request_sha256'] != bridge['decision_sha256']:
        fail('SEMANTIC_STALE', 'Organization assessment must belong to the same decision')
    policies = set(governance['policies'])
    criteria = {x['criterion_id']: x for x in request['criterion_links']}
    seen = set()
    for mapping in bridge['mappings']:
        pid = mapping['policy_id']
        if pid in seen or pid not in policies:
            fail('SEMANTIC_REFERENCE', 'Unknown or duplicated policy mapping')
        seen.add(pid)
        ids = mapping['criterion_ids']
        if len(set(ids)) != len(ids) or any(cid not in criteria for cid in ids):
            fail('SEMANTIC_REFERENCE', 'Unknown or repeated criterion in policy mapping')
        mandatory = any(x['policy_id'] == pid and x['severity'] == 'mandatory'
                        for x in governance['matrix'])
        if mandatory and any(criteria[cid]['importance'] != 'mandatory' for cid in ids):
            fail('SEMANTIC_IMPORTANCE', 'Mandatory obligations cannot be mapped to tradeoff criteria')
    return bridge


def analyze(bridge, request, decision_result):
    """Return auditable warning signals, NEVER a validation of architecture quality."""
    check_bridge(bridge, request, decision_result)
    governance = decision_result['organization_governance']
    mappings = {x['policy_id']: x for x in bridge['mappings']}
    rows = {(x['option_id'], x['criterion_id']): x for x in decision_result['matrix']}
    signals = []
    def add(option_id, criterion_id, code, severity, policy_ids, note, claim_ids=()):
        signals.append({
            'option_id': option_id, 'criterion_id': criterion_id,
            'signal': code, 'severity': severity, 'policy_ids': sorted(set(policy_ids)),
            'claim_ids': sorted(set(claim_ids)), 'meaning': note,
            'decision_required': True,
        })
    # Documentary claims are checked for source presence and internal consistency,
    # not for the correctness of the criterion interpretation.
    for cell in decision_result['matrix']:
        evid = cell['evidence_status']
        if cell['declared_assessment'] == 'favorable' and evid != 'DECLARATIONS_SOURCED_INTERPRETATION_REQUIRED':
            code = ('FAVORABLE_WITH_DIVERGENT_DECLARATIONS'
                    if evid == 'DIVERGENT_DECLARATIONS' else 'FAVORABLE_WITH_INSUFFICIENT_EVIDENCE')
            add(cell['option_id'], cell['criterion_id'], code, 'REVIEW', [],
                'A favorable declaration is not substantiated by an unambiguous verified documentary basis.',
                cell['claim_ids'])
    for org in governance['matrix']:
        if org['severity'] != 'mandatory' or org['lifecycle'] != 'ACTIVE_DECLARED':
            continue
        if org['applicability'] == 'NOT_APPLICABLE':
            continue
        mapping = mappings.get(org['policy_id'])
        if mapping is None:
            # No silent clearance for unmapped obligations, even on other options.
            add(org['option_id'], None, 'UNMAPPED_MANDATORY_OBLIGATION', 'COVERAGE',
                [org['policy_id']], 'An active declared mandatory obligation has no reviewed criterion mapping.')
            continue
        for cid in mapping['criterion_ids']:
            cell = rows[(org['option_id'], cid)]
            assessment = cell['declared_assessment']
            if (org['applicability'] == 'APPLICABLE'
                    and org['finding'] == 'POTENTIAL_VIOLATION_REVIEW_REQUIRED'
                    and assessment == 'favorable'):
                add(org['option_id'], cid, 'FAVORABLE_VS_DECLARED_MANDATORY_VIOLATION', 'POTENTIAL_CONTRADICTION',
                    [org['policy_id']], 'The favorable rating conflicts with a declared applicable mandatory policy finding; policy authority and engineering facts still require review.',
                    org['document_claim_ids'])
            elif (assessment == 'favorable'
                    and (org['applicability'] == 'UNDETERMINED'
                         or org['finding'] in ('NOT_EVALUATED', 'APPLICABILITY_UNDETERMINED'))):
                add(org['option_id'], cid, 'FAVORABLE_WITH_UNRESOLVED_MANDATORY_POLICY', 'REVIEW',
                    [org['policy_id']], 'A favorable rating cannot resolve missing scope or design facts.',
                    org['document_claim_ids'])
            if (org['applicability'] == 'APPLICABLE' and org['finding'] == 'DECLARED_ALIGNMENT_NOT_APPROVAL'
                    and assessment == 'unfavorable'):
                add(org['option_id'], cid, 'UNFAVORABLE_VS_DECLARED_ALIGNMENT', 'POTENTIAL_CONTRADICTION',
                    [org['policy_id']], 'An unfavorable rating coexists with a declared alignment to the mapped mandatory policy: either the rating or the design declaration is wrong; both are human statements.',
                    org['document_claim_ids'])
            if (org['applicability'] == 'APPLICABLE' and org.get('document_support', '').startswith('DOCUMENT_CONTRADICTS')
                    and org['finding'] == 'DECLARED_ALIGNMENT_NOT_APPROVAL'):
                add(org['option_id'], cid, 'DECLARED_ALIGNMENT_VS_DOCUMENT', 'POTENTIAL_CONTRADICTION',
                    [org['policy_id']], 'The design declaration aligns with the policy but the source document states a contradicting value for the same facet.',
                    org.get('document_claim_ids_for_facet', []))
            if assessment == 'favorable' and any(status != 'SHA256_MATCH_ONLY'
                    for status in org['source_integrity'].values()):
                add(org['option_id'], cid, 'FAVORABLE_WITH_UNVERIFIED_POLICY_SOURCE', 'REVIEW',
                    [org['policy_id']], 'Referenced policy source snapshots were not completely hash-checked.')
    signals.sort(key=lambda s: (s['option_id'], s['criterion_id'] or '', s['signal'], ','.join(s['policy_ids'])))
    contradictions = sum(x['signal'] in ('FAVORABLE_VS_DECLARED_MANDATORY_VIOLATION', 'UNFAVORABLE_VS_DECLARED_ALIGNMENT',
                                         'DECLARED_ALIGNMENT_VS_DOCUMENT') for x in signals)
    return {
        'schema': 'architecture-semantic-challenge-result/0.1',
        'bridge_sha256': digest(bridge), 'decision_sha256': digest(request),
        'organization_pack_sha256': governance['pack_sha256'],
        'method': 'EXPLICIT_POLICY_TO_CRITERION_CROSS_CHECK',
        'mapping_assurance': 'HUMAN_MAPPING_NOT_AUTHENTICATED',
        'policy_authority': governance['authority'],
        'signals': signals,
        'summary': {'signals': len(signals), 'potential_rating_contradictions': contradictions,
                    'unmapped_obligations': sum(s['signal'] == 'UNMAPPED_MANDATORY_OBLIGATION' for s in signals)},
        'architectural_validity': 'NOT_DECIDED', 'independent_semantic_accuracy': 'NOT_MEASURED',
        'automatic_approval': False, 'human_review_required': True,
        'limits': [
            'Only explicit policy-to-criterion mappings are checked; no language-level entailment is inferred.',
            'Policies, design facts and mappings are declared and not independently authenticated.',
            'Absence of a signal is NOT evidence that a rating or architecture is correct.',
        ],
    }


def render(result):
    def safe(value):
        return str(value).replace('|', '\\|').replace('\n', ' ').replace('\r', ' ')
    lines = ['# ' + tr('IAF — Bounded semantic counter-review'), '', tr(SCOPE_NOTICE), '',
             tr('**No accuracy judgement.** Check of the *internal* contradictions between appraisals, declared organizational rules and evidence.'), '',
             tr('Decision: `{decision}`; mappings: `{bridge}`.').format(decision=result['decision_sha256'], bridge=result['bridge_sha256']),
             tr('Signals: **{signals}**, potential rating contradictions: **{contradictions}**.').format(
                 signals=result['summary']['signals'], contradictions=result['summary']['potential_rating_contradictions']), '',
             tr('| Option | Criterion | Signal | Level | Declared rules |'), '|---|---|---|---|---|']
    for s in result['signals']:
        lines.append('| ' + ' | '.join(map(safe, [s['option_id'],s['criterion_id'] or tr('NOT LINKED'),s['signal'],s['severity'], ', '.join(s['policy_ids'])])) + ' |')
    lines += ['', '## ' + tr('Details and arbitrations'), '']
    for s in result['signals']:
        lines += [f"- **{safe(s['option_id'])}/{safe(s['criterion_id'] or 'unmapped')}** — `{safe(s['signal'])}`: {safe(s['meaning'])}"]
    lines += ['', '## ' + tr('Methodological limits'), ''] + ['- '+x for x in result['limits']]
    lines += ['', tr('No candidate selected or approved by the engine.'), '']
    return '\n'.join(lines)


def read_bridge(path):
    p = Path(path)
    if not p.is_file() or p.stat().st_size > MAX_FILE_BYTES:
        fail('SEMANTIC_LIMIT', 'Missing or oversized semantic bridge (max 2 MiB)')
    return read_json(p)
