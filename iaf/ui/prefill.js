'use strict';
// v1.32: pre-fill the need from an imported document (Design entry "/"). Loaded after app.js, home.js and
// studio-patterns.js. After a document is imported, "Propose answers with the LLM" prepares a bounded request
// (POST /api/review/assist/prepare, op prefill): the architect copies the prompt to an authorised LLM tool and
// pastes the answer back (POST /api/review/assist/import), or, when the server runs with --allow-llm-calls, the
// local server calls the model after an explicit consent given for that call (POST /api/review/assist/call).
// Each proposal shows its question, the proposed value, the quotation with its location, the quotation state and
// the confidence; the architect accepts, edits or rejects it. Nothing is filled without that action and nothing
// is saved until the dossier is saved; the saved input then records, in answer_provenance, which answers came
// from an accepted proposal (document, request and response SHA-256, call identifier, quotation, location).
// A dossier that never uses this panel sends exactly the input it sent before (no new key).

const PREFILL_OVERRIDE = { QUOTE_NOT_FOUND: 'QUOTE_NOT_FOUND_ACCEPTED', LLM_TRANSCRIBED_REVIEW_REQUIRED: 'TRANSCRIPTION_CONFIRMED' };
const PREFILL_STATUS = {
    QUOTE_PRESENT: tr("Quotation found in the document"),
    QUOTE_NOT_FOUND: tr("Quotation NOT found in the document"),
    LLM_TRANSCRIBED_REVIEW_REQUIRED: tr("Read in an image: transcription to confirm")
};
const PREFILL_CONFIDENCE = { high: tr("high confidence"), medium: tr("medium confidence"), low: tr("low confidence") };
let prefillSessions = [];      // recorded sessions (saved input + this editing session)
let prefillRun = null;         // the prepared request, its proposals and the session being decided
let prefillCallOptions = null;

function prefillField(qid) {
    if (qid.startsWith('pattern_facts.')) return $('fact-' + qid.slice(14));
    if (typeof STUDIO_NEED !== 'undefined' && STUDIO_NEED.includes(qid)) return $('need-' + qid);
    return $(qid);
}

function prefillLabel(proposal) {
    const node = prefillField(proposal.question_id);
    const label = node ? node.closest('label') : null;
    if (label && label.firstChild && label.firstChild.nodeType === 3 && label.firstChild.textContent.trim()) return label.firstChild.textContent.trim();
    if (proposal.question_id.startsWith('pattern_facts.') && typeof studioCatalogue !== 'undefined' && studioCatalogue) {
        for (const p of studioCatalogue.patterns) {
            const fact = p.facts.find(f => 'pattern_facts.' + f.id === proposal.question_id);
            if (fact) return p.title + ' · ' + fact.title;
        }
    }
    return proposal.question || proposal.question_id;
}

function prefillPatternTitle(id) {
    const p = typeof studioPattern === 'function' ? studioPattern(id) : null;
    return p ? p.title : id;
}

function prefillShow(value) {
    if (value === true) return tr("Yes");
    if (value === false) return tr("No");
    return String(value);
}

const PREFILL_UNIT = { slide: tr("slide"), page: tr("page"), section: tr("section"), block: tr("block"), sheet: tr("sheet"), image: tr("image"),
                       part: tr("part"), attachment: tr("attachment") };

function prefillLocation(location) {
    return Object.entries(location).filter(([k]) => k !== 'image_sha256').map(([k, v]) => (PREFILL_UNIT[k] || k) + ' ' + (Array.isArray(v) ? v.join('.') : v)).join(', ');
}

function prefillCurrent(d, qid) {
    if (qid === 'objective') return d.objective;
    if (qid.startsWith('pattern_facts.')) return (d.values.pattern_facts || {})[qid.slice(14)];
    return d.values[qid];
}

