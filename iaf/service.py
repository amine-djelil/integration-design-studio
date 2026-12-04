"""Application services. Analysis, validation and decisions remain distinct operations."""
import getpass
from .catalog import import_catalogs
from .engine import (ENGINE_CHANGED_RESULT_IDENTICAL, SAME_ENGINE, UNKNOWN_APPLICABILITY, collect_rules, evaluate,
                     fingerprint, inputs, validate_analysis as kernel_validate_analysis)
from .finding_sources import default_registry
from .model import (canonical, digest, expect, fail, references, unique_refs)
from .providers import NoAI


def save(store, kind, identifier, content, extra=()):
    return store.put(kind, identifier, content, unique_refs([*references(content), *extra]))


def make_dossier(store, identifier, name, requirement, flow, context, sources):
    for ref, kind in [(requirement, "IntegrationRequirement"), (flow, "IntegrationFlow"),
                      (context, "ArchitectureContext")]:
        expect(ref, kind)
    for ref in sources:
        expect(ref, "SourceSnapshot")
    content = {"name": name, "requirement": requirement, "flow": flow, "context": context,
               "sources": unique_refs(sources)}
    return save(store, "IntegrationDossier", identifier, content)


def validate_analysis(store, analysis, *, allow_engine_change=False, registry=None):
    """Engine replay with the application finding sources (and requested plugins) injected."""
    return kernel_validate_analysis(store, analysis, allow_engine_change=allow_engine_change,
                                    registry=registry or default_registry())


def analyze(store, dossier, rulesets, provider=None, registry=None):
    from .policy import check_current
    check_current(store, dossier)
    rulesets = unique_refs(rulesets)
    data = inputs(store, dossier)
    assistant = (provider or NoAI()).contribute(data)
    content = evaluate(store, dossier, rulesets, assistant, registry=registry or default_registry())
    return save(store, "AnalysisResult", "analysis-" + digest(content)[:24], content)


def validate_result(store, analysis, registry=None):
    content = validate_analysis(store, analysis, registry=registry)
    return save(store, "ValidationReport", "validation-" + digest(content)[:24], content)


def arbitration_contents(analysis, analysis_ref):
    requests = []
    for finding in analysis["findings"]:
        if not finding["mandatory"] or finding["status"] not in ("FAIL", "NOT_EVALUATED", "ADVISORY"):
            continue
        options = ["remediate", "reject", "defer"]
        if finding['method'] == 'human' and finding['message'] != UNKNOWN_APPLICABILITY:
            # A human rule whose applicability is unknown cannot be accepted as proposed:
            # the missing context must be supplied first (remediate), not arbitrated away.
            options.insert(0, 'accept_proposal')
        if finding["waivable"]:
            options.append("approve_with_exception")
        requests.append({"dossier": analysis["dossier"], "analysis": analysis_ref,
            "rule_id": finding["rule_id"], "rule_version": finding["rule_version"],
            "question": finding['message'] if finding['rule_id'].startswith('iaf-design-') else
                        "Resolve " + finding["rule_id"] + " for this exact dossier revision",
            "options": options, "reason": finding["message"], "requested_role": "architect",
            "waivable": finding["waivable"]})
    return requests


def run(store, dossier, rulesets, provider=None, registry=None):
    registry = registry or default_registry()
    with store.transaction():
        analysis = analyze(store, dossier, rulesets, provider, registry=registry)
        validation = validate_result(store, analysis, registry=registry)
        requests = []
        for content in arbitration_contents(store.get(analysis)["content"], analysis):
            requests.append(save(store, "ArbitrationRequest", "arbitration-" + digest(content)[:24], content))
        result = {"dossier": dossier, "analysis": analysis, "validation": validation,
                  "arbitrations": requests, "engine": fingerprint()}
        if registry.provenance():
            # Loaded plugins are visible in the run itself, not only in its analysis (ADR-034).
            result["plugins"] = registry.provenance()
        return save(store, "Run", "run-" + digest(result)[:24], result)


