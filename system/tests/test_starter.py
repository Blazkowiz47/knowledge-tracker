"""Exercise the documented first day from disposable project checkouts."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


TEMPLATES = Path(__file__).resolve().parents[1] / 'templates'
SKILLS = ('remember', 'recall', 'scratch', 'organise-scratch', 'check-initialisation')


class FirstDay(unittest.TestCase):
    def test_task_skill_is_user_owned(self):
        self.assertFalse((TEMPLATES / 'project-skills/task/SKILL.md').exists())
        catalog = (TEMPLATES / 'project-skills/index.md').read_text()
        declared = [line.split('`')[1] for line in catalog.splitlines() if line.startswith('| `')]
        self.assertCountEqual(declared, SKILLS)

    def test_install_both_agent_surfaces_and_roll_over(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder).resolve() / 'an empty checkout'
            root = repo / 'memory'
            root.mkdir(parents=True)
            (root / 'layout.json').write_text(json.dumps(
                dict(version=2, project='example', timezone='UTC')))
            (repo / 'AGENTS.md').write_text((TEMPLATES / 'agents-memory-block.md').read_text())
            (repo / 'CLAUDE.md').write_text('@AGENTS.md\n')
            for surface in ('.agents', '.claude'):
                custom = repo / surface / 'skills/task/SKILL.md'
                custom.parent.mkdir(parents=True)
                custom.write_text('User-defined task workflow.')
                for skill in SKILLS:
                    target = repo / surface / 'skills' / skill
                    shutil.copytree(TEMPLATES / 'project-skills' / skill, target)
                    self.assertTrue((target / 'SKILL.md').is_file())
                self.assertEqual(custom.read_text(), 'User-defined task workflow.')

            def run(surface, *args):
                script = repo / surface / 'skills/remember/scripts/memory.py'
                return subprocess.check_output(
                    [sys.executable, '-B', script, '--memory', root, *args],
                    cwd=repo, text=True).strip()

            def begin(surface, day, *args):
                token = run(surface, 'lock', '--owner', 'test')
                try:
                    run(surface, 'rollover', '--token', token, '--date', day,
                        '--node', 'desktop', *args)
                finally:
                    run(surface, 'unlock', '--token', token)

            begin('.agents', '2025-01-01')
            active = root / 'active/desktop'
            with (active / 'journal.md').open('a') as journal:
                journal.write('Verified starter.\n')
            before, = json.loads(run('.claude', 'scan'))
            summary = repo / 'summary.md'
            summary.write_text('Verified starter.')
            begin('.claude', '2025-01-03', '--summary-file', summary, '--handoff-file', summary)
            after = json.loads(run('.agents', 'scan'))
            self.assertEqual(len(after), 2)
            previous, = [r for r in after if r['source'] == before['source']]
            self.assertEqual(previous['source_hash'], before['source_hash'])
            self.assertEqual(Path(previous['current_path']), root / 'history/2025-01-01-desktop/journal.md')
            self.assertTrue((active / 'record.json').is_file())
            self.assertFalse((root / 'integrations').exists())
