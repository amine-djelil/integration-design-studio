"""CLI commands of the optional LLM domain: upstream assistance (extract | challenge | alternatives | prefill)
and the advisory review of an existing decision result. Nothing here alters a decision."""
from .model import fail, read_json

# Inputs of llm-assist-prepare that only one operation reads; given to another operation they are refused
# rather than silently ignored (e.g. --redact only applies to the text of an extracted document).
OP_ONLY = {'source': 'extract', 'redact': 'extract', 'assessment': 'challenge', 'org_pack': 'challenge',
           'brief': 'alternatives'}
# v1.32: prefill reads an indexed document too (proposed answers of the Design entry).
ALSO_PREFILL = ('source', 'redact')


def add_max_output_tokens(command):
    command.add_argument('--max-output-tokens', type=int, metavar='N',
                         help='Output-token limit for this call (256-16384), e.g. for a model with a lower ceiling; '
                              'default: derived from the response bound')


def checked_tokens(value):
    """Refuse an out-of-range --max-output-tokens before any request file is read (LLM_LIMIT, exit 4)."""
    if value is not None:
        from .llm_review import token_limit
        token_limit(value, None)
    return value


def add_llm_assist_prepare(commands, name):
    assist_prepare = commands.add_parser(name, help='Prepare a bounded upstream LLM request (extract | challenge | alternatives | prefill); offline')
    assist_prepare.add_argument('--op', required=True, choices=['extract', 'challenge', 'alternatives', 'prefill'])
    assist_prepare.add_argument('--output', required=True)
    assist_prepare.add_argument('--source', help='Document to index (extract, prefill)')
    assist_prepare.add_argument('--assessment', help='architecture-assessment/0.1 (challenge)')
    assist_prepare.add_argument('--brief', help='design-brief/0.1 (alternatives)')
    assist_prepare.add_argument('--style', help='Style id or integration-style/0.1 file')
    assist_prepare.add_argument('--org-pack', help='Optional organization-policy-pack/0.1 passed as declared, non-authenticated context (challenge)')
    assist_prepare.add_argument('--knowledge', action='append', default=[])
    assist_prepare.add_argument('--classification', choices=['synthetic', 'internal', 'restricted'])
    assist_prepare.add_argument('--redact', action='append', default=[], help='Regex replaced by [REDACTED] in document text before prompting')
    assist_prepare.add_argument('--visuals', choices=['none', 'embedded', 'rendered'], default='none',
                                help='extract: let the model read the visuals too (images leave with the prompt). embedded = pictures '
                                     'stored in the document; rendered = also a PNG of each slide/page with visuals, made by a local '
                                     'LibreOffice when available. Default none (text only)')
    from .cli_review import add_source_url
    add_source_url(assist_prepare)
    assist_prepare.add_argument('--allow-unredacted-visuals', action='store_true',
                                help='Acknowledge that images cannot be redacted (required with --redact on internal/restricted data)')
    # ADR-037: the knowledge retrieved for challenge can use the hybrid (BM25 + embedding) ranking.
    assist_prepare.add_argument('--semantic', action='store_true',
                                help='challenge: retrieve knowledge by meaning too (reciprocal rank fusion of BM25 and an embedding '
                                     'index); the query, built from the dossier controls, follows the classification rules')
    from .cli_knowledge import add_semantic_options
    add_semantic_options(assist_prepare)


def handle_llm_assist_prepare(args):
    from .llm_assist import prepare_files, index_document
    for key, op in OP_ONLY.items():
        if getattr(args, key) and args.op != op and not (key in ALSO_PREFILL and args.op == 'prefill'):
            fail('ASSIST_INPUT', '--' + key.replace('_', '-') + ' is only used with --op ' + op
                 + (' or prefill' if key in ALSO_PREFILL else ''))
    if args.visuals != 'none' and args.op not in ('extract', 'prefill'):
        fail('ASSIST_INPUT', '--visuals is only used with --op extract or prefill')
    if args.op == 'prefill' and args.style:
        fail('ASSIST_INPUT', '--style is not used with --op prefill (the pattern stays the architect\'s choice)')
    if args.allow_unredacted_visuals and args.visuals == 'none':
        fail('ASSIST_INPUT', '--allow-unredacted-visuals only applies with --visuals embedded or rendered')
    if args.op != 'challenge' and (args.semantic or args.embedding_index or args.embedder or args.allow_private or args.allow_external):
        fail('ASSIST_INPUT', '--semantic and the embedding options are only used with --op challenge')
    if not args.semantic and (args.embedding_index or args.embedder or args.allow_private or args.allow_external):
        fail('ASSIST_INPUT', 'The embedding options are only used with --semantic')
    kwargs = {'knowledge_dirs': args.knowledge, 'classification': args.classification, 'redact_patterns': args.redact}
    if args.op not in ('extract', 'prefill') and (args.source_url or args.confluence_page or args.allow_download):
        fail('ASSIST_INPUT', '--source-url, --confluence-page and --allow-download are only used with --op extract or prefill')
    if args.op in ('extract', 'prefill'):
        if not (args.source or args.source_url or args.confluence_page):
            fail('ASSIST_INPUT', '--source is required for ' + args.op)
        from pathlib import Path as _Path
        from .cli_review import download_source
        source, record, cleanup = download_source(args, args.classification or 'synthetic',
                                                  _Path(args.output).resolve().parent)
        try:
            kwargs['document'] = index_document(source)
            if record is not None:
                kwargs['document']['source_download'] = {k: record[k] for k in ('download_id', 'url', 'host', 'fetched_at', 'sha256')}
            if args.op == 'extract':
                kwargs['style'] = args.style
            if args.visuals != 'none':
                from .visual_units import collect
                if args.redact and (args.classification or 'synthetic') != 'synthetic' and not args.allow_unredacted_visuals:
                    fail('ASSIST_VISUAL_REDACTION', 'Redaction does not apply to images: remove --visuals, or acknowledge with '
                                                    '--allow-unredacted-visuals that the images leave unredacted')
                kwargs['visuals'] = collect(source, args.visuals)
                kwargs['allow_unredacted_visuals'] = args.allow_unredacted_visuals
        finally:
            cleanup()
    elif args.op == 'challenge':
        if not args.assessment:
            fail('ASSIST_INPUT', '--assessment is required for challenge')
        kwargs['assessment'] = read_json(args.assessment)
        if args.style:
            from .styles import load_style
            kwargs['style'] = load_style(args.style)
        if args.org_pack:
            kwargs['organization_pack'] = read_json(args.org_pack)
        if args.semantic:
            from .cli_knowledge import semantic_retrieval
            from .knowledge import load_index
            vindex, embedder = semantic_retrieval(args, load_index(args.knowledge), args.knowledge)
            kwargs['retrieval'] = {'vector_index': vindex, 'embedder': embedder,
                                   'allow_private': args.allow_private, 'allow_external': args.allow_external}
    else:
        if not args.brief or not args.style:
            fail('ASSIST_INPUT', '--brief and --style are required for alternatives')
        kwargs['brief'] = read_json(args.brief)
        kwargs['style'] = args.style
    return prepare_files(args.op, args.output, **kwargs), 0


