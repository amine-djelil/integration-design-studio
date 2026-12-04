// v1.27 (T-E01 part 2) headless check of the step 04 guided organisation form, against a real local IAF server
// (synthetic data only). Builds a policy pack + project context from scratch for the demo alternatives, checks the
// live validation, repins, runs a review and reads ORGANIZATION-GOVERNANCE.md.
// Usage: node tests/ui/ui_org_form_e2e.mjs <server-url> <worktree>/iaf/ui   (JSDOM_PATH may point to jsdom's entry file)
import fs from 'node:fs';
import { createHash } from 'node:crypto';

const { JSDOM } = await import(process.env.JSDOM_PATH || 'jsdom');
const base = process.argv[2], ui = process.argv[3];
const html = fs.readFileSync(ui + '/review.html', 'utf8').replace(/<script src="\/[a-z-]+\.js"[^>]*><\/script>/g, '');
const dom = new JSDOM(html, { url: base + '/review', runScripts: 'outside-only', pretendToBeVisual: true });
const { window } = dom;
window.fetch = (path, init) => fetch(base + path, init);
window.confirm = () => true;
if (!window.crypto?.subtle) Object.defineProperty(window, 'crypto', { value: globalThis.crypto, configurable: true });
window.TextEncoder = TextEncoder;
// One evaluation: in a browser the classic scripts share one global lexical scope.
window.eval(['i18n.js', 'review.js', 'review-forms.js', 'review-forms-org.js'].map(f => fs.readFileSync(ui + '/' + f, 'utf8')).join('\n;\n'));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const doc = window.document;
const $ = id => doc.getElementById(id);
const notice = () => $('notice').textContent;
const out = {};
const fail = m => {
  console.error('FAIL:', m, '| notice =', notice(), '| pack =', $('valid-organization_pack')?.textContent,
    '| context =', $('valid-organization_context')?.textContent, '| sources =', $('valid-organization_sources')?.textContent);
  console.log(JSON.stringify(out, null, 1));
  process.exit(1);
};
const form = () => $('org-form-body');
const block = prefix => [...form().querySelectorAll('fieldset.form-block')].find(f => f.querySelector('legend').textContent.startsWith(prefix)) || fail('missing block ' + prefix);
const rows = prefix => [...block(prefix).querySelectorAll(':scope > .form-row')];
const byLabel = (root, label, n = 0) => root.querySelectorAll('[aria-label="' + label + '"]')[n] || fail('missing control ' + label);
const type = (el, value, commit = false) => {
  el.value = value;
  el.dispatchEvent(new window.Event(commit ? 'change' : 'input', { bubbles: true }));
};
const select = (el, value) => { el.value = value; el.dispatchEvent(new window.Event('change', { bubbles: true })); };
const tick = (root, value) => {
  const box = [...root.querySelectorAll('input[type=checkbox]')].find(i => i.value === value) || fail('missing checkbox ' + value);
  box.checked = true; box.dispatchEvent(new window.Event('change', { bubbles: true }));
};
const button = (root, re) => [...root.querySelectorAll('button')].find(b => re.test(b.textContent)) || fail('missing button ' + re);
const addIn = prefix => [...block(prefix).querySelectorAll(':scope > button')].pop().click();
const json = name => JSON.parse($(name).value);
const waitFor = async (test, ms = 8000) => {
  const end = Date.now() + ms;
  while (Date.now() < end) { if (test()) return true; await sleep(150); }
  return false;
};
const validity = name => $('valid-' + name)?.textContent || '';

await sleep(900);
$('load-demo').click(); await sleep(1500);
const alternatives = json('decision').options.alternatives.map(a => a.id);
out.demo_alternatives = alternatives;
out.demo_pack_rendered = !!block('C. Policies') && rows('C. Policies').length === json('organization_pack').policies.length;
if (!out.demo_pack_rendered) fail('demo pack not shown in the form');

