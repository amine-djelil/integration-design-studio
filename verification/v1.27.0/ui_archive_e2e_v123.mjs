// T-E06: archive and restore from both screens (synthetic data). v1.23 variant: each page loads
// its companion script, as the served HTML does (app.js + home.js, review.js + review-forms.js).
import { JSDOM } from 'jsdom';
import fs from 'node:fs';
const base = process.argv[2], ui = process.argv[3];
const sleep = ms => new Promise(r => setTimeout(r, ms));
const out = {};
async function page(htmlFile, jsFile, path) {
  const html = fs.readFileSync(ui + '/' + htmlFile, 'utf8').replace(/<script src="\/[a-z-]+\.js"[^>]*><\/script>/g, '');
  const dom = new JSDOM(html, { url: base + path, runScripts: 'outside-only', pretendToBeVisual: true });
  dom.window.fetch = (p, init) => fetch(base + p, init);
  dom.window.confirm = () => true;
  dom.window.URL.createObjectURL = () => 'blob:x';
  const companion = { 'app.js': 'home.js', 'review.js': 'review-forms.js' }[jsFile];
  dom.window.eval(fs.readFileSync(ui + '/i18n.js', 'utf8') + '\n;\n' + fs.readFileSync(ui + '/' + jsFile, 'utf8') + '\n;\n' + fs.readFileSync(ui + '/' + companion, 'utf8'));
  await sleep(1500);
  return dom.window;
}
const fail = (w, m) => { console.error('FAIL:', m, '|', w.document.getElementById('notice')?.textContent); process.exit(1); };
// Studio "/"
let w = await page('index.html', 'app.js', '/');
w.document.getElementById('example').click(); await sleep(800);
w.document.getElementById('save').click(); await sleep(4000);
const $ = id => w.document.getElementById(id);
if ($('archive').hidden) fail(w, 'archive button hidden on a saved project');
out.studio_before = $('projects').querySelectorAll('button').length;
$('archive').click(); await sleep(2500);
out.studio_after = $('projects').querySelectorAll('button').length;
out.studio_archived_rows = $('archived').querySelectorAll('.archived-row').length;
if (out.studio_after !== out.studio_before - 1 || out.studio_archived_rows !== 1) fail(w, 'studio archive');
$('archived').querySelector('button').click(); await sleep(3000);
out.studio_restored = $('projects').querySelectorAll('button').length === out.studio_before && /restored/.test($('notice').textContent);
if (!out.studio_restored) fail(w, 'studio restore');
// Atelier /review
w = await page('review.html', 'review.js', '/review');
const r = id => w.document.getElementById(id);
r('load-demo').click(); await sleep(1000);
r('run-review').click(); await sleep(5000);
const archiveButtons = () => r('saved-cases').querySelectorAll('[data-archive]');
out.review_cases_before = archiveButtons().length;
if (out.review_cases_before !== 1) fail(w, 'saved case not listed');
archiveButtons()[0].click(); await sleep(2500);
out.review_cases_after = archiveButtons().length;
out.review_archived_rows = r('archived-cases').querySelectorAll('[data-restore]').length;
if (out.review_cases_after !== 0 || out.review_archived_rows !== 1) fail(w, 'review archive');
r('archived-cases').querySelector('[data-restore]').click(); await sleep(2500);
out.review_restored = archiveButtons().length === 1;
if (!out.review_restored) fail(w, 'review restore');
console.log(JSON.stringify(out, null, 1));
