"""Executable synthetic acceptance scenarios; no real architectural approvals."""
import copy
from pathlib import Path
import shutil

from . import __version__
from .catalog import import_catalogs
from .engine import fingerprint
from .model import fail, read_json
from .providers import FileProvider
from .report import markdown
from .service import impact, make_dossier, record_decision, replay, run, save
from .store import Store, atomic_json


def execute(output):
    output = output.resolve()
    if output.exists():
        fail("OUTPUT_EXISTS", "Choose a new demonstration directory")
    source = Path(__file__).resolve().parent.parent / "examples"
    if not source.exists():
        # Installed wheel includes the demonstration fixture within the package.
        source = Path(__file__).resolve().parent / "fixtures"
    output.mkdir(parents=True)
    shutil.copytree(source / "catalog", output / "catalog")
    shutil.copytree(source / "technology", output / "technology")
    workspace = Store.initialize(output / "workspace", demonstration=True)
    catalog = output / "catalog" / "catalog.json"
    catalogs = [catalog, output / "technology" / "catalog.json"]
    with workspace.transaction():
        sources, policies = import_catalogs(workspace, catalogs)
        requirement = save(workspace, "IntegrationRequirement", "order-delivery", read_json(source / "requirement.json"))
        flow = save(workspace, "IntegrationFlow", "order-delivery", read_json(source / "flow.json"))
        context = save(workspace, "ArchitectureContext", "workato-design", read_json(source / "context.json"))
        initial = make_dossier(workspace, "delivery", "Synthetic ERP delivery", requirement, flow, context, sources)
    first = run(workspace, initial, policies)
    first_decision = record_decision(workspace, "demo-initial", first, "approve",
        "DEMONSTRATION ONLY — synthetic approval to exercise immutable history")
    bad_flow = copy.deepcopy(read_json(source / "flow.json"))
    del bad_flow["authentication"]
    with workspace.transaction():
        bad = save(workspace, "IntegrationFlow", "order-delivery", bad_flow)
        bad_dossier = make_dossier(workspace, "delivery", "Revision without authentication", requirement, bad, context, sources)
    blocked = run(workspace, bad_dossier, policies)
    rejected = record_decision(workspace, "demo-reject", blocked, "reject",
        "DEMONSTRATION ONLY — missing authentication declaration", previous=first_decision)
    with workspace.transaction():
        fixed = save(workspace, "IntegrationFlow", "order-delivery", read_json(source / "flow.json"))
        fixed_dossier = make_dossier(workspace, "delivery", "Corrected revision", requirement, fixed, context, sources)
    corrected = run(workspace, fixed_dossier, policies)
    approved = record_decision(workspace, "demo-corrected", corrected, "approve",
        "DEMONSTRATION ONLY — corrected declarations; no deployment attested", previous=rejected)
    unknown_context = copy.deepcopy(read_json(source / "context.json"))
    del unknown_context["public_exposure"]
    with workspace.transaction():
        unknown = save(workspace, "ArchitectureContext", "unknown-exposure", unknown_context)
        unknown_dossier = make_dossier(workspace, "unknown", "Exposition inconnue", requirement, fixed, unknown, sources)
    partial = run(workspace, unknown_dossier, policies)
    regulated_context = copy.deepcopy(read_json(source / "context.json"))
    regulated_context["organization"] = "synthetic-regulated"
    with workspace.transaction():
        regulated = save(workspace, "ArchitectureContext", "regulated", regulated_context)
        regulated_dossier = make_dossier(workspace, "regulated", "Arbitrage attendu", requirement, fixed, regulated, sources)
    human = run(workspace, regulated_dossier, policies)
    resolved_decision = record_decision(workspace, "demo-human-resolved", human, "approve",
        "DEMONSTRATION ONLY — ordinary human arbitration is distinct from a waiver",
        previous=approved, resolutions={"example-human": "Synthetic explicit assessment of the regulated scenario"})
    # Optional imported assistant output, explicitly simulated rather than a model execution.
    contribution = {"provider": "synthetic-provider-A", "model": "fixture-not-a-live-model",
        "prompt_version": "example-review/1", "findings": [{"rule_id": "example-advice",
        "message": "Synthetic advisory: inspect null and decimal behavior with semantic fixtures",
        "evidence": sources}]}
    atomic_json(output / "assistant-contribution.json", contribution)
    advisory = run(workspace, fixed_dossier, policies, FileProvider(output / "assistant-contribution.json"))
    # Design-level transfer to a second declared context, no native target job or code generation.
    other_context = copy.deepcopy(read_json(source / "context.json"))
    other_context.update(name="Simulated Camel demonstration", platform="simulated-camel")
    with workspace.transaction():
        other = save(workspace, "ArchitectureContext", "camel-design", other_context)
        transferred = make_dossier(workspace, "camel-delivery", "Same need on a simulated Camel context", requirement, fixed, other, sources)
    second_platform = run(workspace, transferred, policies)
    # Evolve a federated source only. Rules remain identical but their provenance gets a new revision.
    with (output / "catalog" / "source.txt").open('a', encoding='utf-8', newline='\n') as stream:
        stream.write("\nSynthetic clarification v2: re-examine the evidence, do not revoke decisions automatically.\n")
    manifest = read_json(catalog)
    manifest["sources"][0]["version"] = "2"
    atomic_json(catalog, manifest)
    with workspace.transaction():
        import_catalogs(workspace, catalogs)
    after_change = impact(workspace)
    runs = {"initial": first, "missing_auth": blocked, "corrected": corrected,
            "unknown_context": partial, "human_arbitration": human, "assistant_advisory": advisory,
            "second_declared_platform": second_platform}
    expected_modes = {"initial": "Continue", "missing_auth": "Blocked", "corrected": "Continue",
        "unknown_context": "Partial", "human_arbitration": "Partial", "assistant_advisory": "Continue",
        "second_declared_platform": "Continue"}
    for name, ref in runs.items():
        observed = replay(workspace, ref)
        if observed["mode"] != expected_modes[name]:
            fail("DEMO_FAILED", name + " produced unexpected mode")
        (output / (name + ".md")).write_text(markdown(workspace, ref), encoding="utf-8", newline='\n')
    if not any(r["decision"] == resolved_decision and r["state"] == "to_reconsider" for r in after_change["decisions"]):
        fail("DEMO_FAILED", "Transitive source impact was not detected")
    atomic_json(output / "impact.json", after_change)
    bundle = workspace.bundle(workspace.all_refs())
    atomic_json(output / "portable-bundle.json", bundle)
    imported = Store.initialize(output / "imported-workspace", demonstration=True)
    imported.import_bundle(bundle)
    for ref in runs.values():
        replay(imported, ref)
    result = {"version": __version__, "engine": fingerprint(), "scenarios": expected_modes,
        "runs": runs, "integrity": "valid", "deterministic_replay": "identical for every scenario",
        "bundle_roundtrip": "passed", "transitive_impact": "detected without rewriting historical decisions",
        "approval_assurance": "demonstration only", "platform_evidence": "declared contexts only; no Workato or Camel execution",
        "llm_evidence": "synthetic file contribution only; no model API execution"}
    atomic_json(output / "summary.json", result)
    return result
