import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, writeFileSync, symlinkSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import { ensureSection, placeTask } from '../templates/project-skills/task/scripts/ticktick_sections.mjs';

const list = '000000000000000000000001';
const section = '000000000000000000000002';
const other = '000000000000000000000003';
const taskId = '000000000000000000000004';
const captureId = '00000000-0000-4000-8000-000000000001';
const workstream = 'example-project';
const route = { list_id: list, workstream };
const column = { id: section, projectId: list, name: workstream };

test('standalone KB captures reuse or create Miscellaneous without a fake workstream', async () => {
  let columns = [], creates = 0;
  const misc = { ...column, name: 'Miscellaneous' };
  const api = {
    getColumns: async () => columns,
    createColumn: async (projectId, body) => {
      assert.equal(projectId, list);
      assert.deepEqual(body, { name: 'Miscellaneous' });
      creates++;
      columns = [misc];
      return misc;
    },
  };
  const input = { list_id: list, scope: 'standalone' };
  assert.equal((await ensureSection(api, input)).section_id, section);
  assert.equal((await ensureSection(api, input)).section_id, section);
  assert.equal(creates, 1);
  await assert.rejects(ensureSection(api, { ...input, workstream }), /invalid_workstream/);
  await assert.rejects(ensureSection(api, { ...input, scope: 'other' }), /invalid_scope/);
});

test('a verified renamed section is reused without a create', async () => {
  const api = { getColumns: async () => [{ ...column, name: 'Renamed by user' }] };
  assert.deepEqual(await ensureSection(api, { ...route, section_id: section }), {
    state: 'ready', section_id: section, section_name: 'Renamed by user', created: false,
  });
});

test('missing sections are created once and verified by the server ID', async () => {
  let columns = [], creates = 0;
  const api = {
    getColumns: async () => columns,
    createColumn: async (projectId, body) => {
      assert.equal(projectId, list);
      assert.deepEqual(body, { name: workstream });
      creates++;
      columns = [column];
      return column;
    },
  };
  const first = await ensureSection(api, route);
  const second = await ensureSection(api, route);
  assert.equal(first.section_id, section);
  assert.equal(second.section_id, section);
  assert.equal(creates, 1);
});

test('a section created by another device between reads is reused', async () => {
  let reads = 0;
  const api = { getColumns: async () => ++reads === 1 ? [] : [column] };
  assert.equal((await ensureSection(api, route)).section_id, section);
});

test('a timed-out create is recovered by inventory without another create', async () => {
  let columns = [], creates = 0;
  const api = {
    getColumns: async () => columns,
    createColumn: async () => { creates++; columns = [column]; throw new Error('timeout'); },
  };
  assert.equal((await ensureSection(api, route)).section_id, section);
  assert.equal(creates, 1);
});

test('uncertain section creation without a verified match stops after one attempt', async () => {
  let creates = 0;
  const api = { getColumns: async () => [], createColumn: async () => {
    creates++; throw new Error('timeout');
  } };
  await assert.rejects(ensureSection(api, route), /section_creation_uncertain/);
  assert.equal(creates, 1);
});

test('duplicate or conflicting sections defer without a write', async () => {
  const duplicate = { getColumns: async () => [column, { ...column, id: other }] };
  await assert.rejects(ensureSection(duplicate, route), /duplicate_project_sections/);
  const conflicting = { getColumns: async () => [column, {
    ...column, id: other, name: 'Renamed section',
  }] };
  await assert.rejects(ensureSection(conflicting, { ...route, section_id: other }),
    /conflicting_project_sections/);
});

test('a simultaneous first-use race is detected after creation', async () => {
  let reads = 0, creates = 0;
  const api = {
    getColumns: async () => ++reads < 3 ? [] : [column, { ...column, id: other }],
    createColumn: async () => { creates++; return column; },
  };
  await assert.rejects(ensureSection(api, route), /duplicate_project_sections/);
  assert.equal(creates, 1);
});

function taskFixture(overrides = {}) {
  let task = {
    id: taskId, projectId: list, status: 0, etag: 'initial', columnId: '',
    title: 'Run a sweep', priority: 3, dueDate: '2026-10-20',
    content: `Run after current\n<!-- BEGIN KB TASK ${captureId} -->\nWorkstream: ${workstream}\n<!-- END KB TASK ${captureId} -->`,
    ...overrides,
  };
  const updates = [];
  return {
    updates,
    api: {
      getColumns: async () => [column],
      getTask: async () => ({ ...task }),
      updateTask: async (id, body) => {
        assert.equal(id, taskId);
        updates.push(body);
        task = { ...task, ...body };
        return task;
      },
    },
  };
}

