"""Independent expert review metrics (v1.19, chantier 6): apport, rappel, précision — never self-graded.

Two external architects review a dossier BEFORE seeing IAF outputs and record their findings in an
`expert-review-record/0.1`. Afterwards, the same reviewer (or a third person) marks, for each of
their findings, which IAF items (findings, open points, reference controls) correspond, and, for each
IAF item, whether it is relevant. Those correspondences are human judgements; this module only counts.

  apport    = IAF items judged RELEVANT that matched none of the reviewer's own findings
  rappel    = reviewer findings matched by at least one IAF item / reviewer findings
  précision = IAF items judged RELEVANT / IAF items judged (relevant + not relevant)

The record keeps reviewer identity and declared independence as statements; the software cannot
authenticate either. An empty or maintainer-authored record never produces a score.
"""
from datetime import date

from .i18n import tr
from .model import ID, STR, arr, digest, fail, obj, read_json, validate

SCHEMA = 'expert-review-record/0.1'
STATUSES = ['ACCEPT', 'REVISION', 'REJECT', 'UNKNOWN']
FINDING = obj({'id': ID, 'statement': STR, 'severity': {'enum': ['blocking', 'major', 'minor']},
               'matched_iaf_items': arr(STR), 'option_id': STR, 'evidence': STR},
              ['id', 'statement', 'severity', 'matched_iaf_items'])
JUDGEMENT = obj({'iaf_item': STR, 'relevant': {'type': 'boolean'}, 'comment': STR}, ['iaf_item', 'relevant'])
VERDICT = obj({'option_id': ID, 'status': {'enum': STATUSES}, 'rationale': STR}, ['option_id', 'status'])
RECORD = obj({
    'schema': {'const': SCHEMA}, 'case_id': ID, 'reviewer_id': ID, 'reviewer_role': STR, 'organization': STR,
    'reviewed_on': STR, 'reviewed_before_iaf_outputs': {'type': 'boolean'},
    'independence_declared': {'type': 'boolean'}, 'result_sha256': STR,
    'findings': arr(FINDING), 'iaf_item_judgements': arr(JUDGEMENT),
    'review_minutes': {'type': 'integer', 'minimum': 0},
    # Optional since v1.27 (blind review kit): the reviewer's own verdicts, given before any IAF output.
    'option_verdicts': arr(VERDICT), 'preferred_option': STR,
    'attribution': {'enum': ['ANONYMOUS', 'NAMED']}, 'display_name': STR,
}, ['schema', 'case_id', 'reviewer_id', 'reviewed_on', 'reviewed_before_iaf_outputs', 'independence_declared',
    'result_sha256', 'findings', 'iaf_item_judgements'])


def iaf_items(result):
    """Flatten a decision result into addressable items the reviewer can match or judge."""
    items = {}
    for f in result.get('findings', []):
        key = 'finding:' + f['kind'] + ':' + (f['option_id'] or 'dossier') + ':' + (f['criterion_id'] or '-') + ':' + str(f['detail'])[:60]
        items[key] = {'kind': f['kind'], 'module': f['module'], 'detail': f['detail']}
    for p in result.get('open_points', []):
        if p['kind'] == 'REFERENCE_CONTROL_NOT_ADDRESSED':
            continue  # listed once, below, as its reference-control row (it used to appear twice)
        key = 'open:' + p['kind'] + ':' + (p['option_id'] or 'dossier') + ':' + (p['criterion_id'] or '-') + ':' + str(p['detail'])[:60]
        items[key] = {'kind': p['kind'], 'module': 'open_point', 'detail': p['detail']}
    for d in result.get('declared_conflicts', []):
        key = 'declared:' + d['criterion_id'] + ':' + d['option_id']
        items[key] = {'kind': d['kind'], 'module': 'declared', 'detail': d['detail']}
    for row in result.get('reference_controls', {}).get('rows', []):
        if row['status'] != 'ADDRESSED':
            key = 'reference:' + row['reference_control_id']
            items[key] = {'kind': row['status'], 'module': 'knowledge', 'detail': row['question']}
    return items


def check_record_shape(record):
    """Checks that do not need the IAF result (also used on blind submissions)."""
    validate(record, RECORD)
    try:
        when = date.fromisoformat(record['reviewed_on'])
    except ValueError:
        fail('EXPERT_RECORD', 'reviewed_on must be an ISO date')
    if when > date.today():
        fail('EXPERT_RECORD', 'reviewed_on cannot be in the future')
    verdicts = [v['option_id'] for v in record.get('option_verdicts', [])]
    if len(set(verdicts)) != len(verdicts):
        fail('EXPERT_RECORD', 'An option has two verdicts')
    if (record.get('attribution') == 'NAMED') != ('display_name' in record):
        fail('EXPERT_RECORD', 'display_name is given if and only if attribution is NAMED')
    ids = [f['id'] for f in record['findings']]
    if len(set(ids)) != len(ids):
        fail('EXPERT_RECORD', 'Duplicate reviewer finding id')
    return record


