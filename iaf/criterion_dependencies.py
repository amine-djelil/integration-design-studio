"""Explicit architecture criterion dependencies and review impact, never causal inference.

Edges say a dependent criterion needs review when its prerequisite changes. They
DO NOT imply a derived rating, compliance verdict or automatically propagated risk.
"""
from collections import defaultdict, deque
from html import escape
from .model import ID, SHA, STR, arr, digest, fail, obj, validate
from .assurance import SCOPE_NOTICE
from .i18n import tr

EDGE = obj({'prerequisite_id': ID, 'dependent_id': ID, 'reason': STR, 'owner': STR})
REQUEST = obj({'schema': {'const': 'criterion-dependencies/0.1'},
               'id': ID, 'decision_request_sha256': SHA,
               'classification': {'enum': ['synthetic', 'internal', 'restricted']},
               'edges': arr(EDGE, 1)})


def check(dependencies, decision, review):
    validate(dependencies, REQUEST)
    sha = digest(decision)
    if dependencies['decision_request_sha256'] != sha or review['request_sha256'] != sha:
        fail('DEPENDENCIES_STALE', 'Dependencies must match the reviewed decision SHA')
    if dependencies['classification'] != decision['classification'] or dependencies['classification'] != review['classification']:
        fail('DEPENDENCIES_CLASSIFICATION', 'Input classifications must match')
    criteria = {row['id'] for row in decision['options']['criteria']}
    if len(dependencies['edges']) > 120:
        fail('DEPENDENCIES_LIMIT', 'At most 120 edges')
    graph = defaultdict(list)
    pairs = set()
    for edge in dependencies['edges']:
        a, b = edge['prerequisite_id'], edge['dependent_id']
        if a not in criteria or b not in criteria or a == b:
            fail('DEPENDENCIES_REFERENCE', 'Unknown criterion or self-dependency')
        if (a, b) in pairs:
            fail('DEPENDENCIES_DUPLICATE', 'Duplicate dependency edge')
        pairs.add((a, b))
        graph[a].append(b)
    state = {}
    def visit(node):
        if state.get(node) == 1:
            fail('DEPENDENCIES_CYCLE', 'Criterion dependency graph contains a cycle')
        if state.get(node) == 2:
            return
        state[node] = 1
        for next_node in sorted(graph[node]):
            visit(next_node)
        state[node] = 2
    for node in sorted(criteria):
        visit(node)
    return graph


def evaluate(dependencies, decision, review):
    graph = check(dependencies, decision, review)
    criteria = {row['criterion_id']: row for row in decision['criterion_links']}
    edge_info = {(e['prerequisite_id'], e['dependent_id']): e for e in dependencies['edges']}
    scenarios = []
    stress = review.get('stress_analysis')
    if stress:
        for scenario in stress['scenarios']:
            affected = set(scenario['affected_criterion_ids'])
            reached = {}
            pending = deque([(cid, [cid]) for cid in sorted(affected)])
            while pending:
                source, path = pending.popleft()
                for dest in sorted(graph[source]):
                    if dest in affected or dest in reached:
                        continue
                    next_path = path + [dest]
                    reached[dest] = next_path
                    pending.append((dest, next_path))
            tasks = []
            for dest in sorted(reached):
                info = criteria[dest]
                path = reached[dest]
                tasks.append({'criterion_id': dest, 'importance': info['importance'],
                              'owner': info['owner'], 'question': info['question'],
                              'requirement_ids': info['requirement_ids'],
                              'control_ids': info['control_ids'],
                              'path': path, 'path_edge_rationales': [edge_info[(a, b)]['reason']
                                                                  for a, b in zip(path, path[1:])],
                              'status': 'REASSESSMENT_REQUIRED_NOT_EVALUATED'})
            scenarios.append({'scenario_id': scenario['scenario_id'],
                              'directly_assessed': sorted(affected),
                              'indirect_reassessment_tasks': tasks,
                              'unverified_dependency_count': len(tasks)})
    return {'schema': 'criterion-dependency-result/0.1', 'id': dependencies['id'],
            'decision_request_sha256': digest(decision), 'decision_result_sha256': digest(review),
            'dependencies_sha256': digest(dependencies), 'classification': dependencies['classification'],
            'edges': dependencies['edges'], 'scenarios': scenarios,
            'status': 'HUMAN_DEPENDENCY_REVIEW_REQUIRED',
            'causality': 'EXPLICITLY_AUTHORED_UNVERIFIED',
            'rating_propagation': 'NEVER_PERFORMED', 'approval': 'NOT_RECORDED'}


