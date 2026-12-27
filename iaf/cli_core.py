"""CLI commands of the local application, the trusted workspace and shared utilities.

Each command is a pair (add_parser(commands, name), handle(args) -> (result, exit_code)).
`iaf.cli` assembles them in a fixed order; this module holds no global state.
"""
import argparse
from pathlib import Path
import subprocess

from .catalog import import_catalogs
from .model import SCHEMAS, fail, read_json
from .providers import FileProvider
from .report import markdown
from .service import (analyze, impact, make_dossier, record_decision, replay, run,
                      save, validate_result)
from .store import Store, atomic_json

MODES = {"Continue": 0, "Partial": 2, "Blocked": 3}

PLUGINS_HELP = ("Comma-separated plugin names (name or group:name) to load (ADR-034); "
                "overrides IAF_PLUGINS, an empty value loads none")


def add_plugins_option(parser, default=None):
    """--plugins is accepted before the command (global) and after the commands that evaluate rules.
    The command-level option uses SUPPRESS so that it does not reset a global value it was not given."""
    parser.add_argument("--plugins", default=default, metavar="NAME[,NAME]", help=PLUGINS_HELP)


def plugin_registry(args):
    """Registry for --plugins, or None to keep the service default (IAF_PLUGINS, else no plugin)."""
    value = getattr(args, "plugins", None)
    if value is None:
        return None
    from .finding_sources import default_registry
    return default_registry(plugins=[n.strip() for n in value.split(",") if n.strip()])


def default_root():
    return str(Path.home() / 'IAF-projects')


# --- local application, audit log, demo, schemas, guidance -----------------------------

def add_app(commands, name):
    app = commands.add_parser(name, help='Run the local end-to-end browser application')
    app.add_argument('--root', default=default_root(), help='Local project directory')
    app.add_argument('--port', type=int, default=0)
    app.add_argument('--demo', action='store_true', help='Accept synthetic projects only')
    app.add_argument('--preview', action='store_true', help='Synthetic-only managed preview')
    app.add_argument('--open', action='store_true', help='Open the local address in a browser')
    # Same dest as the global --lang: when given after `app` it overrides it, otherwise the global value stays.
    app.add_argument('--lang', choices=['en', 'fr'], default=argparse.SUPPRESS,
                     help='Default interface and report language (each browser can switch)')
    app.add_argument('--host', choices=['127.0.0.1', '0.0.0.0'], default='127.0.0.1',
                     help='Bind address; 0.0.0.0 only with --preview --demo (synthetic data), with a warning')
    app.add_argument('--allow-llm-calls', action='store_true',
                     help='Let the review workbench call a model from this server (same guards as llm-assist-call: '
                          'credentials from the environment, consent per call); off by default')
    app.add_argument('--allow-downloads', action='store_true',
                     help='Enable "Import from a link" (Confluence page or https URL), with a consent per download; '
                          'the Confluence site and token come from IAF_CONFLUENCE_URL and IAF_CONFLUENCE_TOKEN; off by default')
    app.add_argument('--embedding-index', help='Offer "Search by meaning" for missing controls with this EMBEDDINGS.json '
                                               '(built by knowledge-embed over the packaged knowledge); off by default')
    app.add_argument('--embedder', help='Name of the iaf.embedders plugin that built the index (built-in embedders need none)')


def handle_app(args):
    from .web import serve
    # The opt-ins are passed only when given: the default call is exactly the one before v1.30.
    extra = {'allow_llm_calls': True} if args.allow_llm_calls else {}
    if args.allow_downloads:
        extra['allow_downloads'] = True
    if args.embedder and not args.embedding_index:
        fail('APP_INPUT', '--embedder is only used with --embedding-index')
    if args.embedding_index:
        extra.update({'embedding_index': args.embedding_index, 'embedder': args.embedder})
    serve(args.root, args.port, args.demo, args.preview, args.open, host=args.host, language=args.lang, **extra)
    return {'stopped': True}, 0


def add_audit_log(commands, name):
    audit = commands.add_parser(name, help='Verify or show the local hash-chained audit log of an application root')
    audit.add_argument('action', choices=['verify', 'show'])
    audit.add_argument('--root', default=default_root(), help='Local project directory (as for iaf app)')
    audit.add_argument('--limit', type=int, default=50, help='Entries to show (show only)')


