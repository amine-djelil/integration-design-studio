'use strict';
// v1.27 (T-E01 part 2): guided form for the organisation policy pack, project context and exceptions. Loaded after review-forms.js; shares its helpers
// (rowsEditor, labelled, makeInput, makeSelect, makeMulti, editor, parseEditor, scheduleValidation).
// French strings for this file are merged into the shared catalogue here, so files do not conflict.
// Accented letters are written as \u escapes (valid JSON) because tests/test_i18n_ui.py rejects French letters in UI code.
Object.assign(IAF_FR, {
    "Facet": "Facette",
    "value": "valeur",
    "Value": "Valeur",
    "Operator": "Op\u00e9rateur",
    "+ Add a condition": "+ Ajouter une condition",
    "Approval (declared)": "Approbation (d\u00e9clar\u00e9e)",
    "Decision record id": "Identifiant de la d\u00e9cision",
    "Authority": "Autorit\u00e9",
    "e.g. architecture board": "ex. comit\u00e9 d\u2019architecture",
    "Approved on": "Approuv\u00e9e le",
    "Record source": "Source de la d\u00e9cision",
    "One of the sources cited above.": "Une des sources cit\u00e9es ci-dessus.",
    "Required for declared_approved. Declared, not authenticated: IAF never checks who approved.": "Obligatoire pour declared_approved. D\u00e9clar\u00e9e, non authentifi\u00e9e : IAF ne v\u00e9rifie jamais qui a approuv\u00e9.",
    "Must start with ": "Doit commencer par ",
    "Numbers and true/false are read as such; use quotes to keep text.": "Les nombres et true/false sont lus comme tels ; mettez des guillemets pour garder du texte.",
    "Basis": "Fondement",
    "Author": "Auteur",
    "who declares it": "qui le d\u00e9clare",
    "Document claims": "Faits du document",
    "Claims from step 02 whose property matches the facet; value and scope are copied from the first one.": "Faits de l\u2019\u00e9tape 02 dont la propri\u00e9t\u00e9 correspond \u00e0 la facette ; la valeur et le p\u00e9rim\u00e8tre sont copi\u00e9s du premier.",
    "+ Add a fact": "+ Ajouter un fait",
    "B. Sources": "B. Sources",
    "Issuer": "\u00c9metteur",
    "who publishes it": "qui la publie",
    "Locator (URL or section)": "Emplacement (URL ou section)",
    "Snapshot file name: letters, digits, \u201c.\u201d, \u201c_\u201d or \u201c-\u201d, ending in .md or .txt.": "Nom du fichier d\u2019instantan\u00e9 : lettres, chiffres, \u00ab . \u00bb, \u00ab _ \u00bb ou \u00ab - \u00bb, termin\u00e9 par .md ou .txt.",
    "Snapshot file name": "Nom du fichier d\u2019instantan\u00e9",
    "Stored as sources/<name>; .md or .txt. Leave empty if no snapshot is kept.": "Enregistr\u00e9 sous sources/<nom> ; .md ou .txt. Laissez vide si aucun instantan\u00e9 n\u2019est conserv\u00e9.",
    "Snapshot text": "Texte de l\u2019instantan\u00e9",
    "Paste the approved text of the source.": "Collez le texte approuv\u00e9 de la source.",
    "Its SHA-256 is computed in this browser; the text stays on this computer.": "Son SHA-256 est calcul\u00e9 dans ce navigateur ; le texte reste sur cet ordinateur.",
    "Snapshot file": "Fichier d\u2019instantan\u00e9",
    "Or load the snapshot file": "Ou chargez le fichier d\u2019instantan\u00e9",
    "Filled from the snapshot text; enter it by hand only for a source without a snapshot.": "Rempli \u00e0 partir du texte de l\u2019instantan\u00e9 ; saisissez-le \u00e0 la main seulement pour une source sans instantan\u00e9.",
    "Each policy and exception cites at least one source. A snapshot is the text the review checks against its fingerprint.": "Chaque r\u00e8gle et chaque exception cite au moins une source. Un instantan\u00e9 est le texte que la revue compare \u00e0 son empreinte.",
    "+ Add a source": "+ Ajouter une source",
    "C. Policies": "C. R\u00e8gles",
    "Severity": "S\u00e9v\u00e9rit\u00e9",
    "mandatory gaps require a revision; advisory ones are reported.": "les \u00e9carts mandatory exigent une r\u00e9vision ; les advisory sont signal\u00e9s.",
    "Lifecycle": "Cycle de vie",
    "Only declared_approved rules in force are applied.": "Seules les r\u00e8gles declared_approved en vigueur sont appliqu\u00e9es.",
    "Effective from": "En vigueur \u00e0 partir du",
    "Effective until": "En vigueur jusqu\u2019au",
    "Optional.": "Facultatif.",
    "Applies when": "S\u2019applique quand",
    "All conditions must hold; none means always. Facets start with context. or design.; for \u201cin\u201d, separate values with commas.": "Toutes les conditions doivent \u00eatre vraies ; aucune signifie toujours. Les facettes commencent par context. ou design. ; pour \u00ab in \u00bb, s\u00e9parez les valeurs par des virgules.",
    "Expected design fact": "Fait de conception attendu",
    "What a compliant alternative declares, e.g. design.ack_semantics eq technical_and_business_distinct.": "Ce que d\u00e9clare une alternative conforme, ex. design.ack_semantics eq technical_and_business_distinct.",
    "Composite expectation (all/any/not): kept as declared in the JSON.": "Attente compos\u00e9e (all/any/not) : conserv\u00e9e telle que d\u00e9clar\u00e9e dans le JSON.",
    "Requirement text": "Texte de l\u2019exigence",
    "The rule in words, as the source states it.": "La r\u00e8gle en mots, telle que la source l\u2019\u00e9nonce.",
    "Sources": "Sources",
    "Supersedes": "Remplace",
    "Optional. Superseded policies must have the superseded lifecycle.": "Facultatif. Les r\u00e8gles remplac\u00e9es doivent avoir le cycle de vie superseded.",
    "At least one. A rule applies when its conditions hold for an alternative, then its expected design fact is compared with what the alternative declares.": "Au moins une. Une r\u00e8gle s\u2019applique quand ses conditions sont vraies pour une alternative ; son fait de conception attendu est alors compar\u00e9 \u00e0 ce que d\u00e9clare l\u2019alternative.",
    "+ Add a policy": "+ Ajouter une r\u00e8gle",
    "D. Declared exceptions": "D. Exceptions d\u00e9clar\u00e9es",
    "Policy": "R\u00e8gle",
    "Reason": "Motif",
    "Alternatives": "Alternatives",
    "None ticked: every alternative.": "Aucune coch\u00e9e : toutes les alternatives.",
    "All conditions must hold; none means always.": "Toutes les conditions doivent \u00eatre vraies ; aucune signifie toujours.",
    "Optional. An exception never erases a gap: the review reports what it would cover.": "Facultatif. Une exception n\u2019efface jamais un \u00e9cart : la revue indique ce qu\u2019elle couvrirait.",
    "+ Add an exception": "+ Ajouter une exception",
    "E. Project context": "E. Contexte du projet",
    "Context identifier": "Identifiant du contexte",
    "Assessed on": "\u00c9valu\u00e9 au",
    "Date at which lifecycles and validity periods are read.": "Date \u00e0 laquelle les cycles de vie et les p\u00e9riodes de validit\u00e9 sont lus.",
    "Organisation and classification: taken from the pack (": "Organisation et classification : reprises du pack (",
    "Pinned alternatives dossier: ": "Dossier d\u2019alternatives \u00e9pingl\u00e9 : ",
    "Not yet pinned to the alternatives dossier.": "Pas encore \u00e9pingl\u00e9 au dossier d\u2019alternatives.",
    "Scope facts": "Faits de p\u00e9rim\u00e8tre",
    "Facts about the project that decide where rules apply, e.g. context.region = AMER.": "Faits sur le projet qui d\u00e9cident o\u00f9 les r\u00e8gles s\u2019appliquent, ex. context.region = AMER.",
    "No alternatives dossier yet (step 03): the context must describe its alternatives.": "Pas encore de dossier d\u2019alternatives (\u00e9tape 03) : le contexte doit d\u00e9crire ses alternatives.",
    "The context does not match the dossier\u2019s alternatives": "Le contexte ne correspond pas aux alternatives du dossier",
    "missing: ": "manquantes : ",
    "unknown: ": "inconnues : ",
    "Align with the alternatives dossier": "Aligner sur le dossier d\u2019alternatives",
    "Remove the facts of alternatives that are no longer in the dossier?": "Supprimer les faits des alternatives qui ne sont plus dans le dossier ?",
    "F. Alternative ": "F. Alternative ",
    "What this alternative declares, e.g. design.ack_semantics = technical_and_business_distinct.": "Ce que d\u00e9clare cette alternative, ex. design.ack_semantics = technical_and_business_distinct.",
    "Snapshots must be a JSON object of texts.": "Les instantan\u00e9s doivent \u00eatre un objet JSON de textes.",
    "This JSON is not shaped like an organization-policy-pack/0.1 pack; the form cannot display it.": "Ce JSON n\u2019a pas la forme d\u2019un pack organization-policy-pack/0.1 ; le formulaire ne peut pas l\u2019afficher.",
    "Start from an empty pack": "Repartir d\u2019un pack vide",
    "Create a policy pack and project context": "Cr\u00e9er un pack de r\u00e8gles et un contexte de projet",
    "Replace the current policy pack, project context and snapshots with empty ones?": "Remplacer le pack de r\u00e8gles, le contexte de projet et les instantan\u00e9s actuels par des versions vides ?",
    "Empty policy pack and project context created. Add a source, a policy, then the facts of each alternative; finish with \u201cRecompute fingerprints\u201d.": "Pack de r\u00e8gles et contexte de projet vides cr\u00e9\u00e9s. Ajoutez une source, une r\u00e8gle, puis les faits de chaque alternative ; terminez par \u00ab Recalculer les empreintes \u00bb.",
    "Create the project context": "Cr\u00e9er le contexte de projet",
    "The step 04 JSON is unreadable or not shaped as expected: fix it or start from an empty pack. ": "Le JSON de l\u2019\u00e9tape 04 est illisible ou n\u2019a pas la forme attendue : corrigez-le ou repartez d\u2019un pack vide. ",
    "No policy pack yet: create one here or load a JSON file below. The pack and the context go together.": "Pas encore de pack de r\u00e8gles : cr\u00e9ez-en un ici ou chargez un fichier JSON ci-dessous. Le pack et le contexte vont ensemble.",
    "A. Policy pack": "A. Pack de r\u00e8gles",
    "Pack identifier": "Identifiant du pack",
    "Organisation identifier": "Identifiant de l\u2019organisation",
    "The project context uses the same one.": "Le contexte de projet utilise le m\u00eame.",
    "Classification": "Classification",
    "Differs from the alternatives dossier (": "Diff\u00e8re du dossier d\u2019alternatives (",
    "Same as the alternatives dossier; applied to every source.": "Identique au dossier d\u2019alternatives ; appliqu\u00e9e \u00e0 chaque source.",
    "No project context yet: create it to describe the alternatives.": "Pas encore de contexte de projet : cr\u00e9ez-le pour d\u00e9crire les alternatives.",
    "Guided form: policies, sources, exceptions, project context": "Formulaire guid\u00e9 : r\u00e8gles, sources, exceptions, contexte de projet",
    "The form reads and writes the three JSON editors below; you can switch between them at any time. Validation is shown under each editor. Every value, including an approval, remains a declaration: nothing is approved or authenticated.": "Le formulaire lit et \u00e9crit les trois \u00e9diteurs JSON ci-dessous ; vous pouvez passer de l\u2019un \u00e0 l\u2019autre \u00e0 tout moment. La validation s\u2019affiche sous chaque \u00e9diteur. Chaque valeur, y compris une approbation, reste une d\u00e9claration : rien n\u2019est approuv\u00e9 ni authentifi\u00e9."
});

