'use strict';
// v1.22 (T-E01): guided form over the decision JSON, and live validation of every editor.
// The JSON editors stay the single source of truth: the form reads them, edits a copy and
// writes it back. Fields the form does not show (e.g. brief.constraints) are kept untouched.
// No remote request; nothing is approved; every value remains a human declaration.

const KINDS = ['receive', 'transform', 'invoke', 'emit'];
const KIND_LABELS = {receive: tr("receive"), transform: tr("transformation"), invoke: tr("call"), emit: tr("emit")};
const ASSESSMENT_LABELS = {favorable: tr("favourable"), unfavorable: tr("unfavourable"), uncertain: tr("uncertain")};
const ZERO_SHA = '0'.repeat(64);

let formDecision = null;    // working copy shown by the form
let formWriteTimer = null;

const CODE_HINTS = {
    CONTRACT_INVALID: tr("missing or malformed field"),
    INPUT_MALFORMED: tr("unexpected structure"),
    DESIGN_BASIS: tr("the need changed: click “Recompute fingerprints”"),
    DECISION_STALE_SOURCE: tr("the assessment changed: click “Recompute fingerprints”"),
    DECISION_CLASSIFICATION: tr("the classification must be the assessment’s"),
    DECISION_CRITERIA: tr("each criterion must have exactly one link to controls"),
    DECISION_REFERENCE: tr("unknown or duplicate reference"),
    DECISION_UNRELATED_EVIDENCE: tr("the cited evidence is not about a fact required by the criterion’s controls"),
    DESIGN_REFERENCE: tr("unknown reference in the need"),
    DESIGN_DUPLICATE: tr("duplicate identifier"),
    DESIGN_COMPARISON: tr("each alternative must assess exactly all criteria"),
    DESIGN_CYCLE: tr("dependencies between steps form a cycle"),
    ORG_SOURCE: tr("source snapshot missing or different from its fingerprint"),
    ASSESSMENT_SCHEMA: tr("malformed assessment"),
    DEPENDENCIES_REFERENCE: tr("the dependencies refer to a criterion or alternative missing from the dossier"),
    DOSSIER_OPTION: tr("the design details must cover the dossier’s proposed option"),
    ORG_OPTIONS: tr("the organisation context must describe exactly the dossier’s alternatives"),
    ORG_STALE: tr("the organisation context pins another dossier version: recompute the fingerprints"),
    ORG_SOURCE_TAMPERED: tr("a source snapshot no longer matches its fingerprint"),
    DEPENDENCIES_STALE: tr("the dependencies pin another dossier version: recompute the fingerprints"),
    WARRANT_STALE: tr("the technical constraints pin another version: recompute the fingerprints"),
    DOSSIER_STALE: tr("the design details pin another version: recompute the fingerprints"),
    STRESS_STALE_DECISION: tr("the scenarios pin another dossier version: recompute the fingerprints"),
    STRESS_REFERENCE: tr("a risk scenario refers to an element missing from the dossier"),
};
const SKIP_LABELS = {
    SOURCE_REQUIRED: tr("to check after loading the PowerPoint"),
    DECISION_REQUIRED: tr("to check once the alternatives dossier is valid"),
    ASSESSMENT_REQUIRED: tr("to check once the assessment is valid"),
    ORGANIZATION_PACK_REQUIRED: tr("also provide the policy pack"),
    ORGANIZATION_PACK_INVALID: tr("to check once the policy pack is valid"),
};

// ------------------------------------------------------------------ live validation

let validateTimer = null;
let validateSeq = 0;

function validityBox(name) {
    let box = $('valid-' + name);
    if (!box && $(name)) {
        box = element('p', '', 'validity');
        box.id = 'valid-' + name;
        box.setAttribute('role', 'status');
        $(name).insertAdjacentElement('afterend', box);
    }
    return box;
}

function scheduleValidation() {
    clearTimeout(validateTimer);
    validateTimer = setTimeout(validateNow, 700);
}

