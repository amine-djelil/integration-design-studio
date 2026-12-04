'use strict';
// v1.23 (ADR-033 steps 1-2): one application, two entry points.
// Loaded after app.js on "/": the sidebar lists every dossier (design and review), a design
// dossier can be submitted to review, and a review can come back to design. Pins are
// verified by the server when the derived dossier is created; nothing here approves anything.

let pendingOrigin = null; // origin of a design dossier being prepared from a review

const KIND_LABEL = {design: tr("Design"), review: tr("Review")};

function go(url) {
    location.href = url; // single navigation point (replaced in headless tests)
}

function dossierRow(d) {
    const b = el('button', d.title);
    b.classList.toggle('selected', d.kind === 'design' && current?.id === d.id);
    const details = [KIND_LABEL[d.kind]];
    if (d.kind === 'design') {
        details.push('v' + (d.revision || '?') + ' · ' + d.status);
        if (d.error) details.push(d.error.code);
        if (d.replay === 'CHANGED_UNDER_CURRENT_ENGINE') details.push(tr("to replay"));
    } else {
        details.push(d.status || '');
    }
    if (d.origin) details.push(d.origin.kind === 'design' ? tr("↳ derived from a design") : tr("↳ derived from a review"));
    if (d.storage === 'LEGACY_READ_ONLY') details.push(tr("read-only until migrated")); // v1.27.0, ADR-033 step 3
    const small = el('small', details.filter(Boolean).join(' · '));
    b.append(small);
    b.dataset.kind = d.kind;
    b.onclick = () => (d.kind === 'design' ? load(d.id) : go('/review#case=' + d.id));
    return b;
}

projects = async function () {
    const data = await api('/api/dossiers');
    const root = $('projects');
    root.replaceChildren();
    if (!data.dossiers.length) root.append(el('p', tr("No dossier yet."), 'small'));
    for (const d of data.dossiers) root.append(dossierRow(d));
    try {
        await archivedProjects();
    } catch (e) {}
};

archivedProjects = async function () {
    const data = await api('/api/dossiers/archived');
    const root = $('archived');
    root.replaceChildren();
    if (!data.archived.length) {
        root.append(el('p', tr("No archived dossier."), 'small'));
        return;
    }
    for (const a of data.archived) {
        const row = el('div', undefined, 'archived-row');
        const b = el('button', tr("Restore"));
        b.type = 'button';
        b.onclick = async () => {
            try {
                if (a.kind === 'design') {
                    current = await api('/api/projects/archived/' + a.id + '/restore', {confirmed: true});
                    await projects();
                    await load(current.id);
                } else {
                    await api('/api/review/archived/' + a.id + '/restore', {confirmed: true});
                    await projects();
                }
                notify(tr("Dossier restored."));
            } catch (e) {
                notify(e.message, true);
            }
        };
        row.append(el('span', KIND_LABEL[a.kind] + ' · ' + (a.name || a.title || a.id) + (a.archived_at ? ' · ' + a.archived_at.slice(0, 10) : '')), b);
        root.append(row);
    }
};

// A design dossier prepared from a review is created with its verified origin.
const baseApi = api;
api = async function (path, body) {
    if (path === '/api/projects' && body !== undefined && pendingOrigin) {
        const record = await baseApi('/api/projects/from-review', {input: body, origin: pendingOrigin});
        pendingOrigin = null;
        return record;
    }
    return baseApi(path, body);
};

const baseFill = fill;
fill = function (data) {
    baseFill(data);
    updateDossierBanner();
};

function updateDossierBanner() {
    const submit = $('submit-review');
    if (submit) submit.hidden = !current?.id;
    const banner = $('origin-banner');
    if (!banner) return;
    banner.replaceChildren();
    const origin = current?.origin || pendingOrigin;
    banner.hidden = !origin;
    if (!origin) return;
    banner.append(current?.origin ? tr("Dossier derived from review ") : tr("Prepared from review "));
    const link = el('a', origin.case_id);
    link.href = '/review#case=' + origin.case_id;
    banner.append(link, current?.origin ? tr(" (alternatives dossier fingerprint verified on creation).")
        : tr(". Information missing from the review remains unknown: contract, pattern, retries, idempotency."));
}

