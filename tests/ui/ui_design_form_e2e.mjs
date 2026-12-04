// v1.27 (T-E01 part 2) headless check of the /review guided HLD / Detailed Design form (step 05),
// against a real local IAF server (synthetic data only).
// Usage: node tests/ui/ui_design_form_e2e.mjs <server-url> <worktree>/iaf/ui   (jsdom installed with npm in NODE_PATH)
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
const scripts = ['i18n.js', 'review.js', 'review-forms.js', 'review-forms-org.js', 'review-forms-design.js', 'review-forms-risk.js'];
window.eval(scripts.map(s => fs.readFileSync(ui + '/' + s, 'utf8')).join('\n;\n'));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const doc = window.document;
const $ = id => doc.getElementById(id);
const notice = () => $('notice').textContent;
const out = {};
const fail = m => { console.error('FAIL:', m, '| notice =', notice(), '| design validity =', $('valid-design_details')?.textContent); console.log(JSON.stringify(out, null, 1)); process.exit(1); };
const block = prefix => [...doc.querySelectorAll('#design-form fieldset.form-block')].find(f => f.querySelector('legend').textContent.startsWith(prefix)) || fail('missing block ' + prefix);
const card = (prefix, head) => [...block(prefix).querySelectorAll(':scope > .form-row')].find(r => r.querySelector('strong').textContent.startsWith(head)) || fail('missing card ' + head);
const byLabel = (root, label) => root.querySelector('[aria-label="' + label + '"]') || fail('missing field ' + label);
const type = (el, value) => { el.value = value; el.dispatchEvent(new window.Event('input', { bubbles: true })); };
const select = (el, value) => { el.value = value; el.dispatchEvent(new window.Event('change', { bubbles: true })); };
const tick = (root, value) => {
  const box = [...root.querySelectorAll('input[type=checkbox]')].find(i => i.value === value) || fail('missing checkbox ' + value);
  box.checked = true; box.dispatchEvent(new window.Event('change', { bubbles: true }));
};
const documentIt = async (prefix, head, id) => {
  const box = byLabel(card(prefix, head), 'Document ' + id);
  box.checked = true; box.dispatchEvent(new window.Event('change', { bubbles: true }));
  await sleep(120);
  return card(prefix, head);
};
const details = () => JSON.parse($('design_details').value);
const waitValid = async (name, re, ms = 8000) => {
  const end = Date.now() + ms;
  while (Date.now() < end) { if (re.test($('valid-' + name)?.textContent || '')) return true; await sleep(150); }
  return false;
};

await sleep(900);
// 1. The demo details are readable in the form, grouped as an architect expects, and valid.
$('load-demo').click(); await sleep(1500);
out.blocks = [...doc.querySelectorAll('#design-form legend')].map(l => l.textContent);
if (out.blocks.length !== 8) fail('expected 8 design groups');
out.demo_valid = await waitValid('design_details', /✓ Valid/);
if (!out.demo_valid) fail('demo design details should validate');
const proposed = JSON.parse($('decision').value).options.proposed_option;

// 2. Clear the design details: the form offers to create them for the proposed option.
$('design_details').value = '';
$('design_details').dispatchEvent(new window.Event('input', { bubbles: true }));
$('design_details').dispatchEvent(new window.Event('change', { bubbles: true }));
await sleep(300);
if (doc.querySelector('#design-form fieldset')) fail('cleared details must not render groups');
const create = $('design-form-new') || fail('create button missing');
if (!/Create design details/.test(create.textContent)) fail('create label');
create.click(); await sleep(300);
out.created = details();
if (out.created.candidate_option_id !== proposed || out.created.components.length) fail('blank details must target the proposed option');
out.preview_all_gaps = $('design-form').querySelectorAll('.design-gaps li').length;