def handle_audit_log(args):
    from .audit_log import read as audit_read, verify as audit_verify
    if args.action == 'verify':
        report = audit_verify(args.root)
        return report, (1 if report['status'] == 'BROKEN' else 0)
    if not 1 <= args.limit <= 10000:
        fail('AUDIT_LIMIT', 'Limit must be between 1 and 10000')
    return {'entries': audit_read(args.root, limit=args.limit), 'verification': audit_verify(args.root)}, 0


def add_demo(commands, name):
    demo = commands.add_parser(name, help="Run isolated synthetic scenarios, never real approvals")
    demo.add_argument("--output", required=True)


def handle_demo(args):
    from .demo import execute
    return execute(Path(args.output)), 0


def add_schemas(commands, name):
    schema = commands.add_parser(name)
    schema.add_argument("--output", required=True)


def all_schemas():
    """Every exported JSON schema, by file stem (core, design and review contracts)."""
    from .design_contracts import DESIGN_SCHEMAS
    from .decision_evaluation import REQUEST as DECISION_REQUEST
    from .intake import INTAKE, ANSWERS
    from .policy import CATALOG, SNAPSHOT
    from .context_rules import RULEBOOK as CONTEXT_RULEBOOK, CONTEXT as CONTEXT_INPUT
    from .context_rule_corpus import CORPUS as RULE_CORPUS, LABELS as EXPERT_LABELS
    from .decision_stress import REQUEST as STRESS_CASES
    from .criterion_dependencies import REQUEST as DEPENDENCY_REQUEST
    from .design_dossier import REQUEST as DESIGN_DETAILS
    from .organization_governance import PACK as ORG_PACK, CONTEXT as ORG_CONTEXT
    from .semantic_challenges import BRIDGE as SEMANTIC_BRIDGE
    from .semantic_benchmark import MANIFEST as SEMANTIC_CORPUS
    from .technical_warrants import REQUEST as TECHNICAL_WARRANTS
    from .technical_benchmark import MANIFEST as TECHNICAL_CORPUS
    from .technical_expert_reviews import LABELS as TECHNICAL_EXPERT_LABELS
    from .knowledge import SOURCE as KNOWLEDGE_SOURCE
    from .embeddings import INDEX as KNOWLEDGE_EMBEDDING_INDEX
    from .facets import DICTIONARY as FACET_DICTIONARY
    from .interface_inventory import INVENTORY as INTERFACE_INVENTORY
    from .interface_rules import PACK as INTERFACE_RULES
    from .preanalysis import CONFIRMATION_CONTRACT, SETTINGS_CONTRACT
    from .styles import STYLE as INTEGRATION_STYLE
    from .expert_metrics import RECORD as EXPERT_RECORD
    packaged = Path(__file__).parent / 'schemas'
    extra = {'intake': INTAKE, 'guided-answers': ANSWERS,
             'interface-inventory': INTERFACE_INVENTORY,
             'preanalysis-confirmation': CONFIRMATION_CONTRACT,
             'preanalysis-settings': SETTINGS_CONTRACT,
             'interface-rules': INTERFACE_RULES,
             'governed-catalog': CATALOG, 'governed-snapshot': SNAPSHOT,
             'architecture-assessment': read_json(packaged / 'architecture-assessment.schema.json'),
             'architecture-decision-evaluation': DECISION_REQUEST,
             'contextual-rulebook': CONTEXT_RULEBOOK,
             'contextual-design-context': CONTEXT_INPUT,
             'contextual-rule-corpus': RULE_CORPUS,
             'contextual-expert-labels': EXPERT_LABELS,
             'architecture-stress-cases': STRESS_CASES,
             'criterion-dependencies': DEPENDENCY_REQUEST,
             'architecture-design-details': DESIGN_DETAILS,
             'organization-policy-pack': ORG_PACK,
             'organization-design-context': ORG_CONTEXT,
             'architecture-benchmark': read_json(packaged / 'architecture-benchmark.schema.json'),
             'architecture-semantic-bridge': SEMANTIC_BRIDGE,
             'architecture-semantic-mutation-corpus': SEMANTIC_CORPUS,
             'architecture-technical-warrants': TECHNICAL_WARRANTS,
             'architecture-technical-warrant-corpus': TECHNICAL_CORPUS,
             'architecture-technical-expert-labels': TECHNICAL_EXPERT_LABELS,
             'knowledge-source': KNOWLEDGE_SOURCE,
             'knowledge-embedding-index': KNOWLEDGE_EMBEDDING_INDEX,
             'facet-dictionary': FACET_DICTIONARY,
             'integration-style': INTEGRATION_STYLE,
             'expert-review-record': EXPERT_RECORD}
    return [SCHEMAS, DESIGN_SCHEMAS, extra]


