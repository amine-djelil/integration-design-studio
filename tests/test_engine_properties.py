"""T-F06 (property part): seeded random properties of the rule evaluators.

Covers ``engine.predicate``, ``engine.applicability`` and the contextual-rule tests
(``context_rules._test`` / ``context_rules.applicability``). No third-party dependency: a fixed
seed (override with IAF_FUZZ_SEED) drives ``random.Random``, and every case is compared with a
small reference oracle written here from the documented semantics, independently of the code.

Properties: never raises outside FrameworkError (and then only with the documented code),
deterministic, does not mutate its inputs, agrees with the oracle, and is monotonic where the
semantics say so (adding a conjunct never raises the state, binding an unknown never flips a
decided state, a larger ``in`` list never turns True into False, ...).
"""
import copy
import math
import os
import random
import unittest

from iaf import context_rules, engine
from iaf.model import FrameworkError

SEED = int(os.environ.get('IAF_FUZZ_SEED', '20261110'))
CASES = 600
KEYS = ['a', 'b', 'c', 'list', 'n']
OPS = ['present', 'nonempty', 'equals', 'in', 'min_count']
MISSING = engine.MISSING


# ----------------------------------------------------------------------- random data

def random_scalar(rnd):
    return rnd.choice([None, True, False, 0, 1, -1, 2, 1.0, 0.5, -0.0, '', ' ', 'x', 'X', 'UNSPECIFIED', 'é', 3])


def random_value(rnd, depth=0):
    kind = rnd.randint(0, 3 if depth < 3 else 1)
    if kind <= 1:
        return random_scalar(rnd)
    if kind == 2:
        return [random_value(rnd, depth + 1) for _ in range(rnd.randint(0, 3))]
    return {rnd.choice(KEYS): random_value(rnd, depth + 1) for _ in range(rnd.randint(0, 3))}


KIN = {True: 1, 1: True, False: 0, 0: False, 1.0: 1, 2: 2.0, 0.0: 0, '1': 1}


def kin(value):
    """A value Python's == may confuse with ``value`` although JSON keeps them distinct."""
    if isinstance(value, list):
        return [kin(x) for x in value]
    if isinstance(value, dict):
        return {k: kin(v) for k, v in value.items()}
    if isinstance(value, float) and value == 0:
        return -value
    for k, v in KIN.items():
        if type(k) is type(value) and k == value:
            return v
    return value


def random_path(rnd):
    return '.'.join(rnd.choice(KEYS) for _ in range(rnd.randint(1, 3)))


def random_data(rnd):
    data = random_value(rnd)
    data = data if isinstance(data, dict) else {'a': data}
    # The engine reads ArchitectureContext, whose platform and organization are required strings.
    data['context'] = {'content': {'platform': rnd.choice(['P', 'UNSPECIFIED', 'UNBOUND', 'Q']),
                                   'organization': rnd.choice(['O', 'UNSPECIFIED', 'UNBOUND']),
                                   'tags': [random_scalar(rnd) for _ in range(rnd.randint(0, 3))]}}
    return data


# ----------------------------------------------------------------------- reference oracle

def o_lookup(data, path):
    parts = path.split('.')
    if not isinstance(data, dict) or parts[0] not in data:
        return MISSING
    return data[parts[0]] if len(parts) == 1 else o_lookup(data[parts[0]], '.'.join(parts[1:]))


