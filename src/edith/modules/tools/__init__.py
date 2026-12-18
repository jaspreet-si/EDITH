"""Tools: the central registry of executable capabilities.

**Phase 6.** Not yet implemented.

Owns: ``tools``, ``tool_permissions``, ``tool_execution_logs``. Every registry entry
declares its name, description, input and output schemas, required permissions, risk
level, execution timeout, tenant and device requirements, idempotency characteristics and
approval policy.

Boundary: the registry is metadata plus dispatch. Authorization lives in
:mod:`edith.modules.security`; execution lives in :mod:`edith.modules.execution` and the
desktop agent. Tool inputs are schema-validated before execution, never passed through as
free-form strings.
"""
