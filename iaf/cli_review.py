"""CLI commands of the architecture review domain: document/evidence indexing, evidence review,
decision evaluation and its skeleton, repinning and blind expert metrics."""
from pathlib import Path

from .model import fail, read_json
from .store import atomic_json


def add_source_url(parser):
    """v1.31: ``--source-url`` (an https URL or a Confluence page id/URL) instead of ``--source``, with ``--allow-download``."""
    parser.add_argument('--source-url', help='Download the source from this https URL instead of --source (needs --allow-download)')
    parser.add_argument('--confluence-page', help='Download the source from this Confluence page id or URL (site and token: '
                                                  'IAF_CONFLUENCE_URL, IAF_CONFLUENCE_TOKEN; needs --allow-download)')
    parser.add_argument('--allow-download', action='store_true',
                        help='Consent to this one download (host and classification are recorded with the time and SHA-256)')


def download_source(args, classification, root):
    """Resolve ``--source`` or a consented download. Returns (path, record or None, cleanup callable)."""
    import base64
    import shutil
    import tempfile
    from pathlib import Path as _Path
    from .source_links import fetch, plan
    given = [x for x in (getattr(args, 'source', None), getattr(args, 'source_url', None), getattr(args, 'confluence_page', None)) if x]
    if len(given) != 1:
        fail('SOURCE_INPUT', 'Give exactly one of --source, --source-url and --confluence-page')
    if getattr(args, 'source', None):
        if getattr(args, 'allow_download', False):
            fail('SOURCE_INPUT', '--allow-download only applies with --source-url or --confluence-page')
        return args.source, None, lambda: None
    request = {'url': args.source_url} if args.source_url else {'confluence_page': args.confluence_page}
    request['classification'] = classification
    planned = plan(request)
    if not args.allow_download:
        fail('LINK_CONSENT', 'Downloading from ' + planned['host'] + ' (' + classification + ') needs --allow-download')
    request['consent'] = {'host': planned['host'], 'classification': classification, 'confirmed': True}
    _Path(root).mkdir(parents=True, exist_ok=True)
    answer = fetch(request, root=root, channel='CLI')
    folder = tempfile.mkdtemp(prefix='iaf-download-')
    path = _Path(folder) / answer['source']['name']
    path.write_bytes(base64.b64decode(answer['source']['content_base64']))
    return str(path), answer['download'], lambda: shutil.rmtree(folder, ignore_errors=True)


def add_evidence_index(commands, name):
    pptx_index = commands.add_parser(name, help="Extract slide text into a local provenance index; no inference")
    pptx_index.add_argument("--source", required=True, help="Local PPTX to index")
    pptx_index.add_argument("--classification", choices=['synthetic', 'internal', 'restricted'], required=True)
    pptx_index.add_argument("--output", required=True, help="Fresh local JSON path; content may be confidential")


def handle_evidence_index(args):
    from .architecture_assessment import index_source
    return index_source(args.source, args.output, args.classification), 0


def add_evidence_review(commands, name):
    review = commands.add_parser(name, help="Offline General Design evidence and architecture control review")
    review.add_argument("--file", required=True, help="architecture-assessment/0.1 JSON; curated facts and control questions")
    review.add_argument("--source", help="Local source document (PPTX, PDF, DOCX, XLSX, ODT, ODP, ODS, Markdown, text, "
                                         "HTML); never sent to GitHub")
    review.add_argument("--output", required=True, help="Fresh local report directory")
    add_source_url(review)


def handle_evidence_review(args):
    from pathlib import Path as _Path
    from .architecture_assessment import run as run_evidence_review
    from .model import read_json as _read
    classification = None
    if not getattr(args, 'source', None):
        assessment = _read(args.file)
        classification = assessment.get('classification') if isinstance(assessment, dict) else None
    source, record, cleanup = download_source(args, classification or 'internal', _Path(args.output).resolve().parent)
    try:
        answer = run_evidence_review(args.file, source, args.output)
        if record is not None:
            atomic_json(_Path(args.output) / 'SOURCE-DOWNLOAD.json', record)
            answer['source_download'] = record['download_id']
        return answer, 0
    finally:
        cleanup()


