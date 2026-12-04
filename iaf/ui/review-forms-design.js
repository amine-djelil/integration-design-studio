'use strict';
// v1.27 (T-E01 part 2): guided form for HLD / Detailed Design details. Loaded after review-forms.js; shares its helpers
// (rowsEditor, labelled, makeInput, makeSelect, makeMulti, editor, parseEditor, scheduleValidation).
// French strings for this file are merged into the shared catalogue here, so files do not conflict.
Object.assign(IAF_FR, {
    "declared": "d\u00e9clar\u00e9",
    "open point": "point ouvert",
    "not applicable (justify)": "non applicable (\u00e0 justifier)",
    "5. Security and data protection": "5. S\u00e9curit\u00e9 et protection des donn\u00e9es",
    "6. Operations: reliability and observability": "6. Exploitation : fiabilit\u00e9 et observabilit\u00e9",
    "Security": "S\u00e9curit\u00e9",
    "Privacy": "Donn\u00e9es personnelles",
    "Reliability": "Fiabilit\u00e9",
    "Observability": "Observabilit\u00e9",
    "Performance": "Performance",
    "Governance": "Gouvernance",
    "Leave empty if unknown: the HLD/DD will show it as NOT_SPECIFIED.": "Laisser vide si inconnu : le HLD/DD l\u2019affichera NOT_SPECIFIED.",
    "the design details refer to an element missing from the need or the dossier": "les d\u00e9tails de conception citent un \u00e9l\u00e9ment absent du besoin ou du dossier",
    "a cited fact is not bound to the matching criterion or control": "un fait cit\u00e9 n\u2019est pas li\u00e9 au crit\u00e8re ou au contr\u00f4le correspondant",
    "only facts bound to the proposed option in step 03 can be cited": "seuls les faits li\u00e9s \u00e0 l\u2019option propos\u00e9e \u00e0 l\u2019\u00e9tape 03 peuvent \u00eatre cit\u00e9s",
    "duplicate element or repeated reference": "\u00e9l\u00e9ment en double ou r\u00e9f\u00e9rence r\u00e9p\u00e9t\u00e9e",
    "the classification must be the dossier\u2019s": "la classification doit \u00eatre celle du dossier",
    "too many details or a field too long": "trop de d\u00e9tails ou champ trop long",
    "Required once this element is documented.": "Obligatoire d\u00e8s que cet \u00e9l\u00e9ment est document\u00e9.",
    "Document ": "Documenter ",
    " Documented in the HLD/DD": " Document\u00e9 dans le HLD/DD",
    "Not documented: will appear as a NOT_SPECIFIED gap in the HLD/DD, with an owner to assign.": "Non document\u00e9 : appara\u00eetra comme lacune NOT_SPECIFIED dans le HLD/DD, avec un responsable \u00e0 d\u00e9signer.",
    "Applicability": "Applicabilit\u00e9",
    "Applicability of ": "Applicabilit\u00e9 de ",
    "\u201copen point\u201d keeps the domain in the HLD open points; \u201cnot applicable\u201d must be justified below.": "\u00ab point ouvert \u00bb garde le domaine dans les points ouverts du HLD ; \u00ab non applicable \u00bb doit \u00eatre justifi\u00e9 ci-dessous.",
    "Proposed measures or justification": "Mesures propos\u00e9es ou justification",
    "Requirements concerned": "Exigences concern\u00e9es",
    "Requirements for ": "Exigences pour ",
    "Controls concerned": "Contr\u00f4les concern\u00e9s",
    "Controls for ": "Contr\u00f4les pour ",
    "Controls of the dossier criteria; they decide which facts can be cited.": "Contr\u00f4les des crit\u00e8res du dossier ; ils d\u00e9terminent les faits citables.",
    "Not documented: ADR, approvals and exceptions will appear as an open point to qualify.": "Non document\u00e9 : ADR, approbations et d\u00e9rogations appara\u00eetront comme point ouvert \u00e0 qualifier.",
    "Guided form: HLD / Detailed Design details of the proposed option": "Formulaire guid\u00e9 : d\u00e9tails HLD / Detailed Design de l\u2019option propos\u00e9e",
    "The form reads and writes the details JSON below; you can switch between them at any time. Only declare what is known: an element or a field left empty is not invented, it appears as a NOT_SPECIFIED gap in the HLD/DD with an owner to assign. After changing the alternatives dossier, click \u201cRecompute fingerprints\u201d. Nothing is approved: every value remains your declaration.": "Le formulaire lit et \u00e9crit le JSON des d\u00e9tails ci-dessous ; vous pouvez passer de l\u2019un \u00e0 l\u2019autre \u00e0 tout moment. Ne d\u00e9clarez que ce qui est connu : un \u00e9l\u00e9ment ou un champ laiss\u00e9 vide n\u2019est pas invent\u00e9, il appara\u00eet comme lacune NOT_SPECIFIED dans le HLD/DD avec un responsable \u00e0 d\u00e9signer. Apr\u00e8s une modification du dossier d\u2019alternatives, cliquez sur \u00ab Recalculer les empreintes \u00bb. Rien n\u2019est approuv\u00e9 : chaque valeur reste votre d\u00e9claration.",
    "The design details JSON is unreadable: fix it or start from empty details. ": "Le JSON des d\u00e9tails de conception est illisible : corrigez-le ou repartez de d\u00e9tails vides. ",
    "Fill in the alternatives dossier first (step 03): the HLD/DD details its proposed option.": "Renseignez d\u2019abord le dossier d\u2019alternatives (\u00e9tape 03) : le HLD/DD d\u00e9taille son option propos\u00e9e.",
    "No proposed option in the alternatives dossier: choose one in step 03 (\u201cProposed option\u201d) to detail it.": "Aucune option propos\u00e9e dans le dossier d\u2019alternatives : choisissez-en une \u00e0 l\u2019\u00e9tape 03 (\u00ab Option propos\u00e9e \u00bb) pour la d\u00e9tailler.",
    "Start from empty design details": "Repartir de d\u00e9tails de conception vides",
    "Create design details for the proposed option": "Cr\u00e9er les d\u00e9tails de conception de l\u2019option propos\u00e9e",
    "Replace the current design details with empty ones?": "Remplacer les d\u00e9tails de conception actuels par des d\u00e9tails vides ?",
    "Empty design details created for option ": "D\u00e9tails de conception vides cr\u00e9\u00e9s pour l\u2019option ",
    ". Document what is known; everything left empty stays a visible gap. Then recompute the fingerprints to pin the dossier.": ". Documentez ce qui est connu ; tout ce qui reste vide demeure une lacune visible. Recalculez ensuite les empreintes pour \u00e9pingler le dossier.",
    "No design details yet: create them, or load a JSON file.": "Pas encore de d\u00e9tails de conception : cr\u00e9ez-les ou chargez un fichier JSON.",
    "This JSON is not an architecture-design-details/0.1 document; the form cannot display it.": "Ce JSON n\u2019est pas un document architecture-design-details/0.1 ; le formulaire ne peut pas l\u2019afficher.",
    "1. Context and scope": "1. Contexte et p\u00e9rim\u00e8tre",
    "Design details identifier": "Identifiant des d\u00e9tails de conception",
    "Design details title": "Titre des d\u00e9tails de conception",
    "Need: ": "Besoin : ",
    "no objective declared": "aucun objectif d\u00e9clar\u00e9",
    " (differs from the dossier: ": " (diff\u00e8re du dossier : ",
    " (taken from the dossier)": " (reprise du dossier)",
    "Detailed option (proposed, not approved): ": "Option d\u00e9taill\u00e9e (propos\u00e9e, non approuv\u00e9e) : ",
    " \u2014 the dossier now proposes ": " \u2014 le dossier propose d\u00e9sormais ",
    "Detail the proposed option": "D\u00e9tailler l\u2019option propos\u00e9e",
    "Pinned dossier version: ": "Version du dossier \u00e9pingl\u00e9e : ",
    "not pinned yet": "pas encore \u00e9pingl\u00e9e",
    "components": "composants",
    "flows": "flux",
    "contracts": "contrats",
    "criteria": "crit\u00e8res",
    "cross-cutting domains": "domaines transverses",
    "Documented: ": "Document\u00e9s : ",
    ". Every undocumented element is listed as a gap in DESIGN-COVERAGE.md.": ". Chaque \u00e9l\u00e9ment non document\u00e9 est list\u00e9 comme lacune dans DESIGN-COVERAGE.md.",
    "2. Components and responsibilities": "2. Composants et responsabilit\u00e9s",
    "One component per participant of the need. Name, responsibility, trust boundary and owner are all required once documented.": "Un composant par participant du besoin. Nom, responsabilit\u00e9, fronti\u00e8re de confiance et responsable sont tous obligatoires une fois document\u00e9.",
    "Component name": "Nom du composant",
    "Responsibility": "Responsabilit\u00e9",
    "Trust boundary / domain": "Fronti\u00e8re de confiance / domaine",
    "3. Interfaces and flows": "3. Interfaces et flux",
    "One exchange per step of the need. Mode, owner and contract are required; acknowledgement, errors, idempotency, security and monitoring left empty stay open in the Detailed Design.": "Un \u00e9change par \u00e9tape du besoin. Mode, responsable et contrat sont obligatoires ; acquittement, erreurs, idempotence, s\u00e9curit\u00e9 et supervision laiss\u00e9s vides restent ouverts dans le Detailed Design.",
    "Contract": "Contrat",
    "Contract of ": "Contrat de ",
    "Communication mode": "Mode de communication",
    "Mode of ": "Mode de ",
    "\u201cunknown\u201d is honest while the mode is not decided.": "\u00ab unknown \u00bb est la valeur honn\u00eate tant que le mode n\u2019est pas d\u00e9cid\u00e9.",
    "Acknowledgement": "Acquittement",
    "Error handling": "Gestion des erreurs",
    "Idempotency / reconciliation": "Idempotence / r\u00e9conciliation",
    "Authentication and security of the flow": "Authentification et s\u00e9curit\u00e9 du flux",
    "Monitoring and correlation": "Supervision et corr\u00e9lation",
    "Assumptions of ": "Hypoth\u00e8ses de ",
    "Only facts bound to the proposed option in step 03.": "Uniquement les faits li\u00e9s \u00e0 l\u2019option propos\u00e9e \u00e0 l\u2019\u00e9tape 03.",
    "4. Data and interface contracts": "4. Donn\u00e9es et contrats d\u2019interface",
    "Owner and verification plan are required; payload, error and compatibility semantics left empty stay open.": "Responsable et plan de v\u00e9rification sont obligatoires ; les s\u00e9mantiques de donn\u00e9es, d\u2019erreur et de compatibilit\u00e9 laiss\u00e9es vides restent ouvertes.",
    "Contract owner": "Responsable du contrat",
    "Data / payload semantics": "S\u00e9mantique des donn\u00e9es / du message",
    "Error semantics": "S\u00e9mantique des erreurs",
    "Versioning and compatibility": "Versionnement et compatibilit\u00e9",
    "Cross-cutting domain of the HLD. Undocumented, it stays \u201cto be qualified\u201d, including a possible non-applicability.": "Domaine transverse du HLD. Non document\u00e9, il reste \u00ab \u00e0 qualifier \u00bb, y compris une \u00e9ventuelle non-applicabilit\u00e9.",
    "7. Non-functional requirements and qualities": "7. Exigences non fonctionnelles et qualit\u00e9s",
    "Performance, then the proposed response of the design to each decision criterion. Only facts bound to that criterion can be cited.": "Performance, puis la r\u00e9ponse propos\u00e9e par la conception \u00e0 chaque crit\u00e8re de d\u00e9cision. Seuls les faits li\u00e9s \u00e0 ce crit\u00e8re peuvent \u00eatre cit\u00e9s.",
    "Criterion ": "Crit\u00e8re ",
    "Proposed design response": "R\u00e9ponse de conception propos\u00e9e",
    "8. Governance and open points": "8. Gouvernance et points ouverts",
    "Open points are not hidden: the review lists every missing element with an owner. Unknowns come from the need (step 03).": "Les points ouverts ne sont pas masqu\u00e9s : la revue liste chaque \u00e9l\u00e9ment manquant avec un responsable. Les inconnues viennent du besoin (\u00e9tape 03).",
    "component ": "composant ",
    "flow ": "flux ",
    "contract ": "contrat ",
    "criterion ": "crit\u00e8re ",
    "domain ": "domaine ",
    " (open point)": " (point ouvert)",
    "unknown ": "inconnue ",
    "Preview of open points (the review also adds unspecified fields, governance and technical constraints):": "Aper\u00e7u des points ouverts (la revue ajoute aussi les champs non pr\u00e9cis\u00e9s, la gouvernance et les contraintes techniques) :",
    "No undocumented element in the form; the review may still report unspecified fields.": "Aucun \u00e9l\u00e9ment non document\u00e9 dans le formulaire ; la revue peut encore signaler des champs non pr\u00e9cis\u00e9s."
});

