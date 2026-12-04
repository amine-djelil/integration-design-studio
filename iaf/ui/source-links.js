'use strict';
// v1.31 (w9-formats): shared by the Studio (Design) and the review workbench (Review).
// - iafLinkBox: "Import from a link" (Confluence page or https URL), shown only when the person who started the
//   application enabled downloads (iaf app --allow-downloads). Each download needs its own consent naming the host
//   and the classification; the server downloads, the page never sees a credential. No HTML injection.
// - iafUnitLabel / iafDocumentNotes: unit kinds and what the intake did not read, as plain text.
const IAF_UNIT_LABELS = {
    slide: () => tr("Slide"),
    page: () => tr("Page"),
    section: () => tr("Section"),
    block: () => tr("Block"),
    sheet: () => tr("Sheet"),
    part: () => tr("Part"),                 // v1.32: email (1 headers, 2 body)
    attachment: () => tr("Attachment")      // v1.32: a unit of an email attachment adds its number
};

function iafUnitLabel(kind) {
    const label = IAF_UNIT_LABELS[kind];
    return label ? label() : String(kind || '');
}

function iafNode(tag, text, className) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = String(text);
    if (className) node.className = className;
    return node;
}

// Plain-text notes for a document answer: encoding fallback, document-level gaps, active content.
function iafDocumentNotes(answer) {
    const notes = [];
    if (!answer) return notes;
    if (answer.encoding === 'cp1252') notes.push(tr("The text is not UTF-8: it was read as Windows-1252. Check the accented characters."));
    const documentGaps = answer.document_gaps || answer.document_not_read;
    if (documentGaps && typeof documentGaps === 'object' && Object.keys(documentGaps).length) {
        notes.push(tr("Not read in the whole document: ") + Object.keys(documentGaps).sort().map(k => k + (documentGaps[k] > 1 ? ' x' + documentGaps[k] : '')).join(', '));
    }
    if (Array.isArray(answer.active_content) && answer.active_content.length) {
        notes.push(tr("Active content present, never executed nor read: ") + answer.active_content.join(', '));
    }
    if (Array.isArray(answer.not_read) && answer.not_read.length) {
        notes.push(tr("Units with content not read: ") + answer.not_read.map(row => {
            return iafLocationText(row.location) + ' (' + Object.keys(row.not_extracted || {}).sort().join(', ') + ')';
        }).join('; '));
    }
    if (answer.type === 'eml' || answer.type === 'msg') {
        notes.push(tr("Email message: the header fields are document data (they follow the classification of the dossier); Bcc is never shown; remote pictures are not fetched; signatures are not verified."));
    }
    return notes;
}

// ---------------------------------------------------------------- v1.32 (w10-mail): email messages
// A location may cite a unit of an email attachment: {attachment: 2, page: 3} or {attachment: [2, 1], part: 2}.
function iafLocationText(location) {
    const loc = location || {};
    const parts = [];
    if (loc.attachment !== undefined) parts.push(iafUnitLabel('attachment') + ' ' + [].concat(loc.attachment).join('.'));
    const kind = Object.keys(loc).find(k => k !== 'attachment' && k !== 'row' && k !== 'cell');
    if (kind) parts.push(iafUnitLabel(kind) + ' ' + loc[kind]);
    return parts.join(', ');
}

const IAF_PART_TITLES = {Headers: () => tr("Headers"), Body: () => tr("Body")};
function iafPartTitle(title) {
    return IAF_PART_TITLES[title] ? IAF_PART_TITLES[title]() : title;
}

const IAF_ATTACHMENT_REASONS = {
    PICTURE: () => tr("picture: not text (a visual candidate for an LLM reading)"),
    DEPTH_LIMIT: () => tr("attachment nested too deeply"),
    SIZE_LIMIT: () => tr("attachment too large"),
    UNIT_LIMIT: () => tr("too many units in the attachments"),
    TYPE_MISMATCH: () => tr("its content does not match its name"),
    UNSUPPORTED_TYPE: () => tr("type not supported"),
    LEGACY_OFFICE: () => tr("legacy binary Office file"),
    EMPTY: () => tr("empty"),
    OLE_OBJECT: () => tr("embedded OLE object"),
    BY_REFERENCE: () => tr("attached by reference: the link is not followed"),
    NO_DATA: () => tr("no data stored"),
    DOCUMENT_TYPE: () => tr("unreadable or malformed"),
    DOCUMENT_LIMIT: () => tr("over an intake limit"),
    DOCUMENT_ENCODING: () => tr("text encoding not recognised")
};

