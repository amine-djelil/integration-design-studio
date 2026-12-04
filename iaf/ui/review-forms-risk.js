'use strict';
// v1.27 (T-E01 part 2): guided form for risk scenarios, criterion dependencies and technical constraints. Loaded after review-forms.js; shares its helpers
// (rowsEditor, labelled, makeInput, makeSelect, makeMulti, editor, parseEditor, scheduleValidation).
// French strings for this file are merged into the shared catalogue here, so files do not conflict.
Object.assign(IAF_FR, {
"Risk scenarios": "Scénarios de risque",
"Criterion dependencies": "Dépendances entre critères",
"Technical constraints": "Contraintes techniques",
"The JSON below is unreadable: fix it or start from an empty file. ": "Le JSON ci-dessous est illisible : corrigez-le ou repartez d’un fichier vide. ",
"Declare an alternatives dossier first (criteria and alternatives): the choices of this form come from it.": "Déclarez d’abord un dossier d’alternatives (critères et alternatives) : les choix de ce formulaire en proviennent.",
"This JSON does not have the expected schema; the form cannot display it.": "Ce JSON n’a pas le schéma attendu ; le formulaire ne peut pas l’afficher.",
"Create risk scenarios": "Créer des scénarios de risque",
"Create criterion dependencies": "Créer des dépendances entre critères",
"Create technical constraints": "Créer des contraintes techniques",
"Start from an empty file": "Repartir d’un fichier vide",
"Replace the current JSON with an empty one?": "Remplacer le JSON actuel par un JSON vide ?",
" (differs from the alternatives dossier: ": " (diffère du dossier d’alternatives : ",
" (taken from the alternatives dossier)": " (reprise du dossier d’alternatives)",
"Pinned dossier fingerprint: ": "Empreinte du dossier épinglée : ",
"not computed yet": "pas encore calculée",
"Pinned assessment result fingerprint: ": "Empreinte du résultat d’évaluation épinglée : ",
" After any change to the alternatives dossier, click “Recompute fingerprints”.": " Après toute modification du dossier d’alternatives, cliquez sur « Recalculer les empreintes ».",
"Hypothetical scenarios written by you: IAF does not simulate the system and does not reinterpret the evidence. Each alternative must be reassessed on every affected criterion.": "Scénarios hypothétiques rédigés par vous : IAF ne simule pas le système et ne réinterprète pas les preuves. Chaque alternative doit être réévaluée sur chaque critère concerné.",
"Scenarios": "Scénarios",
"At least one, at most 20.": "Au moins un, au plus 20.",
"Trigger": "Déclencheur",
"Declared hypotheses": "Hypothèses déclarées",
"Affected criteria": "Critères concernés",
"Reassessment per alternative and affected criterion": "Réévaluation par alternative et critère concerné",
"Tick the affected criteria first.": "Cochez d’abord les critères concernés.",
"baseline: ": "référence : ",
"Assessment of ": "Évaluation de ",
"Rationale of ": "Justification de ",
"why, under this hypothesis": "pourquoi, sous cette hypothèse",
"one hypothesis per line": "une hypothèse par ligne",
"unknown criterion: ": "critère inconnu : ",
"Explicit graph declared by you: a dependent criterion must be reassessed when its prerequisite changes. No rating is propagated.": "Graphe explicite déclaré par vous : un critère dépendant doit être réévalué quand son prérequis change. Aucune évaluation n’est propagée.",
"Dependencies": "Dépendances",
"At least one; no cycle, no self-dependency.": "Au moins une ; pas de cycle ni d’auto-dépendance.",
"Prerequisite criterion": "Critère prérequis",
"Dependent criterion": "Critère dépendant",
"Reason": "Motif",
"A criterion cannot depend on itself.": "Un critère ne peut pas dépendre de lui-même.",
"Typed comparison of a project requirement with a design fact, both declared by you. A quotation proves presence, not truth; a match does not prove the architecture meets its requirement.": "Comparaison typée d’une exigence du projet avec un fait de conception, tous deux déclarés par vous. Une citation prouve la présence, pas la véracité ; une concordance ne prouve pas que l’architecture satisfait son exigence.",
"Checks": "Vérifications",
"At least one, at most 150. Evidence offered: the facts already linked to this alternative and criterion in the dossier.": "Au moins une, au plus 150. Preuves proposées : les faits déjà liés à cette alternative et à ce critère dans le dossier.",
"Alternative": "Alternative",
"Criterion": "Critère",
"Requirement": "Exigence",
"Attribute (identifier)": "Attribut (identifiant)",
"Unit": "Unité",
"Operator": "Opérateur",
"Expected value": "Valeur attendue",
"Requirement scope": "Périmètre de l’exigence",
"Observed state": "État observé",
"Observed scope": "Périmètre observé",
"Same scope as the requirement": "Même périmètre que l’exigence",
"Explanation": "Explication",
"label": "libellé",
"boolean": "booléen",
"count": "nombre",
"milliseconds": "millisecondes",
"seconds": "secondes",
"messages per second": "messages par seconde",
"equals": "égal à",
"differs from": "différent de",
"at most": "au plus",
"at least": "au moins",
"declared": "déclaré",
"unknown": "inconnu",
"true": "vrai",
"false": "faux",
"System": "Système",
"Environment": "Environnement",
"Phase (optional)": "Phase (optionnel)",
"Boundary (optional)": "Frontière (optionnel)",
"An unknown observation carries no value and no cited fact.": "Une observation inconnue ne porte ni valeur ni fait cité.",
"No fact is linked to this alternative and criterion in the dossier.": "Aucun fait n’est lié à cette alternative et à ce critère dans le dossier.",
"Choose the alternative and the criterion first.": "Choisissez d’abord l’alternative et le critère.",
"Ordering operators need a numeric unit.": "Les opérateurs d’ordre exigent une unité numérique.",
"non-negative integer": "entier positif ou nul",
"Guided forms: they read and write the JSON editors below. Choices come from the alternatives dossier and the assessment. Nothing is approved: every value remains your declaration.": "Formulaires guidés : ils lisent et écrivent les éditeurs JSON ci-dessous. Les choix proviennent du dossier d’alternatives et de l’évaluation. Rien n’est approuvé : chaque valeur reste votre déclaration."
});

