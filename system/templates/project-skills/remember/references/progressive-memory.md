# Progressive project memory (version 2)

Read `memory/index.md` first. `memory/layout.json` selects version 2; its absence
means the legacy layout. Never migrate another project merely to record activity.

## Read and record

- Read `active/<canonical-node>/index.md` for today's summary and handoff. Read
  topic references and specific journal entries only when needed.
- `active/<node>/journal.md` is the one daily change record. Meaningful changes
  capture what, why, behavior before/after, evidence (commit/files/issue/run),
  validation and limits, and remaining work. Record uncommitted state honestly;
  several commits for one purpose can share an entry. Preserve reversals.
- `index.md` is a provisional summary, not a duplicate journal. Refresh it at
  milestones. Keep purpose, outcomes, reasons, uncertainties and next action brief.
- `references/<topic>.md` holds current understanding, decisions, findings,
  evidence links and open questions. Split only when useful; do not create empty
  decisions/learnings/runs files. `references/legacy/` retains unmapped evidence
  until verified topic references and historical records replace it. Follow the
  project's reference index for current locations; retain migration snapshots.
- Scratch and plan/review work belongs in `active/<node>/work/<topic>/`, created
  lazily. Scratch-only work does not require a journal entry until promoted.
- Integrations and task captures retain `memory/integrations/` and `memory/tasks/`.
  Create optional integrations only when needed. Existing policies/IDs survive.

## Concurrent agents

All participating writers acquire the filesystem lock before a short memory edit:

```sh
python3 <remember-skill>/scripts/memory.py --memory <project>/memory lock --owner <session-id>
```

Save the returned token, re-read the current paths/date after acquiring it, make
the edit, then release using `unlock --token <token>`. Keep the lock outside
`active/`. Do not hold it during research, implementation or waiting for reviews.
An existing lock means wait or report the owner; never time-expire or steal it.
A crashed owner's lock needs explicit recovery after confirming no writer remains.
This is a cooperative local-filesystem protocol, not protection against arbitrary
editors or distributed Git/iCloud races. Synchronize checkouts only when writers
are quiescent; resolve conflicting journals without choosing away either history.

One session owns the journal/summary; other sessions own distinct work files and
handoff findings to the recorder. Ownership and the next actor live in the active
index. A reviewer names the plan revision and content hash (or immutable snapshot).
Use stable objection IDs and explicit accepted/rejected/unresolved responses.
Do not modify a plan while someone reviews it; use a frozen revision if overlapping.
Approval is distinct from implementation. Independent LLMs need an explicit prompt
to reread a handoff; files alone do not wake them or grant execution authority.

Before rollover, all sessions must finish short writes and acknowledge the handoff.
If a reviewer is still working, defer rollover and keep new-day work in its own
owned work file labelled with its actual date; the recorder places that work in
the correct day's journal after rollover. Never silently assign it to yesterday.

## First writable interaction after the day changes

Use the timezone in layout.json, falling back to UTC. A read-only
question does not mutate memory just to advance the calendar.

1. Inspect the active record's date/node and any pending rollover transaction.
2. Finalize the old summary from evidence, preserving uncertainty. Summaries are
   derived; record meaningful knowledge/evidence in the journal before closing.
3. Promote settled conclusions to references. Prepare a short handoff with goal,
   state, next actor/action, uncommitted changes, and archived evidence links.
4. With writers quiescent, acquire the lock and invoke:

```sh
python3 <remember-skill>/scripts/memory.py --memory <project>/memory rollover \
  --node <canonical-node> --date YYYY-MM-DD --token <token> \
  --summary-file <prepared-summary> --handoff-file <prepared-handoff>
```

5. The helper archives the entire bundle to `history/<old-date>-<node>/`, then
   starts the requested day. No empty intervening days. Release the lock.
6. Copy only still-active working documents after rollover, recording `continues`
   with the archived revision/hash. Leave review evidence with the reviewed version.

Use project-root-relative paths in work documents, or stable record IDs, so archive
moves do not break links. Links in active index resolve from `active/<node>/`;
archive has the same depth. Never overwrite an existing archive. An interrupted
rollover retains a transaction and can be retried for the same date. If preparation
failed before a transaction was written, inspect `.next-<node>` rather than deleting
it blindly. No auto-generated summary is claimed by the helper; the agent writes it.

## Identity and discovery

Each bundle has `record.json`: immutable `record_id`, project, work_date, node and
`logical_source` (a stable `memory/notes/YYYY-MM-DD-<node>.md` compatibility key).
Migrated journals retain their original logical source and original bytes.
When a verified ledger uses an older checkout path or another node's path,
`original_source` retains that absolute source (forward slashes for Windows).
Discovery returns it unchanged without reading that historical filesystem path.

`scan` is read-only and returns source (logical absolute path), current_path,
summary_path and SHA-256 of journal bytes. It rejects duplicate identities. Read
current_path, but compare/store source in the existing KB ledger; never hash the
summary or treat rollover as a new source. New journal changes still need synthesis.
Historical filenames with aliases/topic suffixes retain their prior identity;
resolve canonical ownership through registry/record metadata, not guessed suffixes.

Read-only scan refuses an active write lock or pending rollover transaction and
checks journal hashes again before returning. On contention, defer discovery and
retry after handoff; never mark a partial read as published/ingested.

## Historical multi-document days

When several legacy notes explicitly belong to one canonical date/node, preserve
one history bundle with a navigation journal and immutable originals under sources/.
Its record.json has a sources array instead of logical_source; each element carries
record_id, logical_source (original notes path) and path relative to the bundle.
The scanner emits each original independently, preserving source/hash deduplication;
the navigation journal is derived and is not ingested again. Record original node
metadata and the canonical mapping in the migration manifest. This exception is
for historical migrations only: new work uses one active journal per date/node.
Keep an original note when supplied node metadata is ambiguous; never invent a
new node from a topic suffix. Confirm mappings against registered aliases and
existing staging/ledgers, and retain contradictory source metadata as provenance.

Old links may require tiny compatibility pointer files. A notes pointer starts with
`<!-- memory-redirect: ../history/<bundle>/<original-file> -->`. Scan ignores it
only if its logical source matches exactly one migrated record and its target is
that record's current_path; otherwise it fails. Real duplicate journals still fail.
Pointers are navigation only: never append daily work to them. Other legacy paths
may carry read-only redirects to preserve custom instructions and existing docs.
