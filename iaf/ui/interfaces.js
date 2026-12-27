'use strict';
// Interface inventory panel of the review workbench (ADR-038): shows the reading IAF proposes, collects what the user
// confirms, displays the findings. Every check runs in iaf.interface_inventory; nothing is saved with the review.
Object.assign(IAF_FR, {
"Identifier": "Identifiant",
"Source system": "Système source",
"Target system": "Système cible",
"Source and target in one column": "Source et cible dans une colonne",
"Business object": "Objet métier",
"Stated direction": "Sens",
"Exchange pattern": "Pattern",
"Transport or protocol": "Transport ou protocole",
"Volume figure": "Volume",
"Other column": "Autre colonne",
"List of interfaces": "Liste des interfaces",
"Continues the previous list": "Continue la liste précédente",
"Repeats an earlier list": "Répète une liste précédente",
"Not a list: ignore": "Pas une liste : ignorer",
"Announced number differs": "Nombre annoncé différent",
"Repeated identifier": "Identifiant répété",
"Different values": "Valeurs différentes",
"Empty field": "Champ vide",
"Value to specify": "Valeur à préciser",
"Inconsistent direction": "Sens incohérent",
"Struck row": "Ligne barrée",
"Partly struck row: to confirm": "Ligne barrée en partie : à confirmer",
"no such column in the table": "colonne absente du tableau",
"no reference system chosen": "aucun système de référence choisi",
"no direction stated": "aucun sens indiqué",
"source and target not readable in the cell": "source et cible illisibles dans la cellule",
"source or target empty": "source ou cible vide",
"the reference system is at neither end": "le système de référence n'est à aucune extrémité",
"the reference system is at both ends": "le système de référence est aux deux extrémités",
"direction wording not recognised": "libellé du sens non reconnu",
"Slide {slide}, table {table}": "Slide {slide}, tableau {table}",
" (hidden slide)": " (slide masquée)",
"How to use this table": "Usage de ce tableau",
"First header row (0: none)": "Première ligne d'en-tête (0 : aucune)",
"Last header row": "Dernière ligne d'en-tête",
"Role of column {n}": "Rôle de la colonne {n}",
"{shown} of {total} rows shown.": "{shown} lignes affichées sur {total}.",
"Reference system": "Système de référence",
"Outbound means that it is the source, inbound that it is the target. Tick every spelling of the same system. Without it, directions are not checked.": "Sortant signifie qu'il est la source, entrant qu'il est la cible. Cochez toutes les graphies du même système. Sans lui, les sens ne sont pas contrôlés.",
"Required fields": "Champs obligatoires",
"Announced number of interfaces": "Nombre d'interfaces annoncé",
"Number (empty: not announced)": "Nombre (vide : non annoncé)",
"Slide that announces it": "Slide qui l'annonce",
"Read in the deck: ": "Lu dans le deck : ",
"2. Confirm and check": "2. Confirmer et contrôler",
"No table was read in this PowerPoint.": "Aucun tableau n'a été lu dans ce PowerPoint.",
"Tables read. Confirm the proposed reading, then run the checks.": "Tableaux lus. Confirmez la lecture proposée, puis lancez les contrôles.",
"Give the slide that announces the number.": "Indiquez la slide qui annonce le nombre.",
"Interfaces checked. Each finding is an observation to confirm.": "Interfaces contrôlées. Chaque constat est une observation à confirmer.",
"The confirmation changed: run the checks again.": "La confirmation a changé : relancez les contrôles.",
"{active} active, {struck} struck, {unnamed} without identifier. Announced: {announced}.": "{active} actives, {struck} barrées, {unnamed} sans identifiant. Annoncées : {announced}.",
"not stated": "non indiqué",
"Findings to confirm": "Constats à confirmer",
"No finding on the confirmed tables. This says nothing of the rest of the document.": "Aucun constat sur les tableaux confirmés. Cela ne dit rien du reste du document.",
"Not checked": "Non contrôlé",
"Interfaces read": "Interfaces lues",
"Observation": "Constat",
"Interface": "Interface",
"Field concerned": "Champ",
"Values read": "Valeurs lues",
"Where": "Où",
"Reason not checked": "Raison",
"State": "État",
"Active": "Active",
"Struck": "Barrée",
"slide {slide}": "slide {slide}",
"slide {slide}, table {table}, row {row}": "slide {slide}, tableau {table}, ligne {row}",
"Download the inventory (JSON)": "Télécharger l'inventaire (JSON)",
"Reading reused from {name}. Check it for this deck and name the reference system.": "Lecture reprise de {name}. Vérifiez-la pour ce deck et désignez le système de référence.",
"The headers differ from the confirmation given: it was not reused.": "Les en-têtes diffèrent de la confirmation fournie : elle n'a pas été reprise.",
"Pre-analysis": "Préanalyse",
"A draft with one part per subject, written from what you confirmed. It proposes no verdict.": "Un brouillon avec une partie par sujet, rédigé à partir de ce que vous avez confirmé. Il ne propose aucun verdict.",
"Request ID (empty: to specify)": "ID de demande (vide : à préciser)",
"Slide of the request ID (empty: given by you)": "Slide de l'ID de demande (vide : indiqué par vous)",
"Functional need: tick the sentences to quote": "Besoin fonctionnel : cochez les phrases à citer",
"Still to specify, one point per line": "Reste à préciser, un point par ligne",
"Settings file: severity of the remarks (optional)": "Fichier de réglages : sévérité des remarques (facultatif)",
"Rules of your organization (optional file, not kept)": "Règles de votre organisation (fichier facultatif, non conservé)",
"3. Write the pre-analysis": "3. Rédiger la préanalyse",
"Download the pre-analysis (Markdown)": "Télécharger la préanalyse (Markdown)",
"Download the pre-analysis (HTML)": "Télécharger la préanalyse (HTML)",
"Download the confirmation (JSON)": "Télécharger la confirmation (JSON)",
"Pre-analysis written. Complete what is marked to be completed.": "Préanalyse rédigée. Complétez ce qui est marqué « à compléter ».",
"Slide {slide}, table {table} and slide {other_slide}, table {other_table} name the same systems but share no identifier: one list that goes on, or the same interfaces under other identifiers? Check the identifier column.": "La slide {slide}, tableau {table} et la slide {other_slide}, tableau {other_table} nomment les mêmes systèmes mais n'ont aucun identifiant en commun : une liste qui continue, ou les mêmes interfaces sous d'autres identifiants ? Vérifiez la colonne identifiant.",
"This file is not valid JSON: {name}": "Ce fichier n'est pas un JSON valide : {name}"
});

