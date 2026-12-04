"""Recall@k of BM25 vs the hybrid ranking on the synthetic paraphrase cases (ADR-037).

Default embedder: the built-in test embedder (lexical character trigrams, NOT semantic), so the
committed RESULTS.json is reproducible offline. With a real model, run for example:

    IAF_EMBED_LOCAL_URL=http://127.0.0.1:11434/v1/embeddings \\
      PYTHONPATH=. python tools/eval_semantic_retrieval.py --embedder local-http --model nomic-embed-text --print

Only the test-embedder run is written to evaluation/semantic-retrieval/RESULTS.json.
"""
import argparse
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from iaf.embeddings import build, load, make_embedder, recall_at_k  # noqa: E402
from iaf.knowledge import load_index  # noqa: E402
from iaf.store import atomic_json  # noqa: E402

CASES = ROOT / 'evaluation/semantic-retrieval/paraphrases.json'
RESULTS = ROOT / 'evaluation/semantic-retrieval/RESULTS.json'


def run(embedder_name='test-hash', model=None, allow_private=False):
    cases = json.loads(CASES.read_text(encoding='utf-8'))['cases']
    kindex = load_index()
    embedder = make_embedder(embedder_name, model)
    with tempfile.TemporaryDirectory() as folder:
        build(kindex, embedder, folder, allow_private=allow_private)
        result = recall_at_k(kindex, load(folder), embedder, cases, allow_private=allow_private)
    result['note'] = ('Test embedder: lexical character trigrams, not semantic. Gains over BM25 come from spelling '
                      'variants; real semantic gains depend on the model.') if not embedder.semantic else (
                      'Measured on synthetic paraphrases written by people who know the entries; not a benchmark.')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--embedder', default='test-hash')
    parser.add_argument('--model')
    parser.add_argument('--allow-private', action='store_true')
    parser.add_argument('--print', action='store_true', help='Print instead of writing RESULTS.json')
    args = parser.parse_args()
    result = run(args.embedder, args.model, args.allow_private)
    if args.print or args.embedder != 'test-hash':
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        atomic_json(RESULTS, result)
        print(json.dumps(result['recall']))
