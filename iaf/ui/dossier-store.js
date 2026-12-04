'use strict';
// v1.27.0 (ADR-033 step 3): one dossier store, one decision record.
// Loaded last on "/" and on "/review". On "/", it says when dossiers of an earlier version wait
// for `iaf migrate-dossiers` (they stay readable, read-only). On "/review", it shows the review's
// decision records and lets the user record a decision or minutes: a declaration by the local
// account, never an authenticated approval. No HTML is built from data (textContent only).
Object.assign(IAF_FR, {
"read-only until migrated": "lecture seule jusqu’à la migration",
" dossier(s) from an earlier version are read-only until they are migrated.": " dossier(s) d’une version antérieure sont en lecture seule jusqu’à leur migration.",
"Close the application, then run: ": "Fermez l’application, puis lancez : ",
" (backup, replay before and after, reversible with --rollback).": " (sauvegarde, rejeu avant et après, réversible avec --rollback).",
"Review decision and minutes": "Décision et compte rendu de la revue",
"Recorded as a declaration by your local account: IAF authenticates nobody and approves nothing. The review is recomputed first and the record pins its exact result.": "Enregistré comme une déclaration de votre compte local : IAF n’authentifie personne et n’approuve rien. La revue est d’abord recalculée et l’enregistrement épingle son résultat exact.",
"No decision or minutes recorded for this review.": "Aucune décision ni compte rendu enregistré pour cette revue.",
"This review is stored in the layout of an earlier version: read-only until it is migrated (iaf migrate-dossiers).": "Cette revue est stockée dans l’organisation d’une version antérieure : lecture seule jusqu’à sa migration (iaf migrate-dossiers).",
"Outcome": "Issue",
"Approve under its assumptions": "Approuver sous ses hypothèses",
"Approve with conditions": "Approuver avec conditions",
"Reject": "Rejeter",
"Defer": "Reporter",
"Minutes only (no verdict)": "Compte rendu seul (sans verdict)",
"Rationale": "Justification",
"Minutes (optional unless minutes only)": "Compte rendu (facultatif sauf compte rendu seul)",
"Conditions, one per line (approval with conditions)": "Conditions, une par ligne (approbation avec conditions)",
"I have examined this review and declare this record for its exact result.": "J’ai examiné cette revue et je déclare cet enregistrement pour son résultat exact.",
"Record": "Enregistrer",
"Confirm the record first.": "Confirmez d’abord l’enregistrement.",
"Record saved (declared, not authenticated).": "Enregistrement effectué (déclaré, non authentifié).",
"declared by ": "déclaré par ",
"supersedes the previous record": "remplace l’enregistrement précédent",
"Conditions: ": "Conditions : ",
"Minutes: ": "Compte rendu : "
});

// v1.27.1: one view of the decision records (iaf-dossier-decision/0.1), shared by the Studio
// ("/", design dossiers, called from app.js render()) and the review workbench ("/review").
// It shows each record's outcome, rationale, version or result, time, declared-not-authenticated
// approval, the SHA-256 chain status (a clear warning when BROKEN) and the canonical decisions
// that have no record yet. textContent only; French in i18n.js (task w3-decision block).
// ADR-036 (task w8-sign): optional SSH signatures. A decision record shows its approval status
// (DECLARED_NOT_AUTHENTICATED, SIGNED_VERIFIED, SIGNED_UNTRUSTED, SIGNATURE_UNVERIFIABLE); an
// unsigned one shows the exact CLI command and the SHA-256 of the bytes to sign (the web app never
// handles private keys). A signature record (iaf-dossier-signature/0.1) names the record it signs.
const SIGNED_STATUS = {VERIFIED: 'SIGNED_VERIFIED', UNTRUSTED: 'SIGNED_UNTRUSTED', UNVERIFIABLE: 'SIGNATURE_UNVERIFIABLE', INVALID: 'SIGNATURE_INVALID'};

function signatureLine(make, row) {
    const status = SIGNED_STATUS[row.status] || row.status;
    const text = status + ' · ' + tr("signed by ") + (row.principal || '?') + ' · ' + (row.fingerprint || '?')
        + (row.trusted_by ? ' · ' + tr("listed in allowed_signers of the ") + (row.trusted_by === 'root' ? tr("project root") : tr("dossier")) : '');
    const p = make('p', text, 'small decision-record-signature');
    p.dataset.signature = status;
    return p;
}

