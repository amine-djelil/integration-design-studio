"""Rule selection, meaningful deterministic checks, and strict module interfaces.

Kernel module: it imports only ``model`` and ``registry`` (import-boundary test). Findings that
come from the application layer (design, Studio pilot, policies) or from plugins are injected
through a ``Registry`` (ADR-034); without one, only the rules themselves are evaluated."""
import hashlib
from pathlib import Path
from . import __version__
from .model import (PROVIDER, FrameworkError, canonical, digest, expect, fail, ref_of, validate)
from .registry import Registry

# The empty kernel registry: no finding source, no plugin predicate, no plugin.
KERNEL = Registry()

MISSING = object()


# A rule whose applicability cannot be determined keeps its declared method in the
# finding (the report must not relabel a human rule as deterministic); the message is a
# constant so that arbitration code can recognise the state without a contract change.
UNKNOWN_APPLICABILITY = "Applicability cannot be determined because context is missing"


# Replay states (ADR-032). A fingerprint mismatch alone is not a defect: the result is
# recomputed with the current engine and compared, ignoring only the recorded engine pin.
SAME_ENGINE = "IDENTICAL"
ENGINE_CHANGED_RESULT_IDENTICAL = "IDENTICAL_UNDER_CURRENT_ENGINE"
ENGINE_CHANGED_RESULT_CHANGED = "CHANGED_UNDER_CURRENT_ENGINE"
# Codes raised when a recomputation disagrees with the archive. With an unchanged engine they
# mean the archive was altered; with a changed engine they mean the new code gives another result.
RESULT_DIVERGENCE_CODES = frozenset({"ANALYSIS_MISMATCH", "VALIDATION_MISMATCH", "ARBITRATION_MISMATCH",
                                     "DESIGN_REPLAY", "ENGINE_RESULT_CHANGED"})


def fingerprint():
    """Pin executable source and published schemas, not timestamps or paths.

    Deliberately broad (every module, not a hand-picked core): an incomplete list would let a
    result-changing edit claim the same engine. Readability across versions comes from
    equivalence replay (``allow_engine_change``), not from a narrower pin."""
    root = Path(__file__).parent
    items = [(p.relative_to(root).as_posix(), hashlib.sha256(p.read_bytes()).hexdigest())
             for pattern in ("*.py", "schemas/*.json") for p in sorted(root.glob(pattern))]
    return digest({"version": __version__, "files": items})


def inputs(store, dossier_ref):
    expect(dossier_ref, "IntegrationDossier")
    store.closure([dossier_ref])
    dossier = store.get(dossier_ref)["content"]
    out = {"dossier": {"content": dossier}}
    for name, kind in [("requirement", "IntegrationRequirement"), ("flow", "IntegrationFlow"),
                       ("context", "ArchitectureContext")]:
        expect(dossier[name], kind)
        out[name] = store.get(dossier[name])
    for r in dossier["sources"]:
        expect(r, "SourceSnapshot")
    return out


def collect_rules(store, refs):
    if not refs:
        fail("RULESET_MISSING", "At least one explicit ruleset is required")
    rules = {}
    for ref in refs:
        expect(ref, "RuleSet")
        store.closure([ref])
        for rule in store.get(ref)["content"]["rules"]:
            if rule["id"] in rules and canonical(rules[rule["id"]]) != canonical(rule):
                fail("RULE_CONFLICT", "Conflicting active rules: " + rule["id"])
            rules[rule["id"]] = rule
    return [rules[key] for key in sorted(rules)]


def lookup(data, path):
    value = data
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            return MISSING
        value = value[part]
    return value


def applicability(rule, data):
    selector = {'organization': 'context.content.organization',
                'technology': 'context.content.platform'}.get(rule['scope'])
    if selector and not any(c['path'] == selector for c in rule['applies']):
        return 'UNKNOWN'
    if selector and lookup(data, selector) in ('UNSPECIFIED', 'UNBOUND'):
        return 'UNKNOWN'
    unknown = False
    for condition in rule["applies"]:
        value = lookup(data, condition["path"])
        if value is MISSING:
            unknown = True
        elif 'contains' in condition:
            if not isinstance(value, list):
                unknown = True
            elif not any(canonical(x) == canonical(condition['contains']) for x in value):
                return 'NO'
        elif canonical(value) != canonical(condition["equals"]):
            return "NO"
    return "UNKNOWN" if unknown else "YES"


def predicate(rule, data, registry=None):
    spec = rule["predicate"]
    value = lookup(data, spec["path"])
    op = spec["op"]
    if op.startswith("x-"):
        return plugin_predicate(op, value, spec, registry or KERNEL)
    if op == "present":
        return value is not MISSING and value is not None
    if op == "nonempty":
        if value is MISSING or value is None:
            return False
        if isinstance(value, str):
            return bool(value.strip())
        if isinstance(value, (list, dict)):
            return bool(value)
        return None
    if value is MISSING:
        return None
    expected = spec.get("value")
    if op == "equals":
        return canonical(value) == canonical(expected)
    if op == "in":
        if not isinstance(expected, list):
            fail("RULE_INVALID", "in requires an array")
        return any(canonical(value) == canonical(x) for x in expected)
    if op == "min_count":
        if type(expected) is not int or expected < 0:
            fail("RULE_INVALID", "min_count requires a nonnegative integer")
        # Counts elements of a collection only: a string is not a collection of items, so it is
        # NOT_EVALUATED rather than silently counted by characters.
        return len(value) >= expected if isinstance(value, (list, dict)) else None
    fail("RULE_INVALID", "Unsupported predicate")


