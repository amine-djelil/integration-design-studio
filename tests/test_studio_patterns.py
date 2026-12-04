"""ADR-035: Studio pattern catalogue beyond the two delivery patterns.

Proposal from the need, evaluation by pattern-specific deterministic checks, open human points for
missing facts, sourcing guards and the compatibility rule (a need that uses none of it is unchanged)."""
import contextlib
from copy import deepcopy
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from iaf import i18n
from iaf.design_contracts import check_brief
from iaf.behavior import check as check_behavior, from_answers
from iaf.intake import _delivery_options, design_inputs, guide, make_intake, new_answers, options
from iaf.knowledge import load_index
from iaf.model import FrameworkError, digest, read_json
from iaf.patterns import check as check_library, load as load_library
from iaf.pilot import Pilot, demo_input, prepare
from iaf.starter_briefs import check_catalog, load as load_starters, DIRECTORY
from iaf import studio_patterns as sp
from iaf.web import server

ROOT = Path(__file__).resolve().parents[1]
NEED = {'pubsub-fanout': {'fan_out': True}, 'file-transfer': {'batch_files': True},
        'saga-compensation': {'multi_step': True, 'compensation_possible': True},
        'api-led-layers': {'system_composition': True, 'response_required': True}}


def pattern_input(option, **values):
    data = demo_input()
    data['values'].update(NEED[option])
    data['values'].update(values)
    data['values']['preferred_pattern'] = option
    if data['values']['response_required'] is True:
        data['behavior_values']['receipt_boundary'] = 'after_business_success'
    return data


def by_key(record, key):
    return [f for f in record['findings'] if f['message'].startswith(key + ':')]


class CatalogueSourcingTests(unittest.TestCase):
    def setUp(self):
        self.library = load_library()
        self.patterns = sp.catalogue(self.library)

    def test_four_studio_patterns_with_preconditions_limits_rules_and_facts(self):
        self.assertEqual(sorted(self.patterns), sorted(sp.NEW))
        for option, p in self.patterns.items():
            with self.subTest(option=option):
                self.assertTrue(p['implementation']['studio_selectable'])
                self.assertEqual(p['implementation']['level'], 'reference-only')
                self.assertEqual(p['review']['state'], 'proposed')
                self.assertGreaterEqual(len(p['preconditions']), 3)
                self.assertGreaterEqual(len(p['limits']), 3)
                self.assertTrue(all(not r['mandatory_by_default'] for r in p['rules']))
                self.assertGreaterEqual(len(p['studio']['facts']), 6)
                self.assertTrue(any(s['effect'] == 'contradicts' for s in p['studio']['signals']))

    def test_sources_reuse_references_already_cited_by_starters_knowledge_or_library(self):
        """No new source: every URL is cited by a starter brief, the knowledge index or the earlier library."""
        known = {r['url'] for e in load_starters()['entries'] for r in e['references']}
        index = load_index()
        for source in index.sources.values():
            for entry in source.get('entries', []):
                known.update(x for x in [entry.get('url')] if x)
                for control in entry.get('controls', []):
                    known.update(r['url'] for r in control.get('references', []) if r.get('url'))
        known.update(s['url'] for p in self.library['patterns'] if not p['implementation']['studio_selectable'] for s in p['sources'])
        for p in self.patterns.values():
            for s in p['sources']:
                self.assertIn(s['url'], known, (p['id'], s['url']))
                self.assertEqual(s['reuse']['copied_assets'], False)

    def test_reference_controls_exist_in_the_knowledge_index(self):
        controls = {c['id'] for source in load_index().sources.values() for e in source.get('entries', [])
                    for c in e.get('controls', [])}
        for p in self.patterns.values():
            for f in p['studio']['facts']:
                if f['reference_control'] is not None:
                    self.assertIn(f['reference_control'], controls, f['id'])

    def test_library_check_refuses_inconsistent_studio_metadata(self):
        def broken(mutate):
            data = deepcopy(self.library)
            mutate(data)
            with self.assertRaises(FrameworkError):
                check_library(data)
        first = lambda d: next(p for p in d['patterns'] if p['implementation']['studio_selectable'])
        broken(lambda d: d['patterns'][0].update(studio=deepcopy(first(d)['studio'])))       # block on a reference pattern
        broken(lambda d: first(d).pop('studio'))                                              # selectable without block
        broken(lambda d: d['patterns'][-1]['studio'].update(option_id=first(d)['studio']['option_id']))
        broken(lambda d: first(d)['studio']['facts'][0].update(source_ids=['source-unknown']))
        broken(lambda d: first(d)['studio']['facts'].append(deepcopy(first(d)['studio']['facts'][0])))
        broken(lambda d: first(d)['studio']['signals'].append(deepcopy(first(d)['studio']['signals'][0])))
        broken(lambda d: first(d)['implementation'].update(level='bounded-model'))
        broken(lambda d: d['patterns'][0]['implementation'].update(studio_selectable=True))

    def test_every_starter_maps_to_its_matching_pattern_and_back(self):
        for entry in load_starters()['entries']:
            pattern = self.patterns[entry['studio']['pattern']]
            self.assertEqual(pattern['studio']['starter'], entry['id'])
            for key, value in entry['studio']['need'].items():
                self.assertTrue(any(s['answer'] == key and s['equals'] == value and s['effect'] == 'supports'
                                    for s in pattern['studio']['signals']), (entry['id'], key))
        raw = read_json(DIRECTORY / 'starter-briefs.json')
        raw['entries'][0]['studio']['pattern'] = 'file-transfer'
        with self.assertRaises(FrameworkError):
            check_catalog(raw)


