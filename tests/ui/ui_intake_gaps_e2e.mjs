// w4-ui: the source preview of /review shows what the PPTX intake did not read (hidden slides, pictures,
// charts, alt text, speaker notes, slides without text) for the synthetic realistic deck, in English and
// French, and shows nothing of it for the demo deck. Run against a real local IAF server (--demo).
// Usage: node tests/ui/ui_intake_gaps_e2e.mjs <base-url> <worktree>/iaf/ui   (jsdom must be resolvable)
import { JSDOM } from 'jsdom';
import fs from 'node:fs';
import path from 'node:path';

const base = process.argv[2], ui = process.argv[3];
const deck = path.resolve(ui, '../fixtures/realistic_deck/source.pptx');  // accepted by the synthetic-only preview
const sleep = ms => new Promise(r => setTimeout(r, ms));
const out = {};
const fail = m => { console.error('FAIL:', m); console.log(JSON.stringify(out, null, 1)); process.exit(1); };

async function open(lang) {
  const html = fs.readFileSync(ui + '/review.html', 'utf8').replace(/<script src="\/[a-z0-9-]+\.js"[^>]*><\/script>/g, '');
  const dom = new JSDOM(html, { url: base + '/review?lang=' + lang, runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  w.fetch = (p, init) => fetch(base + p, init);
  w.confirm = () => true;
  w.eval(['i18n.js', 'review.js', 'review-forms.js'].map(s => fs.readFileSync(ui + '/' + s, 'utf8')).join('\n;\n'));
  await sleep(1000);
  return { w, $: id => w.document.getElementById(id) };
}

async function waitFor(check, ms = 8000) {
  const end = Date.now() + ms;
  while (Date.now() < end) { if (check()) return true; await sleep(150); }
  return false;
}

async function uploadRealistic(s) {
  const file = new s.w.File([fs.readFileSync(deck)], 'source.pptx', { type: 'application/vnd.openxmlformats-officedocument.presentationml.presentation' });
  Object.defineProperty(s.$('source-file'), 'files', { value: [file], configurable: true });
  s.$('source-file').dispatchEvent(new s.w.Event('change', { bubbles: true }));
  if (!await waitFor(() => /source\.pptx/.test(s.$('source-summary').textContent))) fail('upload not taken: ' + s.$('notice').textContent);
  s.$('index-source').click();
  if (!await waitFor(() => s.w.document.querySelectorAll('#source-index details').length > 0)) fail('index not drawn: ' + s.$('notice').textContent);
}

const badges = (s, n) => {
  const d = [...s.w.document.querySelectorAll('#source-index details')].find(x => x.querySelector('summary').firstChild.textContent.trim().endsWith(' ' + n));
  return d ? [...d.querySelectorAll('summary .gap-badge')].map(b => b.textContent) : null;
};

// English, realistic deck.
let s = await open('en');
await uploadRealistic(s);
out.en = { slides: s.w.document.querySelectorAll('#source-index details').length };
if (out.en.slides !== 33) fail('expected 33 slides');
const box = s.$('intake-gaps');
if (!box) fail('missing summary box');
out.en.box = box.textContent;
if (!/^Source content not read by the intake/.test(box.textContent)) fail('summary heading');
if (!/The intake itself does not read images/.test(box.textContent) || !/check these parts visually/i.test(box.textContent)) fail('summary must say visual check, no OCR');
out.en.concerned = [...box.querySelectorAll('p')].map(p => p.textContent).find(t => t.startsWith('Slides concerned'));
// w6-charts: charts are read from their data cache: slides 8 and 27 are no longer listed.
if (out.en.concerned !== 'Slides concerned: 5, 9, 10, 11, 17, 18, 21, 31, 32') fail('slides concerned list');
if (!/Hidden slides are extracted/.test(box.textContent) || !/Speaker notes are not evidence text/.test(box.textContent)) fail('hidden/notes notes');
out.en.badges = { 5: badges(s, 5), 8: badges(s, 8), 9: badges(s, 9), 11: badges(s, 11), 17: badges(s, 17), 18: badges(s, 18), 4: badges(s, 4) };
const eq = (a, b) => JSON.stringify(a) === JSON.stringify(b);
if (!eq(out.en.badges[9], ['hidden slide'])) fail('slide 9 hidden badge');
if (!eq(out.en.badges[8], [])) fail('slide 8 chart is read from its cache: no badge');
if (!eq(out.en.badges[11], ['not read: 1 alt text(s), 1 picture(s)'])) fail('slide 11 picture + alt text badge');
if (!eq(out.en.badges[5], ['not read: speaker notes'])) fail('slide 5 notes badge');
if (!eq(out.en.badges[17], ['not read: 1 picture(s)', 'no text'])) fail('slide 17 badges');
if (!eq(out.en.badges[18], ['no text'])) fail('slide 18 no text');
if (!eq(out.en.badges[4], [])) fail('text slide 4 must have no badge');
// v1.31: extracted text probably not visible on the slide (still quotable): one warning badge on slides 24 and 25.
out.en.badges[24] = badges(s, 24); out.en.badges[25] = badges(s, 25); out.en.badges[21] = badges(s, 21);
if (!eq(out.en.badges[24], ['text probably not visible: outside the slide area'])) fail('slide 24 off-slide warning badge');
if (!eq(out.en.badges[25], ['text probably not visible: no fill or background colour'])) fail('slide 25 white-on-white warning badge');
if (!eq(out.en.badges[21], ['not read: speaker notes'])) fail('slide 21: chartex read from its cache, only the notes badge');
if (s.w.document.querySelectorAll('#source-index .gap-badge.text-warning').length !== 2) fail('warning badge count');
if (!/Text probably not visible on the slide .* Slides: 24, 25/.test(box.textContent)) fail('warning paragraph in the summary box');
const chartex = [...s.w.document.querySelectorAll('#source-index details')].find(x => x.querySelector('summary').firstChild.textContent.trim().endsWith(' 21'));
if (!chartex || !/cx-category opening backlog=10000 \(10,000\)/.test(chartex.textContent)) fail('slide 21 chartex data with formatted value');
if (s.w.document.querySelectorAll('#source-index .gap-badge').length !== 12) fail('badge count');

// French, realistic deck.
s = await open('fr');
await uploadRealistic(s);
const boxFr = s.$('intake-gaps');
if (!boxFr) fail('missing French summary box');
out.fr = { box: boxFr.textContent, badges: { 8: badges(s, 8), 9: badges(s, 9), 11: badges(s, 11), 17: badges(s, 17), 24: badges(s, 24), 25: badges(s, 25) } };
if (!/^Contenu de la source non lu par l'ingestion/.test(boxFr.textContent)) fail('French heading');
if (!/L'ingestion elle-même ne lit pas les images/.test(boxFr.textContent) || !/Diapositives concernées : 5, 9/.test(boxFr.textContent)) fail('French summary');
if (!eq(out.fr.badges[9], ['diapositive masquée'])) fail('French hidden badge');
if (!eq(out.fr.badges[8], [])) fail('French: slide 8 chart is read, no badge');
if (!eq(out.fr.badges[11], ['non lu : 1 texte(s) de remplacement, 1 image(s)'])) fail('French picture badge');
if (!eq(out.fr.badges[17], ['non lu : 1 image(s)', 'aucun texte'])) fail('French no-text badge');
if (!eq(out.fr.badges[24], ['texte probablement invisible : hors de la zone de la diapositive'])) fail('French off-slide badge');
if (!eq(out.fr.badges[25], ['texte probablement invisible : sans remplissage ou de la couleur du fond'])) fail('French white-on-white badge');
if (!/Diapositives : 24, 25/.test(out.fr.box)) fail('French warning paragraph');
if (/[A-Za-z]+ slide|not read|no text/.test(out.fr.box)) fail('English left in French box');

// Demo deck (text only): nothing displayed.
for (const lang of ['en', 'fr']) {
  s = await open(lang);
  s.$('load-demo').click(); await sleep(1500);
  s.$('index-source').click();
  if (!await waitFor(() => s.w.document.querySelectorAll('#source-index details').length > 0)) fail('demo index not drawn');
  out['demo_' + lang] = { slides: s.w.document.querySelectorAll('#source-index details').length,
    box: !!s.$('intake-gaps'), badges: s.w.document.querySelectorAll('#source-index .gap-badge').length };
  if (out['demo_' + lang].box || out['demo_' + lang].badges) fail('demo deck must show no intake gap (' + lang + ')');
}

console.log(JSON.stringify(out, null, 1));
console.log('OK ui_intake_gaps_e2e');
process.exit(0);
