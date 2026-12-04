// v1.22 (T-E01) headless check of the /review guided decision form and live validation,
// against a real local IAF server (synthetic data only).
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
// One evaluation: in a browser the two classic scripts share one global lexical scope.
window.eval(fs.readFileSync(ui + '/review.js', 'utf8') + '\n;\n' + fs.readFileSync(ui + '/review-forms.js', 'utf8'));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const doc = window.document;
const $ = id => doc.getElementById(id);
const notice = () => $('notice').textContent;
const out = {};
const fail = m => { console.error('FAIL:', m, '| notice =', notice(), '| decision validity =', $('valid-decision')?.textContent); console.log(JSON.stringify(out, null, 1)); process.exit(1); };
const block = prefix => [...doc.querySelectorAll('#decision-form fieldset.form-block')].find(f => f.querySelector('legend').textContent.startsWith(prefix));
const rows = prefix => [...block(prefix).querySelectorAll(':scope > .form-row')];
const byLabel = (root, label) => root.querySelector('[aria-label="' + label + '"]');
const type = (el, value, commit = false) => {
  if (!el) fail('missing input for value ' + value);
  el.value = value;
  el.dispatchEvent(new window.Event(commit ? 'change' : 'input', { bubbles: true }));
};
const pick = (el) => { el.value = el.value; el.dispatchEvent(new window.Event('change', { bubbles: true })); };
const select = (el, value) => { el.value = value; el.dispatchEvent(new window.Event('change', { bubbles: true })); };
const tick = (root, value) => {
  const box = [...root.querySelectorAll('input[type=checkbox]')].find(i => i.value === value);
  if (!box) fail('missing checkbox ' + value);
  box.checked = true; box.dispatchEvent(new window.Event('change', { bubbles: true }));
};
const addIn = prefix => [...block(prefix).querySelectorAll(':scope > button')].pop().click();
const decision = () => JSON.parse($('decision').value);
const waitValid = async (name, re, ms = 6000) => {
  const end = Date.now() + ms;
  while (Date.now() < end) { if (re.test($('valid-' + name)?.textContent || '')) return true; await sleep(150); }
  return false;
};

await sleep(900);
// 1. Demo decision is readable in the form, and validated live.
$('load-demo').click(); await sleep(1200);
out.form_blocks = [...doc.querySelectorAll('#decision-form legend')].map(l => l.textContent);
if (!block('4. Alternatives') || rows('4. Alternatives').length !== 2) fail('demo alternatives not rendered');
if (rows('5. Liens de preuve').length !== 6) fail('expected 6 option x criterion cards');
out.demo_valid = await waitValid('decision', /✓ Conforme/);
if (!out.demo_valid) fail('demo decision should validate');
out.assessment_valid = /✓ Conforme/.test($('valid-assessment').textContent);
out.pack_status = $('valid-organization_pack').textContent;
if (!/✓/.test(out.pack_status)) fail('demo organization pack should validate with its snapshots');

// 2. A form edit is written to the JSON (title of the first alternative).
type(byLabel(rows('4. Alternatives')[0], 'Titre de l’alternative'), 'Synchronous API mediation (edited)');
await sleep(500);
out.json_follows_form = decision().options.alternatives[0].title === 'Synchronous API mediation (edited)';
if (!out.json_follows_form) fail('form edit not written to JSON');

// 3. Renaming a criterion keeps assessments and bindings attached.
type(byLabel(rows('3. Critères')[0], 'Id'), 'ack-semantics', true);
await sleep(500);
const renamed = decision();
out.rename_propagates = renamed.options.alternatives.every(a => a.assessments.some(x => x.criterion_id === 'ack-semantics'))
  && renamed.evidence_bindings.some(b => b.criterion_id === 'ack-semantics') && renamed.criterion_links.some(l => l.criterion_id === 'ack-semantics');
if (!out.rename_propagates) fail('criterion rename did not propagate');

// 4. Evidence choices are restricted to facts the criterion's controls require.
const serviceCard = rows('5. Liens de preuve').find(r => /× service/.test(r.textContent));
out.service_claim_choices = [...serviceCard.querySelectorAll('input[type=checkbox]')].map(i => i.value);
if (out.service_claim_choices.join() !== 'api') fail('service evidence must only offer the api claim');

// 5. An empty criterion is reported as invalid, with the field path.
addIn('3. Critères'); await sleep(400);
out.invalid_after_blank_criterion = await waitValid('decision', /✗ Champ manquant ou mal formé — CONTRACT_INVALID/);
if (!out.invalid_after_blank_criterion) fail('blank criterion must be flagged');
out.invalid_message = $('valid-decision').textContent;