function prefillBox() {
    let box = $('prefill-box');
    if (box) return box;
    box = el('section', undefined, 'prefill-box');
    box.id = 'prefill-box';
    box.hidden = true;
    const prepare = el('button', tr("Propose answers with the LLM"));
    prepare.type = 'button';
    prepare.id = 'prefill-prepare';
    prepare.onclick = () => prefillPrepare().catch(e => notify(e.message, true));
    const restricted = el('label', undefined, 'confirmation');
    restricted.id = 'prefill-restricted-row';
    restricted.hidden = true;
    const restrictedBox = el('input');
    restrictedBox.type = 'checkbox';
    restrictedBox.id = 'prefill-restricted';
    restricted.append(restrictedBox, document.createTextNode(tr("I confirm that the text of this restricted document may be placed in a prompt.")));
    const prepared = el('div');
    prepared.id = 'prefill-prepared';
    prepared.hidden = true;
    const scan = el('p', '', 'small');
    scan.id = 'prefill-scan';
    const promptLabel = el('label', tr("Prompt to give to an LLM tool authorised for this classification"));
    const prompt = el('textarea', undefined, 'code');
    prompt.id = 'prefill-prompt';
    prompt.rows = 6;
    prompt.readOnly = true;
    promptLabel.append(prompt);
    const copy = el('button', tr("Copy the prompt"));
    copy.type = 'button';
    copy.id = 'prefill-copy';
    copy.onclick = async () => {
        try {
            await navigator.clipboard.writeText(prompt.value);
            notify(tr("Prompt copied. Paste the JSON answer of the model below."));
        } catch (e) {
            prompt.select();
            notify(tr("Select the prompt and copy it by hand."), true);
        }
    };
    const responseLabel = el('label', tr("JSON answer of the model"));
    const response = el('textarea', undefined, 'code');
    response.id = 'prefill-response';
    response.rows = 5;
    responseLabel.append(response);
    const check = el('button', tr("Check the answer"));
    check.type = 'button';
    check.id = 'prefill-import';
    check.onclick = () => prefillImport().catch(e => notify(e.message, true));
    prepared.append(scan, promptLabel, copy, responseLabel, check, prefillCallBox());
    const list = el('div');
    list.id = 'prefill-proposals';
    box.append(el('h3', tr("Pre-fill the need from this document")),
        el('p', tr("Optional. An LLM proposes answers to the questions of the need, each with a quotation of the document. You accept, edit or reject each proposal: nothing is filled without you, a question without a proposal stays unknown, and nothing is saved until you save the dossier."), 'small'),
        restricted, prepare, prepared, list);
    $('document-preview').after(box);
    return box;
}

function prefillCallBox() {
    const box = el('div', undefined, 'prefill-call');
    box.id = 'prefill-call-box';
    box.hidden = true;
    const providerLabel = el('label', tr("Provider"));
    const provider = el('select');
    provider.id = 'prefill-call-provider';
    providerLabel.append(provider);
    const modelLabel = el('label', tr("Model"));
    const model = el('input');
    model.id = 'prefill-call-model';
    modelLabel.append(model);
    const target = el('p', '', 'small');
    target.id = 'prefill-call-target';
    const consent = el('label', undefined, 'confirmation');
    const consentBox = el('input');
    consentBox.type = 'checkbox';
    consentBox.id = 'prefill-call-consent';
    consent.append(consentBox, document.createTextNode(tr("I consent to send this request, for this call only, to the host shown above.")));
    const call = el('button', tr("Call the model from the local server"));
    call.type = 'button';
    call.id = 'prefill-call';
    call.onclick = () => prefillCall().catch(e => notify(e.message, true));
    for (const node of [provider, consentBox]) node.addEventListener('change', prefillCallTarget);
    model.addEventListener('input', prefillCallTarget);
    const declared = el('p', tr("The classification is your declaration: the tool cannot detect confidential content. Public providers are for synthetic or demonstration documents only."), 'small');
    declared.id = 'prefill-call-declared';
    box.append(el('h4', tr("Or let the local server call the model")), providerLabel, modelLabel, target, declared, consent, call);
    return box;
}

function prefillProvider() {
    return prefillCallOptions?.providers.find(p => p.id === $('prefill-call-provider').value) || null;
}

