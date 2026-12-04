# Week 4 additions

This patch adds:

- `POST /books/import`: set-based in-request ISBN deduplication and batched database lookups.
- `GET /health`: checks `SELECT 1` and returns the current cache size.
- JSON request logs with method, path, status code, and elapsed milliseconds.
- `tests/test_batch_import.py`: 600-record import test (520 unique + 80 duplicates) and health check test.
- `.github/workflows/ci.yml`: GitHub Actions test workflow.
- `DEPLOY.md`: local setup, runtime configuration, deployment and CI instructions.

The import endpoint is admin-only, matching the existing `/books` create permission. `BookCreate.total_copies` uses its model default when omitted from import JSON.
