# Order integration — design summary

Orders flow from the web shop to the ERP over HTTPS.
The **acknowledgement** is synchronous and returned within *2 seconds*.

## Error handling

Failed deliveries are retried 3 times, then parked in the `orders.dlq` queue.
See the [runbook](https://example.invalid/runbook) for the parking procedure.

![Target diagram](diagram.png)

## Interface catalogue

| ID | Source | Target | Protocol |
|----|--------|--------|----------|
| IF-01 | web shop | ERP | HTTPS |
| IF-02 | ERP | warehouse | SFTP |

```json
{"order_id": "A-1", "amount": 12.5}
```

Setext heading
--------------

The warehouse confirms each shipment with an event.
