// ADR-036 (task w8-sign): SSH-signed decision records as the Studio and the review workbench show them, EN and FR.
// Usage: node ui_signed_decision_e2e.mjs <worktree> [python]   (run from a folder where jsdom resolves; needs ssh-keygen)
// The script starts the demo server itself on a temporary root and generates throwaway ed25519 keys:
//   1. "/" (EN): synthetic case saved and deferred; the record is DECLARED_NOT_AUTHENTICATED and shows the exact
//      `iaf decision-sign` command and the SHA-256 of the bytes to sign (the page never handles keys);
//   2. `iaf decision-sign` on the command line: SIGNED_UNTRUSTED; with <root>/allowed_signers: SIGNED_VERIFIED,
//      the signature record, the principal, the fingerprint and the honest meaning are displayed;
//   3. "/?lang=fr": same dossier, French wording;
//   4. "/review#case=r-..." (EN, then FR): a review decision signed at decision time (`iaf decision-record --sign-key`);
//   5. the signed record is rewritten on disk with its hash chain recomputed: SIGNATURE_INVALID alert, no form.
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
const iaf = (...args) => JSON.parse(execFileSync(python, ['-m', 'iaf', ...args], { env, cwd: tree }).toString());

async function start(root) {
  server = spawn(python, ['-m', 'iaf', 'app', '--demo', '--root', root], { env, cwd: tree });
  let text = '';
  server.stdout.on('data', d => { text += d; });
  for (let i = 0; i < 100 && !/"url"/.test(text); i++) await sleep(100);
  return JSON.parse(text.split('\n')[0]).url;
}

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
const STUDIO_HOOKS = 'window.__current = () => current; window.__load = id => load(id);';
async function until(test, ms = 8000) {
  for (let i = 0; i < ms / 100; i++) { if (test()) return true; await sleep(100); }
  return false;
}
function view(s, id) {
  const box = s.$(id);
  if (!box) return null;
  return {
    chain: box.querySelector('.chain-status')?.dataset.chain,
    approvals: [...box.querySelectorAll('.decision-record-approval')].map(x => x.dataset.approval),
    approval_text: [...box.querySelectorAll('.decision-record-approval')].map(x => x.textContent),
    signatures: [...box.querySelectorAll('.decision-record-signature')].map(x => x.textContent),
    signature_status: box.querySelector('.signature-status')?.textContent || null,
    sign_hint: box.querySelector('.decision-record-sign')?.textContent || null,
    heads: [...box.querySelectorAll('li.decision-record strong')].map(x => x.textContent),
    alert: box.querySelector('[role=alert]')?.textContent || null,
  };
}

const root = fs.mkdtempSync(path.join(os.tmpdir(), 'iaf-signed-e2e-'));
const keys = fs.mkdtempSync(path.join(os.tmpdir(), 'iaf-signed-keys-'));
const key = path.join(keys, 'alice');
execFileSync('ssh-keygen', ['-q', '-t', 'ed25519', '-N', '', '-C', 'alice@example', '-f', key]);
const [kind, blob] = fs.readFileSync(key + '.pub', 'utf8').split(' ');
const reviewId = execFileSync(python, ['-c', 'import sys; from iaf.review_workbench import ReviewWorkbench, example; '
  + 'print(ReviewWorkbench(sys.argv[1], demonstration=True).create(example())["id"])', root], { env, cwd: tree }).toString().trim();
const base = await start(root);

// ---------------------------------------------------------------- 1. unsigned record: command and hash to sign
let s = open(base, '/', 'index.html', HOME, STUDIO_HOOKS);
await sleep(1200);
s.$('example').click(); await sleep(400);
s.$('save').click();
if (!await until(() => s.w.__current()?.proposal)) fail('saved design with a proposal expected');
const id = s.w.__current().id;
s.$('decision-outcome').value = 'defer';
s.$('decision-rationale').value = 'Synthetic e2e rationale.';
s.$('decision-confirm').checked = true;
s.$('decision-form').dispatchEvent(new s.w.Event('submit', { cancelable: true }));
if (!await until(() => view(s, 'studio-decision-records')?.heads.length === 1)) fail('decision record listed');
out.unsigned = view(s, 'studio-decision-records');
if (out.unsigned.approvals[0] !== 'DECLARED_NOT_AUTHENTICATED' || !/declared, not authenticated/.test(out.unsigned.approval_text[0])) fail('unsigned record is declared');
const command = 'iaf decision-sign --root ' + root + ' --dossier ' + id + ' --record 1 --key ~/.ssh/id_ed25519 --principal you@example';
if (!out.unsigned.sign_hint?.includes(command)) fail('exact sign command shown');
if (!/never handles private keys/.test(out.unsigned.sign_hint) || !/SHA-256 of the bytes to sign: [0-9a-f]{64}/.test(out.unsigned.sign_hint)) fail('hash to sign shown');
if (out.unsigned.signature_status) fail('no signature summary without signatures or trust file');

