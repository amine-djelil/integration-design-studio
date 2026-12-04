// w10-prefill (v1.32): Design entry "/", pre-fill the need from an imported document. English: import a Markdown
// fixture, prepare the prompt (no network), paste a mocked model answer, see each proposal (question, value,
// quotation, location, state, confidence), accept / edit / reject them (a QUOTE_NOT_FOUND proposal needs its
// override), check that nothing is saved before "Save", save, reload the dossier and see the provenance marks.
// French: same page, server-side call (iaf app --allow-llm-calls, transport mocked by tests/ui/prefill_server.py)
// with a per-call consent, accept, save; the dossier records the call.
// Usage: node tests/ui/ui_prefill_e2e.mjs <base-url> <worktree>/iaf/ui <transport-log.jsonl>   (JSDOM_PATH may point to jsdom)
import fs from 'node:fs';
import path from 'node:path';

const { JSDOM } = await import(process.env.JSDOM_PATH || 'jsdom');

const base = process.argv[2], ui = process.argv[3], transportLog = process.argv[4];
const spec = path.resolve(ui, '../fixtures/documents/spec.md');
const QUOTE = 'Orders flow from the web shop to the ERP over HTTPS.';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const out = {};
const fail = m => { console.error('FAIL:', m); console.log(JSON.stringify(out, null, 1)); process.exit(1); };
const waitFor = async (check, ms = 15000) => { const end = Date.now() + ms; while (Date.now() < end) { if (check()) return true; await sleep(150); } return false; };
const SCRIPTS = ['source-links.js', 'app.js', 'home.js', 'studio-patterns.js', 'prefill.js'];

if (/innerHTML/.test(fs.readFileSync(ui + '/prefill.js', 'utf8'))) fail('prefill.js must not use innerHTML');

