"""CLI commands of the design domain: composition, patterns, guided intake, designs and their revisions,
behaviors, source adapters, style alternatives and the design demos."""
from pathlib import Path

from .model import digest, fail, read_json
from .store import atomic_json


def _optional_json(path):
    return read_json(path) if path else None


def _design_mode_code(result):
    return 3 if result['mode'] == 'Blocked' else 2


def add_compose(commands, name):
    compose = commands.add_parser(name, help='Validate a bounded linear EIP design and optionally run a synthetic witness')
    compose.add_argument('--file', required=True)
    compose.add_argument('--witness')
    compose.add_argument('--output', required=True, help='New output directory')


def handle_compose(args):
    from .composition import check, run as compose_run
    design = read_json(args.file)
    refs = check(design)
    result = compose_run(design, read_json(args.witness)) if args.witness else {
        'schema': 'composition-design-check/0.1', 'design_sha256': digest(design),
        'references': refs, 'assurance': 'structural-only', 'native_execution': 'NOT_RUN'}
    output = Path(args.output)
    if output.exists():
        fail('OUTPUT_EXISTS', 'Use a new composition output directory')
    output.mkdir(parents=True)
    atomic_json(output / 'design.json', design)
    atomic_json(output / 'result.json', result)
    return result, 0


def add_patterns(commands, name):
    patterns = commands.add_parser(name, help='Inspect and validate sourced pattern metadata; no automatic policy approval')
    patterns.add_argument('--file', help='Optional pattern-library/0.1 JSON')
    patterns.add_argument('--classification', choices=['public', 'internal', 'restricted'], default='internal',
                          help='Snapshot classification when exporting')
    patterns.add_argument('--id', help='Show one pattern with its sources and limitations')
    patterns.add_argument('--export', help='Export snapshots and separate opt-in draft policies to a new directory')


def handle_patterns(args):
    from .patterns import load, get, export
    library = load(args.file)
    if args.export:
        return export(args.export, library, args.classification), 0
    if args.id:
        return get(args.id, library), 0
    return {'schema': library['schema'], 'version': library['version'], 'sha256': digest(library),
            'patterns': [{'id': p['id'], 'title': p['title'], 'family': p['family'], 'level': p['implementation']['level'],
                          'sources': [s['url'] for s in p['sources']]} for p in library['patterns']]}, 0


def add_design(commands, name):
    design = commands.add_parser(name, help="Propose a target view from a platform-neutral design brief")
    design.add_argument("--need", required=True, help="design-brief/0.1 JSON")
    design.add_argument("--profile", required=True, help="Explicit design-profile/0.1 JSON")
    design.add_argument("--observations", help="Optional technology-neutral source-evidence/0.1 JSON")
    design.add_argument("--options", help="Structured alternatives and proposed choice, design-options/0.1")
    design.add_argument("--justifications", help="Mechanisms and verification plans, design-justifications/0.1")
    design.add_argument('--behavior', help='Optional integration-behavior/0.1 declarations')
    design.add_argument("--classification", choices=['internal', 'restricted', 'synthetic'], default='internal')
    design.add_argument("--output", required=True, help="New output directory")
    design.add_argument('--catalog', action='append', default=[], help='Explicit independent local catalog, repeatable')


def handle_design(args):
    from .design import build
    result = build(read_json(args.need), read_json(args.profile), args.output,
                   _optional_json(args.observations), args.classification,
                   _optional_json(args.options), _optional_json(args.justifications), args.catalog,
                   _optional_json(args.behavior))
    return result, _design_mode_code(result)


def add_design_verify(commands, name):
    design_verify = commands.add_parser(name, help="Replay a design from its pinned inputs")
    design_verify.add_argument("--file", required=True)
    design_verify.add_argument("--allow-engine-change", action="store_true",
                               help='Accept a newer engine if it reproduces the archived result exactly (ADR-032); strict by default')


def handle_design_verify(args):
    from .design import verify_document
    return verify_document(args.file, allow_engine_change=args.allow_engine_change), 0


def add_calm_export(commands, name):
    calm_export = commands.add_parser(name, help='Export a logical CALM 1.2 projection of a verified design')
    calm_export.add_argument('--file', required=True)
    calm_export.add_argument('--output', required=True)
    calm_export.add_argument('--include-restricted', action='store_true')


def handle_calm_export(args):
    from .calm import export_document
    return export_document(args.file, args.output, args.include_restricted), 0


def add_design_status(commands, name):
    design_status = commands.add_parser(name, help="Show decisions applying to the exact design review")
    design_status.add_argument("--file", required=True)


def handle_design_status(args):
    from .design import review_status
    return review_status(args.file), 0


REVISABLE = ('profile', 'observations', 'options', 'justifications', 'behavior')


def add_design_revise(commands, name):
    design_revise = commands.add_parser(name, help='Create a new design revision in the same project')
    design_revise.add_argument('--file', required=True, help='Latest design document')
    for field in ('need',) + REVISABLE:
        design_revise.add_argument('--' + field, help='Replacement JSON; omitted inputs remain pinned')
    design_revise.add_argument('--catalog', action='append', default=None,
                               help='Replace explicit catalogs; omitted catalogs remain pinned')


def handle_design_revise(args):
    from .design import revise
    result = revise(args.file, brief=_optional_json(args.need),
                    **{key: _optional_json(getattr(args, key)) for key in REVISABLE}, catalogs=args.catalog)
    return result, _design_mode_code(result)