def add_llm_assist_import(commands, name):
    assist_import = commands.add_parser(name, help='Validate an LLM assistance response and write proposals (never facts)')
    assist_import.add_argument('--request', required=True)
    assist_import.add_argument('--response', required=True)
    assist_import.add_argument('--output', required=True)
    assist_import.add_argument('--knowledge', action='append', default=[])


def handle_llm_assist_import(args):
    from .llm_assist import import_files
    return import_files(args.request, args.response, args.output, knowledge_dirs=args.knowledge), 0


def add_llm_assist_call(commands, name):
    assist_call = commands.add_parser(name, help='Call a model for an assistance request; public providers synthetic-only, private endpoint with --allow-private')
    assist_call.add_argument('--request', required=True)
    assist_call.add_argument('--output', required=True)
    assist_call.add_argument('--provider', required=True, choices=['openai', 'anthropic', 'private'])
    assist_call.add_argument('--model', required=True)
    assist_call.add_argument('--allow-external', action='store_true')
    assist_call.add_argument('--allow-private', action='store_true')
    assist_call.add_argument('--timeout', type=float, default=30)
    assist_call.add_argument('--knowledge', action='append', default=[])
    add_max_output_tokens(assist_call)


def handle_llm_assist_call(args):
    from .llm_assist import call_files
    # Each consent flag belongs to one kind of provider; the other one is refused, not silently ignored.
    if args.provider == 'private' and args.allow_external:
        fail('ASSIST_INPUT', '--allow-external applies to public providers; use --allow-private with --provider private')
    if args.provider != 'private' and args.allow_private:
        fail('ASSIST_INPUT', '--allow-private applies to --provider private; use --allow-external with a public provider')
    return call_files(args.request, args.output, args.provider, args.model, allow_external=args.allow_external,
                      allow_private=args.allow_private, timeout=args.timeout, knowledge_dirs=args.knowledge,
                      max_output_tokens=checked_tokens(args.max_output_tokens)), 0


def add_llm_prepare(commands, name):
    llm_prepare = commands.add_parser(name, help='Prepare a bounded advisory prompt from an existing decision result; offline')
    llm_prepare.add_argument('--result', required=True, help='Pinned decision result.json from evaluate-decision')
    llm_prepare.add_argument('--output', required=True, help='New directory (may contain sensitive summaries)')


def handle_llm_prepare(args):
    from .llm_review import prepare_file
    return prepare_file(args.result, args.output), 0


def add_llm_import(commands, name):
    llm_import = commands.add_parser(name, help='Import and validate an LLM review response without altering the architecture decision')
    llm_import.add_argument('--request', required=True)
    llm_import.add_argument('--response', required=True)
    llm_import.add_argument('--result', required=True, help='Original decision result.json for freshness validation')
    llm_import.add_argument('--output', required=True)


def handle_llm_import(args):
    from .llm_review import import_file
    return import_file(args.request, args.response, args.result, args.output), 0


def add_llm_call(commands, name):
    llm_call = commands.add_parser(name, help='Explicit optional model API call for synthetic data only')
    llm_call.add_argument('--request', required=True)
    llm_call.add_argument('--result', required=True)
    llm_call.add_argument('--provider', required=True, choices=['openai', 'anthropic'])
    llm_call.add_argument('--model', required=True)
    llm_call.add_argument('--allow-external', action='store_true', help='Explicit authorization for this one model call')
    llm_call.add_argument('--timeout', type=float, default=30)
    llm_call.add_argument('--output', required=True)
    add_max_output_tokens(llm_call)


def handle_llm_call(args):
    from .llm_review import call_file
    return call_file(args.request, args.result, args.output, args.provider, args.model,
                     allow_external=args.allow_external, timeout=args.timeout,
                     max_output_tokens=checked_tokens(args.max_output_tokens)), 0


COMMANDS = {
    'llm-assist-prepare': (add_llm_assist_prepare, handle_llm_assist_prepare),
    'llm-assist-import': (add_llm_assist_import, handle_llm_assist_import),
    'llm-assist-call': (add_llm_assist_call, handle_llm_assist_call),
    'llm-prepare': (add_llm_prepare, handle_llm_prepare),
    'llm-import': (add_llm_import, handle_llm_import),
    'llm-call': (add_llm_call, handle_llm_call),
}