def o_same(a, b):
    """JSON identity as the canonical encoding defines it: kinds never mix (true is not 1,
    1 is not 1.0) and floats are equal only when their shortest representation is equal."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(o_same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(o_same(x, y) for x, y in zip(a, b))
    if isinstance(a, float):
        return repr(a) == repr(b)
    return a == b


class Invalid(Exception):
    pass


def o_predicate(spec, data):
    """True / False / None (not evaluable) / Invalid (rule must be refused)."""
    value = o_lookup(data, spec['path'])
    op, has, expected = spec['op'], 'value' in spec, spec.get('value')
    if op == 'present':
        return value is not MISSING and value is not None
    if op == 'nonempty':
        if value is MISSING or value is None:
            return False
        if isinstance(value, str):
            return value.strip() != ''
        if isinstance(value, (list, dict)):
            return len(value) > 0
        return None
    if value is MISSING:
        return None
    if op == 'equals':
        return o_same(value, expected if has else None)
    if op == 'in':
        if not isinstance(expected, list):
            raise Invalid
        return any(o_same(value, x) for x in expected)
    if not (isinstance(expected, int) and not isinstance(expected, bool) and expected >= 0):
        raise Invalid
    return len(value) >= expected if isinstance(value, (list, dict)) else None


SELECTORS = {'organization': 'context.content.organization', 'technology': 'context.content.platform'}
NO, UNKNOWN, YES = 0, 1, 2
ENGINE_STATE = {'NO': NO, 'UNKNOWN': UNKNOWN, 'YES': YES}


def o_applicability(rule, data):
    selector = SELECTORS.get(rule['scope'])
    if selector:
        if all(c['path'] != selector for c in rule['applies']):
            return UNKNOWN
        if o_lookup(data, selector) in ('UNSPECIFIED', 'UNBOUND'):
            return UNKNOWN
    states = []
    for c in rule['applies']:
        value = o_lookup(data, c['path'])
        if value is MISSING:
            states.append(UNKNOWN)
        elif 'contains' in c:
            states.append(UNKNOWN if not isinstance(value, list)
                          else YES if any(o_same(x, c['contains']) for x in value) else NO)
        else:
            states.append(YES if o_same(value, c['equals']) else NO)
    return min(states, default=YES)


# ----------------------------------------------------------------------- engine rules

def random_spec(rnd, data):
    spec = {'op': rnd.choice(OPS), 'path': random_path(rnd)}
    if rnd.random() < 0.3:  # point at an existing leaf so that comparisons are often true
        spec['path'] = rnd.choice(list(leaf_paths(data)) or ['a'])
    roll = rnd.random()
    if roll < 0.15:
        return spec  # value omitted
    if spec['op'] == 'in' and roll < 0.85:
        spec['value'] = [random_value(rnd, 2) for _ in range(rnd.randint(0, 4))]
        found = o_lookup(data, spec['path'])
        if found is not MISSING and rnd.random() < 0.5:
            spec['value'].append(copy.deepcopy(found))
    elif spec['op'] == 'min_count' and roll < 0.85:
        spec['value'] = rnd.choice([0, 1, 2, 3, -1, True, 1.0, '2'])
    elif spec['op'] == 'equals' and rnd.random() < 0.6:
        found = o_lookup(data, spec['path'])
        spec['value'] = random_value(rnd) if found is MISSING else kin(found) if rnd.random() < 0.4 else copy.deepcopy(found)
    else:
        spec['value'] = random_value(rnd)
    return spec


def leaf_paths(value, prefix=''):
    if isinstance(value, dict):
        for k, v in value.items():
            path = prefix + '.' + k if prefix else k
            yield path
            yield from leaf_paths(v, path)


def random_condition(rnd, data, scope):
    path = random_path(rnd)
    roll = rnd.random()
    if roll < 0.25 and scope in SELECTORS:
        path = SELECTORS[scope]
    elif roll < 0.4:
        path = 'context.content.tags'  # always a list: exercises 'contains'
    elif roll < 0.6:
        path = rnd.choice(list(leaf_paths(data)) or ['a'])
    found = o_lookup(data, path)
    if rnd.random() < 0.3:
        item = rnd.choice(found) if isinstance(found, list) and found and rnd.random() < 0.6 else random_scalar(rnd)
        return {'path': path, 'contains': kin(item) if rnd.random() < 0.5 else copy.deepcopy(item)}
    value = found if found is not MISSING and rnd.random() < 0.6 else random_value(rnd)
    return {'path': path, 'equals': kin(value) if rnd.random() < 0.25 else copy.deepcopy(value)}


def random_rule(rnd, data):
    scope = rnd.choice(['generic', 'technology', 'organization'])
    return {'id': 'r', 'scope': scope, 'applies': [random_condition(rnd, data, scope) for _ in range(rnd.randint(0, 4))],
            'predicate': random_spec(rnd, data)}


def fill_missing(rnd, data, path, value):
    """Return a copy of data where ``path`` (currently MISSING) is bound, or None if the path
    crosses an existing non-object (binding it would rewrite known data, not extend it)."""
    data = copy.deepcopy(data)
    node, parts = data, path.split('.')
    for part in parts[:-1]:
        if part not in node:
            node[part] = {}
        node = node[part]
        if not isinstance(node, dict):
            return None
    if parts[-1] in node:
        return None
    node[parts[-1]] = value
    return data


class EnginePredicateProperties(unittest.TestCase):
    def setUp(self):
        self.rnd = random.Random(SEED)

    def evaluate(self, spec, data):
        rule = {'predicate': spec}
        before = copy.deepcopy((rule, data))
        try:
            result = engine.predicate(rule, data)
        except FrameworkError as exc:
            result = ('ERROR', exc.code)
        self.assertEqual((rule, data), before, 'predicate mutated its input')
        return result

    def test_matches_oracle_never_raises_and_is_deterministic(self):
        seen = set()
        for _ in range(CASES * 2):
            data = random_data(self.rnd)
            spec = random_spec(self.rnd, data)
            try:
                expected = o_predicate(spec, data)
            except Invalid:
                expected = ('ERROR', 'RULE_INVALID')
            got = self.evaluate(spec, data)  # anything but FrameworkError fails the test here
            self.assertEqual(got, expected, (spec, data))
            self.assertEqual(self.evaluate(copy.deepcopy(spec), copy.deepcopy(data)), got)
            seen.add((spec['op'], repr(got)))
        for op in OPS:  # the generator really exercised every outcome class of every op
            self.assertTrue({r for o, r in seen if o == op} >= {'True', 'False', 'None'} - ({'None'} if op == 'present' else set()), op)

    def test_unsupported_operator_is_a_framework_error(self):
        with self.assertRaises(FrameworkError) as caught:
            engine.predicate({'predicate': {'op': 'regex', 'path': 'a', 'value': '.*'}}, {'a': 'x'})
        self.assertEqual(caught.exception.code, 'RULE_INVALID')

    def test_monotonic_properties(self):
        checked = 0
        for _ in range(CASES):
            data = random_data(self.rnd)
            path = self.rnd.choice(list(leaf_paths(data)))
            value = o_lookup(data, path)
            # nonempty implies present
            if self.evaluate({'op': 'nonempty', 'path': path}, data) is True:
                self.assertIs(self.evaluate({'op': 'present', 'path': path}, data), True)
            # in: a larger list never turns True into False; equals x implies in [.., x, ..]
            items = [random_value(self.rnd, 2) for _ in range(self.rnd.randint(0, 3))]
            small = self.evaluate({'op': 'in', 'path': path, 'value': items}, data)
            large = self.evaluate({'op': 'in', 'path': path, 'value': items + [random_value(self.rnd, 2)]}, data)
            if small is True:
                self.assertIs(large, True)
            probe = random_value(self.rnd, 2) if self.rnd.random() < 0.5 else copy.deepcopy(value)
            if self.evaluate({'op': 'equals', 'path': path, 'value': probe}, data) is True:
                self.assertIs(self.evaluate({'op': 'in', 'path': path, 'value': items + [probe]}, data), True)
            # min_count is antitone in its threshold
            results = [self.evaluate({'op': 'min_count', 'path': path, 'value': k}, data) for k in range(5)]
            truth = [r for r in results if r is not None]
            self.assertTrue(len(truth) in (0, 5), results)
            self.assertEqual(truth, sorted(truth, reverse=True), results)
            # locality: binding a missing, unrelated path never changes the answer
            spec = random_spec(self.rnd, data)
            other = random_path(self.rnd)
            if other == spec['path'] or other.startswith(spec['path'] + '.') or spec['path'].startswith(other + '.'):
                continue
            if o_lookup(data, other) is not MISSING:
                continue
            extended = fill_missing(self.rnd, data, other, random_value(self.rnd))
            if extended is None:
                continue
            self.assertEqual(self.evaluate(spec, extended), self.evaluate(spec, data), (spec, other))
            checked += 1
        self.assertGreater(checked, CASES // 10)


class EngineApplicabilityProperties(unittest.TestCase):
    def setUp(self):
        self.rnd = random.Random(SEED + 1)

    def state(self, rule, data):
        before = copy.deepcopy((rule, data))
        result = engine.applicability(rule, data)
        self.assertEqual((rule, data), before, 'applicability mutated its input')
        self.assertIn(result, ENGINE_STATE)
        return ENGINE_STATE[result]

    def test_matches_oracle_and_is_deterministic(self):
        counts = [0, 0, 0]
        for _ in range(CASES * 2):
            data = random_data(self.rnd)
            rule = random_rule(self.rnd, data)
            got = self.state(rule, data)
            self.assertEqual(got, o_applicability(rule, data), (rule, data))
            self.assertEqual(self.state(copy.deepcopy(rule), copy.deepcopy(data)), got)
            reordered = dict(rule, applies=list(reversed(rule['applies'])))
            self.assertEqual(self.state(reordered, data), got, 'condition order must not matter')
            counts[got] += 1
        self.assertTrue(all(c > CASES // 20 for c in counts), counts)

    def test_adding_a_condition_never_raises_the_state(self):
        for _ in range(CASES):
            data = random_data(self.rnd)
            rule = random_rule(self.rnd, data)
            selector = SELECTORS.get(rule['scope'])
            if selector and all(c['path'] != selector for c in rule['applies']):
                # The scoped rule is UNKNOWN until it declares its selector: adding that
                # condition is a documented exception (it may make the rule decidable).
                rule['applies'].append(random_condition(self.rnd, data, rule['scope']))
                if all(c['path'] != selector for c in rule['applies']):
                    continue
            base = self.state(rule, data)
            more = dict(rule, applies=rule['applies'] + [random_condition(self.rnd, data, rule['scope'])])
            self.assertLessEqual(self.state(more, data), base, more)

    def test_binding_a_missing_path_never_flips_a_decided_state(self):
        checked = 0
        for _ in range(CASES * 2):
            data = random_data(self.rnd)
            rule = random_rule(self.rnd, data)
            base = self.state(rule, data)
            missing = [c['path'] for c in rule['applies'] if o_lookup(data, c['path']) is MISSING]
            if not missing:
                continue
            path = self.rnd.choice(missing)
            if path.startswith('context.content.'):
                continue  # required ArchitectureContext fields are never missing in real data
            extended = fill_missing(self.rnd, data, path, random_value(self.rnd))
            if extended is None:
                continue
            after = self.state(rule, extended)
            if base != UNKNOWN:
                self.assertEqual(after, base, (rule, path))
            checked += 1
        self.assertGreater(checked, CASES // 10)


# ----------------------------------------------------------------------- contextual rules

FACETS = ['f1', 'f2', 'f3', 'f4', 'f5']
CONTEXT_VALUES = [0, 1, 2, 2.0, 2.5, -1, 100, 100.0, True, False, 'a', 'b', 'A', '1', 'UNBOUND']
TRUE, UNK, FALSE = 2, 1, 0
CONTEXT_STATE = {'APPLICABLE': TRUE, 'UNDETERMINED': UNK, 'NOT_APPLICABLE': FALSE}


def o_same_value(a, b):
    """Typed equality with int/float compared by value; bool never equals a number."""
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    return type(a) is type(b) and a == b


def o_test(test, facts):
    if test['facet'] not in facts or facts[test['facet']]['value'] == 'UNBOUND':
        return UNK
    value, expected = facts[test['facet']]['value'], test['value']
    if test['operator'] == 'eq':
        return TRUE if o_same_value(value, expected) else FALSE
    if test['operator'] == 'in':
        return TRUE if any(o_same_value(value, x) for x in expected) else FALSE
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return UNK
    ok = value >= expected if test['operator'] == 'gte' else value <= expected
    return TRUE if ok else FALSE


def o_context_applicability(rule, facts):
    conj = min((o_test(t, facts) for t in rule['applies_when']['all']), default=TRUE)
    disj = max((o_test(t, facts) for t in rule['applies_when']['any']), default=TRUE)
    return min(conj, disj)


def random_test(rnd):
    operator = rnd.choice(['eq', 'in', 'gte', 'lte'])
    if operator == 'in':
        value = [rnd.choice(CONTEXT_VALUES) for _ in range(rnd.randint(1, 4))]
    elif operator in ('gte', 'lte'):
        value = rnd.choice([0, 1, 2, 2.5, 100, -1.5])
    else:
        value = rnd.choice(CONTEXT_VALUES)
    return {'facet': rnd.choice(FACETS), 'operator': operator, 'value': value}


def random_invalid_test(rnd):
    operator = rnd.choice(['eq', 'in', 'gte', 'lte'])
    value = rnd.choice({'in': [[], 'a', 1, [[1]], [None], [math.inf]],
                        'gte': ['1', True, None, [1], math.nan], 'lte': ['x', False, {}, math.inf],
                        'eq': [None, [], {}, '', 'x' * 257, math.nan]}[operator])
    return {'facet': rnd.choice(FACETS), 'operator': operator, 'value': value}


def random_context_rule(rnd):
    return {'applies_when': {'all': [random_test(rnd) for _ in range(rnd.randint(0, 4))],
                             'any': [random_test(rnd) for _ in range(rnd.randint(0, 3))]}}


def random_facts(rnd):
    return {f: {'facet': f, 'value': rnd.choice(CONTEXT_VALUES), 'basis': 'assumption', 'claim_ids': [], 'author': 'x'}
            for f in rnd.sample(FACETS, rnd.randint(0, len(FACETS)))}


class ContextRuleProperties(unittest.TestCase):
    def setUp(self):
        self.rnd = random.Random(SEED + 2)

    def state(self, rule, facts):
        before = copy.deepcopy((rule, facts))
        result = context_rules.applicability(rule, facts)
        self.assertEqual((rule, facts), before, 'applicability mutated its input')
        return CONTEXT_STATE[result]

    def test_shape_check_refuses_invalid_predicates_with_a_framework_error(self):
        for _ in range(CASES // 2):
            test = random_invalid_test(self.rnd)
            with self.assertRaises(FrameworkError, msg=test) as caught:
                context_rules._predicate_shape(test)
            self.assertEqual(caught.exception.code, 'RULE_PREDICATE')
            context_rules._predicate_shape(random_test(self.rnd))  # the generator's valid tests pass

    def test_matches_oracle_and_is_deterministic(self):
        counts = [0, 0, 0]
        for _ in range(CASES * 2):
            rule, facts = random_context_rule(self.rnd), random_facts(self.rnd)
            for test in rule['applies_when']['all'] + rule['applies_when']['any']:
                result = context_rules._test(test, facts)
                self.assertEqual({'TRUE': TRUE, 'UNKNOWN': UNK, 'FALSE': FALSE}[result], o_test(test, facts), (test, facts))
            got = self.state(rule, facts)
            self.assertEqual(got, o_context_applicability(rule, facts), (rule, facts))
            self.assertEqual(self.state(copy.deepcopy(rule), copy.deepcopy(facts)), got)
            shuffled = {'applies_when': {k: self.rnd.sample(v, len(v)) for k, v in rule['applies_when'].items()}}
            self.assertEqual(self.state(shuffled, facts), got, 'predicate order must not matter')
            counts[got] += 1
        self.assertTrue(all(c > CASES // 20 for c in counts), counts)

    def test_all_and_any_are_monotonic(self):
        for _ in range(CASES):
            rule, facts = random_context_rule(self.rnd), random_facts(self.rnd)
            base = self.state(rule, facts)
            extra = random_test(self.rnd)
            more_all = {'applies_when': {'all': rule['applies_when']['all'] + [extra], 'any': rule['applies_when']['any']}}
            self.assertLessEqual(self.state(more_all, facts), base, 'a conjunct raised the state')
            if rule['applies_when']['any']:  # an empty 'any' is vacuously true, so only non-empty
                more_any = {'applies_when': {'all': rule['applies_when']['all'], 'any': rule['applies_when']['any'] + [extra]}}
                self.assertGreaterEqual(self.state(more_any, facts), base, 'a disjunct lowered the state')

    def test_binding_an_unknown_facet_never_flips_a_decided_state(self):
        checked = 0
        for _ in range(CASES * 2):
            rule, facts = random_context_rule(self.rnd), random_facts(self.rnd)
            unknown = [f for f in FACETS if f not in facts or facts[f]['value'] == 'UNBOUND']
            if not unknown:
                continue
            base = self.state(rule, facts)
            facet = self.rnd.choice(unknown)
            # UNBOUND and absent are the same knowledge state
            absent = {k: v for k, v in facts.items() if k != facet}
            self.assertEqual(self.state(rule, absent), base)
            bound = dict(absent, **{facet: {'facet': facet, 'value': self.rnd.choice(CONTEXT_VALUES[:-1]),
                                             'basis': 'assumption', 'claim_ids': [], 'author': 'x'}})
            after = self.state(rule, bound)
            if base != UNK:
                self.assertEqual(after, base, (rule, facts, facet))
            checked += 1
        self.assertGreater(checked, CASES // 4)


if __name__ == '__main__':
    unittest.main()
