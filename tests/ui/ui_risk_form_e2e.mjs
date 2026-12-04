// v1.27 (T-E01 part 2) headless check of the step 03 guided forms for risk scenarios, criterion
// dependencies and technical constraints, against a real local IAF server (synthetic data only).
// Usage: node ui_risk_form_e2e.mjs <server url> <worktree>/iaf/ui   (jsdom from ./node_modules)
import { JSDOM } from 'jsdom';
import fs from 'node:fs';

const base = process.argv[2], ui = process.argv[3];
const html = fs.readFileSync(ui + '/review.html', 'utf8').replace(/<script src="\/[a-z-]+\.js"[^>]*><\/script>/g, '');
const dom = new JSDOM(html, { url: base + '/review', runScripts: 'outside-only', pretendToBeVisual: true });
const { window } = dom;
window.fetch = (path, init) => fetch(base + path, init);
window.confirm = () => true;
window.URL.createObjectURL = () => 'blob:x';
window.HTMLAnchorElement.prototype.click = () => {};
// One evaluation: in a browser the classic scripts share one global lexical scope.
window.eval(['i18n.js', 'review.js', 'review-forms.js', 'review-forms-risk.js']
  .map(f => fs.readFileSync(ui + '/' + f, 'utf8')).join('\n;\n'));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const doc = window.document;
const $ = id => doc.getElementById(id);
const notice = () => $('notice').textContent;
const out = {};
const fail = m => {
  console.error('FAIL:', m, '| notice =', notice());
  for (const n of ['decision', 'stress', 'dependencies', 'technical_warrants']) console.error(' valid-' + n + ':', $('valid-' + n)?.textContent);
  console.log(JSON.stringify(out, null, 1)); process.exit(1);
};
const block = (form, prefix) => [...$(form + '-form').querySelectorAll('fieldset.form-block')].find(f => f.querySelector('legend').textContent.startsWith(prefix));
const rows = (form, prefix) => [...block(form, prefix).querySelectorAll(':scope > .form-row')];
const addIn = (form, prefix) => [...block(form, prefix).querySelectorAll(':scope > button')].pop().click();
const byLabel = (root, label) => root.querySelector('[aria-label="' + label + '"]');
const buttonIn = (form, re) => [...$(form + '-form').querySelectorAll('button')].find(b => re.test(b.textContent));
const type = (el, value) => {
  if (!el) fail('missing input for value ' + value);
  el.value = value; el.dispatchEvent(new window.Event('input', { bubbles: true }));
};
const select = (el, value) => {
  if (!el) fail('missing select for value ' + value);
  el.value = value; el.dispatchEvent(new window.Event('change', { bubbles: true }));
};
const tick = (root, value) => {
  const box = [...root.querySelectorAll('input[type=checkbox]')].find(i => i.value === value);
  if (!box) fail('missing checkbox ' + value);
  box.checked = true; box.dispatchEvent(new window.Event('change', { bubbles: true }));
};
const json = name => JSON.parse($(name).value);
const waitValid = async (name, re, ms = 8000) => {
  const end = Date.now() + ms;
  while (Date.now() < end) { if (re.test($('valid-' + name)?.textContent || '')) return true; await sleep(150); }
  return false;
};

await sleep(900);
// 0. Without a dossier, the forms say where their choices come from.
out.empty_hint = $('stress-form').textContent;
if (!/alternatives dossier first/.test(out.empty_hint)) fail('forms must ask for an alternatives dossier first');

// 1. Demo case: the demo dependency file is displayed by the form, then removed to start from scratch.
$('load-demo').click(); await sleep(1500);
if (rows('dependencies', 'Dependencies').length !== 2) fail('demo dependencies not rendered');
out.demo_dependencies_valid = await waitValid('dependencies', /✓ Valid/);
if (!out.demo_dependencies_valid) fail('demo dependencies should validate');
for (const name of ['stress', 'dependencies', 'technical_warrants']) {
  $(name).value = ''; $(name).dispatchEvent(new window.Event('input', { bubbles: true }));
  $(name).dispatchEvent(new window.Event('change', { bubbles: true }));
}
await sleep(300);

// 2. A risk scenario from scratch.
buttonIn('stress', /^Create risk scenarios$/).click(); await sleep(300);
if (json('stress').schema !== 'architecture-stress-cases/0.1') fail('blank stress file not written');
addIn('stress', 'Scenarios'); await sleep(300);
let card = rows('stress', 'Scenarios')[0];
type(byLabel(card, 'Id'), 'retry-storm');
type(byLabel(card, 'Title'), 'Partner retries every order after a network cut');
type(byLabel(card, 'Trigger'), 'Network cut between partner and mediation');
type(byLabel(card, 'Owner'), 'integration-owner');
type(byLabel(card, 'Declared hypotheses'), 'The partner retries without a stable business key\nThe ERP accepts the second copy');
tick(card, 'idempotency'); await sleep(300);
card = rows('stress', 'Scenarios')[0];
out.effect_pairs = [...card.querySelectorAll('.assessment-row .chip')].map(c => c.textContent);
if (out.effect_pairs.length !== 2) fail('one effect per alternative on the affected criterion');
select(byLabel(card, 'Assessment of sync × idempotency'), 'unfavorable');
type(byLabel(card, 'Rationale of sync × idempotency'), 'Hypothesis: duplicate orders reach the ERP twice.');
select(byLabel(card, 'Assessment of durable × idempotency'), 'uncertain');
type(byLabel(card, 'Rationale of durable × idempotency'), 'Hypothesis: deduplication is declared but not tested.');
await sleep(500);
const stress = json('stress');
out.stress_effects = stress.scenarios[0].effects.map(e => e.option_id + '/' + e.criterion_id + '=' + e.assessment);
if (out.stress_effects.join() !== 'sync/idempotency=unfavorable,durable/idempotency=uncertain') fail('stress effects not written: ' + out.stress_effects);

