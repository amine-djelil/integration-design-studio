// ADR-035: Studio pattern catalogue beyond the two delivery patterns. Drives "/" (app.js + home.js +
// studio-patterns.js) in jsdom against a real local IAF demo server: start from each starter brief, see the
// matching pattern proposed with its fit reasons, choose it, save, and get its pattern review. Synthetic data only.
// Run: node tests/ui/ui_patterns_e2e.mjs <server-url> <worktree>/iaf/ui   (jsdom must be resolvable)
import { JSDOM } from 'jsdom';
import fs from 'node:fs';

const base = process.argv[2], ui = process.argv[3];
const sleep = ms => new Promise(r => setTimeout(r, ms));
const out = {};
let page;
const fail = m => { console.error('FAIL:', m, '| notice =', page?.window.document.getElementById('notice')?.textContent); console.log(JSON.stringify(out, null, 1)); process.exit(1); };
const SCRIPTS = ['app.js', 'home.js', 'studio-patterns.js'];

function open(path) {
  const markup = fs.readFileSync(ui + '/index.html', 'utf8').replace(/<script src="\/[a-z-]+\.js"[^>]*><\/script>/g, '');
  const dom = new JSDOM(markup, { url: base + path, runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  w.fetch = (p, init) => fetch(base + p, init);
  w.confirm = () => true;
  w.URL.createObjectURL = () => 'blob:x';
  w.HTMLAnchorElement.prototype.click = () => {};
  w.went = [];
  w.eval(['i18n.js', ...SCRIPTS].map(s => fs.readFileSync(ui + '/' + s, 'utf8')).join('\n;\n') + '\n;\ngo = url => window.went.push(url);\n// test hooks: the page scripts share one strict eval scope\nwindow.__probe = { read: () => read(), current: () => current };');
  page = dom;
  return { w, doc: w.document, $: id => w.document.getElementById(id) };
}
const waitFor = async (cond, ms = 8000) => { for (let t = 0; t < ms && !cond(); t += 100) await sleep(100); return cond(); };
const token = (await (await fetch(base + '/api/bootstrap')).json()).token;
const example = await (await fetch(base + '/api/example', { headers: { 'X-IAF-Token': token } })).json();
const STARTERS = { 'pubsub-fanout': 'pubsub-fanout', 'file-transfer-b2b': 'file-transfer', 'saga-compensation': 'saga-compensation', 'api-led-layers': 'api-led-layers' };

// ---------------------------------------------------------------- 0. a need without the new answers sends no new key
let s = open('/');
if (!await waitFor(() => s.$('need-fan_out') && s.$('starter-cards').children.length >= 4)) fail('pattern questions or starters not shown');
s.$('new-project').click();
await sleep(200);
const radios = [...s.doc.querySelectorAll('[name=pattern]')].map(r => r.value);
out.radios = radios;
for (const id of ['request-response', 'durable-async', ...Object.values(STARTERS)]) if (!radios.includes(id)) fail('missing option ' + id);
s.$('objective').value = 'Synthetic legacy need.';
s.doc.querySelector('[name=pattern][value=request-response]').checked = true;
const legacy = s.w.__probe.read();
out.legacy_keys = Object.keys(legacy.values).sort();
if (Object.keys(legacy.values).some(k => ['fan_out', 'batch_files', 'multi_step', 'compensation_possible', 'system_composition', 'pattern_facts'].includes(k)))
  fail('a need that answers no pattern question must send no new key');

// ---------------------------------------------------------------- 1. each starter: proposed, chosen, saved, reviewed
out.dossiers = {};
for (const [starter, pattern] of Object.entries(STARTERS)) {
  s = open('/');
  if (!await waitFor(() => s.$('need-fan_out') && s.$('starter-cards').children.length >= 4)) fail(starter + ': page not ready');
  const card = [...s.$('starter-cards').children].find(c => c.dataset.starter === starter);
  [...card.querySelectorAll('button')].find(b => /Start from this starter/.test(b.textContent)).click();
  if (!await waitFor(() => s.doc.querySelector('#pattern-candidate-list [data-candidate="' + pattern + '"]'))) fail(starter + ': candidates not proposed');
  const proposed = s.doc.querySelector('#pattern-candidate-list [data-candidate="' + pattern + '"]');
  const row = { verdict: proposed.dataset.verdict, notice: s.$('notice').textContent.slice(0, 120) };
  if (proposed.dataset.verdict !== 'fits') fail(starter + ': matching pattern must fit, got ' + proposed.dataset.verdict);
  if (!/Why it fits/.test(proposed.textContent)) fail(starter + ': fit reasons missing');
  if (!proposed.querySelector('a[href^="https://"]')) fail(starter + ': sources missing');
  if (!/Matching pattern: /.test(s.$('notice').textContent)) fail(starter + ': starter notice must name the matching pattern');
  if (s.doc.querySelector('[name=pattern]:checked')) fail(starter + ': nothing may be chosen automatically');
  row.order = [...s.doc.querySelectorAll('#pattern-candidate-list [data-candidate]')].map(c => c.dataset.candidate + ':' + c.dataset.verdict);
  [...proposed.querySelectorAll('button')].find(b => /Choose this pattern/.test(b.textContent)).click();
  if (s.doc.querySelector('[name=pattern]:checked')?.value !== pattern) fail(starter + ': choice not applied');
  if (!proposed.classList.contains('chosen')) fail(starter + ': chosen card not marked');
  const facts = [...s.doc.querySelectorAll('#pattern-facts textarea[data-fact]')];
  row.facts = facts.length;
  if (facts.length < 5) fail(starter + ': reference controls of the pattern not shown');
  facts[0].value = 'Synthetic declaration for ' + facts[0].dataset.fact + '.';
  s.$('source').value = 'Synthetic source';
  s.$('target').value = 'Synthetic target';
  s.$('contract-id').value = example.values.contract.id;
  s.$('contract-version').value = example.values.contract.version;
  s.$('contract-document').value = JSON.stringify(example.values.contract.document);
  s.$('samples').value = JSON.stringify(example.samples);
  s.$('save').click();
  if (!await waitFor(() => ['Partial', 'Blocked'].includes(s.$('mode').textContent), 20000)) fail(starter + ': not saved, mode ' + s.$('mode').textContent);
  const current = s.w.__probe.current();
  row.mode = current.mode;
  if (current.input.values.preferred_pattern !== pattern) fail(starter + ': pattern not saved');
  if (current.input.values.pattern_facts?.[facts[0].dataset.fact] !== facts[0].value) fail(starter + ': declared control not saved');
  if (current.proposal.options.proposed_option !== pattern) fail(starter + ': not proposed to the review');
  if (current.proposal.options.alternatives.length !== 6) fail(starter + ': six candidates expected in the dossier');
  const by = key => current.findings.find(f => f.message.startsWith(key + ':'));
  for (const key of ['pattern-fit', 'pattern-structure', 'pattern-controls', 'pattern-review']) if (!by(key)) fail(starter + ': missing ' + key);
  row.fit = by('pattern-fit').status;
  row.controls = by('pattern-controls').message.match(/declared: (\d+\/\d+)/)?.[1];
  if (row.fit !== 'PASS' || by('pattern-structure').status !== 'PASS') fail(starter + ': fit/structure should pass');
  if (by('pattern-controls').status !== 'NOT_EVALUATED' || !/declared: 1\//.test(by('pattern-controls').message)) fail(starter + ': controls should count one declaration');
  if (by('pattern-review').method !== 'human') fail(starter + ': human review point expected');
  const openFacts = current.findings.filter(f => f.message.startsWith('question-fact-'));
  row.open_fact_points = openFacts.length;
  if (openFacts.length !== facts.length - 1) fail(starter + ': each undeclared control must be an open human point');
  if (!/need-fit/.test(s.$('design-content').textContent)) fail(starter + ': design tab must show the need fit');
  if (s.doc.querySelector('[name=pattern]:checked')?.value !== pattern) fail(starter + ': choice lost after reload');
  out.dossiers[starter] = row;
}

// ---------------------------------------------------------------- 2. a contradiction is shown and then evaluated as a failure
s = open('/');
if (!await waitFor(() => s.$('need-multi_step'))) fail('saga questions');
s.$('new-project').click();
await sleep(200);
s.$('need-multi_step').value = 'true';
s.$('need-compensation_possible').value = 'false';
s.$('need-multi_step').dispatchEvent(new s.w.Event('change', { bubbles: true }));
if (!await waitFor(() => s.doc.querySelector('#pattern-candidate-list [data-candidate="saga-compensation"]')?.dataset.verdict === 'does-not-fit')) fail('saga without compensation must not fit');
out.contradiction = s.doc.querySelector('#pattern-candidate-list [data-candidate="saga-compensation"] ul')?.textContent.slice(0, 120);

// ---------------------------------------------------------------- 3. French
s = open('/?lang=fr');
if (!await waitFor(() => s.$('need-fan_out'))) fail('fr: pattern questions');
out.fr_question = s.$('need-fan_out').parentElement.firstChild.textContent;
if (!/Plusieurs consommateurs indépendants/.test(out.fr_question)) fail('fr: question not translated');
s.$('new-project').click();
await sleep(200);
s.$('need-fan_out').value = 'true';
s.$('need-fan_out').dispatchEvent(new s.w.Event('change', { bubbles: true }));
if (!await waitFor(() => /Convient au besoin/.test(s.$('pattern-candidate-list').textContent))) fail('fr: verdicts not translated');
out.fr_title = s.doc.querySelector('#pattern-candidate-list [data-candidate="pubsub-fanout"] h2').textContent;
if (out.fr_title !== 'Diffusion par publication/abonnement') fail('fr: pattern title');
console.log(JSON.stringify(out, null, 1));
process.exit(0);