def add_evaluate_decision(commands, name):
    evaluation = commands.add_parser(name, help="Evaluate architecture alternatives against source-evidenced control questions")
    evaluation.add_argument("--source", required=True, help="Original local PowerPoint")
    evaluation.add_argument("--assessment", required=True, help="architecture-assessment/0.1 input JSON")
    evaluation.add_argument("--file", required=True, help="architecture-decision-evaluation/0.1 input JSON")
    evaluation.add_argument("--output", required=True, help="New local report directory")
    evaluation.add_argument("--rulebook", help="Optional sourced contextual-rulebook/0.1 JSON; paired with --context")
    evaluation.add_argument("--context", help="Optional context pinned to the exact decision; paired with --rulebook")
    evaluation.add_argument("--dependencies", help="Authored criterion-dependencies/0.1 graph bound to the exact decision")
    evaluation.add_argument("--stress", help="Optional authored architecture-stress-cases/0.1 scenarios bound to the exact decision")
    evaluation.add_argument("--design-details", help="Optional architecture-design-details/0.1, pinned authored HLD/DD details")
    evaluation.add_argument("--org-pack", help="Versioned organization-policy-pack/0.1, paired with --org-context")
    evaluation.add_argument("--org-context", help="Organization-scoped facts pinned to the decision")
    evaluation.add_argument("--org-source-root", help="Directory for verifying local organization source snapshots")
    evaluation.add_argument("--semantic-bridge", help="Optional human-authored policy-to-criterion correspondence; no automatic approval")
    evaluation.add_argument("--technical-warrants", help="Typed project-requirement/design-fact checks, independent of organization policy")
    evaluation.add_argument("--style", help="Integration style id (erp-sync-api, event-fanout, b2b-file-edi, esb-ipaas-migration, reference-data-transco, agentic-tooling) enabling reference-control coverage")
    evaluation.add_argument("--knowledge", action='append', default=[], help="Additional knowledge directory (knowledge-source/0.1 files); packaged sources are always loaded with --style")
    evaluation.add_argument("--calm", action='store_true', help="Also write CALM-REVIEW.json (CALM 1.2 logical projection of the reviewed brief, controls and policies)")


def handle_evaluate_decision(args):
    from .decision_evaluation import run as run_decision_review
    return run_decision_review(args.file, args.source, args.assessment, args.output, args.rulebook, args.context,
                               args.stress, args.dependencies, args.design_details,
                               args.org_pack, args.org_context, args.org_source_root, args.semantic_bridge,
                               args.technical_warrants, knowledge_dirs=args.knowledge, style=args.style,
                               calm_export=args.calm), 0


def add_decision_skeleton(commands, name):
    skeleton = commands.add_parser(name, help='Draft an architecture-decision-evaluation/0.1 from a brief, a style and an assessment (real control links only)')
    skeleton.add_argument('--style', required=True)
    skeleton.add_argument('--brief', required=True)
    skeleton.add_argument('--assessment', required=True)
    skeleton.add_argument('--id', required=True)
    skeleton.add_argument('--title', required=True)
    skeleton.add_argument('--knowledge', action='append', default=[])
    skeleton.add_argument('--output', required=True, help='New decision JSON file')


def handle_decision_skeleton(args):
    from .review_outputs import decision_skeleton
    from .styles import load_style
    from .knowledge import load_index
    from .facets import load as load_facets
    from .design_contracts import check_brief
    from .architecture_assessment import validate_assessment
    assessment = validate_assessment(read_json(args.assessment))
    brief = check_brief(read_json(args.brief))
    answer = decision_skeleton(load_style(args.style), brief, assessment, load_index(args.knowledge), load_facets(),
                               decision_id=args.id, title=args.title, classification=assessment['classification'])
    target = Path(args.output)
    if target.exists():
        fail('OUTPUT_EXISTS', 'Decision file already exists')
    atomic_json(target, answer['decision'])
    return {'output': str(target), 'criteria': len(answer['decision']['options']['criteria']),
            'alternatives': len(answer['decision']['options']['alternatives']), 'dropped_criteria': answer['dropped_criteria'],
            'note': answer['note']}, 0


def add_repin(commands, name):
    repin_cmd = commands.add_parser(name, help='Recompute chained SHA-256 pins of a review folder (dry-run unless --write)')
    repin_cmd.add_argument('--dir', required=True, help='Folder holding assessment.json, decision.json and optional dependent inputs')
    repin_cmd.add_argument('--source', help='Original PowerPoint (required when assessment or technical warrants are repinned)')
    repin_cmd.add_argument('--write', action='store_true', help='Write the recomputed pins in place')


def handle_repin(args):
    from .repin import repin
    return repin(args.dir, args.source, write=args.write), 0


def add_document_index(commands, name):
    doc_index = commands.add_parser(name, help='Index the text units of a document: PPTX, DOCX, PDF, XLSX, ODT, ODP, ODS, '
                                               'Markdown, text or HTML (no OCR, no inference)')
    doc_index.add_argument('--source')
    doc_index.add_argument('--output', required=True, help='New document-index/0.1 JSON file')
    doc_index.add_argument('--classification', default='internal', choices=['synthetic', 'internal', 'restricted'])
    add_source_url(doc_index)


