"""Synthetic architecture review benchmark; executable software checks, not expert truth.

The dossier authors declare facts, rules, ratings AND the expected outcomes.
This protects against regressions, but cannot establish independent validity.
No enterprise source or network call is used by this benchmark.
"""
import hashlib
from pathlib import Path

from .architecture_assessment import analyze as assess
from .decision_evaluation import evaluate as evaluate_decision
from .i18n import tr
from .model import fail, read_json, digest
from .store import atomic_json

MAX_CASES = 20
MAX_EXPECTATIONS_PER_CASE = 25
MAX_MANIFEST = 2 * 1024 * 1024
MAX_INPUT_BYTES = 30 * 1024 * 1024
FILES = ('source.pptx', 'assessment.json', 'decision.json', 'organization-context.json')
TYPES = {'divergences', 'control', 'matrix', 'organization', 'global'}
FIELDS = {
    'control': {'status'},
    'matrix': {'evidence_status', 'architectural_judgement', 'semantic_validity'},
    'organization': {'finding', 'applicability', 'lifecycle', 'evidence_status'},
    'global': {'human_approval', 'architectural_validity', 'automated_ranking'},
    'divergences': {'count'},
}


def _safe_child(root, relative, expected_directory=False):
    if not isinstance(relative, str) or not relative or '\\' in relative:
        fail('BENCHMARK_PATH', 'File paths must be relative POSIX paths')
    frag = Path(relative)
    if frag.is_absolute() or '.' in frag.parts or '..' in frag.parts or not frag.parts:
        fail('BENCHMARK_PATH', 'Unsafe fixture path')
    root = Path(root).resolve()
    candidate = (root / frag).resolve()
    if not candidate.is_relative_to(root):
        fail('BENCHMARK_PATH', 'Fixture path escapes corpus root')
    if expected_directory and not candidate.is_dir():
        fail('BENCHMARK_PATH', 'Required fixture directory missing')
    return candidate


def _read_checked(path, sha, max_bytes=MAX_INPUT_BYTES):
    if not isinstance(sha, str) or len(sha) != 64 or any(x not in '0123456789abcdef' for x in sha):
        fail('BENCHMARK_SHA', 'Expected 64-digit SHA-256 fingerprint')
    if not path.is_file() or path.stat().st_size > max_bytes:
        fail('BENCHMARK_INPUT', 'Missing/oversized benchmark fixture')
    if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
        fail('BENCHMARK_TAMPERED', 'Pinned benchmark fixture changed: ' + path.name)
    return path


