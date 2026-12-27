'use strict';
// Local-only UI. No remote requests, HTML injection, or automatic architecture approval.
const STEPS = ['source', 'assessment', 'decision', 'organization', 'design', 'results'];
const EDITORS = ['assessment', 'decision', 'organization_pack', 'organization_context', 'organization_sources', 'design_details', 'stress', 'dependencies', 'technical_warrants'];
const DEFAULT_REPORT = ['DECISION-REVIEW.md', 'ORGANIZATION-GOVERNANCE.md', 'HLD-DRAFT.md', 'DETAILED-DESIGN-DRAFT.md', 'DESIGN-COVERAGE.md', 'ADR-DRAFT.md', 'EVIDENCE-REVIEW.md'];
const $ = id => document.getElementById(id);
const element = (tag, text, className) => {
    const item = document.createElement(tag);
    if (text !== undefined) item.textContent = String(text);
    if (className) item.className = className;
    return item;
};
let session = null,
    source = null,
    sourceIndex = null,
    caseId = null,
    step = 'source';

function notify(message, error = false) {
    $('notice').textContent = message;
    $('notice').className = error ? 'notice error' : 'notice';
}
async function api(path, body, kind = 'json') {
    const response = await fetch(path, {
        method: body === undefined ? 'GET' : 'POST',
        headers: {
            'X-IAF-Lang': IAF_LANG,
            ...(body === undefined ? {} : {
                'Content-Type': 'application/json'
            }),
            ...(session ? {
                'X-IAF-Token': session.token
            } : {})
        },
        ...(body === undefined ? {} : {
            body: JSON.stringify(body)
        })
    });
    if (!response.ok) {
        let message = tr("Error ") + response.status;
        try {
            const payload = await response.json();
            message = payload.error?.message || message;
        } catch {}
        throw new Error(message);
    }
    return kind === 'blob' ? response.blob() : response.json();
}

function show(name) {
    step = name;
    for (const name of STEPS) {
        $('step-' + name).hidden = name !== step;
    }
    for (const button of document.querySelectorAll('[data-step]')) {
        const active = button.dataset.step === step;
        button.classList.toggle('active', active);
        button.setAttribute('aria-current', active ? 'step' : 'false');
    }
    const i = STEPS.indexOf(step);
    $('prev-step').disabled = i === 0;
    $('next-step').disabled = i === STEPS.length - 1;
}

function editor(name, value) {
    $(name).value = value === undefined || value === null ? '' : JSON.stringify(value, null, 2);
    if (name === 'assessment') refreshFactList();
}

function parseEditor(name) {
    const text = $(name).value.trim();
    if (!text) return null;
    try {
        const value = JSON.parse(text);
        if (!value || Array.isArray(value) || typeof value !== 'object') throw new Error(tr("JSON object expected"));
        return value;
    } catch (error) {
        throw new Error(tr("Invalid JSON in “") + name + ' » : ' + error.message);
    }
}

function clearEditors() {
    for (const name of EDITORS) editor(name, null);
}

function drawSource() {
    if (typeof iafInterfaces === 'function') iafInterfaces({source, api, notify});
    if (source) {
        $('source-summary').textContent = source.name + (sourceIndex ? ' · SHA-256 ' + sourceIndex.source_sha256 : tr(" · ready to index"));
    } else {
        $('source-summary').textContent = tr("No document selected.");
    }
}

// w4-ui: what the intake did not read (preview keys `hidden` and `not_extracted`, plus slides without text).
// Text-only decks carry none of them: nothing is displayed.
const GAP_LABELS = {
    picture: () => tr("{count} picture(s)"),
    chart: () => tr("{count} chart(s)"),
    diagram: () => tr("{count} SmartArt diagram(s)"),
    embedded_object: () => tr("{count} embedded object(s)"),
    media: () => tr("{count} audio or video item(s)"),
    alt_text: () => tr("{count} alt text(s)"),
    speaker_notes: () => tr("speaker notes"),
    // v1.30 (PDF pages)
    inline_image: () => tr("{count} inline image(s)"),
    vector_drawing: () => tr("{count} vector drawing operation(s)"),
    undecoded_glyphs: () => tr("{count} glyph(s) that could not be decoded"),
    unreadable_stream: () => tr("{count} unreadable content stream(s)"),
    // v1.31 (other document types)
    hidden_slide: () => tr("hidden slide, not read"),
    hidden_sheet: () => tr("hidden sheet, not read"),
    hidden_row: () => tr("{count} hidden row(s)"),
    hidden_column: () => tr("{count} hidden column(s)"),
    formula_without_value: () => tr("{count} formula(s) without a stored value"),
    footnote: () => tr("{count} footnote(s)"),
    comment: () => tr("{count} comment(s)"),
    hidden_text: () => tr("{count} hidden text(s)"),
    hidden_content: () => tr("{count} hidden element(s)"),
    chart_or_object: () => tr("{count} chart(s) or object(s)"),
    shape: () => tr("{count} shape(s)"),
    shape_text: () => tr("{count} shape(s) with text"),
    drawing: () => tr("{count} drawing(s)"),
    canvas: () => tr("{count} canvas element(s)"),
    template: () => tr("{count} template(s)")
};

// v1.31: the unit kind of a source, from its name before indexing (the index then says it: unit_kind).
const UNIT_KIND_BY_EXTENSION = {
    pdf: 'page', pptx: 'slide', odp: 'slide', docx: 'section', odt: 'section', md: 'section', markdown: 'section',
    html: 'section', htm: 'section', txt: 'block', xlsx: 'sheet', ods: 'sheet', eml: 'part', msg: 'part'
};
let sourceDownload = null;
// source-links.js is loaded before this script on the page; these fallbacks keep the page usable without it.
const unitLabel = kind => (typeof iafUnitLabel === 'function' ? iafUnitLabel(kind) : String(kind || ''));
const documentNotes = answer => (typeof iafDocumentNotes === 'function' ? iafDocumentNotes(answer) : []);

function unitKey() {
    if (sourceIndex && sourceIndex.unit_kind) return sourceIndex.unit_kind;
    const match = /\.([a-z]+)$/i.exec((source && source.name) || '');
    return (match && UNIT_KIND_BY_EXTENSION[match[1].toLowerCase()]) || 'slide';
}

// v1.31: text that was extracted (and stays quotable) but is probably not visible on the slide
// (preview key `text_warnings: {kind: count}`).
const WARNING_LABELS = {
    text_off_slide: () => tr("outside the slide area"),
    text_hidden_shape: () => tr("in a hidden shape"),
    text_invisible_color: () => tr("no fill or background colour"),
    text_tiny_font: () => tr("font below 2 pt")
};

function slideWarnings(slide) {
    const kinds = slide.text_warnings && typeof slide.text_warnings === 'object' ? slide.text_warnings : {};
    const parts = Object.keys(kinds).sort().map(k => (WARNING_LABELS[k] ? WARNING_LABELS[k]() : k) + (kinds[k] > 1 ? ' x' + kinds[k] : ''));
    return parts.length ? [tr("text probably not visible: ") + parts.join(', ')] : [];
}

