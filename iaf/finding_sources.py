"""Application-layer finding sources injected into the engine (ADR-034).

The order and the reserved prefixes reproduce the findings computed before v1.27 exactly:
design checks, then Studio pilot checks, then governed policy checks. Imports of the
application modules are deferred to call time because those modules import ``service``."""
import os
from .registry import Registry, requested


def _design(store, dossier_ref, engine):
    from .design_review import findings_for_design
    return findings_for_design(store, dossier_ref, engine=engine)


def _pilot(store, dossier_ref, engine):
    from .pilot import findings
    return findings(store, dossier_ref)


def _policy(store, dossier_ref, engine):
    from .policy import findings_for_policies
    return findings_for_policies(store, dossier_ref)


def builtin_registry():
    registry = Registry()
    registry.add_finding_source("design", "iaf-design-", _design,
                                reason="iaf-design- is reserved for mandatory design checks")
    registry.add_finding_source("pilot", "iaf-pilot-", _pilot,
                                reason="iaf-pilot- is reserved for mandatory pilot checks")
    registry.add_finding_source("policy", "iaf-policy-", _policy,
                                reason="iaf-policy- is reserved for governed policy checks")
    return registry


def default_registry(plugins=None, environ=None, entry_points=None):
    """Built-in sources plus the plugins explicitly requested.

    ``plugins`` (a list of names) takes precedence over ``IAF_PLUGINS``; without either, no
    plugin is imported. A plugin whose prefix or name collides is refused (PLUGIN_CONFLICT)."""
    names = plugins if plugins is not None else requested(os.environ if environ is None else environ)
    return builtin_registry().load(names, entry_points=entry_points)