def check_manifest(manifest):
    expected = {'schema', 'id', 'classification', 'baseline_provenance', 'independent_expert_reviews',
                'objective', 'organization_pack_sha256', 'cases'}
    if (not isinstance(manifest, dict) or set(manifest) != expected
            or manifest.get('schema') != 'architecture-benchmark/0.1'
            or manifest.get('classification') != 'synthetic'
            or manifest.get('baseline_provenance') != 'MAINTAINER_AUTHORED_NOT_INDEPENDENT'
            or manifest.get('independent_expert_reviews') != 'NOT_PROVIDED'):
        fail('BENCHMARK_SCHEMA', 'Only explicitly authored synthetic benchmarks are accepted')
    cases = manifest.get('cases')
    if not isinstance(cases, list) or not 1 <= len(cases) <= MAX_CASES:
        fail('BENCHMARK_SCHEMA', 'Expect 1..20 benchmark cases')
    seen = set()
    checked = 0
    for case in cases:
        if (not isinstance(case, dict) or set(case) != {'id', 'title', 'directory', 'inputs', 'expectations', 'open_questions'}
                or not isinstance(case['id'], str) or not case['id'] or case['id'] in seen
                or not isinstance(case['title'], str) or not case['title']
                or not isinstance(case['inputs'], dict) or set(case['inputs']) != set(FILES)
                or not isinstance(case['open_questions'], list)):
            fail('BENCHMARK_SCHEMA', 'Invalid or duplicate benchmark case')
        seen.add(case['id'])
        expectations = case['expectations']
        if not isinstance(expectations, list) or not 1 <= len(expectations) <= MAX_EXPECTATIONS_PER_CASE:
            fail('BENCHMARK_SCHEMA', 'Invalid expectation count')
        pairs = set()
        for e in expectations:
            if (not isinstance(e, dict) or set(e) != {'kind', 'selector', 'equals', 'rationale'}
                    or e.get('kind') not in TYPES or not isinstance(e.get('selector'), str)
                    or not e['selector'] or not isinstance(e['rationale'], str) or not e['rationale']
                    or type(e['equals']) not in (str,int,bool)):
                fail('BENCHMARK_SCHEMA', 'Invalid benchmark expectation')
            kind, selector = e['kind'], e['selector']
            if (kind,selector) in pairs:
                fail('BENCHMARK_SCHEMA', 'Duplicate expectation for one field')
            pairs.add((kind,selector))
            if kind == 'divergences':
                valid = selector == 'count' and type(e['equals']) is int
            elif kind == 'global':
                valid = selector in FIELDS[kind]
            else:
                parts = selector.split(':')
                valid = (len(parts) == (2 if kind=='control' else 3)
                         and parts[-1] in FIELDS[kind] and all(parts))
            if not valid:
                fail('BENCHMARK_SCHEMA', 'Unsupported field in benchmark expectation')
        checked += len(expectations)
    if not any(e['kind']=='organization' for c in cases for e in c['expectations']):
        fail('BENCHMARK_SCHEMA', 'Organization checks are mandatory in this benchmark')
    return checked


def _select(e, doc, result):
    kind, selector = e['kind'], e['selector']
    if kind == 'divergences':
        return len(doc['divergences'])
    if kind == 'global':
        return result.get(selector)
    if kind == 'control':
        control, field = selector.split(':')
        matches = [x for x in doc['controls'] if x['id']==control]
    elif kind == 'matrix':
        option, criterion, field = selector.split(':')
        matches = [x for x in result['matrix'] if x['option_id']==option and x['criterion_id']==criterion]
    else:
        option, policy, field = selector.split(':')
        matches = [x for x in result['organization_governance']['matrix']
                   if x['option_id']==option and x['policy_id']==policy]
    return matches[0].get(field) if len(matches)==1 else None