// v1.30: a PDF source is indexed by page; its evidence cites {page: N}.
function isPdfSource() {
    return !!(source && /\.pdf$/i.test(source.name || ''));
}

function indexUnits() {
    if (sourceIndex && Array.isArray(sourceIndex.units)) return sourceIndex.units;
    return sourceIndex ? (sourceIndex.type === 'pdf' ? sourceIndex.pages : sourceIndex.slides) || [] : [];
}

function gapLabel(kind, count) {
    const template = GAP_LABELS[kind];
    return template ? template().replace('{count}', String(count)) : kind + ' x' + count;
}

function slideGaps(slide) {
    const gaps = [];
    if (slide.hidden === true && !slide.kind) gaps.push(tr("hidden slide"));   // v1.31 units name their hidden kind themselves
    if (slide.likely_scanned === true) gaps.push(tr("likely scanned page"));
    const kinds = slide.not_extracted && typeof slide.not_extracted === 'object' ? slide.not_extracted : {};
    const parts = Object.keys(kinds).sort().map(k => gapLabel(k, kinds[k]));
    if (parts.length) gaps.push(tr("not read: ") + parts.join(', '));
    if (!String(slide.text || '').trim()) gaps.push(tr("no text"));
    return gaps;
}

function intakeGapsBox(slides) {
    const flagged = slides.filter(s => slideGaps(s).length);
    const notesHere = sourceIndex && Array.isArray(sourceIndex.units) ? documentNotes(sourceIndex) : [];
    const warned = slides.filter(s => slideWarnings(s).length);
    if (!flagged.length && !warned.length && !notesHere.length) return null;
    const box = element('div', undefined, 'hint warning intake-gaps');
    box.id = 'intake-gaps';
    box.setAttribute('role', 'note');
    box.append(element('strong', tr("Source content not read by the intake")));
    if (sourceIndex && Array.isArray(sourceIndex.units)) {
        box.append(element('p', tr("The intake reads the text of the document (sections, blocks, slides or sheets, with table cells). What is listed here was not read: pictures, hidden sheets or slides, hidden rows, formulas without a stored value, notes, comments, scripts, embedded objects. No quotation can be verified in it; check it in the document itself.")));
        box.append(element('p', tr("Units concerned: ") + flagged.map(s => unitLabel(s.kind) + ' ' + s.number).join(', ')));
        for (const note of documentNotes(sourceIndex)) box.append(element('p', note));
        return box;
    }
    if (sourceIndex && sourceIndex.type === 'pdf') {
        box.append(element('p', tr("The PDF intake reads the text the pages carry. Pictures, vector drawings, glyphs that cannot be decoded and pages without text (most often scanned pages: no OCR is performed) were not read: no quotation can be verified in them. Use Read visuals with the LLM below to have them read; each transcription must then be confirmed. Otherwise check these parts on the pages themselves.")));
        box.append(element('p', tr("Pages concerned: ") + flagged.map(s => s.number).join(', ')));
        if (Array.isArray(sourceIndex.active_content) && sourceIndex.active_content.length) {
            box.append(element('p', tr("Active content present in the PDF, never processed: ") + sourceIndex.active_content.join(', ')));
        }
        return box;
    }
    box.append(element('p', tr("The intake reads the text of slide shapes, groups and tables, and the data of charts. Pictures (including text inside images), charts without a data cache, SmartArt, embedded objects, alt text and speaker notes were not extracted: no quotation can be verified in them. The intake itself does not read images: use Read visuals with the LLM below to have them read; each transcription must then be confirmed. Otherwise check these parts visually on the slides themselves.")));
    if (flagged.length) box.append(element('p', tr("Slides concerned: ") + flagged.map(s => s.number).join(', ')));
    if (warned.length) {
        box.append(element('p', tr("Text probably not visible on the slide (outside the slide area, in a hidden shape, without fill or in its background colour, or in a near-zero font size) was extracted and stays quotable: check on the slide that it is meant to be part of the design. Slides: ") + warned.map(s => s.number).join(', ')));
    }
    if (flagged.some(s => s.hidden === true)) {
        box.append(element('p', tr("Hidden slides are extracted like visible ones; a quotation found there may describe a discarded option.")));
    }
    if (flagged.some(s => s.not_extracted && s.not_extracted.speaker_notes)) {
        box.append(element('p', tr("Speaker notes are not evidence text: a quotation taken from the notes is reported QUOTE_NOT_FOUND.")));
    }
    return box;
}

function drawIndex() {
    const root = $('source-index');
    root.replaceChildren();
    if (!sourceIndex) return;
    const pdf = sourceIndex.type === 'pdf';
    const generic = Array.isArray(sourceIndex.units);
    const units = indexUnits();
    root.append(element('div', generic ? units.length + ' × ' + unitLabel(sourceIndex.unit_kind) + ' · ' + sourceIndex.type.toUpperCase()
        + tr(" · text and table cells · pictures, hidden parts and active content not read")
        : pdf ? units.length + tr(" pages · page text only · pictures, drawings and scanned pages not read")
        : units.length + tr(" slides · text and chart data · other visual elements not verified"), 'hint'));
    const gapsBox = intakeGapsBox(units);
    if (gapsBox) root.append(gapsBox);
    // v1.32 (w10-mail): an email shows its header fields as data, then its units, then its attachments.
    const emailHeaders = typeof iafEmailHeaders === 'function' ? iafEmailHeaders(sourceIndex) : null;
    if (emailHeaders) root.append(emailHeaders);
    for (const slide of units) {
        const d = element('details');
        const title = slide.title && Array.isArray(sourceIndex.attachments) && typeof iafPartTitle === 'function' ? iafPartTitle(slide.title) : slide.title;
        const s = element('summary', generic ? unitLabel(slide.kind) + ' ' + slide.number + (title ? ' — ' + title : '')
            : (pdf ? tr("Page ") : tr("Slide ")) + slide.number);
        for (const gap of slideGaps(slide)) s.append(' ', element('span', gap, 'gap-badge'));
        for (const warning of slideWarnings(slide)) s.append(' ', element('span', warning, 'gap-badge text-warning'));
        const p = element('p', slide.text + (slide.truncated ? tr("\n[Text truncated for preview]") : ''));
        d.append(s, p);
        if (Array.isArray(slide.charts)) {
            for (const chart of slide.charts) d.append(element('p', tr("Chart data: ") + String(chart), 'hint'));
        }
        if (Array.isArray(slide.rows) && slide.rows.length) {
            // Sheets: rows as the spreadsheet numbers them; evidence may cite one row or one cell.
            const list = element('ol', undefined, 'sheet-rows');
            for (const row of slide.rows) list.append(element('li', tr("Row ") + row.row + ': ' + row.text));
            d.append(list);
            if (slide.row_count > slide.rows.length) d.append(element('p', tr("Rows shown: ") + slide.rows.length + ' / ' + slide.row_count, 'hint'));
        }
        root.append(d);
    }
    const attachments = typeof iafAttachmentList === 'function' ? iafAttachmentList(sourceIndex) : null;
    if (attachments) root.append(attachments);
    const key = unitKey();
    if ($('fact-row-field')) $('fact-row-field').hidden = key !== 'sheet' && key !== 'part';
    if ($('fact-attachment-field')) $('fact-attachment-field').hidden = key !== 'part';
    if ($('fact-unit-hint')) $('fact-unit-hint').textContent = tr("The number designates: ") + unitLabel(key);
}
async function encodeBundle(file) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result).split(',')[1]);
        reader.onerror = () => reject(new Error(tr("Unreadable archive")));
        reader.readAsDataURL(file);
    });
}
async function encodeFile(file) {
    if (file.size > 8 * 1024 * 1024) throw new Error(tr("PowerPoint larger than 8 MiB."));
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve({
            name: file.name,
            content_base64: String(reader.result).split(',')[1]
        });
        reader.onerror = () => reject(new Error(tr("Unreadable file")));
        reader.readAsDataURL(file);
    });
}

