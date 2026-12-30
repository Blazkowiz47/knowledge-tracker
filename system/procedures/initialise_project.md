# Initialise or align project memory

Follow AGENTS.md and maintain_daily_log.md. The initializer is a written procedure,
not an executable script. Required input is a project path. Infer conservative
name/slug/domain defaults from user context; resolve the canonical node through
nodes.yaml, asking only if unresolved. Use the project work date. Record its IANA timezone in layout.json, defaulting to UTC when unspecified.

## Inspect and preserve

Confirm the directory exists. Read AGENTS.md, CLAUDE.md, README and existing memory;
inspect Git root/branch/HEAD/status/staged state if present. Preserve all unique
instructions. Conflicting or ambiguous instruction merges require user input.
Allowed project edits: marked AGENTS memory block, CLAUDE import, memory/, and
.agents/skills/ plus .claude/skills/. Never edit source/config/data/output or
stage/commit/push the external project. Do not initialize Git implicitly.

## Select layout

- New project: use version 2 under progressive_memory.md, creating index.md,
  layout.json and the initial active/<node>/{index.md,journal.md,record.json}.
  Use project-memory-index.md and progressive templates. Create memory/references, active/<node>/work,
  memory/integrations and memory/tasks only when needed. Record supplied context and initialization.
- Existing version 2: validate and fill missing infrastructure without overwriting
  knowledge. Use the full remember lifecycle bundle and check duplicate identities.
- Existing unmarked/legacy memory: preserve notes/, index/devices/runs/learnings/
  decisions, scratch/index and integrations/index. Fill missing files from the
  existing legacy templates (project-memory-index-legacy.md for the overview). Do not migrate unless the user explicitly requests it.
- Requested migration: follow progressive_memory.md with snapshot/hash checks.

## Agent surfaces

Create/replace only the marked block using agents-memory-block.md, preserving all
content outside its markers. Ensure exactly one block. CLAUDE.md must be a regular
file whose first nonempty line is @AGENTS.md; preserve unique complementary Claude
instructions below it. Replace only an AGENTS symlink; ambiguous other symlinks or
conflicts need review. Do not duplicate the full AGENTS text.

Install remember, recall, scratch, organise-scratch and check-initialisation
from system/templates/project-skills/ on BOTH surfaces. Install complete bundles,
including all remember references and scripts. Compare each existing file byte-for-byte against
current and Git-history canonical template versions; refresh exact template copies,
install absent files and preserve/report customized files. If custom entrypoints
conflict with new bundles, report manual alignment instead of overwriting them.
Remove legacy direct-name skills or memory/commands only if exact historical
copies are fully replaced by the consolidated skills. Preserve custom fallback.

The five memory skills are the entire required set. Never install, refresh or
remove a `task` skill during initialization or checks. If one already exists,
leave its files, policies, captures and receipts intact. Its absence is normal.
Preserve existing integrations and their local policies. Setup never enables
providers, authenticates clients or publishes tasks. Missing adapters do not
block memory setup.

## Register and summarize

Use one canonical workstream slug per project. In projects.yaml set workstream
to wiki/workstreams/<slug>/index.md, set sync to true for a participating
project and map each canonical node in paths to its absolute checkout path.
Use indented mappings as shown in wiki/getting-started.md and preserve
existing sync opt-outs. Add nodes
only with user-supplied stable identity. New workstreams use the five workstream
templates (index, learnings, decisions, runs, logs); project memory layout does not
change the KB's derived workstream layout. Frontmatter: workstream, state (default
next), last_activity, review_after. Domain/category
must not be inferred from the node. Reuse existing workstream lifecycle state.

Keep the Context Card compact: status, domain/tags, path, memory creation/alignment,
node, latest result, blocker and next action. Add a portfolio row in the appropriate
state section and a dated workstream log; structured siblings stay empty until real
findings exist. Record meaningful setup in today's KB log and its month index.

## Verify and publish

Check layout-specific files, five complete skill bundles on both surfaces, exactly one
AGENTS block, regular CLAUDE import, registry/path, five workstream pages and links.
For v2 verify summaries, stable identities, migration checks and read-only scan.
Confirm project HEAD/index remain unchanged. Run KB git status, stage only current
KB changes, commit and push only to a configured private destination as described in AGENTS.md. Report failures clearly and
leave project changes unstaged/uncommitted. Preserve unrelated KB edits.

## Optional project commitments

Install the full remember bundle, including the commitments reference and Python
helper, on both surfaces. Update the marked block from its template and preserve
unique content. Never create or enable a commitment policy as part of ordinary
initialization. For an explicitly enabled v2 project follow [the opt-in procedure](commitments.md).
Validate project identity, local policies and matching read-only context from
both installations. Report unavailable integrations without blocking alignment.
No real event writes, snapshot publication or board edits during this check.
