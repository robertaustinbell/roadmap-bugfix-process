"""evidence/sendback-set/held_out.py: which prompts it reads, and the per-item and per-prompt report."""
import no_agents  # noqa: F401  (first: no agent command from the environment reaches a test)
import importlib.util
import os
import shutil
import subprocess as sp
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, 'evidence', 'sendback-set', 'held_out.py')
spec = importlib.util.spec_from_file_location('held_out', SCRIPT)
H = importlib.util.module_from_spec(spec)
spec.loader.exec_module(H)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        f.write(text)


class Prompts(unittest.TestCase):
    def setUp(self):
        self.kit = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.kit, True)
        write(os.path.join(self.kit, 'agents', 'fixer.md'), 'Why: #2253 came back twice.\n')
        write(os.path.join(self.kit, 'agents', 'reviewer.md'), 'No citation here, only #22531 and #2253x.\n')
        write(os.path.join(self.kit, 'agents', 'methods', 'break-it.md'), 'See #2262.\n')
        write(os.path.join(self.kit, 'agents', 'finders', 'old.md'), 'A v0.3.1 finder, not read: #2262.\n')
        write(os.path.join(self.kit, 'agents', 'notes.txt'), '#2262\n')
        self.old = os.path.join(self.kit, 'evidence', 'briefs')

    def test_reads_the_v09_prompts_when_no_briefs_folder_is_there(self):
        what, texts = H.prompts(None, old=(self.old,), kit=self.kit)
        self.assertIn('v0.9 prompts', what)
        self.assertEqual(sorted(texts), ['agents/fixer.md', 'agents/methods/break-it.md', 'agents/reviewer.md'])

    def test_an_old_briefs_folder_still_wins_unless_the_prompts_are_asked_for(self):
        write(os.path.join(self.old, 'FIX-BRIEF.md'), '#2262\n')
        write(os.path.join(self.old, 'README.md'), '#2253\n')
        what, texts = H.prompts(None, old=(self.old,), kit=self.kit)
        self.assertIn('briefs in', what)
        self.assertEqual(list(texts), ['FIX-BRIEF.md'])
        _, texts = H.prompts(None, old=(self.old,), kit=self.kit, v09=True)
        self.assertIn('agents/fixer.md', texts)

    def test_the_briefs_setting_wins_and_a_missing_folder_is_an_error(self):
        mine = os.path.join(self.kit, 'mine')
        write(os.path.join(mine, 'X-BRIEF.md'), '#2253\n')
        self.assertEqual(list(H.prompts(mine, old=(self.old,), kit=self.kit)[1]), ['X-BRIEF.md'])
        with self.assertRaises(SystemExit):
            H.prompts(os.path.join(self.kit, 'nowhere'), old=(self.old,), kit=self.kit)

    def test_report_is_per_item_and_per_prompt(self):
        _, texts = H.prompts(None, old=(self.old,), kit=self.kit)
        items = [{'pr': 2253, 'role': 'sendback'}, {'pr': 2262, 'role': 'control'}, {'pr': 2300, 'role': 'sendback'}]
        per_item, per_prompt = H.report(items, texts)
        self.assertEqual(per_item, ['#2253 sendback TAUGHT in agents/fixer.md',
                                    '#2262 control  TAUGHT in agents/methods/break-it.md',
                                    '#2300 sendback held out'])
        self.assertEqual(per_prompt, ['agents/fixer.md: cites #2253', 'agents/methods/break-it.md: cites #2262',
                                      'agents/reviewer.md: cites none'])


class RealKit(unittest.TestCase):
    def test_runs_on_this_kit_prompts_and_names_every_item_and_prompt(self):
        env = {k: v for k, v in os.environ.items() if k != 'BRIEFS'}
        r = sp.run([sys.executable, '-I', SCRIPT, '--prompts'], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = r.stdout.splitlines()
        self.assertIn('v0.9 prompts', lines[0])
        self.assertEqual(sum(l.startswith('#') for l in lines), 8, 'one line per item in MANIFEST.json')
        for prompt in ('agents/fixer.md: cites ', 'agents/hunter.md: cites ', 'agents/methods/break-it.md: cites '):
            self.assertTrue(any(l.startswith(prompt) for l in lines), prompt)

    def test_an_unknown_argument_prints_the_usage(self):
        r = sp.run([sys.executable, '-I', SCRIPT, '--nope'], capture_output=True, text=True, timeout=60)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('Usage:', r.stderr)


if __name__ == '__main__':
    unittest.main()
