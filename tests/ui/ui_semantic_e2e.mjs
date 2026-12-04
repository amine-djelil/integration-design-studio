// w9-semantic (ADR-037): /review step 02, "Search by meaning" for the knowledge retrieved by missing controls.
// The toggle is shown only when the server was started with --embedding-index; it names the embedder and model and
// says where the query goes (test embedder: lexical, stays on the computer). Ticking it sends semantic: true with the
// challenge preparation and the prepared request carries the hybrid retrieval provenance; unticked, the request is the
// BM25 one. English and French.
// Usage: node tests/ui/ui_semantic_e2e.mjs <base-url> <worktree>/iaf/ui   (JSDOM_PATH may point to jsdom's entry file)
import fs from 'node:fs';
import path from 'node:path';

const { JSDOM } = await import(process.env.JSDOM_PATH || 'jsdom');

const base = process.argv[2], ui = process.argv[3];
const assessment = JSON.parse(fs.readFileSync(path.resolve(ui, '../fixtures/evidence/synthetic-assessment.json'), 'utf8'));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const out = {};
const fail = m => { console.error('FAIL:', m); console.log(JSON.stringify(out, null, 1)); process.exit(1); };

async function open(lang) {
  const html = fs.readFileSync(ui + '/review.html', 'utf8').replace(/<script src="\/[a-z0-9-]+\.js"[^>]*><\/script>/g, '');
  const dom = new JSDOM(html, { url: base + '/review?lang=' + lang, runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  const bodies = [];
  const captured = {};
  w.fetch = async (p, init) => {
    if (init && init.body) bodies.push({ path: p, body: JSON.parse(init.body) });
    const response = await fetch(base + p, init);
    if (response.ok && p.startsWith('/api/')) captured[p] = await response.clone().json().catch(() => null);
    return response;
  };
  w.URL.createObjectURL = () => 'blob:iaf-test';
  w.URL.revokeObjectURL = () => {};
  w.confirm = () => true;
  w.eval(['i18n.js', 'review.js', 'review-forms.js'].map(s => fs.readFileSync(ui + '/' + s, 'utf8')).join('\n;\n'));
  await sleep(1000);
  return { w, bodies, captured, $: id => w.document.getElementById(id) };
}

async function waitFor(check, ms = 15000) {
  const end = Date.now() + ms;
  while (Date.now() < end) { if (check()) return true; await sleep(150); }
  return false;
}

async function challenge(s) {
  s.captured['/api/review/assist/prepare'] = null;
  s.$('assist-challenge').click();
  if (!await waitFor(() => s.captured['/api/review/assist/prepare'] && s.$('assist-prompt').value)) fail('prepare: ' + s.$('notice').textContent);
  await sleep(200);
  const sent = s.bodies.filter(b => b.path === '/api/review/assist/prepare');
  return { answer: s.captured['/api/review/assist/prepare'], body: sent[sent.length - 1].body };
}

// ---------------------------------------------------------------- English
let s = await open('en');
if (s.$('assist-semantic-box').hidden) fail('toggle shown when the server has an embedding index');
out.info = s.$('assist-semantic-info').textContent;
if (!/Embedder: test-hash · model: char-trigram-hash-512\/1\./.test(out.info)) fail('embedder and model shown');
if (!/lexical, not semantic\. The query stays on this computer\./.test(out.info)) fail('test embedder labelled lexical');
if (!/exact keyword hits are kept/.test(out.info)) fail('fusion rule stated');
if (s.$('assist-semantic').checked) fail('off by default');
s.$('assessment').value = JSON.stringify(assessment, null, 2);

let r = await challenge(s);
if ('semantic' in r.body) fail('unticked: no semantic field');
if (r.answer.request.knowledge_retrieval) fail('unticked: BM25 request');
s.$('assist-semantic').checked = true;
r = await challenge(s);
if (r.body.semantic !== true) fail('ticked: semantic sent');
out.retrieval = r.answer.request.knowledge_retrieval;
if (!out.retrieval || out.retrieval.method !== 'hybrid-rrf' || out.retrieval.rrf_k !== 60 || out.retrieval.embedder.name !== 'test-hash') fail('hybrid provenance');
if (!r.answer.request.knowledge.some(k => typeof k.fused_score === 'number')) fail('knowledge entries carry their ranks');
out.notice = s.$('notice').textContent;
if (!/Knowledge retrieved by keywords and by meaning \(reciprocal rank fusion, k=60\)/.test(out.notice)) fail('notice');

// ---------------------------------------------------------------- French
s = await open('fr');
out.fr_label = s.$('assist-semantic-box').textContent.trim();
if (!/Recherche par le sens/.test(out.fr_label)) fail('French label');
out.fr_info = s.$('assist-semantic-info').textContent;
if (!/^Contrôles manquants : la connaissance est aussi classée par le sens/.test(out.fr_info)
    || !/Embedder : test-hash · modèle : char-trigram-hash-512\/1\./.test(out.fr_info)
    || !/lexical, pas sémantique\. La requête reste sur cet ordinateur\./.test(out.fr_info)) fail('French info');
s.$('assessment').value = JSON.stringify(assessment, null, 2);
s.$('assist-semantic').checked = true;
r = await challenge(s);
if (!r.answer.request.knowledge_retrieval) fail('fr: hybrid request');
if (!/Connaissance retrouvée par mots-clés et par le sens/.test(s.$('notice').textContent)) fail('French notice');

console.log(JSON.stringify(out, null, 1));
console.log('OK ui_semantic_e2e');
