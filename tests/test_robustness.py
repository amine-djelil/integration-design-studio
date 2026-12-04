"""T-F06: concurrent writers and seeded randomised properties.

Every random test uses a fixed seed, so a failure is reproducible; set IAF_FUZZ_SEED to
explore other seeds locally (CI keeps the default).
"""
import copy
import json
import os
import random
import tempfile
import threading
import unittest
from pathlib import Path

from iaf import audit_log
from iaf.architecture_assessment import analyze
from iaf.model import FrameworkError, canonical, digest
from iaf.organization_governance import evaluate as org_evaluate
from iaf.pilot import Pilot, demo_input
from iaf.prompt_safety import FENCE_PREFIX, fence, scan, unfence
from iaf.store import Store

ROOT = Path(__file__).resolve().parents[1]
SEED = int(os.environ.get('IAF_FUZZ_SEED', '20261110'))
ORG = ROOT / 'examples/organization'
PPTX = ROOT / 'examples/evidence/synthetic-orders.pptx'
ALPHABET = 'abcXYZ019 _-./:{}[]"\\\n\téàçœ€😀<>|' + FENCE_PREFIX


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def random_text(rnd, size=40):
    return ''.join(rnd.choice(ALPHABET) for _ in range(rnd.randint(0, size)))


def random_json(rnd, depth=0):
    kind = rnd.randint(0, 5 if depth < 3 else 3)
    if kind == 0:
        return random_text(rnd)
    if kind == 1:
        return rnd.randint(-10**6, 10**6)
    if kind == 2:
        return rnd.choice([True, False, None])
    if kind == 3:
        return random_text(rnd, 8)
    if kind == 4:
        return [random_json(rnd, depth + 1) for _ in range(rnd.randint(0, 4))]
    return {random_text(rnd, 6) or 'k': random_json(rnd, depth + 1) for _ in range(rnd.randint(0, 4))}


def run_threads(target, count):
    results, errors = [], []
    barrier = threading.Barrier(count)

    def wrapper(n):
        barrier.wait()
        try:
            results.append(target(n))
        except FrameworkError as exc:
            errors.append(exc.code)
        except Exception as exc:  # anything else is a defect the test must surface
            errors.append('UNEXPECTED:' + type(exc).__name__ + ':' + str(exc)[:120])
    threads = [threading.Thread(target=wrapper, args=(n,)) for n in range(count)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=120)
    return results, errors


class ConcurrentPilotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app = Pilot(self.tmp.name, demonstration=True)

    def test_concurrent_updates_of_one_revision_admit_a_single_winner(self):
        record = self.app.create(demo_input())

        def update(n):
            data = demo_input()
            data['values']['business_object'] = 'Synthetic order variant ' + str(n)
            return self.app.update(record['id'], data, record['revision'])
        results, errors = run_threads(update, 6)
        self.assertEqual(len(results), 1, errors)
        self.assertTrue(set(errors) <= {'PROJECT_BUSY', 'PROJECT_STALE'}, errors)
        final = self.app.get(record['id'])
        self.assertEqual(final['revision'], record['revision'] + 1)
        self.assertEqual([h['revision'] for h in final['history']], list(range(1, final['revision'] + 1)))
        self.assertEqual(audit_log.verify(self.tmp.name)['status'], 'INTACT')

    def test_concurrent_creates_are_all_listed_and_logged(self):
        results, errors = run_threads(lambda n: self.app.create(demo_input()), 5)
        self.assertEqual(errors, [])
        listed = {p['id'] for p in self.app.list()}
        self.assertEqual(listed, {r['id'] for r in results})
        report = audit_log.verify(self.tmp.name)
        self.assertEqual((report['status'], report['entries']), ('INTACT', 5))

    def test_archive_racing_update_leaves_one_consistent_state(self):
        record = self.app.create(demo_input())

        def act(n):
            if n == 0:
                return self.app.archive(record['id'], record['revision'])
            data = demo_input()
            data['values']['business_object'] = 'Synthetic variant ' + str(n)
            return self.app.update(record['id'], data, record['revision'])
        results, errors = run_threads(act, 3)
        self.assertGreaterEqual(len(results), 1)
        self.assertTrue(set(errors) <= {'PROJECT_BUSY', 'PROJECT_STALE', 'NOT_FOUND'}, errors)
        active = {p['id'] for p in self.app.list()}
        archived = {p['id'] for p in self.app.archived()['archived']}
        self.assertEqual(len(active ^ archived), 1)  # exactly one place, never both, never lost
        self.assertIn(record['id'], active | archived)