const IAF_ROLES = {
    identifier: () => tr("Identifier"), source: () => tr("Source system"), target: () => tr("Target system"),
    source_target: () => tr("Source and target in one column"), object: () => tr("Business object"),
    direction: () => tr("Stated direction"), pattern: () => tr("Exchange pattern"),
    transport: () => tr("Transport or protocol"), volume: () => tr("Volume figure"), other: () => tr("Other column")
};
const IAF_REQUIRED = ['source', 'target', 'object', 'direction', 'pattern', 'transport', 'volume'];
const IAF_USES = {
    list: () => tr("List of interfaces"), continues: () => tr("Continues the previous list"),
    repeats: () => tr("Repeats an earlier list"), ignore: () => tr("Not a list: ignore")
};
const IAF_CHECKS = {
    COUNT_MISMATCH: () => tr("Announced number differs"), DUPLICATE_IDENTIFIER: () => tr("Repeated identifier"),
    DIVERGENT_VALUES: () => tr("Different values"), EMPTY_FIELD: () => tr("Empty field"),
    VALUE_TO_SPECIFY: () => tr("Value to specify"), DIRECTION_MISMATCH: () => tr("Inconsistent direction"),
    STRUCK_ROW: () => tr("Struck row"), PARTLY_STRUCK_ROW: () => tr("Partly struck row: to confirm")
};
const IAF_REASONS = {
    NO_SUCH_COLUMN: () => tr("no such column in the table"), NO_REFERENCE_SYSTEM: () => tr("no reference system chosen"),
    NO_DIRECTION: () => tr("no direction stated"), UNREADABLE_ENDS: () => tr("source and target not readable in the cell"),
    EMPTY_END: () => tr("source or target empty"), REFERENCE_AT_NEITHER_END: () => tr("the reference system is at neither end"),
    REFERENCE_AT_BOTH_ENDS: () => tr("the reference system is at both ends"), UNKNOWN_DIRECTION: () => tr("direction wording not recognised")
};

