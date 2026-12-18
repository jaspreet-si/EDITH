"""Security: the deterministic policy engine and audit trail.

**Phase 2** (authorization, audit) and **Phase 6** (tool policy). Not yet implemented.

Owns: the permission registry, RBAC and ABAC evaluation, the tool execution policy engine,
and ``audit_logs``.

Boundary: this module contains no model calls, and never will. It takes a principal, a
tenant, a device, a tool and validated arguments, and returns an allow / deny /
approval-required decision with a reason. A model asserting that an operation is safe has
no effect on that decision. Audit entries are written on the deny path as well as the
allow path. See ``docs/security/authorization-model.md``.
"""