def handle_schemas(args):
    groups = all_schemas()
    root = Path(args.output)
    root.mkdir(parents=True, exist_ok=True)
    for group in groups:
        for name, value in group.items():
            atomic_json(root / (name + ".schema.json"), value)
    return {"schemas": sum(len(group) for group in groups), "directory": str(root)}, 0


def add_guidance(commands, name):
    guidance = commands.add_parser(name, help="Read versioned project assistant procedures")
    from .guidance import NAMES
    guidance.add_argument("--name", choices=NAMES, required=True)


def handle_guidance(args):
    from .guidance import load
    return load(args.name), 0


# --- trusted local workspace (--workspace) ---------------------------------------------

def add_init(commands, name):
    init = commands.add_parser(name, help="Create a trusted local workspace")
    init.add_argument("--git", action="store_true")


def handle_init(args):
    store = Store.initialize(args.workspace)
    if args.git:
        try:
            subprocess.run(["git", "init", "--initial-branch=main", str(store.root)],
                           check=True, capture_output=True, text=True, encoding='utf-8')
        except (OSError, subprocess.CalledProcessError) as exc:
            fail("GIT_INIT_FAILED", "Workspace created, but Git initialization failed: " + str(exc))
    return {"workspace": str(store.root), "instance": store.config["instance"],
            "assurance": "local_os", "note": "Trusted local account, not enterprise SSO"}, 0


def add_put(commands, name):
    put = commands.add_parser(name, help="Create/revise a canonical input object")
    put.add_argument("--kind", required=True, choices=["IntegrationRequirement", "IntegrationFlow", "ArchitectureContext"])
    put.add_argument("--id", required=True)
    put.add_argument("--file", required=True, help="JSON content, not an artifact envelope")


def handle_put(args):
    store = Store(args.workspace)
    with store.transaction():
        ref = save(store, args.kind, args.id, read_json(args.file))
    return {"ref": ref, "token": store.token(ref)}, 0


def add_catalog(commands, name):
    catalog = commands.add_parser(name, help="Snapshot explicit federated catalogs")
    catalog.add_argument("paths", nargs="+")


def handle_catalog(args):
    store = Store(args.workspace)
    with store.transaction():
        sources, rulesets = import_catalogs(store, args.paths)
    return {"sources": sources, "rulesets": rulesets}, 0


def add_dossier(commands, name):
    dossier = commands.add_parser(name, help="Create a pinned integration dossier")
    for key in ("id", "name", "requirement", "flow", "context"):
        dossier.add_argument("--" + key, required=True)
    dossier.add_argument("--source", action="append", default=[])


def handle_dossier(args):
    store = Store(args.workspace)
    with store.transaction():
        ref = make_dossier(store, args.id, args.name, store.resolve(args.requirement),
                           store.resolve(args.flow), store.resolve(args.context), [store.resolve(r) for r in args.source])
    return {"ref": ref, "token": store.token(ref)}, 0


def add_operation(commands, name):
    operation = commands.add_parser(name)
    operation.add_argument("--dossier", required=True)
    operation.add_argument("--ruleset", action="append", required=True)
    operation.add_argument("--assistant-output", help="Optional provider contribution JSON; no API calls")
    add_plugins_option(operation, argparse.SUPPRESS)