// One reading per source document; a new document clears the panel.
let iafInterfacesState = {source: null};

function iafEl(tag, text, properties = {}) {
    const node = document.createElement(tag);
    if (text !== undefined && text !== null) node.textContent = String(text);
    return Object.assign(node, properties);
}

function iafFill(text, values) {
    return text.replace(/\{(\w+)\}/g, (_, name) => String(values[name]));
}

function iafSelect(labels, value, label, onchange) {
    const select = iafEl('select');
    for (const key of Object.keys(labels)) select.append(iafEl('option', labels[key](), {value: key}));
    select.value = value;
    select.setAttribute('aria-label', label);
    select.onchange = () => onchange(select.value);
    return select;
}

function iafNumber(label, value, minimum, onchange) {
    const box = iafEl('label', label, {className: 'field compact'});
    const input = iafEl('input', undefined, {type: 'number', min: String(minimum), value: value === null ? '' : String(value)});
    input.onchange = () => onchange(input.value === '' ? null : Number(input.value));
    box.append(input);
    return box;
}

function iafChecks(options, chosen, onchange) {
    const box = iafEl('div', undefined, {className: 'multi'});
    for (const [value, text] of options) {
        const label = iafEl('label', undefined, {className: 'check'});
        const input = iafEl('input', undefined, {type: 'checkbox', value, checked: chosen.includes(value)});
        input.onchange = () => onchange([...box.querySelectorAll('input')].filter(i => i.checked).map(i => i.value));
        label.append(input, ' ', text);
        box.append(label);
    }
    return box;
}

function iafTable(head, rows) {
    const scroll = iafEl('div', undefined, {className: 'table-scroll'});
    const table = iafEl('table'), top = iafEl('tr'), body = iafEl('tbody'), header = iafEl('thead');
    for (const cell of head) {
        const th = iafEl('th', undefined, {scope: 'col'});
        th.append(cell);
        top.append(th);
    }
    header.append(top);
    for (const row of rows) {
        const line = iafEl('tr');
        for (const cell of row) line.append(iafEl('td', cell));
        body.append(line);
    }
    table.append(header, body);
    scroll.append(table);
    return scroll;
}

function iafSave(text, type, name) {
    const url = URL.createObjectURL(new Blob([text], {type}));
    iafEl('a', undefined, {href: url, download: name}).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function iafJsonFile(input) {
    const file = input && input.files && input.files[0];
    if (!file) return null;
    const text = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result);
        reader.onerror = () => reject(reader.error);
        reader.readAsText(file);
    });
    try {
        return JSON.parse(text);
    } catch (err) {
        throw new Error(iafFill(tr("This file is not valid JSON: {name}"), {name: file.name}));
    }
}