def check_record(record, result):
    check_record_shape(record)
    if record['result_sha256'] != digest(result):
        fail('EXPERT_STALE', 'Record is not pinned to this exact IAF result')
    items = iaf_items(result)
    for f in record['findings']:
        for item in f['matched_iaf_items']:
            if item not in items:
                fail('EXPERT_REFERENCE', 'Matched IAF item does not exist in the result: ' + item)
    judged = [j['iaf_item'] for j in record['iaf_item_judgements']]
    if len(set(judged)) != len(judged):
        fail('EXPERT_RECORD', 'An IAF item is judged twice')
    for item in judged:
        if item not in items:
            fail('EXPERT_REFERENCE', 'Judged IAF item does not exist in the result: ' + item)
    return record


def percent_agreement(a, b):
    """Share of paired labels that are equal; None without pairs."""
    if len(a) != len(b):
        fail('EXPERT_AGREEMENT', 'Paired label lists differ in length')
    return (sum(x == y for x, y in zip(a, b)) / len(a)) if a else None


def cohen_kappa(a, b):
    """Cohen's kappa for two raters on the same items; None when undefined (no pairs, or chance agreement is 1)."""
    observed = percent_agreement(a, b)
    if observed is None:
        return None
    n = len(a)
    chance = sum((a.count(c) / n) * (b.count(c) / n) for c in set(a) | set(b))
    if chance >= 1:
        return None
    return (observed - chance) / (1 - chance)


def pair_agreement(first, second):
    """Agreement of two records on the same case: IAF item relevance, option verdicts, preferred option."""
    rel_a = {j['iaf_item']: j['relevant'] for j in first['iaf_item_judgements']}
    rel_b = {j['iaf_item']: j['relevant'] for j in second['iaf_item_judgements']}
    common = sorted(set(rel_a) & set(rel_b))
    ver_a = {v['option_id']: v['status'] for v in first.get('option_verdicts', [])}
    ver_b = {v['option_id']: v['status'] for v in second.get('option_verdicts', [])}
    options = sorted(set(ver_a) & set(ver_b))
    pa, pb = first.get('preferred_option'), second.get('preferred_option')
    return {'reviewers': [first['reviewer_id'], second['reviewer_id']],
            'relevance_items': len(common),
            'relevance_labels': [[rel_a[k] for k in common], [rel_b[k] for k in common]],
            'relevance_percent': percent_agreement([rel_a[k] for k in common], [rel_b[k] for k in common]),
            'relevance_kappa': cohen_kappa([rel_a[k] for k in common], [rel_b[k] for k in common]),
            'verdict_options': len(options),
            'verdict_labels': [[ver_a[k] for k in options], [ver_b[k] for k in options]],
            'verdict_percent': percent_agreement([ver_a[k] for k in options], [ver_b[k] for k in options]),
            'same_preferred_option': None if pa is None or pb is None else pa == pb}


def compute(records, result):
    items = iaf_items(result)
    rows = []
    reviewers = [r.get('reviewer_id') for r in records]
    if len(set(reviewers)) != len(reviewers):
        fail('EXPERT_RECORD', 'Two records from the same reviewer for one result')
    for record in records:
        check_record(record, result)
        matched = {m for f in record['findings'] for m in f['matched_iaf_items']}
        relevant = {j['iaf_item'] for j in record['iaf_item_judgements'] if j['relevant']}
        irrelevant = {j['iaf_item'] for j in record['iaf_item_judgements'] if not j['relevant']}
        apport = sorted(relevant - matched)
        recalled = [f for f in record['findings'] if f['matched_iaf_items']]
        missed = [f for f in record['findings'] if not f['matched_iaf_items']]
        judged = len(relevant) + len(irrelevant)
        rows.append({
            'reviewer_id': record['reviewer_id'], 'reviewed_on': record['reviewed_on'],
            'reviewed_before_iaf_outputs': record['reviewed_before_iaf_outputs'],
            'independence_declared': record['independence_declared'],
            'reviewer_findings': len(record['findings']),
            'rappel': (len(recalled) / len(record['findings'])) if record['findings'] else None,
            'precision': (len(relevant) / judged) if judged else None,
            'apport': len(apport), 'apport_items': apport,
            'missed_by_iaf': [{'id': f['id'], 'severity': f['severity'], 'statement': f['statement']} for f in missed],
            'judged_items': judged, 'iaf_items_total': len(items),
            'review_minutes': record.get('review_minutes'),
        })
    valid = [r for r in rows if r['reviewed_before_iaf_outputs'] and r['independence_declared']]
    blind = [rec for rec in records if rec['reviewed_before_iaf_outputs'] and rec['independence_declared']]
    agreement = [pair_agreement(blind[i], blind[j]) for i in range(len(blind)) for j in range(i + 1, len(blind))]
    return {'schema': 'expert-review-metrics/0.1', 'result_sha256': digest(result), 'reviewers': rows,
            'summary': {
                'records': len(rows), 'blind_independent_records': len(valid),
                'mean_rappel': (sum(r['rappel'] for r in valid if r['rappel'] is not None) / max(1, sum(1 for r in valid if r['rappel'] is not None))) if valid else None,
                'mean_precision': (sum(r['precision'] for r in valid if r['precision'] is not None) / max(1, sum(1 for r in valid if r['precision'] is not None))) if valid else None,
                'total_apport': sum(r['apport'] for r in valid),
                'go_no_go': ('GO' if valid and sum(r['apport'] for r in valid) >= 2 else 'NO_GO' if valid else 'NOT_MEASURABLE'),
            },
            'agreement': agreement,
            'limits': ['Correspondences and relevance are human judgements recorded as stated; the software counts, it does not grade.',
                       'Records not declared blind and independent are listed but excluded from the summary.',
                       'A GO means at least two relevant IAF items the reviewers had not raised; it is not an accuracy score.',
                       'Agreement is computed between blind independent records only; kappa is undefined (None) when chance agreement is total.']}