// 6. Build a decision from scratch with the form only, then run the review.
[...$('decision-form').querySelectorAll('.actions button')].find(b => /Repartir/.test(b.textContent)).click();
await sleep(400);
out.blank_notice = notice();
if (!/renvoie\(nt\) encore/.test(out.blank_notice)) fail('blank decision must warn about dependent editors');
type(byLabel(block('1. Dossier'), 'Identifiant du dossier'), 'form-built-decision');
type(byLabel(block('2. Besoin'), 'Nom du besoin'), 'Partner orders (form)');
type(byLabel(block('2. Besoin'), 'Objectif'), 'Compare two integration options for partner orders.');
addIn('Exigences'); await sleep(200);
type(byLabel(rows('Exigences')[0], 'Énoncé'), 'Use an agreed ERP endpoint');
type(byLabel(rows('Exigences')[0], 'Critère d’acceptation'), 'The ERP contract has an owner');
addIn('Participants'); await sleep(200); addIn('Participants'); await sleep(200);
type(byLabel(rows('Participants')[0], 'Id'), 'partner', true); await sleep(200);
type(byLabel(rows('Participants')[0], 'Rôle'), 'Order sender');
type(byLabel(rows('Participants')[1], 'Id'), 'erp', true); await sleep(200);
type(byLabel(rows('Participants')[1], 'Rôle'), 'ERP order service');
addIn('Contrats'); await sleep(200);
type(byLabel(rows('Contrats')[0], 'Version'), '1.0');
type(byLabel(rows('Contrats')[0], 'Format'), 'JSON');
type(byLabel(rows('Contrats')[0], 'Empreinte SHA-256'), 'e291017d1b4095249e21a734e0c69ed9714139ab6af317b7427a0ad4132f3a06');
addIn('Étapes'); await sleep(200);
select(byLabel(rows('Étapes')[0], 'Nature'), 'invoke');
select(byLabel(rows('Étapes')[0], 'De'), 'partner');
select(byLabel(rows('Étapes')[0], 'Vers'), 'erp');
tick(rows('Étapes')[0], 'contract-1'); tick(rows('Étapes')[0], 'req-1');
addIn('3. Critères'); await sleep(200);
type(byLabel(rows('3. Critères')[0], 'Id'), 'service', true); await sleep(250);
type(byLabel(rows('3. Critères')[0], 'Description'), 'Agreed ERP service contract');
type(byLabel(rows('3. Critères')[0], 'Responsable'), 'erp-owner');
type(byLabel(rows('3. Critères')[0], 'Question à instruire'), 'Are contract and errors described?');
tick(rows('3. Critères')[0], 'req-1'); await sleep(150);
tick(rows('3. Critères')[0], 'service'); await sleep(300);
for (const [i, title] of [[0, 'Synchronous API'], [1, 'Durable queue']]) {
  addIn('4. Alternatives'); await sleep(250);
  const card = rows('4. Alternatives')[i];
  type(byLabel(card, 'Titre de l’alternative'), title);
  type(byLabel(card, 'Description'), title + ' between partner and ERP.');
  type(byLabel(card, 'Avantages (au moins un)'), 'Simple to operate');
  type(byLabel(card, 'Inconvénients (au moins un)'), 'Needs owner review');
  type(byLabel(card, 'Justification sur service'), 'Contract still to review');
}
await sleep(300);
const binding = rows('5. Liens de preuve')[0];
tick(binding, 'api');
type(byLabel(binding, 'Raisonnement'), 'The API identifier is cited; its contract is not yet reviewed.');
type(byLabel(binding, 'Plan de vérification'), 'Review the contract with the ERP owner.');
type(byLabel(block('6. Question'), 'Question'), 'Which mediation for partner orders?');
type(byLabel(block('6. Question'), 'Conséquences'), 'The chosen option needs an ADR');
type(byLabel(block('6. Question'), 'À revoir si'), 'The ERP contract changes');
await sleep(600);
out.built = decision();
out.before_repin = await waitValid('decision', /DESIGN_BASIS|DECISION_STALE_SOURCE/);
if (!out.before_repin) fail('a fresh decision must ask for a repin');
out.repin_notice_warns = /renvoie\(nt\) encore/.test(out.blank_notice || '');
const repinButton = $('valid-decision').querySelector('button');
if (!repinButton) fail('repin shortcut missing');
repinButton.click(); await sleep(2500);
out.after_repin_valid = await waitValid('decision', /✓ Conforme/, 8000);
if (!out.after_repin_valid) fail('form-built decision should validate after repin');
// The demo's dependency file still names the old alternatives: validation blames that editor.
await sleep(1500);
out.stale_editors_flagged = ['stress', 'dependencies', 'design_details', 'organization_context']
  .filter(n => /✗/.test($('valid-' + n)?.textContent || '')).map(n => n + ': ' + $('valid-' + n).textContent.slice(0, 140));
if (!out.stale_editors_flagged.some(x => x.startsWith('organization_context'))) fail('stale organization context must be reported on its own editor');
for (const name of ['stress', 'dependencies', 'technical_warrants', 'design_details', 'organization_pack', 'organization_context', 'organization_sources']) {
  $(name).value = ''; $(name).dispatchEvent(new window.Event('input', { bubbles: true }));
}
await sleep(1200);
$('run-review').click(); await sleep(6000);
out.run_notice = notice();
if (!/Revue enregistrée/.test(out.run_notice)) fail('review with a form-built decision');
out.result_stats = [...$('result-summary').querySelectorAll('.stat')].map(s => s.textContent);
delete out.built;
console.log(JSON.stringify(out, null, 1));
process.exit(0);