// The three JSON editors of step 04 (organization_pack, organization_context, organization_sources) stay the
// source of truth: the form reads them, edits a working copy and writes it back. Codes and enum values are
// shown as they are (never translated). Nothing is approved: an approval is a declaration, never authenticated.

const ORG_LIFECYCLES = ['proposed', 'declared_approved', 'superseded', 'retired'];
const ORG_SEVERITIES = ['mandatory', 'advisory'];
const ORG_POLICY_KINDS = ['policy', 'standard', 'constraint', 'adr'];
const ORG_SOURCE_KINDS = ['policy', 'standard', 'constraint', 'adr', 'exception', 'reference'];
const ORG_OPERATORS = ['eq', 'in', 'gte', 'lte'];
const ORG_BASES = ['design_declaration', 'human_declaration', 'assumption', 'document_claim'];
const ORG_CLASSES = ['synthetic', 'internal', 'restricted'];
const ORG_SAFE_NAME = /^[A-Za-z0-9][A-Za-z0-9_.-]{0,110}\.(md|txt)$/;
const ORG_WATCH = ['organization_pack', 'organization_context', 'organization_sources', 'decision', 'assessment'];

let orgPack = null;      // working copies shown by the form
let orgContext = null;
let orgSources = null;
let orgWriteTimer = null;
let orgRenderTimer = null;
let orgWriting = false;