def _round(value):
    return None if value is None else round(value, 2)


def render(metrics):
    s = metrics['summary']
    lines = ['# ' + tr('IAF — External review metrics'), '',
             tr('IAF result `{sha}`; records: {records} (declared blind and independent: {blind}).').format(
                 sha=metrics['result_sha256'], records=s['records'], blind=s['blind_independent_records']), '',
             tr('- Mean recall: {value}').format(value=s['mean_rappel'] if s['mean_rappel'] is None else round(s['mean_rappel'], 2)),
             tr('- Mean precision: {value}').format(value=s['mean_precision'] if s['mean_precision'] is None else round(s['mean_precision'], 2)),
             tr('- Total contribution (relevant IAF findings not raised by the reviewers): {value}').format(value=s['total_apport']),
             tr('- Go / no-go (stop criterion of work package 6): **{value}**').format(value=s['go_no_go']), '',
             tr('| Reviewer | Date | Blind | Indep. | Findings | Recall | Precision | Contribution | Missed by IAF |'),
             '|---|---|---|---|---|---|---|---|---|']
    for r in metrics['reviewers']:
        lines.append('| ' + ' | '.join(str(x) for x in (r['reviewer_id'], r['reviewed_on'], r['reviewed_before_iaf_outputs'], r['independence_declared'],
                                                        r['reviewer_findings'], None if r['rappel'] is None else round(r['rappel'], 2),
                                                        None if r['precision'] is None else round(r['precision'], 2), r['apport'], len(r['missed_by_iaf']))) + ' |')
    lines += ['', '## ' + tr('Reviewer findings missed by IAF'), '']
    for r in metrics['reviewers']:
        for m in r['missed_by_iaf']:
            lines.append(f"- [{r['reviewer_id']}] ({m['severity']}) {m['statement']}")
    if metrics.get('agreement'):
        lines += ['', '## ' + tr('Agreement between reviewers'), '',
                  tr('| Reviewers | Items judged by both | Relevance agreement | Cohen kappa | Options rated by both | Verdict agreement | Same preferred option |'),
                  '|---|---|---|---|---|---|---|']
        for a in metrics['agreement']:
            lines.append('| ' + ' | '.join(str(x) for x in (' / '.join(a['reviewers']), a['relevance_items'], _round(a['relevance_percent']),
                                                            _round(a['relevance_kappa']), a['verdict_options'], _round(a['verdict_percent']),
                                                            a['same_preferred_option'])) + ' |')
    lines += ['', '## ' + tr('Limits'), ''] + ['- ' + x for x in metrics['limits']]
    return '\n'.join(lines) + '\n'


def template(result, case_id, reviewer_id):
    return {'schema': SCHEMA, 'case_id': case_id, 'reviewer_id': reviewer_id, 'reviewer_role': 'TO_FILL', 'organization': 'TO_FILL',
            'reviewed_on': date.today().isoformat(), 'reviewed_before_iaf_outputs': True, 'independence_declared': False,
            'result_sha256': digest(result), 'findings': [{'id': 'f1', 'statement': 'TO_FILL before reading IAF outputs', 'severity': 'major', 'matched_iaf_items': []}],
            'iaf_item_judgements': [{'iaf_item': key, 'relevant': False, 'comment': 'TO_JUDGE'} for key in sorted(iaf_items(result))],
            'review_minutes': 0}
