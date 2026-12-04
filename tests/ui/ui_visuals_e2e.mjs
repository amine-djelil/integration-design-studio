// w6-vision (v1.29): /review step 02, assist panel. "Read visuals with the LLM" (none / embedded pictures /
// rendered slides), the count and size of the images that would leave the machine, the classification rule,
// the redaction confirmation, and the distinct "confirm transcription" action for claims read in images.
// The model response is mocked (built from the prepared request); the page itself makes no network call
// other than the local API. Run against a real local IAF server (--demo).
// Usage: node tests/ui/ui_visuals_e2e.mjs <base-url> <worktree>/iaf/ui   (jsdom must be resolvable)
import { JSDOM } from 'jsdom';
import fs from 'node:fs';
import path from 'node:path';

const base = process.argv[2], ui = process.argv[3];
const deck = path.resolve(ui, '../fixtures/realistic_deck/source.pptx');  // accepted by the synthetic-only preview
const assessment = JSON.parse(fs.readFileSync(path.resolve(ui, '../fixtures/realistic_deck/assessment.json'), 'utf8'));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const out = {};
const fail = m => { console.error('FAIL:', m); console.log(JSON.stringify(out, null, 1)); process.exit(1); };

async function open(lang) {
  const html = fs.readFileSync(ui + '/review.html', 'utf8').replace(/<script src="\/[a-z0-9-]+\.js"[^>]*><\/script>/g, '');
  const dom = new JSDOM(html, { url: base + '/review?lang=' + lang, runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  const calls = [];
  const captured = {};
  w.fetch = async (p, init) => {
    calls.push(p);
    const response = await fetch(base + p, init);
    if (p === '/api/review/assist/prepare' && response.ok) captured.prepare = await response.clone().json();
    return response;
  };
  let blobs = 0;
  w.URL.createObjectURL = () => 'blob:iaf-test/' + (++blobs);   // not implemented by jsdom
  w.URL.revokeObjectURL = () => {};
  w.confirm = () => true;
  // Test-only hook appended to the evaluated scripts: expose the page's LLM provenance record for inspection.
  w.eval(['i18n.js', 'review.js', 'review-forms.js'].map(s => fs.readFileSync(ui + '/' + s, 'utf8')).join('\n;\n')
    + '\n;window.__iafProvenance = provenance;');
  await sleep(1000);
  return { w, calls, captured, $: id => w.document.getElementById(id) };
}

async function waitFor(check, ms = 15000) {
  const end = Date.now() + ms;
  while (Date.now() < end) { if (check()) return true; await sleep(150); }
  return false;
}

async function loadDeck(s) {
  const file = new s.w.File([fs.readFileSync(deck)], 'source.pptx', { type: 'application/vnd.openxmlformats-officedocument.presentationml.presentation' });
  Object.defineProperty(s.$('source-file'), 'files', { value: [file], configurable: true });
  s.$('source-file').dispatchEvent(new s.w.Event('change', { bubbles: true }));
  if (!await waitFor(() => /source\.pptx/.test(s.$('source-summary').textContent))) fail('upload not taken: ' + s.$('notice').textContent);
  s.$('assessment').value = JSON.stringify(assessment, null, 2);
}

async function prepare(s, mode) {
  s.$('assist-visuals').value = mode;
  s.captured.prepare = null;
  s.$('assist-extract').click();
  if (!await waitFor(() => s.captured.prepare && s.$('assist-prompt').value)) fail('prepare failed: ' + s.$('notice').textContent);
  await sleep(200);
  return s.captured.prepare;
}

const src = fs.readFileSync(ui + '/review.js', 'utf8');
if (/innerHTML/.test(src)) fail('review.js must not use innerHTML');
const boot = await (await fetch(base + '/api/bootstrap')).json();
const caps = await (await fetch(base + '/api/review/assist/visuals', { headers: { 'X-IAF-Token': boot.token } })).json();
if (typeof caps.render_available !== 'boolean') fail('capabilities endpoint');
out.capabilities = caps;

// ---------------------------------------------------------------- English
let s = await open('en');
const select = s.$('assist-visuals');
if (!select) fail('missing visuals selector');
out.options = [...select.options].map(o => [o.value, o.textContent, o.disabled]);
if (JSON.stringify(out.options.map(o => o[0])) !== '["none","embedded","rendered"]') fail('three options expected');
if (select.value !== 'none') fail('default must be none (text only)');
if (out.options[2][2] !== !caps.render_available) fail('rendered option availability must follow the server');
if (!/Public tools: synthetic documents only/.test(s.$('assist-visuals-rule').textContent)) fail('classification rule shown');
if (!/Redaction does not apply to images/.test(s.$('assist-visuals-rule').textContent)) fail('redaction rule shown');
await loadDeck(s);

// Text only: request without visuals, no image box.
let answer = await prepare(s, 'none');
if (answer.visuals || answer.request.visuals) fail('none must send no visuals');
if (!s.$('assist-visuals-box').hidden) fail('no image box for text only');

// Embedded pictures: count, total size, one download link per image, rule.
answer = await prepare(s, 'embedded');
out.embedded = { summary: s.$('assist-visuals-summary').textContent,
  files: [...s.w.document.querySelectorAll('#assist-visuals-files li')].map(li => li.textContent) };
if (s.$('assist-visuals-box').hidden) fail('image box must be visible');
const kib = (answer.visuals.total_bytes / 1024).toFixed(1) + ' KiB';
if (!out.embedded.summary.startsWith('Images that will leave the machine when you attach them to your LLM tool: 4 (' + kib + ')')) fail('count and size');
if (!/Public tools: synthetic documents only/.test(out.embedded.summary)) fail('rule in summary');
if (out.embedded.files.length !== 4 || !out.embedded.files[0].startsWith('img-001.png · slide 10 · ')) fail('image list');
const link = s.w.document.querySelector('#assist-visuals-files a');
if (!link.href.startsWith('blob:') || link.getAttribute('download') !== 'img-001.png') fail('download link');
if (!/alt text: ALT-TEXT: WMS-North/.test(out.embedded.files[1])) fail('alt text shown');

// Rendered slides, when LibreOffice is available on this machine.
if (caps.render_available) {
  const rendered = await prepare(s, 'rendered');
  out.rendered = { count: rendered.visuals.image_count, status: rendered.visuals.render.status };
  if (rendered.visuals.render.status !== 'RENDERED' || !rendered.visuals.images.some(i => i.id === 'slide-010')) fail('rendered slides');
  if (!s.$('assist-visuals-summary').textContent.includes(': ' + rendered.visuals.image_count + ' (')) fail('rendered count');
  answer = await prepare(s, 'embedded');
}

// Mocked model response: one text-free answer with one claim read in slide 10's picture.
const request = answer.request;
const image = request.visuals.images[0];
const response = { schema: 'architecture-llm-extract-response/0.1', request_sha256: answer.request_sha256, claims: [], reconciliations: [],
  visual_claims: [{ id: 'vis-topic', subject: 'orders', attribute: 'protocol', scope: { phase: 'TO_BE', flow: 'orders', boundary: 'erp-inbound' },
    value: 'TOPIC ORDERS V2', image: image.id, unit: image.locations[0], transcription: 'ERP-X -> EVENTHUB TOPIC ORDERS V2', confidence: 'medium' }] };
s.$('assist-response').value = JSON.stringify(response);
s.$('assist-validate').click();
if (!await waitFor(() => !s.$('assist-visual-claims').hidden)) fail('visual claims not shown: ' + s.$('notice').textContent);
const items = [...s.w.document.querySelectorAll('#assist-visual-list li')];
out.claims = items.map(li => li.textContent);
if (items.length !== 1 || !/LLM_TRANSCRIBED_REVIEW_REQUIRED/.test(out.claims[0]) || !/img-001 · slide 10/.test(out.claims[0])) fail('visual claim row');
if (!/ERP-X -> EVENTHUB TOPIC ORDERS V2/.test(items[0].querySelector('blockquote').textContent)) fail('transcription shown');
if (!/Claims read in images \(transcription to confirm\)/.test(s.$('assist-result').textContent)) fail('markdown section');

// The bulk "add verified proposals" never adds a visual claim.
s.$('assist-apply').click();
await sleep(200);
if (/vis-topic/.test(s.$('assessment').value)) fail('bulk apply must not add a visual claim');

// The per-claim confirmation adds it as visual evidence and records the image SHA-256.
const button = items[0].querySelector('button');
if (button.textContent !== 'Confirm transcription') fail('confirm button label');
button.click();
await sleep(200);
const after = JSON.parse(s.$('assessment').value);
const added = after.claims.find(c => c.id === 'vis-topic');
out.added = added;
if (!added || JSON.stringify(added.evidence) !== JSON.stringify([{ slide: 10, kind: 'visual' }])) fail('confirmed claim as visual evidence');
if (!button.disabled || button.textContent !== 'Transcription confirmed') fail('button state after confirmation');
const applied = s.w.__iafProvenance.llm_applied;
if (!applied.some(a => a.id === 'vis-topic' && a.image_sha256 === image.sha256 && a.operation === 'extract')) fail('provenance with image sha');
if (!/VISUAL_REVIEW_REQUIRED/.test(s.$('notice').textContent)) fail('notice after confirmation');

// Redaction + non-synthetic classification: the user must confirm that images leave unredacted.
const internal = { ...assessment, classification: 'internal' };
s.$('assessment').value = JSON.stringify(internal);
s.$('assist-redact').value = 'Northwind';
s.$('assist-visuals').value = 'embedded';
let asked = '';
s.w.confirm = message => { asked = message; return false; };
const before = s.calls.length;
s.$('assist-extract').click();
await sleep(500);
out.redaction_prompt = asked;
if (!/Redaction does not apply to images/.test(asked)) fail('redaction confirmation');
out.calls_after = s.calls.slice(before);
if (s.calls.slice(before).includes('/api/review/assist/prepare')) fail('declined confirmation must send nothing');

// ---------------------------------------------------------------- French
s = await open('fr');
const fr = [...s.$('assist-visuals').options].map(o => o.textContent);
out.fr = { options: fr, rule: s.$('assist-visuals-rule').textContent };
if (fr[0] !== 'Aucun : texte seulement' || fr[1] !== 'Images incorporées') fail('French options');
if (!/Le masquage ne s'applique pas aux images/.test(out.fr.rule)) fail('French rule');
await loadDeck(s);
await prepare(s, 'embedded');
out.fr.summary = s.$('assist-visuals-summary').textContent;
if (!out.fr.summary.startsWith('Images qui quitteront la machine quand vous les joindrez à votre outil LLM : 4 (')) fail('French summary');
if (!/diapositive 10/.test(s.w.document.querySelector('#assist-visuals-files li').textContent)) fail('French location');

console.log(JSON.stringify(out, null, 1));
console.log('OK ui_visuals_e2e');
process.exit(0);