// One working copy per editor. The JSON editors stay the single source of truth:
// a form re-reads its editor on render and writes a normalised copy back.
const RISK_EDITORS = ['stress', 'dependencies', 'technical_warrants'];
const RISK_SCHEMAS = {
    stress: 'architecture-stress-cases/0.1',
    dependencies: 'criterion-dependencies/0.1',
    technical_warrants: 'architecture-technical-warrants/0.1',
};
const RISK_UNITS = [['label', tr("label")], ['boolean', tr("boolean")], ['count', tr("count")], ['ms', tr("milliseconds")],
                    ['seconds', tr("seconds")], ['messages_per_second', tr("messages per second")]];
const RISK_NUMERIC = ['count', 'ms', 'seconds', 'messages_per_second'];
const RISK_OPERATORS = [['equals', tr("equals")], ['not_equals', tr("differs from")], ['at_most', tr("at most")], ['at_least', tr("at least")]];
const RISK_SCOPE_KEYS = [['system', tr("System")], ['flow', tr("Flow")], ['environment', tr("Environment")],
                         ['phase', tr("Phase (optional)")], ['boundary', tr("Boundary (optional)")], ['country', tr("Country (optional)")]];
const RISK_REQUIRED_SCOPE = ['system', 'flow', 'environment'];

const riskWork = {stress: null, dependencies: null, technical_warrants: null};
const riskTimers = {};
const riskSameScope = new WeakMap(); // technical check -> observed scope follows the requirement scope
let riskFromForm = false;

function riskContext() {
    let decision = null, assessment = null;
    try { decision = parseEditor('decision'); } catch {}
    try { assessment = parseEditor('assessment'); } catch {}
    const usable = decision && decision.options && Array.isArray(decision.options.criteria) && Array.isArray(decision.options.alternatives);
    if (!usable) return {decision: null, assessment};
    const links = Object.fromEntries((decision.criterion_links || []).map(l => [l.criterion_id, l]));
    return {
        decision, assessment, links,
        criteria: decision.options.criteria.map(c => [c.id, c.id + (c.description ? ' — ' + c.description : '')]),
        options: decision.options.alternatives.map(a => [a.id, a.id + (a.title ? ' — ' + a.title : '')]),
        baseline: Object.fromEntries(decision.options.alternatives.flatMap(a => (a.assessments || []).map(x => [a.id + '\u0000' + x.criterion_id, x.assessment]))),
    };
}

