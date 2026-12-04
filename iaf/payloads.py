"""Fail-closed JSON contract subset and declarative mapping for local design witnesses."""
import datetime
import re
import math
from copy import deepcopy
from .model import fail, canonical

KEYWORDS = {'$schema', '$id', 'title', 'description', 'type', 'properties', 'required',
            'additionalProperties', 'items', 'enum', 'const', 'minimum', 'maximum',
            'minLength', 'maxLength', 'pattern', 'format', 'minItems', 'maxItems'}


def schema_check(schema, depth=0):
    if depth > 24 or not isinstance(schema, dict) or set(schema) - KEYWORDS:
        fail('PAYLOAD_SCHEMA_UNSUPPORTED', 'Unsupported or excessively deep JSON contract')
    if schema.get('type') not in ('object', 'array', 'string', 'integer', 'number', 'boolean', 'null'):
        fail('PAYLOAD_SCHEMA_UNSUPPORTED', 'Each contract node requires one supported type')
    applicable = {'object': {'properties', 'required', 'additionalProperties'},
                  'array': {'items', 'minItems', 'maxItems'},
                  'string': {'minLength', 'maxLength', 'pattern', 'format'},
                  'integer': {'minimum', 'maximum'}, 'number': {'minimum', 'maximum'},
                  'boolean': set(), 'null': set()}
    structural = set().union(*applicable.values())
    if (set(schema) & structural) - applicable[schema['type']]:
        fail('PAYLOAD_SCHEMA_UNSUPPORTED', 'Constraint does not apply to the declared node type')
    for key in ('$schema', '$id', 'title', 'description'):
        if key in schema and not isinstance(schema[key], str):
            fail('PAYLOAD_SCHEMA_INVALID', key + ' must be a string')
    for key in ('minimum', 'maximum'):
        if key in schema and (type(schema[key]) not in (int, float) or not math.isfinite(schema[key])):
            fail('PAYLOAD_SCHEMA_INVALID', key + ' must be numeric')
    for key in ('minLength', 'maxLength', 'minItems', 'maxItems'):
        if key in schema and (type(schema[key]) is not int or schema[key] < 0):
            fail('PAYLOAD_SCHEMA_INVALID', key + ' must be a nonnegative integer')
    for low, high in [('minimum', 'maximum'), ('minLength', 'maxLength'), ('minItems', 'maxItems')]:
        if low in schema and high in schema and schema[low] > schema[high]:
            fail('PAYLOAD_SCHEMA_INVALID', 'Inconsistent contract bounds')
    if schema['type'] == 'object':
        props = schema.get('properties', {})
        required = schema.get('required', [])
        if not isinstance(props, dict) or not isinstance(required, list) or any(not isinstance(x, str) for x in required):
            fail('PAYLOAD_SCHEMA_INVALID', 'Invalid object properties or required fields')
        if len(set(required)) != len(required) or set(required) - set(props):
            fail('PAYLOAD_SCHEMA_INVALID', 'Required fields must refer uniquely to declared properties')
        if 'additionalProperties' in schema and type(schema['additionalProperties']) is not bool:
            fail('PAYLOAD_SCHEMA_UNSUPPORTED', 'additionalProperties supports true or false only')
        for child in props.values():
            schema_check(child, depth + 1)
    if schema['type'] == 'array':
        if 'items' not in schema:
            fail('PAYLOAD_SCHEMA_INVALID', 'Array item contract is required')
        schema_check(schema['items'], depth + 1)
    if 'pattern' in schema:
        if not isinstance(schema['pattern'], str) or len(schema['pattern']) > 120:
            fail('PAYLOAD_SCHEMA_UNSUPPORTED', 'Pattern exceeds supported length')
        # Restrict patterns to a simple class/anchor/quantifier subset; no groups,
        # backreferences or nested quantifiers that permit pathological matching.
        if any(c in schema['pattern'] for c in '()|') or re.search(r'\\[1-9]', schema['pattern']):
            fail('PAYLOAD_SCHEMA_UNSUPPORTED', 'Pattern groups and backreferences are unsupported')
        if len(re.findall(r'[+*?]|\{', schema['pattern'])) > 1:
            fail('PAYLOAD_SCHEMA_UNSUPPORTED', 'At most one quantified expression is supported')
        try:
            re.compile(schema['pattern'])
        except (re.error, OverflowError):
            fail('PAYLOAD_SCHEMA_INVALID', 'Malformed pattern')
    if schema.get('format') not in (None, 'date', 'date-time'):
        fail('PAYLOAD_SCHEMA_UNSUPPORTED', 'Unsupported format')
    if 'enum' in schema and (not isinstance(schema['enum'], list) or not schema['enum']):
        fail('PAYLOAD_SCHEMA_INVALID', 'enum must be a nonempty array')


