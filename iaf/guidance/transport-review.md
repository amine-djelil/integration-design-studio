# Procedure transport-review version 1

Use to examine a delivery contract and its failure modes.

1. Identify producer, consumer, broker, acknowledgement and business effect.
2. Examine the cases successful write/lost response, redelivery, ordering, duplicate and
   unknown result. Do not equate event_id with business identity.
3. Identify the owner of idempotency and the evidence of its behaviour.
4. Distinguish transient errors from rejections. Apply the declared policies of the
   context, without turning demonstration rules into a universal standard.
5. Assess the justification of batching, timeouts and reconciliation.
6. Produce findings through an existing assisted rule; quote the sources of the
   dossier, prompt_version `transport-review/1`. Do not modify the runtime.

Output: uncertainties and observations for arbitration, without certifying an actual delivery.
