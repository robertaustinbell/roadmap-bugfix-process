"""The publisher and the two gate commands read the kit's loop.env when run as commands, as scripts/ do.

Why (2026-12-02, dry run R20261202-1): publisher/new_pr.py run by hand outside the Coordinator's shell did not see
the run's NO_FETCH=1, and its text gate fetched the maintainer's branches into the planted copy. Importing the
modules (the gate tests do) must still read no file.
"""
import importlib
import os
import subprocess
import sys
import tempfile
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMMANDS = ('publisher/new_pr.py', 'gates/prepost_check.py', 'gates/presync_check.py')


class LoopEnvCommands(unittest.TestCase):
    def setUp(self):
        fd, self.cfg = tempfile.mkstemp(prefix='loop-env-', suffix='.env')
        with os.fdopen(fd, 'w') as f:
            f.write('NOT_A_SETTING=1\n')   # loopenv refuses an unknown key, so a read shows as a refusal
        self.addCleanup(os.remove, self.cfg)

    def test_each_command_reads_loop_env(self):
        env = {'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'HOME': os.environ.get('HOME', '/tmp'),
               'LOOP_CONFIG': self.cfg}
        for rel in COMMANDS:
            with self.subTest(command=rel):
                p = subprocess.run([sys.executable, '-I', os.path.join(KIT, rel), '--help'], env=env,
                                   capture_output=True, text=True, timeout=120)
                self.assertNotEqual(p.returncode, 0, p.stdout)
                self.assertIn('unknown setting NOT_A_SETTING', p.stderr + p.stdout)

    def test_importing_reads_no_file(self):
        saved = os.environ.get('LOOP_CONFIG')
        os.environ['LOOP_CONFIG'] = self.cfg
        self.addCleanup(os.environ.update, {'LOOP_CONFIG': saved} if saved is not None else {})
        if saved is None:
            self.addCleanup(os.environ.pop, 'LOOP_CONFIG', None)
        # Only new_pr is imported by tests; the two gate scripts run their check at import and are always run
        # as commands, so the command test above covers them.
        for rel, folder in (('new_pr', 'publisher'),):
            with self.subTest(module=rel):
                sys.path.insert(0, os.path.join(KIT, folder))
                try:
                    sys.modules.pop(rel, None)
                    importlib.import_module(rel)   # a read of the bad file would exit here
                finally:
                    sys.path.remove(os.path.join(KIT, folder))


class GateTestsReadNoLoopEnv(unittest.TestCase):
    """The gate tests start the gates as commands, so a filled loop.env in the kit (or a LOOP_CONFIG the person
    running the tests has set) reached every command under test. Why (2026-12-03, dry run R20261202-1): a set-up kit
    gave 37 failures and 1 error in the gate tests, which passed in a clean clone. gates/hermetic.py points
    LOOP_CONFIG at an empty file, and each gate test module imports it before anything else."""

    GATES = os.path.join(KIT, 'gates')

    def test_every_gate_test_module_imports_hermetic_first(self):
        import ast
        names = sorted(f for f in os.listdir(self.GATES) if f.startswith('test_') and f.endswith('.py'))
        self.assertTrue(names)
        for name in names:
            with self.subTest(module=name):
                with open(os.path.join(self.GATES, name), encoding='utf-8') as fh:
                    body = ast.parse(fh.read()).body
                first = next(n for n in body if isinstance(n, (ast.Import, ast.ImportFrom)))
                self.assertIsInstance(first, ast.Import)
                self.assertEqual([a.name for a in first.names], ['hermetic'])

    def test_a_command_started_after_hermetic_reads_no_settings_file(self):
        fd, bad = tempfile.mkstemp(prefix='loop-env-', suffix='.env')
        with os.fdopen(fd, 'w') as f:
            f.write('NOT_A_SETTING=1\n')   # read, it would make the command refuse to start
        self.addCleanup(os.remove, bad)
        code = ('import hermetic, subprocess, sys; '
                'p = subprocess.run([sys.executable, "-I", "prepost_check.py", "--help"], capture_output=True, '
                'text=True); print(p.returncode); print(p.stderr[-300:])')
        env = {'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'HOME': os.environ.get('HOME', '/tmp'),
               'LOOP_CONFIG': bad}
        p = subprocess.run([sys.executable, '-c', code], cwd=self.GATES, env=env, capture_output=True, text=True,
                           timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout.split('\n')[0], '0', p.stdout)


if __name__ == '__main__':
    unittest.main()
