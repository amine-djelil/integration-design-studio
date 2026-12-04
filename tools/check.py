"""Dependency-free source hygiene, syntax and packaged-fixture checks."""
import ast
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from text_io_guard import text_io_errors  # noqa: E402

root = Path(__file__).resolve().parents[1]
errors = []


for path in [*root.glob('iaf/*.py'), *root.glob('tests/*.py'), *root.glob('tests/ui/*.py'), *root.glob('tools/*.py'),
             *root.glob('evaluation/**/*.py')]:
    text = path.read_text(encoding='utf-8')
    try:
        errors.extend(text_io_errors(ast.parse(text, filename=str(path)), path.relative_to(root)))
    except SyntaxError as exc:
        errors.append(str(exc))
    for n, line in enumerate(text.splitlines(), 1):
        if line.rstrip() != line:
            errors.append(f'{path.relative_to(root)}:{n}: trailing whitespace')
for path in root.joinpath('examples').rglob('*'):
    if path.is_file():
        target = root / 'iaf' / 'fixtures' / path.relative_to(root / 'examples')
        if not target.exists() or target.read_bytes() != path.read_bytes():
            errors.append('Packaged fixture drift: ' + str(path))
for path in root.joinpath('iaf/schemas').glob('*.json'):
    json.loads(path.read_text(encoding='utf-8'))
# Published schemas must be exactly what `python -m iaf schemas` generates: same file set, same bytes.
# Regenerate with: PYTHONPATH=. python -m iaf schemas --output iaf/schemas
sys.path.insert(0, str(root))
from iaf.cli_core import all_schemas  # noqa: E402
from iaf.model import canonical  # noqa: E402
generated = {}
for group in all_schemas():
    for name, value in group.items():
        filename = name + '.schema.json'
        if filename in generated:
            errors.append('Schema exported twice: ' + filename)
        generated[filename] = canonical(value) + b'\n'
published = {path.name: path.read_bytes() for path in root.joinpath('iaf/schemas').iterdir() if path.is_file()}
for filename in sorted(set(generated) - set(published)):
    errors.append('Schema generated but not published: iaf/schemas/' + filename)
for filename in sorted(set(published) - set(generated)):
    errors.append('Schema published but not generated: iaf/schemas/' + filename)
for filename in sorted(set(generated) & set(published)):
    if generated[filename] != published[filename]:
        errors.append('Published schema drift (regenerate with `python -m iaf schemas --output iaf/schemas`): '
                      'iaf/schemas/' + filename)
if errors:
    print('\n'.join(errors), file=sys.stderr)
    raise SystemExit(1)
print('Source syntax, whitespace, platform-neutral text I/O, schemas and packaged fixtures: valid')
