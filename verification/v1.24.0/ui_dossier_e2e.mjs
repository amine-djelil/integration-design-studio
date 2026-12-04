// v1.23 (ADR-033 steps 1-2): one application, two entry points, pinned bridges.
// Drives "/" (app.js + home.js) and "/review" (review.js + review-forms.js) in jsdom against
// a real local IAF demo server. Synthetic data only.
import { JSDOM } from 'jsdom';
import fs from 'node:fs';

const base = process.argv[2], ui = process.argv[3];
const sleep = ms => new Promise(r => setTimeout(r, ms));
const out = {};
let page;
const fail = m => { console.error('FAIL:', m, '| notice =', page?.window.document.getElementById('notice')?.textContent); console.log(JSON.stringify(out, null, 1)); process.exit(1); };

function open(path, html, scripts, hooks = '') {
  const markup = fs.readFileSync(ui + '/' + html, 'utf8').replace(/<script src="\/[a-z-]+\.js"[^>]*><\/script>/g, '');
  const dom = new JSDOM(markup, { url: base + path, runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  w.fetch = (p, init) => fetch(base + p, init);
  w.confirm = () => true;
  w.URL.createObjectURL = () => 'blob:x';
  w.HTMLAnchorElement.prototype.click = () => {};
  w.went = [];
  const navigation = scripts.includes('home.js') ? 'go = url => window.went.push(url);' : '';
  w.eval(['i18n.js', ...scripts].map(s => fs.readFileSync(ui + '/' + s, 'utf8')).join('\n;\n') + '\n;\n' + navigation + hooks);
  page = dom;
  return { w, doc: w.document, $: id => w.document.getElementById(id) };
}
const ev = (w, el, type) => el.dispatchEvent(new w.Event(type, { bubbles: true }));

// ---------------------------------------------------------------- 1. design on "/"
let s = open('/', 'index.html', ['app.js', 'home.js']);
await sleep(900);
out.home_buttons = [s.$('new-project').textContent, s.doc.querySelector('.new-review').getAttribute('href')];
s.$('example').click(); await sleep(400);
s.$('save').click(); await sleep(3500);
const designRows = () => [...s.$('projects').querySelectorAll('button')].map(b => b.textContent);
out.list_after_design = designRows();
if (!out.list_after_design.some(t => /Design/.test(t))) fail('design dossier not listed as Conception');
if (s.$('submit-review').hidden) fail('submit to review must be offered on a saved design');
s.$('submit-review').click(); await sleep(800);
out.submit_navigation = s.w.went[0];
if (!/^\/review#from-project=p-[0-9a-f]{32}$/.test(out.submit_navigation || '')) fail('submit to review navigation');
const projectId = out.submit_navigation.split('=')[1];

// ---------------------------------------------------------------- 2. review seeded from the design
s = open('/review#from-project=' + projectId, 'review.html', ['review.js', 'review-forms.js'],
  'window.__setSource = value => { source = value; drawSource(); };');
await sleep(1500);
out.review_banner = s.$('dossier-links').textContent;
if (!/Review prepared from design dossier/.test(out.review_banner)) fail('seed banner');
const seeded = JSON.parse(s.$('decision').value);
out.seeded = { criteria: seeded.options.criteria.map(c => c.id), alternatives: seeded.options.alternatives.map(a => a.id) };
const example = await (await fetch(base + '/api/review/example', { headers: { 'X-IAF-Token': (await (await fetch(base + '/api/bootstrap')).json()).token } })).json();
s.w.__setSource(example.source);
s.$('assessment').value = JSON.stringify(example.assessment, null, 2);
ev(s.w, s.$('assessment'), 'input'); ev(s.w, s.$('assessment'), 'change');
await sleep(600);
const block = prefix => [...s.doc.querySelectorAll('#decision-form fieldset.form-block')].find(f => f.querySelector('legend').textContent.startsWith(prefix));
const rows = prefix => [...block(prefix).querySelectorAll(':scope > .form-row')];
const req = seeded.brief.requirements[0].id;
for (let i = 0; i < seeded.options.criteria.length; i++) {
  const row = rows('3. Comparison criteria')[i];
  for (const value of [req, 'service']) {
    const box = [...row.querySelectorAll('input[type=checkbox]')].find(x => x.value === value);
    if (!box) fail('missing checkbox ' + value);
    box.checked = true; ev(s.w, box, 'change'); await sleep(250);
  }
  const fresh = rows('3. Comparison criteria')[i];
  for (const [label, value] of [['Owner', 'synthetic-reviewer'], ['Question to investigate', 'Is the service contract described?']]) {
    const input = fresh.querySelector('[aria-label="' + label + '"]');
    input.value = value; ev(s.w, input, 'input');
  }
  await sleep(400);
}
await sleep(1500);
out.validity_before_repin = s.$('valid-decision').textContent.slice(0, 120);
const repin = s.$('valid-decision').querySelector('button');
if (!repin) fail('repin shortcut expected after linking');
repin.click(); await sleep(2500);
for (let i = 0; i < 30 && !/✓ Valid/.test(s.$('valid-decision').textContent); i++) await sleep(200);
out.validity_after_repin = s.$('valid-decision').textContent.slice(0, 80);
if (!/✓ Valid/.test(out.validity_after_repin)) fail('seeded decision should validate once linked and repinned');
s.$('run-review').click(); await sleep(6000);
out.run_notice = s.$('notice').textContent;
if (!/Review saved/.test(out.run_notice)) fail('review run');
await sleep(800);
out.case_links = s.$('dossier-links').textContent;
if (!/Review derived from design dossier/.test(out.case_links) || !/carried over as is/.test(out.case_links)) fail('origin not shown on the saved review');
const back = s.$('dossier-links').querySelector('a.button-link');
out.redesign_href = back?.getAttribute('href');
if (!/^\/#new-from-review=r-/.test(out.redesign_href || '')) fail('redesign link');
const caseId = out.redesign_href.split('=')[1];

// ---------------------------------------------------------------- 3. back to design from the review
s = open('/#new-from-review=' + caseId, 'index.html', ['app.js', 'home.js']);
await sleep(1800);
out.redesign_banner = s.$('origin-banner').textContent;
if (!/Prepared from review/.test(out.redesign_banner)) fail('redesign banner');
out.redesign_fields = { objective: s.$('objective').value.slice(0, 60), source: s.$('source').value, target: s.$('target').value };
if (!out.redesign_fields.source || !out.redesign_fields.target) fail('source/target not carried');
s.$('save').click(); await sleep(3500);
out.redesign_saved_banner = s.$('origin-banner').textContent;
if (!/Dossier derived from review/.test(out.redesign_saved_banner)) fail('saved design must show its verified origin');
out.final_list = [...s.$('projects').querySelectorAll('button')].map(b => b.textContent);
if (out.final_list.length !== 3) fail('expected 2 design dossiers and 1 review in one list');
if (!out.final_list.some(t => /Review/.test(t) && /derived from a design/.test(t))) fail('review row should show its design origin');
if (!out.final_list.some(t => /Design/.test(t) && /derived from a review/.test(t))) fail('design row should show its review origin');
const reviewRow = [...s.$('projects').querySelectorAll('button')].find(b => b.dataset.kind === 'review');
reviewRow.click();
out.open_review_navigation = s.w.went.pop();
if (out.open_review_navigation !== '/review#case=' + caseId) fail('review row opens the review page');
console.log(JSON.stringify(out, null, 1));
process.exit(0);
