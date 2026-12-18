"""E.D.I.T.H. — shared domain package.

This package holds everything that is not tied to a single deployable runtime: the
cross-cutting primitives in :mod:`edith.core` and the bounded domain modules in
:mod:`edith.modules`.

Nothing in this package may import FastAPI, Celery, or a provider SDK. Infrastructure is
reached through ports defined here and implemented by adapters in ``apps/``.
"""

__version__ = "0.1.0"
