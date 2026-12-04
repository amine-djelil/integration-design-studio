// w9-formats (v1.31): both entry points accept every usual specification format, and "Import from a link".
// Review (/review): an XLSX catalogue is indexed by sheet (hidden sheet and hidden row reported, rows listed), a fact
// cites a sheet cell, a review is run and saved; then a Markdown document is imported from a link with an explicit
// consent and reviewed (the case carries the download). Design (/): an ODT, an HTML page and a link-imported XLSX
// are extracted for the need (units, what was not read), nothing is mapped into the need. French labels are checked.
// w10-mail (v1.32): an .eml is imported from a link and indexed in Review (header fields as data, never Bcc; parts 1
// and 2; each attachment with its own units); a fact cites attachment 2, page 3 and the review is saved; the French
// page shows an .msg; the Design entry extracts an .msg with its attachment units.
// Run against tests/ui/formats_server.py (downloads enabled, injected transport, no network).
// Usage: node tests/ui/ui_formats_e2e.mjs <base-url> <worktree>/iaf/ui <transport.jsonl>
import fs from 'node:fs';
import path from 'node:path';

const { JSDOM } = await import(process.env.JSDOM_PATH || 'jsdom');

const base = process.argv[2], ui = process.argv[3], transportLog = process.argv[4];
const fx = name => path.resolve(ui, '../fixtures/documents/' + name);
const sleep = ms => new Promise(r => setTimeout(r, ms));
const out = {};
const fail = m => { console.error('FAIL:', m); console.log(JSON.stringify(out, null, 1)); process.exit(1); };
const waitFor = async (check, ms = 15000) => { const end = Date.now() + ms; while (Date.now() < end) { if (check()) return true; await sleep(150); } return false; };