function riskBlank(name, ctx) {
    const classification = ctx.decision?.classification || ctx.assessment?.classification || 'synthetic';
    const base = {schema: RISK_SCHEMAS[name], id: name.replace('_', '-') + '-' + (ctx.decision?.id || 'review')};
    if (name === 'stress') return {...base, classification, decision_request_sha256: ZERO_SHA, scenarios: []};
    if (name === 'dependencies') return {...base, decision_request_sha256: ZERO_SHA, classification, edges: []};
    return {...base, classification, decision_sha256: ZERO_SHA, source_assessment_result_sha256: ZERO_SHA,
            assurance: 'HUMAN_ENCODED_REQUIREMENTS_AND_DESIGN_FACTS', checks: []};
}

// ------------------------------------------------------------------ writing back

function riskNormalize(name, doc, ctx) {
    if (name === 'stress' && ctx.decision) {
        const optionIds = ctx.options.map(o => o[0]);
        for (const s of doc.scenarios) {
            // Every alternative is reassessed on exactly the affected criteria (STRESS_INCOMPLETE).
            const old = Object.fromEntries((s.effects || []).map(e => [e.option_id + '\u0000' + e.criterion_id, e]));
            s.effects = optionIds.flatMap(o => s.affected_criterion_ids.map(c => old[o + '\u0000' + c]
                || {option_id: o, criterion_id: c, assessment: 'uncertain', rationale: ''}));
        }
    }
    if (name === 'technical_warrants') {
        for (const c of doc.checks) {
            if (riskSameScope.get(c)) c.observed.scope = {...c.expected_scope};
            if (c.observed.state === 'UNKNOWN') {
                c.observed.value = null;
                c.observed.claim_ids = [];
            }
        }
    }
    return doc;
}

function riskWrite(name) {
    clearTimeout(riskTimers[name]);
    riskTimers[name] = null;
    const doc = riskWork[name];
    if (!doc) return;
    riskNormalize(name, doc, riskContext());
    riskFromForm = true;
    try {
        editor(name, doc);
    } finally {
        riskFromForm = false;
    }
}

function riskQueue(name) {
    clearTimeout(riskTimers[name]);
    riskTimers[name] = setTimeout(() => riskWrite(name), 300);
}

function riskRestructure(name) {
    riskWrite(name);
    renderRiskForm(name);
}

// ------------------------------------------------------------------ small widgets

function riskButton(text, onClick, cls = 'outline small') {
    const button = element('button', text, cls);
    button.type = 'button';
    button.onclick = onClick;
    return button;
}

// rows: array mutated in place; fill(card, row, index) appends the row's fields.
function riskRows(name, title, rows, fill, newRow, help) {
    const section = element('fieldset', undefined, 'form-block');
    section.append(element('legend', title + ' (' + rows.length + ')'));
    if (help) section.append(element('p', help, 'hint'));
    rows.forEach((row, index) => {
        const card = element('div', undefined, 'form-row');
        fill(card, row, index);
        card.append(riskButton(tr("Remove"), () => {
            rows.splice(index, 1);
            riskRestructure(name);
        }));
        section.append(card);
    });
    section.append(riskButton(tr("+ Add"), () => {
        rows.push(newRow());
        riskRestructure(name);
    }));
    return section;
}

function riskText(card, label, value, onInput, opts = {}) {
    card.append(labelled(label, makeInput(value, onInput, {label, ...opts}), opts.hint));
}

function riskCoerce(value, unit) {
    if (RISK_NUMERIC.includes(unit)) return Number.isInteger(value) && value >= 0 ? value : 0;
    if (unit === 'boolean') return typeof value === 'boolean' ? value : true;
    return typeof value === 'string' ? value : (value === null || value === undefined ? '' : String(value));
}