function reset() {
    source = null;
    sourceIndex = null;
    sourceDownload = null;
    caseId = null;
    resetProvenance();
    $('source-file').value = '';
    clearEditors();
    $('include-source').checked = false;
    $('result-summary').replaceChildren();
    $('result-summary').textContent = tr("Run a review to display the results.");
    $('report-switcher').replaceChildren();
    $('report-view').hidden = true;
    $('download-report').disabled = true;
    drawSource();
    drawIndex();
    show('source');
}
async function loadExample() {
    try {
        notify('');
        const e = await api('/api/review/example');
        reset();
        source = e.source;
        for (const field of EDITORS) editor(field, e[field]);
        drawSource();
        notify(tr("Fictional EDI case loaded, with rules and design details. Run the review to generate the deliverables."));
        show('source');
    } catch (err) {
        notify(err.message, true);
    }
}
async function indexSource() {
    try {
        if (!source) throw new Error(tr("Select a PowerPoint."));
        notify('');
        sourceIndex = await api('/api/review/preview', source);
        drawSource();
        drawIndex();
        if (Array.isArray(sourceIndex.units)) {
            notify(sourceIndex.units.length + ' × ' + unitLabel(sourceIndex.unit_kind) + tr(" indexed. No business fact was inferred."));
        } else if (sourceIndex.type === 'pdf') {
            const unread = sourceIndex.pages_without_text || [];
            notify(sourceIndex.pages.length + tr(" pages indexed. No business fact was inferred.") +
                (unread.length ? tr(" Pages without extractable text (not read): ") + unread.join(', ') + '.' : ''));
        } else {
            notify(sourceIndex.slides.length + tr(" slides indexed. No business fact was inferred."));
        }
    } catch (err) {
        notify(err.message, true);
    }
}
async function makeDraft() {
    try {
        if (!source) throw new Error(tr("Select a document."));
        if (!sourceIndex) await indexSource();
        const name = source.name.replace(/[^a-zA-Z0-9_-]/g, '-').slice(0, 45);
        editor('assessment', {
            schema: 'architecture-assessment/0.1',
            id: 'review-' + name,
            title: tr("Review of ") + source.name,
            classification: 'internal',
            source_sha256: sourceIndex.source_sha256,
            claims: [],
            controls: [],
            reconciliations: [],
            notes: tr("Empty draft. Add sourced facts and controls before any decision.")
        });
        show('assessment');
        notify(tr("Empty assessment created. No control or architectural judgement is present yet."));
    } catch (err) {
        notify(err.message, true);
    }
}

function field(id) {
    return $(id).value.trim();
}

function validId(value, label) {
    if (!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,95}$/.test(value)) throw new Error(tr("Invalid identifier: ") + label);
    return value;
}

function assessmentForEditing() {
    const a = parseEditor('assessment');
    if (!a) throw new Error(tr("Create a review assessment after indexing the PowerPoint."));
    if (!Array.isArray(a.claims) || !Array.isArray(a.controls)) throw new Error(tr("Invalid evaluation assessment."));
    return a;
}

function nextId(rows, prefix) {
    let n = 1;
    while (rows.some(item => item.id === prefix + '-' + String(n).padStart(2, '0'))) n++;
    return prefix + '-' + String(n).padStart(2, '0');
}

function refreshFactList() {
    const select = $('control-fact');
    const prev = select.value;
    select.replaceChildren();
    const a = parseEditor('assessment');
    for (const c of a?.claims || []) {
        const option = element('option', c.id + ' · ' + c.attribute);
        option.value = c.id;
        select.append(option);
    }
    if (!select.options.length) {
        const empty = element('option', tr("Create a fact first"));
        empty.value = '';
        select.append(empty);
    } else {
        select.value = (a.claims || []).some(c => c.id === prev) ? prev : select.options[0].value;
    }
}

function addFact() {
    try {
        const a = assessmentForEditing();
        const scope = {
            phase: validId(field('fact-phase'), 'phase'),
            flow: validId(field('fact-flow'), tr("flow")),
            boundary: validId(field('fact-boundary'), tr("boundary"))
        };
        if (field('fact-country')) scope.country = validId(field('fact-country'), tr("country"));
        const quote = field('fact-quote'),
            value = field('fact-value'),
            slide = Number(field('fact-slide'));
        if (!quote || quote.length < 3 || !value || !Number.isSafeInteger(slide) || slide < 1) throw new Error(tr("Give the slide, the exact quotation and the value."));
        let key = unitKey();
        let evidence = {[key]: slide, kind: 'text', quote};
        // v1.32 (w10-mail): a unit of an email attachment, cited with its number and the attachment's own unit kind.
        const attached = key === 'part' && $('fact-attachment') ? $('fact-attachment').value.trim() : '';
        if (attached) {
            if (!/^[1-9][0-9]{0,3}(\.[1-9][0-9]{0,3})?$/.test(attached)) throw new Error(tr("Give an attachment number (2), or 2.1 for an attachment of an attached email."));
            const path = attached.split('.').map(Number);
            const row = typeof iafAttachmentAt === 'function' ? iafAttachmentAt(sourceIndex, path) : null;
            if (!row) throw new Error(tr("Index the email first: this attachment is not in its index."));
            if (row.status !== 'READ' || !row.unit_kind) throw new Error(tr("This attachment was not read by the intake: no quotation can be verified in it."));
            key = row.unit_kind;
            evidence = {attachment: path.length === 1 ? path[0] : path, [key]: slide, kind: 'text', quote};
        }
        const narrow = key === 'sheet' && $('fact-row') ? $('fact-row').value.trim().toUpperCase() : '';
        if (narrow) {
            if (/^[1-9][0-9]{0,6}$/.test(narrow)) evidence.row = Number(narrow);
            else if (/^[A-Z]{1,3}[1-9][0-9]{0,6}$/.test(narrow)) evidence.cell = narrow;
            else throw new Error(tr("Give a row number (5) or a cell reference (B5)."));
        }
        a.claims.push({
            id: nextId(a.claims, 'FACT'),
            subject: validId(field('fact-subject'), tr("object")),
            attribute: validId(field('fact-attribute'), tr("property")),
            scope,
            value,
            evidence: [evidence]
        });
        editor('assessment', a);
        refreshFactList();
        notify(tr("Fact added to the draft. Its presence in the document will be checked during the review."));
    } catch (err) {
        notify(err.message, true);
    }
}

