"""Approvals: human-in-the-loop gating.

**Phase 6.** Not yet implemented.

Owns: ``approvals`` — who approved, exactly what was approved (tool, argument digest,
device, task), when, and how long the decision stays valid.

Boundary: approvals are specific and do not generalize. Approving one push does not
approve the next one. A rejection is a normal terminal outcome, not an error.
"""
