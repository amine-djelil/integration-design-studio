"""CLI commands of the knowledge domain: ingestion, lexical and optional hybrid search, embedding index, reference controls."""
from .model import fail


def add_knowledge_import(commands, name):
    knowledge_import = commands.add_parser(name, help='Ingest organization pages, Confluence spaces or previous reviews into a local knowledge directory')
    knowledge_import.add_argument('--output', required=True, help='Knowledge directory (created if missing)')
    knowledge_import.add_argument('--source-id', required=True)
    knowledge_import.add_argument('--issuer', help='Organization or team owning the pages (required with --markdown or --confluence)')
    knowledge_import.add_argument('--classification', default='internal', choices=['synthetic', 'internal', 'restricted', 'public'])
    knowledge_import.add_argument('--markdown', help='Directory of Markdown/HTML pages (Confluence or Git export)')
    knowledge_import.add_argument('--confluence', help='Confluence base URL (HTTPS); token read from IAF_CONFLUENCE_TOKEN')
    knowledge_import.add_argument('--space', help='Confluence space key')
    knowledge_import.add_argument('--label', help='Optional Confluence label filter')
    knowledge_import.add_argument('--reviews', help='Workbench root whose previous reviews are indexed')
    # None = not given: Markdown defaults to 'organization'; Confluence is always 'organization' and
    # previous reviews always 'review_history', so a contradicting --kind is refused instead of ignored.
    knowledge_import.add_argument('--kind', default=None, choices=['organization', 'market_reference', 'review_history'])


FIXED_KIND = {'confluence': 'organization', 'reviews': 'review_history'}


def handle_knowledge_import(args):
    from .knowledge import ingest_markdown, ingest_confluence, ingest_reviews, write_source
    chosen = [x for x in (args.markdown, args.confluence, args.reviews) if x]
    if len(chosen) != 1:
        fail('KNOWLEDGE_INPUT', 'Choose exactly one of --markdown, --confluence or --reviews')
    mode = 'markdown' if args.markdown else 'confluence' if args.confluence else 'reviews'
    if mode != 'confluence' and (args.space or args.label):
        fail('KNOWLEDGE_INPUT', '--space and --label are only used with --confluence')
    if mode in FIXED_KIND and args.kind not in (None, FIXED_KIND[mode]):
        fail('KNOWLEDGE_INPUT', '--' + mode + ' always imports kind ' + FIXED_KIND[mode])
    if mode == 'reviews' and args.issuer:
        fail('KNOWLEDGE_INPUT', '--issuer is not used with --reviews')
    if mode != 'reviews' and not args.issuer:
        fail('KNOWLEDGE_INPUT', '--issuer is required with --' + mode)
    if mode == 'markdown':
        source = ingest_markdown(args.markdown, source_id=args.source_id, issuer=args.issuer,
                                 kind=args.kind or 'organization', classification=args.classification)
    elif mode == 'confluence':
        if not args.space:
            fail('KNOWLEDGE_INPUT', '--space is required with --confluence')
        source = ingest_confluence(args.confluence, args.space, source_id=args.source_id, issuer=args.issuer,
                                   classification=args.classification, label=args.label)
    else:
        source = ingest_reviews(args.reviews, source_id=args.source_id, classification=args.classification)
    return write_source(source, args.output), 0


def add_semantic_options(command, *, build=False):
    """Consent and embedder options shared by knowledge-embed, knowledge-search --semantic and llm-assist-prepare."""
    if not build:
        command.add_argument('--embedding-index', help='EMBEDDINGS.json (or its directory); default: the one found in --knowledge')
    command.add_argument('--embedder', help='Embedder name: private, local-http, test-hash (tests only, lexical) or an '
                                            'installed iaf.embedders plugin (loaded only when named)'
                                            + ('' if build else '; default: the built-in embedder recorded in the index'))
    if build:
        command.add_argument('--model', help='Embedding model identifier (required by private and local-http)')
    command.add_argument('--allow-private', action='store_true',
                         help='Consent to send text to the private embedding endpoint (IAF_EMBED_ENDPOINT)')
    command.add_argument('--allow-external', action='store_true',
                         help='Consent to send text to a public embedding provider plugin (synthetic or public text only)')
    command.add_argument('--embed-timeout', type=float, default=30, help='Seconds per embedding request (1-120)')


def semantic_retrieval(args, kindex, knowledge_dirs):
    """(vector index, embedder) for a search by meaning; the query embedder is the one of the index."""
    from .embeddings import BUILTIN, find_index, load as load_vectors, make_embedder
    path = args.embedding_index or find_index(knowledge_dirs)
    vindex = load_vectors(path)
    recorded = vindex.manifest['embedder']
    name = args.embedder or recorded['name']
    if name not in BUILTIN and not args.embedder:
        fail('PLUGIN_NOT_NAMED', 'The index was built by a plugin embedder: name it with --embedder ' + recorded['name'])
    embedder = make_embedder(name, recorded['model'], timeout=args.embed_timeout)
    return vindex, embedder


