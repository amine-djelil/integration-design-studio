"""Blind external review campaign on the synthetic architecture benchmark (v1.27, remediation lot 7 / T-C11).

Two phases, so that reviewers never see IAF output before their own judgement is frozen:

* phase A (blind): each reviewer returns, per case, an `expert-review-record/0.1` with their findings and
  verdicts, no IAF item and no IAF result pin (``result_sha256`` holds a placeholder);
* phase B (after every phase-A file is received and fingerprinted): the maintainer runs IAF on the same
  cases, pins each record to the IAF result and hands the reviewer a matching sheet; the reviewer (or a
  third person) only adds ``matched_iaf_items`` and ``iaf_item_judgements``.

This module checks both phases, refuses a phase-B record whose blind content changed, and aggregates
concordance, omissions and false positives per case and across reviewers. It counts human judgements;
it never grades the reviewers nor IAF, and it says ``NOT_PUBLISHABLE`` until at least two independent
blind reviewers have each covered the same three cases or more.
"""
import hashlib
from datetime import date
from pathlib import Path

from .architecture_benchmark import _read_checked, _safe_child, check_manifest, neutral_option_ids
from .decision_evaluation import evaluate
from .expert_metrics import SCHEMA, STATUSES, check_record_shape, cohen_kappa, compute, iaf_items, percent_agreement
from .i18n import tr
from .model import digest, fail, read_json

# One packaged integration style per synthetic case: enables reference-control coverage in the IAF run.
CASE_STYLES = {
    'sap-synchronous-order': 'erp-sync-api',
    'event-fanout': 'event-fanout',
    'transco-governance': 'reference-data-transco',
    'agentic-erp-write': 'agentic-tooling',
    'edi-cross-boundary': 'b2b-file-edi',
    'esb-to-ipaas': 'esb-ipaas-migration',
}
UNPINNED = 'PINNED_BY_MAINTAINER_AFTER_SUBMISSION'
TO_FILL = 'TO_FILL'
MIN_REVIEWERS = 2
MIN_CASES = 3
MINUTES_PER_CASE = 25
BLIND_FIELDS = ('schema', 'case_id', 'reviewer_id', 'reviewer_role', 'organization', 'reviewed_on',
                'reviewed_before_iaf_outputs', 'independence_declared', 'review_minutes',
                'option_verdicts', 'preferred_option', 'attribution', 'display_name')


def slots(count):
    if type(count) is not int or not 1 <= count <= 9:
        fail('EXPERT_KIT', 'Reviewer slots must be 1..9')
    return ['R' + str(n) for n in range(1, count + 1)]


def kit_date(manifest, root):
    """ZIP timestamp derived from the pinned inputs (latest organization-context as_of), never the clock."""
    check_manifest(manifest)
    root = Path(root).resolve()
    days = []
    for case in manifest['cases']:
        folder = _safe_child(root, case['directory'], True)
        context = read_json(_read_checked(_safe_child(folder, 'organization-context.json'), case['inputs']['organization-context.json']))
        try:
            days.append(date.fromisoformat(context['as_of']))
        except (KeyError, TypeError, ValueError):
            fail('BENCHMARK_SCHEMA', 'organization-context as_of must be an ISO date')
    latest = max(days)
    return (latest.year, latest.month, latest.day, 0, 0, 0)


def blank_record(case_id, reviewer_id, option_ids):
    """Phase-A record to fill: no IAF item, no IAF pin; placeholders fail validation until replaced."""
    return {'schema': SCHEMA, 'case_id': case_id, 'reviewer_id': reviewer_id,
            'reviewer_role': TO_FILL, 'organization': 'anonymous', 'attribution': 'ANONYMOUS',
            'reviewed_on': 'YYYY-MM-DD', 'reviewed_before_iaf_outputs': True, 'independence_declared': False,
            'result_sha256': UNPINNED, 'review_minutes': 0,
            'option_verdicts': [{'option_id': o, 'status': 'UNKNOWN', 'rationale': TO_FILL} for o in sorted(option_ids)],
            'preferred_option': 'none',
            'findings': [{'id': 'f1', 'option_id': TO_FILL, 'severity': 'major', 'statement': TO_FILL,
                          'evidence': TO_FILL, 'matched_iaf_items': []}],
            'iaf_item_judgements': []}


def _has_placeholder(value):
    if isinstance(value, str):
        return value in (TO_FILL, 'YYYY-MM-DD')
    if isinstance(value, list):
        return any(_has_placeholder(x) for x in value)
    if isinstance(value, dict):
        return any(_has_placeholder(x) for x in value.values())
    return False


