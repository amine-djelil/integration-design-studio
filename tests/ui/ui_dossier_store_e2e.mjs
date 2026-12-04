// v1.27.0 (ADR-033 step 3): one dossier store, one decision record, migration of older dossiers.
// Usage: node ui_dossier_store_e2e.mjs <worktree> [python]   (run from a folder where jsdom resolves)
// The script starts the demo server itself, because the journey restarts it around the migration:
//   1. a root in the pre-1.27 layout (tests/dossier_fixtures.py): "/" announces the migration and
//      marks rows read-only; "/review#case=r-..." shows the review read-only (no decision form);
//   2. `iaf migrate-dossiers --apply`;
//   3. same root: no banner; "/#project=p-..." and "/review#case=r-..." still open the dossiers;
//      a review decision with conditions is recorded from the form (declared, not authenticated).
import { JSDOM } from 'jsdom';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn, execFileSync } from 'node:child_process';

const tree = process.argv[2], python = process.argv[3] || 'python3', ui = tree + '/iaf/ui';
const env = { ...process.env, PYTHONPATH: tree };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const out = {};
let page, server;
const fail = m => { console.error('FAIL:', m, '| notice =', page?.window.document.getElementById('notice')?.textContent); console.log(JSON.stringify(out, null, 1)); server?.kill(); process.exit(1); };

async function start(root) {
  server = spawn(python, ['-m', 'iaf', 'app', '--demo', '--root', root], { env, cwd: tree });
  let text = '';
  server.stdout.on('data', d => { text += d; });
  for (let i = 0; i < 100 && !/"url"/.test(text); i++) await sleep(100);
  const url = JSON.parse(text.split('\n')[0]).url;
  return url;
}
async function stop() { server.kill(); await sleep(300); }

function open(base, where, html, scripts, hooks = '') {
  const markup = fs.readFileSync(ui + '/' + html, 'utf8').replace(/<script src="\/[a-z-]+\.js"[^>]*><\/script>/g, '');
  const dom = new JSDOM(markup, { url: base + where, runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  w.fetch = (p, init) => fetch(base + p, init);
  w.confirm = () => true;
  w.went = [];
  const navigation = scripts.includes('home.js') ? 'go = url => window.went.push(url);' : '';
  w.eval(['i18n.js', ...scripts].map(s => fs.readFileSync(ui + '/' + s, 'utf8')).join('\n;\n') + '\n;\n' + navigation + hooks);
  page = dom;
  return { w, doc: w.document, $: id => w.document.getElementById(id) };
}
const HOME = ['app.js', 'home.js', 'dossier-store.js'];
const REVIEW = ['review.js', 'review-forms.js', 'dossier-store.js'];

const root = fs.mkdtempSync(path.join(os.tmpdir(), 'iaf-store-e2e-'));
const ids = JSON.parse(execFileSync(python, [tree + '/tests/dossier_fixtures.py', root], { env, cwd: tree }).toString().trim().split('\n').pop());
out.ids = ids;

// ---------------------------------------------------------------- 1. legacy layout, read-only
let base = await start(root);
let s = open(base, '/', 'index.html', HOME);
await sleep(2500);
out.banner = s.$('migration-banner')?.textContent || null;
if (!/6 dossier\(s\) from an earlier version are read-only/.test(out.banner || '')) fail('migration banner expected');
if (!/iaf migrate-dossiers/.test(out.banner)) fail('banner must give the command');
out.legacy_rows = [...s.$('projects').querySelectorAll('button small')].map(x => x.textContent);
if (out.legacy_rows.length !== 4 || !out.legacy_rows.every(t => /read-only until migrated/.test(t))) fail('legacy rows must be marked read-only');

s = open(base, '/review#case=' + ids.review_full, 'review.html', REVIEW);
await sleep(2500);
out.legacy_review_panel = s.$('review-decision')?.textContent || null;
if (!/read-only until it is migrated/.test(out.legacy_review_panel || '')) fail('legacy review must say read-only');
if (s.$('review-decision-form')) fail('no decision form on a legacy review');
await stop();

// ---------------------------------------------------------------- 2. migration
const report = JSON.parse(execFileSync(python, ['-m', 'iaf', 'migrate-dossiers', '--root', root, '--apply'], { env, cwd: tree }).toString());
out.migration = { status: report.status, counts: report.counts };
if (report.status !== 'MIGRATED' || report.counts.migrated !== 6) fail('migration');

// ---------------------------------------------------------------- 3. unified store, same URLs
base = await start(root);
s = open(base, '/#project=' + ids.design_decided, 'index.html', HOME, 'window.__current = () => current;');
await sleep(4000);
out.banner_after = s.$('migration-banner')?.textContent || null;
if (out.banner_after) fail('no banner once migrated');
out.opened_project = s.w.__current()?.id;
if (out.opened_project !== ids.design_decided) fail('/#project= must open the migrated design dossier');
out.rows_after = [...s.$('projects').querySelectorAll('button small')].map(x => x.textContent);
if (out.rows_after.some(t => /read-only/.test(t))) fail('migrated rows are writable');

s = open(base, '/review#case=' + ids.review_full, 'review.html', REVIEW);
await sleep(2500);
const form = s.$('review-decision-form');
if (!form) fail('decision form expected on a migrated review');
out.records_before = s.doc.querySelectorAll('#review-decision-records li').length;
s.$('review-decision-outcome').value = 'approve_with_exceptions';
s.$('review-decision-rationale').value = 'Synthetic decision for the e2e check.';
s.$('review-decision-conditions').value = 'Document the acknowledgement contract\nName the ERP owner';
s.$('review-decision-minutes').value = 'Synthetic meeting, no real people.';
form.dispatchEvent(new s.w.Event('submit', { cancelable: true }));
await sleep(1000);
s.$('review-decision-confirm').checked = true;
s.$('review-decision-form').dispatchEvent(new s.w.Event('submit', { cancelable: true }));
await sleep(2500);
out.notice = s.$('notice').textContent;
if (!/declared, not authenticated/.test(out.notice)) fail('record saved notice');
out.records = [...s.doc.querySelectorAll('#review-decision-records li strong')].map(x => x.textContent);
if (out.records.length !== 1 || !/approve_with_exceptions/.test(out.records[0]) || !/declared by/.test(out.records[0])) fail('record listed');
const token = (await (await fetch(base + '/api/bootstrap')).json()).token;
const record = await (await fetch(base + '/api/review/cases/' + ids.review_full, { headers: { 'X-IAF-Token': token } })).json();
out.api = { approval: record.approval.status, schema: record.decisions[0].schema, conditions: record.decisions[0].exceptions };
if (record.approval.status !== 'DECLARED_NOT_AUTHENTICATED' || record.decisions[0].schema !== 'iaf-dossier-decision/0.1') fail('API record');
if (record.metadata.human_approval !== 'NOT_RECORDED') fail('the case itself stays immutable');
await stop();
fs.rmSync(root, { recursive: true, force: true });
console.log(JSON.stringify(out, null, 1));
console.log('OK ui_dossier_store_e2e');