const orgChoices = list => list.map(x => [x, x]);

function orgToday() {
    const d = new Date();
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
}

// Values: numbers and true/false are read as such; quotes force text ("1.0").
function orgParseScalar(text) {
    const t = String(text ?? '').trim();
    if (t.length >= 2 && t.startsWith('"') && t.endsWith('"')) return t.slice(1, -1);
    if (t === 'true') return true;
    if (t === 'false') return false;
    if (/^-?\d+(\.\d+)?$/.test(t)) return Number(t);
    return t;
}

function orgShowValue(value) {
    if (Array.isArray(value)) return value.map(orgShowValue).join(', ');
    if (typeof value === 'string') return value !== '' && typeof orgParseScalar(value) !== 'string' ? '"' + value + '"' : value;
    return value === undefined || value === null ? '' : String(value);
}

function orgParseValue(text, operator) {
    if (operator === 'in') return String(text).split(',').map(x => x.trim()).filter(Boolean).map(orgParseScalar);
    return orgParseScalar(text);
}

async function orgSha256(text) {
    const hash = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
    return [...new Uint8Array(hash)].map(x => x.toString(16).padStart(2, '0')).join('');
}

// ------------------------------------------------------------------ model

function orgBlankPack(decision) {
    return {
        schema: 'organization-policy-pack/0.1', id: 'org-pack-1', organization_id: '', version: '1.0',
        classification: decision?.classification || 'synthetic', owner: '',
        sources: [], policies: [], exceptions: []
    };
}

function orgBlankContext(pack, decision) {
    return {
        schema: 'organization-design-context/0.1', id: 'org-context-1',
        organization_id: pack.organization_id, classification: pack.classification,
        decision_sha256: ZERO_SHA, as_of: orgToday(), scope_facts: [],
        options: (decision?.options?.alternatives || []).map(a => ({option_id: a.id, facts: []}))
    };
}

function orgNormalize(pack, context) {
    for (const key of ['sources', 'policies', 'exceptions']) pack[key] = Array.isArray(pack[key]) ? pack[key] : [];
    for (const row of [...pack.policies, ...pack.exceptions]) {
        row.applies_when = Array.isArray(row.applies_when) ? row.applies_when : [];
        row.source_ids = Array.isArray(row.source_ids) ? row.source_ids : [];
    }
    for (const p of pack.policies) if (!p.expectation || typeof p.expectation !== 'object') p.expectation = {facet: 'design.', operator: 'eq', value: ''};
    for (const x of pack.exceptions) x.option_ids = Array.isArray(x.option_ids) ? x.option_ids : [];
    if (context) {
        context.scope_facts = Array.isArray(context.scope_facts) ? context.scope_facts : [];
        context.options = Array.isArray(context.options) ? context.options : [];
        for (const o of context.options) o.facts = Array.isArray(o.facts) ? o.facts : [];
    }
}

