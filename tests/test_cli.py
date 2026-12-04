"""In-process CLI tests: every domain module is driven through iaf.cli.main([...]) with temporary
directories and the synthetic examples (T-A05). Subprocess tests elsewhere cover `python -m iaf`."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import importlib
import sys
import textwrap
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_plugins  # noqa: E402 -- module only (its TestCase classes stay out of this module's namespace)

from iaf import cli, cli_bench, cli_core, cli_design, cli_knowledge, cli_llm, cli_review
from iaf.model import read_json
from iaf.store import atomic_json

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / 'examples'
SOURCE = EX / 'evidence' / 'synthetic-orders.pptx'
ASSESSMENT = EX / 'evidence' / 'synthetic-assessment.json'
DECISION = EX / 'decision' / 'synthetic-order-decision.json'


def call(argv, env=None):
    """Run main(argv); return (exit code, parsed stdout JSON or None, parsed stderr JSON or None)."""
    out, err = io.StringIO(), io.StringIO()
    environment = {k: v for k, v in os.environ.items() if k != 'IAF_LANG'}
    environment.update(env or {})
    with mock.patch.dict(os.environ, environment, clear=True), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main([str(a) for a in argv])
    parse = lambda text: json.loads(text) if text.strip() else None
    return code, parse(out.getvalue()), parse(err.getvalue())


class CliTestCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)

    def ok(self, argv, code=0, env=None):
        got, out, err = call(argv, env)
        self.assertEqual(got, code, err)
        return out

    def error(self, argv, code, env=None):
        got, out, err = call(argv, env)
        self.assertEqual(got, 4, out)
        self.assertEqual(err['error']['code'], code)
        self.assertEqual(err['mode'], 'Blocked')
        return err

    def brief(self):
        path = self.tmp / 'brief.json'
        if not path.exists():
            atomic_json(path, read_json(DECISION)['brief'])
        return path


class StructureTests(CliTestCase):
    def test_every_command_registered_once_in_help_order(self):
        table = cli.registry()
        self.assertEqual(set(cli.ORDER), set(table))
        self.assertEqual(len(cli.ORDER), len(set(cli.ORDER)))
        names = [n for m in cli.DOMAINS for n in m.COMMANDS]
        self.assertEqual(len(names), len(set(names)))
        sub = next(a for a in cli.parser()._actions if isinstance(a, argparse._SubParsersAction))
        self.assertEqual(tuple(sub.choices), cli.ORDER)
        for module in (cli_core, cli_design, cli_review, cli_knowledge, cli_llm, cli_bench):
            self.assertTrue(module.COMMANDS)

    def test_duplicate_command_is_refused(self):
        with mock.patch.object(cli_bench, 'COMMANDS', {**cli_bench.COMMANDS, 'list': cli_core.COMMANDS['list']}):
            with self.assertRaisesRegex(RuntimeError, 'Duplicate CLI command list'):
                cli.registry()

    def test_unknown_command_after_parsing_is_blocked(self):
        args = cli.parser().parse_args(['list'])
        args.command = 'nope'
        from iaf.model import FrameworkError
        with self.assertRaises(FrameworkError) as caught:
            cli.dispatch(args)
        self.assertEqual(caught.exception.code, 'COMMAND_UNKNOWN')

    def test_removed_dead_option_is_rejected(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            cli.main(['app', '--strictPort'])
        self.assertEqual(caught.exception.code, 2)

    def test_version_and_help_exit_cleanly(self):
        for argv in (['--version'], ['--help'], ['design', '--help']):
            with self.subTest(argv=argv), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as caught:
                cli.main(argv)
            self.assertEqual(caught.exception.code, 0)


class LanguageTests(CliTestCase):
    def served_language(self, argv, env=None):
        seen = {}

        def serve(root, port, demo, preview, open_browser, host, language):
            from iaf.i18n import current
            seen.update(root=root, port=port, demo=demo, preview=preview, open=open_browser, host=host,
                        language=language, context=current())
        with mock.patch('iaf.web.serve', serve):
            self.assertEqual(self.ok(argv, env=env), {'stopped': True})
        return seen

    def test_global_lang_env_and_app_override(self):
        self.assertEqual(self.served_language(['app'])['language'], 'en')
        self.assertEqual(self.served_language(['app'], env={'IAF_LANG': 'fr'})['language'], 'fr')
        self.assertEqual(self.served_language(['app'], env={'IAF_LANG': 'de'})['language'], 'en')
        self.assertEqual(self.served_language(['--lang', 'fr', 'app'])['language'], 'fr')
        self.assertEqual(self.served_language(['app', '--lang', 'fr'])['language'], 'fr')
        seen = self.served_language(['--lang', 'fr', 'app', '--lang', 'en'], env={'IAF_LANG': 'fr'})
        self.assertEqual((seen['language'], seen['context']), ('en', 'en'))
        seen = self.served_language(['--lang', 'fr', 'app', '--demo', '--preview', '--port', '7', '--root', self.tmp])
        self.assertEqual((seen['context'], seen['demo'], seen['preview'], seen['port'], seen['host'], seen['root']),
                         ('fr', True, True, 7, '127.0.0.1', str(self.tmp)))

    def test_reports_follow_lang(self):
        result = self.tmp / 'ev'
        self.ok(['evaluate-decision', '--source', SOURCE, '--assessment', ASSESSMENT, '--file', DECISION,
                 '--output', result], env={'IAF_LANG': 'fr'})
        english = self.tmp / 'ev-en'
        self.ok(['--lang', 'en', 'evaluate-decision', '--source', SOURCE, '--assessment', ASSESSMENT, '--file', DECISION,
                 '--output', english], env={'IAF_LANG': 'fr'})
        self.assertNotEqual((result / 'DECISION-REVIEW.md').read_text(encoding='utf-8'),
                            (english / 'DECISION-REVIEW.md').read_text(encoding='utf-8'))


class ErrorTests(CliTestCase):
    def test_io_error_and_interrupt(self):
        self.error(['design-status', '--file', self.tmp / 'missing.json'], 'READ_ERROR')
        with mock.patch.dict(cli_core.COMMANDS, {'list': (cli_core.add_list, mock.Mock(side_effect=OSError('disk')))}):
            self.error(['list'], 'IO_ERROR')
        with mock.patch.dict(cli_core.COMMANDS, {'list': (cli_core.add_list, mock.Mock(side_effect=KeyboardInterrupt))}):
            code, out, err = call(['list'])
        self.assertEqual((code, err['error']['code']), (130, 'INTERRUPTED'))


class CoreTests(CliTestCase):
    def workspace(self):
        """Initialised workspace with the synthetic dossier; returns (ws args, dossier token, ruleset token)."""
        ws = ['--workspace', self.tmp / 'ws']
        created = self.ok(ws + ['init'])
        self.assertEqual(created['assurance'], 'local_os')
        catalog = self.tmp / 'catalog'
        shutil.copytree(EX / 'catalog', catalog)
        imported = self.ok(ws + ['catalog', catalog / 'catalog.json'])
        tokens = {}
        for kind, ident, name in (('IntegrationRequirement', 'delivery', 'requirement.json'),
                                  ('IntegrationFlow', 'delivery', 'flow.json'),
                                  ('ArchitectureContext', 'example', 'context.json')):
            tokens[kind] = self.ok(ws + ['put', '--kind', kind, '--id', ident, '--file', EX / name])['token']
        token = lambda ref: '{kind}/{id}@{revision}'.format(**ref)
        source = [x for ref in imported['sources'] for x in ('--source', token(ref))]
        dossier = self.ok(ws + ['dossier', '--id', 'delivery', '--name', 'Synthetic delivery',
                                '--requirement', tokens['IntegrationRequirement'], '--flow', tokens['IntegrationFlow'],
                                '--context', tokens['ArchitectureContext']] + source)['token']
        return ws, dossier, token(imported['rulesets'][0])

    def test_workspace_lifecycle(self):
        ws, dossier, rule = self.workspace()
        analysis = self.ok(ws + ['analyze', '--dossier', dossier, '--ruleset', rule])['token']
        self.assertEqual(self.ok(ws + ['validate', '--analysis', analysis])['mode'], 'Continue')
        run = self.ok(ws + ['run', '--dossier', dossier, '--ruleset', rule])
        self.assertEqual((run['mode'], run['approval']), ('Continue', 'not_recorded'))
        form = self.ok(ws + ['review-form', '--run', run['token'], '--output', self.tmp / 'form.json'])
        self.assertEqual(form['approval'], 'NOT_RECORDED')
        self.error(ws + ['review-form', '--run', run['token'], '--output', self.tmp / 'form.json'], 'OUTPUT_EXISTS')
        self.error(ws + ['review-form', '--run', run['token'], '--output', self.tmp / 'ws' / 'workspace.json'], 'OUTPUT_UNSAFE')
        self.error(ws + ['decision', '--id', 'd', '--run', run['token'], '--rationale', 'r', '--outcome', 'defer',
                         '--resolve', 'no-equals'], 'RESOLUTION_INVALID')
        self.error(ws + ['decision', '--id', 'd', '--run', run['token'], '--rationale', 'r', '--outcome', 'defer',
                         '--resolve', 'a=b', '--resolutions-file', self.tmp / 'form.json'], 'RESOLUTION_INVALID')
        self.error(ws + ['decision', '--id', 'd', '--run', run['token'], '--rationale', 'r', '--outcome', 'defer',
                         '--resolve', 'a=b', '--resolve', 'a=c'], 'RESOLUTION_INVALID')
        decided = self.ok(ws + ['decision', '--id', 'd', '--run', run['token'], '--rationale', 'Synthetic',
                                '--outcome', 'defer'])
        self.assertEqual(decided['token'], 'ArchitectureDecision/d@1')
        self.assertIsInstance(self.ok(ws + ['impact']), (dict, list))
        self.assertIsInstance(self.ok(ws + ['replay', '--run', run['token']]), dict)
        report = self.ok(ws + ['report', '--run', run['token'], '--output', self.tmp / 'out' / 'REPORT.md'])
        self.assertTrue(Path(report['output']).is_file())
        self.error(ws + ['report', '--run', run['token'], '--output', self.tmp / 'out' / 'REPORT.md'], 'OUTPUT_EXISTS')
        self.error(ws + ['report', '--run', run['token'], '--output', self.tmp / 'ws' / 'workspace.json'], 'OUTPUT_UNSAFE')
        bundle = self.tmp / 'bundle.json'
        exported = self.ok(ws + ['export', '--root', run['token'], '--output', bundle])
        self.assertTrue(exported['artifacts'] > 0)
        self.error(ws + ['export', '--root', run['token'], '--output', bundle, '--include-restricted'], 'OUTPUT_EXISTS')
        self.error(ws + ['export', '--root', run['token'], '--output', self.tmp / 'ws' / 'workspace.json',
                         '--include-restricted'], 'OUTPUT_UNSAFE')
        other = ['--workspace', self.tmp / 'other']
        self.ok(other + ['init'])
        self.assertIn('roots', self.ok(other + ['import', '--file', bundle]))
        listed = self.ok(ws + ['list'])['artifacts']
        self.assertTrue(listed)
        self.assertEqual(self.ok(ws + ['verify', '--integrity-only'])['replayed_runs'], 0)
        self.assertGreaterEqual(self.ok(ws + ['verify'])['replayed_runs'], 1)
        self.assertIn('content', self.ok(ws + ['show', run['token']]))

    def install_test_plugin(self):
        """The synthetic distribution of test_plugins on sys.path (no network), removed at cleanup."""
        site = self.tmp / 'site'
        (site / 'iaf_test_plugin').mkdir(parents=True)
        (site / 'iaf_test_plugin' / '__init__.py').write_text(textwrap.dedent(test_plugins.PLUGIN_SOURCE), encoding='utf-8', newline='\n')
        info = site / 'iaf_test_plugin-0.1.0.dist-info'
        info.mkdir()
        (info / 'METADATA').write_text('Metadata-Version: 2.1\nName: iaf-test-plugin\nVersion: 0.1.0\n', encoding='utf-8', newline='\n')
        (info / 'entry_points.txt').write_text(test_plugins.ENTRY_POINTS, encoding='utf-8', newline='\n')
        sys.path.insert(0, str(site))
        importlib.invalidate_caches()

        def cleanup():
            sys.path.remove(str(site))
            sys.modules.pop('iaf_test_plugin', None)
            importlib.invalidate_caches()
        self.addCleanup(cleanup)

    def test_plugins_option_global_or_per_command_and_wins_over_env(self):
        self.install_test_plugin()
        ws, dossier, rule = self.workspace()
        self.error(ws + ['analyze', '--dossier', dossier, '--ruleset', rule, '--plugins', 'nope'], 'PLUGIN_NOT_FOUND')
        self.error(ws + ['--plugins', 'nope', 'run', '--dossier', dossier, '--ruleset', rule], 'PLUGIN_NOT_FOUND')
        analysis = self.ok(ws + ['analyze', '--dossier', dossier, '--ruleset', rule, '--plugins', 'acme'])['token']
        self.assertIn('plugins', self.ok(ws + ['show', analysis])['content'])
        self.ok(ws + ['validate', '--analysis', analysis, '--plugins', 'acme'])
        self.error(ws + ['validate', '--analysis', analysis], 'PLUGIN_MISMATCH')
        run = self.ok(ws + ['run', '--dossier', dossier, '--ruleset', rule, '--plugins', ' acme , '], code=0)['token']
        content = self.ok(ws + ['show', run])['content']
        self.assertEqual([p['entry_point'] for p in content['plugins']], ['iaf.finding_sources:acme'])
        # Same plugins, named globally, per command or through IAF_PLUGINS: identical replay.
        for argv, env in ((ws + ['replay', '--run', run, '--plugins', 'acme'], None),
                          (ws + ['--plugins', 'iaf.finding_sources:acme', 'replay', '--run', run], None),
                          (ws + ['replay', '--run', run], {'IAF_PLUGINS': 'acme'}),
                          (ws + ['--plugins', 'nope', 'replay', '--run', run, '--plugins', 'acme'], None)):
            with self.subTest(argv=argv[2:], env=env):
                self.assertTrue(self.ok(argv, env=env)['identical'])
        # Without them, or with an explicit empty list overriding IAF_PLUGINS: refused.
        self.error(ws + ['replay', '--run', run], 'PLUGIN_MISMATCH')
        self.error(ws + ['replay', '--run', run, '--plugins', ''], 'PLUGIN_MISMATCH', env={'IAF_PLUGINS': 'acme'})
        self.error(ws + ['--plugins', 'nope', 'replay', '--run', run], 'PLUGIN_NOT_FOUND', env={'IAF_PLUGINS': 'acme'})
        self.assertGreaterEqual(self.ok(ws + ['verify', '--plugins', 'acme'])['replayed_runs'], 1)
        self.error(ws + ['decision', '--id', 'd', '--run', run, '--rationale', 'Synthetic', '--outcome', 'defer'],
                   'ENGINE_RESULT_CHANGED')
        decided = self.ok(ws + ['decision', '--id', 'd', '--run', run, '--rationale', 'Synthetic', '--outcome', 'defer',
                                '--plugins', 'acme'])
        self.assertEqual(decided['token'], 'ArchitectureDecision/d@1')

    def test_init_with_git_failure_is_reported(self):
        with mock.patch('subprocess.run', side_effect=OSError('no git')):
            self.error(['--workspace', self.tmp / 'ws', 'init', '--git'], 'GIT_INIT_FAILED')

    def test_audit_log_schemas_guidance_demo(self):
        root = self.tmp / 'root'
        root.mkdir()
        self.assertEqual(self.ok(['audit-log', 'verify', '--root', root])['status'], 'NO_LOG')
        with mock.patch('iaf.audit_log.verify', return_value={'status': 'BROKEN'}):
            self.ok(['audit-log', 'verify', '--root', root], code=1)
        shown = self.ok(['audit-log', 'show', '--root', root, '--limit', '5'])
        self.assertIn('verification', shown)
        self.error(['audit-log', 'show', '--root', root, '--limit', '0'], 'AUDIT_LIMIT')
        schemas = self.ok(['schemas', '--output', self.tmp / 'schemas'])
        self.assertEqual(schemas['schemas'], sum(len(g) for g in cli_core.all_schemas()))
        self.assertTrue((self.tmp / 'schemas' / 'expert-review-record.schema.json').is_file())
        from iaf.guidance import NAMES
        self.assertTrue(self.ok(['guidance', '--name', NAMES[0]]))
        with mock.patch('iaf.demo.execute', return_value={'demo': 'ok'}) as execute:
            self.assertEqual(self.ok(['demo', '--output', self.tmp / 'demo']), {'demo': 'ok'})
        self.assertEqual(execute.call_args.args[0], self.tmp / 'demo')


class DesignTests(CliTestCase):
    def test_design_verify_status_revise_and_calm(self):
        out = self.tmp / 'design'
        design = ['design', '--need', EX / 'design/need.json', '--profile', EX / 'design/workato.json',
                  '--options', EX / 'design/options.json', '--justifications', EX / 'design/justifications.json',
                  '--catalog', EX / 'technology/catalog.json', '--classification', 'synthetic', '--output', out]
        got, result, err = call(design)
        self.assertEqual(got, 3 if result['mode'] == 'Blocked' else 2, err)
        document = out / 'design.json'
        self.assertIsInstance(self.ok(['design-verify', '--file', document]), dict)
        self.assertIsInstance(self.ok(['design-status', '--file', document]), dict)
        self.assertEqual(result['mode'], 'Partial')
        revised = self.ok(['design-revise', '--file', document, '--profile', EX / 'design/boomi.json'], code=2)
        self.assertEqual(revised['mode'], 'Partial')
        exported = self.ok(['calm-export', '--file', document, '--output', self.tmp / 'calm'])
        self.assertEqual(exported['calm_json_schema_validation'], 'NOT_RUN_BY_EXPORTER')

    def test_compose_patterns_guide(self):
        fixtures = ROOT / 'iaf/fixtures/composition'
        checked = self.ok(['compose', '--file', fixtures / 'design.json', '--output', self.tmp / 'c1'])
        self.assertEqual(checked['native_execution'], 'NOT_RUN')
        self.error(['compose', '--file', fixtures / 'design.json', '--output', self.tmp / 'c1'], 'OUTPUT_EXISTS')
        witnessed = self.ok(['compose', '--file', fixtures / 'design.json', '--witness', fixtures / 'input.json',
                             '--output', self.tmp / 'c2'])
        self.assertTrue((self.tmp / 'c2' / 'result.json').is_file() and witnessed)
        listing = self.ok(['patterns'])
        first = listing['patterns'][0]['id']
        self.assertEqual(self.ok(['patterns', '--id', first])['id'], first)
        self.assertTrue(self.ok(['patterns', '--export', self.tmp / 'patterns', '--classification', 'public']))
        self.ok(['guide', '--objective', 'Send synthetic orders to the ERP', '--classification', 'synthetic',
                 '--output', self.tmp / 'guide'], code=2)
        self.ok(['guide', '--file', EX / 'guided/intake.json', '--answers', EX / 'guided/answers.json',
                 '--behavior-answers', EX / 'behavior/answers.json', '--classification', 'synthetic',
                 '--output', self.tmp / 'guide2'], code=2)
        with mock.patch('iaf.intake.collect', return_value=None) as collect, \
                mock.patch('iaf.intake.guide', return_value=({'ok': True}, 0)):
            self.ok(['guide', '--objective', 'x', '--interactive', '--output', self.tmp / 'g3'])
        collect.assert_called_once()

    def test_behavior_source_alternatives_and_demos(self):
        from iaf.model import digest
        behavior = read_json(EX / 'behavior/behavior.json')
        events = self.tmp / 'events.json'
        atomic_json(events, {'schema': 'behavior-trace/0.1', 'behavior_sha256': digest(behavior),
                             'events': ['valid', 'persisted', 'business_success']})
        trace = ['behavior-trace', '--behavior', EX / 'behavior/behavior.json', '--events', events,
                 '--output', self.tmp / 'trace.json']
        self.assertEqual(self.ok(trace)['platform_execution'], 'NOT_RUN')
        self.error(trace, 'OUTPUT_EXISTS')
        imported = ['source-import', '--adapter', 'migration-plan', '--file', EX / 'design/migration-plan.synthetic.json',
                    '--output', self.tmp / 'obs.json']
        self.assertIn('qualification', self.ok(imported))
        self.error(imported, 'OUTPUT_EXISTS')
        alt = ['alternatives', '--style', 'b2b-file-edi', '--brief', self.brief(), '--output', self.tmp / 'alt']
        self.assertTrue(self.ok(alt)['candidates'] >= 1)
        self.error(alt, 'OUTPUT_EXISTS')
        for name, module in (('design-demo', 'design_demo'), ('review-demo', 'review_demo'),
                             ('guide-demo', 'guided_demo'), ('behavior-demo', 'behavior_demo')):
            with self.subTest(name=name), mock.patch('iaf.' + module + '.execute', return_value={'m': module}) as ex:
                self.assertEqual(self.ok([name, '--output', self.tmp / name]), {'m': module})
                self.assertEqual(ex.call_args.args[0], str(self.tmp / name))
        self.assertTrue(self.ok(['design-demo', '--output', self.tmp / 'real-demo']))


class ReviewTests(CliTestCase):
    def test_review_chain(self):
        index = self.ok(['evidence-index', '--source', SOURCE, '--classification', 'synthetic', '--output', self.tmp / 'ei.json'])
        self.assertTrue(index)
        self.assertTrue(self.ok(['evidence-review', '--file', ASSESSMENT, '--source', SOURCE, '--output', self.tmp / 'er']))
        evaluated = self.tmp / 'ev'
        self.ok(['evaluate-decision', '--source', SOURCE, '--assessment', ASSESSMENT, '--file', DECISION,
                 '--style', 'b2b-file-edi', '--calm', '--output', evaluated])
        self.assertTrue((evaluated / 'CALM-REVIEW.json').is_file())
        doc = ['document-index', '--source', SOURCE, '--classification', 'synthetic', '--output', self.tmp / 'di.json']
        self.assertEqual(self.ok(doc)['visual_content'], 'NOT_EXTRACTED')
        self.assertEqual(read_json(self.tmp / 'di.json')['classification'], 'synthetic')
        self.error(doc, 'OUTPUT_EXISTS')
        skeleton = ['decision-skeleton', '--style', 'b2b-file-edi', '--brief', self.brief(), '--assessment', ASSESSMENT,
                    '--id', 'synthetic-decision', '--title', 'Synthetic', '--output', self.tmp / 'skeleton.json']
        self.assertTrue(self.ok(skeleton)['criteria'] >= 1)
        self.error(skeleton, 'OUTPUT_EXISTS')
        folder = self.tmp / 'pins'
        folder.mkdir()
        shutil.copy(ASSESSMENT, folder / 'assessment.json')
        shutil.copy(DECISION, folder / 'decision.json')
        self.assertIn('changes', self.ok(['repin', '--dir', folder, '--source', SOURCE]))

    def test_expert_metrics_and_its_option_checks(self):
        evaluated = self.tmp / 'ev'
        self.ok(['evaluate-decision', '--source', SOURCE, '--assessment', ASSESSMENT, '--file', DECISION, '--output', evaluated])
        result = evaluated / 'result.json'
        record = self.tmp / 'record.json'
        made = self.ok(['expert-metrics', '--result', result, '--template-for', 'arch-a', '--case-id', 'c1', '--output', record])
        self.assertEqual(made['iaf_items_to_judge'], len(read_json(record)['iaf_item_judgements']))
        self.assertEqual(read_json(record)['case_id'], 'c1')
        self.error(['expert-metrics', '--result', result, '--template-for', 'arch-a', '--output', record], 'OUTPUT_EXISTS')
        self.error(['expert-metrics', '--result', result, '--template-for', 'b', '--record', record,
                    '--output', self.tmp / 'r2.json'], 'EXPERT_RECORD')
        self.error(['expert-metrics', '--result', result, '--case-id', 'c1', '--record', record,
                    '--output', self.tmp / 'm'], 'EXPERT_RECORD')
        self.error(['expert-metrics', '--result', result, '--output', self.tmp / 'm'], 'EXPERT_RECORD')
        filled = read_json(record)
        filled.update(reviewed_before_iaf_outputs=True, independence_declared=True,
                      findings=[{'id': 'f1', 'statement': 'Synthetic gap', 'severity': 'major', 'matched_iaf_items': []}])
        for item in filled['iaf_item_judgements']:
            item.update(relevant=True, comment='synthetic')
        atomic_json(record, filled)
        metrics = self.ok(['expert-metrics', '--result', result, '--record', record, '--output', self.tmp / 'm'])
        self.assertTrue((self.tmp / 'm' / 'EXPERT-METRICS.md').is_file())
        self.assertIn('go_no_go', metrics)
        self.error(['expert-metrics', '--result', result, '--record', record, '--output', self.tmp / 'm'], 'OUTPUT_EXISTS')
        default = self.tmp / 'default.json'
        self.ok(['expert-metrics', '--result', result, '--template-for', 'arch-b', '--output', default])
        self.assertEqual(read_json(default)['case_id'], 'case')


class KnowledgeTests(CliTestCase):
    def pages(self):
        pages = self.tmp / 'pages'
        pages.mkdir()
        (pages / 'retry.md').write_text('---\ntitle: Synthetic retry standard\nlifecycle: proposed\n---\n'
                                        '# Retry\nIdempotent consumers deduplicate synthetic orders.\n', encoding='utf-8', newline='\n')
        return pages

    def test_import_search_controls(self):
        pages = self.pages()
        base = ['knowledge-import', '--output', self.tmp / 'k', '--source-id', 'synthetic-std', '--issuer', 'Synthetic team',
                '--classification', 'synthetic']
        self.assertTrue(self.ok(base + ['--markdown', pages, '--kind', 'market_reference']))
        source = read_json(self.tmp / 'k' / 'synthetic-std.json')
        self.assertEqual(source['kind'], 'market_reference')
        self.ok(base[:4] + ['other-std'] + base[5:] + ['--markdown', pages])
        self.assertEqual(read_json(self.tmp / 'k' / 'other-std.json')['kind'], 'organization')
        found = self.ok(['knowledge-search', '--query', 'idempotent', '--knowledge', self.tmp / 'k', '--limit', '3'])
        self.assertEqual(found['authority'], 'DECLARED_NOT_AUTHENTICATED')
        self.assertTrue(any(r['source_id'] == 'synthetic-std' for r in found['results']))
        self.ok(['knowledge-search', '--query', 'retry', '--style', 'b2b-file-edi'])
        self.assertTrue(self.ok(['knowledge-controls', '--style', 'b2b-file-edi'])['controls'])
        self.error(['knowledge-controls', '--style', 'no-such-style'], 'STYLE_UNKNOWN')

    def test_import_refuses_ignored_or_contradicting_options(self):
        pages = self.pages()
        base = ['knowledge-import', '--output', self.tmp / 'k', '--source-id', 's', '--issuer', 'Synthetic team']
        self.error(base, 'KNOWLEDGE_INPUT')
        self.error(base + ['--markdown', pages, '--reviews', self.tmp], 'KNOWLEDGE_INPUT')
        self.error(base + ['--markdown', pages, '--space', 'INT'], 'KNOWLEDGE_INPUT')
        self.error(base + ['--reviews', self.tmp, '--label', 'adr'], 'KNOWLEDGE_INPUT')
        self.error(base + ['--reviews', self.tmp, '--kind', 'organization'], 'KNOWLEDGE_INPUT')
        self.error(base + ['--confluence', 'https://wiki.example.com', '--kind', 'market_reference', '--space', 'X'],
                   'KNOWLEDGE_INPUT')
        self.error(base + ['--confluence', 'https://wiki.example.com'], 'KNOWLEDGE_INPUT')
        with mock.patch('iaf.knowledge.ingest_confluence', return_value={'id': 's'}) as ingest, \
                mock.patch('iaf.knowledge.write_source', return_value={'written': True}):
            self.ok(base + ['--confluence', 'https://wiki.example.com', '--space', 'INT', '--label', 'adr',
                            '--kind', 'organization'])
        self.assertEqual(ingest.call_args.kwargs['label'], 'adr')
        with mock.patch('iaf.knowledge.ingest_reviews', return_value={'id': 's'}) as ingest, \
                mock.patch('iaf.knowledge.write_source', return_value={'written': True}):
            self.ok(base[:-2] + ['--reviews', self.tmp, '--kind', 'review_history'])
        self.assertEqual(ingest.call_args.args[0], str(self.tmp))
        # --issuer is ignored by --reviews (refused), and required by the two page imports.
        self.error(base + ['--reviews', self.tmp], 'KNOWLEDGE_INPUT')
        self.error(base[:-2] + ['--markdown', pages], 'KNOWLEDGE_INPUT')
        self.error(base[:-2] + ['--confluence', 'https://wiki.example.com', '--space', 'INT'], 'KNOWLEDGE_INPUT')


class LlmTests(CliTestCase):
    def test_assist_prepare_each_operation_and_refusals(self):
        extract = self.ok(['llm-assist-prepare', '--op', 'extract', '--source', SOURCE, '--style', 'b2b-file-edi',
                           '--classification', 'synthetic', '--redact', 'ZOC_[A-Z_]+', '--output', self.tmp / 'e'])
        self.assertFalse(extract['external_call'])
        self.assertTrue((self.tmp / 'e' / 'PROMPT.txt').is_file())
        self.ok(['llm-assist-prepare', '--op', 'challenge', '--assessment', ASSESSMENT, '--style', 'b2b-file-edi',
                 '--org-pack', EX / 'organization/synthetic-organization-pack.json', '--output', self.tmp / 'c'])
        self.assertIn('organization_policies', read_json(self.tmp / 'c' / 'REQUEST.json'))
        self.ok(['llm-assist-prepare', '--op', 'alternatives', '--brief', self.brief(), '--style', 'b2b-file-edi',
                 '--output', self.tmp / 'a'])
        refusals = [(['--op', 'extract'], '--source is required'),
                    (['--op', 'challenge'], '--assessment is required'),
                    (['--op', 'alternatives', '--brief', self.brief()], '--brief and --style'),
                    (['--op', 'challenge', '--assessment', ASSESSMENT, '--redact', 'x'], '--redact is only used with --op extract'),
                    (['--op', 'extract', '--source', SOURCE, '--assessment', ASSESSMENT], '--assessment is only used'),
                    (['--op', 'alternatives', '--brief', self.brief(), '--style', 'b2b-file-edi', '--source', SOURCE],
                     '--source is only used'),
                    (['--op', 'extract', '--source', SOURCE, '--org-pack', ASSESSMENT], '--org-pack is only used'),
                    (['--op', 'challenge', '--assessment', ASSESSMENT, '--brief', self.brief()], '--brief is only used')]
        for extra, message in refusals:
            with self.subTest(extra=extra):
                err = self.error(['llm-assist-prepare', '--output', self.tmp / 'x'] + extra, 'ASSIST_INPUT')
                self.assertIn(message, err['error']['message'])
        self.assertFalse((self.tmp / 'x').exists())

    def test_assist_import_and_call_are_validated(self):
        self.ok(['llm-assist-prepare', '--op', 'extract', '--source', SOURCE, '--classification', 'synthetic',
                 '--output', self.tmp / 'e'])
        request = self.tmp / 'e' / 'REQUEST.json'
        response = self.tmp / 'response.json'
        atomic_json(response, {'schema': 'wrong'})
        got, _, err = call(['llm-assist-import', '--request', request, '--response', response, '--output', self.tmp / 'p'])
        self.assertEqual(got, 4, err)
        with mock.patch('iaf.llm_assist.call_files', return_value={'called': True}) as called:
            self.ok(['llm-assist-call', '--request', request, '--output', self.tmp / 'call', '--provider', 'private',
                     '--model', 'local', '--allow-private', '--timeout', '2.5', '--knowledge', self.tmp])
        self.assertEqual(called.call_args.kwargs, {'allow_external': False, 'allow_private': True, 'timeout': 2.5,
                                                   'knowledge_dirs': [str(self.tmp)], 'max_output_tokens': None})
        with mock.patch('iaf.llm_assist.call_files', return_value={'called': True}) as called:
            self.ok(['llm-assist-call', '--request', request, '--output', self.tmp / 'call', '--provider', 'openai',
                     '--model', 'm', '--allow-external', '--max-output-tokens', '4096'])
        self.assertEqual(called.call_args.kwargs['max_output_tokens'], 4096)
        base = ['llm-assist-call', '--request', request, '--output', self.tmp / 'call', '--model', 'm']
        with mock.patch('iaf.llm_assist.call_files') as never:
            for extra, code in ((['--provider', 'openai', '--allow-external', '--allow-private'], 'ASSIST_INPUT'),
                                (['--provider', 'anthropic', '--allow-private'], 'ASSIST_INPUT'),
                                (['--provider', 'private', '--allow-private', '--allow-external'], 'ASSIST_INPUT'),
                                (['--provider', 'private', '--allow-external'], 'ASSIST_INPUT'),
                                (['--provider', 'private', '--allow-private', '--max-output-tokens', '255'], 'LLM_LIMIT'),
                                (['--provider', 'private', '--allow-private', '--max-output-tokens', '16385'], 'LLM_LIMIT')):
                with self.subTest(extra=extra):
                    self.error(base + extra, code)
            never.assert_not_called()
        self.assertFalse((self.tmp / 'call').exists())
        with mock.patch('iaf.llm_assist.import_files', return_value={'imported': True}) as imported:
            self.ok(['llm-assist-import', '--request', request, '--response', response, '--output', self.tmp / 'p'])
        self.assertEqual(imported.call_args.kwargs, {'knowledge_dirs': []})

    def test_decision_review_prepare_import_call(self):
        evaluated = self.tmp / 'ev'
        self.ok(['evaluate-decision', '--source', SOURCE, '--assessment', ASSESSMENT, '--file', DECISION, '--output', evaluated])
        result = evaluated / 'result.json'
        prepared = self.ok(['llm-prepare', '--result', result, '--output', self.tmp / 'lp'])
        self.assertTrue(prepared)
        request = next((self.tmp / 'lp').glob('*REQUEST*.json'), None) or next((self.tmp / 'lp').glob('*.json'))
        response = self.tmp / 'response.json'
        atomic_json(response, {'schema': 'wrong'})
        got, _, err = call(['llm-import', '--request', request, '--response', response, '--result', result,
                            '--output', self.tmp / 'li'])
        self.assertEqual(got, 4, err)
        got, _, err = call(['llm-call', '--request', request, '--result', result, '--provider', 'openai', '--model', 'm',
                            '--output', self.tmp / 'lc'])
        self.assertEqual(got, 4, err)
        with mock.patch('iaf.llm_review.call_file', return_value={'called': True}) as called:
            self.ok(['llm-call', '--request', request, '--result', result, '--provider', 'anthropic', '--model', 'm',
                     '--allow-external', '--timeout', '5', '--output', self.tmp / 'lc'])
        self.assertEqual(called.call_args.kwargs, {'allow_external': True, 'timeout': 5.0, 'max_output_tokens': None})
        self.assertIsInstance(called.call_args.kwargs['timeout'], float)
        with mock.patch('iaf.llm_review.call_file', return_value={'called': True}) as called:
            self.ok(['llm-call', '--request', request, '--result', result, '--provider', 'openai', '--model', 'm',
                     '--allow-external', '--timeout', '7.5', '--max-output-tokens', '256', '--output', self.tmp / 'lc'])
        self.assertEqual(called.call_args.kwargs, {'allow_external': True, 'timeout': 7.5, 'max_output_tokens': 256})
        with mock.patch('iaf.llm_review.call_file') as never:
            self.error(['llm-call', '--request', request, '--result', result, '--provider', 'openai', '--model', 'm',
                        '--allow-external', '--max-output-tokens', '20000', '--output', self.tmp / 'lc'], 'LLM_LIMIT')
            never.assert_not_called()

    def test_requested_token_budget_reaches_the_provider_and_the_provenance(self):
        from iaf import llm_assist, llm_review
        self.ok(['llm-assist-prepare', '--op', 'extract', '--source', SOURCE, '--classification', 'synthetic',
                 '--output', self.tmp / 'e'])
        request = read_json(self.tmp / 'e' / 'REQUEST.json')
        sent = []

        def fake(adapter, model, system, prompt, max_tokens, timeout, send):
            sent.append((max_tokens, timeout))
            return json.dumps({'schema': 'nope'})

        derived = llm_review.output_token_budget(llm_assist.MAX_ITEMS['extract'], llm_assist.TOKENS_PER_ITEM['extract'])
        with mock.patch('iaf.llm_assist.complete', side_effect=fake):
            for extra, expected in ((['--max-output-tokens', '1024'], 1024), ([], derived)):
                call(['llm-assist-call', '--request', self.tmp / 'e' / 'REQUEST.json', '--output', self.tmp / 'c',
                      '--provider', 'openai', '--model', 'm', '--allow-external', '--timeout', '1.5'] + extra)
                self.assertEqual(sent[-1], (expected, 1.5))
        self.assertEqual(llm_review.budget_provenance(None, derived),
                         {'max_output_tokens': derived, 'max_output_tokens_source': 'derived'})
        self.assertEqual(llm_review.budget_provenance(512, derived),
                         {'max_output_tokens': 512, 'max_output_tokens_source': 'requested'})
        self.assertEqual(request['operation'], 'extract')


class BenchTests(CliTestCase):
    def test_benchmarks_and_rule_corpus(self):
        manifest = EX / 'architecture_benchmark/manifest.json'
        for argv in (['benchmark-architectures', '--manifest', manifest, '--output', self.tmp / 'ba'],
                     ['benchmark-semantic', '--corpus', EX / 'semantic_challenges/manifest.json', '--benchmark', manifest,
                      '--output', self.tmp / 'bs'],
                     ['benchmark-technical', '--corpus', EX / 'technical_warrants/manifest.json', '--benchmark', manifest,
                      '--output', self.tmp / 'bt'],
                     ['evaluate-rule-corpus', '--rulebook', EX / 'contextual/synthetic-rulebook.json',
                      '--cases', EX / 'contextual/synthetic-corpus.json', '--output', self.tmp / 'rc']):
            with self.subTest(command=argv[0]):
                self.assertEqual(self.ok(argv)['software_check'], 'MATCH')

    def test_mismatch_exits_three(self):
        for name, target in (('benchmark-architectures', 'iaf.architecture_benchmark.run'),
                             ('benchmark-semantic', 'iaf.semantic_benchmark.run'),
                             ('benchmark-technical', 'iaf.technical_benchmark.run'),
                             ('evaluate-rule-corpus', 'iaf.context_rule_corpus.run')):
            args = cli.parser().parse_args({
                'benchmark-architectures': [name, '--manifest', 'm', '--output', 'o'],
                'benchmark-semantic': [name, '--corpus', 'c', '--benchmark', 'b', '--output', 'o'],
                'benchmark-technical': [name, '--corpus', 'c', '--benchmark', 'b', '--output', 'o'],
                'evaluate-rule-corpus': [name, '--rulebook', 'r', '--cases', 'c', '--output', 'o']}[name])
            with self.subTest(name=name), mock.patch(target, return_value={'software_check': 'MISMATCH'}):
                self.assertEqual(cli.dispatch(args)[1], 3)


if __name__ == '__main__':
    unittest.main()
