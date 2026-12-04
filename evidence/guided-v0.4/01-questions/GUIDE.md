# Prepare the design

Objective: Route an order to an ERP with duplicate protection.

Two candidate options:

| Option | To be qualified |
|---|---|
| Request-response | Immediate result, timeouts, availability, recovery and duplicates |
| Durable asynchronous | Persistence, deferred result, correlation, recovery and operations |

These options do not cover every possible architecture. No automatic choice.

Complete answers.json and behavior-answers.json; leave null whatever remains unknown. Fingerprints are managed by the tool.

- source: Which system emits the data?
- target: Which system must receive it?
- business_object: Which business object and which operation are concerned?
- acceptance: Which observable result confirms business success?
- response_required: Must the requester wait for the business result in the same interaction? (true/false)
- deadline_ms: What maximum end-to-end delay is required, in milliseconds?
- peak_per_minute: What peak of messages per minute must be supported?
- contract: Provide the actual contract: id, version, format and a JSON document containing its specification.
- transformation_required: Is a data transformation needed? (true/false)
- idempotency_owner: Who owns the protection against business duplicates?
- idempotency_mechanism: Which proposed mechanism protects against replay and a lost response?
- idempotency_verification: Which scenario must verify this mechanism and the content conflict?
- preferred_pattern: Which option should be proposed to the review: request-response or durable-async?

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

The detailed design awaits the systems, the business object, the success criterion, a contract and the explicit choice of an option.