class ProposalTests(unittest.TestCase):
    def verdicts(self, values, objective=''):
        return {c['id']: c['verdict'] for c in sp.candidates(values, objective)['candidates']}

    def test_each_pattern_is_proposed_from_its_need_and_nothing_is_chosen(self):
        for option, need in NEED.items():
            with self.subTest(option=option):
                result = sp.candidates(dict(need))
                self.assertEqual(result['candidates'][0]['id'], option)
                self.assertIn(option, result['proposed'])
                self.assertIsNone(result['chosen'])
                self.assertEqual(result['assurance'], 'proposal-not-a-choice')
                self.assertTrue(result['candidates'][0]['supports'])

    def test_contradictions_explain_why_a_candidate_does_not_fit(self):
        v = self.verdicts({'fan_out': True, 'response_required': True})
        self.assertEqual(v['pubsub-fanout'], 'does-not-fit')
        self.assertEqual(v['durable-async'], 'does-not-fit')
        self.assertEqual(self.verdicts({'fan_out': False})['pubsub-fanout'], 'does-not-fit')
        self.assertEqual(self.verdicts({'batch_files': False})['file-transfer'], 'does-not-fit')
        self.assertEqual(self.verdicts({'multi_step': True, 'compensation_possible': False})['saga-compensation'], 'does-not-fit')
        self.assertEqual(self.verdicts({'system_composition': False})['api-led-layers'], 'does-not-fit')
        self.assertEqual(self.verdicts({'batch_files': True})['request-response'], 'does-not-fit')
        row = next(c for c in sp.candidates({'multi_step': True, 'compensation_possible': False})['candidates']
                   if c['id'] == 'saga-compensation')
        self.assertIn('cannot be compensated', row['contradicts'][0])

    def test_unknown_answers_stay_to_qualify_with_the_questions_that_decide(self):
        result = sp.candidates({})
        self.assertEqual(set(c['verdict'] for c in result['candidates']), {'to-qualify'})
        saga = next(c for c in result['candidates'] if c['id'] == 'saga-compensation')
        self.assertEqual([q['id'] for q in saga['unanswered']], ['multi_step', 'compensation_possible'])

    def test_objective_words_only_prompt_questions(self):
        result = sp.candidates({}, 'Receive EDI files from trading partners every night.')
        self.assertIn('batch_files', [h['id'] for h in result['hints']])
        self.assertEqual(self.verdicts({}, 'Receive EDI files from trading partners every night.')['file-transfer'], 'to-qualify')
        self.assertEqual(sp.candidates({'batch_files': True}, 'EDI files')['hints'], [])

    def test_invalid_answers_are_refused(self):
        with self.assertRaises(FrameworkError):
            sp.candidates({'fan_out': 'yes'})
        with self.assertRaises(FrameworkError):
            sp.candidates([])

    def test_candidate_texts_follow_the_language(self):
        with i18n.language('fr'):
            result = sp.candidates({'fan_out': True})
        pubsub = next(c for c in result['candidates'] if c['id'] == 'pubsub-fanout')
        self.assertEqual(pubsub['title'], 'Diffusion par publication/abonnement')
        self.assertEqual(pubsub['verdict'], 'fits')
        self.assertTrue(pubsub['supports'][0].startswith('Plusieurs consommateurs'))