function iafAttachmentAt(answer, path) {
    let rows = answer && Array.isArray(answer.attachments) ? answer.attachments : [];
    let row = null;
    for (const number of path) {
        row = rows.find(r => r.number === number) || null;
        if (!row) return null;
        rows = row.preview && Array.isArray(row.preview.attachments) ? row.preview.attachments : [];
    }
    return row;
}

// Header fields of an email answer, shown as data (text nodes only; Bcc is never part of the answer).
function iafEmailHeaders(answer) {
    if (!answer || !answer.email || typeof answer.email !== 'object') return null;
    const box = iafNode('div', undefined, 'email-headers');
    box.id = 'email-headers';
    box.append(iafNode('strong', tr("Email message: header fields (document data)")));
    const list = iafNode('dl');
    for (const [key, label] of [['from', 'From'], ['to', 'To'], ['cc', 'Cc'], ['date', 'Date'], ['subject', 'Subject']]) {
        if (answer.email[key] === undefined) continue;
        list.append(iafNode('dt', label), iafNode('dd', answer.email[key]));
    }
    box.append(list);
    box.append(iafNode('p', tr("Bcc is never read nor shown. Other header fields (routing, X- fields) are not read."), 'hint'));
    if (answer.signature) box.append(iafNode('p', tr("The message is signed: the signature was not verified."), 'hint warning'));
    return box;
}

function iafUnitDetails(unit) {
    const d = iafNode('details');
    const title = unit.title ? ' — ' + iafPartTitle(unit.title) : '';
    const summary = iafNode('summary', iafUnitLabel(unit.kind) + ' ' + unit.number + title);
    const gaps = unit.not_extracted && typeof unit.not_extracted === 'object' ? Object.keys(unit.not_extracted).sort() : [];
    if (gaps.length) summary.append(' ', iafNode('span', tr("not read: ") + gaps.map(k => k + (unit.not_extracted[k] > 1 ? ' x' + unit.not_extracted[k] : '')).join(', '), 'gap-badge'));
    if (unit.hidden === true) summary.append(' ', iafNode('span', tr("hidden, not read"), 'gap-badge'));
    d.append(summary, iafNode('p', String(unit.text || '') + (unit.truncated ? tr("\n[Text truncated for preview]") : '')));
    if (Array.isArray(unit.rows) && unit.rows.length) {
        const rows = iafNode('ol', undefined, 'sheet-rows');
        for (const row of unit.rows) rows.append(iafNode('li', tr("Row ") + row.row + ': ' + row.text));
        d.append(rows);
    }
    return d;
}

// The attachments of an email answer, each with its own units and gaps (or the reason it was not read).
function iafAttachmentList(answer, path) {
    if (!answer || !Array.isArray(answer.attachments)) return null;
    const here = path || [];
    const box = iafNode('div', undefined, 'email-attachments');
    if (!here.length) {
        box.id = 'email-attachments';
        box.append(iafNode('strong', tr("Attachments") + ' (' + answer.attachments.length + ')'));
        if (!answer.attachments.length) box.append(iafNode('p', tr("No attachment."), 'hint'));
        else box.append(iafNode('p', tr("Each attachment is read as its own document. Cite a unit of it with its number: attachment 2, page 3."), 'hint'));
    }
    const list = iafNode('ol');
    for (const row of answer.attachments) {
        const number = here.concat([row.number]).join('.');
        const item = iafNode('li');
        item.className = 'email-attachment';
        const size = typeof row.bytes === 'number' ? ' · ' + Math.max(1, Math.round(row.bytes / 1024)) + ' KiB' : '';
        const head = iafNode('p', iafUnitLabel('attachment') + ' ' + number + ' — ' + row.name + ' (' + row.media_type + size + ')');
        item.append(head);
        if (row.status === 'READ' && row.preview) {
            const units = Array.isArray(row.preview.units) ? row.preview.units : [];
            item.append(iafNode('p', tr("read: ") + String(row.type || '').toUpperCase() + ' · ' + units.length + ' × ' + iafUnitLabel(row.unit_kind), 'hint'));
            for (const note of iafDocumentNotes(row.preview)) item.append(iafNode('p', note, 'hint'));
            if (row.preview.email) item.append(iafEmailHeaders(row.preview));
            for (const unit of units) item.append(iafUnitDetails(unit));
            const nested = iafAttachmentList(row.preview, here.concat([row.number]));
            if (nested && row.preview.attachments.length) item.append(nested);
        } else {
            const reason = IAF_ATTACHMENT_REASONS[row.reason] ? IAF_ATTACHMENT_REASONS[row.reason]() : String(row.reason || '');
            item.append(iafNode('p', tr("not read: ") + reason + ' (' + row.reason + ')', 'gap-badge'));
        }
        list.append(item);
    }
    box.append(list);
    return box;
}