function addControl() {
    try {
        const a = assessmentForEditing();
        const claim = a.claims.find(x => x.id === $('control-fact').value);
        if (!claim) throw new Error(tr("Choose a fact to check."));
        const keys = ['control-title', 'control-owner', 'control-question', 'reference-title', 'reference-authors', 'reference-url', 'reference-locator', 'reference-version', 'reference-interpretation', 'reference-limit'];
        if (keys.some(k => !field(k))) throw new Error(tr("Complete the questions, ownership, source and its limits."));
        if (!field('reference-url').startsWith('https://')) throw new Error(tr("The reference must have an HTTPS URL."));
        const reference = {
            title: field('reference-title'),
            authors: field('reference-authors').split(',').map(x => x.trim()).filter(Boolean),
            url: field('reference-url'),
            locator: field('reference-locator'),
            source_version: field('reference-version'),
            checked_on: null,
            access_status: 'not-rechecked',
            relationship: $('reference-relationship').value,
            interpretation: field('reference-interpretation'),
            reuse_limit: field('reference-limit')
        };
        a.controls.push({
            id: nextId(a.controls, 'CTRL'),
            title: field('control-title'),
            priority: $('control-priority').value,
            owner: field('control-owner'),
            question: field('control-question'),
            required_facts: [{
                subject: claim.subject,
                attribute: claim.attribute,
                scope: claim.scope
            }],
            references: [reference]
        });
        editor('assessment', a);
        notify(tr("Control added. The reference is not presumed validated by the organisation."));
    } catch (err) {
        notify(err.message, true);
    }
}

function inputs() {
    if (!source) throw new Error(tr("Select a PowerPoint."));
    const assessment = parseEditor('assessment');
    if (!assessment) throw new Error(tr("The document assessment is required."));
    const data = {
        source,
        assessment
    };
    for (const field of EDITORS) {
        if (field === 'assessment') continue;
        const value = parseEditor(field);
        if (value !== null) data[field] = value;
    }
    if ($('style').value) data.style = $('style').value;
    // Only keep LLM provenance for items still present in the assessment (the user may have removed some).
    const present = new Set([...assessment.claims.map(c => 'claim:' + c.id), ...assessment.controls.map(c => 'control:' + c.id)]);
    data.studio_provenance = {
        repin_changes: provenance.repin_changes.slice(),
        llm_applied: provenance.llm_applied.filter(a => present.has(a.kind + ':' + a.id))
    };
    if (llmCalls.length) data.llm_calls = llmCalls.slice();
    // v1.31: a source imported from a link: the server checks its download record against these bytes.
    if (sourceDownload && sourceDownload.name === source.name) data.source_download = sourceDownload.download_id;
    return data;
}
let assistRequest = null,
    assistProposals = null,
    assistImages = null,
    assistPromptBytes = 0,
    callOptions = null;
// v1.30: identifiers of the model calls this page asked the server to make (iaf app --allow-llm-calls);
// the server records their provenance in the review it creates.
const llmCalls = [];
// Studio provenance (v1.19.1): what this page did to the inputs — recomputed pins and
// LLM-origin items — so the server records it in the case metadata and the reports.
const provenance = {
    repin_changes: [],
    llm_applied: []
};

function resetProvenance() {
    provenance.repin_changes.length = 0;
    provenance.llm_applied.length = 0;
    llmCalls.length = 0;
}
async function loadStyles() {
    try {
        const answer = await api('/api/review/styles');
        const select = $('style');
        for (const s of answer.styles) {
            const o = element('option', s.id + ' · ' + s.reference_controls + tr(" reference controls"));
            o.value = s.id;
            select.append(o);
        }
        select.onchange = () => {
            $('style-summary').textContent = select.value ? tr("The style’s reference controls will be compared with the dossier (CONTROL_NOT_ADDRESSED = question not asked, neither violation nor compliance).") : '';
        };
    } catch (err) {
        notify(err.message, true);
    }
}
async function assistPrepare(op) {
    try {
        notify('');
        const payload = {
            op,
            style: $('style').value || null
        };
        const a = parseEditor('assessment');
        const classification = a?.classification || 'internal';
        $('assist-classification').textContent = classification;
        payload.redact = $('assist-redact').value.split('\n').map(x => x.trim()).filter(Boolean);
        if (op === 'extract') {
            if (!source) throw new Error(tr("Select a PowerPoint."));
            payload.source = source;
            payload.classification = classification;
            if (classification === 'restricted') {
                if (!confirm(tr("RESTRICTED document: its full text (slides and notes) will be placed in the prompt. Do you confirm that the target LLM tool is authorised for this classification?"))) return;
                payload.acknowledge_restricted = true;
            }
            // v1.29: the model may also read the visuals; images cannot be redacted.
            const visuals = $('assist-visuals').value;
            if (visuals !== 'none') {
                payload.visuals = visuals;
                if (payload.redact.length && classification !== 'synthetic') {
                    if (!confirm(tr("Redaction does not apply to images: the pictures and rendered slides leave unredacted. Do you confirm that the target LLM tool is authorised to see them for this classification?"))) return;
                    payload.allow_unredacted_visuals = true;
                }
            }
        } else {
            if (!a) throw new Error(tr("Create an evaluation assessment first."));
            payload.assessment = a;
            const pack = parseEditor('organization_pack');
            if (pack) payload.organization_pack = pack;
            // ADR-037: ticking "Search by meaning" is the consent for this call (see the hint under the toggle).
            if (op === 'challenge' && !$('assist-semantic-box').hidden && $('assist-semantic').checked) payload.semantic = true;
        }
        const answer = await api('/api/review/assist/prepare', payload);
        assistRequest = answer.request;
        assistProposals = null;
        $('assist-prompt').value = answer.prompt;
        $('assist-response').value = '';
        $('assist-result').hidden = true;
        drawAssistVisuals(answer.visuals || null);
        drawVisualClaims(null);
        assistImages = answer.visuals ? answer.visuals.images.map(i => ({
            id: i.id,
            content_base64: i.content_base64
        })) : null;
        assistPromptBytes = typeof TextEncoder !== 'undefined' ? new TextEncoder().encode(answer.prompt).length : answer.prompt.length;
        $('assist-call-consent').checked = false;
        $('assist-call-unredacted').checked = false;
        drawCallTarget();
        // T-B05: show injection-like phrasings found in the untrusted data before the prompt is copied.
        const scan = answer.untrusted_content_scan || {hits: [], hit_count: 0};
        const box = $('assist-injection');
        box.hidden = !scan.hit_count;
        box.textContent = scan.hit_count
            ? '⚠ ' + scan.hit_count + tr(" phrasing(s) resembling a prompt injection found in the data: ")
              + scan.hits.slice(0, 5).map(h => h.pattern + ' (' + h.path + ') « ' + h.excerpt + ' »').join(' ; ')
              + (scan.hit_count > 5 ? ' ; …' : '') + tr(". Signal only: reread the source; the model response is still checked by IAF.")
            : '';
        $('assist-apply').disabled = true;
        $('assist-panel').open = true;
        const retrieval = answer.request.knowledge_retrieval;
        notify(retrieval
            ? tr("Prepared prompt (") + op + ', SHA ' + answer.request_sha256.slice(0, 12) + tr("…). Knowledge retrieved by keywords and by meaning (reciprocal rank fusion, k=60); no model was called, paste the model response below.")
            : tr("Prepared prompt (") + op + ', SHA ' + answer.request_sha256.slice(0, 12) + tr("…). No network call made; paste the model response below."));
    } catch (err) {
        notify(err.message, true);
    }
}
async function assistValidate() {
    try {
        if (!assistRequest) throw new Error(tr("Prepare a prompt first."));
        const text = $('assist-response').value.trim();
        if (!text) throw new Error(tr("Paste the model JSON response."));
        const answer = await api('/api/review/assist/import', {
            request: assistRequest,
            response: text
        });
        assistProposals = answer;
        $('assist-result').textContent = answer.markdown;
        $('assist-result').hidden = false;
        $('assist-apply').disabled = false;
        drawVisualClaims(answer.proposals.visual_claims || null);
        notify(tr("Response validated: proposals displayed. Nothing was added to the dossier."));
    } catch (err) {
        notify(err.message, true);
    }
}