def plugin_predicate(op, value, spec, registry):
    function = registry.predicate(op)
    if function is None:
        fail("PREDICATE_UNAVAILABLE", "Predicate " + op + " needs a plugin that is not loaded (ADR-034)")
    if value is MISSING:
        return None
    answer = function(value, spec.get("value"))
    if answer is not None and type(answer) is not bool:
        fail("PLUGIN_INVALID", "Predicate " + op + " must return true, false or null")
    return answer


def evaluate(store, dossier_ref, ruleset_refs, assistant, engine=None, registry=None):
    """``registry`` injects finding sources and plugins; ``None`` means the kernel alone."""
    registry = registry or KERNEL
    data = inputs(store, dossier_ref)
    rules = collect_rules(store, ruleset_refs)
    validate(assistant, PROVIDER)
    rule_by_id = {r["id"]: r for r in rules}
    cited = {canonical(r) for r in data["dossier"]["content"]["sources"]}
    provider_findings = {}
    for finding in assistant["findings"]:
        identifier = finding["rule_id"]
        if identifier not in rule_by_id or rule_by_id[identifier]["method"] != "assisted":
            fail("PROVIDER_INVALID", "Contributions must target an existing assisted rule")
        if identifier in provider_findings:
            fail("PROVIDER_INVALID", "Duplicate advisory finding")
        for ref in finding["evidence"]:
            if canonical(ref) not in cited:
                fail("EVIDENCE_INVALID", "Assistant cited a source outside the pinned dossier")
            store.get(ref)
        provider_findings[identifier] = finding
    findings = []
    for rule in rules:
        state = applicability(rule, data)
        status, message = "NOT_EVALUATED", "Required analysis has not been performed"
        evidence = [data["dossier"]["content"]["flow"], data["dossier"]["content"]["context"]]
        if state == "NO":
            status, message = "NOT_APPLICABLE", "Applicability condition is false"
        elif state == "UNKNOWN":
            message = UNKNOWN_APPLICABILITY
        elif rule["method"] == "deterministic":
            answer = predicate(rule, data, registry)
            status = "NOT_EVALUATED" if answer is None else "PASS" if answer else "FAIL"
            message = rule["description"] + ": " + status
            evidence += data["dossier"]["content"]["sources"]
        elif rule["method"] == "human":
            message = "Explicit human arbitration required: " + rule["description"]
        elif rule["id"] in provider_findings:
            item = provider_findings[rule["id"]]
            status, message, evidence = "ADVISORY", item["message"], item["evidence"]
        elif rule["method"] == "assisted":
            message = "Optional AI contribution unavailable; no model result invented"
        findings.append({"rule_id": rule["id"], "rule_version": rule["version"], "status": status,
            "method": rule["method"],
            "severity": rule["severity"], "mandatory": rule["mandatory"],
            "waivable": rule["waivable"], "message": message, "evidence": evidence})
    registry.check_reserved(rules)
    findings.extend(registry.findings(store, dossier_ref, engine or fingerprint()))
    result = {"dossier": dossier_ref, "rulesets": ruleset_refs, "findings": findings,
              "assistant": assistant, "engine": engine or fingerprint()}
    plugins = registry.provenance()
    if plugins:
        result["plugins"] = plugins
    return result


def mode_for(findings):
    if any(f["mandatory"] and f["status"] == "FAIL" and not f["waivable"] for f in findings):
        return "Blocked"
    if any(f["mandatory"] and f["status"] in ("FAIL", "NOT_EVALUATED", "ADVISORY") for f in findings):
        return "Partial"
    return "Continue"


def validate_analysis(store, analysis_ref, *, allow_engine_change=False, registry=None):
    """Recompute an analysis. Strict by default; with ``allow_engine_change`` a different
    executor is accepted only if it reproduces exactly the archived findings. The plugins
    recorded in the analysis are part of the executor (ADR-034)."""
    registry = registry or KERNEL
    expect(analysis_ref, "AnalysisResult")
    store.closure([analysis_ref])
    analysis = store.get(analysis_ref)["content"]
    recorded_plugins = analysis.get("plugins", [])
    plugins_changed = recorded_plugins != registry.provenance()
    changed = analysis["engine"] != fingerprint()
    if changed and not allow_engine_change:
        fail("ENGINE_MISMATCH", "Replay requires the original executor fingerprint")
    if plugins_changed and not allow_engine_change:
        fail("PLUGIN_MISMATCH", "Replay requires the plugins recorded in the analysis")
    changed = changed or plugins_changed
    # Recompute under the recorded pin so that only the findings are compared.
    try:
        expected = evaluate(store, analysis["dossier"], analysis["rulesets"], analysis["assistant"],
                            engine=analysis["engine"], registry=registry)
    except FrameworkError as exc:
        if changed and exc.code == "DESIGN_REPLAY":
            fail("ENGINE_RESULT_CHANGED", "The current engine proposes a different design for this dossier; rerun it")
        raise
    if plugins_changed:
        expected.pop("plugins", None)
        if recorded_plugins:
            expected["plugins"] = recorded_plugins
    if expected != analysis:
        if changed:
            fail("ENGINE_RESULT_CHANGED", "The current engine computes different findings for this dossier; rerun it to obtain a current review")
        fail("ANALYSIS_MISMATCH", "Analysis differs from independently recomputed checks")
    checks = expected["findings"]
    return {"dossier": analysis["dossier"], "rulesets": analysis["rulesets"], "analysis": analysis_ref,
            "engine": analysis["engine"], "checks": checks, "mode": mode_for(checks),
            "coverage": {"evaluated": sum(x["status"] in ("PASS", "FAIL") for x in checks),
                         "total": sum(x["status"] != "NOT_APPLICABLE" for x in checks)}}
