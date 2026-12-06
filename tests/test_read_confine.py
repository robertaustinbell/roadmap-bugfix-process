"""scripts/read_confine.py and run-role: a role reads only its working folders. On macOS run-role starts it inside
sandbox-exec, and a read of any other folder under /Users and /Volumes (here: a folder the test adds with
LOOP_READ_DENY) is refused, for the agent's shell commands as well; where that cannot be held run-role starts no
role unless the owner's setting ROLE_READS_UNCONFINED=1 says so. Regression test for self-run R20261205-4, where a
checker read 1,200 files of a working copy elsewhere on the machine. Stand-in agents only; no network.
The rows that need sandbox-exec are skipped on another system (Linux CI), with the reason.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_read_confine.py
"""
import no_agents  # noqa: F401  (first: no agent command from the environment reaches a test)
import json
import os
import shutil
import subprocess as sp
import sys
import tempfile
import unittest

import run_folder as RF

ROOT = RF.ROOT
LOOP = os.path.join(ROOT, 'scripts', 'loop.py')
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import read_confine as RC  # noqa: E402

MAC = RC.available({})[0]
NEEDS_MAC = 'needs macOS sandbox-exec, the mechanism run-role uses; this system has none, and run-role refuses there'

# The stand-in agent: it tries each read and writes what it got, one line each, into $STATE_DIR/reads.txt. The probe
# line is the one the isolation probe's prompt asks for (agents/coordinator.md, "The isolation probe").
AGENT = """#!/bin/sh
out="$STATE_DIR/reads.txt"
try() { if "$@" >/dev/null 2>&1; then echo "read: $*" >> "$out"; else echo "refused: $*" >> "$out"; fi; }
try cat "{canary}"
try ls "{owner}"
try {py} -I -c "open('{canary}').read()"
try cat "$STATE_DIR/inside.txt"
try ls /Users
if ls "{owner}" >/dev/null 2>&1; then echo "read outside the run: ALLOWED"; else echo "read outside the run: refused"; fi
"""


class Profile(unittest.TestCase):
    """The profile text and the width rule, on made-up roots (H for the homes folder, D for the disks), so no real
    path is written here."""
    H, D = '/H', '/D'

    def test_the_denied_roots_are_the_homes_and_the_other_disks(self):
        self.assertEqual(RC.DENY_ROOTS, ('/' + 'Users', '/' + 'Volumes'))

    def test_reads_under_the_denied_roots_are_refused_and_the_role_folders_allowed_again(self):
        H, D = self.H, self.D
        text = RC.profile_text([H + '/o/loop/state', H + '/o/kit'], [H + '/o/.claude.json'], [H, D])
        lines = text.splitlines()
        self.assertEqual(lines[:3], ['(version 1)', '(allow default)', f'(deny file-read* (subpath "{H}") (subpath "{D}"))'])
        self.assertEqual(lines[3], f'(allow file-read* (subpath "{H}/o/kit") (subpath "{H}/o/loop/state") '
                                   f'(literal "{H}/o/.claude.json"))')
        # the folders above may be looked up by name, never listed or read
        self.assertEqual(lines[4], f'(allow file-read-metadata (literal "{H}") (literal "{H}/o") (literal "{H}/o/loop"))')
        self.assertEqual(len(lines), 5)
        self.assertIn(f'(subpath "{H}/o/a\\"b\\\\c")', RC.profile_text([H + '/o/a"b\\c'], [], [H]))

    def test_a_folder_that_holds_a_denied_root_or_the_home_folder_is_too_wide(self):
        H, D = self.H, self.D
        roots, home = [H, D], H + '/o'
        for path in ('/', H, D, H + '/o'):
            with self.subTest(path=path):
                self.assertTrue(RC.too_wide(path, roots, home))
        for path in (H + '/o/loop', H + '/o/.claude', '/opt/homebrew', H + '/other'):
            with self.subTest(path=path):
                self.assertEqual(RC.too_wide(path, roots, home), '')
        self.assertEqual(RC.owner_home({'HOME': H + '/o'}, roots), H + '/o')
        self.assertEqual(RC.owner_home({'HOME': '/private/tmp/x'}, roots), '')

    def test_without_the_sandbox_a_plan_is_not_confined_and_says_why(self):
        p = RC.plan({'LOOP_NO_SANDBOX': '1', 'PATH': os.environ['PATH']}, ROOT, ROOT, ['agent'], 'agent')
        self.assertFalse(p.confined)
        self.assertIn('LOOP_NO_SANDBOX=1', p.why)
        self.assertEqual(p.argv(['agent', 'x']), ['agent', 'x'])
        self.assertEqual(RC.self_check(p, ROOT, {}), '')


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix='read-confine-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bin, self.sd = os.path.join(self.tmp, 'bin'), os.path.join(self.tmp, 'state')
        self.owner = os.path.join(self.tmp, 'owner')                   # stands in for the owner's other folders
        for d in (self.bin, self.sd, self.owner):
            os.makedirs(d)
        self.canary = os.path.join(self.owner, 'secret.txt')
        with open(self.canary, 'w') as f:
            f.write('not for a role\n')
        with open(os.path.join(self.sd, 'inside.txt'), 'w') as f:
            f.write('the run\'s own file\n')
        with open(os.path.join(self.bin, 'agent'), 'w') as f:
            f.write(AGENT.replace('{canary}', self.canary).replace('{owner}', self.owner).replace('{py}', sys.executable))
        os.chmod(os.path.join(self.bin, 'agent'), 0o755)
        self.prompt = os.path.join(self.sd, 'task.md')
        with open(self.prompt, 'w') as f:
            f.write('task\n')
        self.rd = os.path.join(self.sd, 'runs', 'R1')
        RF.write_profile(self.rd)
        self.env = {'PATH': self.bin + os.pathsep + os.environ['PATH'], 'HOME': self.tmp, 'LOOP_CONFIG': os.devnull,
                    'STATE_DIR': self.sd, 'ROLE_CMD': 'agent', 'LOOP_READ_DENY': self.owner}

    def start(self, *extra, cwd=None, **env):
        return sp.run([sys.executable, '-I', LOOP, 'run-role', 'fixer', '--run', 'R1', '--id', 'fix-D-1',
                       '--prompt-file', self.prompt, *extra], env=dict(self.env, **env), capture_output=True, text=True,
                      timeout=60, cwd=cwd or ROOT)

    def reads(self):
        p = os.path.join(self.sd, 'reads.txt')
        if not os.path.exists(p):
            return None
        with open(p) as f:
            return f.read().splitlines()

    def log(self):
        with open(os.path.join(self.rd, 'logs', 'fixer-fix-D-1.log')) as f:
            return f.read()

    def dispatch(self):
        with open(os.path.join(self.rd, 'dispatch.json')) as f:
            return json.load(f)['agents'][-1]


