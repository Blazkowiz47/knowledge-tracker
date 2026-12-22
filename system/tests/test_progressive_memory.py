import importlib.util
import json
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest

SOURCE = Path(__file__).resolve().parents[1] / 'templates/project-skills/remember/scripts/memory.py'
spec = importlib.util.spec_from_file_location('memory_lifecycle', SOURCE)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)


class MemoryLifecycle(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / 'memory'; self.root.mkdir()
        m.put(self.root / 'layout.json', {'version': 2, 'project': 'example'})
        self.token = m.acquire(self.root, 'test-recorder')

    def tearDown(self):
        self.temp.cleanup()

    def start(self, date='2026-11-05', node='laptop'):
        return m.rollover(self.root, node, date, self.token)

    def test_lock_contention_and_wrong_owner(self):
        with self.assertRaises(FileExistsError): m.acquire(self.root, 'second')
        with self.assertRaises(ValueError): m.release(self.root, 'wrong')
        self.assertTrue((self.root / '.write-lock').is_dir())

    def test_rollover_preserves_history_identity_and_work(self):
        self.start(); active = self.root / 'active/laptop'
        (active / 'journal.md').write_bytes(b'# Change\nReason and evidence\n')
        (active / 'work').mkdir(); (active / 'work/review.md').write_text('R1 unresolved')
        before = m.records(self.root)[0]
        m.rollover(self.root, 'laptop', '2026-11-08', self.token, 'Change checked; R1 open.', 'Check R1.')
        old = next(x for x in m.records(self.root) if x['work_date'] == '2026-11-05')
        for key in ['record_id', 'source', 'source_hash']: self.assertEqual(before[key], old[key])
        self.assertEqual(Path(old['current_path']).read_bytes(), b'# Change\nReason and evidence\n')
        self.assertEqual((self.root/'history/2026-11-05-laptop/work/review.md').read_text(), 'R1 unresolved')
        self.assertFalse((self.root/'history/2026-11-06-laptop').exists())
        self.assertIn('Check R1.', (active/'index.md').read_text())

    def test_same_day_idempotence_and_backwards_refusal(self):
        self.start(); before = m.records(self.root)
        self.assertEqual(self.start(), 'already current'); self.assertEqual(before, m.records(self.root))
        with self.assertRaises(ValueError): self.start('2026-11-04')

    def test_no_unfinalized_or_overwritten_archive(self):
        self.start()
        with self.assertRaises(ValueError): self.start('2026-11-06')
        archive = self.root/'history/2026-11-05-laptop'; archive.mkdir(parents=True)
        (archive/'proof').write_text('preserve')
        with self.assertRaises(ValueError):
            m.rollover(self.root, 'laptop', '2026-11-06', self.token, 'Summary', 'Next')
        self.assertEqual((archive/'proof').read_text(), 'preserve')

    def test_migration_and_duplicate_detection(self):
        note = self.root/'notes/2026-11-01-laptop.md'; note.parent.mkdir()
        note.write_text('Original daily record\n'); before = m.records(self.root)[0]
        archive = self.root/'history/2026-11-01-laptop'; archive.mkdir(parents=True)
        note.rename(archive/'journal.md')
        m.put(archive/'record.json', {'record_id':'stable', 'project':'example','work_date':'2026-11-01',
              'node':'laptop','logical_source':'memory/notes/2026-11-01-laptop.md'})
        after = m.records(self.root)[0]
        self.assertEqual(before['source'], after['source']); self.assertEqual(before['source_hash'],after['source_hash'])
        note.write_text('Duplicate')
        with self.assertRaises(ValueError): m.records(self.root)
        note.write_text('<!-- memory-redirect: ../history/2026-11-01-laptop/journal.md -->\n')
        self.assertEqual(len(m.records(self.root)),1)
        note.write_text('<!-- memory-redirect: ../layout.json -->\n')
        with self.assertRaises(ValueError): m.records(self.root)

    def test_multiple_legacy_sources_in_one_day(self):
        bundle = self.root/'history/2026-05-31-laptop'
        (bundle/'sources').mkdir(parents=True)
        sources = []
        for name in ['laptop-alias', 'laptop-alias-topic']:
            logical = 'memory/notes/2026-05-31-' + name + '.md'
            (bundle/'sources'/Path(logical).name).write_text(name)
            sources.append({'logical_source':logical, 'path':'sources/'+Path(logical).name,
                            'record_id':name})
        m.put(bundle/'record.json', {'record_id':'bundle','project':'example',
              'work_date':'2026-05-31','node':'laptop','sources':sources})
        records = m.records(self.root)
        self.assertEqual(len(records),2)
        self.assertEqual({x['logical_source'] for x in records}, {x['logical_source'] for x in sources})
        self.assertTrue(all(x['node']=='laptop' for x in records))
        sources[1]['path'] = '../../layout.json'
        m.put(bundle/'record.json', {'record_id':'bundle','project':'example',
              'work_date':'2026-05-31','node':'laptop','sources':sources})
        with self.assertRaises(ValueError): m.records(self.root)

    def test_scan_refuses_active_writer(self):
        self.start()
        result = subprocess.run([sys.executable, str(SOURCE), '--memory', str(self.root),
                                 'scan'], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('retry discovery', result.stderr)
        m.release(self.root, self.token)
        result = subprocess.run([sys.executable, str(SOURCE), '--memory', str(self.root),
                                 'scan'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(len(json.loads(result.stdout)), 1)

    def test_moved_checkout_keeps_ledger_source_through_rollover(self):
        self.start(node='compute')
        record = self.root/'active/compute/record.json'
        value = m.read(record)
        value['original_source'] = '/old/checkout/' + value['logical_source']
        m.put(record, value)
        before = m.records(self.root)[0]
        self.assertEqual(before['source'], value['original_source'])
        m.rollover(self.root, 'compute', '2026-11-06', self.token, 'Done.', 'Continue.')
        old = next(r for r in m.records(self.root) if r['work_date'] == '2026-11-05')
        self.assertEqual(old['source'], before['source'])
        self.assertEqual(old['source_hash'], before['source_hash'])

    def test_windows_ledger_source_and_mismatched_identity(self):
        self.start(node='workstation')
        record = self.root/'active/workstation/record.json'
        value = m.read(record)
        value['original_source'] = 'E:/Projects/example/' + value['logical_source']
        m.put(record, value)
        self.assertEqual(m.records(self.root)[0]['source'], value['original_source'])
        value['original_source'] = '/old/checkout/memory/notes/2026-11-04-workstation.md'
        m.put(record, value)
        with self.assertRaises(ValueError): m.records(self.root)

    def test_legacy_relative_original_source_metadata(self):
        self.start()
        record = self.root/'active/laptop/record.json'
        value = m.read(record)
        value['original_source'] = value['logical_source']
        m.put(record, value)
        self.assertEqual(m.records(self.root)[0]['source'],
                         (self.root.parent/value['logical_source']).as_posix())

    def test_native_source_uses_portable_separators(self):
        self.start(node='second-laptop')
        source = m.records(self.root)[0]['source']
        self.assertEqual(source, self.root.parent.as_posix() +
                         '/memory/notes/2026-11-05-second-laptop.md')
        self.assertNotIn('\\', source)

    def test_separate_nodes(self):
        self.start(); self.start(node='compute'); self.assertEqual(len(m.records(self.root)),2)

    def test_resume_after_archive_rename(self):
        self.start(); active = self.root/'active/laptop'
        # Emulate interrupted transaction after archive rename, before installing next.
        archive = self.root/'history/2026-11-05-laptop'; archive.parent.mkdir()
        active.rename(archive)
        prepared = self.root/'.next-laptop'; prepared.mkdir()
        (prepared/'index.md').write_text('Prepared handoff')
        (prepared/'journal.md').write_text('New day')
        m.put(prepared/'record.json', {'record_id':'next','project':'example','work_date':'2026-11-06',
              'node':'laptop','logical_source':'memory/notes/2026-11-06-laptop.md'})
        m.put(self.root/'.rollover-laptop.json', {'date':'2026-11-06',
              'archive':'history/2026-11-05-laptop','summary':'Done'})
        self.start('2026-11-06')
        self.assertEqual((active/'index.md').read_text(),'Prepared handoff')
        self.assertTrue((archive/'journal.md').exists())
        self.assertEqual(len(m.records(self.root)),2)

if __name__ == '__main__': unittest.main()
