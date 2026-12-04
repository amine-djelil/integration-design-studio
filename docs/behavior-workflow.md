[Version française](behavior-workflow.fr.md)

# Describe expected errors, timeouts and guarantees

Version 0.5.0. The guide produces a versioned candidate behaviour with its
failure branches. The assumptions remain independent of the platform
and subject to the common review engine.

## Try it with one command

Python 3.10 or later, from the extracted root, with no installation and no key:

```bash
python -m iaf behavior-demo --output ../essai-comportements
```

The folder must be new. Read RESULTATS.md, guided/project/DESIGN.md,
state-graph.json and traces/*.json. Eleven scenarios illustrate nominal, rejection,
persistence, bounded retries and reconciliation outcomes. Five further invariants
concern budget, revisions, replay, bundle and absence of automatic decision.

The events are synthetic and labelled by the scenario. No ERP,
broker or platform call, payload validation or latency measurement is executed.
The words persisted, matching_record and confirmed_no_effect are not facts
that the program would have established on a real system.

## Complete the guided need

The guide command produces behavior-answers.json and behavior-questions.json in addition
to the business questionnaire. Leave null whatever remains unknown. The guide generates
behavior.json when the design is proposed, then retains it in the evidence.
pending_questions and pending_behavior_questions remain distinct; their sum
appears in total_pending_questions.

```bash
python -m iaf guide --file examples/guided/intake.json --answers examples/guided/answers.json --behavior-answers examples/behavior/answers.json --classification synthetic --output ../mon-design
```

These answers are for teaching purposes. For a real project, fill in the files produced
by its own guide and keep the appropriate classification. Do not modify
intake_sha256: it binds the answers to the objective. The guide then computes the
fingerprints of the need and of the contracts. The behaviour supplement is filled in
in the file; it is not yet integrated into the terminal prompts.

| Declaration | Meaning |
|---|---|
| timeout_ms | Maximum proposed budget per attempt |
| max_attempts | Maximum total number of deliveries, first attempt included |
| retry_delay_ms | Fixed proposed delay between attempts, unnecessary for a single attempt |
| correlation_key and owner | Identity linking request, processing and result, with owner |
| reconciliation_owner and strategy | Owner and means of distinguishing success, conflict, confirmed absence of effect and unknown result |
| success_definition | Business acceptance signal, distinct from a transport receipt |
| receipt_boundary | Acceptance receipt to the producer, not consumer offset commit |
| durability_mechanism | Proposed persistence for the asynchronous pattern |

The engine checks presence and certain consistencies. A filled-in declaration
does not become a guarantee: human review and evidence remain necessary.
Missing required fields cannot be accepted as mere questions.

## Acknowledgement and business result

The patterns are limited: receipt after persistence for durable-async, after business
success for request-response. Other protocols may be valid but
require another model. After an asynchronous receipt, a business rejection may still
occur. After a lost synchronous response, reconciliation may establish the
success of the scenario without the client having received its response.

## Attempts and timeout

The control computes the declared sub-budget:

```text
max_attempts × timeout_ms + (max_attempts − 1) × retry_delay_ms
```

A sub-budget greater than the end-to-end timeout blocks this plan, which does not assume
a global cut-off interrupting the attempts. Revise the budgets or describe
another protocol. A PASS remains arithmetic: validation, mapping, queue waiting,
other calls and reconciliation are not measured. It does not prove the SLA.

A temporary error does not mean that nothing was written. The synthetic event
temporary_failure_no_effect may use the retry budget; response_lost and
temporary_failure_unknown_effect go through RECONCILE. No HTTP 4xx or 5xx
is classified automatically. The system’s contract must specify its semantics.

A mere “not found” result is not accepted. confirmed_no_effect represents
a confirmed absence of effect, to be qualified and proven outside simulation. A conflict
or inconclusive result leads to HOLD.

## Trace and revise

```bash
python -m iaf behavior-trace --behavior ../essai-comportements/guided/behavior.json --events ../essai-comportements/traces/lost_response_unknown-input.json --output ../trace-rejouee.json
```

A trace contains schema behavior-trace/0.1, behavior_sha256 and events. A trace
from another version, an impossible sequence, an event after a terminal state or
more than one thousand events are refused. An incomplete sequence remains pending.
declared_retry_wait_ms adds up the declared delays without waiting or measuring.

The design and design-revise commands also accept --behavior. The invoke step
and the fingerprint of the need must match. A change produces a new
review; the old sources remain intact. A platform change may
retain the behaviour and the need, while requiring an implementation review.

## Limits and compatibility

The model covers one delivery and its surrounding phases. Not yet saga,
parallel fan-out, compensation, exponential backoff, coordinated multi-writes,
complete notification or consumer offset commit. No payload validation
by XSD/JSON Schema and no proof of real business identity is executed.

The old briefs/profiles/options remain usable without behaviour; no
additional operational coverage is then claimed. The new guide
attaches it by default. Documents and proposals move to 0.3; old documents
and Runs require their old executor for strict replay. No silent migration:
since 1.19.2 (ADR-032), reading accepts a more recent executor that recomputes the
result identically and otherwise reports `CHANGED_UNDER_CURRENT_ENGINE`; replay creates a
new explicit revision.