def validate_payload(value, schema, path='$', checked=False):
    if not checked:
        schema_check(schema)
    errors = []
    typ = schema['type']
    matches = {'object': isinstance(value, dict), 'array': isinstance(value, list),
               'string': isinstance(value, str), 'integer': type(value) is int,
               'number': type(value) in (int, float), 'boolean': type(value) is bool, 'null': value is None}
    if not matches[typ]:
        return [path + ': expected ' + typ]
    if 'enum' in schema and not any(canonical(value) == canonical(x) for x in schema['enum']):
        errors.append(path + ': value outside enum')
    if 'const' in schema and canonical(value) != canonical(schema['const']):
        errors.append(path + ': constant mismatch')
    if isinstance(value, dict):
        props = schema.get('properties', {})
        for key in schema.get('required', []):
            if key not in value:
                errors.append(path + '.' + key + ': required')
        for key, item in value.items():
            if key in props:
                errors += validate_payload(item, props[key], path + '.' + key, True)
            elif schema.get('additionalProperties') is False:
                errors.append(path + '.' + key + ': additional property')
    if isinstance(value, list):
        if len(value) < schema.get('minItems', 0) or len(value) > schema.get('maxItems', 100000):
            errors.append(path + ': array length outside bounds')
        for i, item in enumerate(value):
            errors += validate_payload(item, schema['items'], path + '[' + str(i) + ']', True)
    if isinstance(value, str):
        if len(value) < schema.get('minLength', 0) or len(value) > schema.get('maxLength', 1000000):
            errors.append(path + ': string length outside bounds')
        if 'pattern' in schema and re.search(schema['pattern'], value) is None:
            errors.append(path + ': pattern mismatch')
        try:
            if schema.get('format') == 'date':
                if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
                    raise ValueError('date requires YYYY-MM-DD')
                datetime.date.fromisoformat(value)
            if schema.get('format') == 'date-time':
                if not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})', value):
                    raise ValueError('date-time requires an explicit time and zone')
                parsed = datetime.datetime.fromisoformat(value.replace('Z', '+00:00'))
                if parsed.tzinfo is None:
                    raise ValueError('timezone required')
        except ValueError:
            errors.append(path + ': invalid declared format')
    if type(value) in (int, float):
        if value < schema.get('minimum', float('-inf')) or value > schema.get('maximum', float('inf')):
            errors.append(path + ': number outside bounds')
    return errors


def apply_mapping(payload, rules):
    if not isinstance(rules, list) or len(rules) > 200:
        fail('MAPPING_INVALID', 'Mapping must contain at most 200 declarations')
    result, targets = {}, set()
    for row in rules:
        if not isinstance(row, dict) or set(row) != {'source', 'target', 'op'} or row['op'] not in ('copy', 'uppercase', 'lowercase'):
            fail('MAPPING_INVALID', 'Use explicit source, target and copy/uppercase/lowercase')
        for key in ('source', 'target'):
            if not isinstance(row[key], str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*', row[key]):
                fail('MAPPING_INVALID', 'Mapping paths must be explicit object field paths')
        if any(t == row['target'] or t.startswith(row['target'] + '.') or row['target'].startswith(t + '.') for t in targets):
            fail('MAPPING_INVALID', 'Conflicting target paths')
        targets.add(row['target'])
        value = payload
        for key in row['source'].split('.'):
            if not isinstance(value, dict) or key not in value:
                fail('MAPPING_MISSING', 'Missing mapping source: ' + row['source'])
            value = value[key]
        if row['op'] != 'copy':
            if not isinstance(value, str):
                fail('MAPPING_TYPE', 'Case conversion requires a string')
            value = value.upper() if row['op'] == 'uppercase' else value.lower()
        parent = result
        parts = row['target'].split('.')
        for key in parts[:-1]:
            parent = parent.setdefault(key, {})
        parent[parts[-1]] = deepcopy(value)
    return result
