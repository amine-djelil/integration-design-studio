// v1.27 (T-E03): Studio modes explained + topology starters. Drives "/" (app.js + home.js) and "/review"
// (review.js + forms) in jsdom against a real local IAF demo server. Synthetic data only.
// Run: node tests/ui/ui_starters_e2e.mjs <server-url> <worktree>/iaf/ui   (jsdom must be resolvable)
import { JSDOM } from 'jsdom';
import fs from 'node:fs';

const base = process.argv[2], ui = process.argv[3];
const sleep = ms => new Promise(r => setTimeout(r, ms));
const out = {};
let page;
const fail = m => { console.error('FAIL:', m, '| notice =', page?.window.document.getElementById('notice')?.textContent); console.log(JSON.stringify(out, null, 1)); process.exit(1); };

function open(path, html, scripts) {
  const markup = fs.readFileSync(ui + '/' + html, 'utf8').replace(/<script src="\/[a-z-]+\.js"[^>]*><\/script>/g, '');
  const dom = new JSDOM(markup, { url: base + path, runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  w.fetch = (p, init) => fetch(base + p, init);
  w.confirm = () => true;
  w.URL.createObjectURL = () => 'blob:x';
  w.HTMLAnchorElement.prototype.click = () => {};
  w.went = [];
  const navigation = scripts.includes('home.js') ? 'go = url => window.went.push(url);' : '';
  w.eval(['i18n.js', ...scripts].map(s => fs.readFileSync(ui + '/' + s, 'utf8')).join('\n;\n') + '\n;\n' + navigation);
  page = dom;
  return { w, doc: w.document, $: id => w.document.getElementById(id) };
}
const ev = (w, el, type) => el.dispatchEvent(new w.Event(type, { bubbles: true }));
const waitFor = async (cond, ms = 8000) => { for (let t = 0; t < ms && !cond(); t += 100) await sleep(100); return cond(); };

// ---------------------------------------------------------------- 1. starters listed on "/"
let s = open('/', 'index.html', ['app.js', 'home.js']);
if (!await waitFor(() => s.$('starter-cards').children.length >= 4)) fail('starter cards not listed');
out.starters = [...s.$('starter-cards').children].map(c => c.dataset.starter);
for (const id of ['pubsub-fanout', 'file-transfer-b2b', 'saga-compensation', 'api-led-layers'])
  if (!out.starters.includes(id)) fail('missing starter ' + id);
const card = [...s.$('starter-cards').children].find(c => c.dataset.starter === 'api-led-layers');
if (!card.querySelector('a[href^="https://"]')) fail('starter card must cite its references');
if (!/Starter, not a design/.test(card.textContent)) fail('starter card must say it is not a design');

// ---------------------------------------------------------------- 2. start a dossier from a starter
[...card.querySelectorAll('button')].find(b => /Start from this starter/.test(b.textContent)).click();
await sleep(500);
out.objective = s.$('objective').value;
if (!/consolidated business view/.test(out.objective)) fail('objective not seeded');
if (s.$('response_required').value !== 'true') fail('response_required not seeded');
if (s.$('source').value !== '' || !/Consumer channel/.test(s.$('source').placeholder)) fail('systems must stay unknown, with a hint only');
out.notice = s.$('notice').textContent;
if (!/Starter loaded, not saved/.test(out.notice)) fail('starter notice');
const panel = s.$('starter-structure');
if (!panel || !/matching catalogue pattern/.test(panel.textContent)) fail('starter structure panel with its limits');
if (JSON.parse(s.$('starter-brief').value).schema !== 'design-brief/0.1') fail('starter brief copy');
out.draft_help = s.$('mode-help')?.textContent.slice(0, 160);
if (!/Draft: no review/.test(out.draft_help || '') || !/To compute a first review/.test(out.draft_help)) fail('draft explanation');
if (!s.$('mode-help').querySelector('li.done') || !s.$('mode-help').querySelector('li.todo')) fail('draft checklist must show done and missing essentials');

// complete the minimal need (synthetic) and save
const example = await (await fetch(base + '/api/example', { headers: { 'X-IAF-Token': (await (await fetch(base + '/api/bootstrap')).json()).token } })).json();
s.$('source').value = 'Synthetic channel app';
s.$('target').value = 'Synthetic experience API';
s.$('contract-id').value = example.values.contract.id;
s.$('contract-version').value = example.values.contract.version;
s.$('contract-document').value = JSON.stringify(example.values.contract.document);
s.$('samples').value = JSON.stringify(example.samples);
s.doc.querySelector('[name=pattern][value=request-response]').checked = true;
s.$('save').click();
if (!await waitFor(() => s.$('mode').textContent === 'Partial', 15000)) fail('expected Partial after save, got ' + s.$('mode').textContent);
const help = s.$('mode-help');
out.partial_help = help.textContent.slice(0, 240);
if (!/normal outcome/.test(help.textContent)) fail('Partial must be explained as the normal outcome of a sound design');
if (!/What “Continue” would require/.test(help.textContent)) fail('Continue requirements');
const human = [...help.querySelectorAll('details li')].filter(li => li.classList.contains('todo'));
out.human_points = human.length;
if (!human.length) fail('remaining human points checklist');
if (!/Partial: /.test(s.$('mode').title)) fail('mode badge tooltip');
if (!s.$('starter-structure')) fail('starter panel kept for the dossier just created');
if (!await waitFor(() => [...s.$('projects').querySelectorAll('button')].some(b => /Design/.test(b.textContent)))) fail('dossier listed');
if (!/saved/.test(s.$('notice').textContent)) fail('save notice');

// ---------------------------------------------------------------- 3. French UI
s = open('/?lang=fr', 'index.html', ['app.js', 'home.js']);
if (!await waitFor(() => s.$('starter-cards').children.length >= 4)) fail('fr: starter cards');
out.fr_heading = s.$('starters').querySelector('h2').textContent;
if (out.fr_heading !== "Partir d'une amorce de topologie") fail('fr heading');
if (!/Partir de cette amorce/.test(s.$('starter-cards').textContent)) fail('fr button');

// ---------------------------------------------------------------- 4. review workbench skeleton brief
s = open('/review', 'review.html', ['review.js', 'review-forms.js', 'review-forms-org.js', 'review-forms-design.js', 'review-forms-risk.js']);
if (!await waitFor(() => s.$('skeleton-starter').options.length >= 5)) fail('review starter options');
s.$('skeleton-starter').value = 'saga-compensation';
ev(s.w, s.$('skeleton-starter'), 'change');
await sleep(100);
const brief = JSON.parse(s.$('skeleton-brief').value);
out.review_brief = brief.id;
if (brief.id !== 'starter-saga-compensation') fail('skeleton brief not filled');
if (!/No review style matches/.test(s.$('skeleton-starter-note').textContent)) fail('saga has no review style: say so');
console.log(JSON.stringify(out, null, 1));
process.exit(0);
