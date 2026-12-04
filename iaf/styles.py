"""Integration styles and sourced alternative generation (v1.19, chantier 3).

`integration-style/0.1` declares what kind of integration a dossier describes
(interaction, cardinality, QoS, boundaries). From that declaration IAF derives:
- the reference controls to apply (knowledge.reference_control_coverage),
- a draft `design-options/0.1` with two to four candidate patterns whose benefits
  and drawbacks are *sourced* from the knowledge index (EIP patterns and sourced checklists).
Every assessment is pre-filled `uncertain`; no candidate is preferred. The draft is
a starting point for the architect, replacing the two hard-coded patterns of
`intake.options` without removing them.
"""
import re
from pathlib import Path

from .model import ID, STR, arr, digest, fail, obj, read_json, validate
from .assurance import scope_notice
from .i18n import tr

SCHEMA = 'integration-style/0.1'
STYLE_IDS = ['erp-sync-api', 'event-fanout', 'b2b-file-edi', 'esb-ipaas-migration',
             'reference-data-transco', 'agentic-tooling']
STYLE = obj({
    'schema': {'const': SCHEMA}, 'id': ID,
    'style': {'enum': STYLE_IDS},
    'interaction': {'enum': ['synchronous', 'asynchronous', 'event', 'file', 'mixed', 'unknown']},
    'cardinality': {'enum': ['one-to-one', 'one-to-many', 'many-to-one', 'many-to-many', 'unknown']},
    'qos': obj({'delivery_guarantee': {'enum': ['at-most-once', 'at-least-once', 'exactly-once', 'unknown']},
                'ordering': {'enum': ['none', 'per-key', 'global', 'unknown']},
                'partition_key': {'type': 'string'}}, ['delivery_guarantee', 'ordering']),
    'boundaries': arr(STR),
    'description': STR,
}, ['schema', 'id', 'style', 'interaction', 'cardinality', 'qos'])