class ConcurrentStoreTests(unittest.TestCase):
    def test_second_writer_is_refused_not_interleaved(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store.initialize(Path(tmp) / 'ws')
            other = Store(Path(tmp) / 'ws')
            with store.transaction():
                with self.assertRaises(FrameworkError) as caught:
                    with other.transaction():
                        pass
            self.assertEqual(caught.exception.code, 'WORKSPACE_BUSY')
            with other.transaction():
                pass  # released afterwards


class RandomisedPropertyTests(unittest.TestCase):
    def setUp(self):
        self.rnd = random.Random(SEED)

    def test_canonical_digest_ignores_key_order(self):
        for _ in range(200):
            value = random_json(self.rnd)
            if not isinstance(value, dict):
                value = {'v': value}
            shuffled = dict(self.rnd.sample(list(value.items()), len(value)))
            self.assertEqual(canonical(value), canonical(shuffled))
            self.assertEqual(digest(value), digest(json.loads(json.dumps(value))))

    def test_fence_round_trips_and_cannot_be_closed_by_data(self):
        for _ in range(200):
            request = {'data': random_json(self.rnd), 'text': random_text(self.rnd, 120)}
            text = fence(request, 'Data:')
            closing = FENCE_PREFIX + digest(request)[:12] + '>>>'
            self.assertEqual(text.count(closing), 1)
            self.assertTrue(text.endswith(closing))
            if FENCE_PREFIX not in json.dumps(request, ensure_ascii=False):
                self.assertEqual(unfence(text), request)

    def test_scan_never_raises_and_is_deterministic(self):
        for _ in range(200):
            value = random_json(self.rnd)
            self.assertEqual(scan(value), scan(copy.deepcopy(value)))

    def test_any_byte_flip_in_audit_log_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            for i in range(6):
                audit_log.append(tmp, 'project.update', 'p-x', revision=i)
            path = Path(tmp) / audit_log.FILENAME
            original = path.read_bytes()
            for _ in range(150):
                data = bytearray(original)
                pos = self.rnd.randrange(len(data) - 1)  # keep the final newline
                new = self.rnd.randrange(256)
                if new == data[pos]:
                    continue
                data[pos] = new
                path.write_bytes(bytes(data))
                report = audit_log.verify(tmp)
                self.assertEqual(report['status'], 'BROKEN', (pos, new))
            path.write_bytes(original)
            self.assertEqual(audit_log.verify(tmp)['status'], 'INTACT')

    def test_governance_result_does_not_depend_on_input_order(self):
        pack, context = load(ORG / 'synthetic-organization-pack.json'), load(ORG / 'synthetic-organization-context.json')
        decision = load(ROOT / 'examples/decision/synthetic-order-decision.json')
        assessment = analyze(load(ROOT / 'examples/evidence/synthetic-assessment.json'), PPTX)
        base = org_evaluate(pack, context, decision, assessment, ORG)
        key = lambda r: sorted(canonical(row) for row in r['matrix'])
        for _ in range(8):
            shuffled = copy.deepcopy(pack)
            for name in ('policies', 'sources', 'exceptions'):
                self.rnd.shuffle(shuffled[name])
            result = org_evaluate(shuffled, context, decision, assessment, ORG)
            self.assertEqual(result['summary'], base['summary'])
            self.assertEqual(key(result), key(base))

    def test_assessment_status_does_not_depend_on_claim_order(self):
        case = load(ROOT / 'examples/evidence/synthetic-assessment.json')
        base = analyze(case, PPTX)
        for _ in range(8):
            shuffled = copy.deepcopy(case)
            self.rnd.shuffle(shuffled['claims'])
            result = analyze(shuffled, PPTX)
            self.assertEqual(result['status'], base['status'])
            self.assertEqual([c['status'] for c in result['controls']], [c['status'] for c in base['controls']])
            self.assertEqual(sorted(d['id'] for d in result['divergences']), sorted(d['id'] for d in base['divergences']))


if __name__ == '__main__':
    unittest.main()
