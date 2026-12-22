# Command: /ingest

## Project memory discovery

Follow `system/procedures/progressive_memory.md` before applying legacy daily-note examples below. For version 2, run the trusted template helper's read-only `scan`, read journals at `current_path` and keep the logical source and journal hash in the ledger. A move to history alone creates no new work. Never roll over external memory during sync or review. Skip private commitment payloads during synthesis.

Internal direct-ingestion primitive. Normal synchronization should use `/sync`.

Ingest missing, changed, or date-scoped project memory notes into the knowledge base.

## Steps

1. Follow `system/procedures/maintain_daily_log.md`.
2. Follow `system/procedures/ingest_project_day.md`.
3. If the user did not name a date, use global changed-source mode: scan registered project paths, compare source notes with `system/sync/ingestion-ledger.yaml`, and ingest missing or changed notes into shared KB synthesis.
4. If the user named a date, use date-scoped mode for that date and the requested project scope.
5. Keep project repositories read-only while ingesting.
6. If summarisation cannot be completed safely, follow the fallback rules in `system/procedures/automated_project_ingest.md` instead of writing a low-confidence summary.
7. Append meaningful ingestion, refresh, or attention-requiring deferred detail to human logs; record no-op audits in operational status.
8. Commit and push knowledge-base changes only.

For non-primary multi-device publishing, use `/device-sync` instead of `/ingest`. For the coordinator merge of staged device outputs, use `/aggregate-sync`.