# style -> candidate patterns. Benefits/drawbacks are IAF paraphrases; each cites knowledge entries.
_CANDIDATES = {
    'erp-sync-api': [
        {'id': 'sync-direct', 'title': 'Direct synchronous call to the ERP', 'entries': ['eip.request-reply'],
         'benefits': ['Business result potentially immediate for the requester'],
         'drawbacks': ['Coupled to ERP availability and latency', 'A timeout leaves the result unknown'],
         'assumptions': ['The semantics of the ERP response are documented (received vs created)']},
        {'id': 'sync-retry-safe', 'title': 'Synchronous with idempotency key and read-back after timeout', 'entries': ['eip.request-reply', 'eip.idempotent-receiver', 'eip.correlation-identifier'],
         'benefits': ['Keeps the synchronous interaction', 'A timeout is resolved by reading back on the external key'],
         'drawbacks': ['Requires a stable business key accepted by the ERP', 'Reconciliation logic on the caller side'],
         'assumptions': ['The ERP exposes a read by external reference']},
        {'id': 'durable-intake', 'title': 'Durable intake, status and ERP reconciliation', 'entries': ['eip.guaranteed-delivery', 'eip.message-store', 'eip.idempotent-receiver'],
         'benefits': ['Decouples intake from ERP availability', 'Recovery and replay possible'],
         'drawbacks': ['Deferred business result; status contract to be designed', 'Additional storage, correlation and operations'],
         'assumptions': ['The requester accepts a receipt acknowledgement followed by a status']},
    ],
    'event-fanout': [
        {'id': 'pubsub-independent', 'title': 'Publish/subscribe with independent subscriptions', 'entries': ['eip.publish-subscribe', 'eip.durable-subscriber'],
         'benefits': ['Each consumer progresses independently', 'Per-consumer replay within the retention period'],
         'drawbacks': ['Ordering guaranteed only per partition key', 'Each consumer must be idempotent'],
         'assumptions': ['A broker with retention and partitions is available']},
        {'id': 'outbox-broker', 'title': 'Transactional outbox then broker', 'entries': ['eip.guaranteed-delivery', 'eip.publish-subscribe', 'eip.message-store'],
         'benefits': ['Publication atomic with the business transaction', 'No lost or phantom event'],
         'drawbacks': ['Relay to operate; additional latency', 'Duplicates possible: consumer idempotency required'],
         'assumptions': ['The producer controls its database']},
        {'id': 'sequential-chain', 'title': 'Sequential processing chain', 'entries': ['eip.point-to-point', 'eip.recipient-list'],
         'benefits': ['Simple to implement in an iPaaS'],
         'drawbacks': ['A slow or failed consumer blocks the following ones', 'No real fan-out: hidden coupling'],
         'assumptions': ['The number of consumers stays small and stable']},
    ],
    'b2b-file-edi': [
        {'id': 'mft-then-api', 'title': 'Partner MFT then API to the ERP', 'entries': ['eip.message-translator', 'eip.request-reply'],
         'benefits': ['Standard partner boundary (SFTP/AS2)', 'Explicit ERP contract'],
         'drawbacks': ['Two distinct acknowledgements to explain to the partner', 'Recovery to be designed per segment'],
         'assumptions': ['The partner accepts a technical then a functional acknowledgement']},
        {'id': 'mft-durable-ack', 'title': 'MFT, durable intake and two-step acknowledgement', 'entries': ['eip.guaranteed-delivery', 'eip.message-store', 'eip.idempotent-receiver'],
         'benefits': ['Intake guaranteed before any processing', 'File or order replay per segment'],
         'drawbacks': ['Deferred ERP creation status', 'Additional storage and correlation'],
         'assumptions': ['The partner tolerates a deferred creation acknowledgement']},
        {'id': 'api-direct-partner', 'title': 'Direct API exposed to the partner', 'entries': ['eip.request-reply'],
         'benefits': ['A single boundary, synchronous acknowledgement'],
         'drawbacks': ['The partner must change channel (EDI/MFT dropped)', 'Partner peaks hit the platform directly'],
         'assumptions': ['The partner can consume a governed API']},
    ],
    'esb-ipaas-migration': [
        {'id': 'technical-only', 'title': 'Migrate the technical mediation only', 'entries': ['eip.message-translator', 'eip.content-based-router'],
         'benefits': ['Business rules stay with their owner', 'Bounded non-regression scope'],
         'drawbacks': ['Requires identifying the business logic hidden in the ESB'],
         'assumptions': ['An inventory of the rules exists or can be produced']},
        {'id': 'rules-in-recipes', 'title': 'Move business validation into the recipes', 'entries': ['eip.message-translator', 'eip.content-based-router'],
         'benefits': ['Fast migration, a single place of change'],
         'drawbacks': ['The platform becomes the owner of business rules', 'Business non-regression hard to prove'],
         'assumptions': ['The organization accepts this transfer of ownership']},
        {'id': 'waves-facade', 'title': 'Migration in waves with a compatibility facade', 'entries': ['eip.normalizer', 'eip.canonical-data-model', 'eip.test-message'],
         'benefits': ['Coexistence and rollback possible', 'Differential evidence wave by wave'],
         'drawbacks': ['Duration and dual operations', 'Facade to be removed at the end of the programme'],
         'assumptions': ['Consumers tolerate an intermediate facade']},
    ],
    'reference-data-transco': [
        {'id': 'governed-sot-cache', 'title': 'Governed source of truth and versioned runtime cache', 'entries': ['eip.content-enricher', 'eip.canonical-data-model'],
         'benefits': ['Explicit owner and approval', 'Local latency without losing the source of truth'],
         'drawbacks': ['Refresh and convergence policy to be defined'],
         'assumptions': ['A governed reference data store exists or is created']},
        {'id': 'local-table-master', 'title': 'Platform-local table as master', 'entries': ['eip.content-enricher'],
         'benefits': ['Minimal latency, no external call'],
         'drawbacks': ['The platform becomes de facto master without governance', 'Silent divergence between flows'],
         'assumptions': ['The scope of use stays limited to this platform']},
        {'id': 'remote-lookup', 'title': 'Remote lookup on every execution', 'entries': ['eip.content-enricher', 'eip.request-reply'],
         'benefits': ['Always up to date'],
         'drawbacks': ['Availability and latency dependency', 'Load on the reference data store'],
         'assumptions': ['The reference data store supports the flow throughput']},
    ],
    'agentic-tooling': [
        {'id': 'read-only-human-gate', 'title': 'Read-only agent, writes through a human gate', 'entries': ['eip.process-manager', 'eip.wire-tap'],
         'benefits': ['No irreversible effect without a human decision', 'Simple audit'],
         'drawbacks': ['Human decision latency', 'The agent does not close the process on its own'],
         'assumptions': ['An approval workflow exists']},
        {'id': 'staged-write', 'title': 'Agent preparing a transaction pending business validation', 'entries': ['eip.process-manager', 'eip.message-store'],
         'benefits': ['Prepared write, reversible before validation', 'Traceable step by step'],
         'drawbacks': ['Staging area to be designed in the target system'],
         'assumptions': ['The target system supports a “pending” state']},
        {'id': 'autonomous-write', 'title': 'Autonomous agent with a write tool', 'entries': ['eip.process-manager'],
         'benefits': ['Full automation'],
         'drawbacks': ['Irreversible effects without authorization', 'Exposure to injection through the data read'],
         'assumptions': ['The organization accepts writes without a human gate']},
    ],
}


# Generated texts: English in the JSON draft; render() translates them through the catalogue.
_DESCRIPTION = 'Candidate derived from style {style}; references: {refs}.'
_DESCRIPTION_RE = re.compile(r'Candidate derived from style (?P<style>\S+); references: (?P<refs>.*)\.')
_UNRATED = 'Ratings to be qualified by the architect; no value is pre-judged favourable'


def check_style(style):
    validate(style, STYLE)
    return style


