"""Optional offline JSON Schema validation against pinned upstream CALM 1.2 schemas.

Usage: python tools/validate_calm.py architecture.calm.json [more.json ...]
Install the validation extra once; no remote schema retrieval is performed.
This is not execution of the FINOS CALM CLI or evidence of consumer compatibility.
"""
import argparse
import hashlib
import json
from pathlib import Path
from importlib.metadata import version


def validate_architecture(value):
    from jsonschema import Draft202012Validator
    from referencing import Registry, Resource
    from jsonschema_specifications import REGISTRY as SPECIFICATIONS
    base = Path(__file__).resolve().parents[1] / 'third_party/calm-1.2'
    manifest = json.loads((base / 'PROVENANCE.json').read_text(encoding='utf-8'))
    registry = SPECIFICATIONS
    schemas = []
    for entry in manifest['files']:
        if not entry['file'].endswith('.json'):
            continue
        raw = (base / entry['file']).read_bytes()
        blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        if blob != entry['blob_sha']:
            raise ValueError('Pinned upstream schema changed: ' + entry['file'])
        schema = json.loads(raw)
        Draft202012Validator.check_schema(schema)
        schemas.append(schema)
        registry = registry.with_resource(schema['$id'], Resource.from_contents(schema))
    root = next(s for s in schemas if s['$id'].endswith('/calm.json'))
    validator = Draft202012Validator(root, registry=registry)
    return [{'path': '/'.join(map(str, e.absolute_path)), 'message': e.message}
            for e in validator.iter_errors(value)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='+'); args = parser.parse_args()
    rows = []
    for name in args.files:
        errors = validate_architecture(json.loads(Path(name).read_text(encoding='utf-8')))
        rows.append({'file': name, 'status': 'FAIL' if errors else 'PASS', 'errors': errors})
    print(json.dumps({'validator': 'python-jsonschema', 'validator_version': version('jsonschema'),
        'schema_version': 'CALM 1.2', 'remote_schema_retrieval': False,
        'calm_cli_execution': 'NOT_RUN', 'results': rows}, ensure_ascii=False, indent=2))
    return int(any(r['errors'] for r in rows))


if __name__ == '__main__':
    raise SystemExit(main())