// A typed control: integers stay integers, booleans stay booleans (WARRANT_VALUE).
function riskValueControl(unit, value, onChange, label) {
    if (unit === 'boolean') {
        return makeSelect(String(value), [['true', tr("true")], ['false', tr("false")]], v => onChange(v === 'true'), label);
    }
    if (RISK_NUMERIC.includes(unit)) {
        const input = makeInput(value, v => {
            const n = Number(v);
            onChange(v.trim() !== '' && Number.isInteger(n) ? n : v);
        }, {label, placeholder: tr("non-negative integer")});
        input.type = 'number';
        input.min = '0';
        input.step = '1';
        return input;
    }
    return makeInput(value, onChange, {label});
}

function riskScopeEditor(scope, onChange, label) {
    const box = element('div', undefined, 'multi');
    box.setAttribute('aria-label', label);
    for (const [key, text] of RISK_SCOPE_KEYS) {
        box.append(labelled(text, makeInput(scope[key], v => {
            if (v === '' && !RISK_REQUIRED_SCOPE.includes(key)) delete scope[key];
            else scope[key] = v;
            onChange();
        }, {label: label + ' ' + key})));
    }
    return box;
}

// Groups holding their own labelled inputs are not wrapped in a <label> (no nested labels).
function riskGroup(text, control) {
    const wrap = element('div', undefined, 'field compact');
    wrap.append(element('span', text), control);
    return wrap;
}

function riskSameEntries(a, b) {
    const norm = x => JSON.stringify(Object.keys(x || {}).sort().map(k => [k, x[k]]));
    return norm(a) === norm(b);
}

// ------------------------------------------------------------------ forms

function riskHeader(name, doc, ctx, shaKeys) {
    const block = element('fieldset', undefined, 'form-block');
    block.append(element('legend', tr("Identifier")));
    block.append(labelled(tr("Identifier"), makeInput(doc.id, v => { doc.id = v; riskQueue(name); }, {label: name + ' id'})));
    const differs = ctx.decision && ctx.decision.classification !== doc.classification;
    block.append(element('p', tr("Classification: ") + doc.classification
        + (differs ? tr(" (differs from the alternatives dossier: ") + ctx.decision.classification + ')' : tr(" (taken from the alternatives dossier)")),
        differs ? 'hint warning' : 'hint'));
    for (const [key, text] of shaKeys) {
        const value = doc[key];
        block.append(element('p', text + (!value || value === ZERO_SHA ? tr("not computed yet") : value.slice(0, 16) + '…')
            + (key === shaKeys[0][0] ? tr(" After any change to the alternatives dossier, click “Recompute fingerprints”.") : ''), 'hint'));
    }
    block.append(riskButton(tr("Recompute fingerprints"), () => repinInputs().then(scheduleValidation)));
    return block;
}

function stressForm(doc, ctx) {
    const host = element('div');
    host.append(element('p', tr("Hypothetical scenarios written by you: IAF does not simulate the system and does not reinterpret the evidence. Each alternative must be reassessed on every affected criterion."), 'hint'));
    host.append(riskHeader('stress', doc, ctx, [['decision_request_sha256', tr("Pinned dossier fingerprint: ")]]));
    const known = new Set(ctx.criteria.map(c => c[0]));
    host.append(riskRows('stress', tr("Scenarios"), doc.scenarios, (card, s) => {
        const write = () => riskQueue('stress');
        riskText(card, 'Id', s.id, v => { s.id = v; write(); });
        riskText(card, tr("Title"), s.title, v => { s.title = v; write(); });
        riskText(card, tr("Trigger"), s.trigger, v => { s.trigger = v; write(); }, {area: true});
        riskText(card, tr("Owner"), s.owner, v => { s.owner = v; write(); });
        riskText(card, tr("Declared hypotheses"), toLines(s.hypotheses), v => { s.hypotheses = fromLines(v); write(); },
            {area: true, placeholder: tr("one hypothesis per line")});
        const unknown = s.affected_criterion_ids.filter(c => !known.has(c));
        card.append(labelled(tr("Affected criteria"), makeMulti(s.affected_criterion_ids, ctx.criteria, v => {
            s.affected_criterion_ids = [...v, ...unknown];
            riskRestructure('stress');
        }, tr("Affected criteria")), unknown.length ? tr("unknown criterion: ") + unknown.join(', ') : undefined));
        const table = element('div', undefined, 'assessments');
        for (const e of s.effects) {
            const pair = e.option_id + ' × ' + e.criterion_id;
            const row = element('div', undefined, 'assessment-row');
            const base = ctx.baseline[e.option_id + '\u0000' + e.criterion_id];
            row.append(element('span', pair + (base ? ' (' + tr("baseline: ") + ASSESSMENT_LABELS[base] + ')' : ''), 'chip'));
            row.append(makeSelect(e.assessment, Object.entries(ASSESSMENT_LABELS), v => { e.assessment = v; write(); }, tr("Assessment of ") + pair));
            row.append(makeInput(e.rationale, v => { e.rationale = v; write(); }, {placeholder: tr("why, under this hypothesis"), label: tr("Rationale of ") + pair}));
            table.append(row);
        }
        if (!s.effects.length) table.append(element('p', tr("Tick the affected criteria first."), 'hint'));
        card.append(labelled(tr("Reassessment per alternative and affected criterion"), table));
    }, () => ({id: nextFormId(doc.scenarios, 'scenario'), title: '', trigger: '', owner: '', hypotheses: [],
               affected_criterion_ids: [], effects: []}), tr("At least one, at most 20.")));
    return host;
}