def check_blind_submission(record, case_id, option_ids):
    """Phase A: a complete reviewer judgement that cannot have used IAF output."""
    check_record_shape(record)
    if record['case_id'] != case_id:
        fail('EXPERT_RECORD', 'Record case_id does not match its case: ' + case_id)
    if record['result_sha256'] != UNPINNED:
        fail('EXPERT_RECORD', 'A blind submission must not be pinned to an IAF result')
    if record['iaf_item_judgements'] or any(f['matched_iaf_items'] for f in record['findings']):
        fail('EXPERT_RECORD', 'A blind submission must not reference IAF items')
    if record['reviewed_before_iaf_outputs'] is not True:
        fail('EXPERT_RECORD', 'A blind submission must be declared done before reading IAF outputs')
    if not record['findings']:
        fail('EXPERT_RECORD', 'A blind submission needs at least one finding (state "no issue" explicitly if so)')
    if _has_placeholder(record):
        fail('EXPERT_RECORD', 'The record still contains TO_FILL or YYYY-MM-DD placeholders')
    allowed = set(option_ids)
    if any(v['option_id'] not in allowed for v in record.get('option_verdicts', [])):
        fail('EXPERT_RECORD', 'Verdict on an unknown option id')
    if record.get('preferred_option', 'none') not in allowed | {'none'}:
        fail('EXPERT_RECORD', 'preferred_option must be an option id or none')
    for f in record['findings']:
        if 'option_id' in f and f['option_id'] not in allowed | {'both', 'dossier'}:
            fail('EXPERT_RECORD', 'Finding names an unknown option id: ' + f['id'])
    return record


def receipt_sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(record, result):
    """Phase-B starting point: same blind content, pinned to the exact IAF result."""
    pinned = dict(record, result_sha256=digest(result))
    pinned['findings'] = [dict(f, matched_iaf_items=[]) for f in record['findings']]
    pinned['iaf_item_judgements'] = []
    return pinned


def check_phase_b(blind, completed, result):
    """Phase B may only add matches and judgements; any change to the blind judgement is refused."""
    for field in BLIND_FIELDS:
        if blind.get(field) != completed.get(field):
            fail('EXPERT_TAMPERED', 'Phase-B record changed the blind field ' + field)
    strip = lambda findings: [{k: v for k, v in f.items() if k != 'matched_iaf_items'} for f in findings]
    if strip(blind['findings']) != strip(completed['findings']):
        fail('EXPERT_TAMPERED', 'Phase-B record changed the blind findings')
    if completed['result_sha256'] != digest(result):
        fail('EXPERT_STALE', 'Phase-B record is not pinned to this exact IAF result')
    return completed


def iaf_results(manifest, root):
    """Run IAF on every case exactly as `iaf evaluate-decision --org-pack --org-context --style` does."""
    check_manifest(manifest)
    root = Path(root).resolve()
    pack = read_json(_read_checked(_safe_child(root, 'organization-pack.json'), manifest['organization_pack_sha256']))
    out = {}
    for case in manifest['cases']:
        if case['id'] not in CASE_STYLES:
            fail('EXPERT_KIT', 'No integration style mapped for case ' + case['id'])
        folder = _safe_child(root, case['directory'], True)
        paths = {name: _read_checked(_safe_child(folder, name), case['inputs'][name]) for name in case['inputs']}
        decision = read_json(paths['decision.json'])
        result = evaluate(decision, paths['source.pptx'], read_json(paths['assessment.json']),
                          organization_pack=pack, organization_context=read_json(paths['organization-context.json']),
                          organization_source_root=root, knowledge=[], style=CASE_STYLES[case['id']])
        key = neutral_option_ids(case['id'], [a['id'] for a in decision['options']['alternatives']])
        out[case['id']] = {'title': case['title'], 'result': result, 'option_key': key}
    return out


