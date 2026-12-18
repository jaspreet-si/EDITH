# Tests

```bash
pytest -m "not integration"   # no services required
pytest                        # full suite; needs PostgreSQL and Redis
pytest --cov                  # with coverage
```

| Suite | Scope | Services | Status |
| --- | --- | --- | --- |
| `unit/` | Pure logic and the HTTP surface with stubbed dependencies | None | Active |
| `integration/` | Real PostgreSQL and Redis through the application | PostgreSQL, Redis | Active |
| `contract/` | Device protocol and event schema compatibility | — | Phase 3 |
| `security/` | Tenant isolation, principal confusion, approval enforcement | PostgreSQL | Phase 2 |
| `performance/` | Latency and throughput budgets | Full stack | Phase 10 |
| `e2e/` | Instruction to execution result, end to end | Full stack + desktop agent | Phase 4 |

## Conventions

- Integration tests are marked `integration` and skip themselves when their services are
  unreachable, so a unit-only run reports skips rather than a wall of connection errors
  that look like real failures.
- `tests/conftest.py::build_settings` passes `_env_file=None`, so a developer's local
  `.env` cannot change what the suite asserts.
- Security properties are asserted deterministically. An LLM-based judge may measure
  quality in the evaluation module; it is never the arbiter of whether authorization works.
- A test name states the behaviour being protected, not the function being called.
