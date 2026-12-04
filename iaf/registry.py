"""Kernel registry of finding sources, predicates, assistant providers and embedders (ADR-034, ADR-037).

The engine evaluates rules; every other contribution to an analysis is injected through a
``Registry``. A finding source declares a reserved rule-id prefix: no ruleset may use it and no
other source may claim an overlapping one. Third-party plugins are loaded only when explicitly
named (opt-in) from the entry-point groups below, and every loaded plugin is listed in the
provenance of the analysis and run it took part in.

This module is kernel code: it imports only ``model`` and the standard library."""
import hashlib
import importlib.metadata
import re
from .model import FINDING, FrameworkError, fail, validate

FINDING_SOURCES_GROUP = "iaf.finding_sources"
PREDICATES_GROUP = "iaf.predicates"
PROVIDERS_GROUP = "iaf.providers"
# ADR-037: optional embedding providers for the knowledge base (loaded only when named, like the others).
EMBEDDERS_GROUP = "iaf.embedders"
GROUPS = (FINDING_SOURCES_GROUP, PREDICATES_GROUP, PROVIDERS_GROUP, EMBEDDERS_GROUP)

BUILTIN_PREDICATES = frozenset({"present", "nonempty", "equals", "in", "min_count"})
# A reserved prefix ends with a dash so that "acme-" and "acme-x-" overlap, but "acme-" and
# "acmex-" do not. "iaf-" is reserved for the prefixes built into IAF itself.
PREFIX = re.compile(r"^[a-z0-9][a-z0-9.]*(-[a-z0-9.]+)*-$")
BUILTIN_NAMESPACE = "iaf-"
# Plugin predicates live in their own namespace so that they can never shadow a built-in one.
PLUGIN_PREDICATE = re.compile(r"^x-[a-z0-9][a-z0-9.-]{0,62}$")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,95}$")


class FindingSource:
    """``compute(store, dossier_ref, engine)`` returns findings whose rule ids start with ``prefix``."""

    def __init__(self, name, prefix, compute, reason, plugin=None):
        self.name, self.prefix, self.compute, self.reason, self.plugin = name, prefix, compute, reason, plugin


def overlap(a, b):
    return a.startswith(b) or b.startswith(a)


