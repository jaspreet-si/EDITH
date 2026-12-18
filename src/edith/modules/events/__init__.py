"""Events: schemas, the transactional outbox and delivery ports.

**Phase 6.** Not yet implemented.

Owns: ``outbox_events``, ``processed_events``, versioned event schemas
(``device.registered``, ``task.created``, ``task.completed``, ``document.indexing.started``
and the rest), and the publisher/consumer ports.

Boundary: a domain write and its outbox event share one transaction, so there is no window
where a change exists without its announcement. Delivery is at-least-once — never
exactly-once — so consumers are idempotent and record what they have processed. The broker
is reached through a port, which is what keeps a future Kafka or Redpanda swap contained.
"""
