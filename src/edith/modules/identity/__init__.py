"""Identity: users, credentials and authentication sessions.

**Phase 2.** Not yet implemented.

Owns: ``users``, ``auth_sessions``, password hashing (Argon2id), access token issuance,
refresh token rotation with reuse detection, and logout.

Boundary: this module answers "who is calling". It does not answer "what may they do" —
that belongs to :mod:`edith.modules.tenancy` (roles) and
:mod:`edith.modules.security` (policy). Password hashes and token material never leave
this module.
"""