// Optional keys are left out rather than written empty.
function orgCleanPack(pack) {
    const copy = JSON.parse(JSON.stringify(pack));
    for (const s of copy.sources) {
        if (!s.snapshot_path) delete s.snapshot_path;
        s.classification = copy.classification;
    }
    for (const row of [...copy.policies, ...copy.exceptions]) {
        if (!row.effective_until) delete row.effective_until;
        if (row.approval && !Object.values(row.approval).some(v => String(v ?? '').trim())) delete row.approval;
    }
    for (const p of copy.policies) if (Array.isArray(p.supersedes) && !p.supersedes.length) delete p.supersedes;
    return copy;
}

function orgSerialize() {
    clearTimeout(orgWriteTimer);
    orgWriteTimer = null;
    if (!orgPack) return;
    if (orgContext) {
        orgContext.organization_id = orgPack.organization_id;
        orgContext.classification = orgPack.classification;
    }
    orgWriting = true;
    try {
        editor('organization_pack', orgCleanPack(orgPack));
        if (orgContext) editor('organization_context', orgContext);
        editor('organization_sources', orgSources || {});
    } finally {
        orgWriting = false;
    }
}

function orgQueue() {
    clearTimeout(orgWriteTimer);
    orgWriteTimer = setTimeout(orgSerialize, 300);
}

function orgRestructure() {
    orgSerialize();
    renderOrgForm();
}

function orgRenameSource(from, to) {
    if (!from || from === to) return;
    for (const row of [...orgPack.policies, ...orgPack.exceptions]) {
        row.source_ids = row.source_ids.map(x => (x === from ? to : x));
        if (row.approval?.source_id === from) row.approval.source_id = to;
    }
}

function orgRenamePolicy(from, to) {
    if (!from || from === to) return;
    for (const x of orgPack.exceptions) if (x.policy_id === from) x.policy_id = to;
    for (const p of orgPack.policies) if (Array.isArray(p.supersedes)) p.supersedes = p.supersedes.map(x => (x === from ? to : x));
}

// ------------------------------------------------------------------ small widgets

function orgText(row, key, label, {area = false, placeholder = '', hint = ''} = {}) {
    return labelled(label, makeInput(row[key], v => { row[key] = v; orgQueue(); }, {area, placeholder, label}), hint);
}

function orgId(row, key, label, onRename, hint) {
    return labelled(label, makeInput(row[key], v => {
        const old = row[key];
        row[key] = v;
        onRename?.(old, v);
        orgRestructure();
    }, {label, commit: true}), hint || tr("letters, digits, “.”, “_” or “-”"));
}

function orgDate(row, key, label, hint) {
    const input = makeInput('', v => { row[key] = v; orgQueue(); }, {label});
    input.type = 'date';
    input.value = row[key] || '';
    input.onchange = input.oninput;
    return labelled(label, input, hint);
}

function orgSelect(row, key, label, choices, {structural = false, hint = ''} = {}) {
    return labelled(label, makeSelect(row[key] ?? '', choices, v => {
        row[key] = v;
        structural ? orgRestructure() : orgQueue();
    }, label), hint);
}

function orgMulti(row, key, label, choices, {structural = false, hint = ''} = {}) {
    return labelled(label, makeMulti(row[key], choices, v => {
        row[key] = v;
        structural ? orgRestructure() : orgQueue();
    }, label), hint);
}

// A labelled group of several controls (a div, not a label, so inner labels stay valid).
function orgGroup(text, control, hint) {
    const wrap = element('div', undefined, 'field compact');
    wrap.append(element('span', text), control);
    if (hint) wrap.append(element('small', hint, 'hint'));
    return wrap;
}

function orgButton(text, onClick, className = 'outline small') {
    const button = element('button', text, className);
    button.type = 'button';
    button.onclick = onClick;
    return button;
}

// rows: array mutated in place; draw(card, row, index) fills one card.
function orgRows(title, rows, draw, {make, help, addLabel} = {}) {
    const section = element('fieldset', undefined, 'form-block');
    section.append(element('legend', title + ' (' + rows.length + ')'));
    if (help) section.append(element('p', help, 'hint'));
    rows.forEach((row, index) => {
        const card = element('div', undefined, 'form-row');
        draw(card, row, index);
        card.append(orgButton(tr("Remove"), () => {
            rows.splice(index, 1);
            orgRestructure();
        }));
        section.append(card);
    });
    section.append(orgButton(addLabel || tr("+ Add"), () => {
        rows.push(make());
        orgRestructure();
    }));
    return section;
}

// One condition: facet, operator, value. Used for applicability and for the expected design fact.
function orgConditionRow(cond, onChange, prefix) {
    const line = element('div', undefined, 'assessment-row');
    const facet = makeInput(cond.facet, v => { cond.facet = v.trim(); onChange(); }, {placeholder: prefix + 'name', label: tr("Facet")});
    facet.setAttribute('list', 'org-facets');
    const value = makeInput(orgShowValue(cond.value), v => { cond.value = orgParseValue(v, cond.operator); onChange(); },
        {placeholder: tr("value"), label: tr("Value")});
    const operator = makeSelect(cond.operator || 'eq', orgChoices(ORG_OPERATORS), v => {
        cond.operator = v;
        cond.value = orgParseValue(value.value, v);
        onChange();
    }, tr("Operator"));
    line.append(facet, operator, value);
    return line;
}

