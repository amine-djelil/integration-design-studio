"""ADR-034: kernel import boundary, finding-source registry and opt-in entry-point plugins."""
import ast
import importlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import patch

from iaf import engine, registry as registry_module
from iaf.finding_sources import builtin_registry, default_registry
from iaf.model import FrameworkError, SCHEMAS, validate
from iaf.registry import Registry, discover
from iaf.service import replay, run, save

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_framework import Fixture, ROOT  # noqa: E402

KERNEL_MODULES = {"model", "registry"}
STDLIB = {"hashlib", "importlib", "importlib.metadata", "importlib.util", "pathlib", "re"}


def imports_of(path):
    """Every import of a module, including deferred imports inside functions."""
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    local, external = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            external.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                local.add(node.module or "")
            else:
                external.add(node.module)
    return local, external


class ImportBoundaryTests(unittest.TestCase):
    def test_engine_imports_only_kernel_modules(self):
        local, external = imports_of(ROOT / "iaf" / "engine.py")
        # "" is ``from . import __version__``: the package marker, not a module.
        self.assertLessEqual(local, KERNEL_MODULES | {""})
        self.assertLessEqual(external, STDLIB)

    def test_registry_imports_only_model(self):
        local, external = imports_of(ROOT / "iaf" / "registry.py")
        self.assertLessEqual(local, {"model"})
        self.assertLessEqual(external, STDLIB)

    def test_importing_engine_loads_no_application_module(self):
        code = ("import sys, iaf.engine; print(','.join(sorted(m for m in sys.modules "
                "if m == 'iaf' or m.startswith('iaf.'))))")
        env = dict(os.environ, PYTHONPATH=str(ROOT))
        out = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT), env=env,
                             capture_output=True, text=True, check=True, encoding='utf-8').stdout.strip()
        self.assertEqual(out.split(","), ["iaf", "iaf.engine", "iaf.model", "iaf.registry"])