// The design_details JSON editor stays the single source of truth: the form reads it, edits a copy
// and writes it back. One card per element of the need (participant, step, contract, criterion,
// cross-cutting domain); an element left undocumented is absent from the JSON and therefore shows
// as a NOT_SPECIFIED gap in the HLD/DD. Empty optional fields are removed for the same reason.
// No remote request except the local API; nothing is approved; every value is a human declaration.

const DESIGN_SCHEMA = 'architecture-design-details/0.1';
const DESIGN_MODES = ['synchronous', 'asynchronous', 'file', 'event', 'unknown'];
const DESIGN_STATUSES = [['declared', tr("declared")], ['open', tr("open point")], ['not_applicable', tr("not applicable (justify)")]];
const DESIGN_GROUPS = [
    ['security', tr("5. Security and data protection"), ['security', 'privacy']],
    ['operations', tr("6. Operations: reliability and observability"), ['reliability', 'observability']],
];
const DOMAIN_LABELS = {security: tr("Security"), privacy: tr("Privacy"), reliability: tr("Reliability"),
                       observability: tr("Observability"), performance: tr("Performance"), governance: tr("Governance")};
const GAP_HINT = tr("Leave empty if unknown: the HLD/DD will show it as NOT_SPECIFIED.");

Object.assign(CODE_HINTS, {
    DOSSIER_REFERENCE: tr("the design details refer to an element missing from the need or the dossier"),
    DOSSIER_UNRELATED_EVIDENCE: tr("a cited fact is not bound to the matching criterion or control"),
    DOSSIER_UNBOUND_CLAIM: tr("only facts bound to the proposed option in step 03 can be cited"),
    DOSSIER_DUPLICATE: tr("duplicate element or repeated reference"),
    DOSSIER_CLASSIFICATION: tr("the classification must be the dossier’s"),
    DOSSIER_LIMIT: tr("too many details or a field too long"),
});