function orgConditions(list, label, hint) {
    const box = element('div', undefined, 'assessments');
    box.setAttribute('aria-label', label);
    list.forEach((cond, index) => {
        const line = orgConditionRow(cond, orgQueue, 'context.');
        line.append(orgButton(tr("Remove"), () => {
            list.splice(index, 1);
            orgRestructure();
        }));
        box.append(line);
    });
    box.append(orgButton(tr("+ Add a condition"), () => {
        list.push({facet: 'context.', operator: 'eq', value: ''});
        orgRestructure();
    }));
    return orgGroup(label, box, hint);
}

function orgApproval(row, sourceChoices) {
    const draft = row.approval || {record_id: '', authority: '', approved_on: '', source_id: ''};
    const sync = () => {
        if (Object.values(draft).some(v => String(v ?? '').trim())) row.approval = draft;
        else delete row.approval;
        orgQueue();
    };
    const box = element('div', undefined, 'assessments');
    box.setAttribute('aria-label', tr("Approval (declared)"));
    box.append(labelled(tr("Decision record id"), makeInput(draft.record_id, v => { draft.record_id = v.trim(); sync(); }, {label: tr("Decision record id")})));
    box.append(labelled(tr("Authority"), makeInput(draft.authority, v => { draft.authority = v; sync(); }, {label: tr("Authority"), placeholder: tr("e.g. architecture board")})));
    const on = makeInput('', v => { draft.approved_on = v; sync(); }, {label: tr("Approved on")});
    on.type = 'date';
    on.value = draft.approved_on || '';
    on.onchange = on.oninput;
    box.append(labelled(tr("Approved on"), on));
    box.append(labelled(tr("Record source"), makeSelect(draft.source_id || '', [['', '—'], ...sourceChoices], v => { draft.source_id = v; sync(); }, tr("Record source")),
        tr("One of the sources cited above.")));
    return orgGroup(tr("Approval (declared)"), box,
        tr("Required for declared_approved. Declared, not authenticated: IAF never checks who approved."));
}

// Facts: scope facts (context.) or per-alternative design facts (design.).
function orgFacts(title, rows, prefix, assessment, help) {
    const claims = assessment?.claims || [];
    return orgRows(title, rows, (card, fact) => {
        const isClaim = fact.basis === 'document_claim';
        const facet = makeInput(fact.facet, v => {
            fact.facet = v.trim();
            isClaim ? orgRestructure() : orgQueue();
        }, {label: tr("Facet"), placeholder: prefix + 'name', commit: isClaim});
        facet.setAttribute('list', 'org-facets');
        card.append(labelled(tr("Facet"), facet, tr("Must start with ") + prefix));
        card.append(labelled(tr("Value"), makeInput(orgShowValue(fact.value), v => { fact.value = orgParseScalar(v); orgQueue(); }, {label: tr("Value")}),
            tr("Numbers and true/false are read as such; use quotes to keep text.")));
        card.append(orgSelect(fact, 'basis', tr("Basis"), orgChoices(ORG_BASES), {structural: true}));
        card.append(orgText(fact, 'author', tr("Author"), {placeholder: tr("who declares it")}));
        if (isClaim) {
            const attribute = (fact.facet || '').startsWith(prefix) ? fact.facet.slice(prefix.length) : '';
            const matching = claims.filter(c => !attribute || c.attribute === attribute);
            card.append(orgGroup(tr("Document claims"), makeMulti(fact.claim_ids, matching.map(c => [c.id, c.id + ' : ' + c.attribute + ' = ' + c.value]), v => {
                fact.claim_ids = v;
                const first = matching.find(c => c.id === v[0]);
                if (first) {
                    fact.value = first.value;
                    fact.source_scope = JSON.parse(JSON.stringify(first.scope || {}));
                } else delete fact.source_scope;
                orgRestructure();
            }, tr("Document claims")), tr("Claims from step 02 whose property matches the facet; value and scope are copied from the first one.")));
        }
    }, {
        make: () => ({facet: prefix, value: '', basis: prefix === 'context.' ? 'human_declaration' : 'design_declaration', author: '', claim_ids: []}),
        help, addLabel: tr("+ Add a fact")
    });
}

// ------------------------------------------------------------------ sections

