"""Read-only bridge from a legacy ESB migration-plan export, never business inference."""
from copy import deepcopy
from .model import SHA, STR, arr, obj, validate, fail, digest

OPERATION = obj({'source_exchange': STR, 'source_halfflow': STR, 'source_pointer': STR,
                 'name': STR, 'source_operation': STR}, additional=True)
PLAN = obj({'schema_version': {'const': '1.0'},
            'kind': {'const': 'TARGET_DESIGN_NOT_RECIPE_EXPORT'},
            'provenance': obj({'analysis_sha256': SHA}, additional=True),
            'proposal': obj({'source_to_target_operations': arr(OPERATION, 1)}, additional=True)},
           additional=True)


def source_observations(plan):
    """Retain all original content in a snapshot; operations remain observations."""
    validate(plan, PLAN)
    operations = plan['proposal']['source_to_target_operations']
    pointers = [row['source_pointer'] for row in operations]
    if len(set(pointers)) != len(pointers):
        fail('SOURCE_DUPLICATE', 'Duplicate source pointer in migration plan')
    return {
        'schema': 'source-evidence/0.1', 'origin': 'migration-plan target-design export',
        'adapter': 'migration-plan/0.1', 'input_sha256': digest(plan), 'original': deepcopy(plan),
        'observations': [{'id': 'source-' + str(i + 1), 'pointer': row['source_pointer'],
                          'statement': 'Observed source operation: ' + row['source_operation'],
                          'details': deepcopy(row)} for i, row in enumerate(operations)],
        'qualification': 'HUMAN_RECONCILIATION_REQUIRED',
        'equivalence': 'NOT_RUN',
    }
