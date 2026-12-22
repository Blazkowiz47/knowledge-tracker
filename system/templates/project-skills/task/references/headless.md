# Headless Section Placement

Use the installed `@ticktick/ticktick-cli` and its existing authentication. The
0.1.14 command flags create tasks and list/create sections, but do not set task
`columnId`. The helper loads `dist/lib/api.js` from that installed package and
uses its `getApi()`, `getColumns`, `createColumn`, `getTask`, and `updateTask`.
It neither reads token files itself nor installs/patches the package. A changed
package interface fails safely. Source: [official CLI package](https://www.npmjs.com/package/@ticktick/ticktick-cli).

Invoke the helper relative to this skill's own directory, from either agent
surface. Pass JSON through the capture directory (`memory/tasks/` in projects;
`wiki/tasks/captures/` for KB capture). Use argument arrays.

1. Write a route JSON object with `list_id`, `workstream`, and optional verified
   `section_id` from the capture/integration/KB ledger. Run:

   ```sh
   node <skill-directory>/scripts/ticktick_sections.mjs ensure-section <route.json>
   ```

   Save the returned `section_id` and `section_name` to the capture. Exit 0 with
   `state: ready` confirms a unique live section. Duplicates/uncertainty leave
   publication pending; do not issue another create blindly.
2. Create the action with ordinary `ticktick task create --project <list-id>
   --title <title> --content <content> --json`, adding only user-requested fields.
   Omit `--parent-id`. Save its ID immediately. Preserve the initial task's etag
   and columnId; fetch it once with `ticktick task get ... --json` if needed.
3. Write placement JSON with `list_id`, `workstream`, `section_id`, `task_id`,
   `capture_id`, `initial_etag`, and `initial_column_id` (empty when unsectioned).
   Run:

   ```sh
   node <skill-directory>/scripts/ticktick_sections.mjs place-task <placement.json>
   ```

   It only sets the newly created task's columnId, checks the capture marker,
   and refuses to overwrite a changed etag/placement or a completed task. It
   verifies the resulting task via the same CLI client. Exit 0 with
   `state: published` verifies placement; otherwise retain the known task ID as
   `verification_pending`. Do not repeat task creation.

These are internal publishing helpers, not additional user commands. Keep the
capture and daily note as the durable record. Temporary JSON inputs may be
removed after their IDs/results have been saved there.

For a standalone KB task, both JSON inputs use `scope: standalone`, omit
`workstream`, and verify the area's Miscellaneous section ID. The helper creates
Miscellaneous only when absent and requires `Scope: standalone` in the capture
source block. Project routes omit scope or use `scope: project` with their slug.