def handle_operation(args):
    store = Store(args.workspace)
    dossier = store.resolve(args.dossier)
    rulesets = [store.resolve(r) for r in args.ruleset]
    provider = FileProvider(args.assistant_output) if args.assistant_output else None
    registry = plugin_registry(args)
    if args.command == "analyze":
        with store.transaction():
            ref = analyze(store, dossier, rulesets, provider, registry=registry)
        return {"ref": ref, "token": store.token(ref)}, 0
    ref = run(store, dossier, rulesets, provider, registry=registry)
    validation = store.get(store.get(ref)["content"]["validation"])["content"]
    return {"ref": ref, "token": store.token(ref), "mode": validation["mode"],
            "approval": "not_recorded"}, MODES[validation["mode"]]


def add_validate(commands, name):
    validation = commands.add_parser(name)
    validation.add_argument("--analysis", required=True)
    add_plugins_option(validation, argparse.SUPPRESS)


def handle_validate(args):
    store = Store(args.workspace)
    with store.transaction():
        ref = validate_result(store, store.resolve(args.analysis), registry=plugin_registry(args))
    mode = store.get(ref)["content"]["mode"]
    return {"ref": ref, "mode": mode}, MODES[mode]


def add_decision(commands, name):
    decision = commands.add_parser(name, help="Record an explicit local human arbitration")
    for key in ("id", "run", "rationale"):
        decision.add_argument("--" + key, required=True)
    decision.add_argument("--outcome", choices=["approve", "approve_with_exceptions", "reject", "defer"], required=True)
    decision.add_argument("--exception", action="append", default=[])
    decision.add_argument("--previous")
    decision.add_argument("--resolve", action="append", default=[], metavar="RULE=RATIONALE",
                          help="Accept an ordinary human arbitration, without waiving a rule")
    decision.add_argument('--resolutions-file', help='Human-completed review-resolutions/0.1 JSON pinned to this Run')
    add_plugins_option(decision, argparse.SUPPRESS)


def handle_decision(args):
    store = Store(args.workspace)
    resolutions = {}
    if args.resolutions_file:
        if args.resolve:
            fail('RESOLUTION_INVALID', 'Choose either --resolve or --resolutions-file')
        from .review_forms import load_resolutions
        resolutions = load_resolutions(store, store.resolve(args.run), args.resolutions_file)
    for value in args.resolve:
        if "=" not in value:
            fail("RESOLUTION_INVALID", "Use RULE=RATIONALE")
        rule_id, reason = value.split("=", 1)
        if rule_id in resolutions:
            fail("RESOLUTION_INVALID", "Duplicate arbitration resolution")
        resolutions[rule_id] = reason
    ref = record_decision(store, args.id, store.resolve(args.run), args.outcome,
                          args.rationale, args.exception, store.resolve(args.previous) if args.previous else None,
                          resolutions, registry=plugin_registry(args))
    return {"ref": ref, "token": store.token(ref)}, 0


def _safe_output(store, path, code, message):
    """Resolve an output path that must not land inside the workspace state."""
    output = Path(path).resolve()
    if output.is_relative_to(store.objects.resolve()) or output == store.root / "workspace.json":
        fail(code, message)
    return output


def add_review_form(commands, name):
    review_form = commands.add_parser(name, help='Create an empty human review form; no approval')
    review_form.add_argument('--run', required=True)
    review_form.add_argument('--output', required=True)


def handle_review_form(args):
    from .review_forms import make_form
    store = Store(args.workspace)
    output = _safe_output(store, args.output, 'OUTPUT_UNSAFE', 'Review forms must not replace workspace state')
    if output.exists():
        fail('OUTPUT_EXISTS', 'Refusing to overwrite a human review form')
    value = make_form(store, store.resolve(args.run))
    atomic_json(output, value)
    return {'output': str(output), 'questions': len(value['items']), 'approval': 'NOT_RECORDED'}, 0


def add_impact(commands, name):
    commands.add_parser(name)


def handle_impact(args):
    return impact(Store(args.workspace)), 0


def add_replay(commands, name):
    replay_cmd = commands.add_parser(name)
    replay_cmd.add_argument("--run", required=True)
    replay_cmd.add_argument("--allow-engine-change", action="store_true",
                            help='Accept a newer engine if it reproduces the archived result exactly (ADR-032); strict by default')
    add_plugins_option(replay_cmd, argparse.SUPPRESS)


def handle_replay(args):
    store = Store(args.workspace)
    return replay(store, store.resolve(args.run), allow_engine_change=args.allow_engine_change,
                  registry=plugin_registry(args)), 0