// ---- v1.29 (w6-vision): LLM reading of visuals. The images are handed to the user with the prompt
// (this page makes no network call); claims read in images wait for a per-claim transcription confirmation.
const visualUrls = [];

function kib(bytes) {
    return (bytes / 1024).toFixed(1) + ' KiB';
}

function visualLocation(evidence) {
    for (const key of ['slide', 'section', 'page']) {
        if (evidence[key] !== undefined) return tr(key) + ' ' + evidence[key];
    }
    return '—';
}

function base64Blob(encoded, type) {
    const raw = atob(encoded);
    const bytes = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
    return new Blob([bytes], {
        type
    });
}

async function loadVisualCapabilities() {
    try {
        const caps = await api('/api/review/assist/visuals');
        const option = $('assist-visuals').querySelector('option[value="rendered"]');
        if (!caps.render_available && option) {
            option.disabled = true;
            option.textContent = tr("Rendered slides (LibreOffice not found on this computer)");
        }
    } catch (err) {
        notify(err.message, true);
    }
}

function drawAssistVisuals(visuals) {
    for (const url of visualUrls.splice(0)) URL.revokeObjectURL(url);
    const box = $('assist-visuals-box');
    const list = $('assist-visuals-files');
    list.replaceChildren();
    box.hidden = !visuals;
    if (!visuals) return;
    $('assist-visuals-summary').textContent = tr("Images that will leave the machine when you attach them to your LLM tool: ") +
        visuals.image_count + ' (' + kib(visuals.total_bytes) + '). ' +
        tr("Attach exactly these files with the prompt; each is pinned by its SHA-256 in the request. Public tools: synthetic documents only; internal or restricted documents: only a private endpoint authorised for that classification. Redaction does not apply to images.") +
        (visuals.not_sent.length ? ' ' + tr("Not sent: ") + visuals.not_sent.map(r => visualLocation(r.location) + ' ' + r.reason).join(', ') + '.' : '') +
        (visuals.render.status !== 'RENDERED' && visuals.mode === 'rendered' ? ' ' + tr("Rendering: ") + visuals.render.status + '.' : '');
    for (const image of visuals.images) {
        const item = element('li');
        const link = element('a', image.file_name);
        const url = URL.createObjectURL(base64Blob(image.content_base64, image.media_type));
        visualUrls.push(url);
        link.href = url;
        link.download = image.file_name;
        item.append(link, document.createTextNode(' · ' + tr(image.location_kind) + ' ' + image.locations.join(', ') + ' · ' + kib(image.bytes) +
            ' · SHA ' + image.sha256.slice(0, 12) + '…' + (image.alt_text && image.alt_text.length ? ' · ' + tr("alt text: ") + image.alt_text.join(' / ') : '')));
        list.append(item);
    }
}

function drawVisualClaims(claims) {
    const list = $('assist-visual-list');
    list.replaceChildren();
    $('assist-visual-claims').hidden = !claims;
    if (!claims) return;
    if (!claims.length) list.append(element('li', tr("No claim read in the images.")));
    for (const claim of claims) {
        const evidence = claim.evidence[0];
        const item = element('li', '', 'visual-claim');
        item.append(element('strong', claim.id + ' · ' + claim.subject + '.' + claim.attribute + ' = ' + claim.value),
            document.createTextNode(' · ' + evidence.image + ' · ' + visualLocation(evidence) + ' · ' + claim.quote_status +
                (claim.value_check === 'VALUE_NOT_IN_TRANSCRIPTION' ? ' · ' + tr("value absent from the transcription") : '')),
            element('blockquote', evidence.transcription));
        const button = element('button', tr("Confirm transcription"), 'outline');
        button.type = 'button';
        button.dataset.claim = claim.id;
        button.onclick = () => confirmVisualClaim(claim, button);
        item.append(button);
        list.append(item);
    }
}

function confirmVisualClaim(claim, button) {
    try {
        const evidence = claim.evidence[0];
        const wanted = unitKey();
        const key = (wanted === 'slide' || wanted === 'page')
            ? (evidence.slide !== undefined ? 'slide' : (evidence.page !== undefined && isPdfSource() ? 'page' : null))
            : (evidence[wanted] !== undefined ? wanted : null);
        if (!key) throw new Error(tr("Only claims located on a slide can be added to a PowerPoint assessment."));
        if (!confirm(tr("Confirm that you checked this transcription against the image yourself: ") + evidence.transcription)) return;
        const a = assessmentForEditing();
        if (a.claims.some(x => x.id === claim.id)) throw new Error(tr("A claim with this identifier already exists in the draft."));
        a.claims.push({
            id: claim.id,
            subject: claim.subject,
            attribute: claim.attribute,
            scope: claim.scope,
            value: claim.value,
            evidence: [{
                [key]: evidence[key],
                kind: 'visual'
            }]
        });
        provenance.llm_applied.push({
            kind: 'claim',
            id: claim.id,
            operation: 'extract',
            request_sha256: assistProposals.proposals.request_sha256,
            image_sha256: evidence.image_sha256
        });
        editor('assessment', a);
        refreshFactList();
        button.disabled = true;
        button.textContent = tr("Transcription confirmed");
        notify(tr("Claim added as visual evidence (the evidence review reports VISUAL_REVIEW_REQUIRED); its origin (model, image SHA-256) will be recorded in the dossier."));
    } catch (err) {
        notify(err.message, true);
    }
}

