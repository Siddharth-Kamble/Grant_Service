# Solution Notes

- **Duplicate grant enforcement**: app-level check + DB partial unique index (`WHERE revoked_at IS NULL`) guards against race conditions via optimistic locking; `IntegrityError` is caught and surfaced as 409.
- **Revoke auth**: `requestor_id` passed as query param (simulates auth middleware); in production this would come from a verified JWT claim.
- **Inactive grants persist**: soft-delete via `revoked_at`; expired grants are never deleted, only filtered at query time.
- **Async stack**: SQLAlchemy 2.0 async + asyncpg throughout; no sync I/O on the event loop.
- **Tests use SQLite in-memory**: avoids Postgres dependency in CI; schema-name prefixes are stripped at fixture setup. Integration tests against real Postgres via Docker are supported via `DATABASE_URL` override.
- **Structured logging**: `structlog` with JSON renderer; every mutating operation emits a log event with key IDs.
- **Tradeoff**: `requestor_id` as query param is not production-safe — replace with JWT/session middleware for real deployments.