def replay(store, run_ref, *, allow_engine_change=False, registry=None):
    """Prove a run is reproducible. Strict by default (same executor required). With
    ``allow_engine_change`` a newer executor is accepted when it recomputes exactly the
    archived analysis, validation and arbitration requests (ADR-032)."""
    expect(run_ref, "Run")
    store.closure([run_ref])
    record = store.get(run_ref)["content"]
    expect(record["analysis"], "AnalysisResult")
    expect(record["validation"], "ValidationReport")
    analysis = store.get(record["analysis"])["content"]
    stored = store.get(record["validation"])["content"]
    changed = record["engine"] != fingerprint()
    if record["dossier"] != analysis["dossier"] or (changed and not allow_engine_change):
        fail("RUN_MISMATCH", "Run inputs or executor differ")
    if record["engine"] != analysis["engine"]:
        fail("RUN_MISMATCH", "Run and analysis were produced by different executors")
    if record.get("plugins", []) != analysis.get("plugins", []):
        fail("RUN_MISMATCH", "Run and analysis were produced with different plugins")
    recomputed = validate_analysis(store, record["analysis"], allow_engine_change=allow_engine_change,
                                   registry=registry)
    if stored != recomputed:
        if changed:
            fail("ENGINE_RESULT_CHANGED", "The current engine computes a different validation; rerun the dossier")
        fail("VALIDATION_MISMATCH", "Stored validation differs from recomputation")
    expected_requests = arbitration_contents(analysis, record["analysis"])
    actual_requests = []
    for ref in record["arbitrations"]:
        expect(ref, "ArbitrationRequest")
        actual_requests.append(store.get(ref)["content"])
    if sorted(map(canonical, actual_requests)) != sorted(map(canonical, expected_requests)):
        if changed:
            fail("ENGINE_RESULT_CHANGED", "The current engine raises different arbitration requests; rerun the dossier")
        fail("ARBITRATION_MISMATCH", "Run dropped or altered an arbitration request")
    return {"identical": True, "mode": stored["mode"], "engine": fingerprint(),
            "recorded_engine": record["engine"],
            "replay": ENGINE_CHANGED_RESULT_IDENTICAL if changed else SAME_ENGINE,
            "checked_rules": len(stored["checks"])}