function assistApply() {
    try {
        if (!assistProposals) throw new Error(tr("Validate a response first."));
        const a = assessmentForEditing();
        const p = assistProposals.proposals;
        let added = 0;
        const requestSha = p.request_sha256;
        const operation = assistRequest ? assistRequest.operation : 'extract';
        let unsupported = 0;
        if (p.accepted_claims) {
            for (const c of p.accepted_claims) {
                if (a.claims.some(x => x.id === c.id)) continue;
                a.claims.push({
                    id: c.id,
                    subject: c.subject,
                    attribute: c.attribute,
                    scope: c.scope,
                    value: c.value,
                    evidence: c.evidence
                });
                provenance.llm_applied.push({ kind: 'claim', id: c.id, operation, request_sha256: requestSha });
                if (c.value_check === 'VALUE_NOT_IN_QUOTE') unsupported++;
                added++;
            }
        }
        if (assistProposals.controls_draft) {
            for (const c of assistProposals.controls_draft.controls) {
                if (a.controls.some(x => x.id === c.id)) continue;
                a.controls.push(c);
                provenance.llm_applied.push({ kind: 'control', id: c.id, operation, request_sha256: requestSha });
                added++;
            }
        }
        editor('assessment', a);
        refreshFactList();
        notify(added + tr(" proposal(s) added to the draft as declarations to qualify; their origin (model) will be recorded in the dossier.") +
            (unsupported ? tr(" Warning: ") + unsupported + tr(" claim(s) have a quotation that does not contain the proposed value — check against the slide.") : '') +
            tr(" Subject, scope and owner of the proposed controls remain to be completed."));
    } catch (err) {
        notify(err.message, true);
    }
}
// ---- v1.30 (w8-llmpdf): optional model call made by the local server. Shown only when the application was
// started with --allow-llm-calls. The page sends the prepared request and an explicit consent for this call;
// credentials stay in the server environment. The answer goes through the same validation as a pasted response.
function selectedProvider() {
    if (!callOptions || !callOptions.enabled) return null;
    return callOptions.providers.find(p => p.id === $('assist-call-provider').value) || null;
}

function drawCallTarget() {
    const box = $('assist-call-box');
    if (!callOptions || !callOptions.enabled) {
        box.hidden = true;
        return;
    }
    box.hidden = false;
    const provider = selectedProvider();
    const target = $('assist-call-target');
    const visual = !!(assistRequest && assistRequest.visuals);
    $('assist-call-unredacted-row').hidden = !(visual && assistRequest.visuals.unredacted_images_acknowledged === true);
    let ready = false;
    if (!assistRequest) {
        target.textContent = tr("Prepare a prompt first: the call sends exactly the prepared request.");
    } else if (!provider) {
        target.textContent = tr("Choose a provider.");
    } else if (!provider.configured) {
        target.textContent = provider.id + ': ' + tr("not configured on the server (endpoint or credential missing from its environment).");
    } else {
        const cls = assistRequest.classification;
        const images = visual ? assistRequest.visuals.image_count : 0;
        const bytes = visual ? assistRequest.visuals.total_bytes : 0;
        let text = tr("Will receive this request: ") + provider.endpoint_host + ' (' + provider.id + ', ' +
            (provider.kind === 'public' ? tr("public provider") : tr("private endpoint")) + '). ' +
            tr("Classification: ") + cls + ' · ' + tr("prompt: ") + kib(assistPromptBytes) + ' · ' +
            tr("images: ") + images + (images ? ' (' + kib(bytes) + ', ' + tr("not redacted") + ')' : '') + '.';
        if (provider.kind === 'public' && cls !== 'synthetic') {
            text += ' ' + tr("Public providers accept synthetic documents only: this call would be refused.");
        } else {
            ready = true;
        }
        target.textContent = text;
    }
    const needsUnredacted = !$('assist-call-unredacted-row').hidden;
    $('assist-call').disabled = !(ready && field('assist-call-model') && $('assist-call-consent').checked &&
        (!needsUnredacted || $('assist-call-unredacted').checked));
}

// ---- ADR-037 (w9-semantic): optional search by meaning for the knowledge retrieved by "missing controls".
function semanticTransferText(embedder) {
    if (embedder.transfer === 'none') return tr("Test embedder (character trigrams): lexical, not semantic. The query stays on this computer.");
    if (embedder.transfer === 'loopback') return tr("Local model on this computer: the query does not leave the machine.");
    if (embedder.transfer === 'private') return tr("The query (the dossier's controls) leaves the machine only for the private embedding endpoint ") + (embedder.endpoint_host || '—') + tr(", never for a public provider.");
    return tr("Public embedding provider: synthetic dossiers only; the query leaves the machine.");
}

async function loadSemanticOptions() {
    try {
        const info = await api('/api/review/assist/semantic');
        if (!info.available) return;
        const embedder = info.embedder;
        let text = tr("Missing controls: knowledge is also ranked by meaning, fused with the keyword ranking; exact keyword hits are kept. Embedder: ") + embedder.name + ' · ' + tr("model: ") + embedder.model + '. ' + semanticTransferText(embedder);
        if (info.index_status !== 'FRESH') text += ' ' + tr("Index out of date: ") + (info.stale + info.missing + info.orphan) + tr(" entries changed since it was built are not used by meaning (keyword search still finds them).");
        $('assist-semantic-info').textContent = text;
        $('assist-semantic-box').hidden = false;
    } catch (err) {
        notify(err.message, true);
    }
}

async function loadCallOptions() {
    try {
        callOptions = await api('/api/review/assist/call-options');
        if (!callOptions.enabled) return;
        const select = $('assist-call-provider');
        select.replaceChildren();
        for (const p of callOptions.providers) {
            const option = element('option', p.id + ' · ' + (p.endpoint_host || tr("no endpoint configured")) + ' · ' +
                (p.kind === 'public' ? tr("synthetic documents only") : tr("internal or restricted allowed")) +
                (p.configured ? '' : ' · ' + tr("not configured")));
            option.value = p.id;
            option.disabled = !p.configured;
            select.append(option);
        }
        const first = callOptions.providers.find(p => p.configured);
        if (first) select.value = first.id;
        for (const id of ['assist-call-provider', 'assist-call-model', 'assist-call-consent', 'assist-call-unredacted']) {
            $(id).addEventListener(id === 'assist-call-model' ? 'input' : 'change', drawCallTarget);
        }
        drawCallTarget();
    } catch (err) {
        notify(err.message, true);
    }
}

