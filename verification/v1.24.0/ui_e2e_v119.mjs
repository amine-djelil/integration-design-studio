// Headless end-to-end check of the v1.19.1 /review page against a real local IAF server (synthetic data only).
// Covers: provenance (repin + LLM items), protected source repin, redaction / restricted banner, reviewer signals.
import { JSDOM } from 'jsdom';
import fs from 'node:fs';
import crypto from 'node:crypto';

const base = process.argv[2]; // http://127.0.0.1:PORT
const ui = process.argv[3];   // path to iaf/ui
const html = fs.readFileSync(ui + '/review.html', 'utf8').replace('<script src="/review.js" defer></script>', '');
const dom = new JSDOM(html, { url: base + '/review', runScripts: 'outside-only', pretendToBeVisual: true });
const { window } = dom;
window.fetch = (path, init) => fetch(base + path, init);
let confirmCalls = 0, confirmAnswer = true;
window.confirm = () => { confirmCalls++; return confirmAnswer; };
window.URL.createObjectURL = () => 'blob:x';
window.HTMLAnchorElement.prototype.click = () => {};
window.eval(fs.readFileSync(ui + '/i18n.js', 'utf8') + '\n;\n' + fs.readFileSync(ui + '/review.js', 'utf8'));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const $ = id => window.document.getElementById(id);
const notice = () => $('notice').textContent;
const fail = (m) => { console.error('FAIL:', m, '| notice =', notice()); process.exit(1); };
const out = {};
const sha = s => crypto.createHash('sha256').update(s).digest('hex');
const canonical = o => JSON.stringify(sortKeys(o));
function sortKeys(o) {
  if (Array.isArray(o)) return o.map(sortKeys);
  if (o && typeof o === 'object') return Object.fromEntries(Object.keys(o).sort().map(k => [k, sortKeys(o[k])]));
  return o;
}

await sleep(800);
out.init_notice = notice();
$('load-demo').click(); await sleep(1000);
out.example_loaded = notice();
out.v119_controls_present = ['assist-redact', 'assist-classification', 'repin', 'make-skeleton'].every(id => !!$(id));

// 1. Default run: author-pinned, no LLM item.
$('run-review').click(); await sleep(5000);
if (!/Review saved/.test(notice())) fail('run review (default)');
out.default_stats = [...$('result-summary').querySelectorAll('.stat')].map(s => s.textContent);
if (!out.default_stats.some(s => /Supplied by the author/.test(s))) fail('expected AUTHOR_PINNED stat');
if (!out.default_stats.some(s => /LLM-derived items0$/.test(s))) fail('expected 0 LLM items');

// 2. Edit the decision, repin, run: STUDIO_REPINNED with the change count shown.
const decision = JSON.parse($('decision').value);
decision.title = (decision.title || 'Decision') + ' (modifiée par le test)';
$('decision').value = JSON.stringify(decision, null, 2);
$('decision').dispatchEvent(new window.Event('input'));
$('repin').click(); await sleep(2500);
out.repin_notice = notice();
if (!/fingerprint\(s\) recomputed/.test(notice())) fail('repin after edit');
out.repin_count = Number(notice().match(/^(\d+) fingerprint/)[1]);
if (!(out.repin_count >= 1)) fail('repin changed nothing');
$('run-review').click(); await sleep(5000);
if (!/Review saved/.test(notice())) fail('run review (repinned)');
out.repinned_stats = [...$('result-summary').querySelectorAll('.stat')].map(s => s.textContent);
if (!out.repinned_stats.some(s => /Recomputed by the Studio \(\d+\)/.test(s))) fail('expected STUDIO_REPINNED stat');
await sleep(300);
out.decision_report_has_annex = /## Provenance Studio/.test($('report-view').textContent) ||
  [...$('report-switcher').querySelectorAll('button')].some(b => /DECISION/.test(b.textContent));

// 3. Tampered source: repin must ask for confirmation; refusing leaves the pins alone.
$('load-demo').click(); await sleep(1000);
const assessment = JSON.parse($('assessment').value);
const originalSourceSha = assessment.source_sha256;
assessment.source_sha256 = '0'.repeat(64);
$('assessment').value = JSON.stringify(assessment, null, 2);
$('assessment').dispatchEvent(new window.Event('input'));
confirmAnswer = false; confirmCalls = 0;
$('repin').click(); await sleep(2500);
out.source_mismatch_confirm_asked = confirmCalls === 1;
out.source_sha_untouched_after_refusal = JSON.parse($('assessment').value).source_sha256 === '0'.repeat(64);
if (!out.source_mismatch_confirm_asked) fail('REPIN_SOURCE_MISMATCH must ask for confirmation');
confirmAnswer = true; confirmCalls = 0;
$('repin').click(); await sleep(2500);
out.source_repin_after_confirm = JSON.parse($('assessment').value).source_sha256 === originalSourceSha && confirmCalls === 1;
if (!out.source_repin_after_confirm) fail('allow_source_repin path');