function prefillCallTarget() {
    const box = $('prefill-call-box');
    if (!box) return;
    if (!prefillCallOptions?.enabled) { box.hidden = true; return; }
    box.hidden = false;
    const provider = prefillProvider();
    let ready = false, message;
    if (!prefillRun) message = tr("Prepare a prompt first: the call sends exactly the prepared request.");
    else if (!provider) message = tr("Choose a provider.");
    else if (!provider.configured) message = provider.id + ': ' + tr("not configured on the server (endpoint or credential missing from its environment).");
    else {
        const cls = prefillRun.request.classification;
        message = tr("Will receive this request: ") + provider.endpoint_host + ' (' + provider.id + ', ' +
            (provider.kind === 'public' ? tr("public provider") : tr("private endpoint")) + '). ' + tr("Classification: ") + cls + '.';
        if (provider.kind === 'public' && cls !== 'synthetic') message += ' ' + tr("Public providers accept synthetic documents only: this call would be refused.");
        else ready = true;
    }
    $('prefill-call-target').textContent = message;
    $('prefill-call').disabled = !(ready && $('prefill-call-consent').checked && $('prefill-call-model').value.trim());
}

async function prefillLoadCallOptions() {
    try {
        prefillCallOptions = await api('/api/review/assist/call-options');
    } catch (e) {
        prefillCallOptions = { enabled: false };
    }
    if (!prefillCallOptions.enabled) return;
    prefillBox();
    const select = $('prefill-call-provider');
    select.replaceChildren();
    for (const p of prefillCallOptions.providers) {
        const option = el('option', p.id + ' · ' + (p.endpoint_host || tr("no endpoint configured")) + ' · ' +
            (p.kind === 'public' ? tr("synthetic documents only") : tr("internal or restricted allowed")) + (p.configured ? '' : ' · ' + tr("not configured")));
        option.value = p.id;
        option.disabled = !p.configured;
        select.append(option);
    }
    const first = prefillCallOptions.providers.find(p => p.configured);
    if (first) select.value = first.id;
    prefillCallTarget();
}

async function prefillPrepare() {
    const source = working?.source_document;
    if (!source) throw new Error(tr("Import a document first."));
    const classification = $('classification').value;
    const body = { op: 'prefill', source: { name: source.name, content_base64: source.content_base64 }, classification };
    // A saved dossier keeps its classification: the server checks the request against the stored one.
    if (current && current.id) body.project = current.id;
    if (classification === 'restricted') {
        if (!$('prefill-restricted').checked) throw new Error(tr("Confirm that the restricted document may be placed in a prompt."));
        body.acknowledge_restricted = true;
    }
    const answer = await api('/api/review/assist/prepare', body);
    prefillRun = { request: answer.request, name: source.name, proposals: null, session: null };
    $('prefill-prompt').value = answer.prompt;
    $('prefill-response').value = '';
    const scan = answer.untrusted_content_scan;
    $('prefill-scan').textContent = (scan.status === 'NO_KNOWN_PATTERN'
        ? tr("No known injection phrasing found in the document (a scan only, not a proof).")
        : tr("Phrasings that look like instructions to a model were found in the document: ") + scan.hit_count + tr(". The model is told to treat the document as data; check its proposals with care."))
        + ' ' + tr("Request ") + answer.request_sha256.slice(0, 12) + '… · ' + tr("no network call was made.");
    $('prefill-scan').className = scan.status === 'NO_KNOWN_PATTERN' ? 'small' : 'small error';
    $('prefill-prepared').hidden = false;
    $('prefill-proposals').replaceChildren();
    prefillCallTarget();
    notify(tr("Prompt prepared. Give it to an authorised LLM tool, then paste its answer; nothing was sent."));
}

async function prefillImport() {
    if (!prefillRun) throw new Error(tr("Prepare a prompt first."));
    const raw = $('prefill-response').value.trim();
    if (!raw) throw new Error(tr("Paste the JSON answer of the model."));
    const answer = await api('/api/review/assist/import', { request: prefillRun.request, response: raw });
    prefillProposals(answer.proposals, answer.response_sha256, null);
    notify(tr("Answer checked: proposals displayed. Accept, edit or reject each one; nothing was filled yet."));
}

