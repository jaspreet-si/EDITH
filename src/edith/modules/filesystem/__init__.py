"""Filesystem: scope rules and file operation semantics.

**Phase 4.** Not yet implemented.

Owns: the definition of allowed and denied filesystem scopes, path normalization and
traversal defence, and the domain meaning of read, create, update, move, rename, delete
and search operations.

Boundary: this module defines the rules; the desktop agent enforces them locally and the
policy engine enforces them before dispatch. Sensitive locations (credential stores, key
material, browser profiles, password databases) are denied by default even inside an
otherwise allowed scope.
"""
