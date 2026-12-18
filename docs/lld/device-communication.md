# E.D.I.T.H. — Device Communication

> **Ownership:** Phase 3. This document records the design decided in Phase 1 so the
> protocol is not invented ad hoc when implementation starts.

## 1. Connectivity model

The desktop agent connects **outbound** to the backend over WSS and keeps the connection
open. It never listens on a port and is never dialed into.

This is the single most important property of the design. An inbound model would require
every user to expose a service on their personal machine, which is both operationally
impossible behind NAT and a severe security liability. Outbound-only means the user's
machine is reachable exactly as long as the agent chooses to stay connected, and a
revocation takes effect the moment the backend closes the socket.

## 2. Identity and pairing

```mermaid
sequenceDiagram
  participant U as User_authenticated_client
  participant API as API
  participant D as DesktopAgent

  U->>API: POST /devices/register {name, platform}
  API-->>U: device_id + short_lived_pairing_code
  U->>D: enters pairing code locally
  D->>API: POST /devices/pair {pairing_code, public_key_or_csr}
  API->>API: validate code, bind device to user and tenant
  API-->>D: short_lived_device_credential
  D->>D: store credential with restrictive file permissions
```

- Pairing codes are short-lived, single-use, and rate-limited.
- Device credentials are short-lived and rotated well before expiry while the connection is
  live, so a leaked credential has a narrow window.
- Credentials are stored hashed server-side with an expiry and a revocation timestamp.
- The device principal is a distinct principal type. A user access token is rejected on the
  device socket; a device credential is rejected on user endpoints. Negative tests cover both.

## 3. Session lifecycle

```mermaid
stateDiagram-v2
  [*] --> Connecting
  Connecting --> Authenticating: socket open
  Authenticating --> Registering: credential verified
  Authenticating --> [*]: rejected
  Registering --> Ready: capabilities accepted
  Ready --> Ready: heartbeat
  Ready --> Draining: shutdown requested
  Ready --> Reconnecting: network loss
  Reconnecting --> Connecting: backoff elapsed
  Draining --> [*]: in-flight work finished
```

- **Heartbeat** at a fixed interval; the backend refreshes a Redis presence key with a TTL
  of a small multiple of that interval. Expiry marks the device offline without a sweeper job.
- **Reconnect** uses exponential backoff with jitter and a ceiling. Uncoordinated retries
  from many agents after a backend restart would otherwise arrive as a thundering herd.
- **Graceful shutdown** drains in-flight commands, reports their outcome, then closes.
- A `DeviceSession` row is created on connect and closed on disconnect, giving an auditable
  connection history independent of Redis.

## 4. Capability registration

On connect the agent declares what it can actually do: available capability names and
versions, platform details, and the filesystem scopes it has been granted locally. The
backend stores these and the planner consults them, so a plan cannot propose an operation
the target device does not support.

## 5. Frame protocol

Every frame is JSON with a versioned envelope:

```json
{
  "v": 1,
  "type": "command",
  "id": "frame-uuid",
  "correlation_id": "...",
  "task_id": "...",
  "payload": { }
}
```

| Type | Direction | Purpose |
| --- | --- | --- |
| `hello` | agent to backend | Identity and capability registration |
| `heartbeat` | agent to backend | Liveness |
| `command` | backend to agent | A single authorized step to execute |
| `ack` | agent to backend | Command received and accepted |
| `progress` | agent to backend | Streamed stdout/stderr and status |
| `result` | agent to backend | Terminal outcome with exit code |
| `cancel` | backend to agent | Cancel a specific in-flight command |
| `error` | either | Protocol or execution error with a stable code |

Rules:

- Every command carries an idempotency key. Redelivery after a reconnect must not run the
  work twice, so the agent keeps a short-lived ledger of completed command IDs.
- Commands are explicitly acknowledged. An unacknowledged command is retried by the
  backend, which is why idempotency is mandatory rather than advisory.
- Progress frames are bounded in size and rate; large output is truncated with a marker and
  the full log is retained locally and uploaded only on request.
- The envelope is versioned so the backend can support agents that have not yet updated.

## 6. Authorization boundary

The backend sends only steps that the policy engine has already authorized. The agent
performs its own independent local checks anyway — scope validation, denied-path checks,
execution policy — because a compromised backend must not translate into unrestricted
execution on a user's machine. Authorization is checked on both sides of the boundary.

## 7. Failure handling

| Failure | Behavior |
| --- | --- |
| Device offline when a step is dispatched | Task waits, bounded by its execution deadline, then moves to `NEEDS_INTERVENTION` |
| Connection drops mid-command | Agent finishes or aborts per command policy; on reconnect it reports outcomes for known command IDs |
| Backend restarts | Agents reconnect with backoff; sessions are re-established and presence is rebuilt |
| Credential expires mid-session | Rotation happens before expiry; a failed rotation closes the session cleanly |
| Device revoked | Backend closes the socket immediately and rejects reconnection |
