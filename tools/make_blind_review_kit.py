"""Export the blind review packet for external architects (synthetic cases only).

The ZIP holds the synthetic source PPTX, scrubbed problem briefs with neutral option labels, the
fictional policies, START-HERE (English + French), the review form (English + French) and one blank
`expert-review-record/0.1` per case and reviewer slot. It holds no benchmark expectation, score,
assessment, decision rating or IAF output (tests/test_blind_review_kit.py greps the ZIP for every one).

The output is byte-for-byte deterministic: entry dates come from the pinned inputs, not the clock.
Use the benchmark and `tools/analyze_expert_reviews.py` only AFTER reviewers have submitted.
"""
import argparse
import hashlib
import json
from pathlib import Path
from string import Template
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from iaf.architecture_benchmark import check_manifest, _read_checked, _safe_child, expert_briefs, expert_review_form
from iaf.expert_campaign import MIN_CASES, MINUTES_PER_CASE, blank_record, kit_date, slots
from iaf.i18n import language
from iaf.model import digest, fail, read_json

TEMPLATES = Path(__file__).resolve().parent / 'blind_review_kit'
DEADLINE = '[DEADLINE — set by the maintainer]'
CONTACT = '[Your name, e-mail]'


def _json(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()


def start_here(name, manifest, briefs, reviewer_slots, deadline, contact):
    cases = manifest['cases']
    table = ['| Cas | Titre | Options |' if name.endswith('.fr.md') else '| Case | Title | Options |', '|---|---|---|']
    for row in briefs['cases']:
        table.append(f"| `{row['case_id']}` | {row['title']} | {', '.join(a['id'] for a in row['alternatives'])} |")
    hours = round(len(cases) * MINUTES_PER_CASE / 60, 1)
    text = Template((TEMPLATES / name).read_text(encoding='utf-8')).substitute(
        cases=len(cases), minutes_per_case=MINUTES_PER_CASE, total_hours=hours,
        min_cases=min(MIN_CASES, len(cases)),
        min_case_list=', '.join(f"`{c['id']}`" for c in cases[:MIN_CASES]),
        deadline=deadline, contact=contact, slot_list=', '.join(f'`{s}`' for s in reviewer_slots),
        case_table='\n'.join(table), manifest_sha=digest(manifest))
    return text.encode()


def build(manifest_file, output, reviewer_slots=3, deadline=DEADLINE, contact=CONTACT):
    path = Path(manifest_file)
    if not path.is_file() or path.stat().st_size > 2 * 1024 * 1024:
        fail('BENCHMARK_INPUT', 'Missing/oversized manifest')
    manifest = read_json(path)
    check_manifest(manifest)
    root = path.parent.resolve()
    out = Path(output)
    if out.exists():
        fail('OUTPUT_EXISTS', 'Do not overwrite an existing blind review kit')
    names = slots(reviewer_slots)
    briefs = expert_briefs(manifest, root)
    with language('fr'):
        form_fr = expert_review_form(manifest, briefs, MINUTES_PER_CASE)
    to_add = {
        'EXPERT-BRIEFS.json': _json(briefs),
        'EXPERT-REVIEW-FORM.md': (expert_review_form(manifest, briefs, MINUTES_PER_CASE) + '\n').encode(),
        'EXPERT-REVIEW-FORM.fr.md': (form_fr + '\n').encode(),
        'organization-pack.json': _read_checked(_safe_child(root, 'organization-pack.json'), manifest['organization_pack_sha256']).read_bytes(),
        'sources/fictional-policy-register.md': _safe_child(root, 'sources/fictional-policy-register.md').read_bytes(),
        'START-HERE.md': start_here('START-HERE.md', manifest, briefs, names, deadline, contact),
        'START-HERE.fr.md': start_here('START-HERE.fr.md', manifest, briefs, names, deadline, contact),
    }
    for case, row in zip(manifest['cases'], briefs['cases']):
        p = _safe_child(root, case['directory'], True)
        source = _read_checked(_safe_child(p, 'source.pptx'), case['inputs']['source.pptx'])
        to_add[f"{case['directory']}/source.pptx"] = source.read_bytes()
        for slot in names:
            to_add[f"returns/{slot}/{case['id']}.record.json"] = _json(
                blank_record(case['id'], slot, [a['id'] for a in row['alternatives']]))
    checks = ['# SHA-256 of every distributed file']
    for n, b in sorted(to_add.items()):
        checks.append(hashlib.sha256(b).hexdigest() + '  ' + n)
    to_add['SHA256SUMS.txt'] = ('\n'.join(checks) + '\n').encode()
    stamp = kit_date(manifest, root)
    with ZipFile(out, 'x', ZIP_DEFLATED, compresslevel=9) as z:
        for name, contents in sorted(to_add.items()):
            info = ZipInfo(name, stamp)
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            info.create_system = 3  # Unix, on every OS: the kit bytes must not depend on where it is built
            z.writestr(info, contents)
    return {'file': str(out), 'sha256': hashlib.sha256(out.read_bytes()).hexdigest(),
            'cases': len(manifest['cases']), 'files': len(to_add), 'reviewer_slots': names,
            'entry_date': '%04d-%02d-%02d' % stamp[:3],
            'source_classification': 'synthetic', 'reviewer_expectations': 'EXCLUDED', 'iaf_outputs': 'EXCLUDED'}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument('--manifest', required=True)
    p.add_argument('--output', required=True, help='New ZIP file (never overwritten)')
    p.add_argument('--reviewer-slots', type=int, default=3, help='Blank records per case: R1..Rn (default 3)')
    p.add_argument('--deadline', default=DEADLINE, help='Text shown as the deadline in START-HERE')
    p.add_argument('--contact', default=CONTACT, help='Text shown as the return address in START-HERE')
    args = p.parse_args()
    print(json.dumps(build(args.manifest, args.output, args.reviewer_slots, args.deadline, args.contact), indent=2))
