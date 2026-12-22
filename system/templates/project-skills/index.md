# Project Memory Skills

Template pack for project-local Codex and Claude memory skills.

For every initialized project, create the same consolidated skill names under both local skill surfaces:

```text
.agents/skills/<skill>/SKILL.md
.claude/skills/<skill>/SKILL.md
```

Use the matching `system/templates/project-skills/<skill>/SKILL.md` file for both agents.

## Skills

| Skill | Purpose |
|---|---|
| `remember` | Infer and record activity, runs, decisions, learnings, or status changes. |
| `recall` | Retrieve read-only context from local registered project memory or synchronized knowledge-base memory. |
| `task` | Record an explicit follow-up and publish it to the shared TickTick project section, creating the section when absent. |
| `scratch` | Capture an uncertain or in-flight project-local note. |
| `organise-scratch` | Route project-local scratch notes into the right memory files. |
| `check-initialisation` | Verify, align, and migrate the project memory structure. |

Initialization and initialization checks install the complete canonical `task/`
bundle on both agent surfaces, including `references/headless.md` and
`scripts/ticktick_sections.mjs`. Refresh exact historical-template files and
preserve customized files. Installation needs no TickTick access and publishes
nothing externally.

GUI machines use the TickTick plugin for task capture; headless machines use
the official CLI, with its own client/auth used by the section helper for missing
flags. New sections use the canonical workstream slug; live IDs are shared across
devices. If the required adapter is unavailable, keep a pending capture instead
of silently selecting another adapter.

## Legacy Commands

Do not create `memory/commands/` for new projects by default.

During `check-initialisation`, use old direct-name skills and `system/templates/project-commands/` only as legacy comparison material. Remove exact-template legacy copies after the consolidated skills exist. Preserve custom project-specific content and report that manual migration is needed.

## Optional commitments

The remember bundle includes [the protocol](remember/references/commitments.md)
and its helper. The marked directive provides session discovery for Codex and
Claude without adding commands. Installation alone leaves exchange disabled.
No projects are enrolled by default. See [coordinator procedure](../../procedures/commitments.md).
