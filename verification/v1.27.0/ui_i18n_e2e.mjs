// v1.24: English by default, French on demand (?lang=fr, remembered), on both pages.
import { JSDOM } from 'jsdom';
import fs from 'node:fs';

const base = process.argv[2], ui = process.argv[3];
const sleep = ms => new Promise(r => setTimeout(r, ms));
const out = {};
const fail = m => { console.error('FAIL:', m); console.log(JSON.stringify(out, null, 1)); process.exit(1); };

async function open(path, html, scripts, storage = {}) {
  const markup = fs.readFileSync(ui + '/' + html, 'utf8').replace(/<script src="\/[a-z0-9-]+\.js"[^>]*><\/script>/g, '');
  const dom = new JSDOM(markup, { url: base + path, runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  for (const [k, v] of Object.entries(storage)) w.localStorage.setItem(k, v);
  w.fetch = (p, init) => fetch(base + p, init);
  w.confirm = () => true;
  w.eval(['i18n.js', ...scripts].map(s => fs.readFileSync(ui + '/' + s, 'utf8')).join('\n;\n'));
  await sleep(1200);
  return { w, $: id => w.document.getElementById(id) };
}

// English default
let s = await open('/', 'index.html', ['app.js', 'home.js']);
out.en = { lang: s.w.document.documentElement.lang, design: s.$('new-project').textContent, start: s.$('start').textContent,
  switch: s.$('lang-switch')?.value };
if (out.en.lang !== 'en' || out.en.design !== '+ Design' || out.en.switch !== 'en') fail('English default');
s.$('example').click(); await sleep(500);
out.en.notice = s.$('notice').textContent;
if (!/^Synthetic case loaded/.test(out.en.notice)) fail('English dynamic text');

// French on demand, remembered afterwards
s = await open('/?lang=fr', 'index.html', ['app.js', 'home.js']);
out.fr = { lang: s.w.document.documentElement.lang, design: s.$('new-project').textContent, start: s.$('start').textContent,
  title: s.w.document.title, remembered: s.w.localStorage.getItem('iaf.lang'), switch: s.$('lang-switch')?.value };
if (out.fr.lang !== 'fr' || out.fr.design !== '+ Concevoir' || out.fr.start !== 'Concevoir à partir d’un besoin') fail('French static text');
if (out.fr.remembered !== 'fr' || out.fr.title !== 'IAF Studio — architecture d’intégration') fail('French choice remembered / title');
s.$('example').click(); await sleep(500);
out.fr.notice = s.$('notice').textContent;
if (!/^Cas synthétique chargé/.test(out.fr.notice)) fail('French dynamic text');
out.fr.tab = s.w.document.querySelector('[data-tab=need]').textContent;
if (out.fr.tab !== '1 · Besoin') fail('French tab label');

// Review page in French via the remembered choice (no query string)
s = await open('/review', 'review.html', ['review.js', 'review-forms.js'], { 'iaf.lang': 'fr' });
out.review_fr = { lang: s.w.document.documentElement.lang, back: s.w.document.querySelector('.back-link').textContent };
s.$('load-demo').click(); await sleep(2500);
out.review_fr.legend = s.w.document.querySelector('#decision-form legend').textContent;
out.review_fr.validity = s.$('valid-decision').textContent.slice(0, 40);
if (out.review_fr.lang !== 'fr' || !/Mes dossiers/.test(out.review_fr.back)) fail('review page French static');
if (out.review_fr.legend !== '1. Dossier' || !/Conforme au contrat/.test(out.review_fr.validity)) fail('review page French dynamic');
// Reports follow the screen language (X-IAF-Lang header).
s.$('run-review').click(); await sleep(6000);
out.review_fr.report_head = s.$('report-view').textContent.split('\n').slice(0, 3).join(' | ');
if (!/Revue|revue/.test(out.review_fr.report_head) || /Architecture dossier review/.test(out.review_fr.report_head)) fail('French report expected in French mode');

// And back to English
s = await open('/review?lang=en', 'review.html', ['review.js', 'review-forms.js'], { 'iaf.lang': 'fr' });
out.review_en = { lang: s.w.document.documentElement.lang, back: s.w.document.querySelector('.back-link').textContent };
if (out.review_en.lang !== 'en' || !/My dossiers/.test(out.review_en.back)) fail('switch back to English');
s.$('load-demo').click(); await sleep(2500);
s.$('run-review').click(); await sleep(6000);
out.review_en.report_head = s.$('report-view').textContent.split('\n').slice(0, 3).join(' | ');
if (!/review/i.test(out.review_en.report_head) || /Revue de/.test(out.review_en.report_head)) fail('English report expected in English mode');
console.log(JSON.stringify(out, null, 1));
process.exit(0);