async function prefillCall() {
    if (!prefillRun) throw new Error(tr("Prepare a prompt first."));
    const provider = prefillProvider();
    if (!provider || !provider.configured) throw new Error(tr("Choose a provider."));
    if (!$('prefill-call-consent').checked) throw new Error(tr("Consent is required for each call."));
    const button = $('prefill-call');
    button.disabled = true;
    notify(tr("Calling the model from the local server…"));
    try {
        const answer = await api('/api/review/assist/call', {
            request: prefillRun.request, provider: provider.id, model: $('prefill-call-model').value.trim(),
            allow_external: provider.kind === 'public', allow_private: provider.kind === 'private'
        });
        $('prefill-response').value = JSON.stringify(answer.response, null, 2);
        prefillProposals(answer.proposals, answer.call_provenance.response_sha256, answer.call_id);
        notify(tr("Model response received from ") + answer.call_provenance.endpoint_host + ' (' + answer.call_id +
            tr(") and validated: accept, edit or reject each proposal; nothing was filled yet."));
    } finally {
        $('prefill-call-consent').checked = false;   // consent is given for one call only
        prefillCallTarget();
    }
}

function prefillProposals(proposals, responseSha, callId) {
    prefillRun.proposals = proposals;
    prefillRun.session = {
        schema: 'design-answer-provenance/0.1', operation: 'prefill', document_name: prefillRun.name,
        document_sha256: proposals.source_sha256, request_sha256: proposals.request_sha256, response_sha256: responseSha,
        call_id: callId, classification: prefillRun.request.classification, accepted: [], rejected: []
    };
    prefillSessions.push(prefillRun.session);
    const list = $('prefill-proposals');
    list.replaceChildren(el('h4', tr("Proposed answers") + ' · ' + proposals.proposals.length));
    if (!proposals.proposals.length) list.append(el('p', tr("The model proposed no answer: every question stays as it is."), 'small'));
    for (const p of proposals.proposals) list.append(prefillCard(p));
    if (proposals.refused.length) {
        const refused = el('details');
        refused.id = 'prefill-refused';
        refused.append(el('summary', tr("Refused proposals (unknown question or value not allowed): ") + proposals.refused.length));
        for (const r of proposals.refused) refused.append(el('p', (r.question_id || '—') + ' · ' + r.reason, 'small'));
        list.append(refused);
    }
    list.append(el('p', tr("Questions without a proposal stay unknown: ") + proposals.unanswered.length + '.', 'small'));
}