// options: {api, classification (optional): () => 'synthetic'|'internal'|'restricted', onSource: async (source, download) => {}, notify}
async function iafLinkBox(container, options) {
    if (!container) return null;
    container.replaceChildren();
    let state;
    try {
        state = await options.api('/api/links');
    } catch (err) {
        return null;
    }
    if (!state || !state.enabled) {
        container.hidden = true;
        return null;
    }
    container.hidden = false;
    const box = iafNode('details', undefined, 'link-import');
    box.id = container.id + '-box';
    box.append(iafNode('summary', tr("Import from a link")));
    box.append(iafNode('p', tr("Enabled by the person who started this application (iaf app --allow-downloads). The server downloads the document once you consent, for this download only: https only, no redirect to another host, size and type checked against the content. The document is pinned by its SHA-256 and the link, the time and your consent are recorded in the dossier and the audit log. A Confluence page is read with the token of the server environment, never from this page."), 'hint'));
    const kind = iafNode('select');
    kind.id = container.id + '-kind';
    const urlOption = iafNode('option', tr("https URL"));
    urlOption.value = 'url';
    kind.append(urlOption);
    if (state.confluence && state.confluence.host) {
        const page = iafNode('option', tr("Confluence page (") + state.confluence.host + ')');
        page.value = 'confluence';
        kind.append(page);
    }
    const kindLabel = iafNode('label', tr("Link type"), 'field');
    kindLabel.append(kind);
    const input = iafNode('input');
    input.id = container.id + '-url';
    input.type = 'text';
    input.setAttribute('placeholder', 'https://');
    const inputLabel = iafNode('label', tr("Link or Confluence page id"), 'field');
    inputLabel.append(input);
    let classification = options.classification;
    if (!classification) {
        // Review: the classification of the download, which the review assessment must then carry.
        const select = iafNode('select');
        select.id = container.id + '-classification';
        for (const [value, label] of [['internal', tr("Internal")], ['restricted', tr("Restricted")], ['synthetic', tr("Synthetic")]]) {
            const option = iafNode('option', label);
            option.value = value;
            select.append(option);
        }
        const selectLabel = iafNode('label', tr("Classification of the document"), 'field');
        selectLabel.append(select);
        box.append(selectLabel);
        classification = () => select.value;
    }
    const check = iafNode('button', tr("1. Check the link"), 'outline');
    check.type = 'button';
    check.id = container.id + '-plan';
    const consentBox = iafNode('div', undefined, 'link-consent');
    consentBox.id = container.id + '-consent';
    box.append(kindLabel, inputLabel, check, consentBox);
    container.append(box);
    const request = () => {
        const value = input.value.trim();
        if (!value) throw new Error(tr("Give a link first."));
        const body = kind.value === 'confluence' ? {confluence_page: value} : {url: value};
        body.classification = classification();
        return body;
    };
    check.onclick = async () => {
        consentBox.replaceChildren();
        try {
            const body = request();
            const planned = await options.api('/api/links/plan', body);
            consentBox.append(iafNode('p', tr("Will be downloaded from: ") + planned.host + ' · ' + tr("classification: ") + planned.classification
                + ' · ' + (planned.credentials === 'NONE' ? tr("no credential sent") : tr("token of the server environment")), 'hint'));
            const label = iafNode('label', undefined, 'check');
            const agree = iafNode('input');
            agree.type = 'checkbox';
            agree.id = container.id + '-agree';
            label.append(agree, ' ', tr("I consent to this download, from this host, for this classification."));
            const fetchButton = iafNode('button', tr("2. Download"), 'outline');
            fetchButton.type = 'button';
            fetchButton.id = container.id + '-fetch';
            fetchButton.onclick = async () => {
                try {
                    if (!agree.checked) throw new Error(tr("Consent is required for each download."));
                    fetchButton.disabled = true;
                    const answer = await options.api('/api/links/fetch', {...body, consent: {host: planned.host, classification: planned.classification, confirmed: true}});
                    consentBox.replaceChildren(iafNode('p', tr("Downloaded: ") + answer.source.name + ' · SHA-256 ' + answer.download.sha256, 'hint'));
                    await options.onSource(answer.source, answer.download);
                } catch (err) {
                    fetchButton.disabled = false;
                    options.notify(err.message, true);
                }
            };
            consentBox.append(label, fetchButton);
        } catch (err) {
            options.notify(err.message, true);
        }
    };
    return box;
}
