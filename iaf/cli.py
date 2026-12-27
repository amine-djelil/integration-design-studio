"""CLI stable entry points; JSON stdout, explicit nonzero processing states.

`iaf.cli:main` and `python -m iaf` are the entry points. Parsing and dispatch of each domain live in
`cli_core` (application, workspace, schemas), `cli_design`, `cli_review`, `cli_knowledge`, `cli_llm`
and `cli_bench`; this module only assembles them in the historical order (kept for `--help`)."""
import argparse
import json
import os
import sys

from . import __version__
from . import cli_bench, cli_core, cli_design, cli_knowledge, cli_llm, cli_review, cli_sign
from .model import FrameworkError, fail

# Order of the sub-commands in `iaf --help`; every name is registered by exactly one domain module.
ORDER = (
    'app', 'compose', 'patterns', 'audit-log', 'migrate-dossiers',
    'decision-sign', 'decision-record', 'decision-verify', 'decision-canonical', 'init', 'put', 'catalog', 'dossier', 'analyze', 'run', 'validate',
    'decision', 'review-form', 'impact', 'replay', 'export', 'import', 'report', 'verify', 'demo', 'design',
    'evidence-index', 'preanalysis', 'evidence-review', 'evaluate-decision', 'decision-skeleton', 'knowledge-import',
    'knowledge-search', 'knowledge-embed', 'repin', 'alternatives', 'document-index', 'llm-assist-prepare', 'llm-assist-import',
    'llm-assist-call', 'expert-metrics', 'knowledge-controls', 'benchmark-architectures', 'benchmark-semantic',
    'benchmark-technical', 'evaluate-rule-corpus', 'llm-prepare', 'llm-import', 'llm-call', 'design-verify',
    'calm-export', 'design-status', 'design-revise', 'guide', 'design-demo', 'review-demo', 'guide-demo',
    'behavior-demo', 'behavior-trace', 'source-import', 'schemas', 'guidance', 'show', 'list',
)

DOMAINS = (cli_core, cli_design, cli_review, cli_knowledge, cli_llm, cli_bench, cli_sign)


def registry():
    """Map each command name to (add_parser, handle); refuse duplicates across domains."""
    table = {}
    for module in DOMAINS:
        for name, entry in module.COMMANDS.items():
            if name in table:
                raise RuntimeError('Duplicate CLI command ' + name)
            table[name] = entry
    return table


def default_language():
    value = os.environ.get("IAF_LANG")
    return value if value in ("en", "fr") else "en"


def parser():
    p = argparse.ArgumentParser(prog="iaf", description="Integration architecture framework reference CLI")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--workspace", default=".workspace", help="Workspace path (default .workspace)")
    p.add_argument("--lang", choices=["en", "fr"], default=default_language(),
                   help="Language of generated reports (default en, or IAF_LANG)")
    cli_core.add_plugins_option(p)
    commands = p.add_subparsers(dest="command", required=True)
    table = registry()
    for name in ORDER:
        table[name][0](commands, name)
    return p


def dispatch(args):
    entry = registry().get(args.command)
    if entry is None:
        fail("COMMAND_UNKNOWN", args.command)
    return entry[1](args)


def _utf8_pipes():
    """A pipe or file on Windows defaults to the locale code page (cp1252): JSON with characters outside it
    would fail to print, and a parent decoding UTF-8 would misread it. Consoles already use Unicode."""
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream.encoding.lower().replace('-', '') != 'utf8' and not stream.isatty():
                stream.reconfigure(encoding='utf-8')
        except (AttributeError, ValueError, OSError):
            pass  # replaced streams (tests, embedding) are left as they are


def main(argv=None):
    _utf8_pipes()
    args = parser().parse_args(argv)
    try:
        from .i18n import language
        with language(args.lang):
            result, code = dispatch(args)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False))
        return code
    except FrameworkError as exc:
        print(json.dumps({"error": {"code": exc.code, "message": str(exc)}, "mode": "Blocked"}), file=sys.stderr)
        return 4
    except (OSError, UnicodeError, ValueError) as exc:
        print(json.dumps({"error": {"code": "IO_ERROR", "message": str(exc)}, "mode": "Blocked"}), file=sys.stderr)
        return 4
    except (EOFError, KeyboardInterrupt):
        print(json.dumps({'error': {'code': 'INTERRUPTED', 'message': 'Operation interrupted'}}), file=sys.stderr)
        return 130
