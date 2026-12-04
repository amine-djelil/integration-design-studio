"""Reproducible synthetic applicability corpus and OPTIONAL declared expert reviews.

Synthetic expectations are maintainer-authored software tests, not independent
architect judgements. Reviewer identity/independence cannot be authenticated.
"""
from datetime import date
from pathlib import Path

from .context_rules import (CLASSIFICATIONS, _scalar, _unique,
                            applicability, check_rulebook, read_input)
from .i18n import tr
from .model import ID, SHA, STR, arr, digest, fail, obj, read_json, validate
from .store import atomic_json

EXPECTED = {'APPLICABLE', 'NOT_APPLICABLE', 'UNDETERMINED'}
FACT_SYNTHETIC = obj({'facet': ID, 'value': {}})
CASE = obj({
    'id': ID, 'title': STR, 'scenario': STR,
    'facts': arr(FACT_SYNTHETIC),
    'expected': arr(obj({'rule_id': ID, 'applicability': {'enum': sorted(EXPECTED)}}), 1),
})
CORPUS = obj({
    'schema': {'const': 'contextual-rule-corpus/0.1'},
    'id': ID, 'classification': {'enum': sorted(CLASSIFICATIONS)},
    'rulebook_sha256': SHA, 'cases': arr(CASE, 1),
})
LABEL = obj({
    'case_id': ID, 'rule_id': ID, 'reviewer_id': ID,
    'reviewed_on': STR, 'applicability': {'enum': sorted(EXPECTED)},
    'rationale': STR,
})
LABELS = obj({
    'schema': {'const': 'contextual-expert-labels/0.1'},
    'corpus_sha256': SHA, 'reviews': arr(LABEL),
})


def check_corpus(corpus, book):
    validate(corpus, CORPUS)
    check_rulebook(book)
    if corpus['classification'] != book['classification']:
        fail('CORPUS_CLASSIFICATION', 'Corpus classification must match rulebook')
    if corpus['rulebook_sha256'] != digest(book):
        fail('CORPUS_STALE_RULEBOOK', 'Corpus must pin the exact rulebook')
    if len(corpus['cases']) > 60:
        fail('CORPUS_LIMIT', 'Bound synthetic corpus to at most 60 scenarios')
    _unique([x['id'] for x in corpus['cases']])
    rule_ids = set(x['id'] for x in book['rules'])
    for case in corpus['cases']:
        _unique([x['facet'] for x in case['facts']])
        if any(not _scalar(x['value']) for x in case['facts']):
            fail('CORPUS_FACT', 'Scenario facts must be bounded scalars')
        ids = [x['rule_id'] for x in case['expected']]
        _unique(ids)
        if set(ids) != rule_ids:
            fail('CORPUS_EXPECTED', 'Every scenario must declare expectations for every catalogued rule')
    return corpus


def evaluate_corpus(book, corpus, expert_labels=None):
    check_corpus(corpus, book)
    rows = []
    for case in corpus['cases']:
        facts = {x['facet']: x for x in case['facts']}
        expected = {x['rule_id']: x['applicability'] for x in case['expected']}
        for rule in book['rules']:
            actual = applicability(rule, facts)
            rows.append({'case_id': case['id'], 'rule_id': rule['id'],
                         'actual': actual, 'synthetic_expected': expected[rule['id']],
                         'match': actual == expected[rule['id']]})
    mismatches = [r for r in rows if not r['match']]
    result = {
        'schema': 'contextual-rule-corpus-result/0.1',
        'corpus_id': corpus['id'], 'corpus_sha256': digest(corpus),
        'rulebook_sha256': digest(book), 'classification': corpus['classification'],
        'pairs': rows, 'synthetic_cases': len(corpus['cases']),
        'synthetic_expectations_checked': len(rows),
        'synthetic_mismatches': mismatches,
        'software_check': 'MATCH' if not mismatches else 'MISMATCH',
        'architectural_validity': 'NOT_DECIDED', 'expert_review': 'NOT_PROVIDED',
    }
    if expert_labels is not None:
        result['expert_review'] = _review_labels(expert_labels, corpus, rows)
    return result


