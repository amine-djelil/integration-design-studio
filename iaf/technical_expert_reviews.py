"""Blind expert-label intake and agreement analysis, without identity attestation.

The comparison only runs when real external inputs are explicitly supplied. It
cannot prove that a reviewer is independent or that authored cases are correct.
"""
from datetime import date
from pathlib import Path

from .i18n import tr
from .model import ID, SHA, STR, arr, digest, fail, obj, read_json, validate

MAX_BYTES=2*1024*1024
LABEL = obj({
    'case_id': ID, 'check_id': ID, 'reviewer_id': ID,
    'reviewed_on': STR,
    'judgment': {'enum':['TENSION','NO_TENSION','UNDETERMINED']},
    'rationale': STR,
})
LABELS = obj({
    'schema':{'const':'architecture-technical-expert-labels/0.1'},
    'classification':{'const':'synthetic'},
    'corpus_sha256':SHA,
    'assurance':{'const':'REVIEWER_IDENTITIES_SELF_DECLARED_NOT_AUTHENTICATED'},
    'reviews':arr(LABEL),
})

LIMITATIONS = (
    'Reviewers identify themselves; IAF cannot verify that identities are genuine or independent.',
    'Agreement on synthetic human-authored requirements does not establish semantic accuracy on real architectures.',
    'Only unanimous, determinate checks enter the contingency comparison; disagreement is not silently resolved.',
    'No findings constitute architecture approval.',
)


def blank_template(bench_result):
    return {
        'schema':'architecture-technical-expert-labels/0.1',
        'classification':'synthetic',
        'corpus_sha256':bench_result['corpus_sha256'],
        'assurance':'REVIEWER_IDENTITIES_SELF_DECLARED_NOT_AUTHENTICATED',
        'reviews':[],
    }


def compare(labels, bench_result):
    validate(labels,LABELS)
    if labels['corpus_sha256']!=bench_result['corpus_sha256']:
        fail('EXPERT_STALE','Review labels must match the exact benchmark corpus version')
    if len(labels['reviews'])>200:
        fail('EXPERT_LIMIT','At most 200 blind reviewer labels per comparison')
    pairs={(case['case_id'],c['check_id']):c['flagged'] for case in bench_result['cases'] for c in case['checks']}
    votes={p:[] for p in pairs}
    seen=set()
    for review in labels['reviews']:
        key=(review['case_id'],review['check_id'])
        if key not in votes:
            fail('EXPERT_REFERENCE','Reviewer pointed to an unknown or stale technical check')
        triplet=(*key,review['reviewer_id'])
        if triplet in seen:
            fail('EXPERT_DUPLICATE','A reviewer cannot provide multiple judgments for the same check')
        seen.add(triplet)
        if len(review['rationale'].strip())<12 or len(review['rationale'])>2000:
            fail('EXPERT_RATIONALE','Review needs a substantive short rationale')
        try:
            date.fromisoformat(review['reviewed_on'])
            if len(review['reviewed_on']) != 10:
                raise ValueError
        except ValueError:
            fail('EXPERT_DATE','Review date must be a valid YYYY-MM-DD')
        votes[key].append(review)
    counts={'tp':0,'tn':0,'fp':0,'fn':0}
    agreements=0;disagreements=0;incomplete=0;undetermined=0
    for pair, entries in votes.items():
        if len(entries)<2:
            incomplete+=1
            continue
        # Distinct IDs are checked, but identity and organizational independence are not.
        unique={x['judgment'] for x in entries}
        if len(unique)>1:
            disagreements+=1
            continue
        only=next(iter(unique))
        if only=='UNDETERMINED':
            undetermined+=1
            continue
        agreements+=1
        flagged=pairs[pair]
        predicted=only=='TENSION'
        counts['tp' if flagged and predicted else 'tn' if not flagged and not predicted else 'fp' if flagged else 'fn']+=1
    return {
        'schema':'architecture-expert-comparison-result/0.1',
        'corpus_sha256':labels['corpus_sha256'],
        'labels_sha256':digest(labels),
        'review_submissions':len(labels['reviews']),
        'total_checks':len(pairs),
        'self_declared_consensus_checks':agreements,
        'reviewer_disagreement_checks':disagreements,
        'undetermined_consensus_checks':undetermined,
        'insufficient_review_checks':incomplete,
        'contingency_vs_self_declared_consensus':counts if agreements else None,
        'independent_reviewer_identity':'NOT_AUTHENTICATED',
        'independent_architecture_accuracy':'NOT_ESTABLISHED',
        'human_approval':'NOT_RECORDED',
        'limitations':list(LIMITATIONS),
    }


def render(summary):
    counts=summary['contingency_vs_self_declared_consensus']
    lines=[tr('# IAF — Comparison with reviewer opinions (not authenticated)'), '',
           tr('Opinions submitted: **{submitted}**; declared agreements: **{agreements}** / {total} checks.').format(
               submitted=summary['review_submissions'], agreements=summary['self_declared_consensus_checks'], total=summary['total_checks']),
           tr('Disagreements: {disagreements}; undetermined: {undetermined}; insufficient coverage: {insufficient}.').format(
               disagreements=summary['reviewer_disagreement_checks'], undetermined=summary['undetermined_consensus_checks'],
               insufficient=summary['insufficient_review_checks']), '']
    if counts is None:
        lines.append(tr('**No comparison score can be computed**: two concordant, determinate opinions are missing for each unevaluated point.'))
    else:
        lines.append(tr('Comparison with **self-declared** consensus, not with an independent truth: {counts}').format(
            counts=', '.join(f'{k}={v}' for k,v in counts.items())))
    lines.extend(['', tr('**Independent architectural validity: NOT ESTABLISHED.**'), ''])
    # Limitations are stored in English in the result; known ones are translated at render time.
    lines.extend('- '+tr(x) for x in summary['limitations'])
    return '\n'.join(lines)+'\n'


def read_labels(path):
    p=Path(path)
    if not p.is_file() or p.stat().st_size>MAX_BYTES:
        fail('EXPERT_LIMIT','Missing or oversized expert labels')
    return read_json(p)
