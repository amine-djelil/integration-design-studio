// ADR-038: /review step 01, interface inventory panel. The French deck checks the proposal, the findings and the French
// texts; the counter-case checks two spellings of the reference system, a changed confirmation and a refused one.
// Usage: node tests/ui/ui_interfaces_e2e.mjs <base-url> <worktree>/iaf/ui   (JSDOM_PATH may point to jsdom's entry file)
import fs from 'node:fs';
import path from 'node:path';

const { JSDOM } = await import(process.env.JSDOM_PATH || 'jsdom');

const base = process.argv[2], ui = process.argv[3];
const decks = path.resolve(ui, '../../tests/fixtures/interface_tables');
const sleep = ms => new Promise(r => setTimeout(r, ms));
const fail = m => { console.error('FAIL:', m); process.exit(1); };
const same = (got, want, what) => { if (JSON.stringify(got) !== JSON.stringify(want)) fail(what + ': ' + JSON.stringify(got)); };
if (/innerHTML/.test(fs.readFileSync(ui + '/interfaces.js', 'utf8'))) fail('interfaces.js must not use innerHTML');

async function waitFor(check, what) {
  const end = Date.now() + 15000;
  while (Date.now() < end) { if (check()) return; await sleep(50); }
  fail('timeout: ' + what);
}