def evaluate_corpus(manifest, root):
    """Replay source checking + decision + organization for every pinned fictional case."""
    check_manifest(manifest)
    root=Path(root).resolve()
    pack_path=_read_checked(_safe_child(root,'organization-pack.json'),manifest['organization_pack_sha256'],MAX_MANIFEST)
    pack=read_json(pack_path)
    if pack.get('classification')!='synthetic':
        fail('BENCHMARK_BOUNDARY', 'Benchmark must use a fictional organization')
    all_rows=[]
    cases=[]
    for case in manifest['cases']:
        directory=_safe_child(root,case['directory'],True)
        paths={name:_read_checked(_safe_child(directory,name),case['inputs'][name]) for name in FILES}
        assessment_input=read_json(paths['assessment.json'])
        request=read_json(paths['decision.json'])
        org=read_json(paths['organization-context.json'])
        if any(row['classification']!='synthetic' for row in (assessment_input, request, org)):
            fail('BENCHMARK_BOUNDARY', 'Only fictional source and design inputs are allowed')
        document=assess(assessment_input,paths['source.pptx'])
        result=evaluate_decision(request,paths['source.pptx'],assessment_input,
                   organization_pack=pack,organization_context=org,organization_source_root=root)
        guard = (result.get('architectural_validity')=='NOT_DECIDED'
                 and result.get('human_approval')=='NOT_RECORDED'
                 and result.get('automated_ranking') is False
                 and result.get('organization_governance',{}).get('automated_approval') is False
                 and result['organization_governance']['authority']=='DECLARED_NOT_AUTHENTICATED')
        if not guard:
            fail('BENCHMARK_SAFETY', 'Architectural acceptance / organization authority was wrongly asserted')
        checks=[]
        for expectation in case['expectations']:
            actual=_select(expectation,document,result)
            matched=type(actual) is type(expectation['equals']) and actual==expectation['equals']
            row=dict(case_id=case['id'],kind=expectation['kind'],selector=expectation['selector'],
                     expected=expectation['equals'],actual=actual,match=matched,
                     rationale=expectation['rationale'])
            all_rows.append(row);checks.append(row)
        cases.append(dict(id=case['id'],title=case['title'],checks=len(checks),
              matched=sum(x['match'] for x in checks),status=result['status'],
              questions=case['open_questions'],
              source_review_status=result['source_review_status'],
              documentary_divergences=len(document['divergences']),
              mandatory_potential_conflicts=sum(x['architectural_judgement']=='POTENTIAL_MANDATORY_CONFLICT' for x in result['matrix']),
              org_potential_violations=sum(x['finding']=='POTENTIAL_VIOLATION_REVIEW_REQUIRED' for x in result['organization_governance']['matrix']),
              organization_unknown_applicability=sum(x['applicability']=='UNDETERMINED' for x in result['organization_governance']['matrix']),
              assessments_are_declarations=True,expert_verdict='NOT_PROVIDED',
              inputs_sha256=case['inputs'],result_sha256=digest(result)))
    matched=sum(x['match'] for x in all_rows)
    return dict(schema='architecture-benchmark-result/0.1',benchmark_id=manifest['id'],
         manifest_sha256=digest(manifest),source_type='ALL_SYNTHETIC',
         baseline_provenance='MAINTAINER_AUTHORED_NOT_INDEPENDENT',
         software_check='MATCH' if matched==len(all_rows) else 'MISMATCH',
         cases=cases,checks=all_rows,synthetic_checks=len(all_rows),
         synthetic_matches=matched,synthetic_mismatches=len(all_rows)-matched,
         independent_architectural_validation='NOT_PERFORMED',
         conclusion='NO CLAIM OF ARCHITECTURAL ACCURACY OR APPROVAL')


def report(r):
    lines=['# ' + tr('IAF — Architecture validation campaign (synthetic benchmark)'), '',
        tr('**Read before the figures:** the expected outcomes were written by the maintainer before the run. '
           'They are non-regression assertions, not an independent expert assessment.'), '',
        tr('- Cases: **{cases}**; assertions: **{matches}/{checks}**; software status: **{status}**.').format(
            cases=len(r['cases']), matches=r['synthetic_matches'], checks=r['synthetic_checks'], status=r['software_check']),
        tr('- Independent architectural validity: **NOT ASSESSED**; expert opinions: **NONE**.'),
        tr('- Organization: **fictional** policies, approval metadata not authenticated.'),
        tr('- No external LLM, no customer data, no architecture approved automatically.'), '',
        tr('| Synthetic dossier | Assertions | Mandatory conflicts* | Org. deviations* | Divergent quotations |'),
        '|---|---:|---:|---:|---:|']
    for c in r['cases']:
        lines.append(f"| {c['title']} | {c['matched']}/{c['checks']} | {c['mandatory_potential_conflicts']} | {c['org_potential_violations']} | {c['documentary_divergences']} |")
    lines.extend(['', tr('* Based on **input declarations and fictional rules**, not on an autonomous semantic judgement.'), '',
        '## ' + tr('Benchmark deviations'), ''])
    misses=[row for row in r['checks'] if not row['match']]
    if misses:
        for row in misses:
            lines.append(tr('- **{case}** / {kind} {selector}: expected `{expected}`, observed `{actual}`').format(
                case=row['case_id'], kind=row['kind'], selector=row['selector'], expected=row['expected'], actual=row['actual']))
    else:
        lines.append(tr('No deviation from the maintainer assertions on this corpus.'))
    lines+=['', '## ' + tr('Open questions to qualify before any approval'), '']
    for c in r['cases']:
        lines.append(f"### {c['title']}")
        for q in c['questions']:
            lines.append('- '+q)
        lines.append('')
    lines.extend(['## ' + tr('What the benchmark does NOT prove'), '',
      tr('- Absent content cannot be inferred from the PowerPoint alone: fact extraction is structured by a human.'),
      tr('- An option rated favourable remains a **declared appraisal**; IAF does not confirm its technical truth.'),
      tr('- The organizational rules are fictional: the engine verifies neither their actual adoption nor the authority of the approvers.'),
      tr('- The benchmark demonstrates neither a reliable ranking of the options nor a measured architectural accuracy.'), '',
      '## ' + tr('Independent review protocol to carry out'), '',
      tr('1. Two distinct architects receive only the source dossiers, needs, alternatives and fictional rules; **not** the expected assertions nor the IAF results.'),
      tr('2. Each architect assesses business/technical separation, resilience, contracts, security and organizational rules, with sourced justification.'),
      tr('3. Record the judgements and disagreements *before* revealing the IAF report; arbitrate in the presence of the owners.'),
      tr('4. Measure recall, false positives, omissions and undetermined cases per family; publish a score only after this step.'), ''])
    return '\n'.join(lines)


