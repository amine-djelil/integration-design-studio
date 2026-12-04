"""Closed, versioned contracts shared by producers and consumers."""
import hashlib
import json
import math
import re
from pathlib import Path


class FrameworkError(Exception):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def fail(code, message):
    raise FrameworkError(code, message)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def _pairs(items):
    out = {}
    for k, v in items:
        if k in out:
            fail("INVALID_JSON", "Duplicate key: " + k)
        out[k] = v
    return out


def loads(text):
    try:
        return json.loads(text, object_pairs_hook=_pairs,
                          parse_constant=lambda x: fail("INVALID_JSON", "Non-finite number: " + x))
    except (ValueError, TypeError) as exc:
        fail("INVALID_JSON", str(exc))


def read_json(path):
    try:
        return loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as exc:
        # T-D02: never echo absolute paths (home directory, project root) to a client.
        reason = getattr(exc, "strerror", None) or type(exc).__name__
        fail("READ_ERROR", "Unreadable file " + Path(path).name + ": " + reason)


def obj(properties, required=None, additional=False):
    return {"type": "object", "properties": properties,
            "required": list(properties) if required is None else required,
            "additionalProperties": additional}


def arr(item, minimum=0):
    return {"type": "array", "items": item, "minItems": minimum}


STR = {"type": "string", "minLength": 1}
BOOL = {"type": "boolean"}
ID = {"type": "string", "pattern": r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,95}$"}
SHA = {"type": "string", "pattern": r"^[0-9a-f]{64}$"}
REV = {"type": "integer", "minimum": 1, "maximum": 2147483647}
REF = obj({"kind": ID, "id": ID, "revision": REV, "sha256": SHA})
STATUS = {"enum": ["PASS", "FAIL", "NOT_EVALUATED", "NOT_APPLICABLE", "ADVISORY"]}
FINDING = obj({"rule_id": ID, "rule_version": STR, "status": STATUS,
               "method": {"enum": ["deterministic", "human", "assisted"]},
               "severity": {"enum": ["error", "warning"]}, "mandatory": BOOL,
               "waivable": BOOL, "message": STR, "evidence": arr(REF)})
PROVIDER = obj({"provider": STR, "model": STR, "prompt_version": STR,
                "findings": arr(obj({"rule_id": ID, "message": STR, "evidence": arr(REF, 1)}))})
CONDITION = obj({"path": STR, "equals": {}})
CONDITION_11 = {"anyOf": [CONDITION, obj({"path": STR, "contains": {}})]}
# Plugin predicates (ADR-034) live in the x- namespace and are evaluated only when loaded.
PREDICATE = obj({"op": {"anyOf": [{"enum": ["present", "nonempty", "equals", "in", "min_count"]},
                                  {"type": "string", "pattern": r"^x-[a-z0-9][a-z0-9.-]{0,62}$"}]},
                 "path": STR, "value": {}}, ["op", "path"])
RULE = obj({"id": ID, "version": STR, "description": STR, "owner": STR,
            "scope": {"enum": ["generic", "technology", "organization"]},
            "method": {"enum": ["deterministic", "human", "assisted"]},
            "severity": {"enum": ["error", "warning"]}, "mandatory": BOOL,
            "waivable": BOOL, "applies": arr(CONDITION), "predicate": PREDICATE})
RULE_11 = obj({**RULE['properties'], 'applies': arr(CONDITION_11)})
RULE_BUNDLE_10 = obj({"schema": {"const": "rule-bundle/1.0"}, "id": ID, "version": STR,
                      "owner": STR, "rules": arr(RULE, 1)})
RULE_BUNDLE_11 = obj({**RULE_BUNDLE_10['properties'],
                      'schema': {'const': 'rule-bundle/1.1'}, 'rules': arr(RULE_11, 1)})
