// v1.27.1: decision records (iaf-dossier-decision/0.1) in the Studio ("/"), in English and French.
// Usage: node ui_studio_decision_e2e.mjs <worktree> [python]   (run from a folder where jsdom resolves)
// The script starts the demo server itself on a temporary root:
//   1. "/" (EN): synthetic case, save, record a "defer" decision from the review tab; the decision
//      area keeps the canonical decision and shows "Decision record #1" with its outcome, rationale,
//      version, time, DECLARED_NOT_AUTHENTICATED label and an INTACT chain;
//   2. "/?lang=fr": the same dossier, same fields, French wording;
//   3. the record is edited on disk: the Studio warns that the chain is BROKEN and hides the form.
import { JSDOM } from 'jsdom';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn } from 'node:child_process';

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
  return JSON.parse(text.split('\n')[0]).url;
}

function open(base, where, hooks = '') {
  const markup = fs.readFileSync(ui + '/index.html', 'utf8').replace(/<script src="\/[a-z-]+\.js"[^>]*><\/script>/g, '');
  const dom = new JSDOM(markup, { url: base + where, runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  w.fetch = (p, init) => fetch(base + p, init);
  w.confirm = () => true;
  w.went = [];
  w.eval(['i18n.js', 'app.js', 'home.js', 'dossier-store.js'].map(s => fs.readFileSync(ui + '/' + s, 'utf8')).join('\n;\n')
    + '\n;\ngo = url => window.went.push(url);\nwindow.__current = () => current; window.__load = id => load(id);\n' + hooks);
  page = dom;
  return { w, doc: w.document, $: id => w.document.getElementById(id) };
}
async function until(test, ms = 8000) {
  for (let i = 0; i < ms / 100; i++) { if (test()) return true; await sleep(100); }
  return false;
}
function view(s) {
  const box = s.$('studio-decision-records');
  if (!box) return null;
  return {
    chain: box.querySelector('.chain-status')?.dataset.chain,
    chain_text: box.querySelector('.chain-status')?.textContent,
    heads: [...box.querySelectorAll('li.decision-record strong')].map(x => x.textContent),
    text: box.textContent,
    alert: box.querySelector('[role=alert]')?.textContent || null,
    canonical: s.doc.querySelectorAll('#decisions > .decision').length,
  };
}

const root = fs.mkdtempSync(path.join(os.tmpdir(), 'iaf-studio-decision-e2e-'));
const base = await start(root);

// ---------------------------------------------------------------- 1. English: decide, see the record
let s = open(base, '/');
await sleep(1200);
s.$('example').click(); await sleep(400);
s.$('save').click();
if (!await until(() => s.w.__current()?.proposal)) fail('saved design with a proposal expected');
const id = s.w.__current().id;
out.before = view(s);
if (!out.before || out.before.chain !== 'EMPTY' || !/No decision record\./.test(out.before.text)) fail('empty record view before deciding');
s.$('decision-outcome').value = 'defer';
s.$('decision-rationale').value = 'Synthetic e2e rationale.';
s.$('decision-confirm').checked = true;
s.$('decision-form').dispatchEvent(new s.w.Event('submit', { cancelable: true }));
if (!await until(() => view(s)?.heads.length === 1)) fail('decision record listed after deciding');
out.en = view(s);
if (out.en.chain !== 'INTACT' || !/Record chain \(SHA-256\): INTACT/.test(out.en.chain_text)) fail('INTACT chain shown');
if (!/^Decision record #1 · defer · \d{4}-\d\d-\d\d \d\d:\d\d:\d\d · declared by /.test(out.en.heads[0])) fail('record head: outcome, time, declarant');
for (const needle of ['version 1', 'run run-', 'DECLARED_NOT_AUTHENTICATED · declared, not authenticated', 'Rationale: Synthetic e2e rationale.'])
  if (!out.en.text.includes(needle)) fail('record field missing: ' + needle);
if (out.en.canonical !== 1) fail('the canonical decision stays displayed');
if (out.en.alert) fail('no alert on an intact chain');

// ---------------------------------------------------------------- 2. French: same dossier, same fields
s = open(base, '/?lang=fr');
await sleep(1200);
s.w.__load(id);
if (!await until(() => view(s)?.heads.length === 1)) fail('FR: record listed');
out.fr = view(s);
if (out.fr.chain !== 'INTACT' || !/Chaîne des enregistrements \(SHA-256\) : INTACT/.test(out.fr.chain_text)) fail('FR: INTACT chain');
if (!/^Enregistrement de décision #1 · defer · .* · déclaré par /.test(out.fr.heads[0])) fail('FR: record head');
for (const needle of ['version 1', 'DECLARED_NOT_AUTHENTICATED · déclaré, non authentifié', 'Justification : Synthetic e2e rationale.', 'Enregistrements de décision'])
  if (!out.fr.text.includes(needle)) fail('FR: field missing: ' + needle);

// ---------------------------------------------------------------- 3. a record edited on disk: BROKEN
const file = path.join(root, 'dossiers', id, 'decisions', '000001.json');
const record = JSON.parse(fs.readFileSync(file, 'utf8'));
record.rationale = 'Edited after the fact.';
fs.writeFileSync(file, JSON.stringify(record));
s = open(base, '/');
await sleep(1200);
s.w.__load(id);
if (!await until(() => view(s)?.chain === 'BROKEN')) fail('BROKEN chain shown');
out.broken = view(s);
if (!/the decision record chain is BROKEN at record #1/.test(out.broken.alert || '')) fail('clear BROKEN warning expected');
if (out.broken.heads.length !== 0 || out.broken.text.includes('Edited after the fact.')) fail('an unverified record is never shown');
if (!s.$('decision-form').hidden) fail('no decision form on a broken chain');

server.kill();
await sleep(300);
fs.rmSync(root, { recursive: true, force: true });
console.log(JSON.stringify(out, null, 1));
console.log('OK ui_studio_decision_e2e');