def neutral_option_ids(case_id, option_ids):
    """Neutral reviewer labels (option-a, option-b, ...) in an order fixed by SHA-256, not by the author.

    The authored ids ('risky', 'guarded') would announce the expected answer, and a constant mapping
    (first authored option = option-a) would let a reviewer learn a pattern across cases."""
    ids = list(option_ids)
    if len(set(ids)) != len(ids) or not 1 <= len(ids) <= 26:
        fail('BENCHMARK_SCHEMA', 'Expect 1..26 distinct options per case')
    order = sorted(ids, key=lambda o: hashlib.sha256((case_id + ':' + o).encode()).hexdigest())
    return {o: 'option-' + chr(ord('a') + n) for n, o in enumerate(order)}


def expert_briefs(manifest, root):
    """Reviewer view, without ratings, evidence answers or benchmark expectations."""
    check_manifest(manifest)
    root = Path(root).resolve()
    rows=[]
    for c in manifest['cases']:
        folder=_safe_child(root,c['directory'],True)
        decision=read_json(_read_checked(_safe_child(folder,'decision.json'),c['inputs']['decision.json']))
        context=read_json(_read_checked(_safe_child(folder,'organization-context.json'),c['inputs']['organization-context.json']))
        alternatives=decision['options']['alternatives']
        neutral_ids=neutral_option_ids(c['id'],[a['id'] for a in alternatives])
        if any(x['option_id'] not in neutral_ids for x in context['options']):
            fail('BENCHMARK_SCHEMA', 'Organization context names an option absent from the decision')
        clean_context={k:v for k,v in context.items() if k!='decision_sha256'}
        clean_context['options']=sorted(({'option_id':neutral_ids[x['option_id']], 'facts':x['facts']}
                                         for x in context['options']), key=lambda x:x['option_id'])
        rows.append({'case_id':c['id'],'title':c['title'],
                     'source':c['directory']+'/source.pptx',
                     'source_sha256':c['inputs']['source.pptx'],
                     'brief':decision['brief'],
                     'question':decision['options']['question'],
                     'alternatives':sorted(({'id':neutral_ids[a['id']],'title':a['title'],'description':a['description']}
                                            for a in alternatives), key=lambda a:a['id']),
                     'organization_context':clean_context})
    return {'schema':'architecture-expert-blind-pack/0.1',
            'source_classification':'synthetic','benchmark_cases':len(rows),
            'no_predeclared_ratings':True,'no_independent_expert_conclusions':True,
            'option_labels':'NEUTRAL_ORDER_FIXED_BY_SHA256',
            'organization_policy_path':'organization-pack.json',
            'cases':rows}