// 1. Start from scratch: empty pack and context, aligned on the dossier's alternatives.
button(form(), /Start from an empty pack/).click(); await sleep(400);
out.blank_context_options = json('organization_context').options.map(o => o.option_id);
if (out.blank_context_options.join() !== alternatives.join()) fail('blank context must list the dossier alternatives');
type(byLabel(block('A. Policy pack'), 'Pack identifier'), 'form-org-pack');
type(byLabel(block('A. Policy pack'), 'Organisation identifier'), 'form-org');
type(byLabel(block('A. Policy pack'), 'Owner'), 'Fictional architecture board');

// 2. One source with a snapshot: its SHA-256 is computed in the page.
addIn('B. Sources'); await sleep(250);
let src = rows('B. Sources')[0];
type(byLabel(src, 'Id'), 'S-ACK', true); await sleep(250);
src = rows('B. Sources')[0];
type(byLabel(src, 'Title'), 'Acknowledgement standard (fictional)');
type(byLabel(src, 'Issuer'), 'Fictional architecture board');
type(byLabel(src, 'Locator (URL or section)'), 'https://example.invalid/standards#ack');
type(byLabel(src, 'Snapshot file name'), 'ack-standard.md', true); await sleep(250);
src = rows('B. Sources')[0];
const snapshot = '# Acknowledgement standard — fictional\n\nPOL-ACK: separate the technical receipt from business completion.\n';
type(byLabel(src, 'Snapshot text'), snapshot); await sleep(600);
const expectedSha = createHash('sha256').update(snapshot, 'utf8').digest('hex');
out.sha_computed = json('organization_pack').sources[0]?.sha256 === expectedSha;
if (!out.sha_computed) fail('snapshot fingerprint not computed in the browser');
out.snapshot_written = json('organization_sources')['sources/ack-standard.md'] === snapshot;
if (!out.snapshot_written) fail('snapshot text not written to organization_sources');

// 3. One mandatory policy, declared approved, applicable in AMER.
addIn('C. Policies'); await sleep(250);
let pol = rows('C. Policies')[0];
type(byLabel(pol, 'Id'), 'POL-ACK', true); await sleep(250);
pol = rows('C. Policies')[0];
type(byLabel(pol, 'Title'), 'Separate technical receipt from business completion');
select(byLabel(pol, 'Lifecycle'), 'declared_approved');
select(byLabel(pol, 'Severity'), 'mandatory');
type(byLabel(pol, 'Owner'), 'Integration policy owner');
type(byLabel(pol, 'Effective from'), '2026-10-01');
type(byLabel(pol, 'Requirement text'), 'Order intake must distinguish transport receipt from business completion.');
tick(pol, 'S-ACK'); await sleep(300);
pol = rows('C. Policies')[0];
button(pol, /Add a condition/).click(); await sleep(250);
pol = rows('C. Policies')[0];
const applies = byLabel(pol, 'Applies when');
type(byLabel(applies, 'Facet'), 'context.region');
type(byLabel(applies, 'Value'), 'AMER');
const expected = [...pol.querySelectorAll('.field.compact')].find(f => f.firstChild.textContent === 'Expected design fact');
type(byLabel(expected, 'Facet'), 'design.ack_semantics');
type(byLabel(expected, 'Value'), 'technical_and_business_distinct');
type(byLabel(pol, 'Decision record id'), 'DEC-POL-ACK');
type(byLabel(pol, 'Authority'), 'Fictional architecture board');
type(byLabel(pol, 'Approved on'), '2026-09-30');
select(byLabel(pol, 'Record source'), 'S-ACK');
await sleep(500);

// 4. A declared exception for the first alternative.
addIn('D. Declared exceptions'); await sleep(250);
let exc = rows('D. Declared exceptions')[0];
select(byLabel(exc, 'Policy'), 'POL-ACK');
type(byLabel(exc, 'Reason'), 'Temporary waiver while the partner migrates (fictional).');
type(byLabel(exc, 'Owner'), 'Fictional risk owner');
type(byLabel(exc, 'Effective from'), '2026-10-15');
type(byLabel(exc, 'Effective until'), '2026-12-31');
tick(exc, alternatives[0]);
tick(exc, 'S-ACK'); await sleep(300);
exc = rows('D. Declared exceptions')[0];
await sleep(500);

