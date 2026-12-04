'use strict';
// ADR-035: Studio pattern catalogue beyond the two delivery patterns. Loaded after app.js and
// home.js on "/". It adds the guided questions that decide a pattern, the four catalogue patterns as
// choosable options, the candidate panel (why each candidate fits or not, from /api/pattern-candidates)
// and the reference controls of the chosen pattern. The architect chooses; nothing is chosen for them.
// Texts that come from the server are already in the page language (X-IAF-Lang); they are not re-translated.
// A need that answers none of these questions sends exactly the input it sent before (no new keys).

const STUDIO_NEED = ['fan_out', 'batch_files', 'multi_step', 'compensation_possible', 'system_composition'];
const STUDIO_VERDICT = {
    'fits': tr("Fits the need"),
    'does-not-fit': tr("Does not fit"),
    'to-qualify': tr("To qualify")
};
let studioCatalogue = null;
let studioCandidates = null;
let studioTimer = null;

function studioChosen() {
    return document.querySelector('[name=pattern]:checked')?.value || null;
}

function studioPattern(id) {
    return studioCatalogue?.patterns.find(p => p.id === id) || null;
}

function studioNeedBlock() {
    const box = el('div', undefined, 'pattern-need');
    box.id = 'pattern-need';
    box.append(el('h3', tr("Questions that decide the pattern")),
        el('p', tr("Leave “To qualify” when the answer is not known: the candidates below say which answers they still need."), 'small'));
    const grid = el('div', undefined, 'fields');
    for (const q of studioCatalogue.questions) {
        const label = el('label', q.question);
        const select = el('select');
        select.id = 'need-' + q.id;
        for (const [value, text] of [['', tr("To qualify")], ['true', tr("Yes")], ['false', tr("No")]]) {
            const option = el('option', text);
            option.value = value;
            select.append(option);
        }
        select.addEventListener('change', studioSchedule);
        label.append(select);
        grid.append(label);
    }
    box.append(grid);
    return box;
}

function studioOptions() {
    const grid = document.querySelector('#tab-need .option-grid');
    for (const p of studioCatalogue.patterns) {
        if (grid.querySelector('[name=pattern][value="' + p.id + '"]')) continue;
        const label = el('label', undefined, 'option');
        const input = el('input');
        input.type = 'radio';
        input.name = 'pattern';
        input.value = p.id;
        label.append(input, el('strong', p.title), el('span', tr("Catalogue pattern; its reference controls are reviewed as open points until you declare them.")));
        grid.append(label);
    }
    for (const input of grid.querySelectorAll('[name=pattern]')) input.addEventListener('change', () => { studioFacts(); studioMark(); });
    const panel = el('div', undefined, 'pattern-candidates');
    panel.id = 'pattern-candidates';
    const refresh = el('button', tr("Propose candidate patterns"));
    refresh.type = 'button';
    refresh.id = 'pattern-propose';
    refresh.onclick = () => studioRefresh().catch(e => notify(e.message, true));
    const list = el('div', undefined, 'pattern-grid');
    list.id = 'pattern-candidate-list';
    panel.append(el('h3', tr("Candidate patterns for this need")),
        el('p', tr("A proposal from your answers only: each candidate says why it fits or not. You choose; the review then evaluates your choice with the checks of that pattern."), 'small'),
        refresh, list);
    const facts = el('div', undefined, 'pattern-facts');
    facts.id = 'pattern-facts';
    grid.after(panel, facts);
}

function studioValues(values) {
    const result = { ...values };
    for (const key of STUDIO_NEED) {
        const node = $('need-' + key);
        if (!node) continue;
        if (node.value === '') delete result[key];
        else result[key] = node.value === 'true';
    }
    return result;
}

function studioFacts(declared) {
    const host = $('pattern-facts');
    if (!host) return;
    const previous = {};
    for (const t of host.querySelectorAll('textarea[data-fact]')) previous[t.dataset.fact] = t.value;
    const values = declared || previous;
    host.replaceChildren();
    const pattern = studioPattern(studioChosen());
    if (!pattern) return;
    host.append(el('h3', tr("Reference controls of the chosen pattern")),
        el('p', tr("Declare what you know; each control left empty stays an open point of the review. A declaration is not a proof."), 'small'));
    for (const f of pattern.facts) {
        const label = el('label', f.title + (f.reference_control ? ' · ' + f.reference_control : ''));
        const area = el('textarea');
        area.rows = 2;
        area.id = 'fact-' + f.id;
        area.dataset.fact = f.id;
        area.placeholder = f.question;
        area.value = values[f.id] || '';
        label.append(el('span', f.question, 'small'), area);
        host.append(label);
    }
}

function studioMark() {
    const chosen = studioChosen();
    for (const card of document.querySelectorAll('#pattern-candidate-list [data-candidate]')) {
        card.classList.toggle('chosen', card.dataset.candidate === chosen);
        const state = card.querySelector('.chosen-state');
        if (state) state.textContent = card.dataset.candidate === chosen ? tr("Chosen for the review") : '';
    }
}

