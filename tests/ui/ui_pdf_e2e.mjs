// w8-llmpdf (v1.30): /review with a PDF source. Pages instead of slides in the index, pages without text reported
// as not read, a fact added from the form cites {page}, a review of the PDF is run and saved, visual reading lists the
// picture of the scanned page, and the server-side call box stays hidden (calls are off by default).
// Run against a real local IAF server (--demo).
// Usage: node tests/ui/ui_pdf_e2e.mjs <base-url> <worktree>/iaf/ui   (JSDOM_PATH may point to jsdom's entry file)
import fs from 'node:fs';
import path from 'node:path';

const { JSDOM } = await import(process.env.JSDOM_PATH || 'jsdom');

const base = process.argv[2], ui = process.argv[3];
const pdf = path.resolve(ui, '../fixtures/pdf/synthetic-design.pdf');   // accepted by the synthetic-only preview
const assessment = JSON.parse(fs.readFileSync(path.resolve(ui, '../fixtures/pdf/synthetic-assessment.json'), 'utf8'));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const out = {};
const fail = m => { console.error('FAIL:', m); console.log(JSON.stringify(out, null, 1)); process.exit(1); };

async function open(lang) {
  const html = fs.readFileSync(ui + '/review.html', 'utf8').replace(/<script src="\/[a-z0-9-]+\.js"[^>]*><\/script>/g, '');
  const dom = new JSDOM(html, { url: base + '/review?lang=' + lang, runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  const calls = [];
  const captured = {};
  w.fetch = async (p, init) => {
    calls.push(p);
    const response = await fetch(base + p, init);
    if (response.ok && p.startsWith('/api/')) captured[p] = await response.clone().json().catch(() => null);
    return response;
  };
  w.URL.createObjectURL = () => 'blob:iaf-test';
  w.URL.revokeObjectURL = () => {};
  w.confirm = () => true;
  w.eval(['i18n.js', 'review.js', 'review-forms.js'].map(s => fs.readFileSync(ui + '/' + s, 'utf8')).join('\n;\n'));
  await sleep(1000);
  return { w, calls, captured, $: id => w.document.getElementById(id) };
}

async function waitFor(check, ms = 15000) {
  const end = Date.now() + ms;
  while (Date.now() < end) { if (check()) return true; await sleep(150); }
  return false;
}

async function loadPdf(s) {
  const file = new s.w.File([fs.readFileSync(pdf)], 'synthetic-design.pdf', { type: 'application/pdf' });
  Object.defineProperty(s.$('source-file'), 'files', { value: [file], configurable: true });
  s.$('source-file').dispatchEvent(new s.w.Event('change', { bubbles: true }));
  if (!await waitFor(() => /synthetic-design\.pdf/.test(s.$('source-summary').textContent))) fail('upload not taken: ' + s.$('notice').textContent);
}

// ---------------------------------------------------------------- English
let s = await open('en');
if (!s.$('source-file').getAttribute('accept').split(',').includes('.pdf')) fail('file input must accept PDF');
if (!s.$('assist-call-box').hidden) fail('server call box must stay hidden when calls are disabled');
if (!s.calls.includes('/api/review/assist/call-options') || s.captured['/api/review/assist/call-options']?.enabled !== false) fail('call options read, disabled');
await loadPdf(s);
s.$('index-source').click();
if (!await waitFor(() => s.w.document.querySelectorAll('#source-index details').length === 5)) fail('five pages expected: ' + s.$('notice').textContent);
out.index_head = s.w.document.querySelector('#source-index .hint').textContent;
out.summaries = [...s.w.document.querySelectorAll('#source-index summary')].map(x => x.textContent);
out.notice = s.$('notice').textContent;
if (!/^5 pages · page text only/.test(out.index_head)) fail('pages header');
if (!out.summaries[0].startsWith('Page 1')) fail('page labels');
if (!/no text/.test(out.summaries[1]) || !/likely scanned page/.test(out.summaries[1]) || !/1 picture\(s\)/.test(out.summaries[1])) fail('page 2 gaps');
if (!/vector drawing/.test(out.summaries[2])) fail('page 3 drawing gap');
if (!/3 glyph\(s\) that could not be decoded/.test(out.summaries[4])) fail('page 5 undecoded glyphs');
const gaps = s.$('intake-gaps');
if (!gaps || !/The PDF intake reads the text the pages carry/.test(gaps.textContent) || !/Pages concerned: 2, 3, 5/.test(gaps.textContent)) fail('gap box');
if (!/5 pages indexed\. No business fact was inferred\. Pages without extractable text \(not read\): 2\./.test(out.notice)) fail('index notice');
const page4 = s.w.document.querySelectorAll('#source-index details')[3].querySelector('p').textContent;
if (!/reçues à zürich/.test(page4) || !/→ erp: 3 €/.test(page4)) fail('non-ASCII page text');

// A fact declared from the form cites the page.
s.$('make-draft').click();
await sleep(500);
s.$('fact-slide').value = '3';
s.$('fact-subject').value = 'warehouse-files';
s.$('fact-attribute').value = 'transport';
s.$('fact-value').value = 'SFTP';
s.$('fact-flow').value = 'warehouse-files';
s.$('fact-boundary').value = 'erp-outbound';
s.$('fact-quote').value = 'IF-02 ERP Warehouse SFTP';
s.$('add-fact').click();
await sleep(200);
const draft = JSON.parse(s.$('assessment').value);
out.form_evidence = draft.claims[0].evidence;
if (JSON.stringify(out.form_evidence) !== JSON.stringify([{ page: 3, kind: 'text', quote: 'IF-02 ERP Warehouse SFTP' }])) fail('form fact must cite the page');

// Visual reading: the picture of the scanned page, located on page 2.
s.$('assessment').value = JSON.stringify(assessment, null, 2);
s.$('assist-visuals').value = 'embedded';
s.$('assist-extract').click();
if (!await waitFor(() => !s.$('assist-visuals-box').hidden)) fail('visual box: ' + s.$('notice').textContent);
out.visual_files = [...s.w.document.querySelectorAll('#assist-visuals-files li')].map(li => li.textContent);
if (out.visual_files.length !== 1 || !out.visual_files[0].startsWith('img-001.png · page 2 · ')) fail('picture on page 2');
const prepared = s.captured['/api/review/assist/prepare'];
if (prepared.request.document.type !== 'pdf' || JSON.stringify(prepared.request.document.pages_without_text) !== '[2]') fail('request document');

// A review of the PDF is run and saved; its report covers pages.
s.$('run-review').click();
if (!await waitFor(() => /Review saved locally/.test(s.$('notice').textContent))) fail('review not saved: ' + s.$('notice').textContent);
out.report = s.$('report-view').textContent.slice(0, 400);
const caseRow = s.captured['/api/review/cases'];
if (!/Source PDF SHA-256/.test(s.$('report-view').textContent)) fail('report must name the PDF source');
if (!/\| 2 \| no \| yes \| picture \|/.test(s.$('report-view').textContent)) fail('report lists the scanned page');
if (/llm_call_ids/.test(JSON.stringify(caseRow))) fail('no call ids without a call');
if (s.calls.some(p => p === '/api/review/assist/call')) fail('no server call by default');

// ---------------------------------------------------------------- French
s = await open('fr');
out.fr = { label: s.$('source-file').parentElement.firstChild.textContent, hint: s.$('pdf-intake-hint').textContent };
if (!out.fr.label.startsWith('Choisir un General Design (PPTX, PDF')) fail('French label');
if (!/aucune OCR/.test(out.fr.hint)) fail('French hint');
await loadPdf(s);
s.$('index-source').click();
if (!await waitFor(() => s.w.document.querySelectorAll('#source-index details').length === 5)) fail('French index');
const frSummaries = [...s.w.document.querySelectorAll('#source-index summary')].map(x => x.textContent);
if (!frSummaries[1].startsWith('Page 2') || !/page probablement numérisée/.test(frSummaries[1])) fail('French page badge');
if (!/pages indexées/.test(s.$('notice').textContent) || !/Pages sans texte extractible \(non lues\) : 2/.test(s.$('notice').textContent)) fail('French notice');

console.log(JSON.stringify(out, null, 1));
console.log('OK ui_pdf_e2e');
process.exit(0);
