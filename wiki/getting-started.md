# Getting Started

Use this vault as a scaffold for your own tracker.

## First Setup

1. Rename the repository or vault if you want a personal name.
2. Add the device and coordinator to `system/registry/nodes.yaml`, then set `KB_NODE_NAME` to that canonical slug.
3. Run `/day start` to generate the first daily brief.
4. Add the first project with `/initialise-project`; this updates `system/registry/projects.yaml`.
5. Use `/capture` for notes whose destination may or may not be clear.

## Connect a project

Choose a stable lowercase name for this computer. Replace the empty registry in `system/registry/nodes.yaml` with your own values. For a single computer the structure looks like this.

```yaml
version: 1
coordinator: work-laptop
nodes:
  work-laptop:
    role: coordinator
    aliases: []
```

From the vault folder set `KB_ROOT` to its absolute path and `KB_NODE_NAME` to the registered name. Open Codex or Claude Code in the vault and run `/initialise-project /absolute/path/to/project`. This creates a workstream in the vault and project memory in the external checkout. An existing legacy layout stays intact unless you explicitly request migration.

Check `system/registry/projects.yaml`. Each project has a stable slug and a mapping of node names to absolute paths. The following illustrates the shape, with no need to register a second project when you add another machine.

```yaml
version: 1
projects:
  example:
    workstream: wiki/workstreams/example/index.md
    sync: true
    paths:
      work-laptop: /absolute/path/to/project
```

Use the project's IANA time zone in `memory/layout.json`. New journals start under `memory/active/<node>/`. After rollover the journal moves into `memory/history/<date>-<node>/` with its summary, drafts and stable identity. Only point Git sync at your own private repository.

## Daily Loop

1. Run `/sync`, then `/day start`.
2. Work in project repositories and keep project-specific detail in project `memory/`.
3. Use `/capture` for meaningful knowledge during the day.
4. Use `/review` when focus or workstream lifecycle needs attention.
5. Run `/day close` for inbox cleanup, synthesis, and carry-forward.

## What Belongs Here

- Cross-project synthesis.
- Workstream context cards.
- Decisions and reusable learnings.
- Daily, monthly, and yearly summaries.
- Links to evidence stored elsewhere.

## What Does Not Belong Here

- Secrets, credentials, tokens, or private keys.
- Raw datasets or bulky experiment output.
- Full transcripts, giant logs, or generated artifacts.
- Private project details that should stay in the project repository.