// 4. Assist prepare with redaction: the prompt must not carry the redacted term; banner shows classification.
$('load-demo').click(); await sleep(1000);
const assessment2 = JSON.parse($('assessment').value);
const prompt0 = await (async () => { $('assist-redact').value = ''; $('assist-extract').click(); await sleep(2500); return $('assist-prompt').value; })();
// v1.21 (T-B05): the request sits between nonce fences <<<IAF-UNTRUSTED-<12 hex> … IAF-UNTRUSTED-<same>>>>.
const readRequest = p => { const m = p.match(/<<<IAF-UNTRUSTED-([0-9a-f]{12})\n([\s\S]*)\nIAF-UNTRUSTED-\1>>>\s*$/); return m ? JSON.parse(m[2]) : null; };
const request0 = readRequest(prompt0);
if (!request0) fail('could not read the request JSON from the prompt (step 4)');
const unitText = request0.document.units.map(u => u.text).join(' ');
const words = [...new Set(unitText.match(/\b[A-Za-z]{5,}\b/g) || [])];
const outsideDocument = JSON.stringify({ ...request0, document: null }) + prompt0.slice(0, prompt0.indexOf('<<<IAF-UNTRUSTED-'));
out.prompt_fenced = !!request0 && $('assist-injection').hidden === true;
if (!out.prompt_fenced) fail('prompt not fenced or false injection warning on the demo');
const term = words.find(w => !new RegExp('\\b' + w + '\\b', 'i').test(outsideDocument));
out.redact_term = term;
$('assist-redact').value = term;
$('assist-extract').click(); await sleep(2500);
out.assist_notice = notice();
out.banner_classification = $('assist-classification').textContent;
out.redacted_prompt_hides_term = term ? !$('assist-prompt').value.includes(term) && $('assist-prompt').value.includes('[REDACTED]') : null;
if (term && !out.redacted_prompt_hides_term) fail('redaction not applied to the prompt');
if (out.banner_classification !== (assessment2.classification || 'internal')) fail('banner classification');

// 5. Restricted assessment: a confirm is required before the prompt is prepared.
assessment2.classification = 'restricted';
$('assessment').value = JSON.stringify(assessment2, null, 2);
$('assessment').dispatchEvent(new window.Event('input'));
confirmAnswer = false; confirmCalls = 0; $('assist-prompt').value = '';
$('assist-extract').click(); await sleep(1500);
out.restricted_refused_without_confirm = confirmCalls === 1 && $('assist-prompt').value === '';
confirmAnswer = true; confirmCalls = 0;
$('assist-extract').click(); await sleep(2500);
out.restricted_prepared_after_confirm = confirmCalls === 1 && $('assist-prompt').value.length > 0;
if (!out.restricted_refused_without_confirm || !out.restricted_prepared_after_confirm) fail('restricted acknowledgement flow');

// 6. Apply an LLM proposal (crafted response) and check the provenance reaches the saved case.
$('load-demo').click(); await sleep(1000);
$('assist-redact').value = '';
$('assist-extract').click(); await sleep(2500);
const request = readRequest($('assist-prompt').value);
if (!request) fail('could not read the request JSON from the prompt');
const unit = request.document.units[0];
const quote = unit.text.trim().split(/\s+/).slice(0, 6).join(' ');
const response = {
  schema: 'architecture-llm-extract-response/0.1', request_sha256: sha(canonical(request)), reconciliations: [],
  claims: [{ id: 'e2e-llm-claim', subject: 'orders', attribute: 'transport', scope: { phase: 'TO_BE', flow: 'orders', boundary: 'partner' },
             value: 'valeur-non-soutenue-e2e', unit: unit.number, quote, confidence: 'high' }]
};
$('assist-response').value = JSON.stringify(response);
$('assist-validate').click(); await sleep(2500);
out.assist_validate_notice = notice();
if (!/Response validated/.test(notice())) fail('assist validate');
out.assist_result_has_value_column = /Valeur dans la citation/.test($('assist-result').textContent);
$('assist-apply').click(); await sleep(200);
out.assist_apply_notice = notice();
if (!/1 proposal\(s\) added/.test(notice())) fail('assist apply');
out.apply_warns_value_not_in_quote = /does not contain the proposed value/.test(notice());
$('repin').click(); await sleep(2500);
$('run-review').click(); await sleep(5000);
if (!/Review saved/.test(notice())) fail('run review (with LLM item)');
out.llm_stats = [...$('result-summary').querySelectorAll('.stat')].map(s => s.textContent);
if (!out.llm_stats.some(s => /LLM-derived items1$/.test(s))) fail('expected 1 LLM item in metadata');
console.log(JSON.stringify(out, null, 1));
