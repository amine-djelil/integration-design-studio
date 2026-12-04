"""Review views assembled from pinned artifacts; no new architectural conclusion."""
from .model import expect
from .assurance import SCOPE_NOTICE
from .i18n import tr


def markdown(store, run_ref):
    expect(run_ref, "Run")
    store.closure([run_ref])
    run = store.get(run_ref)["content"]
    dossier = store.get(run["dossier"])["content"]
    validation = store.get(run["validation"])["content"]
    analysis = store.get(run["analysis"])["content"]
    def escape(text):
        return str(text).replace("|", "\\|").replace("\n", " ")
    lines = [tr("# Review dossier — {name}").format(name=escape(dossier["name"])), "", tr(SCOPE_NOTICE), "",
        tr("Processing status: **{mode}**. This status is not a human approval.").format(mode=validation["mode"]), "",
        tr("Pinned executor: `{engine}`.").format(engine=validation["engine"]), "",
        tr("## Examined references"), "", tr("| Role | Exact reference | Fingerprint |"), "|---|---|---|"]
    for role in ("requirement", "flow", "context"):
        r = dossier[role]
        lines.append("| " + role + " | " + store.token(r) + " | `" + r["sha256"] + "` |")
    lines += ["", tr("## Controls and analyses"), "",
              tr("| Rule | Version | Method | Result | Obligation | Justification |"),
              "|---|---|---|---|---|---|"]
    for f in validation["checks"]:
        lines.append("| " + " | ".join(map(escape, [f["rule_id"], f["rule_version"], f["method"], f["status"],
            tr("mandatory") if f["mandatory"] else tr("optional"), f["message"]])) + " |")
    lines += ["", tr("Deterministic coverage: {evaluated}/{total} rules applicable or of unknown applicability.").format(
                  evaluated=validation["coverage"]["evaluated"], total=validation["coverage"]["total"]), "",
              tr("Declared AI: {provider}; model: {model}. Contributions remain advisory.").format(
                  provider=escape(analysis["assistant"]["provider"]), model=escape(analysis["assistant"]["model"])), "",
              tr("## Pinned sources"), "", tr("| Source | Declared version | Origin | Classification |"), "|---|---|---|---|"]
    for ref in dossier["sources"]:
        s = store.get(ref)["content"]
        lines.append("| " + " | ".join(map(escape, [store.token(ref), s["version"], s["origin"], s["classification"]])) + " |")
    lines += ["", tr("## Expected arbitrations"), ""]
    for ref in run["arbitrations"]:
        a = store.get(ref)["content"]
        lines.append(tr("- {rule}: {question}; role: {role}").format(
            rule=escape(a["rule_id"]), question=escape(a["question"]), role=a["requested_role"]))
    if not run["arbitrations"]:
        lines.append(tr("No unresolved mandatory arbitration detected; no approval inferred."))
    lines += ["", tr("## Decisions recorded for this run"), ""]
    decisions = [store.get(r) for r in store.all_refs("ArchitectureDecision")
                 if store.get(r)["content"]["run"] == run_ref]
    for decision in decisions:
        c = decision["content"]
        lines.append(tr("- {id}: {outcome}; declared actor: {actor}; assurance: {assurance}; {rationale}").format(
            id=escape(decision["id"]), outcome=c["outcome"], actor=escape(c["actor"]),
            assurance=c["assurance"], rationale=escape(c["rationale"])))
        for resolution in c["resolutions"]:
            question = store.get(resolution["arbitration"])["content"]
            lines.append(tr("  - Resolved arbitration {rule}: {rationale}").format(
                rule=escape(question["rule_id"]), rationale=escape(resolution["rationale"])))
    if not decisions:
        lines.append(tr("No decision recorded. The dossier awaits a human review."))
    lines += ["", tr("Controls apply to the declarations of the dossier, not to an observed deployment."),
              tr("Reference integrity is checked; it does not prove the authenticity of the sources."), ""]
    return "\n".join(lines)
