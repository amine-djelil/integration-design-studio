"""Federated local source and policy ingestion. No remote fetch or arbitrary code."""
import hashlib
from pathlib import Path
from .model import (ID, RULE_BUNDLE, STR, canonical, fail, obj, arr, read_json, validate)

CATALOG = obj({"schema": {"const": "catalog/1.0"}, "owner": STR,
    "sources": arr(obj({"id": ID, "version": STR, "path": STR, "origin": STR,
                        "classification": {"enum": ["public", "internal", "restricted", "synthetic"]}})),
    "rulesets": arr(STR)})


def contained(base, relative):
    path = (base / relative).resolve()
    if Path(relative).is_absolute() or not path.is_relative_to(base.resolve()):
        fail("PATH_ESCAPE", "Catalog entries must stay within their declared directory")
    return path


def prepare_catalog(path):
    path = Path(path).resolve()
    c = read_json(path)
    if isinstance(c, dict) and c.get('schema') == 'governed-catalog/0.1':
        from .policy import prepare
        return prepare(path)
    validate(c, CATALOG)
    sources, rulesets = [], []
    seen = set()
    for source in c["sources"]:
        if source["id"] in seen:
            fail("CATALOG_CONFLICT", "Duplicate source id")
        seen.add(source["id"])
        file = contained(path.parent, source["path"])
        try:
            raw = file.read_bytes()
            if len(raw) > 4 * 1024 * 1024:
                fail("SOURCE_LIMIT", "Source exceeds 4 MiB")
            text = raw.decode("utf-8")
        except (OSError, UnicodeError) as exc:
            fail("SOURCE_UNAVAILABLE", str(exc))
        sources.append((source["id"], {"origin": source["origin"], "owner": c["owner"],
            "version": source["version"], "classification": source["classification"],
            "text": text, "text_sha256": hashlib.sha256(raw).hexdigest()}))
    for relative in c["rulesets"]:
        rules = read_json(contained(path.parent, relative))
        validate(rules, RULE_BUNDLE)
        if rules["owner"] != c["owner"]:
            fail("OWNER_MISMATCH", "Ruleset owner differs from catalog owner")
        ids = set()
        for rule in rules["rules"]:
            if rule["id"] in ids or rule["owner"] != c["owner"]:
                fail("CATALOG_CONFLICT", "Duplicate rule or inconsistent rule owner")
            if rule["method"] == "deterministic" and rule["predicate"]["op"] in ("equals", "in", "min_count") and "value" not in rule["predicate"]:
                fail("RULE_INVALID", "Predicate value required")
            if rule["predicate"]["op"] == "in" and not isinstance(rule["predicate"].get("value"), list):
                fail("RULE_INVALID", "in predicate requires an array")
            if rule["predicate"]["op"] == "min_count" and (type(rule["predicate"].get("value")) is not int or rule["predicate"]["value"] < 0):
                fail("RULE_INVALID", "min_count requires a nonnegative integer")
            ids.add(rule["id"])
        rulesets.append(rules)
    return sources, rulesets


def import_catalogs(store, paths):
    prepared = [prepare_catalog(p) for p in paths]
    sources, rulesets = [], []
    source_ids, ruleset_ids = {}, {}
    rule_ids = {}
    for source_batch, rule_batch in prepared:
        for identifier, content in source_batch:
            value = canonical(content)
            if identifier in source_ids and source_ids[identifier] != value:
                fail("CATALOG_CONFLICT", "Conflicting source id: " + identifier)
            source_ids[identifier] = value
            sources.append((identifier, content))
        for ruleset in rule_batch:
            value = canonical(ruleset)
            if ruleset["id"] in ruleset_ids and ruleset_ids[ruleset["id"]] != value:
                fail("CATALOG_CONFLICT", "Conflicting ruleset id")
            ruleset_ids[ruleset["id"]] = value
            for rule in ruleset["rules"]:
                encoded = canonical(rule)
                if rule["id"] in rule_ids and rule_ids[rule["id"]] != encoded:
                    fail("RULE_CONFLICT", "Conflicting rule definitions: " + rule["id"])
                rule_ids[rule["id"]] = encoded
            rulesets.append(ruleset)
    source_refs = [store.put("SourceSnapshot", i, c) for i, c in sources]
    # Rule provenance pins all sources from its own catalog, not arbitrary live URLs.
    rule_refs = []
    for (source_batch, rule_batch) in prepared:
        refs = [store.latest("SourceSnapshot", i) for i, _ in source_batch]
        for ruleset in rule_batch:
            rule_refs.append(store.put("RuleSet", ruleset["id"], ruleset, refs))
    from .model import unique_refs
    return unique_refs(source_refs), unique_refs(rule_refs)
