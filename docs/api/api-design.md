# E.D.I.T.H. — API Design

Base path `/api/v1`. WebSockets under `/ws/v1`. Health endpoints sit outside the versioned
prefix because orchestrators should not have to track API versions.

## 1. Conventions

| Concern | Rule |
| --- | --- |
| Versioning | Path-based (`/api/v1`). Breaking changes bump the prefix; additive changes do not |
| Content type | `application/json` |
| Correlation | `X-Correlation-ID` accepted on request, always returned on response |
| Errors | One envelope for every failure (below) |
| Pagination | Cursor-based: `?limit=&cursor=`, response carries `next_cursor` |
| Filtering | Explicit query parameters per resource; no generic query language |
| Timestamps | RFC 3339, UTC |
| Identifiers | UUIDs |

Internal infrastructure details (driver names, hostnames, stack traces, SQL) never appear
in a response body.

### Error envelope

```json
{
  "error": {
    "code": "resource_not_found",
    "message": "Conversation not found",
    "correlation_id": "4f2a0c3e-...",
    "details": {}
  }
}
```

`code` is a stable machine-readable string, defined by the `EdithError` hierarchy in
`src/edith/core/errors.py`. Clients branch on `code`, never on `message`.

| Code | HTTP | Meaning |
| --- | --- | --- |
| `validation_error` | 422 | Request failed schema validation |
| `authentication_required` | 401 | Missing or invalid credentials (Phase 2) |
| `permission_denied` | 403 | Authenticated but not authorized (Phase 2) |
| `resource_not_found` | 404 | Resource absent, or not visible to this tenant |
| `conflict` | 409 | State precondition failed |
| `rate_limited` | 429 | Quota exceeded (Phase 2) |
| `dependency_unavailable` | 503 | A required dependency is unreachable |
| `internal_error` | 500 | Unexpected failure; details are in the logs |

A resource that exists in another tenant returns `resource_not_found`, not
`permission_denied`. Distinguishing them would confirm the resource exists.

## 2. Implemented today (Phase 1)

| Method | Path | Description |
| --- | --- | --- |
| GET | `/health/live` | Liveness. Touches no dependency. Always 200 if the process is responsive |
| GET | `/health/ready` | Readiness. Probes PostgreSQL and Redis with timeouts. 200 when all healthy, 503 otherwise |
| GET | `/api/v1/meta` | Application name, version, environment, API version. No secrets |
| GET | `/docs`, `/redoc`, `/openapi.json` | Interactive documentation (disabled in production) |

### `GET /health/ready`

```json
{
  "status": "ready",
  "checks": [
    { "name": "postgresql", "healthy": true, "latency_ms": 1.84, "error": null },
    { "name": "redis", "healthy": true, "latency_ms": 0.42, "error": null }
  ]
}
```

When a check fails the response is `503` with `"status": "not_ready"` and the failing
check's `error` set to a short, non-sensitive reason.

## 3. Planned surface

Designed, not implemented. Listed so later phases build against a stable contract.

### Authentication (Phase 2)

| Method | Path |
| --- | --- |
| POST | `/api/v1/auth/register` |
| POST | `/api/v1/auth/login` |
| POST | `/api/v1/auth/refresh` |
| POST | `/api/v1/auth/logout` |

Access tokens are short-lived bearer JWTs. Refresh tokens rotate on every use; reuse of a
consumed refresh token revokes the entire token family.

### Devices (Phase 3)

| Method | Path |
| --- | --- |
| POST | `/api/v1/devices/register` |
| POST | `/api/v1/devices/pair` |
| GET | `/api/v1/devices` |
| GET | `/api/v1/devices/{device_id}` |
| GET | `/api/v1/devices/{device_id}/status` |
| DELETE | `/api/v1/devices/{device_id}` |

`DELETE` revokes credentials and terminates any live session immediately.

### Conversations (Phase 7)

| Method | Path |
| --- | --- |
| POST | `/api/v1/conversations` |
| GET | `/api/v1/conversations` |
| GET | `/api/v1/conversations/{conversation_id}` |
| POST | `/api/v1/conversations/{conversation_id}/messages` |
| GET | `/api/v1/conversations/{conversation_id}/messages` |

### Tasks (Phase 4)

| Method | Path |
| --- | --- |
| POST | `/api/v1/tasks` |
| GET | `/api/v1/tasks` |
| GET | `/api/v1/tasks/{task_id}` |
| POST | `/api/v1/tasks/{task_id}/approve` |
| POST | `/api/v1/tasks/{task_id}/reject` |
| POST | `/api/v1/tasks/{task_id}/cancel` |

`POST /tasks` returns `202 Accepted` with a task identifier. It never blocks on execution.
Progress is consumed over the task event WebSocket or by polling `GET /tasks/{id}`.

### Projects (Phase 4)

`POST /api/v1/projects`, `GET /api/v1/projects`, `GET /api/v1/projects/{project_id}`.

### Knowledge (Phase 8)

| Method | Path |
| --- | --- |
| POST | `/api/v1/knowledge/upload-url` |
| POST | `/api/v1/knowledge/search` |
| GET | `/api/v1/knowledge/documents` |
| GET | `/api/v1/knowledge/documents/{document_id}` |

Uploads go directly to object storage through a presigned URL; bytes never transit the API.

### Tools (Phase 6)

`GET /api/v1/tools`, `GET /api/v1/tools/{tool_name}`. Returns the tool's schema, risk level
and approval policy — the registry is introspectable so clients can render approval prompts.

### Audit (Phase 2)

`GET /api/v1/audit-logs`, filtered and paginated, scoped to the caller's tenant.

### WebSockets

| Path | Principal | Purpose | Phase |
| --- | --- | --- | --- |
| `/ws/v1/devices/{device_id}` | Device credential only | Command dispatch and result streaming | 3 |
| `/ws/v1/tasks/{task_id}/events` | User token | Task progress events | 4 |
| `/ws/v1/conversations/{conversation_id}/stream` | User token | Streamed assistant responses | 7 |

The device socket accepts only device principals. A user access token is rejected there,
and a device credential is rejected everywhere else.

## 4. OpenAPI

The schema is generated from Pydantic models and served at `/openapi.json`. Documentation
UIs are disabled when `APP_ENV=production`. Response models are declared on every route so
the published schema matches reality rather than describing `dict`.