class Registry:
    def __init__(self):
        self._sources = []
        self._predicates = {}
        self._providers = {}
        self._embedders = {}
        self._plugins = []

    # -- registration -------------------------------------------------------------------
    def add_finding_source(self, name, prefix, compute, *, reason=None, plugin=None):
        if not isinstance(name, str) or not NAME.match(name):
            fail("PLUGIN_INVALID", "A finding source needs a simple name")
        if not isinstance(prefix, str) or not PREFIX.match(prefix):
            fail("PLUGIN_INVALID", "Reserved prefix must be lowercase and end with '-': " + repr(prefix))
        if not callable(compute):
            fail("PLUGIN_INVALID", "Finding source " + name + " is not callable")
        if plugin is not None and overlap(prefix, BUILTIN_NAMESPACE):
            fail("PLUGIN_CONFLICT", "Prefix " + prefix + " overlaps the namespace reserved for IAF ('iaf-')")
        for other in self._sources:
            if other.name == name:
                fail("PLUGIN_CONFLICT", "Finding source already registered: " + name)
            if overlap(prefix, other.prefix):
                fail("PLUGIN_CONFLICT", "Reserved prefix " + prefix + " of " + name
                     + " collides with " + other.prefix + " of " + other.name)
        self._sources.append(FindingSource(name, prefix, compute,
                                           reason or prefix + " is reserved for " + name + " checks", plugin))

    def add_predicate(self, op, function, *, plugin=None):
        if not isinstance(op, str) or not PLUGIN_PREDICATE.match(op):
            fail("PLUGIN_INVALID", "A plugin predicate must be named x-<name>: " + repr(op))
        if op in self._predicates:
            fail("PLUGIN_CONFLICT", "Predicate already registered: " + op)
        if not callable(function):
            fail("PLUGIN_INVALID", "Predicate " + op + " is not callable")
        self._predicates[op] = (function, plugin)

    def add_provider(self, name, factory, *, plugin=None):
        if not isinstance(name, str) or not NAME.match(name):
            fail("PLUGIN_INVALID", "A provider needs a simple name")
        if name in self._providers:
            fail("PLUGIN_CONFLICT", "Provider already registered: " + name)
        if not callable(factory):
            fail("PLUGIN_INVALID", "Provider " + name + " is not callable")
        self._providers[name] = (factory, plugin)

    def add_embedder(self, name, factory, *, plugin=None):
        if not isinstance(name, str) or not NAME.match(name):
            fail("PLUGIN_INVALID", "An embedder needs a simple name")
        if name in self._embedders:
            fail("PLUGIN_CONFLICT", "Embedder already registered: " + name)
        if not callable(factory):
            fail("PLUGIN_INVALID", "Embedder " + name + " is not callable")
        self._embedders[name] = (factory, plugin)

    # -- use by the engine ---------------------------------------------------------------
    @property
    def sources(self):
        return tuple(self._sources)

    def check_reserved(self, rules):
        """Refuse a ruleset that uses a reserved prefix, before any source runs."""
        for source in self._sources:
            if any(rule["id"].startswith(source.prefix) for rule in rules):
                fail("RULE_RESERVED", source.reason)

    def findings(self, store, dossier_ref, engine):
        out = []
        for source in self._sources:
            rows = source.compute(store, dossier_ref, engine)
            if source.plugin is not None:
                rows = self._checked(source, rows)
            out.extend(rows)
        return out

    @staticmethod
    def _checked(source, rows):
        if not isinstance(rows, list):
            fail("PLUGIN_INVALID", "Finding source " + source.name + " must return a list")
        for row in rows:
            try:
                validate(row, FINDING)
            except FrameworkError as exc:
                fail("PLUGIN_INVALID", "Finding source " + source.name + " returned an invalid finding: " + str(exc))
            if not row["rule_id"].startswith(source.prefix):
                fail("PLUGIN_INVALID", "Finding source " + source.name + " used a rule id outside "
                     + source.prefix + ": " + row["rule_id"])
        return rows

    def predicate(self, op):
        entry = self._predicates.get(op)
        return entry[0] if entry else None

    def provider(self, name):
        entry = self._providers.get(name)
        if entry is None:
            fail("PROVIDER_UNKNOWN", "No provider registered under " + repr(name))
        return entry[0]()

    def embedder(self, name):
        """(factory, plugin entry point or None) of a registered embedder."""
        entry = self._embedders.get(name)
        if entry is None:
            fail("EMBEDDER_UNKNOWN", "No embedder registered under " + repr(name))
        return entry

    # -- plugins and provenance ----------------------------------------------------------
    def provenance(self):
        """Loaded plugins, in load order. Empty without plugins, so outputs are unchanged."""
        return [dict(item) for item in self._plugins]

    def load(self, names, entry_points=None):
        """Load exactly the named plugins (``group:name`` or ``name``). Nothing is loaded implicitly."""
        wanted = [n.strip() for n in names if n and n.strip()]
        if not wanted:
            return self
        available = discover(entry_points)
        for name in wanted:
            matches = [ep for ep in available if name in (ep.group + ":" + ep.name, ep.name)]
            if not matches:
                fail("PLUGIN_NOT_FOUND", "No installed IAF plugin named " + repr(name))
            if len(matches) > 1:
                fail("PLUGIN_AMBIGUOUS", "Several plugins are named " + repr(name) + "; qualify it as group:name")
            ep = matches[0]
            key = ep.group + ":" + ep.name
            if any(p["entry_point"] == key for p in self._plugins):
                continue
            self._install(ep, key)
        return self

    def _install(self, ep, key):
        try:
            target = ep.load()
        except Exception as exc:  # a broken plugin is a refused plugin, never a silent skip
            fail("PLUGIN_LOAD_FAILED", "Plugin " + key + " could not be imported: " + type(exc).__name__)
        record = {"entry_point": key, "target": ep.value}
        dist = getattr(ep, "dist", None)
        record["distribution"] = getattr(dist, "name", None) or "UNKNOWN"
        record["version"] = getattr(dist, "version", None) or "UNKNOWN"
        record["module_sha256"] = module_digest(ep.value)
        if ep.group == FINDING_SOURCES_GROUP:
            prefix = getattr(target, "prefix", None)
            compute = getattr(target, "findings", None)
            self.add_finding_source(ep.name, prefix, compute, plugin=key)
            record["prefix"] = prefix
        elif ep.group == PREDICATES_GROUP:
            self.add_predicate(ep.name, target, plugin=key)
        elif ep.group == EMBEDDERS_GROUP:
            self.add_embedder(ep.name, target, plugin=key)
        else:
            self.add_provider(ep.name, target, plugin=key)
        self._plugins.append(record)


def discover(entry_points=None):
    """List installed entry points of the IAF groups without importing them."""
    found = entry_points if entry_points is not None else importlib.metadata.entry_points()
    if hasattr(found, "select"):
        rows = [ep for group in GROUPS for ep in found.select(group=group)]
    else:  # pragma: no cover - Python 3.10
        rows = [ep for group in GROUPS for ep in found.get(group, [])]
    return sorted(rows, key=lambda ep: (ep.group, ep.name))


def module_digest(value):
    """SHA-256 of the plugin module source, pinned in provenance; UNKNOWN if not a file."""
    module = value.split(":", 1)[0].strip()
    try:
        import importlib.util
        spec = importlib.util.find_spec(module)
        if spec and spec.origin and spec.has_location:
            with open(spec.origin, "rb") as handle:
                return hashlib.sha256(handle.read()).hexdigest()
    except (ImportError, OSError, ValueError):
        pass
    return "UNKNOWN"


def requested(environ):
    """Plugin names requested through ``IAF_PLUGINS`` (comma-separated). Opt-in only."""
    return [n for n in environ.get("IAF_PLUGINS", "").split(",") if n.strip()]