function prefillCard(p) {
    const card = el('article', undefined, 'prefill-proposal');
    card.dataset.question = p.question_id;
    card.dataset.status = p.quote_status;
    const e = p.evidence;
    const location = {};
    for (const [k, v] of Object.entries(e)) if (!['kind', 'quote', 'transcription'].includes(k)) location[k] = v;
    card.append(el('h4', prefillLabel(p)),
        el('p', tr("Proposed value: ") + prefillShow(p.value), 'prefill-value'),
        el('blockquote', '“' + (e.quote || e.transcription) + '”'),
        el('p', tr("Location: ") + prefillLocation(location) + ' · ' + (PREFILL_CONFIDENCE[p.confidence] || p.confidence), 'small'),
        el('span', PREFILL_STATUS[p.quote_status] || p.quote_status, 'badge ' + (p.quote_status === 'QUOTE_PRESENT' ? 'success' : 'error')));
    if (p.value_check === 'VALUE_NOT_IN_QUOTE') card.append(el('p', tr("The proposed value does not appear in the quotation: check that the quotation supports it."), 'small error'));
    if (p.pattern) card.append(el('p', tr("Reference control of the pattern: ") + prefillPatternTitle(p.pattern), 'small'));
    let override = null;
    if (p.acceptance !== 'ALLOWED') {
        const row = el('label', undefined, 'confirmation');
        override = el('input');
        override.type = 'checkbox';
        override.id = 'prefill-override-' + p.question_id;
        row.append(override, document.createTextNode(p.quote_status === 'QUOTE_NOT_FOUND'
            ? tr("The quotation was not found in the document: accept anyway (this override is recorded).")
            : tr("I checked the transcription against the image (this confirmation is recorded).")));
        card.append(row);
    }
    const state = el('p', '', 'small prefill-state');
    const actions = el('div', undefined, 'prefill-actions');
    const accept = el('button', tr("Accept"));
    const edit = el('button', tr("Edit"));
    const reject = el('button', tr("Reject"));
    for (const [b, name] of [[accept, 'accept'], [edit, 'edit'], [reject, 'reject']]) { b.type = 'button'; b.dataset.action = name; }
    const editor = el('div', undefined, 'prefill-editor');
    editor.hidden = true;
    let input;
    if (p.value_type === 'boolean') {
        input = el('select');
        for (const [v, t] of [['true', tr("Yes")], ['false', tr("No")]]) { const o = el('option', t); o.value = v; input.append(o); }
        input.value = String(p.value);
    } else if (p.value_type === 'integer') {
        input = el('input');
        input.type = 'number';
        input.min = '1';
        input.value = String(p.value);
    } else {
        input = el('textarea');
        input.rows = 2;
        input.value = p.value;
    }
    input.dataset.prefillEdit = p.question_id;
    const save = el('button', tr("Accept the edited value"));
    save.type = 'button';
    save.dataset.action = 'accept-edited';
    editor.append(input, save);
    const done = text => { state.textContent = text; for (const b of [accept, edit, reject, save]) b.disabled = true; if (override) override.disabled = true; editor.hidden = true; };
    accept.onclick = () => { try { if (prefillAccept(p, p.value, override, location)) done(tr("Accepted: filled in the form, marked “from document, accepted”. Save the dossier to keep it.")); } catch (e) { notify(e.message, true); } };
    edit.onclick = () => { editor.hidden = false; input.focus(); };
    save.onclick = () => {
        try {
            let value;
            if (p.value_type === 'boolean') value = input.value === 'true';
            else if (p.value_type === 'integer') { value = Number(input.value); if (!Number.isInteger(value) || value < 1) throw new Error(tr("An integer value is expected: ") + p.question_id); }
            else { value = input.value.trim(); if (!value) throw new Error(tr("Enter a value, or reject the proposal.")); }
            if (prefillAccept(p, value, override, location)) done(tr("Edited value accepted: filled in the form. Save the dossier to keep it."));
        } catch (e) { notify(e.message, true); }
    };
    reject.onclick = () => {
        prefillForget(p.question_id);
        prefillRun.session.rejected.push({ question_id: p.question_id, proposed_value: p.value, quote_status: p.quote_status });
        done(tr("Rejected: the answer is unchanged; the rejection is logged with the dossier."));
        dirty = true;
        notify(tr("Proposal rejected. Nothing changed in the need."));
    };
    actions.append(accept, edit, reject);
    card.append(actions, editor, state);
    return card;
}

function prefillForget(qid) {
    for (const s of prefillSessions) {
        s.accepted = s.accepted.filter(r => r.question_id !== qid);
        s.rejected = s.rejected.filter(r => r.question_id !== qid);
    }
}

function prefillAccept(p, value, override, location) {
    if (override && !override.checked) throw new Error(p.quote_status === 'QUOTE_NOT_FOUND'
        ? tr("Tick the override first: the quotation of this proposal was not found in the document.")
        : tr("Tick the confirmation first: check the transcription against the image."));
    const node = prefillField(p.question_id);
    if (!node) {
        if (p.pattern) throw new Error(tr("Choose the pattern first: ") + prefillPatternTitle(p.pattern) + tr(". Its reference controls then appear below the candidates."));
        throw new Error(tr("This question is not on the form."));
    }
    if (typeof value === 'string') value = value.trim();
    node.value = String(value);
    if (node.tagName === 'SELECT') node.dispatchEvent(new Event('change', { bubbles: true }));
    prefillForget(p.question_id);
    prefillRun.session.accepted.push({
        question_id: p.question_id, value, proposed_value: p.value,
        decision: value === p.value ? 'accepted' : 'edited',
        quote: p.evidence.quote || p.evidence.transcription, location,
        quote_status: p.quote_status, confidence: p.confidence,
        override: override ? PREFILL_OVERRIDE[p.quote_status] : null
    });
    dirty = true;
    prefillMarks();
    notify(tr("Answer filled from the document, not saved: ") + prefillLabel(p) + '.');
    return true;
}

function prefillAccepted() {
    // Newest session first: an answer accepted again later belongs to the later proposal only.
    const seen = new Set(), rows = [];
    for (const s of [...prefillSessions].reverse()) for (const r of s.accepted) if (!seen.has(r.question_id)) { seen.add(r.question_id); rows.push([s, r]); }
    return rows;
}