// 3. Rebuild them with the form only.
for (const [id, name] of [['partner', 'Partner order portal'], ['integration', 'Integration mediation'], ['erp', 'ERP order service']]) {
  const c = await documentIt('2. Components', id, id);
  type(byLabel(c, 'Component name'), name);
  type(byLabel(c, 'Responsibility'), 'FORM-E2E responsibility of ' + id);
  type(byLabel(c, 'Trust boundary / domain'), id + ' domain');
  type(byLabel(c, 'Owner'), id + '-owner');
}
for (const id of ['receive', 'invoke']) {
  const c = await documentIt('3. Interfaces', id, id);
  select(byLabel(c, 'Mode of ' + id), 'synchronous');
  type(byLabel(c, 'Owner'), 'integration-owner');
  type(byLabel(c, 'Error handling'), 'FORM-E2E errors for ' + id);
  type(byLabel(c, 'Assumptions of ' + id), 'Declared by the architect');
}
{
  const c = await documentIt('4. Data', 'order-json', 'order-json');
  type(byLabel(c, 'Contract owner'), 'erp-owner');
  type(byLabel(c, 'Data / payload semantics'), 'FORM-E2E order payload');
  type(byLabel(c, 'Data / payload semantics'), '');   // emptied again: must stay a gap, not ""
  type(byLabel(c, 'Verification plan'), 'Review the schema with the ERP owner');
  tick(c, 'api');
}
{
  let c = await documentIt('5. Security', 'Security', 'security');
  type(byLabel(c, 'Proposed measures or justification'), 'FORM-E2E OAuth client credentials, to review');
  type(byLabel(c, 'Owner'), 'security-owner');
  type(byLabel(c, 'Verification plan'), 'Security review of the credential lifecycle');
  tick(c, 'erp-contract');
  tick(c, 'service'); await sleep(450);
  c = card('5. Security', 'Security');
  out.security_claims = [...byLabel(c, 'Cited facts for security').querySelectorAll('input')].map(i => i.value);
}
{
  const c = await documentIt('7. Non-functional', 'Criterion service', 'service');
  type(byLabel(c, 'Proposed design response'), 'FORM-E2E documented service identifier');
  type(byLabel(c, 'Verification plan'), 'Obtain the full schema');
  out.service_owner_prefilled = byLabel(c, 'Owner').value;
  tick(c, 'api');
}
await sleep(600);
out.built = details();
if (out.built.components.length !== 3 || out.built.exchanges.length !== 2 || out.built.cross_cutting[0].status !== 'open') fail('form did not write the JSON');
if ('payload_semantics' in out.built.contracts[0]) fail('an emptied optional field must be removed (gap kept visible)');
out.preview_gaps = [...$('design-form').querySelectorAll('.design-gaps li')].map(li => li.textContent);
if (!out.preview_gaps.includes('domain privacy') || !out.preview_gaps.includes('domain security (open point)')) fail('open-point preview');

// 4. Validate: fresh details are not pinned; the repin flow pins them, then they are valid.
out.stale_before_repin = await waitValid('design_details', /DOSSIER_STALE/);
if (!out.stale_before_repin) fail('unpinned details must be reported stale');
$('design-form-repin').click(); await sleep(2500);
out.pinned = details().decision_request_sha256 !== '0'.repeat(64);
out.valid_after_repin = await waitValid('design_details', /✓ Valid/);
if (!out.pinned || !out.valid_after_repin) fail('details should validate after repin');

// 5. Run the review: the HLD draft carries a value entered in the form, the DD keeps the gap.
$('run-review').click(); await sleep(7000);
out.run_notice = notice();
if (!/Review saved/.test(out.run_notice)) fail('review run');
const show = name => {
  const b = [...$('report-switcher').querySelectorAll('button')].find(x => x.textContent === name) || fail('missing report ' + name);
  b.click();
  return $('report-view').textContent;
};
const hld = show('HLD-DRAFT.md');
out.hld_has_component = hld.includes('FORM-E2E responsibility of integration');
out.hld_has_security = hld.includes('FORM-E2E OAuth client credentials, to review');
if (!out.hld_has_component || !out.hld_has_security) fail('HLD-DRAFT.md must contain values entered in the form');
const dd = show('DETAILED-DESIGN-DRAFT.md');
out.dd_has_error_handling = dd.includes('FORM-E2E errors for invoke');
out.dd_keeps_gap = /Data properties: \*\*NOT_SPECIFIED\*\*/.test(dd);
if (!out.dd_has_error_handling || !out.dd_keeps_gap) fail('DETAILED-DESIGN-DRAFT.md content');
delete out.built; delete out.created;
console.log(JSON.stringify(out, null, 1));
process.exit(0);