// 5. Renaming a source and a policy propagates to their references.
type(byLabel(rows('B. Sources')[0], 'Id'), 'S-ACK-STD', true); await sleep(300);
type(byLabel(rows('C. Policies')[0], 'Id'), 'POL-ACK-1', true); await sleep(300);
let pack = json('organization_pack');
out.rename_propagates = pack.policies[0].source_ids.join() === 'S-ACK-STD' && pack.policies[0].approval?.source_id === 'S-ACK-STD'
  && pack.exceptions[0].policy_id === 'POL-ACK-1' && pack.exceptions[0].source_ids.join() === 'S-ACK-STD';
if (!out.rename_propagates) fail('rename did not propagate: ' + JSON.stringify(pack));

// 6. Project context: date, scope fact, one design fact per alternative.
type(byLabel(block('E. Project context'), 'Assessed on'), '2026-11-06');
addIn('Scope facts'); await sleep(250);
type(byLabel(rows('Scope facts')[0], 'Facet'), 'context.region');
type(byLabel(rows('Scope facts')[0], 'Value'), 'AMER');
type(byLabel(rows('Scope facts')[0], 'Author'), 'Fictional business analyst');
const values = { [alternatives[0]]: 'http_200_implies_business_success', [alternatives[1]]: 'technical_and_business_distinct' };
for (const alt of alternatives) {
  addIn('F. Alternative ' + alt); await sleep(250);
  const row = rows('F. Alternative ' + alt)[0];
  type(byLabel(row, 'Facet'), 'design.ack_semantics');
  type(byLabel(row, 'Value'), values[alt] || 'technical_and_business_distinct');
  type(byLabel(row, 'Author'), 'Fictional architect');
}
await sleep(600);
pack = json('organization_pack');
const context = json('organization_context');
out.pack_shape = {
  keys: Object.keys(pack).sort(), source: pack.sources[0], policy: pack.policies[0], exception: pack.exceptions[0]
};
if ('effective_until' in pack.policies[0] || 'supersedes' in pack.policies[0]) fail('empty optional fields must be left out');
if (context.organization_id !== 'form-org' || context.classification !== pack.classification) fail('context identity must follow the pack');

// 7. Live validation: pack valid with its snapshot; context stale until repinned.
out.pack_valid = await waitFor(() => /✓ Valid/.test(validity('organization_pack')));
if (!out.pack_valid) fail('form-built pack should validate');
out.context_stale = await waitFor(() => /ORG_STALE/.test(validity('organization_context')));
if (!out.context_stale) fail('fresh context must ask for a repin');
button(block('E. Project context'), /Recompute fingerprints/).click(); await sleep(2500);
out.context_valid = await waitFor(() => /✓ Valid/.test(validity('organization_context')), 10000);
if (!out.context_valid) fail('form-built context should validate after repin');
out.pinned = json('organization_context').decision_sha256 !== '0'.repeat(64);

// 8. Run the review; the governance report lists the policy.
$('run-review').click();
const saved = await waitFor(() => /Review saved/.test(notice()), 20000);
out.run_notice = notice();
if (!saved) fail('review with a form-built pack');
const reportButton = [...$('report-switcher').querySelectorAll('button')].find(b => b.textContent === 'ORGANIZATION-GOVERNANCE.md') || fail('no governance report');
reportButton.click();
const report = $('report-view').textContent;
out.report_lists_policy = report.includes('POL-ACK-1') && report.includes('Separate technical receipt from business completion');
out.report_lists_exception = report.includes('EXC-1');
if (!out.report_lists_policy || !out.report_lists_exception) fail('ORGANIZATION-GOVERNANCE.md must list the form-built policy and exception');
out.report_excerpt = report.split('\n').filter(l => /POL-ACK-1|EXC-1/.test(l)).slice(0, 6);
delete out.pack_shape;
console.log(JSON.stringify(out, null, 1));
process.exit(0);