class RegistryTests(unittest.TestCase):
    def source(self, *_):
        return []

    def assert_code(self, code, fn, *args, **kwargs):
        with self.assertRaises(FrameworkError) as caught:
            fn(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)

    def test_builtin_sources_keep_their_order_and_prefixes(self):
        sources = builtin_registry().sources
        self.assertEqual([(s.name, s.prefix) for s in sources],
                         [("design", "iaf-design-"), ("pilot", "iaf-pilot-"), ("policy", "iaf-policy-")])
        self.assertEqual(builtin_registry().provenance(), [])

    def test_overlapping_prefixes_are_refused_both_ways(self):
        reg = Registry()
        reg.add_finding_source("a", "acme-", self.source)
        self.assert_code("PLUGIN_CONFLICT", reg.add_finding_source, "b", "acme-", self.source)
        self.assert_code("PLUGIN_CONFLICT", reg.add_finding_source, "c", "acme-sub-", self.source)
        other = Registry()
        other.add_finding_source("c", "acme-sub-", self.source)
        self.assert_code("PLUGIN_CONFLICT", other.add_finding_source, "a", "acme-", self.source)
        reg.add_finding_source("d", "acmex-", self.source)  # not a prefix of acme-: accepted

    def test_plugins_cannot_claim_the_iaf_namespace(self):
        reg = Registry()
        self.assert_code("PLUGIN_CONFLICT", reg.add_finding_source, "x", "iaf-extra-", self.source, plugin="g:x")
        reg.add_finding_source("builtin", "iaf-extra-", self.source)  # built-ins may

    def test_invalid_declarations_are_refused(self):
        reg = Registry()
        for prefix in ("acme", "Acme-", "", None, "-acme-"):
            self.assert_code("PLUGIN_INVALID", reg.add_finding_source, "s", prefix, self.source)
        self.assert_code("PLUGIN_INVALID", reg.add_finding_source, "s", "ok-", None)
        reg.add_finding_source("s", "ok-", self.source)
        self.assert_code("PLUGIN_CONFLICT", reg.add_finding_source, "s", "other-", self.source)
        for op in ("equals", "present", "even", "x-", "X-even"):
            self.assert_code("PLUGIN_INVALID", reg.add_predicate, op, lambda v, e: True)
        reg.add_predicate("x-even", lambda v, e: True)
        self.assert_code("PLUGIN_CONFLICT", reg.add_predicate, "x-even", lambda v, e: True)
        reg.add_provider("p", object)
        self.assert_code("PLUGIN_CONFLICT", reg.add_provider, "p", object)
        self.assert_code("PROVIDER_UNKNOWN", reg.provider, "missing")

    def test_reserved_prefix_refuses_rulesets_with_declared_reason(self):
        reg = Registry()
        reg.add_finding_source("s", "acme-", self.source, reason="acme- is reserved")
        reg.check_reserved([{"id": "other-1"}])
        with self.assertRaises(FrameworkError) as caught:
            reg.check_reserved([{"id": "acme-1"}])
        self.assertEqual((caught.exception.code, str(caught.exception)), ("RULE_RESERVED", "acme- is reserved"))

    def test_plugin_findings_are_validated_and_confined_to_their_prefix(self):
        good = {"rule_id": "acme-1", "rule_version": "1", "status": "PASS", "method": "deterministic",
                "severity": "error", "mandatory": True, "waivable": False, "message": "ok", "evidence": []}
        for rows, ok in (([good], True), ([dict(good, rule_id="other-1")], False),
                         ([dict(good, status="MAYBE")], False), ({"not": "a list"}, False)):
            reg = Registry()
            reg.add_finding_source("s", "acme-", lambda *a, rows=rows: rows, plugin="g:s")
            if ok:
                self.assertEqual(reg.findings(None, None, "e"), rows)
            else:
                self.assert_code("PLUGIN_INVALID", reg.findings, None, None, "e")

    def test_no_entry_point_is_enumerated_or_imported_without_a_request(self):
        with patch("importlib.metadata.entry_points") as listed:
            reg = default_registry(environ={})
        listed.assert_not_called()
        self.assertEqual(reg.provenance(), [])
        self.assertEqual(len(reg.sources), 3)

    def test_unknown_requested_plugin_is_refused(self):
        self.assert_code("PLUGIN_NOT_FOUND", default_registry, plugins=["nope"], entry_points=_EmptyEPs())

    def test_widened_predicate_schema_accepts_only_namespaced_plugin_ops(self):
        rule = SCHEMAS["rule-bundle"]["anyOf"][1]["properties"]["rules"]["items"]["properties"]["predicate"]
        validate({"op": "x-even", "path": "flow.content.name"}, rule)
        validate({"op": "equals", "path": "flow.content.name", "value": 1}, rule)
        for op in ("even", "x-", "X-even"):
            with self.assertRaises(FrameworkError):
                validate({"op": op, "path": "a"}, rule)


class _EmptyEPs:
    def select(self, group):
        return []