// ---------------------------------------------------------------- 2. signed on the command line: untrusted, then verified
out.cli = iaf('decision-sign', '--root', root, '--dossier', id, '--record', '1', '--key', key, '--principal', 'alice@example');
if (out.cli.approval !== 'SIGNED_UNTRUSTED') fail('CLI: untrusted without allowed_signers');
s = open(base, '/', 'index.html', HOME, STUDIO_HOOKS);
await sleep(1200);
s.w.__load(id);
if (!await until(() => view(s, 'studio-decision-records')?.heads.length === 2)) fail('signature record listed');
out.untrusted = view(s, 'studio-decision-records');
if (out.untrusted.approvals[0] !== 'SIGNED_UNTRUSTED' || !/not listed in any allowed_signers/.test(out.untrusted.approval_text[0])) fail('SIGNED_UNTRUSTED shown');
fs.writeFileSync(path.join(root, 'allowed_signers'), 'alice@example namespaces="iaf-decision" ' + kind + ' ' + blob.trim() + '\n');
s = open(base, '/', 'index.html', HOME, STUDIO_HOOKS);
await sleep(1200);
s.w.__load(id);
if (!await until(() => view(s, 'studio-decision-records')?.approvals[0] === 'SIGNED_VERIFIED')) fail('SIGNED_VERIFIED shown');
out.en = view(s, 'studio-decision-records');
if (!/^Signature record #2 · signs decision record #1 · /.test(out.en.heads[1])) fail('signature record head');
if (!out.en.signatures[0]?.startsWith('SIGNED_VERIFIED · signed by alice@example · ' + out.cli.signature.public_key_fingerprint + ' · listed in allowed_signers of the project root')) fail('signer, fingerprint and trust shown');
if (!/proves possession of that key, not organizational authority/.test(out.en.approval_text[0])) fail('honest meaning of a signature');
if (!/^SSH signatures \(namespace iaf-decision\): VERIFIED · allowed_signers: project root [0-9a-f]{12}… \(1\)/.test(out.en.signature_status || '')) fail('signature summary');
if (out.en.sign_hint || out.en.alert) fail('no sign hint once signed, no alert');

// ---------------------------------------------------------------- 3. French
s = open(base, '/?lang=fr', 'index.html', HOME, STUDIO_HOOKS);
await sleep(1200);
s.w.__load(id);
if (!await until(() => view(s, 'studio-decision-records')?.approvals[0] === 'SIGNED_VERIFIED')) fail('FR: SIGNED_VERIFIED');
out.fr = view(s, 'studio-decision-records');
if (!/^Enregistrement de signature #2 · signe l’enregistrement de décision n°1 · /.test(out.fr.heads[1])) fail('FR: signature record head');
if (!/signé par alice@example .* inscrit dans allowed_signers de la racine du projet/.test(out.fr.signatures[0])) fail('FR: signer line');
if (!/pas une autorité dans l’organisation/.test(out.fr.approval_text[0])) fail('FR: meaning');
if (!/^Signatures SSH \(espace de noms iaf-decision\) : VERIFIED/.test(out.fr.signature_status || '')) fail('FR: summary');

// ---------------------------------------------------------------- 4. review signed at decision time
out.review_cli = iaf('decision-record', '--root', root, '--dossier', reviewId, '--outcome', 'approve', '--rationale',
  'SYNTHETIC TEST ONLY: approved.', '--sign-key', key, '--principal', 'alice@example', '--yes');
if (out.review_cli.approval.status !== 'SIGNED_VERIFIED') fail('CLI: review signed at decision time');
for (const lang of ['en', 'fr']) {
  s = open(base, (lang === 'fr' ? '/review?lang=fr' : '/review') + '#case=' + reviewId, 'review.html', REVIEW);
  if (!await until(() => view(s, 'review-decision')?.approvals[0] === 'SIGNED_VERIFIED', 10000)) fail(lang + ': review panel SIGNED_VERIFIED');
  out['review_' + lang] = view(s, 'review-decision');
  const line = out['review_' + lang].signatures[0] || '';
  if (!(lang === 'en' ? /^SIGNED_VERIFIED · signed by alice@example/ : /^SIGNED_VERIFIED · signé par alice@example/).test(line)) fail(lang + ': embedded signature line');
  if (!s.$('review-decision-form')) fail(lang + ': the form stays available on a valid signature');
}

// ---------------------------------------------------------------- 5. tampered and re-hashed: SIGNATURE_INVALID
execFileSync(python, ['-c', [
  'import sys, json',
  'from pathlib import Path',
  'from iaf.dossier_store import _record_digest',
  'from iaf.model import canonical, read_json',
  'files = sorted((Path(sys.argv[1]) / "decisions").glob("*.json")); prev = None',
  'for f in files:',
  '    r = read_json(f)',
  '    if r["seq"] == 1: r["rationale"] = "Edited after the fact."',
  '    if prev: r["prev_sha256"] = prev["sha256"]',
  '    r["sha256"] = _record_digest(r); f.write_bytes(canonical(r)); prev = r',
].join('\n'), path.join(root, 'dossiers', reviewId)], { env, cwd: tree });
for (const lang of ['en', 'fr']) {
  s = open(base, (lang === 'fr' ? '/review?lang=fr' : '/review') + '#case=' + reviewId, 'review.html', REVIEW);
  if (!await until(() => view(s, 'review-decision')?.chain === 'BROKEN', 10000)) fail(lang + ': BROKEN chain');
  out['invalid_' + lang] = view(s, 'review-decision');
  const alert = out['invalid_' + lang].alert || '';
  if (!(lang === 'en' ? /Warning: SIGNATURE_INVALID at record #1\. Its SSH signature does not verify/ : /signature invalide \(SIGNATURE_INVALID\) à l’enregistrement n°1/).test(alert)) fail(lang + ': SIGNATURE_INVALID alert');
  if (out['invalid_' + lang].heads.length || s.$('review-decision').textContent.includes('Edited after the fact.')) fail(lang + ': nothing shown from the invalid record');
  if (s.$('review-decision-form')) fail(lang + ': no form behind an invalid signature');
}

server.kill();
await sleep(300);
fs.rmSync(root, { recursive: true, force: true });
fs.rmSync(keys, { recursive: true, force: true });
console.log(JSON.stringify(out, null, 1));
console.log('OK ui_signed_decision_e2e');