function signatureMeaning(status) {
    return {
        SIGNED_VERIFIED: tr("the signature verifies and its key is listed for this principal in an allowed_signers file you manage. It proves possession of that key, not organizational authority."),
        SIGNED_UNTRUSTED: tr("the signature verifies, but this principal and key are not listed in any allowed_signers file of this root or dossier."),
        SIGNATURE_UNVERIFIABLE: tr("ssh-keygen (OpenSSH) was not found on this computer: the signature cannot be verified here."),
    }[status] || tr("declared, not authenticated: IAF authenticates nobody and approves nothing.");
}

function decisionRecordItem(r, signatures) {
    const make = typeof el === 'function' ? el : element;
    const item = make('li', undefined, 'decision-record');
    item.dataset.record = r.id || '';
    const results = signatures?.results || [];
    if (r.schema === 'iaf-dossier-signature/0.1') {
        item.classList.add('signature-record');
        item.append(make('strong', tr("Signature record") + ' #' + r.seq + ' · ' + tr("signs decision record #") + (r.signs?.seq ?? '?')
            + ' · ' + String(r.recorded_at || '').slice(0, 19).replace('T', ' ')));
        const row = results.find(x => x.seq === r.seq);
        if (row) item.append(signatureLine(make, row));
        return item;
    }
    const head = tr("Decision record") + ' #' + r.seq + ' · ' + r.outcome + ' · ' + String(r.recorded_at || '').slice(0, 19).replace('T', ' ')
        + ' · ' + tr("declared by ") + (r.actor?.account || '?') + (r.previous ? ' · ' + tr("supersedes the previous record") : '');
    item.append(make('strong', head));
    const target = r.target || {};
    const pinned = [];
    if (Number.isInteger(target.revision)) pinned.push(tr("version ") + target.revision);
    else if (r.dossier?.kind === 'design') pinned.push(tr("version not recorded"));
    if (target.run?.id) pinned.push(tr("run ") + target.run.id);
    if (target.result_sha256) pinned.push(tr("review result ") + String(target.result_sha256).slice(0, 12) + '…');
    if (r.migrated_from) pinned.push(tr("written by the migration from the canonical decision"));
    if (pinned.length) item.append(make('p', pinned.join(' · '), 'small decision-record-target'));
    const mine = results.filter(x => x.signs === r.seq);
    const best = ['VERIFIED', 'UNTRUSTED', 'UNVERIFIABLE'].find(s => mine.some(x => x.status === s));
    const status = best ? SIGNED_STATUS[best] : (r.approval || 'DECLARED_NOT_AUTHENTICATED');
    const approval = make('p', status + ' · ' + signatureMeaning(status), 'small decision-record-approval');
    approval.dataset.approval = status;
    item.append(approval);
    for (const row of mine.filter(x => x.embedded)) item.append(signatureLine(make, row));
    const unsigned = (signatures?.unsigned || []).find(x => x.seq === r.seq);
    if (unsigned) {
        const how = make('p', tr("To sign this record, run on your computer (the application never handles private keys): "), 'small decision-record-sign');
        how.append(make('code', unsigned.command), make('span', ' · ' + tr("SHA-256 of the bytes to sign: ")), make('code', unsigned.canonical_sha256));
        item.append(how);
    }
    if (r.rationale) item.append(make('p', tr("Rationale: ") + r.rationale, 'hint'));
    if (r.exceptions?.length) item.append(make('p', tr("Conditions: ") + r.exceptions.join(' ; '), 'hint'));
    if (r.minutes) item.append(make('p', tr("Minutes: ") + r.minutes, 'hint'));
    return item;
}