let designWorking = null;
let designWriteTimer = null;
let designFromForm = false;

function blankDesign(d) {
    return {
        schema: DESIGN_SCHEMA,
        id: 'design-' + (d.id || 'review'),
        title: 'HLD / DD — ' + (d.title || d.id || ''),
        classification: d.classification || 'synthetic',
        decision_request_sha256: ZERO_SHA,
        candidate_option_id: d.options.proposed_option,
        components: [], exchanges: [], contracts: [], criterion_responses: [], cross_cutting: []
    };
}

function serializeDesign() {
    clearTimeout(designWriteTimer);
    designWriteTimer = null;
    if (!designWorking) return;
    designFromForm = true;
    try {
        editor('design_details', designWorking);
    } finally {
        designFromForm = false;
    }
}

function queueDesignWrite() {
    clearTimeout(designWriteTimer);
    designWriteTimer = setTimeout(serializeDesign, 300);
}

function restructureDesign() {
    serializeDesign();
    renderDesignForm();
}

// Claims already bound to the proposed option in the alternatives dossier (the only ones the HLD/DD may cite).
function boundClaims(d, candidate, criterionIds) {
    const ids = new Set();
    for (const b of d.evidence_bindings || []) {
        if (b.option_id !== candidate || (criterionIds && !criterionIds.includes(b.criterion_id))) continue;
        for (const c of b.claim_ids || []) ids.add(c);
    }
    return [...ids];
}