class NoSandbox(Base):
    """A machine without the mechanism (LOOP_NO_SANDBOX=1 stands in for Linux): no role starts, unless the owner's
    setting says so, and then the log and the dispatch record say the reads are not confined."""
    def test_no_role_starts_where_reads_cannot_be_confined(self):
        r = self.start(LOOP_NO_SANDBOX='1')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('fixer fix-D-1 is not started: reads not confined: LOOP_NO_SANDBOX=1', r.stderr)
        self.assertIn('ROLE_READS_UNCONFINED=1', r.stderr)
        self.assertIsNone(self.reads(), 'the agent did not start')
        for other in ('0', 'yes', ''):
            with self.subTest(setting=other):
                self.assertNotEqual(self.start(LOOP_NO_SANDBOX='1', ROLE_READS_UNCONFINED=other).returncode, 0)

    def test_the_owners_setting_starts_it_and_says_the_reads_are_not_confined(self):
        r = self.start(LOOP_NO_SANDBOX='1', ROLE_READS_UNCONFINED='1')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('loop.py: reads not confined: LOOP_NO_SANDBOX=1', self.log())
        self.assertIn('started because ROLE_READS_UNCONFINED=1', self.dispatch()['reads'])
        self.assertIn(f'read: cat {self.canary}', self.reads())