class KernelEvaluationTests(Fixture):
    """The engine can be exercised with an injected registry, without the application layer."""

    def test_kernel_registry_evaluates_rules_only(self):
        assistant = {"provider": "none", "model": "none", "prompt_version": "none", "findings": []}
        result = engine.evaluate(self.store, self.dossier, self.rulesets, assistant, engine="f" * 64,
                                 registry=engine.KERNEL)
        self.assertNotIn("plugins", result)
        self.assertTrue(result["findings"])
        self.assertFalse(any(f["rule_id"].startswith("iaf-") for f in result["findings"]))

    def test_injected_source_is_called_with_the_engine_pin(self):
        calls = []

        def compute(store, dossier_ref, pin):
            calls.append((dossier_ref, pin))
            return []
        reg = Registry()
        reg.add_finding_source("probe", "probe-", compute)
        assistant = {"provider": "none", "model": "none", "prompt_version": "none", "findings": []}
        engine.evaluate(self.store, self.dossier, self.rulesets, assistant, engine="e" * 64, registry=reg)
        self.assertEqual(calls, [(self.dossier, "e" * 64)])

    def test_default_registry_reproduces_the_previous_engine(self):
        assistant = {"provider": "none", "model": "none", "prompt_version": "none", "findings": []}
        injected = engine.evaluate(self.store, self.dossier, self.rulesets, assistant, registry=default_registry(environ={}))
        self.assertEqual(sorted(injected), ["assistant", "dossier", "engine", "findings", "rulesets"])

    def test_plugin_predicate_requires_its_plugin(self):
        bundle = {"schema": "rule-bundle/1.1", "id": "plugin-rules", "version": "1", "owner": "synthetic",
                  "rules": [{"id": "name-is-short", "version": "1", "description": "Flow name is short",
                             "owner": "synthetic", "scope": "generic", "method": "deterministic",
                             "severity": "warning", "mandatory": False, "waivable": True, "applies": [],
                             "predicate": {"op": "x-short", "path": "flow.content.name", "value": 40}}]}
        with self.store.transaction():
            ref = save(self.store, "RuleSet", "plugin-rules", bundle)
        assistant = {"provider": "none", "model": "none", "prompt_version": "none", "findings": []}
        with self.assertRaises(FrameworkError) as caught:
            engine.evaluate(self.store, self.dossier, [ref], assistant, registry=engine.KERNEL)
        self.assertEqual(caught.exception.code, "PREDICATE_UNAVAILABLE")
        reg = Registry()
        reg.add_predicate("x-short", lambda value, limit: len(value) <= limit)
        result = engine.evaluate(self.store, self.dossier, [ref], assistant, registry=reg)
        self.assertEqual(result["findings"][0]["status"], "PASS")
        reg = Registry()
        reg.add_predicate("x-short", lambda value, limit: "yes")
        with self.assertRaises(FrameworkError) as caught:
            engine.evaluate(self.store, self.dossier, [ref], assistant, registry=reg)
        self.assertEqual(caught.exception.code, "PLUGIN_INVALID")


PLUGIN_SOURCE = '''
"""Synthetic IAF plugin used by tests only."""
from iaf.model import ref_of


class Checks:
    prefix = "acme-"

    @staticmethod
    def findings(store, dossier_ref, engine):
        return [{"rule_id": "acme-owner", "rule_version": "1.0.0", "status": "NOT_EVALUATED",
                 "method": "human", "severity": "warning", "mandatory": False, "waivable": True,
                 "message": "acme-owner: Synthetic plugin check", "evidence": [dossier_ref]}]


class Squatter:
    prefix = "iaf-design-"
    findings = Checks.findings


class Overlap:
    prefix = "acme-sub-"
    findings = Checks.findings


def short(value, limit):
    return isinstance(value, str) and len(value) <= limit


class Provider:
    def contribute(self, data):
        return {"provider": "acme", "model": "none", "prompt_version": "none", "findings": []}
'''

ENTRY_POINTS = '''
[iaf.finding_sources]
acme = iaf_test_plugin:Checks
squatter = iaf_test_plugin:Squatter
overlap = iaf_test_plugin:Overlap

[iaf.predicates]
x-short = iaf_test_plugin:short

[iaf.providers]
acme-provider = iaf_test_plugin:Provider
'''


