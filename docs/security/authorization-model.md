# E.D.I.T.H. — Authorization Model

> **Ownership:** Phase 2 (identity, RBAC, tenancy) and Phase 6 (tool policy). Designed in
> Phase 1.

## 1. Layers

Authorization is evaluated in four ordered layers. Each is independent; failing any one
denies the request.

```mermaid
flowchart TB
  A[1_Authentication_who_is_calling]
  B[2_Tenant_resolution_which_organization]
  C[3_RBAC_and_ABAC_may_this_principal]
  D[4_Tool_policy_may_this_action_on_this_device_now]
  A --> B --> C --> D
```

Layer 4 exists because this system executes commands. "This user may use the terminal tool"
is not the same question as "this specific command, with these arguments, on this device,
right now, with this risk level". The second question is answered per execution.

## 2. Principals

| Principal | Credential | Scope |
| --- | --- | --- |
| User | Short-lived access token from login | REST API within their tenant and roles |
| Device | Device credential bound to a registered device | Its own WebSocket; receiving commands; reporting results |
| Worker | Internal service identity | Queue consumption, acting within a task's recorded authorization |

A worker does not hold ambient authority. It acts on behalf of the task it is processing,
using the authorization decision that was recorded when the task was created and planned.
This prevents a queued task from gaining privileges its originator never had.

## 3. Tenant resolution

Tenant context is derived **only** from the verified access token. A request body, query
parameter or header claiming an organization is ignored.

- Repositories require a tenant context; there is no accessor that bypasses the predicate.
- PostgreSQL RLS enforces the same boundary one layer down, keyed on a per-session setting.
- A resource that exists in another tenant returns `resource_not_found`, never
  `permission_denied`, so responses do not confirm its existence.

## 4. Roles and permissions

Built-in roles:

| Role | Intent |
| --- | --- |
| Owner | Full control including billing, member management and organization deletion |
| Administrator | Full operational control; manages devices, integrations and approvals |
| Developer | Creates and runs tasks on devices they are granted; uses coding integrations |
| Viewer | Read-only access to conversations, tasks and audit history |

Permissions live in a central registry as `<resource>:<action>` strings (for example
`device:revoke`, `task:approve`, `tool:execute`). Roles map to permission sets. Handlers
and services check permissions by identifier against that registry; permission logic is not
scattered as inline role comparisons through business code, because that is how a role
rename becomes a security bug.

Attribute conditions refine role grants: device ownership, project scope, time windows and
risk thresholds. An ABAC condition can narrow a role's grant; it can never widen it.

## 5. Tool execution policy

Every tool registry entry declares:

| Field | Purpose |
| --- | --- |
| Required permissions | Checked against the principal's effective permission set |
| Risk level | Drives the approval requirement |
| Tenant requirement | Whether a tenant context is mandatory |
| Device requirement | Whether a live, owned, capable device is required |
| Idempotency | Whether automatic retry is permitted |
| Approval policy | Auto, required, or conditional on arguments |
| Timeout | Hard execution deadline |

Risk tiers and their default treatment:

| Tier | Examples | Default |
| --- | --- | --- |
| Read | `list_files`, `read_file`, `git_status`, `git_diff` | Auto-approved |
| Write (local, reversible) | `create_file`, `update_file`, `git_commit` | Auto-approved within scope |
| Destructive | `delete_file`, `move_file`, `stop_process` | Approval required |
| Externally visible | `git_push`, `github_create_pull_request` | Approval required |
| Privileged | Package installation, privilege escalation, credential access | Approval required, narrowly scoped, heavily audited |

The policy engine is deterministic Python. It takes a principal, tenant, device, tool and
validated arguments, and returns an allow/deny/approval-required decision with a reason.
It makes no model calls. A model asserting that an operation is safe has no effect on this
decision.

## 6. Filesystem scopes

Device file access is deny-by-default outside configured scopes. Sensitive locations are
denied even inside an allowed scope: credential stores, SSH and GPG key material, browser
profiles, password databases, cloud credential files and environment files containing
secrets. Scope checks run on both the backend (before dispatch) and the device (before
execution), because a compromised backend must not imply unrestricted local access.

## 7. Approvals

An approval records who approved, what exactly was approved (tool, arguments digest,
device, task), when, and for how long it remains valid. Approvals are specific: approving
one push does not approve the next one. A rejection is a normal terminal outcome.

## 8. Audit

Every privileged action writes an append-only audit entry: principal, tenant, device,
correlation ID, tool, arguments digest (never raw secrets), policy decision with reason,
approval reference and outcome. The audit log is the record that makes autonomous execution
defensible, so it is written on the deny path as well as the allow path.

## 9. Testing

Authorization is verified with deterministic assertions, never by an LLM judge:

- Cross-tenant read and write attempts fail at the repository and endpoint level.
- A user token is rejected on the device socket; a device credential is rejected on user
  endpoints.
- Every destructive and externally-visible tool requires an approval before executing.
- Revocation terminates live sessions immediately.
- A query that omits the tenant predicate is blocked by RLS.