async function assistCall() {
    const button = $('assist-call');
    try {
        if (!assistRequest) throw new Error(tr("Prepare a prompt first."));
        const provider = selectedProvider();
        if (!provider || !provider.configured) throw new Error(tr("Choose a provider."));
        if (!$('assist-call-consent').checked) throw new Error(tr("Consent is required for each call."));
        const payload = {
            request: assistRequest,
            provider: provider.id,
            model: field('assist-call-model'),
            allow_external: provider.kind === 'public',
            allow_private: provider.kind === 'private'
        };
        if (assistRequest.visuals) {
            payload.images = assistImages || [];
            if (assistRequest.visuals.unredacted_images_acknowledged === true) payload.allow_unredacted_visuals = $('assist-call-unredacted').checked;
        }
        button.disabled = true;
        notify(tr("Calling the model from the local server…"));
        const answer = await api('/api/review/assist/call', payload);
        llmCalls.push(answer.call_id);
        assistProposals = answer;
        $('assist-response').value = JSON.stringify(answer.response, null, 2);
        $('assist-result').textContent = answer.markdown;
        $('assist-result').hidden = false;
        $('assist-apply').disabled = false;
        drawVisualClaims(answer.proposals.visual_claims || null);
        notify(tr("Model response received from ") + answer.call_provenance.endpoint_host + ' (' + answer.call_id +
            tr(") and validated: proposals displayed. Nothing was added to the dossier; the call is recorded in the audit log and will be recorded in the review."));
    } catch (err) {
        notify(err.message, true);
    } finally {
        // Consent is given for one call only.
        $('assist-call-consent').checked = false;
        $('assist-call-unredacted').checked = false;
        drawCallTarget();
    }
}

// v1.27 (T-E03): starter briefs from the versioned catalogue fill the skeleton brief; nothing else is set.
async function loadStarterBriefs() {
    const select = $('skeleton-starter');
    if (!select) return;
    try {
        const catalog = await api('/api/brief-catalog');
        for (const entry of catalog.entries) {
            const option = element('option', entry.title + ' · v' + entry.version);
            option.value = entry.id;
            select.append(option);
        }
        select.onchange = () => {
            const entry = catalog.entries.find(e => e.id === select.value);
            if (!entry) return;
            $('skeleton-brief').value = JSON.stringify(entry.brief, null, 2);
            $('skeleton-starter-note').textContent = tr("Starter brief copied; it structures the need only. ")
                + (entry.review_style ? tr("Closest review style: ") + entry.review_style + tr(" (declare it yourself in the Source step).") : tr("No review style matches this topology: declare the closest one yourself."))
                + tr(" Open questions: ") + entry.brief.unknowns.length + '.';
        };
    } catch (err) {
        $('skeleton-starter-note').textContent = tr("Starter catalogue unavailable: ") + err.message;
    }
}
async function makeSkeleton() {
    try {
        const style = $('style').value;
        if (!style) throw new Error(tr("Declare an integration style first (Source step)."));
        const a = assessmentForEditing();
        const text = $('skeleton-brief').value.trim();
        if (!text) throw new Error(tr("Paste a design-brief/0.1."));
        const brief = JSON.parse(text);
        const answer = await api('/api/review/skeleton', {
            style,
            brief,
            assessment: a,
            id: 'decision-' + (a.id || 'review'),
            title: 'Alternatives — ' + (a.title || tr("review"))
        });
        editor('decision', answer.decision);
        notify(tr("Skeleton generated: ") + answer.decision.options.criteria.length + tr(" criterion(s) linked to your controls, ") + answer.decision.options.alternatives.length + tr(" candidates not scored") + (answer.dropped_criteria.length ? tr("; criteria without a covering control, excluded: ") + answer.dropped_criteria.join(', ') : '') + tr(". Complete the links and evidence before the review."));
    } catch (err) {
        notify(err.message, true);
    }
}
async function repinInputs() {
    try {
        const data = {};
        if (source) data.source = source;
        for (const field of EDITORS) {
            if (field === 'organization_sources') continue;
            const value = parseEditor(field);
            if (value !== null) data[field] = value;
        }
        if (!data.assessment || !data.decision) throw new Error(tr("The assessment and the alternatives dossier are required to recompute the fingerprints."));
        let answer;
        try {
            answer = await api('/api/review/repin', data);
        } catch (err) {
            if (!/REPIN_SOURCE_MISMATCH|differs from assessment.source_sha256/.test(err.message)) throw err;
            if (!confirm(tr("The loaded PowerPoint is not the one pinned by the assessment (different source_sha256). Recomputing the document fingerprint amounts to declaring this new file as the source under review. Confirm?"))) return;
            data.allow_source_repin = true;
            answer = await api('/api/review/repin', data);
        }
        for (const [key, value] of Object.entries(answer.inputs)) editor(key, value);
        for (const change of answer.changes) provenance.repin_changes.push(change);
        notify(answer.changes.length + tr(" fingerprint(s) recomputed; the recomputation will be recorded in the dossier (pin_mode STUDIO_REPINNED). No approval or validation follows from it."));
    } catch (err) {
        notify(err.message, true);
    }
}
async function runReview() {
    const button = $('run-review');
    button.disabled = true;
    button.textContent = tr("Analysis in progress…");
    try {
        const data = inputs();
        notify('');
        const metadata = await api('/api/review/cases', data);
        caseId = metadata.id;
        await refreshCases();
        await readCase(metadata.id);
        notify(tr("Review saved locally. Status ") + metadata.status + tr("; human approval not recorded."));
    } catch (err) {
        notify(err.message, true);
    } finally {
        button.disabled = false;
        button.textContent = tr("Run the review");
    }
}
async function refreshCases() {
    try {
        const answer = await api('/api/review/cases');
        const root = $('saved-cases');
        root.replaceChildren();
        if (!answer.cases.length) {
            root.append(element('p', tr("No saved review."), 'hint'));
            return;
        }
        for (const meta of answer.cases) {
            const row = element('div', undefined, 'case-row');
            const b = element('button', undefined, 'case');
            b.type = 'button';
            b.append(element('span', meta.title), element('small', meta.classification + ' · ' + meta.status + ' · ' + meta.created_at.slice(0, 10)));
            b.onclick = () => readCase(meta.id);
            const archive = element('button', tr("Archive"), 'outline small-action');
            archive.type = 'button';
            archive.dataset.archive = meta.id;
            archive.onclick = () => archiveCase(meta.id, meta.title);
            row.append(b, archive);
            root.append(row);
        }
    } catch (err) {
        notify(err.message, true);
    } finally {
        refreshArchivedCases();
    }
}
async function archiveCase(id, title) {
    try {
        if (!confirm(tr("Archive “") + title + tr("”? The review leaves the list but stays on this computer and can be restored."))) return;
        await api('/api/review/cases/' + id + '/archive', {confirmed: true});
        if (caseId === id) caseId = null;
        notify(tr("Review archived. You can restore it from “Archived reviews”."));
        await refreshCases();
    } catch (err) {
        notify(err.message, true);
    }
}
async function refreshArchivedCases() {
    try {
        const answer = await api('/api/review/archived');
        const root = $('archived-cases');
        root.replaceChildren();
        if (!answer.archived.length) {
            root.append(element('p', tr("No archived review."), 'hint'));
            return;
        }
        for (const item of answer.archived) {
            const row = element('div', undefined, 'case-row');
            const restore = element('button', tr("Restore"), 'outline small-action');
            restore.type = 'button';
            restore.dataset.restore = item.id;
            restore.onclick = async () => {
                try {
                    await api('/api/review/archived/' + item.id + '/restore', {confirmed: true});
                    notify(tr("Review restored."));
                    await refreshCases();
                } catch (err) {
                    notify(err.message, true);
                }
            };
            row.append(element('span', (item.title || item.id) + (item.archived_at ? ' · ' + item.archived_at.slice(0, 10) : '')), restore);
            root.append(row);
        }
    } catch (err) {
        notify(err.message, true);
    }
}

