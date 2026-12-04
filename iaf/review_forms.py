"""Editable human review forms pinned to an exact Run, never automatic approvals."""
from .model import REF, ID, STR, obj, arr, validate, fail, read_json

FORM = obj({'schema': {'const': 'review-resolutions/0.1'}, 'run': REF,
            'items': arr(obj({'rule_id': ID, 'question': STR, 'rationale': {'type': 'string'}}))})


def pending_human(store, run_ref):
    from .service import replay
    replay(store, run_ref)
    validation = store.get(store.get(run_ref)['content']['validation'])['content']
    return {f['rule_id']: f['message'] for f in validation['checks']
            if f['mandatory'] and f['method'] == 'human' and f['status'] in ('FAIL', 'NOT_EVALUATED', 'ADVISORY')}


def make_form(store, run_ref):
    return {'schema': 'review-resolutions/0.1', 'run': run_ref,
            'items': [{'rule_id': key, 'question': message, 'rationale': ''}
                      for key, message in pending_human(store, run_ref).items()]}


def load_resolutions(store, run_ref, path):
    form = read_json(path)
    validate(form, FORM)
    if form['run'] != run_ref:
        fail('REVIEW_FORM_STALE', 'Review form belongs to another exact Run')
    pending = pending_human(store, run_ref)
    result = {}
    for item in form['items']:
        key = item['rule_id']
        if key in result or key not in pending or item['question'] != pending[key]:
            fail('REVIEW_FORM_SCOPE', 'Duplicate, unknown or changed human review question')
        if not item['rationale'].strip():
            fail('RESOLUTION_INVALID', 'Each human review requires its own nonempty rationale')
        result[key] = item['rationale']
    return result