def add_knowledge_search(commands, name):
    knowledge_search = commands.add_parser(name, help='Search ingested knowledge (packaged + local directories); lexical (BM25) '
                                                      'and offline by default, hybrid with --semantic')
    knowledge_search.add_argument('--query', required=True)
    knowledge_search.add_argument('--knowledge', action='append', default=[])
    knowledge_search.add_argument('--style')
    knowledge_search.add_argument('--limit', type=int, default=8)
    knowledge_search.add_argument('--semantic', action='store_true',
                                  help='Hybrid ranking: reciprocal rank fusion (k=60) of BM25 and an embedding index (ADR-037)')
    knowledge_search.add_argument('--classification', choices=['synthetic', 'public', 'internal', 'restricted'], default='internal',
                                  help='Classification of the query text (default internal: a query can contain internal text)')
    knowledge_search.add_argument('--require-fresh', action='store_true', help='Refuse a stale embedding index instead of reporting it')
    add_semantic_options(knowledge_search)


SEMANTIC_ONLY = ('embedding_index', 'embedder', 'allow_private', 'allow_external', 'require_fresh')


def handle_knowledge_search(args):
    from .knowledge import load_index
    index = load_index(args.knowledge)
    styles = [args.style] if args.style else None
    if not args.semantic:
        for key in SEMANTIC_ONLY:
            if getattr(args, key):
                fail('KNOWLEDGE_INPUT', '--' + key.replace('_', '-') + ' is only used with --semantic')
        return {'query': args.query, 'results': index.search(args.query, args.limit, styles=styles),
                'manifest': index.manifest(), 'authority': 'DECLARED_NOT_AUTHENTICATED'}, 0
    from .embeddings import hybrid_search
    vindex, embedder = semantic_retrieval(args, index, args.knowledge)
    hits, retrieval = hybrid_search(index, vindex, embedder, args.query, args.limit, styles=styles,
                                    classification=args.classification, allow_private=args.allow_private,
                                    allow_external=args.allow_external, require_fresh=args.require_fresh)
    return {'query': args.query, 'retrieval': retrieval, 'results': hits, 'manifest': index.manifest(),
            'authority': 'DECLARED_NOT_AUTHENTICATED'}, 0


def add_knowledge_embed(commands, name):
    knowledge_embed = commands.add_parser(name, help='Build (or --check) the optional embedding index of the knowledge '
                                                     '(EMBEDDINGS.bin + EMBEDDINGS.json, ADR-037)')
    knowledge_embed.add_argument('--knowledge', action='append', default=[], help='Knowledge directory (packaged base always included)')
    knowledge_embed.add_argument('--output', help='Directory of the index; default: the first --knowledge directory')
    knowledge_embed.add_argument('--check', action='store_true',
                                 help='Report whether the existing index is fresh (no embedding call)')
    add_semantic_options(knowledge_embed, build=True)


def handle_knowledge_embed(args):
    from .embeddings import build, load as load_vectors, make_embedder
    from .knowledge import load_index
    target = args.output or (args.knowledge[0] if args.knowledge else None)
    if not target:
        fail('KNOWLEDGE_INPUT', '--output is required when no --knowledge directory is given')
    index = load_index(args.knowledge)
    if args.check:
        state = load_vectors(target).status(index)
        state.pop('_usable')
        return {'index': target, **state}, 0 if state['status'] == 'FRESH' else 1
    if not args.embedder:
        fail('KNOWLEDGE_INPUT', '--embedder is required')
    embedder = make_embedder(args.embedder, args.model, timeout=args.embed_timeout)
    return build(index, embedder, target, allow_private=args.allow_private, allow_external=args.allow_external), 0


def add_knowledge_controls(commands, name):
    knowledge_controls = commands.add_parser(name, help='List reference controls for an integration style')
    knowledge_controls.add_argument('--style', required=True)
    knowledge_controls.add_argument('--knowledge', action='append', default=[])


def handle_knowledge_controls(args):
    from .knowledge import load_index
    index = load_index(args.knowledge)
    rows = index.controls_for_style(args.style)
    if not rows:
        fail('STYLE_UNKNOWN', 'No reference control for style ' + args.style)
    return {'style': args.style, 'controls': rows, 'manifest': index.manifest()}, 0


COMMANDS = {
    'knowledge-import': (add_knowledge_import, handle_knowledge_import),
    'knowledge-search': (add_knowledge_search, handle_knowledge_search),
    'knowledge-embed': (add_knowledge_embed, handle_knowledge_embed),
    'knowledge-controls': (add_knowledge_controls, handle_knowledge_controls),
}