function iafInterfaces({source, api, notify}) {
    const byId = id => document.getElementById(id);
    if (!byId('interfaces-panel') || iafInterfacesState.source === source) return;
    const state = iafInterfacesState = {source, confirmation: null, request: 0};
    const current = () => iafInterfacesState === state;
    byId('interfaces-panel').hidden = !(source && /\.pptx$/i.test(source.name || ''));
    byId('interfaces-form').replaceChildren();
    byId('interfaces-result').replaceChildren();

    const attempt = action => async () => {
        try {
            await action();
        } catch (err) {
            if (current()) notify(err.message, true);
        }
    };

    function changed() {
        state.request += 1;   // an answer to an earlier confirmation is dropped
        const result = byId('interfaces-result');
        if (result.childElementCount) result.replaceChildren(iafEl('p', tr("The confirmation changed: run the checks again."), {className: 'hint warning'}));
    }

    const tablesChanged = attempt(async () => {
        changed();
        const request = state.request;
        const answer = await api('/api/review/interfaces', {source, tables: state.confirmation.tables});
        if (!current() || request !== state.request) return;
        state.confirmation.reference_system = state.confirmation.reference_system.filter(s => answer.systems.includes(s));
        drawSystems(answer.systems);
        drawUnlinked(answer.unlinked);
        notify('');
    });

    function drawUnlinked(pairs) {
        byId('interfaces-unlinked').replaceChildren(...pairs.map(pair => iafEl('p', iafFill(tr("Slide {slide}, table {table} and slide {other_slide}, table {other_table} name the same systems but share no identifier: one list that goes on, or the same interfaces under other identifiers? Check the identifier column."), pair), {className: 'hint warning'})));
    }

    function drawSystems(systems) {
        byId('interfaces-systems').replaceChildren(iafChecks(systems.map(s => [s, s]), state.confirmation.reference_system, chosen => {
            state.confirmation.reference_system = chosen;
            changed();
        }));
    }

    function drawTable(read, choice) {
        const block = iafEl('fieldset', undefined, {className: 'form-block'});
        block.append(iafEl('legend', iafFill(tr("Slide {slide}, table {table}"), read) + (read.hidden ? tr(" (hidden slide)") : '')));
        const options = iafEl('div', undefined, {className: 'form-row'});
        const use = iafEl('label', tr("How to use this table"), {className: 'field compact'});
        use.append(iafSelect(IAF_USES, choice.use, tr("How to use this table"), value => { choice.use = value; tablesChanged(); }));
        let first = choice.header_rows[0] || 0, last = choice.header_rows[choice.header_rows.length - 1] || 0;
        const preview = iafTable(choice.roles.map((role, n) => iafSelect(IAF_ROLES, role, iafFill(tr("Role of column {n}"), {n: n + 1}),
            value => { choice.roles[n] = value; tablesChanged(); })), read.rows);
        const mark = () => preview.querySelectorAll('tbody tr').forEach((row, n) =>
            row.classList.toggle('header-row', choice.header_rows.includes(n + 1)));
        const header = () => {
            choice.header_rows = [];
            for (let n = first; n >= 1 && n <= Math.min(Math.max(first, last), read.row_count); n += 1) choice.header_rows.push(n);
            mark();
            tablesChanged();
        };
        options.append(use, iafNumber(tr("First header row (0: none)"), first, 0, value => { first = value || 0; header(); }),
            iafNumber(tr("Last header row"), last, 0, value => { last = value || 0; header(); }));
        mark();
        block.append(options, preview);
        if (read.row_count > read.rows.length) {
            block.append(iafEl('p', iafFill(tr("{shown} of {total} rows shown."), {shown: read.rows.length, total: read.row_count}), {className: 'hint'}));
        }
        return block;
    }

    function drawForm(answer) {
        const form = byId('interfaces-form'), confirmation = state.confirmation;
        form.replaceChildren();
        for (const choice of confirmation.tables) {
            form.append(drawTable(answer.tables.find(t => t.slide === choice.slide && t.table === choice.table), choice));
        }
        const reference = iafEl('fieldset', undefined, {className: 'form-block'});
        reference.append(iafEl('legend', tr("Reference system")),
            iafEl('p', tr("Outbound means that it is the source, inbound that it is the target. Tick every spelling of the same system. Without it, directions are not checked."), {className: 'hint'}),
            iafEl('div', undefined, {id: 'interfaces-systems'}));
        const required = iafEl('fieldset', undefined, {className: 'form-block'});
        required.append(iafEl('legend', tr("Required fields")), iafChecks(IAF_REQUIRED.map(f => [f, IAF_ROLES[f]()]), confirmation.required, chosen => {
            confirmation.required = chosen;
            changed();
        }));
        const announced = iafEl('fieldset', undefined, {className: 'form-block', id: 'interfaces-announced'});
        state.announced = {...(confirmation.announced || {number: null, slide: null})};
        const row = iafEl('div', undefined, {className: 'form-row'});
        row.append(iafNumber(tr("Number (empty: not announced)"), state.announced.number, 0, value => { state.announced.number = value; changed(); }),
            iafNumber(tr("Slide that announces it"), state.announced.slide, 1, value => { state.announced.slide = value; changed(); }));
        announced.append(iafEl('legend', tr("Announced number of interfaces")), row);
        if (answer.announced_in.length) {
            announced.append(iafEl('p', tr("Read in the deck: ") + answer.announced_in.map(a => '“' + a.quote + '” (' + iafFill(tr("slide {slide}"), a) + ')').join(', '), {className: 'hint'}));
        }
        const run = iafEl('button', tr("2. Confirm and check"), {type: 'button', className: 'outline', id: 'interfaces-check', onclick: check});
        const unlinked = iafEl('div', undefined, {id: 'interfaces-unlinked'});
        unlinked.setAttribute('role', 'status');
        form.append(reference, required, announced, unlinked, run);
        drawSystems(answer.systems);
        drawUnlinked(answer.unlinked);
    }

    const where = at => at.map(a => iafFill(a.row ? tr("slide {slide}, table {table}, row {row}") : tr("slide {slide}"), a)).join(' ; ');
    const field = name => (name ? IAF_ROLES[name]() : '');

    function drawResult(result) {
        const box = byId('interfaces-result'), counts = result.counts;
        box.replaceChildren(iafEl('p', iafFill(tr("{active} active, {struck} struck, {unnamed} without identifier. Announced: {announced}."), {
            active: counts.active, struck: counts.struck, unnamed: counts.without_identifier,
            announced: counts.announced === null ? tr("not stated") : counts.announced}), {id: 'interfaces-counts'}));
        box.append(iafEl('h3', tr("Findings to confirm")));
        box.append(result.findings.length
            ? Object.assign(iafTable([tr("Observation"), tr("Interface"), tr("Field concerned"), tr("Values read"), tr("Where")],
                result.findings.map(f => [IAF_CHECKS[f.check](), f.interface || '', field(f.field), f.values.map(v => '“' + v + '”').join(', '), where(f.at)])), {id: 'interfaces-findings'})
            : iafEl('p', tr("No finding on the confirmed tables. This says nothing of the rest of the document.")));
        if (result.not_evaluated.length) {
            box.append(iafEl('h3', tr("Not checked")), Object.assign(iafTable([tr("Interface"), tr("Field concerned"), tr("Reason not checked"), tr("Where")],
                result.not_evaluated.map(n => [n.interface || '', field(n.field), IAF_REASONS[n.reason](), where(n.at)])), {id: 'interfaces-open'}));
        }
        const list = iafEl('details');
        list.append(iafEl('summary', tr("Interfaces read")), iafTable([tr("Identifier"), tr("State"), ...IAF_REQUIRED.map(f => IAF_ROLES[f]())],
            result.interfaces.map(i => [i.identifier || '', i.status === 'ACTIVE' ? tr("Active") : tr("Struck"), ...IAF_REQUIRED.map(f => i.values[f] || '')])));
        const save = iafEl('button', tr("Download the inventory (JSON)"), {type: 'button', className: 'outline', id: 'interfaces-download'});
        save.onclick = () => iafSave(JSON.stringify(result, null, 2) + '\n', 'application/json', 'interface-inventory.json');
        box.append(list, save, drawDraft());
    }

    function drawDraft() {
        const draft = state.draft, block = iafEl('fieldset', undefined, {className: 'form-block', id: 'preanalysis-form'});
        const row = iafEl('div', undefined, {className: 'form-row'}), name = iafEl('label', tr("Request ID (empty: to specify)"), {className: 'field compact'});
        const request = iafEl('input', undefined, {type: 'text', id: 'preanalysis-request', value: draft.request_id ? draft.request_id.value : ''});
        let requestSlide = draft.request_id ? draft.request_id.slide : null, chosen = [];
        name.append(request);
        row.append(name, iafNumber(tr("Slide of the request ID (empty: given by you)"), requestSlide, 1, value => { requestSlide = value; }));
        const need = iafChecks(draft.read.texts.map(t => [String(t.number), iafFill(tr("slide {slide}"), t) + (t.hidden ? tr(" (hidden slide)") : '') + ' – ' + t.text]), [],
            values => { chosen = values; });
        need.id = 'preanalysis-need';
        const open = iafEl('label', tr("Still to specify, one point per line"), {className: 'field'}), points = iafEl('textarea', undefined, {rows: 3, id: 'preanalysis-open'});
        open.append(points);
        const settings = iafEl('label', tr("Settings file: severity of the remarks (optional)"), {className: 'field compact'});
        settings.append(iafEl('input', undefined, {type: 'file', accept: '.json,application/json', id: 'preanalysis-settings'}));
        const rules = iafEl('label', tr("Rules of your organization (optional file, not kept)"), {className: 'field compact'});
        rules.append(iafEl('input', undefined, {type: 'file', accept: '.json,application/json', id: 'preanalysis-rules'}));
        const output = iafEl('div', undefined, {id: 'preanalysis-result'});
        const write = iafEl('button', tr("3. Write the pre-analysis"), {type: 'button', className: 'outline', id: 'preanalysis-write'});
        write.onclick = attempt(async () => {
            const request_id = request.value.trim() ? {value: request.value.trim(), slide: requestSlide} : null;
            const texts = draft.read.texts.filter(t => chosen.includes(String(t.number)));
            const confirmation = {...draft, status: 'CONFIRMED', inventory: state.confirmation, request_id,
                need: texts.map(t => ({slide: t.slide, quote: t.text})), need_open: points.value.split('\n').map(x => x.trim()).filter(Boolean)};
            const chosenSettings = await iafJsonFile(settings.querySelector('input')), chosenRules = await iafJsonFile(rules.querySelector('input'));
            state.request += 1;
            const number = state.request;
            const answer = await api('/api/review/preanalysis', {source, confirmation, ...(chosenSettings ? {settings: chosenSettings} : {}),
                ...(chosenRules ? {rules: chosenRules} : {})});
            if (!current() || number !== state.request) return;
            const stem = source.name.replace(/\.pptx$/i, '');
            const files = [[tr("Download the pre-analysis (Markdown)"), answer.markdown, 'text/markdown', '.preanalysis.md'],
                [tr("Download the pre-analysis (HTML)"), answer.html, 'text/html', '.preanalysis.html'],
                [tr("Download the confirmation (JSON)"), JSON.stringify(answer.confirmation, null, 2) + '\n', 'application/json', '.confirmation.json']];
            output.replaceChildren(iafEl('pre', answer.markdown, {id: 'preanalysis-text', tabIndex: 0}), ...files.map(([label, text, type, end]) =>
                iafEl('button', label, {type: 'button', className: 'outline', onclick: () => iafSave(text, type, stem + end)})));
            notify(tr("Pre-analysis written. Complete what is marked to be completed."));
        });
        block.append(iafEl('legend', tr("Pre-analysis")), iafEl('p', tr("A draft with one part per subject, written from what you confirmed. It proposes no verdict."), {className: 'hint'}),
            row, iafEl('p', tr("Functional need: tick the sentences to quote")), need, open, settings, rules, write, output);
        return block;
    }

    const check = attempt(async () => {
        const {number, slide} = state.announced;
        if (number !== null && slide === null) throw new Error(tr("Give the slide that announces the number."));
        state.confirmation.announced = number === null ? null : {number, slide};
        state.request += 1;
        const request = state.request;
        const result = await api('/api/review/interfaces', {source, confirmation: state.confirmation});
        if (!current() || request !== state.request) return;
        drawResult(result);
        notify(tr("Interfaces checked. Each finding is an observation to confirm."));
    });

    byId('interfaces-read').onclick = attempt(async () => {
        state.request += 1;
        const request = state.request;
        const previous = await iafJsonFile(byId('interfaces-previous'));
        const answer = await api('/api/review/interfaces', {source});
        const draft = await api('/api/review/preanalysis', {source, ...(previous ? {previous} : {})});
        const named = await api('/api/review/interfaces', {source, tables: draft.inventory.tables});
        if (!current() || request !== state.request) return;
        state.draft = draft;
        state.confirmation = draft.inventory;
        Object.assign(answer, named);
        byId('interfaces-result').replaceChildren();
        if (!answer.tables.length) {
            byId('interfaces-form').replaceChildren(iafEl('p', tr("No table was read in this PowerPoint."), {className: 'hint'}));
            return;
        }
        drawForm(answer);
        notify(draft.reused_from ? iafFill(tr("Reading reused from {name}. Check it for this deck and name the reference system."), {name: draft.reused_from})
            : previous ? tr("The headers differ from the confirmation given: it was not reused.")
                : tr("Tables read. Confirm the proposed reading, then run the checks."));
    });
}