function studioCard(c) {
    const card = el('article', undefined, 'pattern-card');
    card.dataset.candidate = c.id;
    card.dataset.verdict = c.verdict;
    card.append(el('h2', c.title), el('span', STUDIO_VERDICT[c.verdict] || c.verdict, 'badge verdict-' + c.verdict),
        el('span', '', 'small chosen-state'), el('p', c.description));
    if (c.supports.length) {
        card.append(el('h4', tr("Why it fits")));
        const ul = el('ul');
        for (const r of c.supports) ul.append(el('li', r));
        card.append(ul);
    }
    if (c.contradicts.length) {
        card.append(el('h4', tr("Why it does not fit")));
        const ul = el('ul');
        for (const r of c.contradicts) ul.append(el('li', r));
        card.append(ul);
    }
    if (c.unanswered.length) {
        card.append(el('h4', tr("Answers still needed")));
        const ul = el('ul');
        for (const q of c.unanswered) ul.append(el('li', q.question, 'small'));
        card.append(ul);
    }
    if (c.pattern) {
        const more = el('details');
        more.append(el('summary', tr("Preconditions, limits and sources") + ' · ' + c.pattern.id + ' @ ' + c.pattern.version));
        for (const x of c.preconditions) more.append(el('p', tr("Precondition: ") + x, 'small'));
        for (const x of c.limits) more.append(el('p', tr("Limit: ") + x, 'small'));
        more.append(el('p', tr("Reference controls checked by the review: ") + c.facts.length, 'small'));
        for (const s of c.sources) {
            const a = el('a', s.title);
            a.href = s.url;
            a.target = '_blank';
            a.rel = 'noopener noreferrer';
            more.append(a, el('p', s.authors.join(', ') + ' · ' + s.locator + tr(" · checked on ") + s.checked_on, 'small'));
        }
        card.append(more);
    }
    const choose = el('button', tr("Choose this pattern"));
    choose.type = 'button';
    choose.onclick = () => {
        const radio = document.querySelector('[name=pattern][value="' + c.id + '"]');
        if (!radio) return;
        radio.checked = true;
        dirty = true;
        studioFacts();
        studioMark();
        if (typeof explainMode === 'function') explainMode();
        notify(tr("Pattern chosen, not saved: ") + c.title + tr(". Save to compute its review."));
    };
    card.append(choose);
    return card;
}

async function studioRefresh() {
    const list = $('pattern-candidate-list');
    if (!list) return;
    const objective = $('objective').value || '';
    const values = studioValues({ response_required: text('response_required') === null ? null : text('response_required') === 'true',
        transformation_required: text('transformation_required') === null ? null : text('transformation_required') === 'true',
        business_object: text('business_object'), acceptance: text('acceptance'), preferred_pattern: studioChosen() });
    studioCandidates = await api('/api/pattern-candidates', { objective, values });
    list.replaceChildren();
    if (studioCandidates.hints.length) {
        const hint = el('div', undefined, 'pattern-hints small');
        hint.append(el('strong', tr("Your text mentions these topics; answer the questions:")));
        for (const h of studioCandidates.hints) hint.append(el('p', h.question, 'small'));
        list.append(hint);
    }
    for (const c of studioCandidates.candidates) list.append(studioCard(c));
    list.append(el('p', studioCandidates.notice, 'small'));
    studioMark();
}

function studioSchedule() {
    clearTimeout(studioTimer);
    studioTimer = setTimeout(() => studioRefresh().catch(e => notify(e.message, true)), 150);
}

const studioBaseRead = read;
read = function () {
    const d = studioBaseRead();
    d.values = studioValues(d.values);
    const facts = {};
    for (const t of document.querySelectorAll('#pattern-facts textarea[data-fact]')) if (t.value.trim()) facts[t.dataset.fact] = t.value.trim();
    if (Object.keys(facts).length && studioPattern(d.values.preferred_pattern)) d.values.pattern_facts = facts;
    else delete d.values.pattern_facts;
    return d;
};

const studioBaseFill = fill;
fill = function (data) {
    studioBaseFill(data);
    for (const key of STUDIO_NEED) {
        const node = $('need-' + key);
        if (node) node.value = data.values[key] === null || data.values[key] === undefined ? '' : String(data.values[key]);
    }
    studioFacts(data.values.pattern_facts || {});
    if (studioCatalogue) studioSchedule();
};

const studioBaseStarter = startFromStarter;
startFromStarter = async function (entry) {
    await studioBaseStarter(entry);
    if (activeStarter !== entry) return;
    for (const [key, value] of Object.entries(entry.studio.need || {})) {
        const node = $('need-' + key);
        if (node) node.value = value === null ? '' : String(value);
    }
    dirty = true;
    await studioRefresh();
    const match = studioCatalogue && studioPattern(entry.studio.pattern);
    notify(tr("Starter loaded, not saved. The candidate patterns below say which one fits the need; choose one, name the systems and provide the contract. Matching pattern: ")
        + (match ? match.title : entry.studio.pattern || tr("none")) + '.');
};

(function wireStudioPatterns() {
    const ready = async () => {
        while (!session || !template) await new Promise(r => setTimeout(r, 30));
    };
    ready().then(async () => {
        try {
            studioCatalogue = await api('/api/studio-patterns');
            const heading = [...document.querySelectorAll('#tab-need h3')].find(h => h.nextElementSibling?.classList.contains('option-grid'));
            (heading || document.querySelector('#tab-need .option-grid')).before(studioNeedBlock());
            studioOptions();
            for (const id of ['response_required', 'transformation_required']) $(id).addEventListener('change', studioSchedule);
            if (working) {
                for (const key of STUDIO_NEED) $('need-' + key).value = working.values[key] === null || working.values[key] === undefined ? '' : String(working.values[key]);
                const radio = document.querySelector('[name=pattern][value="' + working.values.preferred_pattern + '"]');
                if (radio) radio.checked = true;
                studioFacts(working.values.pattern_facts || {});
                studioSchedule();
            }
        } catch (e) {
            notify(tr("Pattern catalogue unavailable: ") + e.message, true);
        }
    });
})();
