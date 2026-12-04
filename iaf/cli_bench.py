"""CLI commands of the benchmark domain: pinned synthetic campaigns. Exit code 3 when the
deterministic software check does not MATCH; none of them claims independent expert validation."""


def _code(summary):
    return 0 if summary['software_check'] == 'MATCH' else 3


def add_benchmark_architectures(commands, name):
    arch_benchmark = commands.add_parser(name, help='Run the pinned fictional architecture review campaign; no independent expert validation')
    arch_benchmark.add_argument('--manifest', required=True, help='architecture-benchmark/0.1 with six synthetic dossier references')
    arch_benchmark.add_argument('--output', required=True, help='New directory for deterministic checks and unsigned expert form')


def handle_benchmark_architectures(args):
    from .architecture_benchmark import run as run_arch_benchmark
    report = run_arch_benchmark(args.manifest, args.output)
    return report, _code(report)


def add_benchmark_semantic(commands, name):
    semantic_benchmark = commands.add_parser(name, help='Run maintainer-authored rating inversions on six fictional cases; no independent accuracy claim')
    semantic_benchmark.add_argument('--corpus', required=True, help='architecture-semantic-mutation-corpus/0.1')
    semantic_benchmark.add_argument('--benchmark', required=True, help='Pinned v1.15 architecture-benchmark manifest')
    semantic_benchmark.add_argument('--output', required=True, help='New output directory')


def handle_benchmark_semantic(args):
    from .semantic_benchmark import run as run_semantic_benchmark
    summary = run_semantic_benchmark(args.corpus, args.benchmark, args.output)
    return summary, _code(summary)


def add_benchmark_technical(commands, name):
    tech_benchmark = commands.add_parser(name, help='Replay human-authored non-policy technical contradictions on six synthetic domains')
    tech_benchmark.add_argument('--corpus', required=True)
    tech_benchmark.add_argument('--benchmark', required=True)
    tech_benchmark.add_argument('--output', required=True)
    tech_benchmark.add_argument('--reviews', help='Optional self-declared blind expert judgments, never bundled in CI')


def handle_benchmark_technical(args):
    from .technical_benchmark import run as run_tech_benchmark
    summary = run_tech_benchmark(args.corpus, args.benchmark, args.output, args.reviews)
    return summary, _code(summary)


def add_evaluate_rule_corpus(commands, name):
    rule_corpus = commands.add_parser(name, help="Test contextual rule applicability on synthetic cases; prepare expert review forms")
    rule_corpus.add_argument("--rulebook", required=True, help="Sourced contextual-rulebook/0.1 JSON")
    rule_corpus.add_argument("--cases", required=True, help="Hand-annotated synthetic contextual-rule-corpus/0.1 JSON")
    rule_corpus.add_argument("--labels", help="Optional declared expert reviews; identities not authenticated")
    rule_corpus.add_argument("--output", required=True, help="New output directory")


def handle_evaluate_rule_corpus(args):
    from .context_rule_corpus import run as run_rule_corpus
    report = run_rule_corpus(args.rulebook, args.cases, args.output, args.labels)
    return report, _code(report)


COMMANDS = {
    'benchmark-architectures': (add_benchmark_architectures, handle_benchmark_architectures),
    'benchmark-semantic': (add_benchmark_semantic, handle_benchmark_semantic),
    'benchmark-technical': (add_benchmark_technical, handle_benchmark_technical),
    'evaluate-rule-corpus': (add_evaluate_rule_corpus, handle_evaluate_rule_corpus),
}