def _review_labels(labels, corpus, rows):
    validate(labels, LABELS)
    if labels['corpus_sha256'] != digest(corpus):
        fail('CORPUS_STALE_LABELS', 'Expert reviews must pin the exact corpus')
    case_rule = {(x['case_id'], x['rule_id']) for x in rows}
    seen = set()
    labels_by_pair = {}
    for vote in labels['reviews']:
        pair = (vote['case_id'], vote['rule_id'])
        key = (pair, vote['reviewer_id'])
        if pair not in case_rule or key in seen:
            fail('CORPUS_LABEL', 'Expert label has unknown pair or duplicate reviewer')
        seen.add(key)
        try:
            reviewed = date.fromisoformat(vote['reviewed_on'])
        except (TypeError, ValueError):
            fail('CORPUS_LABEL', 'Invalid label date')
        if reviewed > date.today() or reviewed.isoformat() != vote['reviewed_on']:
            fail('CORPUS_LABEL', 'Invalid/future label date')
        labels_by_pair.setdefault(pair, []).append(vote)
    incomplete = []
    disagreements = []
    consensus = []
    for item in rows:
        pair = (item['case_id'], item['rule_id'])
        votes = labels_by_pair.get(pair, [])
        if len(votes) < 2:
            incomplete.append({'case_id': pair[0], 'rule_id': pair[1], 'reviewer_count': len(votes)})
            continue
        values = {x['applicability'] for x in votes}
        if len(values) > 1:
            disagreements.append({'case_id': pair[0], 'rule_id': pair[1],
                                  'declared_votes': sorted(values), 'reviewer_count': len(votes)})
        else:
            consensus.append({'case_id': pair[0], 'rule_id': pair[1],
                              'declared_consensus': next(iter(values)),
                              'engine_agrees': next(iter(values)) == item['actual'],
                              'reviewer_count': len(votes)})
    return {'state': 'REVIEW_INCOMPLETE' if incomplete else
                     'DISAGREEMENTS_TO_ARBITRATE' if disagreements else 'DECLARED_CONSENSUS',
            'declared_labels': len(labels['reviews']), 'pairs_without_two_reviewers': incomplete,
            'disagreements': disagreements, 'consensus': consensus,
            'reviewer_identity_assurance': 'NOT_AUTHENTICATED',
            'reviewer_independence_assurance': 'NOT_AUTHENTICATED',
            'validation_claim': 'NONE'}


def render(result):
    lines = ['# ' + tr('IAF — Rule applicability corpus'), '',
             tr('Fictional scenarios: {cases}; pairs checked: {pairs}.').format(
                 cases=result['synthetic_cases'], pairs=result['synthetic_expectations_checked']),
             tr('Check of the fictional expectations: **{status}**.').format(status=result['software_check']),
             tr('This check does not measure the actual validity of the architecture recommendations.'), '',
             tr('| Fictional case | Rule | Fictional expectation | Engine | Agreement |'),
             '|---|---|---|---|---|']
    for row in result['pairs']:
        lines.append('| ' + ' | '.join(str(row[k]) for k in ('case_id','rule_id','synthetic_expected','actual','match')) + ' |')
    lines += ['', '## ' + tr('Independent opinions'), '']
    if result['expert_review'] == 'NOT_PROVIDED':
        lines += [tr('No independent opinion provided: **to be collected**.'),
                  tr('Each architect must qualify the applicability, explain their reasoning and cite the sources.'),
                  tr('Use two distinct reviewers per case/rule pair before reconciliation.'), '']
    else:
        review = result['expert_review']
        lines += [tr('State of the declared opinions: **{state}**.').format(state=review['state']),
                  tr('Pairs without two opinions: {missing}; disagreements: {disagreements}.').format(
                      missing=len(review['pairs_without_two_reviewers']), disagreements=len(review['disagreements'])),
                  tr('Reviewer identity and independence: not authenticated.'), '']
    return '\n'.join(lines)


def review_form(book, corpus):
    lines = ['# ' + tr('Form — architecture qualification by experts'), '',
             tr('Two independent individual opinions before comparison. Fill in identity, date and reasoning;'),
             tr('the answers are declarative and are not authenticated by IAF.'), '',
             tr('Corpus SHA-256: `{sha}`').format(sha=digest(corpus)), '']
    for case in corpus['cases']:
        lines += [f"## {case['id']} — {case['title']}", case['scenario'], '']
        for rule in book['rules']:
            lines += [f"- {rule['id']}: {rule['question']} — [APPLICABLE / NOT_APPLICABLE / UNDETERMINED]",
                      tr('  Justification and sources: ______________________________')]
        lines += ['']
    return '\n'.join(lines)


def run(rulebook_file, corpus_file, output, labels_file=None):
    book, corpus = read_input(rulebook_file), read_input(corpus_file)
    labels = read_input(labels_file) if labels_file else None
    result = evaluate_corpus(book, corpus, labels)
    target = Path(output)
    if target.exists():
        fail('OUTPUT_EXISTS', 'Corpus output directory exists')
    if result['classification'] != 'synthetic' and any((parent / '.git').exists() for parent in [target.resolve(), *target.resolve().parents]):
        fail('CORPUS_RESTRICTED_GIT', 'Internal/restricted corpus must not be written inside Git checkout')
    target.mkdir(parents=True)
    atomic_json(target/'result.json',result)
    atomic_json(target/'EXPERT-LABELS-TEMPLATE.json', {
        'schema':'contextual-expert-labels/0.1',
        'corpus_sha256':digest(corpus), 'reviews':[]})
    (target/'CORPUS-REPORT.md').write_text(render(result)+'\n',encoding='utf-8', newline='\n')
    (target/'EXPERT-REVIEW-FORM.md').write_text(review_form(book,corpus)+'\n',encoding='utf-8', newline='\n')
    return {'output':str(target),'software_check':result['software_check'],
            'synthetic_scenarios':result['synthetic_cases'],
            'synthetic_pairs':len(result['pairs']),
            'expert_review':result['expert_review'] if isinstance(result['expert_review'],str) else result['expert_review']['state']}