function claimChoices(ids, assessment) {
    const known = Object.fromEntries((assessment?.claims || []).map(c => [c.id, c]));
    return ids.map(id => [id, known[id] ? id + ' : ' + known[id].attribute + ' = ' + known[id].value : id]);
}

// Optional text: empty means "not specified", so the key is removed and the gap stays visible.
function optionalText(row, key, label, onWrite, hint = GAP_HINT) {
    return labelled(label, makeInput(row[key], v => {
        if (v.trim()) row[key] = v; else delete row[key];
        onWrite();
    }, {area: true, label}), hint);
}

function requiredText(row, key, label, onWrite, {area = false, hint = ''} = {}) {
    return labelled(label, makeInput(row[key], v => { row[key] = v; onWrite(); }, {area, label}), hint || tr("Required once this element is documented."));
}

// One card per element of the need: a checkbox decides whether the element is documented.
function documentedCard(title, rows, key, value, blank, fill, help) {
    const card = element('div', undefined, 'form-row design-card');
    const head = element('strong', title);
    card.append(head);
    let row = rows.find(r => r[key] === value);
    const wrap = element('label', undefined, 'check');
    const box = document.createElement('input');
    box.type = 'checkbox';
    box.checked = Boolean(row);
    box.setAttribute('aria-label', tr("Document ") + value);
    box.onchange = () => {
        if (box.checked && !rows.some(r => r[key] === value)) rows.push(blank());
        if (!box.checked) {
            const at = rows.findIndex(r => r[key] === value);
            if (at >= 0) rows.splice(at, 1);
        }
        restructureDesign();
    };
    wrap.append(box, tr(" Documented in the HLD/DD"));
    card.append(wrap);
    if (!row) {
        card.append(element('p', help || tr("Not documented: will appear as a NOT_SPECIFIED gap in the HLD/DD, with an owner to assign."), 'hint'));
        return card;
    }
    fill(card, row);
    return card;
}