def matching_sheet(case_id, title, result, key, record):
    """Phase-B worksheet: the reviewer's frozen findings and every IAF item to match or judge."""
    items = iaf_items(result)
    lines = ['# ' + tr('Matching sheet — {case} ({reviewer})').format(case=case_id, reviewer=record['reviewer_id']), '',
             title, '',
             tr('Your blind review is frozen. You now see IAF output for the first time. Do not change your findings or verdicts:'),
             tr('only fill `matched_iaf_items` (per finding) and `iaf_item_judgements` (per IAF item) in the pinned record.'), '',
             tr('IAF result SHA-256: `{sha}`').format(sha=digest(result)), '',
             '## ' + tr('Option labels'), '',
             tr('IAF items use the authored option ids; your review used neutral labels:'), '']
    lines += [f'- `{real}` = `{neutral}`' for real, neutral in sorted(key.items(), key=lambda x: x[1])]
    lines += ['', '## ' + tr('Your findings (frozen)'), '']
    lines += [f"- `{f['id']}` ({f['severity']}, {f.get('option_id', '-')}) {f['statement']}" for f in record['findings']]
    lines += ['', '## ' + tr('IAF items'), '',
              tr('For each item: relevant = true if you would keep it in a real design review, false if it is noise or wrong.'), '',
              '| ' + tr('IAF item key') + ' | ' + tr('Kind') + ' | ' + tr('Detail') + ' |', '|---|---|---|']
    for k in sorted(items):
        lines.append(f"| `{k}` | {items[k]['kind']} | {str(items[k]['detail']).replace('|', '/')} |")
    return '\n'.join(lines) + '\n'


def _pool(pairs, field):
    first, second = [], []
    for labels in pairs:
        first += labels[field][0]
        second += labels[field][1]
    return {'pairs': len(first), 'percent': percent_agreement(first, second), 'kappa': cohen_kappa(first, second)}


def campaign(cases):
    """Aggregate per-case phase-B records.

    ``cases`` maps case_id -> {'title', 'result', 'records': [completed phase-B records]}; every record must
    already have passed check_phase_b. Returns per-case concordance/omissions/false positives, agreement
    pooled per reviewer pair across cases, and the publication gate.
    """
    per_case, pair_labels, reviewers = [], {}, {}
    for case_id in sorted(cases):
        entry = cases[case_id]
        if not entry['records']:
            continue
        metrics = compute(entry['records'], entry['result'])
        blind_ids = sorted(r['reviewer_id'] for r in metrics['reviewers']
                           if r['reviewed_before_iaf_outputs'] and r['independence_declared'])
        for rid in blind_ids:
            reviewers.setdefault(rid, []).append(case_id)
        judged_irrelevant = {}
        for rec in entry['records']:
            if rec['reviewer_id'] in blind_ids:
                for j in rec['iaf_item_judgements']:
                    if not j['relevant']:
                        judged_irrelevant.setdefault(j['iaf_item'], []).append(rec['reviewer_id'])
        for pair in metrics['agreement']:
            pair_labels.setdefault(tuple(sorted(pair['reviewers'])), []).append(pair)
        per_case.append({
            'case_id': case_id, 'title': entry['title'], 'result_sha256': metrics['result_sha256'],
            'blind_independent_reviewers': blind_ids,
            'concordance': [{'reviewer_id': r['reviewer_id'], 'recall': r['rappel'], 'precision': r['precision'],
                             'relevant_not_raised': r['apport']} for r in metrics['reviewers'] if r['reviewer_id'] in blind_ids],
            'omissions': [dict(m, reviewer_id=r['reviewer_id']) for r in metrics['reviewers'] if r['reviewer_id'] in blind_ids
                          for m in r['missed_by_iaf']],
            'false_positives': [{'iaf_item': k, 'judged_not_relevant_by': sorted(v),
                                 'all_reviewers_agree': sorted(v) == blind_ids} for k, v in sorted(judged_irrelevant.items())],
            'agreement': metrics['agreement'], 'metrics': metrics,
        })
    covered = [c for c in per_case if len(c['blind_independent_reviewers']) >= MIN_REVIEWERS]
    publishable = len(covered) >= MIN_CASES and len(reviewers) >= MIN_REVIEWERS
    pooled = [{'reviewers': list(pair), 'cases': len(rows), 'relevance': _pool(rows, 'relevance_labels'),
               'verdicts': _pool(rows, 'verdict_labels')} for pair, rows in sorted(pair_labels.items())]
    concord = [x for c in per_case for x in c['concordance']]
    mean = lambda values: (sum(values) / len(values)) if values else None
    return {'schema': 'expert-review-campaign/0.1', 'source_classification': 'synthetic',
            'cases': per_case,
            'reviewers': {rid: sorted(v) for rid, v in sorted(reviewers.items())},
            'agreement': pooled,
            'summary': {
                'cases_with_records': len(per_case),
                'cases_with_two_or_more_blind_independent_reviews': len(covered),
                'distinct_blind_independent_reviewers': len(reviewers),
                'mean_recall': mean([x['recall'] for x in concord if x['recall'] is not None]),
                'mean_precision': mean([x['precision'] for x in concord if x['precision'] is not None]),
                'omissions': sum(len(c['omissions']) for c in per_case),
                'false_positive_items': sum(len(c['false_positives']) for c in per_case),
                'publication_gate': 'PUBLISHABLE' if publishable else 'NOT_PUBLISHABLE',
                'gate_rule': f'>= {MIN_REVIEWERS} independent blind reviewers on >= {MIN_CASES} common cases',
            },
            'limits': ['Matches and relevance are human judgements recorded as stated; the software counts, it does not grade.',
                       'Reviewer identity and independence are declared, not authenticated.',
                       'All cases are synthetic and small; figures do not generalise to real dossiers.',
                       'IAF gives no verdict per option, so verdict agreement is between reviewers only.']}


