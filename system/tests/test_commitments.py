"""Exercise the installed CLI from both agent trees in a disposable registered checkout."""
import datetime as dt
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from zoneinfo import ZoneInfo

PACK = Path(__file__).resolve().parents[1] / 'templates/project-skills/remember'


class Exchange(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        home = Path(directory.name)
        self.root = home / 'example project'
        self.kb = home / 'test vault'
        self.env = dict(os.environ, HOME=str(home), KB_ROOT=str(self.kb), KB_NODE_NAME='alias',
                        PYTHONDONTWRITEBYTECODE='1')
        self.mem = self.root / 'memory'
        self.active = self.mem / 'active/mac'
        self.view = self.kb / 'wiki/workstreams/example/commitments.md'
        self.board = home / 'Library/Application Support/Bhaan/board.sqlite3'
        self.board.parent.mkdir(parents=True)
        self.today = dt.datetime.now(ZoneInfo('UTC')).date()
        for tree in ('.agents', '.claude'):
            shutil.copytree(PACK, self.root / tree / 'skills/remember')
        self.write(self.mem / 'layout.json', dict(version=2, project='example'))
        self.write(self.mem / 'integrations/bhaan.json',
                   dict(schema=1, project='example', enabled=True, aliases=['Bhaan']))
        self.write(self.kb / 'system/registry/nodes.yaml',
                   'coordinator: mac\nnodes:\n  mac:\n    aliases: [alias]\n')
        self.write(self.kb / 'system/registry/projects.yaml',
                   'projects:\n  example:\n    workstream: wiki/workstreams/example/index.md\n'
                   f'    paths:\n      mac: {self.root}\n')
        self.write(self.view.with_name('index.md'), '# Example')
        self.new_day()
        self.intent = dict(kind='confirmed', title='Send comparison', source='User promise')
        self.evidence = dict(kind='evidence', card_id='a', base_revision=6,
                             fact='Run finished', source='report.md')

    def new_day(self):
        self.write(self.active / 'record.json', dict(project='example', node='mac',
                   work_date=str(self.today), record_id='id-'+str(self.today),
                   logical_source=f'memory/notes/{self.today}-mac.md'))
        self.write(self.active / 'journal.md', '# Journal\n')

    def write(self, path, obj):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(obj if isinstance(obj, str) else json.dumps(obj))

    def call(self, command='context', payload=None, tree='.agents', fail=False):
        p = subprocess.run([sys.executable, tree+'/skills/remember/scripts/commitments.py', command],
                           cwd=self.root, env=self.env, capture_output=True, text=True,
                           input=json.dumps(payload), timeout=10)
        if fail:
            self.assertNotEqual(p.returncode, 0)
            self.assertNotIn('Traceback', p.stderr)
            return p.stderr
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout if command == 'render' else json.loads(p.stdout)

    def seed(self):
        with sqlite3.connect(self.board) as db:
            db.executescript('PRAGMA user_version=1; CREATE TABLE board(singleton,revision);'
                             'INSERT INTO board VALUES(1,12); CREATE TABLE cards(id,revision,position,payload);')
            for key, label, done, example in [('a','BHAAN',False,False),('b','example',True,False),
                                             ('c','example',False,True),('d','unrelated',False,False)]:
                card = dict(title='Run '+key, project=label, done=done, example=example,
                            lane='Waiting', notes='do not disclose')
                db.execute('INSERT INTO cards VALUES(?,6,1,?)', (key, json.dumps(card)))

    def test_live_scoped_read_and_fallback(self):
        self.seed()
        original = self.board.read_bytes()
        result = self.call()
        self.assertEqual(result['source'], 'live')
        self.assertEqual([c['id'] for c in result['board']['open']], ['a'])
        snapshot = self.call('render')
        self.assertNotIn('do not disclose', snapshot)
        self.assertNotIn('Run d', snapshot)
        self.assertEqual(original, self.board.read_bytes())
        self.assertFalse(self.view.exists())
        self.board.unlink()
        self.write(self.view, snapshot)
        result = self.call(tree='.claude')
        self.assertEqual(result['source'], 'snapshot')
        self.assertEqual(result['board']['open'][0]['revision'], 6)
        self.call('record', self.evidence, fail=True)
        self.write(self.view, snapshot.replace(result['board']['generated_at'], '2020-01-01T00:00:00+00:00'))
        self.assertEqual(self.call()['source'], 'historical')
        self.write(self.view, snapshot.replace('example', 'other'))
        self.assertEqual(self.call()['source'], 'unavailable')
        self.assertFalse(self.board.exists())

    def test_confirmation_after_proposal_and_cross_agent_retry(self):
        self.call('record', dict(self.intent, kind='proposal', source='Discussion'))
        self.assertEqual(self.call(tree='.claude')['journal_events'][0]['kind'], 'proposal')
        response = self.call('record', self.intent, tree='.claude')
        self.assertEqual(response['event_id'], self.call('record', self.intent)['event_id'])
        self.call('record', dict(self.intent, title=' SEND comparison ', source='another agent'))
        self.assertEqual([e['kind'] for e in self.call()['journal_events']], ['confirmed'])
        self.assertEqual(len(self.call('events')), 2)
        self.assertFalse((self.mem / 'tasks').exists())

    def test_evidence_only_for_open_live_revision(self):
        self.seed()
        for bad in [dict(self.evidence, base_revision=5),dict(self.evidence, card_id='b'),
                    dict(self.intent, kind='complete'),dict(self.intent, publish=True),
                    dict(self.intent, source='bad\nline')]:
            self.call('record', bad, fail=True)
        self.assertEqual(self.call('record',dict(self.intent,title='Run a'))['result'],'matching card in context')
        self.call('record', self.evidence)
        self.call('record', self.evidence, tree='.claude')
        self.assertEqual(len(self.call('events')), 1)
        self.assertEqual(self.call()['board']['open'][0]['lane'], 'Waiting')

    def test_registry_mismatch_and_stale_event(self):
        self.seed()
        self.call('record', self.intent)
        path = self.active / 'journal.md'
        path.write_text(path.read_text().replace('Send comparison', 'Edited text'))
        self.assertIn('Invalid journal event', self.call('events', fail=True))
        self.write(self.kb / 'system/registry/projects.yaml',
                   'projects:\n  example:\n    paths:\n      mac: /different-checkout\n')
        self.assertIn('checkout', self.call(fail=True))

    def test_snapshot_match_and_blocked_rollover(self):
        self.seed()
        self.write(self.view, self.call('render'))
        self.board.unlink()
        result = self.call('record', dict(self.intent, title='run A'), tree='.claude')
        self.assertEqual(result['card_ids'], ['a'])
        self.assertEqual(self.call('events'), [])
        self.write(self.mem / '.rollover-mac.json', {})
        self.call('record', self.intent, fail=True)
        self.assertFalse((self.mem / '.write-lock').exists())
        self.call(fail=True)

    def test_lock_and_scope(self):
        lock = self.mem/'.write-lock'
        lock.mkdir()
        self.call(fail=True)
        self.call('record', self.intent, fail=True)
        self.assertTrue(lock.is_dir())
        lock.rmdir()
        self.env['KB_NODE_NAME'] = 'unknown'
        self.call(fail=True)
        self.env['KB_NODE_NAME'] = 'mac'
        self.write(self.mem/'integrations/bhaan.json', dict(schema=1, enabled=False, project='example'))
        self.call('record', self.intent, fail=True)
        self.assertEqual((self.active/'journal.md').read_text(), '# Journal\n')

    def test_rollover_keeps_ids_and_refuses_old_day_writes(self):
        self.today -= dt.timedelta(days=1)
        self.new_day()
        self.call('record', self.intent, fail=True)
        self.today += dt.timedelta(days=1)
        self.new_day()
        key = self.call('record', self.intent)['event_id']
        archive = self.mem/'history'/f'{self.today}-mac'
        archive.parent.mkdir()
        self.active.rename(archive)
        self.assertEqual(self.call('events',tree='.claude')[0]['event_id'], key)


if __name__ == '__main__':
    unittest.main()