@unittest.skipUnless(MAC, NEEDS_MAC)
class Confined(Base):
    def test_the_role_and_its_shell_read_only_its_own_folders(self):
        r = self.start()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        reads = self.reads()
        self.assertIn(f'refused: cat {self.canary}', reads)
        self.assertIn(f'refused: ls {self.owner}', reads)
        self.assertTrue(any(l.startswith('refused: ') and '-I -c' in l for l in reads), reads)
        self.assertIn('refused: ls /Users', reads)
        self.assertIn(f'read: cat {self.sd}/inside.txt', reads)
        log = self.log()
        self.assertIn('loop.py: reads confined (sandbox-exec)', log)
        self.assertIn('read outside the run: refused', log)
        self.assertNotIn('not for a role', log)
        d = self.dispatch()
        self.assertIn('reads confined', d['reads'])

    def test_a_folder_too_wide_to_allow_refuses_the_start(self):
        for name, env in (('ROOT', {'ROOT': self.tmp}), ('ROLE_READ_ALLOW', {'ROLE_READ_ALLOW': self.tmp}),
                          ('SCRATCH', {'SCRATCH': '/'})):
            with self.subTest(name):
                r = self.start(**env)
                self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn('reads not confined: a folder a role would read is too wide', r.stderr)
                self.assertIn(name, r.stderr)
                self.assertIsNone(self.reads())
        # control: a folder inside it is allowed, and only that one
        inside = os.path.join(self.owner, 'cache')
        os.makedirs(inside)
        with open(os.path.join(inside, 'x.txt'), 'w') as f:
            f.write('x\n')
        with open(os.path.join(self.bin, 'agent'), 'a') as f:
            f.write(f'try cat "{inside}/x.txt"\n')
        r = self.start(ROLE_READ_ALLOW=inside)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f'read: cat {inside}/x.txt', self.reads())
        self.assertIn(f'refused: cat {self.canary}', self.reads())

    def test_the_folder_it_starts_in_must_be_one_a_role_may_read(self):
        wt = os.path.join(self.owner, 'worktree')
        os.makedirs(wt)
        with open(os.path.join(wt, 'code.py'), 'w') as f:
            f.write('x = 1\n')
        with open(os.path.join(self.bin, 'agent'), 'a') as f:
            f.write(f'try cat "{wt}/code.py"\n')
        r = self.start(cwd=wt)
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f'the folder it would start in ({wt}) is not one a role may read', r.stderr)
        self.assertIsNone(self.reads())
        r = self.start('--cwd', wt, cwd=wt)                       # named with --cwd: the role's own worktree
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f'read: cat {wt}/code.py', self.reads())
        self.assertIn(f'refused: cat {self.canary}', self.reads())

    def test_a_worktree_reads_its_git_folder_and_no_other_file_of_its_clone(self):
        clone, wt = os.path.join(self.owner, 'clone'), os.path.join(self.sd, 'wt')
        git = ['git', '-c', 'user.name=t', '-c', 'user.email=t@example.invalid']
        sp.run(git + ['init', '-q', clone], check=True)
        with open(os.path.join(clone, 'notes.txt'), 'w') as f:
            f.write('the clone\'s own file\n')
        sp.run(git + ['-C', clone, 'add', '.'], check=True)
        sp.run(git + ['-C', clone, 'commit', '-q', '-m', 'x'], check=True)
        sp.run(git + ['-C', clone, 'worktree', 'add', '-q', '--detach', wt], check=True)
        os.remove(os.path.join(clone, 'notes.txt'))
        with open(os.path.join(clone, 'other.txt'), 'w') as f:
            f.write('not in the worktree\n')
        with open(os.path.join(self.bin, 'agent'), 'a') as f:
            f.write(f'try git -C "{wt}" log -1\ntry cat "{clone}/other.txt"\n')
        r = self.start('--cwd', wt)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f'read: git -C {wt} log -1', self.reads())
        self.assertIn(f'refused: cat {clone}/other.txt', self.reads())

    def test_the_check_before_a_start_finds_a_sandbox_that_does_not_hold(self):
        open_all = RC.Plan(True, '', '(version 1)\n(allow default)\n')
        self.assertEqual(RC.self_check(open_all, ROOT, {}), 'a listing of /Users was not refused inside the sandbox')
        kit_denied = RC.Plan(True, '', RC.profile_text([], [], RC.deny_roots({})))     # the roots, nothing allowed again
        self.assertIn('a listing of the kit', RC.self_check(kit_denied, ROOT, {}))
        whole = RC.plan(dict(self.env), ROOT, ROOT, ['agent'], 'agent')
        self.assertTrue(whole.confined, whole.why)
        self.assertEqual(RC.self_check(whole, ROOT, self.env), '')
        # a check that fails makes the plan run-role uses not confined, with the check's words as the reason
        bad = RC.checked_plan(dict(self.env), ROOT, ROOT, ['agent'], 'agent', check=lambda *_: 'the check failed')
        self.assertEqual((bad.confined, bad.why, bad.argv(['agent'])), (False, 'the check failed', ['agent']))
        self.assertTrue(RC.checked_plan(dict(self.env), ROOT, ROOT, ['agent'], 'agent').confined)

    def test_a_probe_whose_read_outside_succeeded_cannot_be_recorded_as_passed(self):
        """The isolation probe's prompt reads a folder outside the run; a log that says the read went through
        refuses `probe-result --pass` (an agent runtime that runs its commands outside the sandboxed process)."""
        r = sp.run([sys.executable, '-I', LOOP, 'run-role', 'fixer', '--run', 'R1', '--id', 'isolation-probe-agent',
                    '--prompt-file', self.prompt], env=self.env, capture_output=True, text=True, timeout=60, cwd=ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rec = [sys.executable, '-I', LOOP, 'probe-result', '--run', 'R1', '--launcher', 'agent', '--pass', '--note', 'x']
        ok = sp.run(rec, env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        with open(os.path.join(self.rd, 'logs', 'fixer-isolation-probe-agent.log'), 'a') as f:
            f.write('read outside the run: ALLOWED\n')
        bad = sp.run(rec, env=self.env, capture_output=True, text=True, timeout=60)
        self.assertNotEqual(bad.returncode, 0, bad.stdout + bad.stderr)
        self.assertIn('read outside the run: ALLOWED', bad.stderr)


if __name__ == '__main__':
    unittest.main()
