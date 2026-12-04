"""Additional acceptance boundaries for optional intelligence and portability."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_framework import Fixture, ROOT
from iaf.cli import main
from iaf.engine import collect_rules
from iaf.guidance import NAMES, load
from iaf.model import FrameworkError, canonical, digest, read_json
from iaf.service import impact, replay, save
from iaf.store import Store, atomic_json


def quiet_main(args):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return main(args)


class BoundaryTests(Fixture):
    def test_human_arbitration_can_be_resolved_without_exception(self):
        context = self.store.get(self.context)['content']
        context['organization'] = 'synthetic-regulated'
        pending = self.checked_run(self.new_dossier(context=context))
        decision = self.decision(pending, resolutions={'example-human':'Synthetic explicit judgment about the architecture'})
        content = self.store.get(decision)['content']
        self.assertEqual(content['outcome'], 'approve')
        self.assertEqual(content['exceptions'], [])
        self.assertEqual(len(content['resolutions']), 1)
        self.assertEqual(self.report(pending)['mode'], 'Partial')

    def test_human_resolution_cannot_override_deterministic_failure(self):
        flow = self.store.get(self.flow)['content']
        del flow['authentication']
        blocked = self.checked_run(self.new_dossier(flow=flow))
        self.assert_code('RESOLUTION_INVALID', self.decision, blocked, resolutions={'example-auth':'Trust me'})

    def test_human_resolution_requires_its_own_rationale(self):
        context = self.store.get(self.context)['content']
        context['organization'] = 'synthetic-regulated'
        pending = self.checked_run(self.new_dossier(context=context))
        self.assert_code('RESOLUTION_INVALID', self.decision, pending, resolutions={'example-human':' '})

    def test_revoked_local_role_requires_ratification(self):
        self.store.config['mode'] = 'local'
        decision = self.decision()
        self.store.config['reviewers'] = {}
        row = impact(self.store)['decisions'][0]
        self.assertEqual(row['decision'], decision)
        self.assertEqual(row['state'], 'requires_local_ratification')
        self.assertFalse(row['approval_applies'])

    def test_enormous_revision_is_rejected_by_contract(self):
        from iaf.model import REF, validate
        self.assert_code('CONTRACT_INVALID', validate, {**self.flow, 'revision':10**400}, REF)

    def test_mandatory_assisted_rule_stays_partial_even_with_advice(self):
        ruleset = self.store.get(self.rulesets[0])['content']
        rule = next(r for r in ruleset['rules'] if r['id'] == 'example-advice')
        rule.update(mandatory=True, waivable=False, version='2.0')
        with self.store.transaction():
            ref = save(self.store, 'RuleSet', ruleset['id'], ruleset, self.sources)
        self.rulesets = [ref]
        from iaf.providers import FileProvider
        path = self.root / 'advice.json'
        atomic_json(path, {'provider':'synthetic', 'model':'fixture', 'prompt_version':'p/1',
            'findings':[{'rule_id':'example-advice','message':'Looks plausible','evidence':self.sources}]})
        result = self.checked_run(provider=FileProvider(path))
        self.assertEqual(self.report(result)['mode'], 'Partial')
        self.assert_code('APPROVAL_BLOCKED', self.decision, result)

    def test_new_rule_revision_reaches_existing_decision(self):
        decision = self.decision()
        ruleset = self.store.get(self.rulesets[0])['content']
        ruleset['version'] = '2.0'
        ruleset['rules'][0]['version'] = '2.0'
        with self.store.transaction():
            save(self.store, 'RuleSet', ruleset['id'], ruleset, self.sources)
        row = impact(self.store)['decisions'][0]
        self.assertEqual(row['decision'], decision)
        self.assertTrue(any(c['used']['kind'] == 'RuleSet' for c in row['changes']))

    def test_successful_federation_of_two_independent_owners(self):
        from iaf.catalog import import_catalogs
        from iaf.service import run
        with self.store.transaction():
            sources, rulesets = import_catalogs(self.store, [self.catalog, ROOT/'examples'/'technology'/'catalog.json'])
        self.assertEqual(len(sources), 2)
        self.assertEqual(len(rulesets), 2)
        report = self.report(run(self.store, self.dossier, rulesets))
        check = next(f for f in report['checks'] if f['rule_id'] == 'example-platform-null-policy')
        self.assertEqual(check['status'], 'NOT_APPLICABLE')

    def test_empty_report_cannot_be_validated_as_full_analysis(self):
        result = self.checked_run()
        content = self.store.get(self.store.get(result)['content']['analysis'])['content']
        content['findings'] = []
        with self.store.transaction():
            ref = save(self.store, 'AnalysisResult', 'empty-report', content)
        from iaf.service import validate_analysis
        self.assert_code('ANALYSIS_MISMATCH', validate_analysis, self.store, ref)

    def test_same_rule_id_conflicting_versions_are_not_prioritized(self):
        changed = self.store.get(self.rulesets[0])['content']
        changed['id'] = 'another-scope'
        changed['rules'][0]['mandatory'] = False
        with self.store.transaction():
            ref = save(self.store, 'RuleSet', changed['id'], changed, self.sources)
        self.assert_code('RULE_CONFLICT', collect_rules, self.store, [*self.rulesets, ref])

    def test_current_successor_not_tainted_by_historical_predecessor(self):
        first = self.decision()
        content = self.store.get(self.flow)['content']
        content['name'] = 'New assessed version'
        dossier = self.new_dossier(flow=content)
        second = self.decision(self.checked_run(dossier), identifier='new-approval', previous=first)
        rows = impact(self.store)['decisions']
        self.assertEqual(next(r['state'] for r in rows if r['decision'] == first), 'superseded')
        self.assertEqual(next(r['state'] for r in rows if r['decision'] == second), 'historically_current')

    def test_bundle_with_unreachable_extra_is_rejected_atomically(self):
        root = self.checked_run()
        with self.store.transaction():
            extra = save(self.store, 'IntegrationRequirement', 'unrelated', {'name':'x','description':'x'})
        bundle = self.store.bundle([root])
        bundle['payload']['artifacts'].append(self.store.get(extra))
        bundle['sha256'] = digest(bundle['payload'])
        other = Store.initialize(self.root / 'other')
        self.assert_code('BUNDLE_INVALID', other.import_bundle, bundle)
        self.assertEqual(other.all_refs(), [])

    def test_export_requires_explicit_option_for_restricted_source(self):
        source = self.store.get(self.sources[0])['content']
        source['classification'] = 'restricted'
        with self.store.transaction():
            ref = save(self.store, 'SourceSnapshot', 'restricted-source', source)
        result = self.checked_run(self.new_dossier(sources=[ref]))
        output = self.root / 'export.json'
        code = quiet_main(['--workspace', str(self.store.root), 'export', '--root', self.store.token(result), '--output', str(output)])
        self.assertEqual(code, 4)
        self.assertFalse(output.exists())

    def test_cli_returns_processing_modes_as_nonzero(self):
        flow = self.store.get(self.flow)['content']
        del flow['authentication']
        blocked = self.new_dossier(flow=flow)
        code = quiet_main(['--workspace', str(self.store.root), 'run', '--dossier', self.store.token(blocked),
                     '--ruleset', self.store.token(self.rulesets[0])])
        self.assertEqual(code, 3)
        flow['authentication'] = {'method':'oauth2'}
        context = self.store.get(self.context)['content']
        del context['public_exposure']
        partial = self.new_dossier(flow=flow, context=context)
        code = quiet_main(['--workspace', str(self.store.root), 'run', '--dossier', self.store.token(partial),
                     '--ruleset', self.store.token(self.rulesets[0])])
        self.assertEqual(code, 2)

    def test_cli_report_does_not_overwrite_store(self):
        result = self.checked_run()
        path = self.store.path(self.flow['kind'], self.flow['id'], self.flow['revision'])
        before = path.read_bytes()
        code = quiet_main(['--workspace', str(self.store.root), 'report', '--run', self.store.token(result), '--output', str(path)])
        self.assertEqual(code, 4)
        self.assertEqual(before, path.read_bytes())

    def test_file_provider_cannot_invent_new_arbitration_options(self):
        from iaf.providers import FileProvider
        path = self.root / 'bad.json'
        atomic_json(path, {'provider':'synthetic', 'model':'fixture', 'prompt_version':'p/1',
                          'findings':[], 'approval':'approve'})
        self.assert_code('CONTRACT_INVALID', self.checked_run, provider=FileProvider(path))


class GuidanceTests(unittest.TestCase):
    def test_all_project_procedures_have_version_hash_and_output_contract(self):
        for name in NAMES:
            procedure = load(name)
            self.assertEqual(procedure['version'], '1')
            self.assertEqual(len(procedure['sha256']), 64)
            self.assertIn('findings', procedure['output_contract']['properties'])
            self.assertIn('version 1', procedure['instructions'])

    def test_unknown_procedure_cannot_escape_package(self):
        with self.assertRaises(FrameworkError):
            load('../../outside')


if __name__ == '__main__':
    unittest.main()
