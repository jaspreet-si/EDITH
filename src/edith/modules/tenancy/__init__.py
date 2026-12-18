"""Tenancy: organizations, memberships, roles and tenant context.

**Phase 2.** Not yet implemented.

Owns: ``organizations``, ``memberships``, ``roles``, ``permissions``, and the
``TenantContext`` value object that every tenant-scoped repository call requires.

Boundary: tenant context is derived exclusively from verified credentials. This module
must never construct a context from a request body, query parameter or header.
"""