class CompatibilityTests(unittest.TestCase):
    def test_a_need_without_the_new_answers_is_not_extended(self):
        values = demo_input()['values']
        self.assertFalse(sp.is_extended(values))
        self.assertFalse(sp.is_extended({**values, **{k: None for k in sp.NEED_KEYS}, 'pattern_facts': None}))
        self.assertTrue(sp.is_extended({**values, 'fan_out': False}))
        self.assertTrue(sp.is_extended({**values, 'preferred_pattern': 'file-transfer'}))

    def test_legacy_options_and_brief_are_unchanged_even_with_explicit_null_answers(self):
        data = demo_input()
        before = prepare(deepcopy(data), 'p-' + '0' * 32)
        data['values'].update({k: None for k in sp.NEED_KEYS})
        data['values']['pattern_facts'] = None
        after = prepare(data, 'p-' + '0' * 32)
        self.assertEqual(before, after)
        brief = before[0]
        self.assertEqual(options(brief, demo_input()['values']), _delivery_options(brief, demo_input()['values']))
        self.assertEqual([a['id'] for a in before[2]['alternatives']], ['request-response', 'durable-async'])

    def test_legacy_choice_in_an_extended_need_gets_a_fit_check_only(self):
        data = demo_input()
        data['values']['preferred_pattern'] = 'request-response'
        data['values']['fan_out'] = True
        data['behavior_values']['receipt_boundary'] = 'after_business_success'
        data['behavior_values']['durability_mechanism'] = None
        with tempfile.TemporaryDirectory() as root:
            record = Pilot(root, demonstration=True).create(data)
        self.assertEqual(len(record['proposal']['options']['alternatives']), 6)
        self.assertEqual(by_key(record, 'pattern-fit')[0]['status'], 'FAIL')
        self.assertEqual(by_key(record, 'pattern-structure'), [])
        self.assertEqual(record['mode'], 'Blocked')


class DesignAndReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app = Pilot(self.temp.name, demonstration=True)

    def test_each_pattern_builds_a_valid_brief_with_its_topology_and_behaviour(self):
        for option in sp.NEW:
            with self.subTest(option=option):
                data = pattern_input(option, transformation_required=True)
                brief, profile, choices, justifications, behavior = prepare(data, 'p-' + '1' * 32)
                check_brief(brief)
                check_behavior(behavior, brief)
                self.assertEqual(choices['proposed_option'], option)
                self.assertIn('need-fit', [c['id'] for c in choices['criteria']])
                self.assertIn('transform', [s['id'] for s in brief['steps']])
                deliver = next(s for s in brief['steps'] if s['id'] == 'deliver')
                self.assertEqual(deliver['kind'], 'invoke')
                facts = [r['id'] for r in brief['requirements'] if r['id'].startswith('fact-')]
                self.assertEqual(len(facts), len(sp.catalogue()[option]['studio']['facts']))
                self.assertTrue(set(facts) <= {u['id'] for u in brief['unknowns']})
                self.assertEqual(behavior['pattern'], sp.base_delivery(data['values']))
                ok, _ = sp._structure(option, brief)
                self.assertTrue(ok)

    def test_pubsub_fans_out_from_the_channel(self):
        brief = prepare(pattern_input('pubsub-fanout'), 'p-' + '2' * 32)[0]
        self.assertIn({'before': 'publish', 'after': 'deliver'}, brief['dependencies'])
        self.assertIn({'before': 'publish', 'after': 'deliver-other-subscribers'}, brief['dependencies'])
        self.assertNotIn({'before': 'deliver', 'after': 'deliver-other-subscribers'}, brief['dependencies'])

    def test_review_evaluates_the_chosen_pattern_and_missing_facts_are_open_points(self):
        for option in sp.NEW:
            with self.subTest(option=option):
                record = self.app.create(pattern_input(option))
                self.assertEqual(by_key(record, 'pattern-fit')[0]['status'], 'PASS')
                self.assertEqual(by_key(record, 'pattern-structure')[0]['status'], 'PASS')
                controls = by_key(record, 'pattern-controls')[0]
                self.assertEqual((controls['status'], controls['method'], controls['rule_version']),
                                 ('NOT_EVALUATED', 'deterministic', '0.6.0'))
                self.assertEqual(by_key(record, 'pattern-review')[0]['method'], 'human')
                facts = sp.catalogue()[option]['studio']['facts']
                for fact in facts:
                    rid = sp.fact_requirement(fact['id'])
                    question = by_key(record, 'question-' + rid)
                    self.assertEqual((question[0]['status'], question[0]['method']), ('NOT_EVALUATED', 'human'))
                    self.assertEqual(by_key(record, 'mechanism-' + rid)[0]['status'], 'NOT_EVALUATED')
                self.assertFalse(record['ready_for_review'])

    def test_declared_facts_close_the_deterministic_control_and_leave_a_human_review(self):
        option = 'file-transfer'
        facts = {f['id']: 'Synthetic declaration: ' + f['title'] for f in sp.catalogue()[option]['studio']['facts']}
        record = self.app.create(pattern_input(option, pattern_facts=facts))
        controls = by_key(record, 'pattern-controls')[0]
        self.assertEqual(controls['status'], 'PASS')
        self.assertIn('declared: 7/7', controls['message'])
        for fact in facts:
            rid = sp.fact_requirement(fact)
            self.assertEqual(by_key(record, 'question-' + rid), [])
            self.assertEqual(by_key(record, 'mechanism-' + rid)[0]['status'], 'PASS')
            self.assertEqual(by_key(record, 'satisfaction-' + rid)[0]['method'], 'human')

    def test_contradicted_patterns_fail_deterministically(self):
        cases = [('saga-compensation', {'compensation_possible': False}),
                 ('pubsub-fanout', {'fan_out': False}),
                 ('pubsub-fanout', {'response_required': True}),
                 ('file-transfer', {'batch_files': False}),
                 ('api-led-layers', {'system_composition': False})]
        for option, values in cases:
            with self.subTest(option=option, values=values):
                record = self.app.create(pattern_input(option, **values))
                fit = by_key(record, 'pattern-fit')[0]
                self.assertEqual((fit['status'], fit['method']), ('FAIL', 'deterministic'))
                self.assertEqual(record['mode'], 'Blocked')

    def test_unanswered_deciding_questions_leave_the_fit_to_qualify(self):
        data = pattern_input('saga-compensation')
        data['values']['multi_step'] = None
        data['values']['compensation_possible'] = None
        record = self.app.create(data)
        self.assertEqual(by_key(record, 'pattern-fit')[0]['status'], 'NOT_EVALUATED')
        self.assertTrue(by_key(record, 'question-answer-multi-step'))
        self.assertTrue(by_key(record, 'question-answer-compensation-possible'))

    def test_an_edited_topology_fails_the_structure_check(self):
        data = pattern_input('api-led-layers')
        brief, _, choices, justifications, _ = prepare(data, 'p-' + '3' * 32)
        brief = deepcopy(brief)
        brief['steps'] = [s for s in brief['steps'] if s['id'] not in ('compose', 'system-call')]
        brief['steps'][-1]['source'] = 'source'
        rows = {k: s for k, s, _, _ in sp.review_findings(brief, choices, {})}
        self.assertEqual(rows['pattern-structure'], 'FAIL')

    def test_invalid_fact_declarations_are_refused(self):
        for facts in ({'no_such_fact': 'x'}, {'ordering_key': 3}, {'ordering_key': 'x' * 4001}, ['ordering_key']):
            with self.subTest(facts=facts), self.assertRaises(FrameworkError):
                prepare(pattern_input('pubsub-fanout', pattern_facts=facts), 'p-' + '4' * 32)
        draft = pattern_input('pubsub-fanout', pattern_facts={'no_such_fact': 'x'})
        draft['values']['contract'] = None
        with self.assertRaises(FrameworkError):
            self.app.create(draft)  # refused even while the need is still a draft

    def test_export_and_replay_after_an_engine_change_are_equivalent(self):
        record = self.app.create(pattern_input('pubsub-fanout'))
        self.assertEqual(record['replay']['state'], 'IDENTICAL')
        self.app.export(record['id'])
        with patch('iaf.engine.fingerprint', return_value='e' * 64), patch('iaf.service.fingerprint', return_value='e' * 64), \
                patch('iaf.design.fingerprint', return_value='e' * 64):
            again = self.app.get(record['id'])
        self.assertEqual(again['replay']['state'], 'IDENTICAL_UNDER_CURRENT_ENGINE')
        self.assertFalse(again['replay']['rerun_required'])

    def test_french_design_report_names_the_chosen_pattern(self):
        record = self.app.create(pattern_input('saga-compensation'))
        from iaf.design import render
        with i18n.language('fr'):
            text = render(record['proposal'])
        self.assertIn('### Saga avec compensation', text)
        self.assertIn('Quel patron de remise convient au besoin', text)