def render_campaign(c):
    s = c['summary']
    r2 = lambda v: None if v is None else round(v, 2)
    lines = ['# ' + tr('IAF — External review campaign (synthetic cases)'), '',
             tr('Publication gate: **{gate}** ({rule}).').format(gate=s['publication_gate'], rule=s['gate_rule']), '',
             tr('- Cases with records: {n}; with two or more blind independent reviews: {m}.').format(
                 n=s['cases_with_records'], m=s['cases_with_two_or_more_blind_independent_reviews']),
             tr('- Distinct blind independent reviewers: {n}.').format(n=s['distinct_blind_independent_reviewers']),
             tr('- Mean recall: {r}; mean precision: {p}.').format(r=r2(s['mean_recall']), p=r2(s['mean_precision'])),
             tr('- Reviewer findings missed by IAF (omissions): {o}; IAF items judged not relevant (false positives): {f}.').format(
                 o=s['omissions'], f=s['false_positive_items']), '']
    if s['publication_gate'] != 'PUBLISHABLE':
        lines += [tr('**Do not communicate any figure below as a measure of analysis quality.**'), '']
    lines += ['## ' + tr('Per case'), '',
              tr('| Case | Reviewers | Recall | Precision | Relevant not raised | Omissions | False positives |'),
              '|---|---|---|---|---|---|---|']
    for case in c['cases']:
        for x in case['concordance']:
            lines.append(f"| {case['case_id']} | {x['reviewer_id']} | {r2(x['recall'])} | {r2(x['precision'])} | "
                         f"{x['relevant_not_raised']} | {sum(1 for o in case['omissions'] if o['reviewer_id'] == x['reviewer_id'])} | "
                         f"{sum(1 for f in case['false_positives'] if x['reviewer_id'] in f['judged_not_relevant_by'])} |")
    lines += ['', '## ' + tr('Agreement between reviewers (pooled across cases)'), '',
              tr('| Reviewers | Cases | Relevance pairs | Relevance agreement | Relevance kappa | Verdict pairs | Verdict agreement | Verdict kappa |'),
              '|---|---|---|---|---|---|---|---|']
    for a in c['agreement']:
        lines.append(f"| {' / '.join(a['reviewers'])} | {a['cases']} | {a['relevance']['pairs']} | {r2(a['relevance']['percent'])} | "
                     f"{r2(a['relevance']['kappa'])} | {a['verdicts']['pairs']} | {r2(a['verdicts']['percent'])} | {r2(a['verdicts']['kappa'])} |")
    lines += ['', '## ' + tr('Omissions (reviewer findings no IAF item matched)'), '']
    for case in c['cases']:
        for o in case['omissions']:
            lines.append(f"- {case['case_id']} [{o['reviewer_id']}] ({o['severity']}) {o['statement']}")
    lines += ['', '## ' + tr('False positives (IAF items judged not relevant)'), '']
    for case in c['cases']:
        for f in case['false_positives']:
            lines.append(f"- {case['case_id']} `{f['iaf_item']}` — {', '.join(f['judged_not_relevant_by'])}"
                         + (' ' + tr('(all reviewers)') if f['all_reviewers_agree'] else ''))
    lines += ['', '## ' + tr('Limits'), ''] + ['- ' + x for x in c['limits']]
    return '\n'.join(lines) + '\n'


__all__ = ['CASE_STYLES', 'STATUSES', 'UNPINNED', 'blank_record', 'campaign', 'check_blind_submission',
           'check_phase_b', 'iaf_results', 'kit_date', 'matching_sheet', 'pin', 'receipt_sha256', 'render_campaign', 'slots']