def handle_document_index(args):
    from .llm_assist import index_document
    target = Path(args.output)
    if target.exists():
        fail('OUTPUT_EXISTS', 'Document index already exists')
    source, record, cleanup = download_source(args, args.classification, target.resolve().parent)
    try:
        index = index_document(source)
    finally:
        cleanup()
    index['classification'] = args.classification
    if record is not None:   # additive: absent for a local file
        index['source_download'] = record
    atomic_json(target, index)
    return {'output': str(target), 'units': len(index['units']), 'type': index['type'], 'visual_content': 'NOT_EXTRACTED'}, 0


def add_expert_metrics(commands, name):
    expert = commands.add_parser(name, help='Count the apport/rappel/précision metrics (added value, recall, precision) from blind external review records pinned to an IAF result')
    expert.add_argument('--result', required=True, help='result.json of an evaluate-decision run')
    expert.add_argument('--record', action='append', default=[], help='expert-review-record/0.1 JSON (repeatable)')
    expert.add_argument('--template-for', help='Write an empty record template for this reviewer id instead of computing')
    # Only meaningful with --template-for; None lets the handler refuse it otherwise (default case id: 'case').
    expert.add_argument('--case-id', default=None)
    expert.add_argument('--output', required=True)


def handle_expert_metrics(args):
    from .expert_metrics import compute, render as render_metrics, template
    result = read_json(args.result)
    target = Path(args.output)
    if args.template_for:
        if args.record:
            fail('EXPERT_RECORD', '--record cannot be combined with --template-for')
        if target.exists():
            fail('OUTPUT_EXISTS', 'Template already exists')
        value = template(result, args.case_id or 'case', args.template_for)
        atomic_json(target, value)
        return {'output': str(target), 'iaf_items_to_judge': len(value['iaf_item_judgements'])}, 0
    if args.case_id is not None:
        fail('EXPERT_RECORD', '--case-id is only used with --template-for')
    if not args.record:
        fail('EXPERT_RECORD', 'At least one --record is required')
    metrics = compute([read_json(r) for r in args.record], result)
    if target.exists():
        fail('OUTPUT_EXISTS', 'Metrics output directory already exists')
    target.mkdir(parents=True)
    atomic_json(target / 'EXPERT-METRICS.json', metrics)
    (target / 'EXPERT-METRICS.md').write_text(render_metrics(metrics), encoding='utf-8', newline='\n')
    return {'output': str(target), **metrics['summary']}, 0


def add_preanalysis(commands, name):
    draft = commands.add_parser(name, help='Draft a pre-analysis (Markdown and HTML) from the interface tables of PowerPoint decks, once confirmed')
    draft.add_argument('--source', action='append', required=True, help='PowerPoint deck; repeat for several subjects')
    draft.add_argument('--output', required=True, help='Folder of the confirmations and of the document, outside any Git repository '
                                                       'unless the decks are synthetic')
    draft.add_argument('--classification', choices=['synthetic', 'internal', 'restricted'], required=True)
    draft.add_argument('--accept', action='append', default=[], metavar='DECK.pptx=SYSTEM',
                       help='Confirm the reading of this deck and name its reference system (repeat for several spellings; '
                            'nothing after "=": none)')
    draft.add_argument('--need', action='append', default=[], metavar='DECK.pptx=NUMBER',
                       help='Quote this numbered text of the confirmation file as the functional need (repeatable, with --accept)')
    draft.add_argument('--reuse', help='Confirmation file of another deck, reused when all table headers are the same; still to be accepted')
    draft.add_argument('--settings', help='preanalysis-settings/0.1 JSON: severity of each type of remark')
    draft.add_argument('--rules', help='interface-rules/0.1 JSON of the organization, kept outside any Git repository')


def handle_preanalysis(args):
    from .preanalysis import run
    return run(args.source, args.output, args.classification, args.accept, args.need, args.reuse, args.settings, args.rules)


COMMANDS = {
    'evidence-index': (add_evidence_index, handle_evidence_index),
    'preanalysis': (add_preanalysis, handle_preanalysis),
    'evidence-review': (add_evidence_review, handle_evidence_review),
    'evaluate-decision': (add_evaluate_decision, handle_evaluate_decision),
    'decision-skeleton': (add_decision_skeleton, handle_decision_skeleton),
    'repin': (add_repin, handle_repin),
    'document-index': (add_document_index, handle_document_index),
    'expert-metrics': (add_expert_metrics, handle_expert_metrics),
}