class GuideTests(unittest.TestCase):
    def test_guided_answers_accept_a_catalogue_pattern(self):
        intake = make_intake('Publish a synthetic order event to several subscribers.')
        answers = new_answers(intake)
        guided = read_json(ROOT / 'examples/guided/answers.json')['values']
        answers['values'].update(guided)
        answers['values'].update({'preferred_pattern': 'api-led-layers', 'system_composition': True, 'response_required': True})
        with tempfile.TemporaryDirectory() as root:
            result, _ = guide(Path(root) / 'g', intake=intake, answers=answers, classification='synthetic')
            self.assertEqual(result['stage'], 'DESIGN_PROPOSED')
            pending = [q['id'] for q in read_json(Path(root) / 'g/behavior-questions.json')['questions']]
            self.assertNotIn('durability_mechanism', pending)  # api-led uses request-response delivery semantics
            self.assertEqual(read_json(Path(root) / 'g/options.json')['proposed_option'], 'api-led-layers')


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.http = server(cls.temp.name, demonstration=True)
        cls.thread = threading.Thread(target=cls.http.serve_forever, daemon=True)
        cls.thread.start()
        cls.token = cls.request('GET', '/api/bootstrap', auth=False)[1]['token']

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown(); cls.http.server_close(); cls.thread.join(); cls.temp.cleanup()

    @classmethod
    def request(cls, method, path, data=None, auth=True, lang=None):
        headers = {'Host': '127.0.0.1:' + str(cls.http.server_port)}
        if auth:
            headers['X-IAF-Token'] = cls.token
        if lang:
            headers['X-IAF-Lang'] = lang
        body = None
        if data is not None:
            headers['Content-Type'] = 'application/json'
            body = json.dumps(data)
        conn = http.client.HTTPConnection('127.0.0.1', cls.http.server_port, timeout=15)
        try:
            conn.request(method, path, body=body, headers=headers)
            response = conn.getresponse()
            raw = response.read()
            return response.status, json.loads(raw) if response.getheader('Content-Type', '').startswith('application/json') else raw
        finally:
            conn.close()

    def test_catalogue_and_candidates_require_the_session(self):
        self.assertEqual(self.request('GET', '/api/studio-patterns', auth=False)[0], 403)
        self.assertEqual(self.request('POST', '/api/pattern-candidates', {'values': {}}, auth=False)[0], 403)
        status, view = self.request('GET', '/api/studio-patterns')
        self.assertEqual(status, 200)
        self.assertEqual([p['id'] for p in view['patterns']], list(sp.NEW))
        self.assertEqual([q['id'] for q in view['questions']], list(sp.NEED_KEYS))

    def test_candidates_endpoint_proposes_and_validates(self):
        status, result = self.request('POST', '/api/pattern-candidates',
                                      {'objective': 'Nightly partner files', 'values': {'batch_files': True, 'response_required': False}})
        self.assertEqual(status, 200)
        self.assertEqual(result['candidates'][0]['id'], 'file-transfer')
        for bad in ({'values': {'batch_files': 'yes'}}, {'values': []}, {'values': {}, 'extra': 1}, {'objective': 3, 'values': {}}):
            self.assertEqual(self.request('POST', '/api/pattern-candidates', bad)[0], 422, bad)
        status, fr = self.request('POST', '/api/pattern-candidates', {'values': {'batch_files': True}}, lang='fr')
        self.assertEqual(fr['candidates'][0]['title'], 'Transfert de fichiers (lot B2B/EDI)')

    def test_project_with_a_catalogue_pattern_round_trips(self):
        status, record = self.request('POST', '/api/projects', pattern_input('pubsub-fanout'))
        self.assertEqual(status, 201)
        self.assertEqual(record['proposal']['options']['proposed_option'], 'pubsub-fanout')
        self.assertTrue(any(f['message'].startswith('pattern-controls:') for f in record['findings']))
        status, again = self.request('GET', '/api/projects/' + record['id'])
        self.assertEqual((status, again['input']['values']['fan_out']), (200, True))
        status, body = self.request('GET', '/studio-patterns.js', auth=False)
        self.assertEqual(status, 200)
        self.assertIn(b'pattern-candidates', body)


if __name__ == '__main__':
    unittest.main()
