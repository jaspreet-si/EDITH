# `desktop_agent` — local runtime

**Phase 3.** Not implemented. This directory is a placeholder so the boundary is visible
in the tree; there is no runnable code here yet.

## What it will be

A Python process that runs on the user's own computer, connects **outbound** over WSS to
the EDITH API, and executes authorized operations locally.

The outbound-only rule is the central design constraint. The agent never listens on a
port and is never dialed into. That makes it reachable behind NAT without any port
forwarding, and it means revoking a device takes effect the moment the backend closes the
socket.

## Planned structure

| Package | Responsibility |
| --- | --- |
| `connection/` | Outbound WebSocket, heartbeat, exponential-backoff reconnect with jitter |
| `communication/` | Versioned command/result frames, acknowledgements, result streaming |
| `device/` | Device identity, credential storage and rotation, capability reporting |
| `filesystem/` | Scoped file operations, filename and content search, change monitoring |
| `terminal/` | Sandboxed command execution with streaming output, timeouts and cancellation |
| `process/` | Process listing, inspection and lifecycle |
| `applications/` | Installed application discovery and launching |
| `indexing/` | Local scanning, content hashing, change detection, local search index |
| `integrations/` | Git, GitHub CLI and editor adapters |
| `permissions/` | Local enforcement of the scopes granted by the backend |
| `sandbox/` | Isolation for untrusted commands and repositories |

## Non-negotiable properties

1. Outbound connections only. No listening socket.
2. Authorization is checked locally as well as on the backend. A compromised backend must
   not translate into unrestricted execution on a user's machine.
3. No unrestricted root execution.
4. Deny-by-default outside configured scopes; sensitive paths (credential stores, key
   material, browser profiles, password databases) denied even within an allowed scope.
5. Commands are idempotent by key, because delivery is at-least-once and a reconnect can
   redeliver.

Design detail: [`docs/lld/device-communication.md`](../../docs/lld/device-communication.md).
