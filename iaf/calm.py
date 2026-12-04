"""One-way logical projection to CALM 1.2; no authority or runtime inference."""
from copy import deepcopy
from pathlib import Path
from .design_contracts import PROPOSAL, DOCUMENT, check_brief
from .model import validate, digest, fail, read_json
from .store import atomic_json

SCHEMA = 'https://calm.finos.org/release/1.2/meta/calm.json'


def ordered_steps(brief):
    """Only linearize when dependencies determine exactly one topological order."""
    remaining = {s['id'] for s in brief['steps']}
    predecessors = {s: set() for s in remaining}
    for edge in brief['dependencies']:
        predecessors[edge['after']].add(edge['before'])
    order = []
    while remaining:
        ready = sorted(s for s in remaining if not predecessors[s] & remaining)
        if not ready:
            fail('CALM_DEPENDENCY_CYCLE', 'Cannot project a cyclic dependency graph')
        if len(ready) != 1:
            return None
        order.append(ready[0]); remaining.remove(ready[0])
    return order


def project(proposal):
    validate(proposal, PROPOSAL)
    brief = proposal['intent']
    check_brief(brief)
    if digest(brief) != proposal['intent_sha256'] or proposal['steps'] != [
            {**s, 'candidate': p['candidate'], 'binding_status': p['binding_status']}
            for s, p in zip(brief['steps'], proposal['steps'])] or len(brief['steps']) != len(proposal['steps']):
        fail('CALM_BASIS', 'Proposal steps or intent fingerprint differ from the declared need')
    nodes = [{'unique-id': 'participant-' + p['id'], 'node-type': 'system',
              'name': p['role'], 'description': 'Logical participant; deployment and capabilities are unqualified.',
              'metadata': {'iaf': {'participant_id': p['id'], 'assurance': 'logical-design-declaration'}}}
             for p in brief['participants']]
    relationships = []
    for step in proposal['steps']:
        relationships.append({'unique-id': 'step-' + step['id'],
            'description': step['kind'] + ': ' + step['source'] + ' -> ' + step['target'],
            'relationship-type': {'connects': {'source': {'node': 'participant-' + step['source']},
                                               'destination': {'node': 'participant-' + step['target']}}},
            'metadata': {'iaf': {'step': deepcopy(step),
                'interpretation': 'logical-step-not-a-proven-network-connection'}}})
    order = ordered_steps(brief)
    metadata = {'projection': 'iaf-calm-projection/0.1', 'proposal_sha256': digest(proposal),
        'intent_sha256': digest(brief), 'classification': 'inherited-from-enclosing-dossier',
        'assurance': 'design-projection-not-runtime-or-approval', 'source_of_truth': 'IAF canonical dossier',
        'intent_description': {k: brief[k] for k in ('id', 'name', 'objective')},
        'flow_order': 'unique-dependency-order' if order else 'not-projected-partial-order',
        'requirements': deepcopy(brief['requirements']), 'contracts': deepcopy(brief['contracts']),
        'dependencies': deepcopy(brief['dependencies']), 'constraints': deepcopy(brief['constraints']),
        'unknowns': deepcopy(proposal['unknowns']), 'options': deepcopy(proposal['options']),
        'justifications': deepcopy(proposal['justifications']), 'behavior': deepcopy(proposal['behavior']),
        'target': deepcopy(proposal['target']), 'source_observations': deepcopy(proposal['source_observations']),
        'organization_rules': deepcopy(proposal['organization_rules']),
        'human_approval': 'NOT_TRANSFERRED', 'runtime_validation': 'NOT_RUN', 'deployment_authorized': False}
    architecture = {'$schema': SCHEMA, 'nodes': nodes, 'relationships': relationships,
                    'metadata': {'iaf': metadata}}
    if order:
        architecture['flows'] = [{'unique-id': 'flow-' + brief['id'], 'name': brief['name'],
            'description': brief['objective'], 'transitions': [
                {'relationship-unique-id': 'step-' + sid, 'sequence-number': i,
                 'description': next(r['description'] for r in relationships if r['unique-id'] == 'step-' + sid)}
                for i, sid in enumerate(order, 1)]}]
    check_links(architecture)
    report = {'schema': 'iaf-calm-projection-report/0.1', 'calm_schema': SCHEMA,
        'proposal_sha256': digest(proposal), 'architecture_sha256': digest(architecture),
        'native_calm': ['logical participants', 'step relationships', 'ordered flow if unambiguous'],
        'iaf_metadata_only': ['requirements', 'contracts', 'options', 'justifications', 'behavior',
                             'unknowns', 'target declarations', 'source observations', 'organization rules'],
        'not_transferred': ['human approval authority', 'canonical object history', 'runtime qualification', 'full payload schemas (retained in IAF bundle)',
                            'native CALM policy evaluation', 'source profile capability evaluations'],
        'warnings': ['Self-relationships describe internal steps, not network calls.',
                     'No protocol or deployment topology is inferred.',
                     'Metadata preservation does not give CALM tools IAF validation semantics.',
                     'No reverse import, round trip, CALM CLI or UI compatibility is established.'] +
                     ([] if order else ['Partial order retained in metadata; no total flow order invented.']),
        'calm_json_schema_validation': 'NOT_RUN_BY_EXPORTER', 'platform_execution': 'NOT_RUN'}
    return architecture, report


def check_links(architecture):
    """Small referential check, deliberately separate from full JSON Schema validation."""
    nodes = [n['unique-id'] for n in architecture['nodes']]
    rels = [r['unique-id'] for r in architecture['relationships']]
    if len(nodes) != len(set(nodes)) or len(rels) != len(set(rels)):
        fail('CALM_REFERENCE', 'Duplicate projection identity')
    for r in architecture['relationships']:
        c = r['relationship-type']['connects']
        if any(c[end]['node'] not in nodes for end in ('source', 'destination')):
            fail('CALM_REFERENCE', 'Unknown logical participant')
    for f in architecture.get('flows', []):
        if any(t['relationship-unique-id'] not in rels for t in f['transitions']):
            fail('CALM_REFERENCE', 'Unknown flow relationship')
    return True


def export_document(path, output, include_restricted=False):
    from .design import verify_document
    from .store import Store
    path, output = Path(path), Path(output)
    verify_document(path)
    doc = read_json(path); validate(doc, DOCUMENT)
    store = Store(path.parent / 'workspace')
    sources = [a for a in store.closure([doc['run']]) if a['kind'] == 'SourceSnapshot']
    if not include_restricted and any(s['content']['classification'] in ('internal', 'restricted') for s in sources):
        fail('EXPORT_RESTRICTED', 'Explicit --include-restricted is required for internal/restricted design sources')
    if output.exists():
        fail('OUTPUT_EXISTS', 'CALM output must be a new directory')
    architecture, report = project(doc['proposal'])
    output.mkdir(parents=True)
    atomic_json(output / 'architecture.calm.json', architecture)
    atomic_json(output / 'calm-projection.json', report)
    return {'output': str(output), 'architecture_sha256': digest(architecture),
            'calm_schema': SCHEMA, 'calm_json_schema_validation': 'NOT_RUN_BY_EXPORTER'}