async function validateNow() {
    const seq = ++validateSeq;
    const payload = {};
    const local = {};
    for (const name of EDITORS) {
        const text = $(name).value.trim();
        if (!text) {
            local[name] = null;
            continue;
        }
        try {
            const value = JSON.parse(text);
            if (name === 'organization_sources') payload.organization_sources = value;
            else payload[name] = value;
        } catch (err) {
            local[name] = {status: 'INVALID', code: 'JSON', message: tr("Unreadable JSON: ") + err.message};
        }
    }
    if (source) payload.source = source;
    let answer = {fields: {}};
    if (Object.keys(payload).some(k => k !== 'source' && k !== 'organization_sources')) {
        try {
            answer = await api('/api/review/validate', payload);
        } catch (err) {
            answer = {fields: {}, error: err.message};
        }
    }
    if (seq !== validateSeq) return; // a newer check is running
    for (const name of EDITORS) {
        const box = validityBox(name);
        if (!box) continue;
        const row = local[name] !== undefined ? local[name] : answer.fields[name];
        box.textContent = '';
        box.className = 'validity';
        if (!row) continue;
        if (row.status === 'VALID') {
            box.classList.add('ok');
            box.textContent = tr("✓ Valid against the contract")
                + (row.scope ? tr(" (structure only: load the PowerPoint to check quotations)") : '')
                + (row.pair ? tr("; also provide the project context") : '') + tr(". Valid does not mean approved.");
        } else if (row.status === 'NOT_CHECKED') {
            box.classList.add('pending');
            box.textContent = '… ' + (SKIP_LABELS[row.code] || row.code);
        } else {
            box.classList.add('bad');
            const hint = CODE_HINTS[row.code];
            box.append(element('strong', '✗ ' + (hint ? hint.charAt(0).toUpperCase() + hint.slice(1) : tr("Invalid"))));
            box.append(' — ');
            box.append(element('code', row.code + ' : ' + row.message));
            if (/^(DESIGN_BASIS|DECISION_STALE_SOURCE)$|_STALE/.test(row.code)) {
                const button = element('button', tr("Recompute fingerprints"), 'outline small');
                button.type = 'button';
                button.onclick = () => repinInputs().then(scheduleValidation);
                box.append(' ', button);
            }
        }
    }
    if (answer.error) notify(tr("Validation unavailable: ") + answer.error, true);
}

// ------------------------------------------------------------------ small widgets

function idsOf(rows) {
    return (rows || []).map(r => r.id).filter(Boolean);
}

function makeInput(value, onInput, {area = false, placeholder = '', label = '', commit = false} = {}) {
    const input = document.createElement(area ? 'textarea' : 'input');
    if (area) input.rows = 2;
    input.value = value ?? '';
    input.placeholder = placeholder;
    if (label) input.setAttribute('aria-label', label);
    // Identifiers are committed on change (blur/Enter): renaming re-renders the form.
    if (commit) input.onchange = () => onInput(input.value.trim());
    else input.oninput = () => onInput(input.value);
    return input;
}

// Renaming an identifier updates every reference to it, so a typo fix does not break links.
function renameRefs(d, kind, from, to) {
    if (!from || from === to) return;
    const swap = list => (list || []).map(x => (x === from ? to : x));
    const b = d.brief;
    if (kind === 'requirement') {
        for (const s of [...b.steps, ...b.constraints]) s.requirement_ids = swap(s.requirement_ids);
        for (const c of criteriaWorking || []) c.requirement_ids = swap(c.requirement_ids);
    } else if (kind === 'participant') {
        for (const s of b.steps) {
            if (s.source === from) s.source = to;
            if (s.target === from) s.target = to;
        }
    } else if (kind === 'contract') {
        for (const s of b.steps) s.contract_ids = swap(s.contract_ids);
    } else if (kind === 'step') {
        for (const dep of b.dependencies) {
            if (dep.before === from) dep.before = to;
            if (dep.after === from) dep.after = to;
        }
    } else if (kind === 'criterion') {
        for (const alt of d.options.alternatives) for (const a of alt.assessments || []) if (a.criterion_id === from) a.criterion_id = to;
        for (const x of d.evidence_bindings) if (x.criterion_id === from) x.criterion_id = to;
    } else if (kind === 'option') {
        for (const x of d.evidence_bindings) if (x.option_id === from) x.option_id = to;
        if (d.options.proposed_option === from) d.options.proposed_option = to;
    }
}

function makeSelect(value, choices, onChange, label) {
    const select = document.createElement('select');
    if (label) select.setAttribute('aria-label', label);
    for (const [v, text] of choices) {
        const option = element('option', text);
        option.value = v;
        select.append(option);
    }
    select.value = value ?? '';
    select.onchange = () => onChange(select.value);
    return select;
}

function makeMulti(selected, choices, onChange, label) {
    // Checkbox list: no hidden multi-select semantics, readable in jsdom and by screen readers.
    const box = element('div', undefined, 'multi');
    if (label) box.setAttribute('aria-label', label);
    const current = new Set(selected || []);
    if (!choices.length) box.append(element('span', tr("no choice available"), 'hint'));
    for (const [v, text] of choices) {
        const wrap = element('label', undefined, 'check');
        const input = document.createElement('input');
        input.type = 'checkbox';
        input.value = v;
        input.checked = current.has(v);
        input.onchange = () => {
            input.checked ? current.add(v) : current.delete(v);
            onChange(choices.map(c => c[0]).filter(x => current.has(x)));
        };
        wrap.append(input, ' ' + text);
        box.append(wrap);
    }
    return box;
}