def add_export(commands, name):
    export = commands.add_parser(name)
    export.add_argument("--root", action="append", required=True)
    export.add_argument("--output", required=True)
    export.add_argument("--include-restricted", action="store_true")


def handle_export(args):
    store = Store(args.workspace)
    roots = [store.resolve(r) for r in args.root]
    bundle = store.bundle(roots)
    if not args.include_restricted and any(a["kind"] == "SourceSnapshot" and
                                           a["content"]["classification"] in ("internal", "restricted")
                                           for a in bundle["payload"]["artifacts"]):
        fail("EXPORT_RESTRICTED", "Explicit --include-restricted required for nonpublic source snapshots")
    output = _safe_output(store, args.output, "OUTPUT_UNSAFE", "Do not export over workspace state")
    if output.exists():
        fail("OUTPUT_EXISTS", "Refusing to overwrite export")
    atomic_json(output, bundle)
    return {"output": str(output), "sha256": bundle["sha256"],
            "artifacts": len(bundle["payload"]["artifacts"])}, 0


def add_import(commands, name):
    imp = commands.add_parser(name)
    imp.add_argument("--file", required=True)


def handle_import(args):
    store = Store(args.workspace)
    path = Path(args.file)
    if path.stat().st_size > 32 * 1024 * 1024:
        fail("BUNDLE_LIMIT", "Bundle exceeds 32 MiB")
    roots = store.import_bundle(read_json(path))
    return {"roots": roots, "note": "Imported decisions preserve origin; local ratification is required"}, 0


def add_report(commands, name):
    report = commands.add_parser(name)
    report.add_argument("--run", required=True)
    report.add_argument("--output", required=True)


def handle_report(args):
    store = Store(args.workspace)
    content = markdown(store, store.resolve(args.run))
    output = _safe_output(store, args.output, "OUTPUT_UNSAFE", "Report must not replace workspace state")
    if output.exists():
        fail("OUTPUT_EXISTS", "Refusing to overwrite an existing report")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8", newline='\n')
    return {"output": str(output)}, 0


def add_verify(commands, name):
    verify = commands.add_parser(name)
    verify.add_argument("--integrity-only", action="store_true")
    add_plugins_option(verify, argparse.SUPPRESS)


def handle_verify(args):
    store = Store(args.workspace)
    refs = store.all_refs()
    store.closure(refs)
    replayed = 0
    if not args.integrity_only:
        registry = plugin_registry(args)
        for r in refs:
            if r["kind"] == "Run":
                replay(store, r, registry=registry)
                replayed += 1
    return {"artifacts": len(refs), "replayed_runs": replayed, "integrity": "valid"}, 0


def add_show(commands, name):
    show = commands.add_parser(name)
    show.add_argument("reference")


def handle_show(args):
    store = Store(args.workspace)
    return store.get(store.resolve(args.reference)), 0


def add_list(commands, name):
    commands.add_parser(name)


def handle_list(args):
    return {"artifacts": Store(args.workspace).all_refs()}, 0


COMMANDS = {
    'app': (add_app, handle_app),
    'audit-log': (add_audit_log, handle_audit_log),
    'migrate-dossiers': __import__('iaf.dossier_migration', fromlist=['CLI']).CLI,  # ADR-033 step 3
    'demo': (add_demo, handle_demo),
    'schemas': (add_schemas, handle_schemas),
    'guidance': (add_guidance, handle_guidance),
    'init': (add_init, handle_init),
    'put': (add_put, handle_put),
    'catalog': (add_catalog, handle_catalog),
    'dossier': (add_dossier, handle_dossier),
    'analyze': (add_operation, handle_operation),
    'run': (add_operation, handle_operation),
    'validate': (add_validate, handle_validate),
    'decision': (add_decision, handle_decision),
    'review-form': (add_review_form, handle_review_form),
    'impact': (add_impact, handle_impact),
    'replay': (add_replay, handle_replay),
    'export': (add_export, handle_export),
    'import': (add_import, handle_import),
    'report': (add_report, handle_report),
    'verify': (add_verify, handle_verify),
    'show': (add_show, handle_show),
    'list': (add_list, handle_list),
}