async function submitToReview() {
    try {
        if (!current?.id) return;
        if (dirty) throw new Error(tr("Save your changes before submitting the dossier to review."));
        await api('/api/projects/' + current.id + '/review-seed'); // fails early if the need is incomplete
        go('/review#from-project=' + current.id);
    } catch (e) {
        notify(e.message === tr("Operation refused") ? e.message : tr("Submission impossible: ") + e.message, true);
    }
}

async function startFromReview(caseId) {
    const seed = await api('/api/review/cases/' + caseId + '/design-seed');
    pendingOrigin = null;
    await start();
    pendingOrigin = seed.origin;
    $('objective').value = seed.objective || '';
    for (const [id, value] of Object.entries(seed.values)) if ($(id)) $(id).value = value || '';
    $('classification').value = seed.classification;
    if (session.demonstration && seed.classification !== 'synthetic') throw new Error(tr("The demonstration server only accepts synthetic dossiers."));
    updateDossierBanner();
    $('project-title').textContent = tr("Redesign — ") + (seed.values.business_object || caseId);
    dirty = true;
    notify(tr("Need taken from review ") + caseId + ' : ' + (seed.carried.join(', ') || tr("no field"))
        + tr(". To qualify: ") + seed.left_unknown.join(', ') + '.'
        + (seed.unknowns_from_review.length ? tr(" Open questions from the review: ") + seed.unknowns_from_review.join(' ; ') : ''));
}

(function wireHome() {
    const waitReady = async () => {
        while (!session || !template) await new Promise(r => setTimeout(r, 30));
    };
    $('submit-review')?.addEventListener('click', submitToReview);
    waitReady().then(async () => {
        const hash = new URLSearchParams(location.hash.slice(1));
        try {
            if (hash.get('project')) await load(hash.get('project'));
            else if (hash.get('new-from-review')) await startFromReview(hash.get('new-from-review'));
        } catch (e) {
            notify(e.message, true);
        }
        if (hash.toString()) history.replaceState(null, '', '/');
        await projects();
    });
})();

// ---------------------------------------------------------------- v1.27 (T-E03): modes explained, topology starters
// The engine statuses are unchanged; this block only explains them and lists what remains to settle.
// Starters come from the versioned catalogue served at /api/brief-catalog (iaf/brief_catalog/*.json):
// they structure the need and seed a few fields of the form; they do not design anything.

const MODE_TEXT = {
    Draft: tr("Draft: no review has been computed yet. The need still lacks at least one essential field."),
    Partial: tr("Partial: the deterministic controls ran and mandatory points remain that only a human can judge, or that lack information. For a sound design this is the normal outcome: IAF never settles human points itself."),
    Continue: tr("Continue: every mandatory control is satisfied or not applicable, and no mandatory point is pending."),
    Blocked: tr("Blocked: a mandatory control that cannot be waived fails. Correct the declarations or the examples, then save again.")
};
const ESSENTIALS = [
    ['source', tr("Sending system")], ['target', tr("Receiving system")], ['business_object', tr("Business object and operation")],
    ['acceptance', tr("Observable success criterion")], ['contract-document', tr("Contract JSON")], ['pattern', tr("Option proposed for review")]
];
let activeStarter = null; // catalogue entry the current unsaved/new dossier was started from (not persisted)

function checklistItem(done, label) {
    return el('li', (done ? '✓ ' : '○ ') + label, done ? 'done' : 'todo');
}

