// Headless end-to-end check of the /review page against a real local IAF server (synthetic data).
import { JSDOM } from 'jsdom';
import fs from 'node:fs';

const base = process.argv[2]; // http://127.0.0.1:PORT
const ui = process.argv[3];   // path to iaf/ui
const html = fs.readFileSync(ui + '/review.html', 'utf8').replace('<script src="/review.js" defer></script>', '');
const dom = new JSDOM(html, { url: base + '/review', runScripts: 'outside-only', pretendToBeVisual: true });
const { window } = dom;
window.fetch = (path, init) => fetch(base + path, init);
window.confirm = () => true;
window.URL.createObjectURL = () => 'blob:x';
window.HTMLAnchorElement.prototype.click = () => {};
window.eval(fs.readFileSync(ui + '/review.js', 'utf8'));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const $ = id => window.document.getElementById(id);
const notice = () => $('notice').textContent;
const fail = (m) => { console.error('FAIL:', m, '| notice =', notice()); process.exit(1); };
const out = {};

await sleep(800);                       // init(): bootstrap + case list
out.init_notice = notice();
$('load-demo').click(); await sleep(800);
out.example_loaded = /Cas EDI fictif/.test(notice());
out.new_editors_present = ['rulebook', 'context', 'semantic_bridge'].every(id => !!$(id));
out.matrix_rows_from_example = $('decision-matrix').querySelectorAll('tr').length - 1;
out.matrix_cells_have_selects = $('decision-matrix').querySelectorAll('select:not([multiple])').length;

// 1. Edit a cell through the matrix and check the decision JSON follows.
const firstSelect = $('decision-matrix').querySelector('select:not([multiple])');
firstSelect.value = 'unfavorable'; firstSelect.dispatchEvent(new window.Event('change'));
let decision = JSON.parse($('decision').value);
out.cell_edit_written = decision.options.alternatives[0].assessments[0].assessment === 'unfavorable';

// 2. Dry-run validation with repin (the example pins are exact; after the edit the decision changed, so pins must move).
$('repin-inputs').checked = true;
$('validate-review').click(); await sleep(1500);
out.validate_notice = notice();
if (!/Dossier valide/.test(notice())) fail('dry-run validation');

// 3. Without repin the same edited dossier must be refused as stale.
$('repin-inputs').checked = false;
$('validate-review').click(); await sleep(1500);
out.validate_without_repin = notice();
if (!/STALE|stale|pinned/i.test(notice())) fail('expected stale pin error without repin');

// 4. Add a criterion and an alternative via the forms.
$('repin-inputs').checked = true;
$('criterion-id').value = 'auditor-criterion'; $('criterion-description').value = 'Critère ajouté par le formulaire';
$('criterion-owner').value = 'architecte'; $('criterion-question').value = 'Question de test';
$('add-criterion').click(); await sleep(50);
out.add_criterion_notice = notice();
$('alternative-id').value = 'auditor-option'; $('alternative-title').value = 'Option ajoutée'; $('alternative-description').value = 'Description';
$('alternative-benefit').value = 'B'; $('alternative-drawback').value = 'D';
$('add-alternative').click(); await sleep(50);
decision = JSON.parse($('decision').value);
out.criteria_count = decision.options.criteria.length;
out.alternatives_count = decision.options.alternatives.length;
out.every_alt_assesses_every_criterion = decision.options.alternatives.every(a => a.assessments.length === decision.options.criteria.length);
out.matrix_rows_after = $('decision-matrix').querySelectorAll('tr').length - 1;

// 5. Run the real review with repin: must be persisted with STUDIO_REPINNED.
$('run-review').click(); await sleep(4000);
out.run_notice = notice();
if (!/Revue enregistrée/.test(notice())) fail('run review');
out.result_stats = [...$('result-summary').querySelectorAll('.stat')].map(s => s.textContent);

// 6. Draft decision from the assessment alone.
$('load-demo').click(); await sleep(800);
$('make-decision').click(); await sleep(50);
decision = JSON.parse($('decision').value);
out.draft_criteria_from_controls = decision.options.criteria.length;
out.draft_links_match = decision.criterion_links.length === decision.options.criteria.length;
out.draft_notice = notice();
$('validate-review').click(); await sleep(1500);
out.draft_validate_notice = notice();
console.log(JSON.stringify(out, null, 1));