// 3. A criterion dependency from scratch.
buttonIn('dependencies', /^Create criterion dependencies$/).click(); await sleep(300);
addIn('dependencies', 'Dependencies'); await sleep(300);
select(byLabel(rows('dependencies', 'Dependencies')[0], 'Prerequisite criterion'), 'idempotency'); await sleep(200);
select(byLabel(rows('dependencies', 'Dependencies')[0], 'Dependent criterion'), 'idempotency'); await sleep(200);
out.self_dependency_hint = /cannot depend on itself/.test($('dependencies-form').textContent);
if (!out.self_dependency_hint) fail('self-dependency must be flagged in the form');
select(byLabel(rows('dependencies', 'Dependencies')[0], 'Dependent criterion'), 'service'); await sleep(200);
card = rows('dependencies', 'Dependencies')[0];
type(byLabel(card, 'Reason'), 'Retry-storm-dedup changes what the ERP service contract must state');
type(byLabel(card, 'Owner'), 'erp-owner');

// 4. A technical constraint from scratch (typed values, evidence limited to the linked facts).
buttonIn('technical_warrants', /^Create technical constraints$/).click(); await sleep(300);
addIn('technical_warrants', 'Checks'); await sleep(300);
select(byLabel(rows('technical_warrants', 'Checks')[0], 'Alternative'), 'sync'); await sleep(200);
select(byLabel(rows('technical_warrants', 'Checks')[0], 'Criterion'), 'idempotency'); await sleep(200);
card = rows('technical_warrants', 'Checks')[0];
out.requirement_prefilled = byLabel(card, 'Requirement').value;
if (out.requirement_prefilled !== 'order-identity') fail('requirement must come from the criterion link');
out.claims_offered = [...card.querySelectorAll('input[type=checkbox][value]')].map(i => i.value).filter(v => v !== 'on');
if (out.claims_offered.join() !== 'duplicate-a') fail('only facts linked to sync × idempotency may be offered: ' + out.claims_offered);
type(byLabel(card, 'Attribute (identifier)'), 'duplicate_window_seconds');
select(byLabel(card, 'Unit'), 'seconds'); await sleep(200);
card = rows('technical_warrants', 'Checks')[0];
select(byLabel(card, 'Operator'), 'at_least');
type(byLabel(card, 'Expected value'), '3600');
type(byLabel(card, 'Requirement scope system'), 'synthetic-erp');
type(byLabel(card, 'Requirement scope flow'), 'partner-orders');
type(byLabel(card, 'Requirement scope environment'), 'synthetic');
type(byLabel(card, 'Observed value'), '600');
tick(card, 'duplicate-a');
type(byLabel(card, 'Explanation'), 'Declared by the reviewer for this synthetic case.');
type(byLabel(card, 'Owner'), 'erp-owner');
type(byLabel(card, 'Reason'), 'Retries can arrive up to one hour later.');
await sleep(600);
const check = json('technical_warrants').checks[0];
out.typed_values = [typeof check.expected, typeof check.observed.value, JSON.stringify(check.observed.scope) === JSON.stringify(check.expected_scope)];
if (out.typed_values.join() !== 'number,number,true') fail('typed values or scope not written: ' + out.typed_values);

// 5. New files pin no dossier yet: validation asks for a repin; the form's button recomputes it.
out.stale_before_repin = await waitValid('stress', /STRESS_STALE_DECISION/);
if (!out.stale_before_repin) fail('a fresh stress file must ask for a repin');
buttonIn('stress', /^Recompute fingerprints$/).click(); await sleep(2500);
for (const name of ['stress', 'dependencies', 'technical_warrants']) {
  out[name + '_valid'] = await waitValid(name, /✓ Valid/, 10000);
  if (!out[name + '_valid']) fail(name + ' should validate after repin');
}
out.pins_shown = /Pinned dossier fingerprint: [0-9a-f]{16}…/.test($('stress-form').textContent);
if (!out.pins_shown) fail('pinned fingerprint must be shown after repin');
out.scenario_kept_after_repin = rows('stress', 'Scenarios').length === 1 && json('stress').scenarios[0].id === 'retry-storm';
if (!out.scenario_kept_after_repin) fail('scenario lost by the repin');

// 6. Run the review: the reports mention the scenario and the dependency.
$('run-review').click(); await sleep(7000);
out.run_notice = notice();
if (!/Review saved/.test(out.run_notice)) fail('review must run with the form-built files');
const reports = {};
for (const b of $('report-switcher').querySelectorAll('button')) { b.click(); reports[b.textContent] = $('report-view').textContent; }
out.reports = Object.keys(reports);
const stressReport = reports['STRESS-REVIEW.md'] || '', depReport = reports['DEPENDENCY-REVIEW.md'] || '';
out.stress_report_mentions = /retry-storm/.test(stressReport) && /Partner retries every order/.test(stressReport);
out.dependency_report_mentions = /`idempotency` → `service`/.test(depReport) && /Retry-storm-dedup/.test(depReport) && /Scenario retry-storm/.test(depReport);
if (!out.stress_report_mentions) fail('STRESS-REVIEW.md must mention the scenario');
if (!out.dependency_report_mentions) fail('DEPENDENCY-REVIEW.md must mention the dependency');
out.warrant_report = Object.keys(reports).filter(n => /WARRANT/i.test(n) && /duplicate_window_seconds/.test(reports[n]));
console.log(JSON.stringify(out, null, 1));
process.exit(0);