function explainMode() {
    const mode = current?.mode || 'Draft';
    const badgeNode = $('mode');
    if (badgeNode) badgeNode.title = MODE_TEXT[mode] || mode;
    const host = $('review-summary');
    if (!host) return;
    $('mode-help')?.remove();
    const box = el('div', undefined, 'mode-help');
    box.id = 'mode-help';
    box.append(el('h3', tr("What this status means")), el('p', MODE_TEXT[mode] || mode));
    const all = el('details');
    all.append(el('summary', tr("The four statuses")));
    const list = el('ul');
    for (const key of ['Draft', 'Partial', 'Continue', 'Blocked']) list.append(el('li', MODE_TEXT[key]));
    all.append(list);
    if (!current?.proposal) {
        box.append(el('h4', tr("To compute a first review")));
        const todo = el('ul');
        for (const [id, label] of ESSENTIALS) {
            const done = id === 'pattern' ? Boolean(document.querySelector('[name=pattern]:checked')) : Boolean($(id)?.value.trim());
            todo.append(checklistItem(done, label));
        }
        box.append(todo, all);
        host.append(box);
        return;
    }
    const findings = current.findings || [];
    const open = f => f.mandatory && ['FAIL', 'NOT_EVALUATED', 'ADVISORY'].includes(f.status);
    const machine = findings.filter(f => open(f) && f.method !== 'human');
    const human = findings.filter(f => open(f) && f.method === 'human');
    box.append(el('h4', tr("What “Continue” would require")));
    const req = el('ul');
    req.append(checklistItem(!findings.some(f => f.mandatory && f.status === 'FAIL' && !f.waivable), tr("No failing mandatory control that cannot be waived")));
    req.append(checklistItem(machine.length === 0, tr("Deterministic mandatory controls satisfied or not applicable") + ' (' + machine.length + tr(" open") + ')'));
    req.append(checklistItem(human.length === 0, tr("Mandatory human points settled by the engine") + ' (' + human.length + tr(" open") + ')'));
    box.append(req);
    if (human.length) {
        box.append(el('p', tr("A Studio design always carries mandatory human points, so its engine status stays Partial. Your recorded decision answers them for this exact version; it does not change the engine status."), 'small'));
        const points = el('details');
        points.open = human.length <= 8;
        points.append(el('summary', tr("Human points to settle in your decision") + ' (' + human.length + ')'));
        const ul = el('ul');
        for (const f of human) ul.append(checklistItem(false, f.message));
        points.append(ul);
        box.append(points);
    }
    box.append(all);
    host.append(box);
}

const baseRender = render;
render = function () {
    baseRender();
    explainMode();
};

function starterSelect(id, value) {
    if ($(id)) $(id).value = value === null || value === undefined ? '' : String(value);
}