function decisionRecordsView(records, chain, missing, options = {}) {
    const make = typeof el === 'function' ? el : element;
    const box = make('div', undefined, 'decision-records');
    if (options.id) box.id = options.id;
    records = records || [];
    missing = missing || [];
    const status = chain?.status || (records.length ? 'INTACT' : 'EMPTY');
    box.append(make('h4', tr("Decision records")));
    const line = make('p', tr("Record chain (SHA-256): ") + status
        + (status === 'INTACT' ? ' · ' + tr("every record is unchanged since it was written.") : ''), 'small chain-status');
    line.dataset.chain = status;
    box.append(line);
    if (status === 'BROKEN' && chain.cause === 'SIGNATURE_INVALID') {
        const warning = make('p', tr("Warning: SIGNATURE_INVALID at record #") + (chain.broken_at ?? '?')
            + tr(". Its SSH signature does not verify against the record: the record or its signature was changed after signing. Only the records before it are shown, and no decision can be recorded until the dossier is restored from a backup."), 'hint warning error chain-broken signature-invalid');
        warning.setAttribute('role', 'alert');
        box.append(warning);
    } else if (status === 'BROKEN') {
        const warning = make('p', tr("Warning: the decision record chain is BROKEN at record #") + (chain.broken_at ?? '?')
            + tr(". A record was modified, removed or reordered after it was written. Only the records before it are shown, and no decision can be recorded until the dossier is restored from a backup."), 'hint warning error chain-broken');
        warning.setAttribute('role', 'alert');
        box.append(warning);
    }
    const signatures = chain?.signatures;
    if (signatures && (signatures.results?.length || signatures.allowed_signers?.length)) {
        const trust = (signatures.allowed_signers || []).map(f => (f.scope === 'root' ? tr("project root") : tr("dossier")) + ' ' + String(f.sha256).slice(0, 12) + '… (' + f.entries + ')');
        const summary = make('p', tr("SSH signatures (namespace iaf-decision): ") + signatures.status + ' · ' + tr("allowed_signers: ")
            + (trust.length ? trust.join(', ') : tr("none")) + ' · ' + tr("a valid signature proves possession of a listed key, not organizational authority."), 'small signature-status');
        summary.dataset.signatures = signatures.status;
        box.append(summary);
    }
    if (signatures?.tool === 'UNAVAILABLE' && signatures.results?.length) {
        box.append(make('p', tr("ssh-keygen (OpenSSH) was not found on this computer: the signature cannot be verified here."), 'hint warning signature-unverifiable'));
    }
    const list = make('ol', undefined, 'decision-record-list');
    if (options.listId) list.id = options.listId;
    for (const r of records) list.append(decisionRecordItem(r, signatures));
    for (const m of missing) {
        const item = make('li', undefined, 'decision-record missing-record warning');
        item.append(make('strong', tr("Missing decision record") + ' · ' + m.outcome + ' · ' + String(m.decided_at || '').slice(0, 19).replace('T', ' ')),
            make('p', tr("This decision has no decision record yet (dossier of an earlier version, or an interrupted write). It is written by iaf migrate-dossiers, or before the next decision; it is never invented."), 'small'));
        if (m.rationale) item.append(make('p', tr("Rationale: ") + m.rationale, 'hint'));
        list.append(item);
    }
    if (list.children.length) box.append(list);
    else box.append(make('p', options.empty || tr("No decision record."), 'hint'));
    return box;
}