def add_guide(commands, name):
    guide = commands.add_parser(name, help='Start from an objective; propose patterns and collect missing answers')
    entry = guide.add_mutually_exclusive_group(required=True)
    entry.add_argument('--objective', help='Initial need in plain language')
    entry.add_argument('--file', help='Previously generated intake.json')
    guide.add_argument('--answers', help='Completed answers.json; unknown values stay null')
    guide.add_argument('--behavior-answers', help='Optional behavior-answers/0.1; unknown values stay null')
    guide.add_argument('--interactive', action='store_true', help='Ask missing questions in the terminal')
    guide.add_argument('--profile', help='Optional target profile, otherwise target remains UNBOUND')
    guide.add_argument('--catalog', action='append', default=[])
    guide.add_argument('--classification', choices=['internal', 'restricted', 'synthetic'], default='internal')
    guide.add_argument('--output', required=True)


def handle_guide(args):
    from .intake import guide, collect, make_intake
    intake = read_json(args.file) if args.file else make_intake(args.objective)
    answers = _optional_json(args.answers)
    if args.interactive:
        answers = collect(intake, answers)
    return guide(args.output, intake=intake, answers=answers, profile=_optional_json(args.profile),
                 catalogs=args.catalog, classification=args.classification,
                 behavior_answers=_optional_json(args.behavior_answers))


def _add_demo(help_text):
    def add(commands, name):
        demo = commands.add_parser(name, help=help_text)
        demo.add_argument("--output", required=True)
    return add


def _handle_demo(module):
    def handle(args):
        from importlib import import_module
        return import_module('.' + module, __package__).execute(args.output), 0
    return handle


def add_behavior_trace(commands, name):
    behavior_trace = commands.add_parser(name, help='Trace caller-labelled outcomes through a declared behavior')
    behavior_trace.add_argument('--behavior', required=True)
    behavior_trace.add_argument('--events', required=True, help='behavior-trace/0.1 JSON bound to behavior hash')
    behavior_trace.add_argument('--output', required=True)


def handle_behavior_trace(args):
    from .behavior import simulate
    output = Path(args.output)
    if output.exists():
        fail('OUTPUT_EXISTS', 'Refusing to overwrite an illustrative trace')
    value = simulate(read_json(args.behavior), read_json(args.events))
    atomic_json(output, value)
    return {'output': str(output), 'state': value['state'], 'platform_execution': 'NOT_RUN'}, 0


def add_source_import(commands, name):
    source_import = commands.add_parser(name, help="Convert a source-specific export to neutral observations")
    source_import.add_argument("--adapter", choices=['migration-plan'], required=True)
    source_import.add_argument("--file", required=True)
    source_import.add_argument("--output", required=True)


def handle_source_import(args):
    from .design_adapters import source_observations
    from .design_contracts import check_source
    value = check_source(source_observations(read_json(args.file)))
    output = Path(args.output)
    if output.exists():
        fail('OUTPUT_EXISTS', 'Refusing to overwrite existing observations')
    atomic_json(output, value)
    return {'output': str(output), 'qualification': value['qualification']}, 0


def add_alternatives(commands, name):
    alternatives_cmd = commands.add_parser(name, help='Draft sourced design-options/0.1 candidates from an integration style')
    alternatives_cmd.add_argument('--style', required=True, help='Style id or integration-style/0.1 JSON file')
    alternatives_cmd.add_argument('--brief', required=True, help='design-brief/0.1 JSON')
    alternatives_cmd.add_argument('--knowledge', action='append', default=[])
    alternatives_cmd.add_argument('--output', required=True, help='New directory for options-draft.json and ALTERNATIVES.md')


def handle_alternatives(args):
    from .styles import load_style, alternatives, render as render_alternatives
    from .knowledge import load_index
    from .design_contracts import check_brief
    brief = check_brief(read_json(args.brief))
    draft = alternatives(load_style(args.style), brief, load_index(args.knowledge))
    target = Path(args.output)
    if target.exists():
        fail('OUTPUT_EXISTS', 'Alternatives output directory already exists')
    target.mkdir(parents=True)
    atomic_json(target / 'options-draft.json', draft['options'])
    atomic_json(target / 'alternatives.json', draft)
    (target / 'ALTERNATIVES.md').write_text(render_alternatives(draft), encoding='utf-8', newline='\n')
    return {'output': str(target), 'candidates': len(draft['options']['alternatives']),
            'criteria': len(draft['options']['criteria']), 'assurance': draft['assurance']}, 0


COMMANDS = {
    'compose': (add_compose, handle_compose),
    'patterns': (add_patterns, handle_patterns),
    'design': (add_design, handle_design),
    'design-verify': (add_design_verify, handle_design_verify),
    'calm-export': (add_calm_export, handle_calm_export),
    'design-status': (add_design_status, handle_design_status),
    'design-revise': (add_design_revise, handle_design_revise),
    'guide': (add_guide, handle_guide),
    'design-demo': (_add_demo("Compare two illustrative targets and a synthetic migration"), _handle_demo('design_demo')),
    'review-demo': (_add_demo('Exercise unified design review with synthetic decisions only'), _handle_demo('review_demo')),
    'guide-demo': (_add_demo('Run offline guided need-to-design and draft governance examples'), _handle_demo('guided_demo')),
    'behavior-demo': (_add_demo('Exercise declared failure paths without platform execution'), _handle_demo('behavior_demo')),
    'behavior-trace': (add_behavior_trace, handle_behavior_trace),
    'source-import': (add_source_import, handle_source_import),
    'alternatives': (add_alternatives, handle_alternatives),
}