def load_style(path_or_id):
    """Accept a style id or a path to an integration-style/0.1 document."""
    if isinstance(path_or_id, str) and path_or_id in STYLE_IDS:
        return {'schema': SCHEMA, 'id': path_or_id, 'style': path_or_id, 'interaction': 'unknown',
                'cardinality': 'unknown', 'qos': {'delivery_guarantee': 'unknown', 'ordering': 'unknown'}}
    path = Path(path_or_id)
    if not path.is_file():
        fail('STYLE_UNKNOWN', 'Unknown style id or missing style file: ' + str(path_or_id))
    return check_style(read_json(path))


def alternatives(style, brief, index):
    """Draft design-options/0.1 from the style: sourced candidates, criteria from P0/P1 reference controls."""
    check_style(style)
    controls = index.controls_for_style(style['style'])
    if not controls:
        fail('STYLE_UNKNOWN', 'No reference control for style ' + style['style'])
    criteria = []
    seen = set()
    for control in controls:
        if control['priority'] in ('P0', 'P1') and control['id'] not in seen:
            seen.add(control['id'])
            criteria.append({'id': control['id'].replace('.', '-'), 'description': control['title'] + ' — ' + control['question']})
    candidates = _CANDIDATES[style['style']]
    sources = {}
    options = []
    for candidate in candidates:
        refs = []
        for entry_id in candidate['entries']:
            entry = index.entry(entry_id)
            if entry is None:
                fail('KNOWLEDGE_REFERENCE', 'Candidate cites an unknown knowledge entry: ' + entry_id)
            refs.append(entry_id)
            sources[entry_id] = {'title': entry['title'], 'source_id': entry['source_id'],
                                 'url': entry.get('url') or index.sources[entry['source_id']].get('url'),
                                 'lifecycle': entry.get('lifecycle', 'unknown')}
        options.append({
            'id': candidate['id'], 'title': candidate['title'],
            'description': _DESCRIPTION.format(style=style['style'], refs=', '.join(refs)),
            'benefits': candidate['benefits'], 'drawbacks': candidate['drawbacks'],
            'assumptions': candidate['assumptions'] + [_UNRATED],
            'assessments': [{'criterion_id': c['id'], 'assessment': 'uncertain',
                             'rationale': 'To be qualified: see sources ' + ', '.join(refs)} for c in criteria],
        })
    draft = {'schema': 'design-options/0.1', 'brief_sha256': digest(brief),
             'question': 'Which integration pattern for: ' + brief['objective'],
             'criteria': criteria, 'alternatives': options, 'proposed_option': None,
             'consequences': ['Each candidate requires the reference controls of its style to be qualified.'],
             'revisit_when': ['Change of interaction, cardinality, delivery guarantee or boundary.']}
    return {'schema': 'design-options-draft/0.1', 'style': style, 'options': draft, 'sources': sources,
            'assurance': 'SOURCED_CANDIDATES_UNRATED', 'human_approval': 'NOT_RECORDED',
            'knowledge_manifest': index.manifest()}


def _tr_description(text, style_id):
    """Translate a description generated by alternatives(); a hand-edited one is shown as is."""
    match = _DESCRIPTION_RE.fullmatch(text)
    if match and match.group('style') == style_id:
        return tr(_DESCRIPTION).format(style=match.group('style'), refs=match.group('refs'))
    return text


def render(draft):
    style = draft['style']
    lines = ['# ' + tr('IAF — Candidate alternatives derived from the style'), '', scope_notice(), '',
             tr('Style: `{style}`; interaction: {interaction}; cardinality: {cardinality}; '
                'guarantee: {guarantee}; ordering: {ordering}.').format(
                 style=style['style'], interaction=style['interaction'], cardinality=style['cardinality'],
                 guarantee=style['qos']['delivery_guarantee'], ordering=style['qos']['ordering']), '',
             tr('**No candidate is preferred.** All ratings are `uncertain`; benefits and drawbacks are sourced '
                'paraphrases, to be weighed against the need.'), '',
             '## ' + tr('Criteria (P0/P1 reference controls)'), '']
    for c in draft['options']['criteria']:
        lines.append(f"- `{c['id']}` — {c['description']}")
    lines += ['', '## ' + tr('Candidates'), '']
    for o in draft['options']['alternatives']:
        lines += [f"### {o['id']} — {tr(o['title'])}", _tr_description(o['description'], style['style']),
                  tr('Benefits: {items}').format(items='; '.join(tr(x) for x in o['benefits'])),
                  tr('Drawbacks: {items}').format(items='; '.join(tr(x) for x in o['drawbacks'])),
                  tr('Assumptions: {items}').format(items='; '.join(tr(x) for x in o['assumptions'])), '']
    lines += ['## ' + tr('Cited sources'), '']
    for eid, s in sorted(draft['sources'].items()):
        lines.append(f"- `{eid}` — {s['title']} ({s['source_id']}, {s['lifecycle']}) {s['url'] or ''}")
    return '\n'.join(lines) + '\n'