function boot(lang) {
  const html = fs.readFileSync(ui + '/index.html', 'utf8').replace(/<script src="\/[a-z0-9-]+\.js"[^>]*><\/script>/g, '');
  const dom = new JSDOM(html, { url: base + '/?lang=' + lang, runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  const posts = [], captured = {};
  w.fetch = async (p, init) => {
    if (init && init.body) posts.push({ path: p, body: JSON.parse(init.body) });
    const response = await fetch(base + p, init);
    if (p.startsWith('/api/')) captured[(init && init.method === 'POST' ? 'POST ' : '') + p] = await response.clone().json().catch(() => null);
    return response;
  };
  w.confirm = () => true;
  w.eval(['i18n.js', ...SCRIPTS].map(s => fs.readFileSync(ui + '/' + s, 'utf8')).join('\n;\n')
    + '\n;\nwindow.__probe = { read: () => read() };');
  return { w, doc: w.document, posts, captured, $: id => w.document.getElementById(id) };
}

async function start(lang) {
  const s = boot(lang);
  if (!await waitFor(() => s.$('need-fan_out'))) fail(lang + ': studio not ready');
  s.$('new-project').click();
  await sleep(300);
  s.$('classification').value = 'synthetic';
  const file = new s.w.File([fs.readFileSync(spec)], 'need.md', { type: 'text/markdown' });
  Object.defineProperty(s.$('document'), 'files', { value: [file], configurable: true });
  s.$('document').dispatchEvent(new s.w.Event('change', { bubbles: true }));
  if (!await waitFor(() => !s.$('document-preview').hidden && s.$('prefill-box') && !s.$('prefill-box').hidden)) fail(lang + ': document: ' + s.$('notice').textContent);
  if (s.$('source').value || s.$('objective').value) fail(lang + ': importing fills nothing');
  s.$('prefill-prepare').click();
  if (!await waitFor(() => s.$('prefill-prompt').value)) fail(lang + ': prepare: ' + s.$('notice').textContent);
  return s;
}

const card = (s, qid) => s.doc.querySelector('.prefill-proposal[data-question="' + qid + '"]');
const button = (s, qid, action) => card(s, qid).querySelector('[data-action="' + action + '"]');
const projectPosts = s => s.posts.filter(p => p.path === '/api/projects' || /\/revisions$/.test(p.path));

// ================================================================ English, copy-paste path
let s = await start('en');
const prepared = s.captured['POST /api/review/assist/prepare'];
if (prepared.request.operation !== 'prefill' || prepared.external_call !== false) fail('prepared request');
if (!/no network call was made/.test(s.$('prefill-scan').textContent)) fail('scan line: ' + s.$('prefill-scan').textContent);
if (!/IAF-UNTRUSTED-/.test(s.$('prefill-prompt').value)) fail('prompt is fenced');
if (s.$('prefill-call-box').hidden) fail('call box shown when the server enables calls');
const response = {
  schema: 'architecture-llm-prefill-response/0.1', request_sha256: prepared.request_sha256, proposals: [
    { question_id: 'objective', value: 'Send web shop orders to the ERP', units: [1], quote: QUOTE, confidence: 'high' },
    { question_id: 'source', value: 'web shop', units: [1], quote: QUOTE, confidence: 'high' },
    { question_id: 'target', value: 'ERP', units: [1], quote: 'The ERP receives orders by carrier pigeon.', confidence: 'low' },
    { question_id: 'response_required', value: true, units: [1], quote: 'The acknowledgement is synchronous', confidence: 'medium' },
    { question_id: 'deadline_ms', value: 2000, units: [1], quote: 'returned within 2 seconds', confidence: 'medium' },
    { question_id: 'fan_out', value: false, units: [4], quote: 'The warehouse confirms each shipment with an event.', confidence: 'low' },
    { question_id: 'colour', value: 'blue', units: [1], quote: QUOTE, confidence: 'low' },
    { question_id: 'peak_per_minute', value: 'many', units: [1], quote: QUOTE, confidence: 'low' }]
};
s.$('prefill-response').value = JSON.stringify(response);
s.$('prefill-import').click();
if (!await waitFor(() => s.doc.querySelectorAll('.prefill-proposal').length === 6)) fail('six proposals expected: ' + s.$('notice').textContent);
out.source_card = card(s, 'source').textContent;
if (!/^Sending system/.test(out.source_card) || !/Proposed value: web shop/.test(out.source_card)
    || !out.source_card.includes('“' + QUOTE + '”') || !/Location: section 1 · high confidence/.test(out.source_card)
    || !/Quotation found in the document/.test(out.source_card)) fail('source card: ' + out.source_card);
if (!/Quotation NOT found in the document/.test(card(s, 'target').textContent) || !s.$('prefill-override-target')) fail('target card needs an override');
if (!/Questions that decide|independent consumers/.test(card(s, 'fan_out').querySelector('h4').textContent)) fail('pattern question label: ' + card(s, 'fan_out').querySelector('h4').textContent);
out.refused = s.$('prefill-refused').textContent;
if (!/colour · UNKNOWN_QUESTION/.test(out.refused) || !/peak_per_minute · VALUE_NOT_ALLOWED/.test(out.refused)) fail('refused list: ' + out.refused);
if (s.$('objective').value || s.$('source').value) fail('nothing filled before a decision');

button(s, 'objective', 'accept').click();
button(s, 'source', 'accept').click();
button(s, 'target', 'accept').click();
if (!/Tick the override first/.test(s.$('notice').textContent) || s.$('target').value) fail('QUOTE_NOT_FOUND refused without override: ' + s.$('notice').textContent);
s.$('prefill-override-target').checked = true;
button(s, 'target', 'accept').click();
button(s, 'response_required', 'reject').click();
button(s, 'deadline_ms', 'edit').click();
card(s, 'deadline_ms').querySelector('[data-prefill-edit]').value = '2500';
button(s, 'deadline_ms', 'accept-edited').click();
button(s, 'fan_out', 'accept').click();
await sleep(200);
out.form = { objective: s.$('objective').value, source: s.$('source').value, target: s.$('target').value,
  response_required: s.$('response_required').value, deadline_ms: s.$('deadline_ms').value, fan_out: s.$('need-fan_out').value };
if (JSON.stringify(out.form) !== JSON.stringify({ objective: 'Send web shop orders to the ERP', source: 'web shop', target: 'ERP',
  response_required: '', deadline_ms: '2500', fan_out: 'false' })) fail('form after decisions: ' + JSON.stringify(out.form));
for (const qid of ['objective', 'source', 'target', 'deadline_ms', 'fan_out']) {
  if (!s.$('prefill-mark-' + qid) || s.$('prefill-mark-' + qid).textContent !== 'from document, accepted') fail('mark ' + qid);
}
if (s.$('prefill-mark-response_required')) fail('a rejected proposal leaves no mark');
if (!/Rejected: the answer is unchanged/.test(card(s, 'response_required').querySelector('.prefill-state').textContent)) fail('rejected state');
if (projectPosts(s).length) fail('nothing is saved before Save');

// A manual change after acceptance drops that answer from the provenance.
s.$('source').value = 'Web shop (typed)';
s.$('source').dispatchEvent(new s.w.Event('input', { bubbles: true }));
await sleep(100);
if (s.$('prefill-mark-source')) fail('mark removed when the answer is changed by hand');
let need = s.w.__probe.read();
if (need.answer_provenance[0].accepted.some(r => r.question_id === 'source')) fail('changed answer not attributed to the document');
s.$('source').value = 'web shop';
s.$('source').dispatchEvent(new s.w.Event('input', { bubbles: true }));
await sleep(100);
need = s.w.__probe.read();
out.session = need.answer_provenance[0];
if (out.session.accepted.length !== 5 || out.session.rejected.length !== 1) fail('session rows');
const target = out.session.accepted.find(r => r.question_id === 'target');
if (target.override !== 'QUOTE_NOT_FOUND_ACCEPTED' || target.quote_status !== 'QUOTE_NOT_FOUND') fail('override recorded');
const deadline = out.session.accepted.find(r => r.question_id === 'deadline_ms');
if (deadline.decision !== 'edited' || deadline.value !== 2500 || deadline.proposed_value !== 2000) fail('edited recorded');
if (out.session.call_id !== null || out.session.response_sha256.length !== 64 || out.session.document_name !== 'need.md') fail('session pins');

s.$('save').click();
if (!await waitFor(() => s.captured['POST /api/projects'] && /Version 1 saved/.test(s.$('notice').textContent))) fail('save: ' + s.$('notice').textContent);
const saved = s.captured['POST /api/projects'];
out.record = saved.answer_provenance;
if (!out.record || JSON.stringify(out.record.answers_from_accepted_proposals) !== JSON.stringify(['deadline_ms', 'fan_out', 'objective', 'source', 'target'])) fail('record: ' + JSON.stringify(out.record));
if (!out.record.sessions[0].document_in_dossier || out.record.rejected_proposals !== 1) fail('record details');
// w11-prov (review F-02): the copy-paste path is pinned to the dossier document but its response is not verified.
if (out.record.sessions[0].response_assurance !== 'pasted-response-not-verified' || out.record.sessions[0].request_check !== 'RECOMPUTED_BY_THIS_SERVER'
    || out.record.human_decision_assurance !== 'declared-by-the-user-in-this-tool-not-authenticated') fail('pasted path labelled: ' + JSON.stringify(out.record.sessions[0]));

// Reload: a fresh page opens the saved dossier and shows where each answer came from.
s = boot('en');
if (!await waitFor(() => s.$('need-fan_out') && s.doc.querySelector('#projects button'))) fail('reload');
s.doc.querySelector('#projects button').click();
if (!await waitFor(() => s.$('prefill-mark-source'))) fail('reload marks: ' + s.$('notice').textContent);
out.reloaded = s.$('prefill-record').textContent;
if (!/Answers accepted from document proposals/.test(out.reloaded) || !out.reloaded.includes(QUOTE) || !/accepted with an override/.test(out.reloaded)
    || !/value edited/.test(out.reloaded) || !/response pasted, not verified/.test(out.reloaded)) fail('record box: ' + out.reloaded);
if (!s.$('prefill-mark-fan_out') || s.$('prefill-mark-response_required')) fail('reload marks per answer');

// ================================================================ French, server-side call with consent
s = await start('fr');
if (s.doc.querySelector('#prefill-box h3').textContent !== 'Pré-remplir le besoin depuis ce document') fail('French heading');
if (s.$('prefill-prepare').textContent !== 'Proposer des réponses avec le LLM') fail('French button');
if (s.$('prefill-call-box').hidden) fail('French call box');
out.fr_target = s.$('prefill-call-target').textContent;
if (!/Recevra cette requête : api\.anthropic\.com \(anthropic, fournisseur public\)\. Classification : synthetic\./.test(out.fr_target)) fail('French target: ' + out.fr_target);
s.$('prefill-call-model').value = 'claude-test';
s.$('prefill-call-model').dispatchEvent(new s.w.Event('input', { bubbles: true }));
if (!s.$('prefill-call').disabled) fail('call waits for the consent');
s.$('prefill-call-consent').checked = true;
s.$('prefill-call-consent').dispatchEvent(new s.w.Event('change', { bubbles: true }));
if (s.$('prefill-call').disabled) fail('call enabled after consent');
s.$('prefill-call').click();
if (!await waitFor(() => s.doc.querySelectorAll('.prefill-proposal').length === 2)) fail('French call: ' + s.$('notice').textContent);
const call = s.posts.find(p => p.path === '/api/review/assist/call').body;
if (call.allow_external !== true || call.allow_private !== false || 'api_key' in call) fail('call payload');
if (s.$('prefill-call-consent').checked) fail('consent is for one call only');
out.fr_card = card(s, 'objective').textContent;
if (!/^Objectif métier/.test(out.fr_card) || !/Valeur proposée : Send web shop orders/.test(out.fr_card) || !/Citation trouvée dans le document/.test(out.fr_card)
    || !/Emplacement : section 1 · confiance élevée/.test(out.fr_card)) fail('French card: ' + out.fr_card);
button(s, 'objective', 'accept').click();
button(s, 'target', 'reject').click();
if (s.$('prefill-mark-objective').textContent !== 'depuis le document, acceptée') fail('French mark');
s.$('save').click();
if (!await waitFor(() => s.captured['POST /api/projects'])) fail('French save: ' + s.$('notice').textContent);
const fr = s.captured['POST /api/projects'].answer_provenance.sessions[0];
out.fr_call = fr.call_provenance && { id: fr.call_provenance.call_id, host: fr.call_provenance.endpoint_host, op: fr.call_provenance.operation };
if (!fr.call_id || !out.fr_call || out.fr_call.id !== fr.call_id || out.fr_call.op !== 'prefill') fail('call provenance recorded: ' + JSON.stringify(fr));
if (fr.response_assurance !== 'server-call-record-matched' || fr.call_provenance.classification_basis !== 'DECLARED_BY_THE_USER_AT_PREPARATION') fail('server call labelled: ' + JSON.stringify(fr));
if (!/La classification est votre déclaration/.test(s.$('prefill-call-declared').textContent)) fail('French declared classification note');
// w11-prov (review F-04): a saved dossier's later preparation names it; the server binds the classification to the stored one.
const savedId = s.captured['POST /api/projects'].id;
if (!await waitFor(() => /Version 1/.test(s.$('notice').textContent) || s.$('revision').textContent.includes('1'))) fail('French saved');
s.$('prefill-prepare').click();
if (!await waitFor(() => s.posts.filter(p => p.path === '/api/review/assist/prepare').length === 2)) fail('second prepare');
const again = s.posts.filter(p => p.path === '/api/review/assist/prepare')[1].body;
if (again.project !== savedId) fail('prepare names the saved dossier: ' + JSON.stringify(again.project));
if (!await waitFor(() => s.captured['POST /api/review/assist/prepare'] && s.captured['POST /api/review/assist/prepare'].request)) fail('second prepare accepted: ' + s.$('notice').textContent);

const lines = fs.readFileSync(transportLog, 'utf8').trim().split('\n').map(l => JSON.parse(l));
out.transport = lines;
if (lines.length !== 1 || lines[0].operation !== 'prefill' || !lines[0].credential_from_server_environment) fail('exactly one consented call');

console.log(JSON.stringify(out, null, 1));
console.log('OK ui_prefill_e2e');
process.exit(0);
