"""Bounded domain modules.

Each subpackage owns one area of the domain: its entities, repository interfaces, services
and (from Phase 2) its SQLAlchemy models. Modules are reached through their public
interface and never by importing another module's internals.

Rules that apply to every module here:

* No imports of FastAPI, Celery, or an AI provider SDK. Infrastructure is reached through
  ports; adapters live in ``apps/`` or in an explicitly named adapter submodule.
* A module may depend on :mod:`edith.core` and on sibling modules' public interfaces.
* Circular dependencies between modules are not permitted. If two modules need each other,
  the shared concept belongs in :mod:`edith.core` or in a third module.

Modules that have not reached their phase yet exist as empty packages with a stated
contract. An empty package with a documented boundary is honest; a package full of stub
classes that pretend to be a feature is not.

See ``docs/architecture/component-architecture.md`` for the full ownership map.
"""