function boot(page, scripts, url) {
  const html = fs.readFileSync(ui + '/' + page, 'utf8').replace(/<script src="\/[a-z0-9-]+\.js"[^>]*><\/script>/g, '');
  const dom = new JSDOM(html, { url, runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  const calls = [], captured = {}, sent = {};
  w.fetch = async (p, init) => {
    calls.push(p);
    if (init && init.body) sent[p] = JSON.parse(init.body);
    const response = await fetch(base + p, init);
    if (p.startsWith('/api/')) captured[(init && init.method === 'POST' ? 'POST ' : '') + p] = await response.clone().json().catch(() => null);
    return response;
  };
  w.URL.createObjectURL = () => 'blob:iaf-test';
  w.URL.revokeObjectURL = () => {};
  w.confirm = () => true;
  w.HTMLAnchorElement.prototype.click = () => {};
  w.eval(['i18n.js', ...scripts].map(s => fs.readFileSync(ui + '/' + s, 'utf8')).join('\n;\n')
    + '\n;\nwindow.__probe = typeof read === "function" ? { read: () => read() } : {};');
  return { w, doc: w.document, calls, captured, sent, $: id => w.document.getElementById(id) };
}

function choose(s, input, file, name, type) {
  const blob = new s.w.File([fs.readFileSync(fx(file))], name, { type });
  Object.defineProperty(s.$(input), 'files', { value: [blob], configurable: true });
  s.$(input).dispatchEvent(new s.w.Event('change', { bubbles: true }));
}

async function linkImport(s, prefix, url) {
  if (!await waitFor(() => s.$(prefix + '-box'))) fail(prefix + ': link box not shown');
  s.$(prefix + '-url').value = url;
  if (s.$(prefix + '-classification')) s.$(prefix + '-classification').value = 'synthetic';
  s.$(prefix + '-plan').click();
  if (!await waitFor(() => s.$(prefix + '-fetch'))) fail(prefix + ': plan: ' + s.$('notice').textContent);
  const consent = s.$(prefix + '-consent').textContent;
  s.$(prefix + '-fetch').click();
  if (!await waitFor(() => /Consent is required|consentement est requis/.test(s.$('notice').textContent))) fail(prefix + ': fetch without consent must be refused');
  s.$(prefix + '-agree').checked = true;
  s.$(prefix + '-fetch').click();
  if (!await waitFor(() => /Downloaded: |Téléchargé : /.test(s.$(prefix + '-consent').textContent))) fail(prefix + ': download: ' + s.$('notice').textContent);
  return consent;
}

const ACCEPT = ['.docx', '.pdf', '.pptx', '.md', '.txt', '.html', '.odt', '.odp', '.ods', '.xlsx', '.eml', '.msg'];
const REVIEW = ['source-links.js', 'review.js', 'review-forms.js'];
const DESIGN = ['source-links.js', 'app.js', 'home.js', 'studio-patterns.js'];

// ================================================================ Review entry (English)
let s = boot('review.html', REVIEW, base + '/review?lang=en');
await sleep(1000);
const accept = s.$('source-file').getAttribute('accept').split(',');
for (const ext of ACCEPT) if (!accept.includes(ext)) fail('review input must accept ' + ext);
choose(s, 'source-file', 'spec.xlsx', 'catalogue.xlsx', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
if (!await waitFor(() => /catalogue\.xlsx/.test(s.$('source-summary').textContent))) fail('xlsx not taken');
s.$('index-source').click();
if (!await waitFor(() => s.doc.querySelectorAll('#source-index details').length === 3)) fail('three sheets expected: ' + s.$('notice').textContent);
out.review_head = s.doc.querySelector('#source-index .hint').textContent;
out.review_summaries = [...s.doc.querySelectorAll('#source-index summary')].map(x => x.textContent);
if (!/^3 × Sheet · XLSX/.test(out.review_head)) fail('sheet header: ' + out.review_head);
if (!out.review_summaries[0].startsWith('Sheet 1 — Interfaces')) fail('sheet label');
if (!/hidden sheet, not read/.test(out.review_summaries[1])) fail('hidden sheet badge');
if (!/1 hidden row\(s\)/.test(out.review_summaries[0]) || !/formula\(s\) without a stored value/.test(out.review_summaries[0])) fail('sheet 1 gaps');
const rows = [...s.doc.querySelectorAll('#source-index details')[0].querySelectorAll('.sheet-rows li')].map(li => li.textContent);
if (!rows.includes('Row 2: IF-01 | web shop | ERP | HTTPS')) fail('rows listed: ' + rows.join(' / '));
if (!/Units concerned: Sheet 1, Sheet 2/.test(s.$('intake-gaps').textContent)) fail('gap box units');
if (!/3 × Sheet indexed/.test(s.$('notice').textContent)) fail('index notice');
s.$('make-draft').click();
await sleep(400);
if (s.$('fact-row-field').hidden) fail('row/cell field shown for sheets');
s.$('fact-slide').value = '1';
s.$('fact-row').value = 'd2';
s.$('fact-subject').value = 'orders';
s.$('fact-attribute').value = 'transport';
s.$('fact-value').value = 'HTTPS';
s.$('fact-flow').value = 'orders';
s.$('fact-boundary').value = 'erp-inbound';
s.$('fact-quote').value = 'HTTPS';
s.$('add-fact').click();
await sleep(200);
out.cell_evidence = JSON.parse(s.$('assessment').value).claims[0].evidence;
if (JSON.stringify(out.cell_evidence) !== JSON.stringify([{ sheet: 1, kind: 'text', quote: 'HTTPS', cell: 'D2' }])) fail('cell evidence');
s.$('assessment').value = fs.readFileSync(fx('assessment-xlsx.json'), 'utf8');
s.$('run-review').click();
if (!await waitFor(() => /Review saved locally/.test(s.$('notice').textContent))) fail('xlsx review not saved: ' + s.$('notice').textContent);
const xlsxReport = s.$('report-view').textContent;
if (!/Source XLSX SHA-256/.test(xlsxReport) || !/\| sheet 2 \| yes \| no \| hidden_sheet \|/.test(xlsxReport)) fail('xlsx report');
if (s.sent['/api/review/cases'].source_download) fail('a local file carries no download');

// Import from a link: consent, download, index, review recorded with the download.
s.$('clear-review').click();
await sleep(300);
out.review_consent = await linkImport(s, 'source-link', 'https://docs.example.invalid/specs/spec.md');
if (!/docs\.example\.invalid/.test(out.review_consent) || !/no credential sent/.test(out.review_consent) || !/classification: synthetic/.test(out.review_consent)) fail('consent shows host: ' + out.review_consent);
if (!await waitFor(() => s.doc.querySelectorAll('#source-index details').length === 4)) fail('linked markdown indexed: ' + s.$('notice').textContent);
if (!/^Section 1 — Order integration/.test(s.doc.querySelector('#source-index summary').textContent)) fail('section label');
s.$('assessment').value = fs.readFileSync(fx('assessment-md.json'), 'utf8');
s.$('run-review').click();
if (!await waitFor(() => /Review saved locally/.test(s.$('notice').textContent))) fail('md review not saved: ' + s.$('notice').textContent);
const created = s.captured['POST /api/review/cases'];
out.review_download = created.source_download;
if (!/^dl-[0-9a-f]{24}$/.test(s.sent['/api/review/cases'].source_download)) fail('case request carries the download id');
if (!created.source_download || created.source_download.host !== 'docs.example.invalid') fail('case metadata records the download');

// w10-mail: an email imported from a link: headers as data, parts, attachments with their own units; a fact cites an attachment page.
s.$('clear-review').click();
await sleep(300);
await linkImport(s, 'source-link', 'https://docs.example.invalid/specs/spec.eml');
if (!await waitFor(() => s.$('email-attachments'))) fail('linked eml indexed: ' + s.$('notice').textContent);
out.eml_head = s.doc.querySelector('#source-index .hint').textContent;
if (!/^2 × Part · EML/.test(out.eml_head)) fail('eml header: ' + out.eml_head);
const emlSummaries = [...s.doc.querySelectorAll('#source-index > details > summary')].map(x => x.textContent);
out.eml_summaries = emlSummaries;
if (!emlSummaries[0].startsWith('Part 1 — Headers') || !emlSummaries[1].startsWith('Part 2 — Body')) fail('part labels: ' + emlSummaries.join(' / '));
if (!/not read: 1 alt text\(s\), 2 picture\(s\)/.test(emlSummaries[1])) fail('body gaps: ' + emlSummaries[1]);
const headers = s.$('email-headers').textContent;
out.eml_headers = headers;
if (!/FromRenée Martin <renee\.martin@shop\.example\.invalid>/.test(headers) || !/SubjectOrder integration — design summary/.test(headers)) fail('header fields shown as data: ' + headers);
if (/archive@example\.invalid/.test(s.$('source-index').textContent)) fail('Bcc must never be shown');
const attachmentsText = s.$('email-attachments').textContent;
out.eml_attachments = [...s.doc.querySelectorAll('#email-attachments li.email-attachment > p:first-child')].map(x => x.textContent);
if (out.eml_attachments.length !== 2 || !/^Attachment 2 — design\.pdf \(application\/pdf/.test(out.eml_attachments[1])) fail('attachments listed: ' + out.eml_attachments.join(' / '));
if (!/read: PDF · 3 × Page/.test(attachmentsText) || !/Page 3/.test(attachmentsText) || !/errors are retried three times/.test(attachmentsText)) fail('attachment units: ' + attachmentsText.slice(0, 400));
if (s.$('fact-attachment-field').hidden) fail('attachment field shown for an email');
s.$('make-draft').click();
await sleep(400);
s.$('fact-slide').value = '3';
s.$('fact-attachment').value = '2';
s.$('fact-subject').value = 'orders';
s.$('fact-attribute').value = 'retries';
s.$('fact-value').value = 'three';
s.$('fact-flow').value = 'orders';
s.$('fact-boundary').value = 'erp-inbound';
s.$('fact-quote').value = 'retried three times';
s.$('add-fact').click();
await sleep(200);
out.attachment_evidence = JSON.parse(s.$('assessment').value).claims[0].evidence;
if (JSON.stringify(out.attachment_evidence) !== JSON.stringify([{ attachment: 2, page: 3, kind: 'text', quote: 'retried three times' }])) fail('attachment evidence: ' + JSON.stringify(out.attachment_evidence));
s.$('fact-attachment').value = '9';
s.$('add-fact').click();
if (!await waitFor(() => /not in its index/.test(s.$('notice').textContent))) fail('unknown attachment refused: ' + s.$('notice').textContent);
s.$('assessment').value = fs.readFileSync(fx('assessment-eml.json'), 'utf8');
s.$('run-review').click();
if (!await waitFor(() => /Review saved locally/.test(s.$('notice').textContent))) fail('eml review not saved: ' + s.$('notice').textContent);
const emlReport = s.$('report-view').textContent;
if (!/Source EML SHA-256/.test(emlReport) || !/attachment 2, page 3/.test(emlReport) || /archive@example\.invalid \|.*QUOTE_PRESENT/.test(emlReport)) fail('eml report');

// ================================================================ Review entry (French)
s = boot('review.html', REVIEW, base + '/review?lang=fr');
await sleep(1000);
out.fr_label = s.$('source-file').parentElement.firstChild.textContent;
if (!out.fr_label.startsWith('Choisir un General Design (PPTX, PDF, Word')) fail('French review label: ' + out.fr_label);
if (!/Également acceptés/.test(s.$('formats-intake-hint').textContent)) fail('French formats hint');
if (!await waitFor(() => s.$('source-link-box'))) fail('French link box');
if (s.doc.querySelector('#source-link-box summary').textContent !== 'Importer depuis un lien') fail('French link summary');
choose(s, 'source-file', 'spec.odp', 'deck.odp', 'application/vnd.oasis.opendocument.presentation');
if (!await waitFor(() => /deck\.odp/.test(s.$('source-summary').textContent))) fail('odp not taken');
s.$('index-source').click();
if (!await waitFor(() => s.doc.querySelectorAll('#source-index details').length === 3)) fail('French odp index');
const frSummaries = [...s.doc.querySelectorAll('#source-index summary')].map(x => x.textContent);
if (!frSummaries[1].startsWith('Diapositive 2') || !/diapositive masquée, non lue/.test(frSummaries[1])) fail('French hidden slide: ' + frSummaries[1]);
if (!/Les messages électroniques \(\.eml, \.msg\) sont également acceptés/.test(s.$('email-intake-hint').textContent)) fail('French email hint');
choose(s, 'source-file', 'spec.msg', 'mail.msg', 'application/vnd.ms-outlook');
if (!await waitFor(() => /mail\.msg/.test(s.$('source-summary').textContent))) fail('msg not taken');
s.$('index-source').click();
if (!await waitFor(() => s.$('email-attachments'))) fail('French msg index: ' + s.$('notice').textContent);
const frMsg = [...s.doc.querySelectorAll('#source-index > details > summary')].map(x => x.textContent);
out.fr_msg = frMsg;
if (!frMsg[0].startsWith('Partie 1 — En-têtes') || !frMsg[1].startsWith('Partie 2 — Corps')) fail('French parts: ' + frMsg.join(' / '));
if (!/Pièces jointes \(1\)/.test(s.$('email-attachments').textContent) || !/Pièce jointe 1 — interfaces\.md/.test(s.$('email-attachments').textContent)) fail('French attachments');
if (!/Message électronique : champs d'en-tête/.test(s.$('email-headers').textContent)) fail('French header block');

// ================================================================ Design entry
s = boot('index.html', DESIGN, base + '/?lang=en');
if (!await waitFor(() => s.$('new-project'))) fail('studio not ready');
await sleep(800);
s.$('new-project').click();
await sleep(300);
const designAccept = s.$('document').getAttribute('accept').split(',');
for (const ext of ACCEPT) if (!designAccept.includes(ext)) fail('design input must accept ' + ext);
choose(s, 'document', 'spec.odt', 'need.odt', 'application/vnd.oasis.opendocument.text');
if (!await waitFor(() => !s.$('document-preview').hidden)) fail('odt preview: ' + s.$('notice').textContent);
out.design_odt = s.$('document-preview').textContent.slice(0, 200);
if (!/\[section 1 — Order integration\]/.test(out.design_odt) || !/Orders flow from the web shop to the ERP over HTTPS\./.test(out.design_odt)) fail('odt text keeps case and locations');
if (!/footnote/.test(s.$('document-notes').textContent)) fail('odt notes list the footnote: ' + s.$('document-notes').textContent);
if (s.$('source').value || s.$('target').value) fail('nothing is mapped into the need');
choose(s, 'document', 'spec.html', 'wiki.html', 'text/html');
if (!await waitFor(() => /Interface catalogue/.test(s.$('document-preview').textContent))) fail('html preview');
if (/INJECTED/.test(s.$('document-preview').textContent)) fail('script text must not be read');
if (!/Active content present, never executed nor read: event_handler, script/.test(s.$('document-notes').textContent)) fail('html active content');
const mismatch = new s.w.File([fs.readFileSync(fx('spec.xlsx'))], 'renamed.docx', { type: 'application/octet-stream' });
Object.defineProperty(s.$('document'), 'files', { value: [mismatch], configurable: true });
s.$('document').dispatchEvent(new s.w.Event('change', { bubbles: true }));
if (!await waitFor(() => /does not match its name/.test(s.$('notice').textContent))) fail('renamed file refused: ' + s.$('notice').textContent);
choose(s, 'document', 'spec.msg', 'mail.msg', 'application/vnd.ms-outlook');
if (!await waitFor(() => /\[attachment 1, section 2 — Error handling\]/.test(s.$('document-preview').textContent))) fail('msg preview: ' + s.$('notice').textContent);
out.design_msg = s.$('document-preview').textContent.slice(0, 300);
if (!/Subject: Order integration — design summary/.test(out.design_msg) || /archive@example\.invalid/.test(s.$('document-preview').textContent)) fail('msg headers shown, Bcc never');
if (!/Email message: the header fields are document data/.test(s.$('document-notes').textContent)) fail('msg notes: ' + s.$('document-notes').textContent);
if (s.$('source').value || s.$('target').value) fail('nothing is mapped into the need (msg)');
await linkImport(s, 'document-link', 'https://docs.example.invalid/specs/spec.xlsx');
if (!await waitFor(() => /row 2: IF-01 \| web shop \| ERP \| HTTPS/.test(s.$('document-preview').textContent))) fail('linked xlsx preview');
const need = s.w.__probe.read();
out.design_source = { name: need.source_document.name, download: need.source_document.download_id };
if (need.source_document.name !== 'spec.xlsx' || !/^dl-[0-9a-f]{24}$/.test(need.source_document.download_id || '')) fail('need keeps the download id');

// ================================================================ transport: what would have left the machine
const lines = fs.readFileSync(transportLog, 'utf8').trim().split('\n').map(l => JSON.parse(l));
out.transport = lines;
if (lines.length !== 3) fail('exactly three downloads, each consented');
if (lines.some(l => l.header_names.some(h => /authorization|cookie/i.test(h)))) fail('no credential or cookie for a generic URL');

console.log(JSON.stringify(out, null, 1));
console.log('OK ui_formats_e2e');
process.exit(0);
