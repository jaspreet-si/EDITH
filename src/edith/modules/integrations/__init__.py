"""Integrations: the adapter registry for external tools.

**Phase 5.** Not yet implemented.

Owns: ``integrations``, ``integration_credentials``, and adapters for the Git CLI, the
GitHub API, the GitHub CLI, Claude Code, Cursor and VS Code.

Boundary: each adapter declares the capabilities it actually supports rather than assuming
every editor exposes a public API for every operation. Credentials are referenced by name,
resolved by host code, encrypted at rest, and never exposed to a model.
"""