RULE_BUNDLE = {'anyOf': [RULE_BUNDLE_10, RULE_BUNDLE_11]}
RULES_LINKS = {"dossier": REF, "rulesets": arr(REF, 1)}
# Loaded plugins (ADR-034). Optional: absent when no plugin took part, so earlier results are unchanged.
PLUGINS = arr(obj({"entry_point": STR, "target": STR, "distribution": STR, "version": STR,
                   "module_sha256": STR, "prefix": STR},
                  ["entry_point", "target", "distribution", "version", "module_sha256"]), 1)
ANALYSIS = obj({**RULES_LINKS, "findings": arr(FINDING), "assistant": PROVIDER,
                "engine": SHA, "plugins": PLUGINS}, [*RULES_LINKS, "findings", "assistant", "engine"])
CONTENTS = {
    "IntegrationRequirement": obj({"name": STR, "description": STR}),
    "IntegrationFlow": obj({"name": STR, "pattern": {"enum": ["api", "event", "file", "orchestration"]},
        "authentication": obj({"method": STR}),
        "transport": obj({"idempotency": STR, "retry_5xx": BOOL, "retry_4xx": BOOL,
                           "acknowledgement": STR}, []),
        "mapping": obj({"decimal_strategy": STR, "null_handling": STR}, [])}, ["name", "pattern"]),
    "ArchitectureContext": obj({"name": STR, "platform": STR, "organization": STR,
                                 "public_exposure": BOOL, "tags": arr(STR)}, ["name", "platform", "organization"]),
    "AnalysisResult": ANALYSIS,
    "ArchitectureDecision": obj({"run": REF, "dossier": REF, "validation": REF,
        "outcome": {"enum": ["approve", "approve_with_exceptions", "reject", "defer"]},
        "actor": STR, "role": STR, "rationale": STR, "exceptions": arr(ID),
        "assurance": {"enum": ["local_os", "demonstration"]}, "workspace_instance": STR,
        "previous": {"anyOf": [REF, {"type": "null"}]},
        "resolutions": arr(obj({"arbitration": REF, "outcome": {"const": "accepted"}, "rationale": STR}))}),
    "SourceSnapshot": obj({"origin": STR, "owner": STR, "version": STR,
                            "classification": {"enum": ["public", "internal", "restricted", "synthetic"]},
                            "text": {"type": "string"}, "text_sha256": SHA}),
    "RuleSet": RULE_BUNDLE,
    "IntegrationDossier": obj({"requirement": REF, "flow": REF, "context": REF,
                                "sources": arr(REF), "name": STR}),
    "ValidationReport": obj({**RULES_LINKS, "analysis": REF, "engine": SHA,
        "checks": arr(FINDING), "mode": {"enum": ["Continue", "Partial", "Blocked"]},
        "coverage": obj({"evaluated": {"type": "integer", "minimum": 0},
                         "total": {"type": "integer", "minimum": 0}})}),
    "ArbitrationRequest": obj({"dossier": REF, "analysis": REF, "rule_id": ID,
        "rule_version": STR, "question": STR, "options": arr(STR, 1), "reason": STR,
        "requested_role": {"const": "architect"}, "waivable": BOOL}),
    "Run": obj({"dossier": REF, "analysis": REF, "validation": REF,
                "arbitrations": arr(REF), "engine": SHA, "plugins": PLUGINS},
               ["dossier", "analysis", "validation", "arbitrations", "engine"]),
}
CANONICAL_KINDS = ("IntegrationRequirement", "IntegrationFlow", "ArchitectureContext", "AnalysisResult", "ArchitectureDecision")
SCHEMAS = {}
for _kind, _content in CONTENTS.items():
    SCHEMAS[_kind] = obj({"schema_version": {"const": "1.0"}, "kind": {"const": _kind},
        "id": ID, "revision": REV, "created_at": STR, "links": arr(REF), "content": _content})
    SCHEMAS[_kind]["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    SCHEMAS[_kind]["$id"] = "urn:iaf:1.0:" + _kind
SCHEMAS["provider"] = PROVIDER
SCHEMAS["rule-bundle"] = RULE_BUNDLE


def validate(value, schema, path="$"):
    """Execute the closed subset used by our published contracts, fail on unknown keywords."""
    allowed = {"$schema", "$id", "title", "description", "type", "properties", "required",
               "additionalProperties", "items", "minItems", "enum", "const", "pattern",
               "minLength", "minimum", "maximum", "anyOf"}
    if set(schema) - allowed:
        fail("SCHEMA_UNSUPPORTED", "Unsupported keywords at " + path)
    if "anyOf" in schema:
        for candidate in schema["anyOf"]:
            try:
                validate(value, candidate, path)
                break
            except FrameworkError as exc:
                if exc.code != "CONTRACT_INVALID":
                    raise
        else:
            fail("CONTRACT_INVALID", path + ": no compatible alternative")
    typ = schema.get("type")
    matches = {"object": isinstance(value, dict), "array": isinstance(value, list),
               "string": isinstance(value, str), "integer": type(value) is int,
               "boolean": type(value) is bool, "null": value is None}
    if typ and not matches.get(typ, False):
        fail("CONTRACT_INVALID", path + ": expected " + typ)
    if "const" in schema and canonical(value) != canonical(schema["const"]):
        fail("CONTRACT_INVALID", path + ": incompatible constant/version")
    if "enum" in schema and not any(canonical(value) == canonical(x) for x in schema["enum"]):
        fail("CONTRACT_INVALID", path + ": unsupported value")
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0) or ("minLength" in schema and not value.strip()):
            fail("CONTRACT_INVALID", path + ": empty string")
        if "pattern" in schema and re.fullmatch(schema["pattern"], value) is None:
            fail("CONTRACT_INVALID", path + ": invalid identifier or digest")
    if type(value) in (int, float):
        if (type(value) is float and not math.isfinite(value)) or value < schema.get("minimum", -math.inf) or value > schema.get("maximum", math.inf):
            fail("CONTRACT_INVALID", path + ": number out of bounds")
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            fail("CONTRACT_INVALID", path + ": insufficient items")
        for i, item in enumerate(value):
            validate(item, schema.get("items", {}), path + "[" + str(i) + "]")
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                fail("CONTRACT_INVALID", path + ": missing " + key)
        if schema.get("additionalProperties") is False and set(value) - set(properties):
            fail("CONTRACT_INVALID", path + ": unknown fields " + str(sorted(set(value) - set(properties))))
        for key, item in value.items():
            validate(item, properties.get(key, {}), path + "." + key)