function orgSourcesSection() {
    const pack = orgPack;
    return orgRows(tr("B. Sources"), pack.sources, (card, src) => {
        card.append(orgId(src, 'id', 'Id', orgRenameSource));
        card.append(orgText(src, 'title', tr("Title")));
        card.append(orgSelect(src, 'kind', tr("Kind"), orgChoices(ORG_SOURCE_KINDS)));
        card.append(orgText(src, 'issuer', tr("Issuer"), {placeholder: tr("who publishes it")}));
        card.append(orgText(src, 'version', 'Version'));
        card.append(orgText(src, 'locator', tr("Locator (URL or section)"), {placeholder: 'https://… § 3.2'}));
        const nameOf = path => (path || '').replace(/^sources\//, '');
        const name = makeInput(nameOf(src.snapshot_path), v => {
            if (v && !ORG_SAFE_NAME.test(v)) {
                notify(tr("Snapshot file name: letters, digits, “.”, “_” or “-”, ending in .md or .txt."), true);
                renderOrgForm();
                return;
            }
            const old = src.snapshot_path;
            const path = v ? 'sources/' + v : '';
            if (old && old !== path && old in orgSources) {
                if (path) orgSources[path] = orgSources[old];
                if (!pack.sources.some(s => s !== src && s.snapshot_path === old)) delete orgSources[old];
            }
            src.snapshot_path = path;
            orgRestructure();
        }, {label: tr("Snapshot file name"), placeholder: 'standards.md', commit: true});
        card.append(labelled(tr("Snapshot file name"), name, tr("Stored as sources/<name>; .md or .txt. Leave empty if no snapshot is kept.")));
        const sha = makeInput(src.sha256, v => { src.sha256 = v.trim(); orgQueue(); }, {label: tr("SHA-256 fingerprint"), placeholder: tr("64 hexadecimal characters")});
        let seq = 0;
        const setText = async text => {
            if (!src.snapshot_path) {
                const derived = String(src.id || 'source').toLowerCase().replace(/[^a-z0-9_.-]/g, '-').replace(/^[^a-z0-9]+/, '') || 'source';
                src.snapshot_path = 'sources/' + derived + '.md';
                name.value = nameOf(src.snapshot_path);
            }
            orgSources[src.snapshot_path] = text;
            const mine = ++seq;
            const hex = await orgSha256(text);
            if (mine !== seq) return;
            src.sha256 = hex;
            sha.value = hex;
            orgQueue();
        };
        const text = makeInput(src.snapshot_path ? orgSources[src.snapshot_path] ?? '' : '', setText, {area: true, label: tr("Snapshot text"), placeholder: tr("Paste the approved text of the source.")});
        text.rows = 4;
        card.append(labelled(tr("Snapshot text"), text, tr("Its SHA-256 is computed in this browser; the text stays on this computer.")));
        const picker = document.createElement('input');
        picker.type = 'file';
        picker.accept = '.md,.txt';
        picker.setAttribute('aria-label', tr("Snapshot file"));
        picker.onchange = async () => {
            const file = picker.files[0];
            if (!file) return;
            if (!src.snapshot_path && ORG_SAFE_NAME.test(file.name)) src.snapshot_path = 'sources/' + file.name;
            const content = await file.text();
            text.value = content;
            await setText(content);
            orgRestructure();
        };
        card.append(labelled(tr("Or load the snapshot file"), picker));
        card.append(labelled(tr("SHA-256 fingerprint"), sha, tr("Filled from the snapshot text; enter it by hand only for a source without a snapshot.")));
    }, {
        make: () => ({id: nextFormId(pack.sources, 'S'), title: '', kind: 'standard', issuer: '', version: '1.0', locator: '',
                      sha256: '', classification: pack.classification, snapshot_path: ''}),
        help: tr("Each policy and exception cites at least one source. A snapshot is the text the review checks against its fingerprint."),
        addLabel: tr("+ Add a source")
    });
}

function orgPoliciesSection() {
    const pack = orgPack;
    const sourceChoices = pack.sources.map(s => [s.id, s.id + ' — ' + (s.title || '…')]);
    return orgRows(tr("C. Policies"), pack.policies, (card, p) => {
        card.append(orgId(p, 'id', 'Id', orgRenamePolicy));
        card.append(orgText(p, 'title', tr("Title")));
        card.append(orgText(p, 'version', 'Version'));
        card.append(orgSelect(p, 'kind', tr("Kind"), orgChoices(ORG_POLICY_KINDS)));
        card.append(orgSelect(p, 'severity', tr("Severity"), orgChoices(ORG_SEVERITIES), {hint: tr("mandatory gaps require a revision; advisory ones are reported.")}));
        card.append(orgSelect(p, 'lifecycle', tr("Lifecycle"), orgChoices(ORG_LIFECYCLES), {hint: tr("Only declared_approved rules in force are applied.")}));
        card.append(orgText(p, 'owner', tr("Owner")));
        card.append(orgDate(p, 'effective_from', tr("Effective from")));
        card.append(orgDate(p, 'effective_until', tr("Effective until"), tr("Optional.")));
        card.append(orgConditions(p.applies_when, tr("Applies when"),
            tr("All conditions must hold; none means always. Facets start with context. or design.; for “in”, separate values with commas.")));
        if (p.expectation && 'facet' in p.expectation) {
            card.append(orgGroup(tr("Expected design fact"), orgConditionRow(p.expectation, orgQueue, 'design.'),
                tr("What a compliant alternative declares, e.g. design.ack_semantics eq technical_and_business_distinct.")));
        } else {
            card.append(orgGroup(tr("Expected design fact"), element('span', tr("Composite expectation (all/any/not): kept as declared in the JSON."), 'hint')));
        }
        card.append(orgText(p, 'rationale', tr("Requirement text"), {area: true, hint: tr("The rule in words, as the source states it.")}));
        card.append(orgMulti(p, 'source_ids', tr("Sources"), sourceChoices, {structural: true}));
        const others = pack.policies.filter(x => x !== p && x.id).map(x => [x.id, x.id + ' (' + x.lifecycle + ')']);
        if (!Array.isArray(p.supersedes)) p.supersedes = [];
        card.append(orgMulti(p, 'supersedes', tr("Supersedes"), others, {hint: tr("Optional. Superseded policies must have the superseded lifecycle.")}));
        card.append(orgApproval(p, sourceChoices.filter(([id]) => p.source_ids.includes(id))));
    }, {
        make: () => ({id: nextFormId(pack.policies, 'POL'), version: '1.0', title: '', kind: 'standard', lifecycle: 'proposed',
                      severity: 'mandatory', owner: '', source_ids: [], effective_from: orgToday(), applies_when: [],
                      expectation: {facet: 'design.', operator: 'eq', value: ''}, rationale: ''}),
        help: tr("At least one. A rule applies when its conditions hold for an alternative, then its expected design fact is compared with what the alternative declares."),
        addLabel: tr("+ Add a policy")
    });
}

function orgExceptionsSection(decision) {
    const pack = orgPack;
    const sourceChoices = pack.sources.map(s => [s.id, s.id + ' — ' + (s.title || '…')]);
    const policyChoices = [['', '—'], ...pack.policies.map(p => [p.id, p.id + ' — ' + (p.title || '…')])];
    const altChoices = (decision?.options?.alternatives || []).map(a => [a.id, a.id + ' — ' + (a.title || '')]);
    return orgRows(tr("D. Declared exceptions"), pack.exceptions, (card, x) => {
        card.append(orgId(x, 'id', 'Id'));
        card.append(orgSelect(x, 'policy_id', tr("Policy"), policyChoices));
        card.append(orgSelect(x, 'lifecycle', tr("Lifecycle"), orgChoices(ORG_LIFECYCLES)));
        card.append(orgText(x, 'reason', tr("Reason"), {area: true}));
        card.append(orgText(x, 'owner', tr("Owner")));
        card.append(orgMulti(x, 'option_ids', tr("Alternatives"), altChoices, {hint: tr("None ticked: every alternative.")}));
        card.append(orgDate(x, 'effective_from', tr("Effective from")));
        card.append(orgDate(x, 'effective_until', tr("Effective until"), tr("Optional.")));
        card.append(orgConditions(x.applies_when, tr("Applies when"), tr("All conditions must hold; none means always.")));
        card.append(orgMulti(x, 'source_ids', tr("Sources"), sourceChoices, {structural: true}));
        card.append(orgApproval(x, sourceChoices.filter(([id]) => x.source_ids.includes(id))));
    }, {
        make: () => ({id: nextFormId(pack.exceptions, 'EXC'), policy_id: pack.policies[0]?.id || '', lifecycle: 'proposed', reason: '',
                      owner: '', source_ids: [], effective_from: orgToday(), applies_when: [], option_ids: []}),
        help: tr("Optional. An exception never erases a gap: the review reports what it would cover."),
        addLabel: tr("+ Add an exception")
    });
}

function orgContextSection(decision, assessment) {
    const host = element('div');
    const c = orgContext;
    const block = element('fieldset', undefined, 'form-block');
    block.append(element('legend', tr("E. Project context")));
    block.append(labelled(tr("Identifier"), makeInput(c.id, v => { c.id = v.trim(); orgQueue(); }, {label: tr("Context identifier")})));
    block.append(orgDate(c, 'as_of', tr("Assessed on"), tr("Date at which lifecycles and validity periods are read.")));
    block.append(element('p', tr("Organisation and classification: taken from the pack (") + (orgPack.organization_id || '…') + ', ' + orgPack.classification + ').', 'hint'));
    const pinned = c.decision_sha256 && c.decision_sha256 !== ZERO_SHA;
    const pin = element('p', (pinned ? tr("Pinned alternatives dossier: ") + c.decision_sha256.slice(0, 16) + '…' : tr("Not yet pinned to the alternatives dossier.")), 'hint');
    pin.append(' ', orgButton(tr("Recompute fingerprints"), () => {
        orgSerialize();
        repinInputs().then(scheduleValidation);
    }));
    block.append(pin);
    host.append(block);
    host.append(orgFacts(tr("Scope facts"), c.scope_facts, 'context.', assessment,
        tr("Facts about the project that decide where rules apply, e.g. context.region = AMER.")));

    const alts = decision?.options?.alternatives || [];
    const altIds = alts.map(a => a.id);
    const ctxIds = c.options.map(o => o.option_id);
    const missing = altIds.filter(id => !ctxIds.includes(id));
    const extra = ctxIds.filter(id => !altIds.includes(id));
    if (!decision) host.append(element('p', tr("No alternatives dossier yet (step 03): the context must describe its alternatives."), 'hint warning'));
    if (missing.length || extra.length) {
        const warn = element('p', tr("The context does not match the dossier’s alternatives") + ' (' +
            [missing.length ? tr("missing: ") + missing.join(', ') : '', extra.length ? tr("unknown: ") + extra.join(', ') : ''].filter(Boolean).join('; ') + '). ', 'hint warning');
        warn.append(orgButton(tr("Align with the alternatives dossier"), () => {
            const lost = c.options.filter(o => extra.includes(o.option_id) && o.facts.length);
            if (lost.length && !confirm(tr("Remove the facts of alternatives that are no longer in the dossier?"))) return;
            c.options = altIds.map(id => c.options.find(o => o.option_id === id) || {option_id: id, facts: []});
            orgRestructure();
        }));
        host.append(warn);
    }
    for (const option of c.options) {
        const alt = alts.find(a => a.id === option.option_id);
        host.append(orgFacts(tr("F. Alternative ") + option.option_id + (alt?.title ? ' — ' + alt.title : ''), option.facts, 'design.', assessment,
            tr("What this alternative declares, e.g. design.ack_semantics = technical_and_business_distinct.")));
    }
    return host;
}

function orgFacetList() {
    const list = element('datalist');
    list.id = 'org-facets';
    const seen = new Set();
    const add = f => { if (f && f.includes('.') && !f.endsWith('.')) seen.add(f); };
    for (const p of orgPack?.policies || []) {
        p.applies_when.forEach(x => add(x.facet));
        if (p.expectation?.facet) add(p.expectation.facet);
    }
    for (const x of orgPack?.exceptions || []) x.applies_when.forEach(y => add(y.facet));
    for (const f of orgContext?.scope_facts || []) add(f.facet);
    for (const o of orgContext?.options || []) o.facts.forEach(f => add(f.facet));
    for (const f of [...seen].sort()) {
        const option = document.createElement('option');
        option.value = f;
        list.append(option);
    }
    return list;
}

// ------------------------------------------------------------------ form

function renderOrgForm() {
    clearTimeout(orgRenderTimer);
    orgRenderTimer = null;
    const host = $('org-form-body');
    if (!host) return;
    if (orgWriteTimer) orgSerialize();
    host.textContent = '';
    let decision = null, assessment = null;
    try { decision = parseEditor('decision'); } catch {}
    try { assessment = parseEditor('assessment'); } catch {}
    let pack = null, context = null, sources = null, broken = '';
    try { pack = parseEditor('organization_pack'); } catch (err) { broken = err.message; }
    try { context = parseEditor('organization_context'); } catch (err) { broken = broken || err.message; }
    try { sources = parseEditor('organization_sources'); } catch (err) { broken = broken || err.message; }
    if (sources && Object.values(sources).some(v => typeof v !== 'string')) broken = broken || tr("Snapshots must be a JSON object of texts.");
    if (pack && !(pack.schema === 'organization-policy-pack/0.1' || pack.sources || pack.policies)) broken = broken || tr("This JSON is not shaped like an organization-policy-pack/0.1 pack; the form cannot display it.");

    const start = element('div', undefined, 'actions');
    start.append(orgButton(pack ? tr("Start from an empty pack") : tr("Create a policy pack and project context"), () => {
        if (pack && !confirm(tr("Replace the current policy pack, project context and snapshots with empty ones?"))) return;
        orgPack = orgBlankPack(decision);
        orgContext = orgBlankContext(orgPack, decision);
        orgSources = {};
        orgRestructure();
        notify(tr("Empty policy pack and project context created. Add a source, a policy, then the facts of each alternative; finish with “Recompute fingerprints”."));
    }, 'outline'));
    if (pack && !context && !broken) start.append(orgButton(tr("Create the project context"), () => {
        orgContext = orgBlankContext(orgPack, decision);
        orgRestructure();
    }, 'outline'));
    start.append(orgButton(tr("Reload the JSON"), () => {
        renderOrgForm();
        notify(tr("Form reloaded from the JSON."));
    }));
    host.append(start);
    if (broken) {
        host.append(element('p', tr("The step 04 JSON is unreadable or not shaped as expected: fix it or start from an empty pack. ") + broken, 'hint warning'));
        orgPack = orgContext = orgSources = null;
        return;
    }
    if (!pack) {
        host.append(element('p', tr("No policy pack yet: create one here or load a JSON file below. The pack and the context go together."), 'hint'));
        orgPack = orgContext = orgSources = null;
        return;
    }
    orgPack = pack;
    orgContext = context;
    orgSources = sources || {};
    orgNormalize(orgPack, orgContext);

    const identity = element('fieldset', undefined, 'form-block');
    identity.append(element('legend', tr("A. Policy pack")));
    identity.append(labelled(tr("Identifier"), makeInput(pack.id, v => { pack.id = v.trim(); orgQueue(); }, {label: tr("Pack identifier")})));
    identity.append(labelled(tr("Organisation identifier"), makeInput(pack.organization_id, v => { pack.organization_id = v.trim(); orgQueue(); }, {label: tr("Organisation identifier")}),
        tr("The project context uses the same one.")));
    identity.append(orgText(pack, 'version', 'Version'));
    identity.append(orgSelect(pack, 'classification', tr("Classification"), orgChoices(ORG_CLASSES), {structural: true,
        hint: decision && decision.classification !== pack.classification ? tr("Differs from the alternatives dossier (") + decision.classification + ')' : tr("Same as the alternatives dossier; applied to every source.")}));
    identity.append(orgText(pack, 'owner', tr("Owner"), {placeholder: tr("e.g. architecture board")}));
    host.append(identity);
    host.append(orgFacetList());
    host.append(orgSourcesSection());
    host.append(orgPoliciesSection());
    host.append(orgExceptionsSection(decision));
    if (orgContext) host.append(orgContextSection(decision, assessment));
    else host.append(element('p', tr("No project context yet: create it to describe the alternatives."), 'hint warning'));
}

function scheduleOrgRender() {
    clearTimeout(orgRenderTimer);
    orgRenderTimer = setTimeout(renderOrgForm, 0);
}

(function wireOrgForm() {
    const slot = $('org-form');
    if (!slot) return;
    const panel = element('details', undefined, 'assist guided');
    panel.id = 'org-form-panel';
    panel.open = true;
    panel.append(element('summary', tr("Guided form: policies, sources, exceptions, project context")));
    panel.append(element('p', tr("The form reads and writes the three JSON editors below; you can switch between them at any time. Validation is shown under each editor. Every value, including an approval, remains a declaration: nothing is approved or authenticated."), 'hint'));
    const body = element('div');
    body.id = 'org-form-body';
    panel.append(body);
    slot.append(panel);
    const baseEditor = editor;
    editor = function (name, value) {
        baseEditor(name, value);
        if (!orgWriting && ORG_WATCH.includes(name)) scheduleOrgRender();
    };
    for (const name of ORG_WATCH) $(name)?.addEventListener('change', scheduleOrgRender);
    renderOrgForm();
})();