class EntryPointTests(Fixture):
    """A temporary distribution on sys.path, discovered through importlib.metadata (no network)."""

    def setUp(self):
        super().setUp()
        self.site = self.root / "site"
        package = self.site / "iaf_test_plugin"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text(textwrap.dedent(PLUGIN_SOURCE), encoding="utf-8", newline='\n')
        info = self.site / "iaf_test_plugin-0.1.0.dist-info"
        info.mkdir()
        (info / "METADATA").write_text("Metadata-Version: 2.1\nName: iaf-test-plugin\nVersion: 0.1.0\n",
                                       encoding="utf-8", newline='\n')
        (info / "entry_points.txt").write_text(ENTRY_POINTS, encoding="utf-8", newline='\n')
        sys.path.insert(0, str(self.site))
        importlib.invalidate_caches()

    def tearDown(self):
        sys.path.remove(str(self.site))
        sys.modules.pop("iaf_test_plugin", None)
        importlib.invalidate_caches()
        super().tearDown()

    def test_discovery_lists_without_importing(self):
        names = [(ep.group, ep.name) for ep in discover()]
        self.assertIn(("iaf.finding_sources", "acme"), names)
        self.assertIn(("iaf.predicates", "x-short"), names)
        self.assertNotIn("iaf_test_plugin", sys.modules)

    def test_requested_plugin_is_listed_in_analysis_and_run_provenance(self):
        reg = default_registry(plugins=["acme"])
        run_ref = run(self.store, self.dossier, self.rulesets, registry=reg)
        record = self.store.get(run_ref)["content"]
        analysis = self.store.get(record["analysis"])["content"]
        expected = [{"entry_point": "iaf.finding_sources:acme", "target": "iaf_test_plugin:Checks",
                     "distribution": "iaf-test-plugin", "version": "0.1.0",
                     "module_sha256": registry_module.module_digest("iaf_test_plugin"), "prefix": "acme-"}]
        self.assertEqual(analysis["plugins"], expected)
        self.assertEqual(record["plugins"], expected)
        self.assertEqual(len(expected[0]["module_sha256"]), 64)
        self.assertIn("acme-owner", [f["rule_id"] for f in analysis["findings"]])
        # Same plugins: identical replay. Without them: refused, never silently accepted.
        self.assertTrue(replay(self.store, run_ref, registry=default_registry(plugins=["acme"]))["identical"])
        with self.assertRaises(FrameworkError) as caught:
            replay(self.store, run_ref, registry=default_registry(environ={}))
        self.assertEqual(caught.exception.code, "PLUGIN_MISMATCH")
        with self.assertRaises(FrameworkError) as caught:
            replay(self.store, run_ref, allow_engine_change=True, registry=default_registry(environ={}))
        self.assertEqual(caught.exception.code, "ENGINE_RESULT_CHANGED")

    def test_run_without_plugins_has_no_plugin_field(self):
        record = self.store.get(run(self.store, self.dossier, self.rulesets, registry=default_registry(environ={})))
        self.assertNotIn("plugins", record["content"])
        self.assertNotIn("plugins", self.store.get(record["content"]["analysis"])["content"])

    def test_environment_variable_opts_in(self):
        reg = default_registry(environ={"IAF_PLUGINS": "iaf.finding_sources:acme, x-short"})
        self.assertEqual([p["entry_point"] for p in reg.provenance()],
                         ["iaf.finding_sources:acme", "iaf.predicates:x-short"])
        self.assertTrue(reg.predicate("x-short")("abc", 5))

    def test_colliding_prefixes_are_refused(self):
        for names in (["squatter"], ["acme", "overlap"]):
            with self.subTest(names=names), self.assertRaises(FrameworkError) as caught:
                default_registry(plugins=names)
            self.assertEqual(caught.exception.code, "PLUGIN_CONFLICT")

    def test_provider_plugin_is_available_by_name(self):
        reg = default_registry(plugins=["acme-provider"])
        self.assertEqual(reg.provider("acme-provider").contribute({})["provider"], "acme")
        run_ref = run(self.store, self.dossier, self.rulesets, provider=reg.provider("acme-provider"), registry=reg)
        self.assertEqual(self.store.get(run_ref)["content"]["plugins"][0]["entry_point"], "iaf.providers:acme-provider")


if __name__ == "__main__":
    unittest.main()