async function open(lang) {
  const html = fs.readFileSync(ui + '/review.html', 'utf8').replace(/<script src="\/[a-z0-9-]+\.js"[^>]*><\/script>/g, '');
  const dom = new JSDOM(html, { url: base + '/review?lang=' + lang, runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window, saved = [];
  let ready = false;
  w.fetch = async (p, init) => { const r = await fetch(base + p, init); if (p === '/api/bootstrap') ready = true; return r; };
  w.Blob = class { constructor(parts) { saved.push(parts.join('')); } };
  w.URL.createObjectURL = () => 'blob:iaf-test';
  w.URL.revokeObjectURL = () => {};
  w.HTMLAnchorElement.prototype.click = () => {};
  w.eval(['i18n.js', 'source-links.js', 'interfaces.js', 'review.js', 'review-forms.js'].map(s => fs.readFileSync(ui + '/' + s, 'utf8')).join('\n;\n'));
  await waitFor(() => ready, 'bootstrap');
  await sleep(300);
  const $ = id => w.document.getElementById(id);
  return { w, $, saved,
    load(name) {
      const file = new w.File([fs.readFileSync(path.join(decks, name))], name);
      Object.defineProperty($('source-file'), 'files', { value: [file], configurable: true });
      $('source-file').dispatchEvent(new w.Event('change'));
    },
    rows: id => [...$(id).querySelectorAll('tbody tr')].map(r => [...r.children].map(c => c.textContent)),
    set(node, value) { if (node.type === 'checkbox') node.checked = value; else node.value = value; node.dispatchEvent(new w.Event('change')); },
    system: text => [...$('interfaces-systems').querySelectorAll('input')].find(i => i.value === text),
  };
}

// ---------------------------------------------------------------- French
let s = await open('fr');
if (!s.$('interfaces-panel').hidden) fail('panel hidden without a PowerPoint');
s.load('req-0002-fr.pptx');
await waitFor(() => !s.$('interfaces-panel').hidden, 'panel shown');
if (!/^Inventaire des interfaces/.test(s.$('interfaces-panel').textContent.trim())) fail('French title');
s.$('interfaces-read').click();
await waitFor(() => s.$('interfaces-check'), 'form');
same([...s.$('interfaces-form').querySelectorAll('legend')].slice(0, 5).map(l => l.textContent),
  ['Slide 2, tableau 1', 'Slide 3, tableau 1', 'Slide 4, tableau 1 (slide masquée)', 'Slide 5, tableau 1', 'Slide 6, tableau 1'], 'tables');
same([...s.$('interfaces-form').querySelectorAll('.header-row')].slice(0, 2).map(r => r.rowIndex), [2, 3], 'header rows');
same([...s.$('interfaces-systems').querySelectorAll('input')].map(i => [i.value, i.checked]),
  [['Outil d’enquête', false], ['PGI', false], ['Site web', false]], 'no reference system chosen for the user');
s.set(s.system('PGI'), true);
s.$('interfaces-check').click();
await waitFor(() => s.$('interfaces-findings'), 'findings');
same(s.rows('interfaces-findings').map(r => [r[0], r[1], r[4]]), [
  ['Identifiant répété', 'F-02', 'slide 2, tableau 1, ligne 5 ; slide 3, tableau 1, ligne 5'],
  ['Sens incohérent', 'F-03', 'slide 2, tableau 1, ligne 6 ; slide 2, tableau 1, ligne 4'],
  ['Champ vide', 'F-04', 'slide 2, tableau 1, ligne 7'],
  ['Ligne barrée en partie : à confirmer', 'F-07', 'slide 3, tableau 1, ligne 4'],
  ['Nombre annoncé différent', '', 'slide 1']], 'French findings');
same(s.$('interfaces-counts').textContent, '7 actives, 0 barrées, 0 sans identifiant. Annoncées : 8.', 'counts');
s.$('interfaces-download').click();
if (JSON.parse(s.saved[0]).schema !== 'interface-inventory/0.1') fail('download');

// ADR-039: the pre-analysis is written from what was confirmed above, and nothing is chosen for the user.
same([...s.$('preanalysis-need').querySelectorAll('input')].some(i => i.checked), false, 'no quotation chosen for the user');
same(s.$('preanalysis-request').value, 'REQ-0002', 'request ID proposed');
s.set([...s.$('preanalysis-need').querySelectorAll('input')][1], true);
s.set(s.$('preanalysis-open'), 'Qui rejoue un message en erreur ?\n\n');
const pack = fs.readFileSync(path.resolve(ui, '../../examples/interface_rules/synthetic-rules.json'), 'utf8');
Object.defineProperty(s.$('preanalysis-rules'), 'files', { value: [new s.w.File([pack], 'rules.json')], configurable: true });
s.$('preanalysis-write').click();
await waitFor(() => s.$('preanalysis-text'), 'pre-analysis');
const text = s.$('preanalysis-text').textContent;
for (const part of ['## REQ-0002 – req-0002-fr.pptx', '- « Revue de conception. 8 interfaces entre le PGI et ses canaux. » (slide 1)',
  '- Qui rejoue un message en erreur ?', 'R-04 – No SFTP between the ERP and the web shop.', '- Verdict proposé : _à compléter par l\'architecte_', '| F-04 | Site web -> PGI |']) {
  if (!text.includes(part)) fail('pre-analysis without ' + part + '\n' + text);
}
for (const button of s.$('preanalysis-result').querySelectorAll('button')) button.click();
same([s.saved[1] === text, s.saved[2].startsWith('<!doctype html>')], [true, true], 'downloads');
const confirmation = JSON.parse(s.saved[3]);
same([confirmation.status, confirmation.inventory.reference_system], ['CONFIRMED', ['PGI']], 'confirmation downloaded');

// The confirmation serves the same headers again, without the reference system; other headers refuse it.
for (const [deck, lang, notice] of [['req-0002-fr.pptx', 'fr', /^Lecture reprise de req-0002-fr/], ['req-0001-en.pptx', 'en', /^The headers differ/]]) {
  const again = await open(lang);
  again.load(deck);
  await waitFor(() => !again.$('interfaces-panel').hidden, 'panel shown');
  Object.defineProperty(again.$('interfaces-previous'), 'files', { value: [new again.w.File([s.saved[3]], 'previous.json')], configurable: true });
  again.$('interfaces-read').click();
  await waitFor(() => again.$('interfaces-check'), 'form');
  if (!notice.test(again.$('notice').textContent)) fail('reuse notice: ' + again.$('notice').textContent);
  same([...again.$('interfaces-systems').querySelectorAll('input')].some(i => i.checked), false, 'reference system never reused');
}

// ---------------------------------------------------------------- English, counter-case
s = await open('en');
s.load('req-0003-en.pptx');
await waitFor(() => !s.$('interfaces-panel').hidden, 'panel shown');
s.$('interfaces-read').click();
await waitFor(() => s.$('interfaces-check'), 'form');
s.set(s.system('ERP'), true);
s.set(s.system('ERP (S4)'), true);
s.$('interfaces-check').click();
await waitFor(() => s.$('interfaces-findings'), 'findings');
same(s.rows('interfaces-findings').map(r => r.slice(0, 4)), [
  ['Value to specify', 'INT-02', 'Volume figure', '“TBD”, “TBD”'],
  ['Different values', 'INT-03', 'Volume figure', '“40”, “40 / day”'],
  ['Inconsistent direction', 'INT-11', 'Stated direction', '“Outbound”'],
  ['Announced number differs', '', '', '']], 'English findings');
same(s.rows('interfaces-open').map(r => r.slice(1, 3)),
  ['Exchange pattern', 'Transport or protocol', 'Volume figure'].map(f => [f, 'no such column in the table']), 'not checked');

// A changed confirmation clears the old findings; the systems follow the tables in use; the choice is kept.
const uses = [...s.$('interfaces-form').querySelectorAll('select')].filter(x => x.getAttribute('aria-label') === 'How to use this table');
s.set(uses[3], 'continues');
if (s.$('interfaces-findings')) fail('stale findings cleared');
await waitFor(() => s.system('Warehouse handbook'), 'systems refreshed');
if (!s.system('ERP').checked || !s.system('ERP (S4)').checked) fail('reference system kept');
s.set(uses[3], 'ignore');
await waitFor(() => !s.system('Warehouse handbook'), 'systems refreshed again');

// A confirmation that does not fit is refused with a message, and nothing is displayed.
const roles = [...s.$('interfaces-form').querySelectorAll('select')].filter(x => x.getAttribute('aria-label') === 'Role of column 1');
s.set(roles[0], 'source');
await waitFor(() => s.$('notice').className.includes('error'), 'refusal shown');
s.set(roles[0], 'other');
await waitFor(() => !s.$('notice').className.includes('error'), 'refusal cleared');

// A row number taken as the identifier leaves the detail table without a match: said before the confirmation.
s = await open('fr');
s.load('gd-like-deck.pptx');
await waitFor(() => !s.$('interfaces-panel').hidden, 'panel shown');
s.$('interfaces-read').click();
await waitFor(() => s.$('interfaces-check'), 'form');
same(s.$('interfaces-unlinked').textContent, '', 'no warning on the proposal');
const role = n => [...s.$('interfaces-form').querySelectorAll('select')].filter(x => x.getAttribute('aria-label') === 'Rôle de la colonne ' + n)[1];
s.set(role(2), 'other');
s.set(role(1), 'identifier');
await waitFor(() => /^La slide 5, tableau 1 et la slide 4, tableau 1 nomment les mêmes systèmes/.test(s.$('interfaces-unlinked').textContent), 'warning');

// Another document clears the panel.
s.load('req-0001-en.pptx');
await waitFor(() => !s.$('interfaces-form').childElementCount, 'panel cleared');
console.log('OK ui_interfaces_e2e');
process.exit(0);
