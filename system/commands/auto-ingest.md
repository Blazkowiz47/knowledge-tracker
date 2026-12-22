# Command: /auto-ingest

## Project memory discovery

Follow `system/procedures/progressive_memory.md` before applying legacy daily-note examples below. For version 2, run the trusted template helper's read-only `scan`, read journals at `current_path` and keep the logical source and journal hash in the ledger. A move to history alone creates no new work. Never roll over external memory during sync or review. Skip private commitment payloads during synthesis.

Internal unattended-ingestion primitive selected by automation policy.

Detect changed project memory notes and ingest them safely.

## Steps

1. Follow `system/procedures/maintain_daily_log.md`.
2. Follow `system/procedures/automated_project_ingest.md`.
3. Keep project repositories read-only while detecting and ingesting notes.
4. If summarisation changes meaningful knowledge, update workstreams, work-date summaries, the ledger, and current human log.
5. If summarisation cannot run because of model, rate, quota, weekly-limit, or network failure, do not fabricate a summary and do not mark sources as ingested.
6. Record deferred sources in `system/sync/pending-ingestions.yaml` with enough metadata to retry later.
7. Update operational status for changed, no-op, and failed runs; do not log a successful no-op.
8. Commit and push knowledge-base changes only.
