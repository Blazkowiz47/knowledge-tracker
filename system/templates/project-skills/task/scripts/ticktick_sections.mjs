import { accessSync, readFileSync, realpathSync } from 'node:fs';
import { delimiter, dirname, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { execFileSync } from 'node:child_process';

const objectId = /^[a-f0-9]{24}$/;
const slug = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const uuid = /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i;

function requireValue(condition, reason) {
  if (!condition) throw new Error(reason);
}

function route(input) {
  requireValue(objectId.test(input.list_id ?? ''), 'invalid_list_id');
  requireValue(['project', 'standalone'].includes(input.scope ?? 'project'), 'invalid_scope');
  requireValue(input.scope === 'standalone' ? !input.workstream :
    slug.test(input.workstream ?? ''), 'invalid_workstream');
  requireValue(!input.section_id || objectId.test(input.section_id), 'invalid_section_id');
}

function sectionName(input) {
  return input.scope === 'standalone' ? 'Miscellaneous' : input.workstream;
}

function chooseSection(columns, input) {
  requireValue(Array.isArray(columns), 'incomplete_section_inventory');
  requireValue(columns.every(c => c && objectId.test(c.id ?? '') &&
    (!c.projectId || c.projectId === input.list_id)), 'invalid_section_inventory');
  const named = columns.filter(c => c.name === sectionName(input));
  requireValue(named.length <= 1, 'duplicate_project_sections');
  const recorded = columns.find(c => c.id === input.section_id);
  requireValue(!recorded || !named.length || recorded.id === named[0].id,
    'conflicting_project_sections');
  return recorded ?? named[0];
}

function sectionResult(column, created = false) {
  return { state: 'ready', section_id: column.id, section_name: column.name, created };
}

export async function ensureSection(api, input) {
  route(input);
  let existing = chooseSection(await api.getColumns(input.list_id), input);
  if (existing) return sectionResult(existing);
  // Narrow the check/create window; TickTick does not enforce unique names.
  existing = chooseSection(await api.getColumns(input.list_id), input);
  if (existing) return sectionResult(existing);
  let created;
  try {
    created = await api.createColumn(input.list_id, { name: sectionName(input) });
  } catch {
    // A timeout may have created the section. Reconcile once, never blind retry.
    const recovered = chooseSection(await api.getColumns(input.list_id), input);
    requireValue(recovered, 'section_creation_uncertain');
    return sectionResult(recovered);
  }
  const verified = chooseSection(await api.getColumns(input.list_id), input);
  requireValue(verified, 'section_creation_unverified');
  requireValue(!created?.id || created.id === verified.id, 'section_creation_conflict');
  return sectionResult(verified, true);
}

export async function placeTask(api, input) {
  route(input);
  requireValue(objectId.test(input.section_id ?? ''), 'missing_section_id');
  requireValue(objectId.test(input.task_id ?? ''), 'invalid_task_id');
  requireValue(uuid.test(input.capture_id ?? ''), 'invalid_capture_id');
  const section = chooseSection(await api.getColumns(input.list_id), input);
  requireValue(section?.id === input.section_id, 'target_section_unavailable');
  const marker = `<!-- BEGIN KB TASK ${input.capture_id} -->`;
  const identityLine = input.scope === 'standalone'
    ? 'Scope: standalone' : `Workstream: ${input.workstream}`;
  const verifyIdentity = task => {
    requireValue(task?.id === input.task_id && task.projectId === input.list_id,
      'task_destination_changed');
    requireValue(task.content?.includes(marker) &&
      task.content.split(/\r?\n/).includes(identityLine),
    'task_capture_marker_mismatch');
    requireValue(!task.parentId, 'task_has_parent');
    requireValue(task.status === 0, 'task_no_longer_active');
  };
  let task = await api.getTask(input.list_id, input.task_id);
  verifyIdentity(task);
  if (task.columnId !== input.section_id) {
    requireValue(input.initial_etag && task.etag === input.initial_etag,
      'task_changed_before_placement');
    requireValue(Object.hasOwn(input, 'initial_column_id') &&
      (task.columnId ?? '') === (input.initial_column_id ?? ''),
    'task_placement_changed');
    await api.updateTask(input.task_id, {
      id: input.task_id, projectId: input.list_id,
      columnId: input.section_id, etag: task.etag,
    });
    task = await api.getTask(input.list_id, input.task_id);
    verifyIdentity(task);
    requireValue(task.columnId === input.section_id, 'task_placement_unverified');
  }
  return { state: 'published', task_id: task.id, section_id: task.columnId,
    url: `https://ticktick.com/webapp/#p/${input.list_id}/tasks/${task.id}` };
}

function officialPackageRoot() {
  for (const directory of (process.env.PATH ?? '').split(delimiter)) {
    if (!directory) continue;
    for (const binary of ['ticktick', 'ticktick-cli']) {
      try {
        let parent = dirname(realpathSync(join(directory, binary)));
        for (let depth = 0; depth < 5; depth++, parent = dirname(parent)) {
          try {
            const pkg = JSON.parse(readFileSync(join(parent, 'package.json'), 'utf8'));
            if (pkg.name === '@ticktick/ticktick-cli') return parent;
          } catch { /* Continue looking for the installed official package. */ }
        }
      } catch { /* This PATH entry has no matching binary. */ }
    }
  }
  try {
    const root = execFileSync('npm', ['root', '-g'], {
      encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], timeout: 10000,
    }).trim();
    const candidate = join(root, '@ticktick', 'ticktick-cli');
    const pkg = JSON.parse(readFileSync(join(candidate, 'package.json'), 'utf8'));
    if (pkg.name === '@ticktick/ticktick-cli') return candidate;
  } catch { /* No usable global official CLI installation. */ }
  throw new Error('official_ticktick_cli_not_found');
}

async function installedApi() {
  const root = officialPackageRoot();
  const file = join(root, 'dist', 'lib', 'api.js');
  accessSync(file);
  const client = await import(pathToFileURL(file).href);
  requireValue(typeof client.getApi === 'function', 'incompatible_ticktick_cli');
  const api = await client.getApi();
  requireValue(['getColumns', 'createColumn', 'getTask', 'updateTask']
    .every(name => typeof api[name] === 'function'), 'incompatible_ticktick_cli');
  return api;
}

async function main() {
  const [operation, file, ...extra] = process.argv.slice(2);
  if (!['ensure-section', 'place-task'].includes(operation) || !file || extra.length) {
    console.error('Usage: node ticktick_sections.mjs <ensure-section|place-task> <input.json>');
    process.exitCode = 2;
    return;
  }
  try {
    const input = JSON.parse(readFileSync(resolve(file), 'utf8'));
    route(input);
    const api = await installedApi();
    const result = operation === 'ensure-section'
      ? await ensureSection(api, input) : await placeTask(api, input);
    console.log(JSON.stringify(result));
  } catch (error) {
    // Do not echo API bodies, tokens, or user content in error output.
    const reason = /^[a-z_]+$/.test(error.message ?? '')
      ? error.message : 'cli_operation_failed';
    console.log(JSON.stringify({
      state: operation === 'place-task' ? 'verification_pending' : 'pending', reason,
    }));
    process.exitCode = 1;
  }
}

if (process.argv[1] && pathToFileURL(resolve(process.argv[1])).href === import.meta.url) {
  await main();
}