function designBlock(title, help) {
    const block = element('fieldset', undefined, 'form-block');
    block.append(element('legend', title));
    if (help) block.append(element('p', help, 'hint'));
    return block;
}

function domainCard(domain, dw, d, assessment, write) {
    const reqChoices = d.brief.requirements.map(r => [r.id, r.id + ' — ' + (r.statement || '…')]);
    const controlIds = [...new Set(d.criterion_links.flatMap(l => l.control_ids || []))];
    return documentedCard(DOMAIN_LABELS[domain] + ' (' + domain + ')', dw.cross_cutting, 'domain', domain,
        () => ({domain, status: 'open', description: '', owner: '', verification_plan: '', requirement_ids: [], control_ids: [], source_claim_ids: []}),
        (card, row) => {
            card.append(labelled(tr("Applicability"), makeSelect(row.status, DESIGN_STATUSES, v => { row.status = v; write(); }, tr("Applicability of ") + domain),
                tr("“open point” keeps the domain in the HLD open points; “not applicable” must be justified below.")));
            card.append(requiredText(row, 'description', tr("Proposed measures or justification"), write, {area: true}));
            card.append(requiredText(row, 'owner', tr("Owner"), write));
            card.append(requiredText(row, 'verification_plan', tr("Verification plan"), write, {area: true}));
            card.append(labelled(tr("Requirements concerned"), makeMulti(row.requirement_ids, reqChoices, v => { row.requirement_ids = v; write(); }, tr("Requirements for ") + domain)));
            card.append(labelled(tr("Controls concerned"), makeMulti(row.control_ids, controlIds.map(c => [c, c]), v => {
                row.control_ids = v;
                const allowed = new Set(boundClaims(d, dw.candidate_option_id, d.criterion_links.filter(l => (l.control_ids || []).some(c => v.includes(c))).map(l => l.criterion_id)));
                row.source_claim_ids = row.source_claim_ids.filter(c => allowed.has(c));
                restructureDesign();
            }, tr("Controls for ") + domain), tr("Controls of the dossier criteria; they decide which facts can be cited.")));
            const crit = d.criterion_links.filter(l => (l.control_ids || []).some(c => row.control_ids.includes(c))).map(l => l.criterion_id);
            card.append(labelled(tr("Cited facts"), makeMulti(row.source_claim_ids, claimChoices(boundClaims(d, dw.candidate_option_id, crit), assessment),
                v => { row.source_claim_ids = v; write(); }, tr("Cited facts for ") + domain)));
        },
        domain === 'governance' ? tr("Not documented: ADR, approvals and exceptions will appear as an open point to qualify.") : undefined);
}

function designPanel() {
    // The page carries one empty container; the panel is built here so its text is translated with tr().
    const panel = $('design-form-panel');
    if (!panel || $('design-form')) return;
    const box = element('details', undefined, 'assist guided');
    box.open = true;
    box.append(element('summary', tr("Guided form: HLD / Detailed Design details of the proposed option")));
    box.append(element('p', tr("The form reads and writes the details JSON below; you can switch between them at any time. Only declare what is known: an element or a field left empty is not invented, it appears as a NOT_SPECIFIED gap in the HLD/DD with an owner to assign. After changing the alternatives dossier, click “Recompute fingerprints”. Nothing is approved: every value remains your declaration."), 'hint'));
    const actions = element('div', undefined, 'actions');
    const reload = element('button', tr("Reload the JSON"), 'outline small');
    reload.type = 'button';
    reload.id = 'design-form-reload';
    reload.onclick = () => {
        renderDesignForm();
        notify(tr("Form reloaded from the JSON."));
    };
    actions.append(reload);
    const host = element('div');
    host.id = 'design-form';
    box.append(actions, host);
    panel.append(box);
}