def render(result):
    lines = [tr('# IAF — Dependencies between design criteria'), '', tr(SCOPE_NOTICE), '',
             tr('**Explicit graph, not deduced.** Indirect effects call for a reassessment;'),
             tr('they do not change the declared ratings or the evidence.'), '',
             tr('Decision: `{sha}`').format(sha=result['decision_request_sha256']),
             tr('Dependencies: `{sha}`').format(sha=result['dependencies_sha256']), '',
             tr('## Declared dependencies'), '']
    for row in result['edges']:
        lines.append('- `' + row['prerequisite_id'] + '` → `' + row['dependent_id'] + '` : '
                     + escape(row['reason']) + ' ' + tr('(owner: {owner})').format(owner=escape(row['owner'])))
    for scenario in result['scenarios']:
        lines += ['', tr('## Scenario {id}').format(id=escape(scenario['scenario_id'])), '',
                  tr('Criteria explicitly reassessed: {items}').format(items=', '.join(map(escape, scenario['directly_assessed']))), '']
        if not scenario['indirect_reassessment_tasks']:
            lines.append(tr('No additional indirect criterion in the declared graph.'))
        for item in scenario['indirect_reassessment_tasks']:
            lines.append(tr('- **{criterion}** — **NOT_EVALUATED**; path: {path}; owner: {owner}; requirements: {requirements}; controls: {controls}').format(
                criterion=escape(item['criterion_id']), path=' → '.join(map(escape, item['path'])), owner=escape(item['owner']),
                requirements=', '.join(map(escape, item['requirement_ids'])), controls=', '.join(map(escape, item['control_ids']))))
    lines += ['', tr('No automatic validation or decision.'), '']
    return '\n'.join(lines)


def render_design_annex(result):
    """Cross-referenced, non-approved HLD/detail-design annex, not a fabricated solution."""
    lines = [tr('# Architecture — design annex from the review'), '', tr(SCOPE_NOTICE), '',
             tr('Status: **DRAFT / HUMAN_REVIEW_REQUIRED**. This document is neither an approved HLD'),
             tr('nor a complete technical specification. No technology or configuration invented.'), '',
             tr('## HLD — context and alternatives'), '',
             tr('Review: `{sha}`').format(sha=result['request_sha256']),
             tr('Documentary source: `{sha}`').format(sha=result['source']['sha256']),
             (tr('Proposed option (not approved): {option}').format(option=str(result['candidate'])) if result['candidate']
              else tr('Proposed option (not approved): none')), '',
             tr('## HLD — decision criteria'), '']
    for c in result['criteria']:
        lines.append(tr('- **{criterion}** ({importance}): {question}; requirements: {requirements}; declared owner: {owner}').format(
            criterion=escape(c['criterion_id']), importance=escape(c['importance']), question=escape(c['question']),
            requirements=', '.join(map(escape, c['requirement_ids'])), owner=escape(c['owner'])))
    lines += ['', tr('## Detailed Design — expected verifications'), '']
    for r in result['matrix']:
        lines.append(tr('- `{option}/{criterion}`: evidence {status}; control(s): {controls}; plan: {plan}').format(
            option=r['option_id'], criterion=r['criterion_id'], status=r['evidence_status'],
            controls=', '.join(map(escape, r['control_ids'])), plan=escape(r['verification_plan'] or tr('To be specified'))))
    if 'dependency_analysis' in result:
        lines += ['', tr('## Dependencies and indirect impacts'), '',
                  tr('See `DEPENDENCY-REVIEW.md`: potential impacts to be qualified, never propagated automatically.')]
    lines += ['', tr('## Human decisions and limits'), '',
              tr('- Final arbitration: NOT RECORDED'),
              tr('- Semantic validation of the document: NOT ATTESTED'),
              tr('- Undocumented constraints: to be clarified before approval'), '']
    return '\n'.join(lines)