const placement = { ...route, section_id: section, task_id: taskId,
  capture_id: captureId, initial_etag: 'initial', initial_column_id: '' };

test('placement updates only the new task section and verifies it', async () => {
  const fixture = taskFixture();
  const result = await placeTask(fixture.api, placement);
  assert.equal(result.state, 'published');
  assert.equal(result.section_id, section);
  assert.deepEqual(fixture.updates, [{ id: taskId, projectId: list,
    columnId: section, etag: 'initial' }]);
  const task = await fixture.api.getTask();
  assert.equal(task.title, 'Run a sweep');
  assert.equal(task.priority, 3);
  assert.equal(task.dueDate, '2026-10-20');
});

test('an already placed task is verified without another update', async () => {
  const fixture = taskFixture({ columnId: section, etag: 'user-edited' });
  assert.equal((await placeTask(fixture.api, placement)).state, 'published');
  assert.equal(fixture.updates.length, 0);
});

test('standalone placement requires its scope marker and preserves source content', async () => {
  const content = `Review scratch\n<!-- BEGIN KB TASK ${captureId} -->\nScope: standalone\nSource note: wiki/scratch/example.md\n<!-- END KB TASK ${captureId} -->`;
  const fixture = taskFixture({ content });
  fixture.api.getColumns = async () => [{ ...column, name: 'Miscellaneous' }];
  const input = { ...placement, scope: 'standalone' };
  delete input.workstream;
  assert.equal((await placeTask(fixture.api, input)).state, 'published');
  assert.equal((await fixture.api.getTask()).content, content);
  const unrelated = taskFixture();
  unrelated.api.getColumns = fixture.api.getColumns;
  await assert.rejects(placeTask(unrelated.api, input), /task_capture_marker_mismatch/);
  assert.equal(unrelated.updates.length, 0);
});

test('changed, moved, completed, parented, or unrelated tasks are preserved', async () => {
  for (const [changes, error] of [
    [{ etag: 'user-edited' }, /task_changed_before_placement/],
    [{ columnId: other }, /task_placement_changed/],
    [{ status: 2 }, /task_no_longer_active/],
    [{ parentId: other }, /task_has_parent/],
    [{ content: 'Different task' }, /task_capture_marker_mismatch/],
    [{ projectId: other }, /task_destination_changed/],
  ]) {
    const fixture = taskFixture(changes);
    await assert.rejects(placeTask(fixture.api, placement), error);
    assert.equal(fixture.updates.length, 0);
  }
});

test('a backend that ignores columnId never produces a false success', async () => {
  const fixture = taskFixture();
  fixture.api.updateTask = async () => {};
  await assert.rejects(placeTask(fixture.api, placement), /task_placement_unverified/);
});

test('the executable uses the installed CLI client and fails safely on interface changes', () => {
  const directory = mkdtempSync(join(tmpdir(), 'kb-ticktick-client-'));
  try {
    const packageRoot = join(directory, 'official-cli');
    const lib = join(packageRoot, 'dist', 'lib');
    const bin = join(directory, 'bin');
    mkdirSync(lib, { recursive: true });
    mkdirSync(bin);
    writeFileSync(join(packageRoot, 'package.json'), JSON.stringify({
      name: '@ticktick/ticktick-cli', version: '0.1.14', type: 'module',
    }));
    writeFileSync(join(packageRoot, 'dist', 'index.js'), 'throw new Error("Do not execute CLI entrypoint");');
    symlinkSync(join(packageRoot, 'dist', 'index.js'), join(bin, 'ticktick'));
    const apiFile = join(lib, 'api.js');
    writeFileSync(apiFile, `export async function getApi() { return {
      getColumns: async () => ${JSON.stringify([column])},
      createColumn: async () => { throw new Error('Unexpected create'); },
      getTask: async () => {}, updateTask: async () => {},
    }; }`);
    const inputFile = join(directory, 'route.json');
    writeFileSync(inputFile, JSON.stringify(route));
    const script = fileURLToPath(new URL('../templates/project-skills/task/scripts/ticktick_sections.mjs', import.meta.url));
    const run = () => spawnSync(process.execPath, [script, 'ensure-section', inputFile], {
      encoding: 'utf8', env: { ...process.env, PATH: bin },
    });
    const compatible = run();
    assert.equal(compatible.status, 0, compatible.stderr);
    assert.equal(JSON.parse(compatible.stdout).section_id, section);
    writeFileSync(apiFile, 'export async function getApi() { return {}; }');
    const changed = run();
    assert.equal(changed.status, 1);
    assert.deepEqual(JSON.parse(changed.stdout), {
      state: 'pending', reason: 'incompatible_ticktick_cli',
    });
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
});
