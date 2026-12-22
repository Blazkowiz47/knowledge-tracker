# Progressive memory adoption and migration

Version 2 is the default for new initialization. Existing projects remain legacy
until explicitly migrated; check-initialisation must recognize both layouts.
The portable operational contract is in
`system/templates/project-skills/remember/references/progressive-memory.md`.
Install the complete remember bundle on both agent surfaces, as well as task.

## New projects

Create `memory/index.md` and `memory/layout.json`. Use the registered slug and project time zone (default UTC).

```json
{"version": 2, "project": "example", "timezone": "UTC"}
```

Create the initial
active/<node>/ bundle using the remember helper's lock/rollover/unlock commands.
Each bundle contains index.md, journal.md and record.json. Seed only supplied or
verified context; record initialization in the journal. References and work are
lazy. No mandatory empty decisions, learnings, runs, scratch or integrations.

## Authorized migration

1. Read existing instructions, memory, Git status and staged diff. Record branch,
   HEAD and original file hashes. Do not edit source or stage/commit/push the project.
2. Confirm writers are quiescent. Acquire the memory write lock; preserve custom
   instructions. Back up original memory and instruction/skill files under
   memory/migrations/<migration-id>/snapshot.zip, with a SHA-256 manifest. Backups
   may contain private memory: keep them project-local and do not upload from KB.
3. Move old daily notes to history/<date>-<node>/journal.md, retaining exact bytes.
   Use existing metadata/registry aliases for identity; ambiguous topic-suffixed
   records need explicit mapping, not inferred new nodes or combined identities.
   Add record.json with a UUID, project, work_date, canonical node, logical_source
   equal to the original project-relative daily-note path, and original_source.
   Set original_source to the verified absolute ledger source when a checkout was
   renamed or a note was copied from another node; otherwise use its local absolute
   source. Discovery preserves that identity without accessing the former path.
4. Write a concise evidence-grounded index.md summary for each historical day.
   Preserve failed approaches, proposal/decision distinctions and verification
   limits. Link to the journal. Never invent commits or test outcomes.
5. Move decisions/learnings/runs intact to references/legacy/ initially; move
   devices to references/environment.md. Retain source-to-destination mappings.
   Archive inactive scratch with its status; move live drafts into active work.
   Create the active bundle before moving live drafts into it; do not let a work
   folder appear to the lifecycle helper as a bundle without record.json.
   Preserve enabled integrations and task captures/IDs at their existing locations.
6. Resolve relative links in relocated documents. For immutable originals, add
   narrow compatibility pointers or link maps instead of silently changing evidence.
   References can later be curated by topic once their source coverage is verified.
7. Create today's active bundle and handoff, noting migration rather than pretending
   old work happened today. Refresh overview, marked AGENTS block and both skill
   surfaces; refresh only files matching canonical historical templates exactly.
8. Compare every moved file hash; check links, one bundle per date/node, scan output,
   legacy ledger source/hash equality, and unchanged project HEAD/staged state.
   Release lock. Record migration in KB workstream/log, commit/push KB changes only.

The migration is a written procedure, not an executable initializer. The lifecycle
helper handles routine lock/discovery/rollover only. Never mass-migrate projects
without explicit scope. Restore from the snapshot only after checking for later
work; never overwrite new work as part of rollback.

## Sync contract

Read legacy memory/notes plus v2 active/*/record.json and history/*/record.json.
The remember helper's `scan` outputs logical source, actual current_path, summary
path and journal SHA-256. Existing ledgers keep source=logical absolute original
note path; new optional record_id/current_path fields add provenance. Therefore
an unchanged migrated or archived journal matches the already-ingested hash.
Do not rewrite old ledgers or staging to imply synthesis occurred during migration.
Read current_path for content; summary is a navigation aid, journal is evidence.
Changes to refs/work that matter to synthesis must be recorded in the journal.
If two physical records share a logical identity, stop that source as a conflict.
Do not mark anything ingested solely because it moved. Legacy discovery remains
supported; node aliases/old explicitly mapped topic records retain their identity.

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