function dependenciesForm(doc, ctx) {
    const host = element('div');
    host.append(element('p', tr("Explicit graph declared by you: a dependent criterion must be reassessed when its prerequisite changes. No rating is propagated."), 'hint'));
    host.append(riskHeader('dependencies', doc, ctx, [['decision_request_sha256', tr("Pinned dossier fingerprint: ")]]));
    const choices = [['', '—'], ...ctx.criteria];
    host.append(riskRows('dependencies', tr("Dependencies"), doc.edges, (card, edge) => {
        const write = () => riskQueue('dependencies');
        card.append(labelled(tr("Prerequisite criterion"), makeSelect(edge.prerequisite_id, choices, v => { edge.prerequisite_id = v; riskRestructure('dependencies'); }, tr("Prerequisite criterion"))));
        card.append(labelled(tr("Dependent criterion"), makeSelect(edge.dependent_id, choices, v => { edge.dependent_id = v; riskRestructure('dependencies'); }, tr("Dependent criterion")),
            edge.prerequisite_id && edge.prerequisite_id === edge.dependent_id ? tr("A criterion cannot depend on itself.") : undefined));
        riskText(card, tr("Reason"), edge.reason, v => { edge.reason = v; write(); }, {area: true});
        riskText(card, tr("Owner"), edge.owner, v => { edge.owner = v; write(); });
    }, () => ({prerequisite_id: '', dependent_id: '', reason: '', owner: ''}), tr("At least one; no cycle, no self-dependency.")));
    return host;
}

