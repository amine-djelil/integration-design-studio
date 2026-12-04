# Prepare the design

Objective: Route an order to an ERP with duplicate protection.

Two candidate options:

| Option | To be qualified |
|---|---|
| Request-response | Immediate result, timeouts, availability, recovery and duplicates |
| Durable asynchronous | Persistence, deferred result, correlation, recovery and operations |

These options do not cover every possible architecture. No automatic choice.

Complete answers.json and behavior-answers.json; leave null whatever remains unknown. Fingerprints are managed by the tool.


## Behaviour to be qualified

- timeout_ms: Declared maximum delay for one delivery attempt, in milliseconds?
- max_attempts: Maximum total number of attempts, first delivery included?
- retry_delay_ms: Declared fixed delay between attempts, in milliseconds?
- correlation_key: Which identity links request, processing and business result?
- correlation_owner: Who guarantees the propagation of this identity?
- reconciliation_owner: Who handles a lost response after a potential write?
- reconciliation_strategy: How are success, confirmed absence of effect, conflict and unknown result distinguished?
- success_definition: Which observable signal means business success, beyond a technical receipt?
- receipt_boundary: When is the acceptance receipt sent to the producer: after_durable_persist or after_business_success? This receipt is not a consumer offset commit.
- durability_mechanism: For the asynchronous option, which mechanism is proposed to persist before acknowledgement?

Proposed design: project/DESIGN.md. Outcome: Blocked.
Quantified requirements are retained; no measurement or approval is created.