function stat(label, value) {
    const item = element('div', undefined, 'stat');
    item.append(element('span', label), element('strong', value === null || value === undefined ? '—' : value));
    return item;
}
async function readCase(id) {
    try {
        const data = await api('/api/review/cases/' + id);
        caseId = id;
        const m = data.metadata;
        const summary = $('result-summary');
        summary.replaceChildren(stat(tr("Status"), m.status), stat(tr("Option examined"), m.candidate || tr("Not defined")), stat(tr("Risks raised"), m.risks), stat(tr("HLD / DD gaps"), m.open_points),
            stat(tr("Fingerprints"), m.pin_mode === 'STUDIO_REPINNED' ? tr("Recomputed by the Studio (") + m.repinned_fields + ')' : tr("Supplied by the author")),
            stat(tr("LLM-derived items"), m.llm_applied_items || 0));
        const nav = $('report-switcher');
        nav.replaceChildren();
        const names = Object.keys(data.reports).sort((a, b) => {
            const ai = DEFAULT_REPORT.indexOf(a),
                bi = DEFAULT_REPORT.indexOf(b);
            return (ai === -1 ? 99 : ai) - (bi === -1 ? 99 : bi) || a.localeCompare(b);
        });
        let first = true;
        for (const name of names) {
            const button = element('button', name, first ? 'active' : '');
            button.type = 'button';
            button.onclick = () => {
                for (const item of nav.querySelectorAll('button')) item.classList.remove('active');
                button.classList.add('active');
                $('report-view').textContent = data.reports[name];
                $('report-view').hidden = false;
            };
            nav.append(button);
            if (first) {
                $('report-view').textContent = data.reports[name];
                $('report-view').hidden = false;
                first = false;
            }
        }
        $('download-report').disabled = false;
        show('results');
    } catch (err) {
        notify(err.message, true);
    }
}
async function exportCase() {
    try {
        if (!caseId) throw new Error(tr("No review to export."));
        const includeSource = $('include-source').checked;
        if (includeSource && !confirm(tr("The ZIP will contain the original PowerPoint, potentially confidential. Confirm this local export?"))) return;
        const zip = await api('/api/review/cases/' + caseId + '/export' + (includeSource ? '?include_source=1' : ''), undefined, 'blob');
        const url = URL.createObjectURL(zip),
            a = element('a');
        a.href = url;
        a.download = 'IAF-revue-' + caseId + '.zip';
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 10000);
        notify(tr("Review archive prepared on your computer."));
    } catch (err) {
        notify(err.message, true);
    }
}
async function init() {
    session = await api('/api/bootstrap');
    for (const b of document.querySelectorAll('[data-step]')) b.onclick = () => show(b.dataset.step);
    $('load-demo').onclick = loadExample;
    $('clear-review').onclick = () => {
        reset();
        notify(tr("New local dossier."));
    };
    $('index-source').onclick = indexSource;
    $('make-draft').onclick = makeDraft;
    $('assist-extract').onclick = () => assistPrepare('extract');
    $('assist-challenge').onclick = () => assistPrepare('challenge');
    $('assist-validate').onclick = assistValidate;
    $('assist-apply').onclick = assistApply;
    $('assist-call').onclick = assistCall;
    $('repin').onclick = repinInputs;
    $('make-skeleton').onclick = makeSkeleton;
    loadStyles();
    loadStarterBriefs();
    loadVisualCapabilities();
    loadCallOptions();
    loadSemanticOptions();
    $('run-review').onclick = runReview;
    $('download-report').onclick = exportCase;
    $('prev-step').onclick = () => show(STEPS[Math.max(0, STEPS.indexOf(step) - 1)]);
    $('next-step').onclick = () => show(STEPS[Math.min(STEPS.length - 1, STEPS.indexOf(step) + 1)]);
    $('source-file').onchange = async () => {
        const file = $('source-file').files[0];
        if (!file) return;
        try {
            const encoded = await encodeFile(file);
            reset();
            source = encoded;
            drawSource();
            notify(tr("Document loaded in memory. Index it, then add facts and controls."));
        } catch (err) {
            notify(err.message, true);
        }
    };
    $('bundle-import').onchange = async () => {
        const file = $('bundle-import').files[0];
        if (!file) return;
        try {
            if (file.size > 8 * 1024 * 1024) throw new Error(tr("Archive limited to 8 MiB."));
            const encoded = await encodeBundle(file);
            const data = await api('/api/review/import', {
                content_base64: encoded
            });
            reset();
            source = data.source;
            for (const field of EDITORS) editor(field, data[field]);
            drawSource();
            notify(tr("Dossier reimported in memory. Check the versions and click Run the review to re-evaluate it."));
        } catch (err) {
            notify(err.message, true);
        } finally {
            $('bundle-import').value = '';
        }
    };
    for (const importer of document.querySelectorAll('[data-import]')) importer.onchange = async () => {
        const file = importer.files[0];
        if (!file) return;
        try {
            if (file.size > 2 * 1024 * 1024) throw new Error(tr("JSON larger than 2 MiB."));
            const value = JSON.parse(await file.text());
            if (!value || Array.isArray(value) || typeof value !== 'object') throw new Error(tr("JSON object required"));
            editor(importer.dataset.import, value);
            notify(tr("JSON loaded into ") + importer.dataset.import+tr("; check versions and references."));
        } catch (err) {
            notify(err.message, true);
        } finally {
            importer.value = '';
        }
    };
    $('add-fact').onclick = addFact;
    $('add-control').onclick = addControl;
    $('assessment').addEventListener('change', () => {
        try {
            refreshFactList();
        } catch {}
    });
    reset();
    if (typeof iafLinkBox === 'function') iafLinkBox($('source-link'), {
        api,
        notify,
        onSource: async (downloaded, record) => {
            reset();
            source = downloaded;
            sourceDownload = record;
            drawSource();
            await indexSource();
        }
    });
    await refreshCases();
}
init().catch(err => notify(err.message, true));