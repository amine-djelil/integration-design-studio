// Studio "/" after an engine upgrade (T-A01): the page must keep reading the project, explain the replay
// state, and offer a rerun when the current engine computes a different result. Synthetic data only.
import { JSDOM } from 'jsdom';
import fs from 'node:fs';

const base = process.argv[2];      // server started from the modified copy of the package
const ui = process.argv[3];        // its iaf/ui directory
const expected = process.argv[4];  // IDENTICAL_UNDER_CURRENT_ENGINE | CHANGED_UNDER_CURRENT_ENGINE
const html = fs.readFileSync(ui + '/index.html', 'utf8').replace(/<script src="\/app\.js"[^>]*><\/script>/, '');
const dom = new JSDOM(html, { url: base + '/', runScripts: 'outside-only', pretendToBeVisual: true });
const { window } = dom;
window.fetch = (path, init) => fetch(base + path, init);
let confirms = 0;
window.confirm = () => { confirms++; return true; };
window.eval(fs.readFileSync(ui + '/i18n.js', 'utf8') + '\n;\n' + fs.readFileSync(ui + '/app.js', 'utf8'));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const $ = id => window.document.getElementById(id);
const fail = m => { console.error('FAIL:', m, '| notice =', $('notice').textContent); process.exit(1); };
const out = { expected };

await sleep(1500);
const buttons = [...$('projects').querySelectorAll('button')];
if (buttons.length !== 1) fail('expected one project in the list');
out.list_label = buttons[0].textContent;
if (/IntegrityError/.test(out.list_label)) fail('project shown as IntegrityError after the upgrade');
buttons[0].click(); await sleep(2500);
out.load_notice = $('notice').textContent;
if (!/Version 1 loaded/.test(out.load_notice)) fail('project did not load');
const status = $('replay-status');
if (!status) fail('no replay status block');
out.replay_text = status.querySelector('p').textContent;
out.rerun_offered = !!$('rerun');
out.decision_form_hidden = $('decision-form').hidden;
if (expected === 'IDENTICAL_UNDER_CURRENT_ENGINE') {
  if (!/recomputes it identically/.test(out.replay_text)) fail('wrong replay text');
  if (out.decision_form_hidden) fail('decision must stay possible when the result is reproduced');
} else {
  if (!/computes a different result/.test(out.replay_text)) fail('wrong replay text');
  if (!out.decision_form_hidden) fail('decision form must be hidden until rerun');
  if (!/to replay/.test(out.list_label)) fail('list must flag the project');
  $('rerun').click(); await sleep(4000);
  out.rerun_confirm_asked = confirms === 1;
  out.rerun_notice = $('notice').textContent;
  if (!/Version 2 created by replay/.test(out.rerun_notice)) fail('rerun did not create version 2');
  out.after_rerun_offered = !!$('rerun');
  out.after_rerun_form_hidden = $('decision-form').hidden;
  out.history_mentions_rerun = /replay with the current engine/.test($('history').textContent);
  if (out.after_rerun_offered || out.after_rerun_form_hidden || !out.history_mentions_rerun) fail('state after rerun');
}
console.log(JSON.stringify(out, null, 1));
