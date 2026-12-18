"""Notifications: user-facing delivery.

**Phase 6.** Not yet implemented.

Owns: notification records and the delivery channel port (in-app, email, push), used
chiefly for approval requests and terminal task outcomes.

Boundary: notification content is a projection of durable records. A missed notification
never loses information, because the underlying task events remain queryable.
"""
