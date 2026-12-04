"""Recompute the chained SHA-256 pins of a review folder (v1.19, chantier 3).

Editing `decision.json` used to invalidate up to six dependent files by hand. `repin`
recomputes, in dependency order, every pin the engines verify:

  source.pptx ─► assessment.source_sha256
  assessment  ─► decision.assessment_sha256 ; decision.options.brief_sha256
  decision    ─► organization-context.decision_sha256, context.decision_sha256,
                 semantic-bridge.decision_sha256, technical-warrants.decision_sha256,
                 stress.decision_request_sha256, dependencies.decision_request_sha256,
                 design-details.decision_request_sha256
  pack        ─► semantic-bridge.organization_pack_sha256
  assessment+source ─► technical-warrants.source_assessment_result_sha256

Dry-run by default: nothing is written unless `write=True`. Repinning never changes
the meaning of a file, only its declared dependency; it is not an approval.
"""
import hashlib
from pathlib import Path

from .model import digest, fail, read_json
from .store import atomic_json

FILES = {
    'assessment': 'assessment.json', 'decision': 'decision.json',
    'organization_pack': 'organization-pack.json', 'organization_context': 'organization-context.json',
    'rulebook': 'rulebook.json', 'context': 'context.json', 'semantic_bridge': 'semantic-bridge.json',
    'technical_warrants': 'technical-warrants.json', 'stress': 'stress.json',
    'dependencies': 'dependencies.json', 'design_details': 'design-details.json',
}


def _set(doc, path, value, changes, name):
    node = doc
    for key in path[:-1]:
        node = node[key]
    if node.get(path[-1]) != value:
        changes.append({'file': name, 'field': '.'.join(path), 'from': node.get(path[-1]), 'to': value})
        node[path[-1]] = value


def repin(folder, source=None, *, write=False, overrides=None):
    folder = Path(folder)
    overrides = overrides or {}
    docs = {}
    for key, default in FILES.items():
        path = Path(overrides.get(key) or folder / default)
        if path.is_file():
            docs[key] = (path, read_json(path))
    if 'assessment' not in docs or 'decision' not in docs:
        fail('REPIN_INPUT', 'assessment.json and decision.json are required')
    changes = []
    assessment_path, assessment = docs['assessment']
    if source:
        source = Path(source)
        if not source.is_file():
            fail('REPIN_INPUT', 'Source PowerPoint not found')
        _set(assessment, ['source_sha256'], hashlib.sha256(source.read_bytes()).hexdigest(), changes, assessment_path.name)
    decision_path, decision = docs['decision']
    _set(decision, ['assessment_sha256'], digest(assessment), changes, decision_path.name)
    _set(decision, ['options', 'brief_sha256'], digest(decision['brief']), changes, decision_path.name)
    decision_sha = digest(decision)
    for key, field in (('organization_context', 'decision_sha256'), ('context', 'decision_sha256'),
                       ('semantic_bridge', 'decision_sha256'), ('technical_warrants', 'decision_sha256'),
                       ('stress', 'decision_request_sha256'), ('dependencies', 'decision_request_sha256'),
                       ('design_details', 'decision_request_sha256')):
        if key in docs:
            path, doc = docs[key]
            _set(doc, [field], decision_sha, changes, path.name)
    if 'semantic_bridge' in docs and 'organization_pack' in docs:
        path, bridge = docs['semantic_bridge']
        _set(bridge, ['organization_pack_sha256'], digest(docs['organization_pack'][1]), changes, path.name)
    if 'technical_warrants' in docs:
        if not source:
            fail('REPIN_INPUT', 'technical-warrants.json requires the source PowerPoint to recompute the assessment result pin')
        from .architecture_assessment import analyze
        result_sha = digest(analyze(assessment, source))
        path, warrants = docs['technical_warrants']
        _set(warrants, ['source_assessment_result_sha256'], result_sha, changes, path.name)
    if write:
        for key, (path, doc) in docs.items():
            if any(c['file'] == path.name for c in changes):
                atomic_json(path, doc)
    return {'folder': str(folder), 'changes': changes, 'written': bool(write and changes),
            'decision_sha256': decision_sha, 'files': sorted(p.name for p, _ in docs.values()),
            'note': 'Repinning restores declared dependencies; it does not validate or approve any content.'}