const toLines = value => (value || []).join('\n');
const fromLines = text => text.split('\n').map(x => x.trim()).filter(Boolean);

function labelled(text, control, hint) {
    const wrap = element('label', undefined, 'field compact');
    wrap.append(element('span', text));
    wrap.append(control);
    if (hint) wrap.append(element('small', hint, 'hint'));
    return wrap;
}

// rows: array mutated in place; fields: [{key, label, type, choices, hint, placeholder}]
function rowsEditor(title, rows, fields, {prefix, min = 0, help, onStructure} = {}) {
    const section = element('fieldset', undefined, 'form-block');
    section.append(element('legend', title + ' (' + rows.length + ')'));
    if (help) section.append(element('p', help, 'hint'));
    rows.forEach((row, index) => {
        const card = element('div', undefined, 'form-row');
        for (const f of fields) {
            const set = value => {
                const old = row[f.key];
                row[f.key] = value;
                if (f.key === 'id' && f.rename) renameRefs(formDecision, f.rename, old, value);
                if (f.structural) onStructure?.(); else queueFormWrite();
            };
            let control;
            const choices = typeof f.choices === 'function' ? f.choices(row) : f.choices;
            if (f.type === 'select') control = makeSelect(row[f.key], choices, set, f.label);
            else if (f.type === 'multi') control = makeMulti(row[f.key], choices, set, f.label);
            else if (f.type === 'lines') control = makeInput(toLines(row[f.key]), v => {
                row[f.key] = fromLines(v);
                queueFormWrite();
            }, {area: true, placeholder: tr("one entry per line"), label: f.label});
            else control = makeInput(row[f.key], set, {area: f.type === 'area', placeholder: f.placeholder || '', label: f.label,
                                                       commit: f.key === 'id' && f.structural});
            card.append(labelled(f.label, control, f.hint));
        }
        const remove = element('button', tr("Remove"), 'outline small');
        remove.type = 'button';
        remove.disabled = rows.length <= min;
        remove.onclick = () => {
            rows.splice(index, 1);
            onStructure?.();
        };
        card.append(remove);
        section.append(card);
    });
    const add = element('button', tr("+ Add"), 'outline small');
    add.type = 'button';
    add.onclick = () => {
        const row = {};
        for (const f of fields) row[f.key] = f.type === 'multi' || f.type === 'lines' ? [] : f.type === 'select' ? (f.default ?? '') : '';
        if (prefix) row.id = nextFormId(rows, prefix);
        rows.push(row);
        onStructure?.();
    };
    section.append(add);
    return section;
}

function nextFormId(rows, prefix) {
    const used = new Set(idsOf(rows));
    let n = rows.length + 1;
    while (used.has(prefix + '-' + n)) n += 1;
    return prefix + '-' + n;
}

// ------------------------------------------------------------------ decision model

function blankDecision(assessment) {
    return {
        schema: 'architecture-decision-evaluation/0.1',
        id: 'decision-' + (assessment?.id || 'review'),
        title: 'Alternatives — ' + (assessment?.title || tr("review")),
        classification: assessment?.classification || 'synthetic',
        assessment_sha256: ZERO_SHA,
        brief: {
            schema: 'design-brief/0.1', id: 'brief-1', name: '', objective: '',
            requirements: [], participants: [], contracts: [], steps: [],
            dependencies: [], constraints: [], unknowns: []
        },
        options: {
            schema: 'design-options/0.1', brief_sha256: ZERO_SHA, question: '',
            criteria: [], alternatives: [], proposed_option: null, consequences: [], revisit_when: []
        },
        criterion_links: [],
        evidence_bindings: []
    };
}

function factKey(subject, attribute, scope) {
    return JSON.stringify([subject, attribute, Object.keys(scope || {}).sort().map(k => [k, scope[k]])]);
}

// Claims that can support a criterion: those whose fact key is required by its controls.
function compatibleClaims(assessment, controlIds) {
    if (!assessment) return [];
    const keys = new Set();
    for (const c of assessment.controls || []) {
        if (!controlIds.includes(c.id)) continue;
        for (const f of c.required_facts || []) keys.add(factKey(f.subject, f.attribute, f.scope));
    }
    return (assessment.claims || []).filter(c => keys.has(factKey(c.subject, c.attribute, c.scope)));
}

