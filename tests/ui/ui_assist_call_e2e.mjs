// w8-llmpdf (v1.30): /review step 02, model call made by the local server (iaf app --allow-llm-calls). The call box
// shows which provider and host receive what (classification, prompt size, image count and bytes), the button waits
// for an explicit consent given for one call only, the page sends no credential, the answer goes through the usual
// validation (proposals, visual claims to confirm), nothing enters the draft without the human actions, and the
// review created afterwards records the call. The server's model transport is mocked by tests/ui/assist_call_server.py.
// Usage: node tests/ui/ui_assist_call_e2e.mjs <base-url> <worktree>/iaf/ui <transport-log.jsonl>   (JSDOM_PATH may point to jsdom's entry file)
import fs from 'node:fs';
import path from 'node:path';

const { JSDOM } = await import(process.env.JSDOM_PATH || 'jsdom');

const base = process.argv[2], ui = process.argv[3], transportLog = process.argv[4];
const pdf = path.resolve(ui, '../fixtures/pdf/synthetic-design.pdf');
const assessment = JSON.parse(fs.readFileSync(path.resolve(ui, '../fixtures/pdf/synthetic-assessment.json'), 'utf8'));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const out = {};
const fail = m => { console.error('FAIL:', m); console.log(JSON.stringify(out, null, 1)); process.exit(1); };
const ALLOWED = ['request', 'provider', 'model', 'allow_external', 'allow_private', 'allow_unredacted_visuals', 'images',
  'timeout', 'max_output_tokens'];
const logged = () => fs.existsSync(transportLog) ? fs.readFileSync(transportLog, 'utf8').trim().split('\n').filter(Boolean).map(JSON.parse) : [];

