# 16. Using a message broker

General guidance; no broker client is included.

## Kafka

Disable auto-commit. Process, then commit the offset only when `safe_to_ack`. Offsets are not identity: a re-published event gets a new offset, so build the key from the payload.

## RabbitMQ

Use manual acknowledgements. On `retry`, reject with a delayed retry queue rather than immediate requeue, which spins.

## Shape of the loop

```python
for message in source:
    result = processor.process(to_envelope(message))
    if result.safe_to_ack:
        message.ack()
    else:
        schedule_redelivery(message)
```

Producer-side idempotence features reduce some duplicates within the broker. Your consumer still needs its own guard for effects outside it.