function warrantsForm(doc, ctx) {
    const host = element('div');
    host.append(element('p', tr("Typed comparison of a project requirement with a design fact, both declared by you. A quotation proves presence, not truth; a match does not prove the architecture meets its requirement."), 'hint'));
    host.append(riskHeader('technical_warrants', doc, ctx, [['decision_sha256', tr("Pinned dossier fingerprint: ")],
                                                            ['source_assessment_result_sha256', tr("Pinned assessment result fingerprint: ")]]));
    const claims = Object.fromEntries((ctx.assessment?.claims || []).map(c => [c.id, c]));
    const bindings = Object.fromEntries((ctx.decision.evidence_bindings || []).map(b => [b.option_id + '\u0000' + b.criterion_id, b.claim_ids || []]));
    host.append(riskRows('technical_warrants', tr("Checks"), doc.checks, (card, c) => {
        const write = () => riskQueue('technical_warrants');
        const again = () => riskRestructure('technical_warrants');
        if (!riskSameScope.has(c)) riskSameScope.set(c, riskSameEntries(c.observed.scope, c.expected_scope));
        riskText(card, 'Id', c.id, v => { c.id = v; write(); });
        card.append(labelled(tr("Alternative"), makeSelect(c.option_id, [['', '—'], ...ctx.options], v => { c.option_id = v; c.observed.claim_ids = []; again(); }, tr("Alternative"))));
        card.append(labelled(tr("Criterion"), makeSelect(c.criterion_id, [['', '—'], ...ctx.criteria], v => {
            c.criterion_id = v;
            c.observed.claim_ids = [];
            const reqs = ctx.links[v]?.requirement_ids || [];
            if (!reqs.includes(c.requirement_id)) c.requirement_id = reqs[0] || '';
            again();
        }, tr("Criterion"))));
        const reqs = ctx.links[c.criterion_id]?.requirement_ids || [];
        card.append(labelled(tr("Requirement"), makeSelect(c.requirement_id, [['', '—'], ...reqs.map(r => [r, r])], v => { c.requirement_id = v; write(); }, tr("Requirement"))));
        riskText(card, tr("Attribute (identifier)"), c.attribute, v => { c.attribute = v; write(); }, {placeholder: 'subscriber_count'});
        card.append(labelled(tr("Unit"), makeSelect(c.unit, RISK_UNITS, v => {
            c.unit = v;
            c.expected = riskCoerce(c.expected, v);
            if (c.observed.state === 'DECLARED') c.observed.value = riskCoerce(c.observed.value, v);
            if (!RISK_NUMERIC.includes(v) && !['equals', 'not_equals'].includes(c.operator)) c.operator = 'equals';
            again();
        }, tr("Unit"))));
        const ops = RISK_NUMERIC.includes(c.unit) ? RISK_OPERATORS : RISK_OPERATORS.slice(0, 2);
        card.append(labelled(tr("Operator"), makeSelect(c.operator, ops, v => { c.operator = v; write(); }, tr("Operator")),
            RISK_NUMERIC.includes(c.unit) ? undefined : tr("Ordering operators need a numeric unit.")));
        card.append(labelled(tr("Expected value"), riskValueControl(c.unit, c.expected, v => { c.expected = v; write(); }, tr("Expected value"))));
        card.append(riskGroup(tr("Requirement scope"), riskScopeEditor(c.expected_scope, write, tr("Requirement scope"))));
        card.append(labelled(tr("Observed state"), makeSelect(c.observed.state, [['DECLARED', tr("declared")], ['UNKNOWN', tr("unknown")]], v => {
            c.observed.state = v;
            c.observed.value = v === 'UNKNOWN' ? null : riskCoerce(c.observed.value, c.unit);
            if (v === 'UNKNOWN') c.observed.claim_ids = [];
            again();
        }, tr("Observed state"))));
        if (c.observed.state === 'DECLARED') {
            card.append(labelled(tr("Observed value"), riskValueControl(c.unit, c.observed.value, v => { c.observed.value = v; write(); }, tr("Observed value"))));
        } else {
            card.append(element('p', tr("An unknown observation carries no value and no cited fact."), 'hint'));
        }
        const same = element('label', undefined, 'check');
        const sameBox = document.createElement('input');
        sameBox.type = 'checkbox';
        sameBox.checked = riskSameScope.get(c);
        sameBox.setAttribute('aria-label', tr("Same scope as the requirement"));
        sameBox.onchange = () => {
            riskSameScope.set(c, sameBox.checked);
            if (!sameBox.checked) c.observed.scope = {...c.expected_scope};
            again();
        };
        same.append(sameBox, ' ' + tr("Same scope as the requirement"));
        const scopeBox = element('div');
        scopeBox.append(same);
        if (!riskSameScope.get(c)) scopeBox.append(riskScopeEditor(c.observed.scope, write, tr("Observed scope")));
        card.append(riskGroup(tr("Observed scope"), scopeBox));
        if (c.observed.state === 'DECLARED') {
            const linked = bindings[c.option_id + '\u0000' + c.criterion_id];
            const hint = !c.option_id || !c.criterion_id ? tr("Choose the alternative and the criterion first.")
                : !linked?.length ? tr("No fact is linked to this alternative and criterion in the dossier.") : undefined;
            const offered = (linked || []).map(id => [id, id + (claims[id] ? ' : ' + claims[id].attribute + ' = ' + claims[id].value : '')]);
            card.append(labelled(tr("Cited facts"), makeMulti(c.observed.claim_ids, offered, v => { c.observed.claim_ids = v; write(); }, tr("Cited facts")), hint));
        }
        riskText(card, tr("Explanation"), c.observed.explanation, v => { c.observed.explanation = v; write(); }, {area: true});
        riskText(card, tr("Owner"), c.owner, v => { c.owner = v; write(); });
        riskText(card, tr("Reason"), c.rationale, v => { c.rationale = v; write(); }, {area: true});
    }, () => {
        const scope = {system: '', flow: '', environment: ''};
        return {id: nextFormId(doc.checks, 'check'), option_id: '', criterion_id: '', requirement_id: '', attribute: '',
                unit: 'count', operator: 'at_most', expected: 0, expected_scope: scope,
                observed: {state: 'DECLARED', value: 0, scope: {...scope}, claim_ids: [], explanation: ''},
                owner: '', rationale: ''};
    }, tr("At least one, at most 150. Evidence offered: the facts already linked to this alternative and criterion in the dossier.")));
    return host;
}