async function open(lang) {
  const html = fs.readFileSync(ui + '/review.html', 'utf8').replace(/<script src="\/[a-z0-9-]+\.js"[^>]*><\/script>/g, '');
  const dom = new JSDOM(html, { url: base + '/review?lang=' + lang, runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  const bodies = [];
  const captured = {};
  w.fetch = async (p, init) => {
    if (init && init.body) bodies.push({ path: p, body: JSON.parse(init.body) });
    const response = await fetch(base + p, init);
    if (response.ok && p.startsWith('/api/')) captured[p] = await response.clone().json().catch(() => null);
    return response;
  };
  w.URL.createObjectURL = () => 'blob:iaf-test';
  w.URL.revokeObjectURL = () => {};
  w.confirm = () => true;
  w.eval(['i18n.js', 'review.js', 'review-forms.js'].map(s => fs.readFileSync(ui + '/' + s, 'utf8')).join('\n;\n')
    + '\n;window.__iafProvenance = provenance; window.__iafCalls = llmCalls;');
  await sleep(1000);
  return { w, bodies, captured, $: id => w.document.getElementById(id) };
}

async function waitFor(check, ms = 15000) {
  const end = Date.now() + ms;
  while (Date.now() < end) { if (check()) return true; await sleep(150); }
  return false;
}

async function prepare(s, visuals) {
  s.$('assist-visuals').value = visuals;
  s.captured['/api/review/assist/prepare'] = null;
  s.$('assist-extract').click();
  if (!await waitFor(() => s.captured['/api/review/assist/prepare'] && s.$('assist-prompt').value)) fail('prepare: ' + s.$('notice').textContent);
  await sleep(200);
  return s.captured['/api/review/assist/prepare'];
}

const typeIn = (s, id, value) => { s.$(id).value = value; s.$(id).dispatchEvent(new s.w.Event('input', { bubbles: true })); };
const tick = (s, id, value) => { s.$(id).checked = value; s.$(id).dispatchEvent(new s.w.Event('change', { bubbles: true })); };

// ---------------------------------------------------------------- English
let s = await open('en');
if (s.$('assist-call-box').hidden) fail('call box must be shown when the server enables calls');
out.providers = [...s.$('assist-call-provider').options].map(o => [o.value, o.textContent, o.disabled]);
if (!/anthropic · api\.anthropic\.com · synthetic documents only/.test(out.providers.find(o => o[0] === 'anthropic')[1])) fail('anthropic row');
if (!out.providers.find(o => o[0] === 'openai')[2]) fail('openai has no credential on the server: disabled');
if (!/private · llm\.internal\.invalid · internal or restricted allowed/.test(out.providers.find(o => o[0] === 'private')[1])) fail('private row');
if (s.$('assist-call-provider').value !== 'anthropic') fail('first configured provider selected');
if (!/Prepare a prompt first/.test(s.$('assist-call-target').textContent) || !s.$('assist-call').disabled) fail('nothing to send yet');

const file = new s.w.File([fs.readFileSync(pdf)], 'synthetic-design.pdf', { type: 'application/pdf' });
Object.defineProperty(s.$('source-file'), 'files', { value: [file], configurable: true });
s.$('source-file').dispatchEvent(new s.w.Event('change', { bubbles: true }));
if (!await waitFor(() => /synthetic-design\.pdf/.test(s.$('source-summary').textContent))) fail('upload');
s.$('assessment').value = JSON.stringify(assessment, null, 2);

const answer = await prepare(s, 'embedded');
out.target = s.$('assist-call-target').textContent;
const kib = b => (b / 1024).toFixed(1) + ' KiB';
const promptBytes = Buffer.byteLength(answer.prompt, 'utf8');
if (out.target !== 'Will receive this request: api.anthropic.com (anthropic, public provider). Classification: synthetic · prompt: '
    + kib(promptBytes) + ' · images: 1 (' + kib(answer.visuals.total_bytes) + ', not redacted).') fail('target summary');
if (!s.$('assist-call').disabled) fail('model and consent are required');
typeIn(s, 'assist-call-model', 'model-x');
if (!s.$('assist-call').disabled) fail('consent is required');
tick(s, 'assist-call-consent', true);
if (s.$('assist-call').disabled) fail('button enabled after model + consent');
if (logged().length) fail('nothing sent before the click');

s.$('assist-call').click();
if (!await waitFor(() => /validated: proposals displayed/.test(s.$('notice').textContent) || /Error|error/.test(s.$('notice').className))) fail('call');
out.notice = s.$('notice').textContent;
if (!/^Model response received from api\.anthropic\.com \(call-[0-9a-f]{24}\) and validated/.test(out.notice)) fail('call notice: ' + out.notice);
const sent = s.bodies.filter(b => b.path === '/api/review/assist/call');
if (sent.length !== 1) fail('one call');
out.payload_keys = Object.keys(sent[0].body).sort();
if (out.payload_keys.some(k => !ALLOWED.includes(k))) fail('unexpected field sent by the page');
if (sent[0].body.allow_external !== true || sent[0].body.allow_private !== false || sent[0].body.images.length !== 1) fail('consent and images');
if (JSON.stringify(sent[0].body.request) !== JSON.stringify(answer.request)) fail('the prepared request is sent as is');
if (/server-environment-test-key/.test(JSON.stringify(sent[0].body))) fail('no credential from the page');
const transport = logged();
out.transport = transport;
if (transport.length !== 1 || transport[0].url !== 'https://api.anthropic.com/v1/messages' || !transport[0].credential_from_server_environment
    || transport[0].images !== 1 || transport[0].request_sha256 !== answer.request_sha256) fail('what left the machine');
if (s.$('assist-call-consent').checked) fail('consent is for one call only');
if (!s.$('assist-call').disabled) fail('button disabled again after the call');
if (!/"request_sha256"/.test(s.$('assist-response').value)) fail('response shown');
if (s.$('assist-result').hidden || !/Claims read in images/.test(s.$('assist-result').textContent)) fail('proposals shown');

// Nothing entered the draft yet; the human actions are unchanged.
if (/llm-transport|llm-scan/.test(s.$('assessment').value)) fail('nothing added before the human action');
s.$('assist-apply').click();
await sleep(200);
let draft = JSON.parse(s.$('assessment').value);
const text = draft.claims.find(c => c.id === 'llm-transport');
if (!text || JSON.stringify(text.evidence) !== JSON.stringify([{ page: 1, kind: 'text', quote: 'Orders flow from the web shop to the ERP over HTTPS.' }])) fail('text proposal applied with page evidence');
if (draft.claims.some(c => c.id === 'llm-scan')) fail('bulk apply never adds a visual claim');
const confirmButton = s.w.document.querySelector('#assist-visual-list button');
confirmButton.click();
await sleep(200);
draft = JSON.parse(s.$('assessment').value);
const visual = draft.claims.find(c => c.id === 'llm-scan');
if (!visual || JSON.stringify(visual.evidence) !== JSON.stringify([{ page: 2, kind: 'visual' }])) fail('visual claim confirmed on its page');
if (s.w.__iafCalls.length !== 1) fail('call id kept for the review');

// The review created afterwards records the call.
s.$('run-review').click();
if (!await waitFor(() => /Review saved locally/.test(s.$('notice').textContent))) fail('review: ' + s.$('notice').textContent);
const create = s.bodies.find(b => b.path === '/api/review/cases');
if (JSON.stringify(create.body.llm_calls) !== JSON.stringify(s.w.__iafCalls)) fail('llm_calls sent with the review');
const cases = s.captured['/api/review/cases'].cases;
out.case_calls = cases[0].llm_call_ids;
if (JSON.stringify(out.case_calls) !== JSON.stringify(s.w.__iafCalls)) fail('case metadata names the call');
if (!/Model calls made by the local Studio server: 1/.test(s.$('report-view').textContent)) fail('report annex');

// An internal document cannot go to a public provider: the box says so and the button stays disabled.
s.$('assessment').value = JSON.stringify({ ...assessment, classification: 'internal' });
await prepare(s, 'none');
typeIn(s, 'assist-call-model', 'model-x');
tick(s, 'assist-call-consent', true);
out.internal_target = s.$('assist-call-target').textContent;
if (!/Public providers accept synthetic documents only: this call would be refused\./.test(out.internal_target) || !s.$('assist-call').disabled) fail('public + internal');
s.$('assist-call-provider').value = 'private';
s.$('assist-call-provider').dispatchEvent(new s.w.Event('change', { bubbles: true }));
if (!/^Will receive this request: llm\.internal\.invalid \(private, private endpoint\)\. Classification: internal/.test(s.$('assist-call-target').textContent)) fail('private target');
if (s.$('assist-call').disabled) fail('private endpoint accepts internal documents');
if (logged().length !== 1) fail('no further call without a click');

// ---------------------------------------------------------------- French
s = await open('fr');
out.fr = { title: s.w.document.querySelector('#assist-call-box h3').textContent, target: s.$('assist-call-target').textContent,
  button: s.$('assist-call').textContent };
if (out.fr.title !== 'Ou appeler le modèle depuis le serveur local' || out.fr.button !== '2. Appeler le modèle maintenant') fail('French box');
if (!/Préparez d'abord un prompt/.test(out.fr.target)) fail('French target');

console.log(JSON.stringify(out, null, 1));
console.log('OK ui_assist_call_e2e');
process.exit(0);