(function dossierStore() {
    const make = typeof el === 'function' ? el : element;
    const OUTCOMES = [['approve', tr("Approve under its assumptions")], ['approve_with_exceptions', tr("Approve with conditions")],
        ['reject', tr("Reject")], ['defer', tr("Defer")], ['minutes', tr("Minutes only (no verdict)")]];

    // ------------------------------------------------------------ "/": a migration is available
    function migrationBanner(index) {
        const aside = document.querySelector('aside');
        if (!aside || !index || !index.migration) return;
        document.getElementById('migration-banner')?.remove();
        if (!index.migration.available) return;
        const legacy = index.migration.legacy || {};
        const box = make('div', undefined, 'aside-note migration-banner');
        box.id = 'migration-banner';
        box.setAttribute('role', 'status');
        box.append(make('p', String((legacy.design || 0) + (legacy.review || 0)) + tr(" dossier(s) from an earlier version are read-only until they are migrated.")));
        const how = make('p', tr("Close the application, then run: "), 'small');
        how.append(make('code', 'iaf migrate-dossiers --root <root> --dry-run'), make('span', ' → '), make('code', '--apply'),
            make('span', tr(" (backup, replay before and after, reversible with --rollback).")));
        box.append(how);
        const list = document.getElementById('projects');
        aside.insertBefore(box, list ? list.previousElementSibling || list : aside.firstChild);
    }
    if (typeof projects === 'function' && document.getElementById('projects')) {
        const storeApi = api;
        api = async function (path, body, ...rest) {
            const result = await storeApi(path, body, ...rest);
            if (path === '/api/dossiers' && body === undefined) migrationBanner(result);
            return result;
        };
    }

    // ------------------------------------------------------------ "/review": decision records
    function decisionPanel(id, data) {
        document.getElementById('review-decision')?.remove();
        const host = document.getElementById('step-results');
        if (!host) return;
        const box = make('section', undefined, 'review-decision');
        box.id = 'review-decision';
        box.append(make('h3', tr("Review decision and minutes")),
            make('p', tr("Recorded as a declaration by your local account: IAF authenticates nobody and approves nothing. The review is recomputed first and the record pins its exact result."), 'hint'));
        const records = data.decisions || [];
        box.append(decisionRecordsView(records, data.decision_chain, [], {listId: 'review-decision-records',
            empty: tr("No decision or minutes recorded for this review.")}));
        if (data.decision_chain?.status === 'BROKEN') {
            host.append(box);
            return;
        }
        if (data.storage === 'LEGACY_READ_ONLY') {
            box.append(make('p', tr("This review is stored in the layout of an earlier version: read-only until it is migrated (iaf migrate-dossiers)."), 'hint warning'));
            host.append(box);
            return;
        }
        const form = make('form');
        form.id = 'review-decision-form';
        const field = (label, control) => {
            const l = make('label', label, 'field');
            l.append(control);
            return l;
        };
        const outcome = make('select');
        outcome.id = 'review-decision-outcome';
        for (const [value, label] of OUTCOMES) {
            const o = make('option', label);
            o.value = value;
            outcome.append(o);
        }
        outcome.value = 'defer';
        const rationale = make('textarea');
        rationale.id = 'review-decision-rationale';
        rationale.rows = 3;
        const minutes = make('textarea');
        minutes.id = 'review-decision-minutes';
        minutes.rows = 3;
        const conditions = make('textarea');
        conditions.id = 'review-decision-conditions';
        conditions.rows = 2;
        const confirmBox = make('input');
        confirmBox.type = 'checkbox';
        confirmBox.id = 'review-decision-confirm';
        const confirmLabel = make('label', undefined, 'with-source');
        confirmLabel.append(confirmBox, make('span', ' ' + tr("I have examined this review and declare this record for its exact result.")));
        const submit = make('button', tr("Record"), 'primary');
        submit.type = 'submit';
        form.append(field(tr("Outcome"), outcome), field(tr("Rationale"), rationale), field(tr("Minutes (optional unless minutes only)"), minutes),
            field(tr("Conditions, one per line (approval with conditions)"), conditions), confirmLabel, submit);
        form.onsubmit = async event => {
            event.preventDefault();
            try {
                if (!confirmBox.checked) throw new Error(tr("Confirm the record first."));
                const body = {outcome: outcome.value, rationale: rationale.value.trim() || null, minutes: minutes.value.trim() || null,
                    exceptions: conditions.value.split('\n').map(x => x.trim()).filter(Boolean), expected_records: records.length, confirmed: true};
                const answer = await api('/api/review/cases/' + id + '/decision', body);
                decisionPanel(id, answer);
                notify(tr("Record saved (declared, not authenticated)."));
            } catch (err) {
                notify(err.message, true);
            }
        };
        box.append(form);
        host.append(box);
    }

    if (typeof readCase === 'function' && document.getElementById('step-results')) {
        const storeRead = readCase;
        readCase = async function (id) {
            await storeRead(id);
            try {
                if (caseId !== id) return;
                decisionPanel(id, await api('/api/review/cases/' + id));
            } catch (err) {
                notify(err.message, true);
            }
        };
    }
})();