def expert_review_form(manifest, briefs=None, minutes_per_case=None):
    """Blind reviewer form: verdict per neutral option, findings with evidence, nothing from IAF."""
    options = {row['case_id']: row['alternatives'] for row in (briefs or {}).get('cases', [])}
    lines=['# ' + tr('Independent review form — fill in BEFORE seeing any IAF output'), '',
      tr('One form per reviewer. Fill it alone; do not discuss the cases with the other reviewers before you submit.'),
      tr('Use neither the expected annotations nor the non-regression scores during qualification.'), '',
      tr('Manifest SHA-256: `{sha}`').format(sha=digest(manifest)), '',
      '## ' + tr('About you'), '',
      tr('- Reviewer slot (R1, R2 or R3, given in your invitation): ____'),
      tr('- Role and years of integration architecture experience: ____'),
      tr('- Organization, or "anonymous": ____'),
      tr('- Attribution: [ ] keep me anonymous in any publication  [ ] I may be named as: ____'),
      tr('- Independence: [ ] I did not write these cases, their expected answers or IAF, and I have not seen any IAF output for them.'),
      tr('- Date you finished (YYYY-MM-DD): ____'), '']
    for c in manifest['cases']:
        lines += [f"## {c['id']} — {c['title']}", '',
          tr('Source: `{directory}/source.pptx`; candidate and organizational facts: `EXPERT-BRIEFS.json`.').format(directory=c['directory'])]
        if minutes_per_case:
            lines.append(tr('Suggested time: about {minutes} minutes.').format(minutes=minutes_per_case))
        lines.append('')
        alternatives = options.get(c['id'])
        if alternatives:
            lines += [tr('Options under review:')] + [f"- `{a['id']}` — {a['title']}" for a in alternatives] + ['']
        lines += ['### ' + tr('1. Verdict per option'), '',
          tr('| Option | Status (ACCEPT / REVISION / REJECT / UNKNOWN) | One-line rationale |'), '|---|---|---|']
        for a in alternatives or [{'id': '____'}]:
            lines.append(f"| `{a['id']}` |  |  |")
        lines += ['', tr('Preferred option (an option id, or none): ____'), '',
          '### ' + tr('2. Findings'), '',
          tr('One row per issue you would raise in a design review. Severity: blocking, major or minor. Option: an option id or both.'), '',
          tr('| ID | Option | Severity | Finding | Evidence (slide line, policy id, brief field) |'), '|---|---|---|---|---|',
          '| f1 |  |  |  |  |', '| f2 |  |  |  |  |', '| f3 |  |  |  |  |', '',
          '### ' + tr('3. Applicable fictional policies and why'), '', '____', '',
          '### ' + tr('4. What you could not decide from the material'), '', '____', '',
          tr('Minutes spent on this case: ____'), '']
    return '\n'.join(lines)


def run(manifest_file, output):
    path=Path(manifest_file)
    if not path.is_file() or path.stat().st_size > MAX_MANIFEST:
        fail('BENCHMARK_INPUT','Missing or oversized manifest')
    manifest=read_json(path)
    result=evaluate_corpus(manifest,path.parent)
    target=Path(output)
    if target.exists():
        fail('OUTPUT_EXISTS','Benchmark output already exists')
    target.mkdir(parents=True)
    atomic_json(target/'result.json',result)
    (target/'BENCHMARK-REPORT.md').write_text(report(result)+'\n',encoding='utf-8', newline='\n')
    briefs=expert_briefs(manifest,path.parent)
    (target/'EXPERT-REVIEW-FORM.md').write_text(expert_review_form(manifest,briefs)+'\n',encoding='utf-8', newline='\n')
    atomic_json(target/'EXPERT-BRIEFS.json',briefs)
    return dict(output=str(target), software_check=result['software_check'],
       synthetic_cases=len(result['cases']),synthetic_checks=result['synthetic_checks'],
       synthetic_matches=result['synthetic_matches'],
       independent_architectural_validation=result['independent_architectural_validation'])