function prefillMarks() {
    for (const m of document.querySelectorAll('.prefill-mark')) m.remove();
    for (const n of document.querySelectorAll('.prefilled')) n.classList.remove('prefilled');
    let d = null;
    try { d = studioBaseReadForPrefill(); } catch (e) { return; }
    const box = $('prefill-record');
    if (box) box.replaceChildren();
    const kept = [];
    for (const [s, r] of prefillAccepted()) {
        const current = prefillCurrent(d, r.question_id);
        if (current !== r.value) continue;
        kept.push([s, r]);
        const node = prefillField(r.question_id);
        if (!node) continue;
        node.classList.add('prefilled');
        const mark = el('span', tr("from document, accepted"), 'small prefill-mark');
        mark.id = 'prefill-mark-' + r.question_id;
        mark.title = '“' + r.quote + '” · ' + prefillLocation(r.location);
        node.after(mark);
    }
    if (box && kept.length) {
        box.append(el('h3', tr("Answers accepted from document proposals")));
        for (const [s, r] of kept) {
            box.append(el('p', prefillLabel(r) + ': ' + prefillShow(r.value) + ' — “' + r.quote + '” (' + prefillLocation(r.location) + ', ' +
                s.document_name + (r.override ? ', ' + tr("accepted with an override") : '') + (r.decision === 'edited' ? ', ' + tr("value edited") : '') +
                ', ' + (s.call_id ? s.call_id : tr("response pasted, not verified")) + ')', 'small'));
        }
    }
    if (box) box.hidden = !kept.length;
}

const studioBaseReadForPrefill = read;
read = function () {
    const d = studioBaseReadForPrefill();
    const keep = new Map();
    for (const [s, r] of prefillAccepted()) {
        const current = prefillCurrent(d, r.question_id);
        if (current === r.value) keep.set(s, [...(keep.get(s) || []), r]);
    }
    const sessions = prefillSessions.map(s => ({ ...s, accepted: keep.get(s) || [] })).filter(s => s.accepted.length || s.rejected.length);
    if (sessions.length) d.answer_provenance = sessions;
    else delete d.answer_provenance;
    return d;
};

const prefillBaseFill = fill;
fill = function (data) {
    prefillBaseFill(data);
    prefillSessions = JSON.parse(JSON.stringify(data.answer_provenance || []));
    prefillRun = null;
    const box = $('prefill-box');
    if (box) {
        box.hidden = true;
        $('prefill-prepared').hidden = true;
        $('prefill-proposals').replaceChildren();
    }
    prefillMarks();
};

const prefillBaseUseDocument = useDocument;
useDocument = async function (source, record) {
    await prefillBaseUseDocument(source, record);
    const box = prefillBox();
    // The provenance of answers accepted from another document no longer applies: the server only keeps sessions
    // of the document saved with the dossier. The answers stay in the form, as typed by hand.
    if (prefillSessions.length) {
        prefillSessions = [];
        prefillMarks();
        notify(tr("New document: answers accepted from the previous document are kept as typed by hand."));
    }
    prefillRun = null;
    box.hidden = false;
    $('prefill-prepared').hidden = true;
    $('prefill-proposals').replaceChildren();
    $('prefill-restricted-row').hidden = $('classification').value !== 'restricted';
    $('prefill-restricted').checked = false;
    prefillCallTarget();
};

(function wirePrefill() {
    const ready = async () => {
        while (!session || !template) await new Promise(r => setTimeout(r, 30));
    };
    ready().then(async () => {
        const record = el('div', undefined, 'prefill-record');
        record.id = 'prefill-record';
        record.hidden = true;
        $('document-preview').before(record);
        document.addEventListener('input', e => { if (e.target.closest('#tab-need') && !e.target.closest('#prefill-box')) prefillMarks(); });
        document.addEventListener('change', e => { if (e.target.closest('#tab-need') && !e.target.closest('#prefill-box')) prefillMarks(); });
        $('classification').addEventListener('change', () => { const row = $('prefill-restricted-row'); if (row) row.hidden = $('classification').value !== 'restricted'; });
        prefillMarks();
        await prefillLoadCallOptions();
    });
})();