function renderDesignForm() {
    if (designWorking && designWriteTimer) serializeDesign();
    designPanel();
    const host = $('design-form');
    if (!host) return;
    host.textContent = '';
    let d = null, assessment = null, current = null;
    try { assessment = parseEditor('assessment'); } catch {}
    try { d = parseEditor('decision'); } catch {}
    try {
        current = parseEditor('design_details');
    } catch (err) {
        host.append(element('p', tr("The design details JSON is unreadable: fix it or start from empty details. ") + err.message, 'hint warning'));
    }
    if (!d || !d.brief || !d.options || !Array.isArray(d.criterion_links)) {
        host.append(element('p', tr("Fill in the alternatives dossier first (step 03): the HLD/DD details its proposed option."), 'hint'));
        designWorking = null;
        return;
    }
    const candidate = d.options.proposed_option;
    if (!candidate) {
        host.append(element('p', tr("No proposed option in the alternatives dossier: choose one in step 03 (“Proposed option”) to detail it."), 'hint warning'));
        designWorking = null;
        return;
    }
    const start = element('div', undefined, 'actions');
    const blank = element('button', current ? tr("Start from empty design details") : tr("Create design details for the proposed option"), 'outline');
    blank.type = 'button';
    blank.id = 'design-form-new';
    blank.onclick = () => {
        if (current && !confirm(tr("Replace the current design details with empty ones?"))) return;
        designWorking = blankDesign(d);
        restructureDesign();
        notify(tr("Empty design details created for option ") + candidate
            + tr(". Document what is known; everything left empty stays a visible gap. Then recompute the fingerprints to pin the dossier."));
    };
    start.append(blank);
    host.append(start);
    if (!current) {
        host.append(element('p', tr("No design details yet: create them, or load a JSON file."), 'hint'));
        designWorking = null;
        return;
    }
    if (current.schema !== DESIGN_SCHEMA) {
        host.append(element('p', tr("This JSON is not an architecture-design-details/0.1 document; the form cannot display it."), 'hint warning'));
        designWorking = null;
        return;
    }
    designWorking = current;
    const dw = designWorking;
    for (const key of ['components', 'exchanges', 'contracts', 'criterion_responses', 'cross_cutting']) if (!Array.isArray(dw[key])) dw[key] = [];
    const write = queueDesignWrite;
    const b = d.brief;
    const allClaims = boundClaims(d, candidate);

    // 1. Context
    const context = designBlock(tr("1. Context and scope"));
    context.append(labelled(tr("Identifier"), makeInput(dw.id, v => { dw.id = v; write(); }, {label: tr("Design details identifier")}), tr("letters, digits, “.”, “_” or “-”")));
    context.append(labelled(tr("Title"), makeInput(dw.title, v => { dw.title = v; write(); }, {label: tr("Design details title")})));
    context.append(element('p', tr("Need: ") + (b.name || '—') + ' — ' + (b.objective || tr("no objective declared")), 'hint'));
    context.append(element('p', tr("Classification: ") + dw.classification + (dw.classification !== d.classification ? tr(" (differs from the dossier: ") + d.classification + ')' : tr(" (taken from the dossier)")), 'hint'));
    const target = element('p', tr("Detailed option (proposed, not approved): ") + (dw.candidate_option_id || '—'), 'hint');
    if (dw.candidate_option_id !== candidate) {
        target.classList.add('warning');
        target.append(tr(" — the dossier now proposes ") + candidate + ' ');
        const retarget = element('button', tr("Detail the proposed option"), 'outline small');
        retarget.type = 'button';
        retarget.onclick = () => { dw.candidate_option_id = candidate; restructureDesign(); };
        target.append(retarget);
    }
    context.append(target);
    const pin = element('p', tr("Pinned dossier version: ") + (dw.decision_request_sha256 === ZERO_SHA ? tr("not pinned yet") : String(dw.decision_request_sha256).slice(0, 12) + '…') + ' ', 'hint');
    const repin = element('button', tr("Recompute fingerprints"), 'outline small');
    repin.type = 'button';
    repin.id = 'design-form-repin';
    repin.onclick = () => { serializeDesign(); repinInputs().then(scheduleValidation); };
    pin.append(repin);
    context.append(pin);
    const cov = [[tr("components"), dw.components.length, b.participants.length], [tr("flows"), dw.exchanges.length, b.steps.length],
                 [tr("contracts"), dw.contracts.length, b.contracts.length], [tr("criteria"), dw.criterion_responses.length, d.criterion_links.length],
                 [tr("cross-cutting domains"), dw.cross_cutting.length, 6]];
    context.append(element('p', tr("Documented: ") + cov.map(([n, x, t]) => x + '/' + t + ' ' + n).join(', ') + tr(". Every undocumented element is listed as a gap in DESIGN-COVERAGE.md."), 'hint'));
    host.append(context);

    // 2. Components
    const comps = designBlock(tr("2. Components and responsibilities"), tr("One component per participant of the need. Name, responsibility, trust boundary and owner are all required once documented."));
    for (const p of b.participants) {
        comps.append(documentedCard(p.id + ' — ' + (p.role || ''), dw.components, 'participant_id', p.id,
            () => ({participant_id: p.id, name: '', responsibility: '', owner: '', boundary: ''}),
            (card, row) => {
                card.append(requiredText(row, 'name', tr("Component name"), write));
                card.append(requiredText(row, 'responsibility', tr("Responsibility"), write, {area: true}));
                card.append(requiredText(row, 'boundary', tr("Trust boundary / domain"), write));
                card.append(requiredText(row, 'owner', tr("Owner"), write));
            }));
    }
    host.append(comps);

    // 3. Interfaces and flows
    const flows = designBlock(tr("3. Interfaces and flows"), tr("One exchange per step of the need. Mode, owner and contract are required; acknowledgement, errors, idempotency, security and monitoring left empty stay open in the Detailed Design."));
    for (const s of b.steps) {
        flows.append(documentedCard(s.id + ' — ' + s.kind + ' : ' + s.source + ' → ' + s.target, dw.exchanges, 'step_id', s.id,
            () => ({step_id: s.id, contract_id: (s.contract_ids || [])[0] || '', mode: 'unknown', owner: '', source_claim_ids: [], assumptions: []}),
            (card, row) => {
                card.append(labelled(tr("Contract"), makeSelect(row.contract_id, (s.contract_ids || []).map(c => [c, c]), v => { row.contract_id = v; write(); }, tr("Contract of ") + s.id)));
                card.append(labelled(tr("Communication mode"), makeSelect(row.mode, DESIGN_MODES.map(m => [m, m]), v => { row.mode = v; write(); }, tr("Mode of ") + s.id), tr("“unknown” is honest while the mode is not decided.")));
                card.append(requiredText(row, 'owner', tr("Owner"), write));
                card.append(optionalText(row, 'acknowledgement', tr("Acknowledgement"), write));
                card.append(optionalText(row, 'error_handling', tr("Error handling"), write));
                card.append(optionalText(row, 'idempotency', tr("Idempotency / reconciliation"), write));
                card.append(optionalText(row, 'security', tr("Authentication and security of the flow"), write));
                card.append(optionalText(row, 'observability', tr("Monitoring and correlation"), write));
                card.append(labelled(tr("Assumptions"), makeInput(toLines(row.assumptions), v => { row.assumptions = fromLines(v); write(); }, {area: true, placeholder: tr("one per line"), label: tr("Assumptions of ") + s.id})));
                card.append(labelled(tr("Cited facts"), makeMulti(row.source_claim_ids, claimChoices(allClaims, assessment), v => { row.source_claim_ids = v; write(); }, tr("Cited facts for ") + s.id),
                    tr("Only facts bound to the proposed option in step 03.")));
            }));
    }
    host.append(flows);

    // 4. Data and contracts
    const data = designBlock(tr("4. Data and interface contracts"), tr("Owner and verification plan are required; payload, error and compatibility semantics left empty stay open."));
    for (const c of b.contracts) {
        data.append(documentedCard(c.id + ' ' + (c.version || '') + ' (' + (c.format || '?') + ')', dw.contracts, 'contract_id', c.id,
            () => ({contract_id: c.id, owner: '', verification_plan: '', source_claim_ids: []}),
            (card, row) => {
                card.append(requiredText(row, 'owner', tr("Contract owner"), write));
                card.append(optionalText(row, 'payload_semantics', tr("Data / payload semantics"), write));
                card.append(optionalText(row, 'error_semantics', tr("Error semantics"), write));
                card.append(optionalText(row, 'compatibility', tr("Versioning and compatibility"), write));
                card.append(requiredText(row, 'verification_plan', tr("Verification plan"), write, {area: true}));
                card.append(labelled(tr("Cited facts"), makeMulti(row.source_claim_ids, claimChoices(allClaims, assessment), v => { row.source_claim_ids = v; write(); }, tr("Cited facts for ") + c.id)));
            }));
    }
    host.append(data);

    // 5-6. Security, operations (cross-cutting domains)
    for (const [, title, domains] of DESIGN_GROUPS) {
        const block = designBlock(title, tr("Cross-cutting domain of the HLD. Undocumented, it stays “to be qualified”, including a possible non-applicability."));
        for (const domain of domains) block.append(domainCard(domain, dw, d, assessment, write));
        host.append(block);
    }

    // 7. Non-functional: performance and responses to the decision criteria
    const nfr = designBlock(tr("7. Non-functional requirements and qualities"), tr("Performance, then the proposed response of the design to each decision criterion. Only facts bound to that criterion can be cited."));
    nfr.append(domainCard('performance', dw, d, assessment, write));
    for (const l of d.criterion_links) {
        const crit = (d.options.criteria || []).find(c => c.id === l.criterion_id);
        nfr.append(documentedCard(tr("Criterion ") + l.criterion_id + ' — ' + (crit?.description || ''), dw.criterion_responses, 'criterion_id', l.criterion_id,
            () => ({criterion_id: l.criterion_id, owner: l.owner || '', design_response: '', verification_plan: '', source_claim_ids: []}),
            (card, row) => {
                card.append(requiredText(row, 'design_response', tr("Proposed design response"), write, {area: true}));
                card.append(requiredText(row, 'owner', tr("Owner"), write));
                card.append(requiredText(row, 'verification_plan', tr("Verification plan"), write, {area: true}));
                card.append(labelled(tr("Cited facts"), makeMulti(row.source_claim_ids, claimChoices(boundClaims(d, candidate, [l.criterion_id]), assessment),
                    v => { row.source_claim_ids = v; write(); }, tr("Cited facts for ") + l.criterion_id)));
            }));
    }
    host.append(nfr);

    // 8. Governance and open points
    const open = designBlock(tr("8. Governance and open points"), tr("Open points are not hidden: the review lists every missing element with an owner. Unknowns come from the need (step 03)."));
    open.append(domainCard('governance', dw, d, assessment, write));
    const pending = [];
    for (const p of b.participants) if (!dw.components.some(x => x.participant_id === p.id)) pending.push(tr("component ") + p.id);
    for (const s of b.steps) if (!dw.exchanges.some(x => x.step_id === s.id)) pending.push(tr("flow ") + s.id);
    for (const c of b.contracts) if (!dw.contracts.some(x => x.contract_id === c.id)) pending.push(tr("contract ") + c.id);
    for (const l of d.criterion_links) if (!dw.criterion_responses.some(x => x.criterion_id === l.criterion_id)) pending.push(tr("criterion ") + l.criterion_id);
    for (const domain of Object.keys(DOMAIN_LABELS)) {
        const row = dw.cross_cutting.find(x => x.domain === domain);
        if (!row) pending.push(tr("domain ") + domain);
        else if (row.status === 'open') pending.push(tr("domain ") + domain + tr(" (open point)"));
    }
    const list = element('ul', undefined, 'design-gaps');
    for (const item of pending) list.append(element('li', item));
    for (const u of b.unknowns || []) list.append(element('li', tr("unknown ") + u.id + ' — ' + (u.question || '') + ' (' + (u.owner || '?') + ')'));
    open.append(element('p', pending.length || (b.unknowns || []).length
        ? tr("Preview of open points (the review also adds unspecified fields, governance and technical constraints):")
        : tr("No undocumented element in the form; the review may still report unspecified fields."), 'hint'));
    if (list.childElementCount) open.append(list);
    host.append(open);
}

(function wireDesignForm() {
    const baseEditor = editor;
    editor = function (name, value) {
        baseEditor(name, value);
        if ((name === 'design_details' && !designFromForm) || name === 'decision' || name === 'assessment') renderDesignForm();
    };
    for (const name of ['design_details', 'decision', 'assessment']) $(name)?.addEventListener('change', () => renderDesignForm());
    renderDesignForm();
})();