def record_decision(store, identifier, run_ref, outcome, rationale, exceptions=(), previous=None, resolutions=None,
                    registry=None):
    # A decision may rest on a run produced by an earlier executor only if the current one
    # reproduces it exactly; otherwise ENGINE_RESULT_CHANGED asks for a rerun first.
    replay(store, run_ref, allow_engine_change=True, registry=registry)
    if outcome in ('approve', 'approve_with_exceptions'):
        from .policy import check_current
        check_current(store, store.get(run_ref)['content']['dossier'])
    if not isinstance(rationale, str) or not rationale.strip():
        fail("RATIONALE_REQUIRED", "A human rationale is required")
    actor = getpass.getuser()
    if "architect" not in store.config["reviewers"].get(actor, []):
        fail("ACTOR_UNAUTHORIZED", "Current local OS account is not an authorized architect")
    record = store.get(run_ref)["content"]
    report = store.get(record["validation"])["content"]
    exceptions = sorted(set(exceptions))
    unresolved = {f["rule_id"]: f for f in report["checks"]
                  if f["mandatory"] and f["status"] in ("FAIL", "NOT_EVALUATED", "ADVISORY")}
    resolution_records = []
    resolutions = resolutions or {}
    arbitration_by_rule = {store.get(r)["content"]["rule_id"]: r for r in record["arbitrations"]}
    for rule_id, reason in resolutions.items():
        if rule_id not in unresolved or unresolved[rule_id]["method"] != "human":
            fail("RESOLUTION_INVALID", "Only pending human-method rules can be resolved as ordinary arbitration")
        if unresolved[rule_id]["message"] == UNKNOWN_APPLICABILITY:
            fail("RESOLUTION_INVALID", "Rule " + rule_id + " has unknown applicability: complete the context instead of arbitrating it")
        if not isinstance(reason, str) or not reason.strip():
            fail("RESOLUTION_INVALID", "Each human arbitration requires its own rationale")
        resolution_records.append({"arbitration": arbitration_by_rule[rule_id], "outcome": "accepted", "rationale": reason.strip()})
    unresolved = {k: v for k, v in unresolved.items() if k not in resolutions}
    if outcome == "approve":
        if report["mode"] == "Blocked" or unresolved or exceptions:
            fail("APPROVAL_BLOCKED", "A plain approval requires all mandatory controls satisfied")
    elif outcome == "approve_with_exceptions":
        if not exceptions or set(exceptions) != set(unresolved):
            fail("EXCEPTIONS_INCOMPLETE", "List exactly every unresolved mandatory rule")
        if any(not unresolved[r]["waivable"] for r in exceptions):
            fail("NONWAIVABLE", "A nonwaivable obligation cannot be approved by exception")
        if report["mode"] == "Blocked":
            fail("APPROVAL_BLOCKED", "Blocked validation cannot be approved")
    elif outcome not in ("reject", "defer"):
        fail("DECISION_INVALID", "Unknown outcome")
    elif exceptions or resolutions:
        fail("DECISION_INVALID", "Exceptions and accepted arbitrations belong to approvals")
    dossier = store.get(record["dossier"])["content"]
    flow = dossier["flow"]
    if previous:
        expect(previous, "ArchitectureDecision")
        older = store.get(previous)["content"]
        old_flow = store.get(older["dossier"])["content"]["flow"]
        if (old_flow["kind"], old_flow["id"]) != (flow["kind"], flow["id"]):
            fail("DECISION_SCOPE", "Superseded decision belongs to another flow")
    content = {"run": run_ref, "dossier": record["dossier"], "validation": record["validation"],
        "outcome": outcome, "actor": actor, "role": "architect", "rationale": rationale.strip(),
        "exceptions": exceptions, "assurance": "demonstration" if store.config["mode"] == "demonstration" else "local_os",
        "workspace_instance": store.config["instance"], "previous": previous,
        "resolutions": sorted(resolution_records, key=lambda r: canonical(r["arbitration"]))}
    with store.transaction():
        same_id = store.latest("ArchitectureDecision", identifier)
        if same_id:
            if store.get(same_id)["content"] == content:
                return same_id
            fail("DECISION_EXISTS", "Create a new decision id and link the previous one")
        decisions = store.all_refs("ArchitectureDecision")
        related = []
        superseded = set()
        for ref in decisions:
            decision = store.get(ref)["content"]
            if decision["previous"]:
                superseded.add(canonical(decision["previous"]))
            other_flow = store.get(decision["dossier"])["content"]["flow"]
            if other_flow["id"] == flow["id"]:
                related.append(ref)
        active = [r for r in related if canonical(r) not in superseded]
        if active and (previous is None or len(active) != 1 or active[0] != previous):
            fail("PREVIOUS_REQUIRED", "Explicitly supersede the current decision for this flow")
        if previous and canonical(previous) in superseded:
            fail("PREVIOUS_SUPERSEDED", "Previous decision already has a successor")
        return save(store, "ArchitectureDecision", identifier, content)


def impact(store):
    refs = store.all_refs("ArchitectureDecision")
    superseded = {canonical(store.get(r)["content"]["previous"]) for r in refs
                  if store.get(r)["content"]["previous"] is not None}
    rows = []
    for ref in refs:
        decision = store.get(ref)["content"]
        changes = []
        # Historical predecessor links are retained but do not taint the current run.
        for a in store.closure([decision["run"]]):
            if a["kind"] not in ("IntegrationFlow", "IntegrationRequirement", "ArchitectureContext", "SourceSnapshot", "RuleSet"):
                continue
            latest = store.latest(a["kind"], a["id"])
            if latest != ref_of_local(a):
                changes.append({"used": ref_of_local(a), "current": latest})
        same_instance = decision["workspace_instance"] == store.config["instance"]
        local = same_instance and "architect" in store.config["reviewers"].get(decision["actor"], [])
        state = "superseded" if canonical(ref) in superseded else "to_reconsider" if changes else "historically_current"
        if state == "historically_current" and not local:
            state = "requires_local_ratification"
        rows.append({"decision": ref, "state": state, "changes": changes,
                     "outcome": decision["outcome"], "assurance": decision["assurance"],
                     "local_authority": local, "origin_instance_matches": same_instance,
                     "approval_applies": state == "historically_current" and local and
                         decision["assurance"] == "local_os" and decision["outcome"] in ("approve", "approve_with_exceptions")})
    return {"decisions": rows, "note": "Potential impacts are signals for human review, not automatic revocations"}


def ref_of_local(artifact):
    from .model import ref_of
    return ref_of(artifact)