const RISK_FORMS = {stress: stressForm, dependencies: dependenciesForm, technical_warrants: warrantsForm};
const RISK_TITLES = {stress: tr("Risk scenarios"), dependencies: tr("Criterion dependencies"), technical_warrants: tr("Technical constraints")};
const RISK_CREATE = {stress: tr("Create risk scenarios"), dependencies: tr("Create criterion dependencies"), technical_warrants: tr("Create technical constraints")};
const RISK_LISTS = {stress: 'scenarios', dependencies: 'edges', technical_warrants: 'checks'};

function renderRiskForm(name) {
    const host = $(name + '-form');
    if (!host) return;
    if (riskTimers[name]) riskWrite(name); // never lose a pending form edit
    host.textContent = '';
    host.append(element('h3', RISK_TITLES[name]));
    const ctx = riskContext();
    let current = null;
    try {
        current = parseEditor(name);
    } catch (err) {
        host.append(element('p', tr("The JSON below is unreadable: fix it or start from an empty file. ") + err.message, 'hint warning'));
    }
    riskWork[name] = null;
    if (!ctx.decision) {
        host.append(element('p', tr("Declare an alternatives dossier first (criteria and alternatives): the choices of this form come from it."), 'hint'));
        return;
    }
    const start = element('div', undefined, 'actions');
    start.append(riskButton(current ? tr("Start from an empty file") : RISK_CREATE[name], () => {
        if (current && !confirm(tr("Replace the current JSON with an empty one?"))) return;
        riskWork[name] = riskBlank(name, ctx);
        riskRestructure(name);
    }, 'outline'));
    host.append(start);
    if (!current) return;
    if (current.schema !== RISK_SCHEMAS[name] || !Array.isArray(current[RISK_LISTS[name]])) {
        host.append(element('p', tr("This JSON does not have the expected schema; the form cannot display it."), 'hint warning'));
        return;
    }
    if (name === 'stress') for (const s of current.scenarios) {
        s.hypotheses = s.hypotheses || [];
        s.affected_criterion_ids = s.affected_criterion_ids || [];
        s.effects = s.effects || [];
    }
    if (name === 'technical_warrants') for (const c of current.checks) {
        c.expected_scope = c.expected_scope || {};
        c.observed = c.observed || {state: 'UNKNOWN', value: null, scope: {}, claim_ids: [], explanation: ''};
        c.observed.scope = c.observed.scope || {};
        c.observed.claim_ids = c.observed.claim_ids || [];
    }
    riskWork[name] = current;
    host.append(RISK_FORMS[name](current, ctx));
}

function renderRiskForms() {
    for (const name of RISK_EDITORS) renderRiskForm(name);
}

(function wireRiskForms() {
    const baseEditor = editor;
    editor = function (name, value) {
        baseEditor(name, value);
        if (name === 'decision' || name === 'assessment') renderRiskForms();
        else if (RISK_EDITORS.includes(name) && !riskFromForm) renderRiskForm(name);
    };
    for (const name of [...RISK_EDITORS, 'decision', 'assessment']) {
        $(name)?.addEventListener('change', () => (RISK_EDITORS.includes(name) ? renderRiskForm(name) : renderRiskForms()));
    }
    const intro = element('p', tr("Guided forms: they read and write the JSON editors below. Choices come from the alternatives dossier and the assessment. Nothing is approved: every value remains your declaration."), 'hint');
    $('stress-form')?.insertAdjacentElement('beforebegin', intro);
    renderRiskForms();
})();