// Criteria are edited as one row joining options.criteria and criterion_links.
function criteriaRows(d) {
    const links = Object.fromEntries((d.criterion_links || []).map(l => [l.criterion_id, l]));
    return (d.options.criteria || []).map(c => ({
        id: c.id, description: c.description,
        importance: links[c.id]?.importance || 'mandatory', owner: links[c.id]?.owner || '',
        question: links[c.id]?.question || '', requirement_ids: links[c.id]?.requirement_ids || [],
        control_ids: links[c.id]?.control_ids || []
    }));
}

function storeCriteria(d, rows) {
    d.options.criteria = rows.map(r => ({id: r.id, description: r.description}));
    d.criterion_links = rows.map(r => ({
        criterion_id: r.id, importance: r.importance, requirement_ids: r.requirement_ids,
        control_ids: r.control_ids, owner: r.owner, question: r.question
    }));
    const ids = rows.map(r => r.id);
    // Keep every alternative aligned on exactly the declared criteria (DESIGN_COMPARISON).
    for (const alt of d.options.alternatives) {
        const old = Object.fromEntries((alt.assessments || []).map(a => [a.criterion_id, a]));
        alt.assessments = ids.map(id => old[id] || {criterion_id: id, assessment: 'uncertain', rationale: ''});
    }
    d.evidence_bindings = d.evidence_bindings.filter(b => ids.includes(b.criterion_id));
}

let criteriaWorking = null;

function serializeForm() {
    if (!formDecision) return;
    if (criteriaWorking) storeCriteria(formDecision, criteriaWorking);
    const altIds = formDecision.options.alternatives.map(a => a.id);
    formDecision.evidence_bindings = formDecision.evidence_bindings.filter(b => altIds.includes(b.option_id));
    if (formDecision.options.proposed_option && !altIds.includes(formDecision.options.proposed_option)) formDecision.options.proposed_option = null;
    if ($('form-chain-steps')?.checked) {
        const steps = formDecision.brief.steps.map(s => s.id);
        formDecision.brief.dependencies = steps.slice(1).map((id, i) => ({before: steps[i], after: id}));
    }
    editor('decision', formDecision);
}

function queueFormWrite() {
    clearTimeout(formWriteTimer);
    formWriteTimer = setTimeout(serializeForm, 300);
}

function restructure() {
    serializeForm();
    renderDecisionForm();
}

// ------------------------------------------------------------------ decision form

