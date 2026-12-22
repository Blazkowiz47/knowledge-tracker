# Command: /initialise-project

Initialize project-local memory and register its knowledge-base workstream.

## Input

- Required target project path.
- Optional name, domain, tags, workstream slug, node, and seed context.

## Workflow

1. Follow `system/procedures/maintain_daily_log.md` before writing the initialization record.
2. Follow `system/procedures/initialise_project.md`, including installing the complete `remember` lifecycle and `task` bundles on each agent surface and refreshing exact historical-template files. Preserve existing customized files; installation does not require TickTick access or create remote sections/tasks.
3. Register the node/path in `system/registry/nodes.yaml` and `system/registry/projects.yaml` when needed.
4. Leave the target project repository unstaged, uncommitted, and unpushed.
5. Only commit and push KB changes to an explicitly configured private destination.