def validate_artifact(artifact):
    if not isinstance(artifact, dict) or artifact.get("kind") not in CONTENTS:
        fail("CONTRACT_INVALID", "Unknown artifact kind")
    validate(artifact, SCHEMAS[artifact["kind"]])
    # Every embedded reference is a declared dependency, without optional hidden lineage.
    embedded = list(references(artifact["content"]))
    declared = {canonical(x) for x in artifact["links"]}
    if any(canonical(x) not in declared for x in embedded):
        fail("LINEAGE_MISSING", "An embedded reference is absent from links")
    if len(declared) != len(artifact["links"]):
        fail("CONTRACT_INVALID", "Duplicate links")
    if artifact["kind"] == "SourceSnapshot":
        content = artifact["content"]
        if hashlib.sha256(content["text"].encode("utf-8")).hexdigest() != content["text_sha256"]:
            fail("INTEGRITY_ERROR", "Source text hash mismatch")


def references(value):
    if isinstance(value, dict):
        if set(value) == {"kind", "id", "revision", "sha256"}:
            validate(value, REF)
            yield value
        else:
            for v in value.values():
                yield from references(v)
    elif isinstance(value, list):
        for v in value:
            yield from references(v)


def unique_refs(values):
    return [loads(k.decode("utf-8")) for k in sorted({canonical(v) for v in values})]


def ref_of(artifact):
    return {"kind": artifact["kind"], "id": artifact["id"],
            "revision": artifact["revision"], "sha256": digest(artifact)}


def expect(ref, kind):
    validate(ref, REF)
    if ref["kind"] != kind:
        fail("REFERENCE_TYPE", "Expected " + kind + ", received " + ref["kind"])