function renderDecisionForm() {
    const host = $('decision-form');
    if (!host) return;
    host.textContent = '';
    let assessment = null;
    try {
        assessment = parseEditor('assessment');
    } catch {}
    let current = null;
    try {
        current = parseEditor('decision');
    } catch (err) {
        host.append(element('p', tr("The alternatives dossier JSON is unreadable: fix it or start from an empty dossier. ") + err.message, 'hint warning'));
    }
    const start = element('div', undefined, 'actions');
    const blank = element('button', current ? tr("Start from an empty dossier") : tr("Create an alternatives dossier"), 'outline');
    blank.type = 'button';
    blank.onclick = () => {
        if (current && !confirm(tr("Replace the current alternatives dossier with an empty one?"))) return;
        formDecision = blankDecision(assessment);
        criteriaWorking = null;
        serializeForm();
        renderDecisionForm();
        const dependent = ['stress', 'dependencies', 'technical_warrants', 'design_details', 'organization_context'].filter(n => $(n)?.value.trim());
        notify(tr("Empty alternatives dossier created. Fill in the need, then the criteria, the alternatives and the evidence links.")
            + (dependent.length ? tr(" Warning: ") + dependent.join(', ') + tr(" still refer(s) to the previous alternatives; see their validation.") : ''));
    };
    start.append(blank);
    host.append(start);
    if (!current) {
        host.append(element('p', tr("No dossier yet: create one, load a JSON file or generate a skeleton from the style."), 'hint'));
        formDecision = null;
        return;
    }
    if (!current.brief || !current.options || !Array.isArray(current.criterion_links) || !Array.isArray(current.evidence_bindings)) {
        host.append(element('p', tr("This JSON is not shaped like an architecture-decision-evaluation/0.1 dossier; the form cannot display it."), 'hint warning'));
        formDecision = null;
        return;
    }
    formDecision = current;
    const d = formDecision;
    for (const key of ['requirements', 'participants', 'contracts', 'steps', 'dependencies', 'constraints', 'unknowns']) d.brief[key] = d.brief[key] || [];
    for (const key of ['criteria', 'alternatives', 'consequences', 'revisit_when']) d.options[key] = d.options[key] || [];
    criteriaWorking = criteriaRows(d);

    // 1. Identity
    const identity = element('fieldset', undefined, 'form-block');
    identity.append(element('legend', '1. Dossier'));
    identity.append(labelled(tr("Identifier"), makeInput(d.id, v => { d.id = v; queueFormWrite(); }, {label: tr("Dossier identifier")}), tr("letters, digits, “.”, “_” or “-”")));
    identity.append(labelled(tr("Title"), makeInput(d.title, v => { d.title = v; queueFormWrite(); }, {label: tr("Dossier title")})));
    identity.append(element('p', tr("Classification: ") + d.classification + (assessment && assessment.classification !== d.classification ? tr(" (differs from the assessment: ") + assessment.classification + ')' : tr(" (taken from the assessment)")), 'hint'));
    host.append(identity);

    // 2. Need
    const b = d.brief;
    const need = element('fieldset', undefined, 'form-block');
    need.append(element('legend', tr("2. Need")));
    need.append(labelled(tr("Need name"), makeInput(b.name, v => { b.name = v; queueFormWrite(); }, {label: tr("Need name")})));
    need.append(labelled(tr("Objective"), makeInput(b.objective, v => { b.objective = v; queueFormWrite(); }, {area: true, label: tr("Objective")})));
    host.append(need);
    const reqChoices = () => b.requirements.map(r => [r.id, r.id + ' — ' + (r.statement || '…')]);
    const partChoices = () => [['', '—'], ...b.participants.map(p => [p.id, p.id + ' (' + (p.role || '…') + ')'])];
    const contractChoices = () => b.contracts.map(c => [c.id, c.id + ' ' + (c.version || '')]);
    host.append(rowsEditor(tr("Requirements"), b.requirements, [
        {key: 'id', label: 'Id', structural: true, rename: 'requirement'},
        {key: 'statement', label: tr("Statement")},
        {key: 'acceptance', label: tr("Acceptance criterion")}
    ], {prefix: 'req', onStructure: restructure, help: tr("At least one. Criteria and steps refer to it.")}));
    host.append(rowsEditor('Participants', b.participants, [
        {key: 'id', label: 'Id', structural: true, rename: 'participant'},
        {key: 'role', label: tr("Role")}
    ], {prefix: 'participant', onStructure: restructure, help: tr("At least two: sender, mediation, target system…")}));
    host.append(contractsEditor(b));
    host.append(rowsEditor(tr("Steps"), b.steps, [
        {key: 'id', label: 'Id', structural: true, rename: 'step'},
        {key: 'kind', label: tr("Kind"), type: 'select', choices: KINDS.map(k => [k, KIND_LABELS[k]]), default: 'receive'},
        {key: 'source', label: tr("From"), type: 'select', choices: partChoices},
        {key: 'target', label: tr("To"), type: 'select', choices: partChoices},
        {key: 'contract_ids', label: tr("Contracts"), type: 'multi', choices: contractChoices},
        {key: 'requirement_ids', label: tr("Covered requirements"), type: 'multi', choices: reqChoices}
    ], {prefix: 'step', onStructure: restructure, help: tr("At least one step, with at least one contract and one requirement.")}));
    const chain = element('label', undefined, 'check');
    const chainBox = document.createElement('input');
    chainBox.type = 'checkbox';
    chainBox.id = 'form-chain-steps';
    const expected = b.steps.slice(1).map((s, i) => b.steps[i].id + '>' + s.id).join(',');
    chainBox.checked = b.dependencies.map(x => x.before + '>' + x.after).join(',') === expected;
    chainBox.onchange = () => {
        if (!chainBox.checked) b.dependencies = [];
        queueFormWrite();
    };
    chain.append(chainBox, tr(" Steps follow the order of the list (dependencies generated). Untick to keep them as the JSON declares them."));
    host.append(chain);
    host.append(rowsEditor(tr("Unknowns"), b.unknowns, [
        {key: 'id', label: 'Id'},
        {key: 'question', label: tr("Open question")},
        {key: 'owner', label: tr("Who answers it")}
    ], {prefix: 'unknown', onStructure: restructure}));
    if (b.constraints.length) host.append(element('p', b.constraints.length + tr(" constraint(s) declared in the JSON, kept as they are."), 'hint'));

    // 3. Criteria
    const controls = (assessment?.controls || []).map(c => [c.id, c.id + ' — ' + (c.title || '') + ' (' + (c.priority || '?') + ')']);
    host.append(rowsEditor(tr("3. Comparison criteria"), criteriaWorking, [
        {key: 'id', label: 'Id', structural: true, rename: 'criterion'},
        {key: 'description', label: 'Description'},
        {key: 'importance', label: tr("Importance"), type: 'select', choices: [['mandatory', tr("mandatory")], ['tradeoff', tr("trade-off")]], default: 'mandatory'},
        {key: 'owner', label: tr("Owner")},
        {key: 'question', label: tr("Question to investigate")},
        {key: 'requirement_ids', label: tr("Requirements"), type: 'multi', choices: reqChoices},
        {key: 'control_ids', label: tr("Assessment controls"), type: 'multi', choices: controls, structural: true,
         hint: tr("Evidence admitted for this criterion is the facts required by these controls.")}
    ], {prefix: 'criterion', onStructure: restructure, help: tr("Each criterion must be linked to at least one requirement and at least one control from step 02.")}));

    // 4. Alternatives
    host.append(alternativesEditor(d));

    // 5. Evidence bindings
    host.append(bindingsEditor(d, assessment));

    // 6. Conclusion
    const end = element('fieldset', undefined, 'form-block');
    end.append(element('legend', tr("6. Question and follow-up")));
    end.append(labelled(tr("Question settled by this dossier"), makeInput(d.options.question, v => { d.options.question = v; queueFormWrite(); }, {area: true, label: 'Question'})));
    end.append(labelled(tr("Proposed option"), makeSelect(d.options.proposed_option || '', [['', tr("none (comparison only)")], ...d.options.alternatives.map(a => [a.id, a.id + ' — ' + (a.title || '')])],
        v => { d.options.proposed_option = v || null; queueFormWrite(); }, tr("Proposed option")), tr("A proposal, not an approval.")));
    end.append(labelled(tr("Consequences"), makeInput(toLines(d.options.consequences), v => { d.options.consequences = fromLines(v); queueFormWrite(); }, {area: true, placeholder: tr("one per line"), label: tr("Consequences")}), tr("At least one.")));
    end.append(labelled(tr("Revisit if…"), makeInput(toLines(d.options.revisit_when), v => { d.options.revisit_when = fromLines(v); queueFormWrite(); }, {area: true, placeholder: tr("one condition per line"), label: tr("Revisit if")}), tr("At least one.")));
    host.append(end);
}

