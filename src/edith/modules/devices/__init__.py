"""Devices: registration, pairing, credentials, sessions and capabilities.

**Phase 3.** Not yet implemented.

Owns: ``devices``, ``device_sessions``, ``device_credentials``, ``device_capabilities``,
pairing codes, credential rotation and revocation, and presence tracking.

Boundary: the device principal is distinct from the user principal. A user access token is
never valid for a device connection, and a device credential is never valid on user-facing
endpoints. See ``docs/lld/device-communication.md``.
"""