function starterPanel() {
    $('starter-structure')?.remove();
    if (!activeStarter) return;
    const s = activeStarter, b = s.brief;
    const box = el('section', undefined, 'starter-structure');
    box.id = 'starter-structure';
    box.append(el('h3', tr("Starter: ") + s.title + ' · v' + s.version),
        el('p', tr("This starter structures the need; it is not a design and it is not saved in the dossier. The Studio form keeps one sending and one receiving system; the Studio proposes the matching catalogue pattern among its candidates, and you choose."), 'small'));
    const people = el('details');
    people.append(el('summary', tr("Participants") + ' (' + b.participants.length + ')'));
    for (const p of b.participants) people.append(el('p', p.id + ' — ' + p.role, 'small'));
    const steps = el('details');
    steps.append(el('summary', tr("Steps") + ' (' + b.steps.length + ')'));
    for (const st of b.steps) steps.append(el('p', st.id + ' · ' + st.kind + ' · ' + st.source + ' → ' + st.target + ' · ' + st.contract_ids.join(', '), 'small'));
    const reqs = el('details');
    reqs.append(el('summary', tr("Requirements and constraints") + ' (' + (b.requirements.length + b.constraints.length) + ')'));
    for (const r of b.requirements) reqs.append(el('p', r.id + ' — ' + r.statement + ' — ' + r.acceptance, 'small'));
    for (const c of b.constraints) reqs.append(el('p', c.id + ' — ' + c.statement, 'small'));
    const unknowns = el('details');
    unknowns.open = true;
    unknowns.append(el('summary', tr("Questions to answer") + ' (' + b.unknowns.length + ')'));
    for (const u of b.unknowns) unknowns.append(el('p', u.question + ' — ' + u.owner, 'small'));
    const refs = el('details');
    refs.append(el('summary', tr("References (cited, not reproduced)")));
    for (const r of s.references) {
        const a = el('a', r.title);
        a.href = r.url;
        a.target = '_blank';
        a.rel = 'noopener noreferrer';
        refs.append(a, el('p', r.publisher + ' · ' + r.section, 'small'));
    }
    const limits = el('details');
    limits.append(el('summary', tr("Limits")));
    for (const l of s.limits) limits.append(el('p', l, 'small'));
    const brief = el('details');
    brief.append(el('summary', tr("design-brief/0.1 for the review workbench")));
    const area = el('textarea');
    area.id = 'starter-brief';
    area.className = 'code';
    area.rows = 8;
    area.readOnly = true;
    area.value = JSON.stringify(b, null, 2);
    brief.append(el('p', tr("In the review workbench, the same starter can be chosen under “Generate a skeleton alternatives dossier”."), 'small'), area);
    box.append(people, steps, reqs, unknowns, refs, limits, brief);
    $('tab-need').prepend(box);
}

const homeFill = fill;
fill = function (data) {
    homeFill(data);
    starterPanel();
};
const baseStart = start;
start = async function (example = false) {
    activeStarter = null;
    return baseStart(example);
};
const baseLoad = load;
load = async function (id) {
    activeStarter = null;
    return baseLoad(id);
};

async function startFromStarter(entry) {
    if (dirty && !confirm(tr("Discard your unsaved changes and start from this starter?"))) return;
    await start();
    activeStarter = entry;
    const s = entry.studio;
    $('objective').value = s.objective;
    starterSelect('business_object', s.business_object);
    starterSelect('acceptance', s.acceptance);
    starterSelect('response_required', s.response_required);
    starterSelect('transformation_required', s.transformation_required);
    $('source').placeholder = s.source_hint;
    $('target').placeholder = s.target_hint;
    $('project-title').textContent = tr("New dossier from a starter — ") + entry.title;
    starterPanel();
    explainMode();
    dirty = true;
    notify(tr("Starter loaded, not saved. Name the systems, provide the contract and choose one of the two delivery patterns; the starter only structures the need. Open questions: ") + entry.brief.unknowns.length + '.');
}

async function loadStarters() {
    const host = $('starter-cards');
    if (!host) return;
    try {
        const catalog = await api('/api/brief-catalog');
        host.replaceChildren();
        for (const entry of catalog.entries) {
            const card = el('article', undefined, 'pattern-card');
            card.dataset.starter = entry.id;
            card.append(el('h2', entry.title), el('span', tr("Starter, not a design"), 'badge'), el('p', entry.summary),
                el('p', tr("Topology: ") + entry.topology + ' · v' + entry.version, 'small'));
            for (const r of entry.references) {
                const a = el('a', r.title);
                a.href = r.url;
                a.target = '_blank';
                a.rel = 'noopener noreferrer';
                card.append(a, el('p', r.publisher + ' · ' + r.section, 'small'));
            }
            const button = el('button', tr("Start from this starter"));
            button.type = 'button';
            button.onclick = () => startFromStarter(entry).catch(e => notify(e.message, true));
            card.append(button);
            host.append(card);
        }
    } catch (e) {
        host.replaceChildren(el('p', tr("Starter catalogue unavailable: ") + e.message, 'small error'));
    }
}

(function wireStarters() {
    const ready = async () => {
        while (!session || !template) await new Promise(r => setTimeout(r, 30));
    };
    ready().then(loadStarters);
})();