function contractsEditor(b) {
    const section = rowsEditor(tr("Exchange contracts"), b.contracts, [
        {key: 'id', label: 'Id', structural: true, rename: 'contract'},
        {key: 'version', label: 'Version'},
        {key: 'format', label: 'Format', placeholder: 'JSON, XML, EDIFACT…'},
        {key: 'sha256', label: tr("SHA-256 fingerprint"), placeholder: tr("64 hexadecimal characters"), hint: tr("Or choose the contract file below: the fingerprint is computed on this computer, the file is not sent.")}
    ], {prefix: 'contract', onStructure: () => restructure(), help: tr("At least one. Schema, specification or message example.")});
    section.querySelectorAll('.form-row').forEach((card, index) => {
        const picker = document.createElement('input');
        picker.type = 'file';
        picker.setAttribute('aria-label', tr("Contract file ") + (b.contracts[index]?.id || ''));
        picker.onchange = async () => {
            const file = picker.files[0];
            if (!file) return;
            const bytes = await file.arrayBuffer();
            const hash = await crypto.subtle.digest('SHA-256', bytes);
            b.contracts[index].sha256 = [...new Uint8Array(hash)].map(x => x.toString(16).padStart(2, '0')).join('');
            restructure();
            notify(tr("Contract fingerprint computed locally (") + file.name + ').');
        };
        card.insertBefore(labelled(tr("Contract file"), picker), card.lastElementChild);
    });
    return section;
}

