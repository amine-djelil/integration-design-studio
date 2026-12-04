"""Maintainer side of the blind external review (run only AFTER reviewers have submitted).

  prepare  check every blind (phase-A) record, fingerprint it in BLIND-RECEIPT.json, run IAF on the same
           synthetic cases, and write for each reviewer a pinned phase-B record + matching sheet.
  analyze  re-check the receipt and the IAF results, refuse any phase-B record whose blind content
           changed, then compute concordance, omissions, false positives and inter-reviewer agreement
           per case and across reviewers, with the publication gate (>= 2 reviewers on >= 3 common cases).

Records hold reviewers' declarations: keep received files outside the public repository unless every
reviewer agreed to publication.
"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from iaf import __version__
from iaf.architecture_benchmark import check_manifest
from iaf.expert_campaign import (campaign, check_blind_submission, check_phase_b, iaf_results, matching_sheet, pin,
                                 receipt_sha256, render_campaign)
from iaf.expert_metrics import render
from iaf.model import FrameworkError, digest, fail, read_json
from iaf.store import atomic_json


def _records(folder):
    folder = Path(folder)
    if not folder.is_dir():
        fail('EXPERT_INPUT', 'Missing records directory: ' + str(folder))
    found = {}
    for path in sorted(folder.rglob('*.record.json')):
        raw = path.read_bytes()
        try:
            record = json.loads(raw.decode('utf-8'))
        except ValueError:
            fail('EXPERT_RECORD', 'Not valid UTF-8 JSON: ' + str(path))
        if not isinstance(record, dict):
            fail('EXPERT_RECORD', 'A record must be a JSON object: ' + str(path))
        key = (record.get('reviewer_id'), record.get('case_id'))
        if key in found:
            fail('EXPERT_RECORD', 'Two records for reviewer %s on case %s' % key)
        found[key] = (path, raw, record)
    return found


def _manifest(path):
    path = Path(path)
    manifest = read_json(path)
    check_manifest(manifest)
    return manifest, path.parent


def prepare(manifest_file, submissions, output):
    manifest, root = _manifest(manifest_file)
    out = Path(output)
    if out.exists():
        fail('OUTPUT_EXISTS', 'Work directory already exists')
    results = iaf_results(manifest, root)
    received = _records(submissions)
    if not received:
        fail('EXPERT_INPUT', 'No *.record.json submission found')
    receipt = []
    for (reviewer, case_id), (path, raw, record) in sorted(received.items()):
        if case_id not in results:
            fail('EXPERT_RECORD', 'Unknown case id in ' + path.name)
        check_blind_submission(record, case_id, results[case_id]['option_key'].values())
        receipt.append({'reviewer_id': reviewer, 'case_id': case_id, 'sha256': receipt_sha256(raw)})
        target = out / 'blind' / reviewer / (case_id + '.record.json')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        phase_b = out / 'phase-b' / reviewer
        atomic_json(phase_b / (case_id + '.record.json'), pin(record, results[case_id]['result']))
        (phase_b / (case_id + '.MATCHING-SHEET.md')).write_text(
            matching_sheet(case_id, results[case_id]['title'], results[case_id]['result'],
                           results[case_id]['option_key'], record), encoding='utf-8', newline='\n')
    for case_id, entry in results.items():
        atomic_json(out / 'iaf' / case_id / 'result.json', entry['result'])
    atomic_json(out / 'OPTION-KEY.json', {c: e['option_key'] for c, e in sorted(results.items())})
    atomic_json(out / 'BLIND-RECEIPT.json', {
        'schema': 'expert-review-blind-receipt/0.1', 'iaf_version': __version__, 'manifest_sha256': digest(manifest),
        'iaf_result_sha256': {c: digest(e['result']) for c, e in sorted(results.items())}, 'records': receipt})
    return {'output': str(out), 'blind_records': len(receipt),
            'reviewers': sorted({r['reviewer_id'] for r in receipt}),
            'next': 'Send each reviewer phase-b/<reviewer>/ (pinned records + matching sheets) and nothing else.'}


def analyze(manifest_file, workdir, completed, output):
    manifest, root = _manifest(manifest_file)
    work = Path(workdir)
    target = Path(output)
    if target.exists():
        fail('OUTPUT_EXISTS', 'Analysis output already exists')
    receipt = read_json(work / 'BLIND-RECEIPT.json')
    if receipt['manifest_sha256'] != digest(manifest):
        fail('EXPERT_STALE', 'The benchmark manifest changed since the blind receipt')
    results = iaf_results(manifest, root)
    for case_id, sha in receipt['iaf_result_sha256'].items():
        if digest(results[case_id]['result']) != sha:
            fail('EXPERT_STALE', 'IAF output for %s changed since the blind receipt: analyse with IAF %s' % (case_id, receipt['iaf_version']))
    blind = {}
    for row in receipt['records']:
        raw = (work / 'blind' / row['reviewer_id'] / (row['case_id'] + '.record.json')).read_bytes()
        if receipt_sha256(raw) != row['sha256']:
            fail('EXPERT_TAMPERED', 'Blind record changed after receipt: %s/%s' % (row['reviewer_id'], row['case_id']))
        blind[(row['reviewer_id'], row['case_id'])] = json.loads(raw.decode('utf-8'))
    done = _records(completed)
    cases = {c: {'title': e['title'], 'result': e['result'], 'records': []} for c, e in results.items()}
    missing = []
    for key, record in sorted(blind.items()):
        if key not in done:
            missing.append({'reviewer_id': key[0], 'case_id': key[1]})
            continue
        cases[key[1]]['records'].append(check_phase_b(record, done[key][2], results[key[1]]['result']))
    extra = sorted(set(done) - set(blind))
    if extra:
        fail('EXPERT_RECORD', 'Phase-B record without a blind receipt: %s/%s' % extra[0])
    summary = campaign(cases)
    summary['phase_b_missing'] = missing
    summary['iaf_version'] = receipt['iaf_version']
    target.mkdir(parents=True)
    atomic_json(target / 'CAMPAIGN-METRICS.json', summary)
    (target / 'CAMPAIGN-METRICS.md').write_text(render_campaign(summary), encoding='utf-8', newline='\n')
    for case in summary['cases']:
        (target / ('EXPERT-METRICS-' + case['case_id'] + '.md')).write_text(render(case['metrics']), encoding='utf-8', newline='\n')
    return {'output': str(target), **summary['summary'], 'phase_b_missing': len(missing)}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest='step', required=True)
    a = sub.add_parser('prepare', help='Receipt the blind records, run IAF, write phase-B records and matching sheets')
    a.add_argument('--manifest', required=True)
    a.add_argument('--submissions', required=True, help='Folder with the received <case>.record.json files (any depth)')
    a.add_argument('--output', required=True, help='New work directory, outside the repository')
    b = sub.add_parser('analyze', help='Compute concordance, omissions, false positives and agreement')
    b.add_argument('--manifest', required=True)
    b.add_argument('--workdir', required=True, help='Work directory written by prepare')
    b.add_argument('--completed', required=True, help='Folder with the returned phase-B records')
    b.add_argument('--output', required=True, help='New report directory')
    args = p.parse_args()
    try:
        if args.step == 'prepare':
            answer = prepare(args.manifest, args.submissions, args.output)
        else:
            answer = analyze(args.manifest, args.workdir, args.completed, args.output)
    except FrameworkError as exc:
        print(json.dumps({'error': exc.code, 'message': str(exc)}), file=sys.stderr)
        raise SystemExit(4)
    print(json.dumps(answer, indent=2))