function alternativesEditor(d) {
    const section = element('fieldset', undefined, 'form-block');
    const alts = d.options.alternatives;
    section.append(element('legend', '4. Alternatives (' + alts.length + ')'));
    section.append(element('p', tr("At least two. Each alternative gives its assessment on each criterion; “uncertain” is the honest value while nothing is proven."), 'hint'));
    alts.forEach((alt, index) => {
        const card = element('div', undefined, 'form-row');
        const set = (key, structural) => value => {
            const old = alt[key];
            alt[key] = value;
            if (key === 'id') renameRefs(d, 'option', old, value);
            structural ? restructure() : queueFormWrite();
        };
        card.append(labelled('Id', makeInput(alt.id, set('id', true), {label: tr("Alternative id"), commit: true})));
        card.append(labelled(tr("Title"), makeInput(alt.title, set('title'), {label: tr("Alternative title")})));
        card.append(labelled('Description', makeInput(alt.description, set('description'), {area: true, label: 'Description'})));
        for (const [key, label] of [['benefits', tr("Benefits (at least one)")], ['drawbacks', tr("Drawbacks (at least one)")], ['assumptions', tr("Assumptions")]]) {
            card.append(labelled(label, makeInput(toLines(alt[key]), v => { alt[key] = fromLines(v); queueFormWrite(); }, {area: true, placeholder: tr("one per line"), label})));
        }
        const table = element('div', undefined, 'assessments');
        for (const a of alt.assessments || []) {
            const row = element('div', undefined, 'assessment-row');
            row.append(element('span', a.criterion_id, 'chip'));
            row.append(makeSelect(a.assessment, Object.entries(ASSESSMENT_LABELS), v => { a.assessment = v; queueFormWrite(); }, tr("Assessment on ") + a.criterion_id));
            row.append(makeInput(a.rationale, v => { a.rationale = v; queueFormWrite(); }, {placeholder: tr("why"), label: tr("Rationale on ") + a.criterion_id}));
            table.append(row);
        }
        if (!(alt.assessments || []).length) table.append(element('p', tr("Declare the criteria first (section 3)."), 'hint'));
        card.append(labelled(tr("Assessment per criterion"), table));
        const remove = element('button', tr("Remove"), 'outline small');
        remove.type = 'button';
        remove.onclick = () => {
            alts.splice(index, 1);
            restructure();
        };
        card.append(remove);
        section.append(card);
    });
    const add = element('button', tr("+ Add an alternative"), 'outline small');
    add.type = 'button';
    add.onclick = () => {
        alts.push({id: nextFormId(alts, 'option'), title: '', description: '', benefits: [], drawbacks: [], assumptions: [],
                   assessments: (d.options.criteria || []).map(c => ({criterion_id: c.id, assessment: 'uncertain', rationale: ''}))});
        restructure();
    };
    section.append(add);
    return section;
}

function bindingsEditor(d, assessment) {
    const section = element('fieldset', undefined, 'form-block');
    section.append(element('legend', tr("5. Evidence links")));
    section.append(element('p', tr("For each alternative and each criterion: the cited assessment facts that support it, the reasoning, the assumptions and how to verify. Only facts required by the criterion’s controls are offered. A link without reasoning is not recorded: the pair will appear as “justification missing”."), 'hint'));
    const links = Object.fromEntries(d.criterion_links.map(l => [l.criterion_id, l]));
    for (const alt of d.options.alternatives) {
        for (const criterion of d.options.criteria) {
            let binding = d.evidence_bindings.find(x => x.option_id === alt.id && x.criterion_id === criterion.id);
            const draft = binding || {option_id: alt.id, criterion_id: criterion.id, claim_ids: [], rationale: '', assumptions: [], verification_plan: ''};
            const sync = () => {
                const filled = draft.rationale.trim() && draft.verification_plan.trim();
                const at = d.evidence_bindings.indexOf(draft);
                if (filled && at < 0) d.evidence_bindings.push(draft);
                if (!filled && at >= 0) d.evidence_bindings.splice(at, 1);
                queueFormWrite();
            };
            const card = element('div', undefined, 'form-row binding');
            card.append(element('strong', (alt.id || '?') + ' × ' + (criterion.id || '?')));
            const claims = compatibleClaims(assessment, links[criterion.id]?.control_ids || []);
            card.append(labelled(tr("Cited facts"), makeMulti(draft.claim_ids, claims.map(c => [c.id, c.id + ' : ' + c.attribute + ' = ' + c.value]),
                v => { draft.claim_ids = v; sync(); }, tr("Cited facts for ") + alt.id + ' × ' + criterion.id)));
            card.append(labelled(tr("Reasoning"), makeInput(draft.rationale, v => { draft.rationale = v; sync(); }, {area: true, label: tr("Reasoning")})));
            card.append(labelled(tr("Assumptions"), makeInput(toLines(draft.assumptions), v => { draft.assumptions = fromLines(v); sync(); }, {area: true, placeholder: tr("one per line"), label: tr("Assumptions")})));
            card.append(labelled(tr("Verification plan"), makeInput(draft.verification_plan, v => { draft.verification_plan = v; sync(); }, {area: true, label: tr("Verification plan")})));
            section.append(card);
        }
    }
    if (!d.options.alternatives.length || !d.options.criteria.length) section.append(element('p', tr("Declare criteria and alternatives to link evidence."), 'hint'));
    return section;
}

// ------------------------------------------------------------------ v1.23: one dossier, two entry points

let pendingOrigin = null; // pin to the design dossier this review was seeded from

function showDossierLinks(nodes) {
    const box = $('dossier-links');
    if (!box) return;
    box.replaceChildren(...nodes);
    box.hidden = !nodes.length;
}

function designLink(id, label) {
    const a = element('a', label || id);
    a.href = '/#project=' + id;
    return a;
}

async function startFromProject(projectId) {
    const seed = await api('/api/projects/' + projectId + '/review-seed');
    reset();
    editor('decision', seed.decision);
    pendingOrigin = seed.origin;
    const banner = element('p', undefined, 'hint');
    banner.append(tr("Review prepared from design dossier "), designLink(projectId, seed.title),
        tr(" (revision ") + seed.origin.revision + tr("): need and alternatives carried over, pinned to this revision."));
    showDossierLinks([banner]);
    notify(tr("Need and ") + seed.decision.options.alternatives.length + tr(" alternatives taken from the design dossier. ")
        + tr("Next steps: import the presented design document (PPTX), record its facts and controls, ")
        + tr("then link each criterion to controls in the step 03 form."));
}

function renderCaseLinks(meta) {
    const nodes = [];
    const origin = meta.origin;
    if (origin && origin.kind === 'design') {
        const line = element('p', undefined, 'hint');
        line.append(tr("Review derived from design dossier "), designLink(origin.project_id),
            tr(" (revision ") + origin.revision + tr(", fingerprint verified). Need: ")
            + (origin.brief === 'AS_SEEDED' ? tr("carried over as is") : tr("changed since it was carried over"))
            + ' ; alternatives : ' + (origin.options === 'AS_SEEDED' ? tr("carried over as they are") : tr("changed since they were carried over"))
            + (origin.source_revision_is_latest ? '.' : tr(". The design dossier has changed since: a new review may be needed.")));
        nodes.push(line);
    }
    if (meta.decision_sha256) {
        const back = element('a', tr("Back to design"), 'button-link');
        back.href = '/#new-from-review=' + meta.id;
        back.title = tr("Creates a design dossier from this review’s need; gaps remain unknowns.");
        nodes.push(back);
    }
    showDossierLinks(nodes);
}

// ------------------------------------------------------------------ wiring

(function wireDossiers() {
    const baseApi = api;
    api = async function (path, body, kind) {
        if (path === '/api/review/cases' && body !== undefined && pendingOrigin && body.decision) {
            const answer = await baseApi(path, {...body, origin: pendingOrigin}, kind);
            pendingOrigin = null;
            return answer;
        }
        return baseApi(path, body, kind);
    };
    const baseReset = reset;
    reset = function () {
        baseReset();
        pendingOrigin = null;
        showDossierLinks([]);
    };
    const baseRead = readCase;
    readCase = async function (id) {
        await baseRead(id);
        try {
            const data = await baseApi('/api/review/cases/' + id);
            renderCaseLinks(data.metadata);
        } catch (err) {}
    };
    const waitSession = async () => {
        while (!session) await new Promise(r => setTimeout(r, 30));
        await new Promise(r => setTimeout(r, 0));
    };
    waitSession().then(async () => {
        const hash = new URLSearchParams(location.hash.slice(1));
        try {
            if (hash.get('case')) await readCase(hash.get('case'));
            else if (hash.get('from-project')) await startFromProject(hash.get('from-project'));
            else if (hash.has('new')) reset();
        } catch (err) {
            notify(err.message, true);
        }
        if (hash.toString()) history.replaceState(null, '', '/review');
    });
})();

(function wireForms() {
    // Every write to an editor (import, demo, skeleton, repin, form) triggers validation and,
    // unless the form itself wrote it, a re-render of the form.
    const baseEditor = editor;
    let fromForm = false;
    editor = function (name, value) {
        baseEditor(name, value);
        if ((name === 'decision' && !fromForm) || name === 'assessment') renderDecisionForm();
        scheduleValidation();
    };
    const write = serializeForm;
    serializeForm = function () {
        fromForm = true;
        try {
            write();
        } finally {
            fromForm = false;
        }
    };
    for (const name of EDITORS) {
        validityBox(name);
        $(name)?.addEventListener('input', scheduleValidation);
    }
    $('decision')?.addEventListener('change', () => renderDecisionForm());
    $('assessment')?.addEventListener('change', () => renderDecisionForm());
    $('form-reload')?.addEventListener('click', () => {
        renderDecisionForm();
        notify(tr("Form reloaded from the JSON."));
    });
    renderDecisionForm();
    scheduleValidation();
})();
