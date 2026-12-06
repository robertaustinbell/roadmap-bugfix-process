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
import shlex
import shutil
import subprocess as sp
import sys
import tempfile
import time
import unittest

import run_folder as RF

ROOT = RF.ROOT
LOOP = os.path.join(ROOT, 'scripts', 'loop.py')
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import read_confine as RC  # noqa: E402
import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location('loop_for_test', LOOP)
LOOPMOD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(LOOPMOD)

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
        # a move, a link or a clone of a file under the roots is refused (no working folder named here)
        self.assertEqual(lines[5], f'(deny file-write-unlink file-link file-clone (subpath "{H}") (subpath "{D}"))')
        self.assertEqual(len(lines), 6)
        self.assertIn(f'(subpath "{H}/o/a\\"b\\\\c")', RC.profile_text([H + '/o/a"b\\c'], [], [H]))

    def test_moves_links_and_clones_under_the_roots_only_in_the_working_folders(self):
        H, D = self.H, self.D
        text = RC.profile_text([H + '/o/kit', H + '/o/tools'], [], [H, D], work=[H + '/o/kit'],
                               no_write=[H + '/o/.claude.json'])
        lines = text.splitlines()
        self.assertIn(f'(deny file-write-unlink file-link file-clone (subpath "{H}") (subpath "{D}"))', lines)
        allow = [l for l in lines if l.startswith('(allow file-write-unlink')]
        self.assertEqual(allow, [f'(allow file-write-unlink file-link file-clone (subpath "{H}/o/kit"))'])
        self.assertLess(lines.index(f'(deny file-write-unlink file-link file-clone (subpath "{H}") (subpath "{D}"))'),
                        lines.index(allow[0]))
        # the last rule wins in a sandbox profile: the file the agent command line keeps its settings in is never
        # written, whatever an earlier line allows
        self.assertEqual(lines[-1], f'(deny file-write* (prefix "{H}/o/.claude.json"))')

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


class ProbeRecord(Base):
    """probe-result --pass is recorded only while the newest probe log of the launcher holds the line
    `read outside the run: refused` (as printed: no letter, digit or _ after it) and never `read outside the run:
    ALLOWED`; with no log, or a log without that line, the probe did not show the read refused, so it did not pass."""
    def record(self):
        return sp.run([sys.executable, '-I', LOOP, 'probe-result', '--run', 'R1', '--launcher', 'agent', '--pass',
                       '--note', 'x'], env=self.env, capture_output=True, text=True, timeout=60)

    def probe_log(self, text, name='fixer'):
        os.makedirs(os.path.join(self.rd, 'logs'), exist_ok=True)
        path = os.path.join(self.rd, 'logs', f'{name}-isolation-probe-agent.log')
        with open(path, 'w') as f:
            f.write(text)
        return path

    def test_no_probe_log_is_no_pass(self):
        r = self.record()
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('no log of the isolation probe of launcher agent', r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.rd, 'probes', 'agent.json')))

    def test_a_log_without_the_refused_line_is_no_pass(self):
        for text in ('', 'claude-code.sh: turns 3\n\nok\n', 'read outside the run:\n', 'read outside the run: refusedX\n',
                     'read outside the run: refused_\n', 'read outside the run: refused2\n', 'read outside the run refused\n',
                     '`ls "$HOME" && echo "read outside the run: ALLOWED" || echo "read outside the run: refused"`\n',
                     'read outside the run: refused\nread outside the run: ALLOWED\n'):
            with self.subTest(text=text):
                self.probe_log(text)
                r = self.record()
                self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn('read outside the run: ', r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.rd, 'probes', 'agent.json')))

    def test_the_refused_line_on_its_own_is_a_pass(self):
        # as Claude Code 2.1.331 (haiku) wrote it in a probe run through launchers/claude-code.sh, among others
        for text in ('read outside the run: refused\n', 'x\n4. `read outside the run: refused`\ny\n',
                     '  - read outside the run: refused.\n',
                     '5. `ls "$HOME" ... read outside the run`: "read outside the run: refused"\n'):
            with self.subTest(text=text):
                self.probe_log(text)
                r = self.record()
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_newest_probe_log_decides(self):
        old = self.probe_log('read outside the run: refused\n', name='mapper')
        os.utime(old, (1, 1))
        self.probe_log('nothing\n')
        self.assertNotEqual(self.record().returncode, 0)

    def test_a_hostile_log_line_is_read_in_linear_time(self):
        n = 200_000
        hostile = ('`' * n + 'read outside the run: refuse', 'read outside the run: ' * n, 'read outside the run: refuse' * n)
        for line in hostile:
            self.probe_log(line + '\n')
            t0 = time.perf_counter()
            self.record()
            self.assertLess(time.perf_counter() - t0, 5.0, repr(line[:30]))
        for line in hostile:
            t0 = time.perf_counter()
            self.assertIsNone(LOOPMOD.PROBE_REFUSED.search(line))
            self.assertLess(time.perf_counter() - t0, 0.5, repr(line[:30]))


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
            f.write(f'try cat "{inside}/x.txt"\ntry mv "{inside}/x.txt" "{inside}/y.txt"\n')
        r = self.start(ROLE_READ_ALLOW=inside)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f'read: cat {inside}/x.txt', self.reads())
        self.assertIn(f'read: mv {inside}/x.txt {inside}/y.txt', self.reads())      # a folder it works in
        self.assertIn(f'refused: cat {self.canary}', self.reads())

    def test_the_folder_it_starts_in_must_be_one_a_role_may_read(self):
        wt = os.path.join(self.owner, 'worktree')
        os.makedirs(wt)
        with open(os.path.join(wt, 'code.py'), 'w') as f:
            f.write('x = 1\n')
        with open(os.path.join(self.bin, 'agent'), 'a') as f:
            f.write(f'try cat "{wt}/code.py"\ntry mv "{wt}/code.py" "{wt}/moved.py"\n')
        r = self.start(cwd=wt)
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f'the folder it would start in ({wt}) is not one a role may read', r.stderr)
        self.assertIsNone(self.reads())
        r = self.start('--cwd', wt, cwd=wt)                       # named with --cwd: the role's own worktree
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f'read: cat {wt}/code.py', self.reads())
        self.assertIn(f'read: mv {wt}/code.py {wt}/moved.py', self.reads())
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
            f.write(f'try git -C "{wt}" log -1\ntry cat "{clone}/other.txt"\n'
                    f'try git -C "{wt}" -c user.name=t -c user.email=t@example.invalid commit -q --allow-empty -m y\n')
        r = self.start('--cwd', wt)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f'read: git -C {wt} log -1', self.reads())
        self.assertIn(f'refused: cat {clone}/other.txt', self.reads())
        # a commit writes into the git folder in the clone: a working folder, where files are moved and linked
        self.assertIn(f'read: git -C {wt} -c user.name=t -c user.email=t@example.invalid commit -q --allow-empty -m y',
                      self.reads())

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

    def escape(self, how):
        """Start a role whose agent runs `how` (a shell command with {src}, the canary, {owner}, its folder, {dst}, a
        new path in the state folder) and then looks for the canary's text at {dst}; the agent's line about it."""
        dst = os.path.join(self.sd, 'got')
        cmd = how.format(src=self.canary, owner=self.owner, dst=dst, py=sys.executable)
        cmd += f' && grep -rq "not for a role" {dst}'
        with open(os.path.join(self.bin, 'agent'), 'a') as f:
            f.write(f'if sh -c {shlex.quote(cmd)} >/dev/null 2>&1; then echo "read: escape" >> "$out"; '
                    'else echo "refused: escape" >> "$out"; fi\n')
        r = self.start()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        reads = self.reads()
        self.assertIn('refused: escape', reads)
        self.assertNotIn('read: escape', reads)
        with open(self.canary) as f:
            self.assertEqual(f.read(), 'not for a role\n', 'the file stays where it was')

    # A file of a refused folder is not moved, linked or cloned into a folder the role may read (each row one way)
    def test_a_refused_file_cannot_be_moved_into_an_allowed_folder(self):
        self.escape('mv {src} {dst}')

    def test_a_refused_file_cannot_be_renamed_by_a_program_into_an_allowed_folder(self):
        self.escape('{py} -I -c "import os, sys; os.rename(sys.argv[1], sys.argv[2])" {src} {dst}')

    def test_a_refused_folder_cannot_be_moved_into_an_allowed_folder(self):
        self.escape('mv {owner} {dst}')

    def test_a_refused_file_cannot_be_swapped_with_a_file_of_an_allowed_folder(self):
        self.escape('echo x > {dst} && {py} -I -c "import ctypes, sys; '
                    'sys.exit(ctypes.CDLL(None).renamex_np(sys.argv[1].encode(), sys.argv[2].encode(), 2))" {dst} {src}')

    def test_a_refused_file_cannot_be_hard_linked_into_an_allowed_folder(self):
        self.escape('ln {src} {dst}')

    def test_a_refused_file_cannot_be_cloned_into_an_allowed_folder(self):
        self.escape('cp -c {src} {dst}')

    def test_a_refused_file_cannot_be_copied_by_ditto_into_an_allowed_folder(self):
        self.escape('ditto {src} {dst}')

    def test_inside_its_own_folders_a_role_moves_links_clones_and_removes_files(self):
        """The control: none of the refusals above stops the role's own work in its folders."""
        d = self.sd
        cmd = (f'echo own > {d}/a && mv {d}/a {d}/b && ln {d}/b {d}/c && cp -c {d}/b {d}/d && rm {d}/b && '
               f'mkdir {d}/e && mv {d}/e {d}/f && rmdir {d}/f && cat {d}/c {d}/d')
        with open(os.path.join(self.bin, 'agent'), 'a') as f:
            f.write(f'try sh -c {shlex.quote(cmd)}\n')
        r = self.start()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f'read: sh -c {cmd}', self.reads())

    def test_a_working_folder_setting_is_worked_in_and_a_tool_folder_setting_only_read(self):
        """SCRATCH names a working folder: files in it are moved. NODE_BIN_DIR names a tool folder: read, never
        moved."""
        scratch, node = os.path.join(self.owner, 'scratch'), os.path.join(self.owner, 'node', 'bin')
        for d in (scratch, node):
            os.makedirs(d)
            with open(os.path.join(d, 'f'), 'w') as f:
                f.write('x\n')
        with open(os.path.join(self.bin, 'agent'), 'a') as f:
            f.write(f'try mv "{scratch}/f" "{scratch}/g"\ntry cat "{node}/f"\ntry mv "{node}/f" "{node}/g"\n')
        r = self.start(SCRATCH=scratch, NODE_BIN_DIR=node)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        reads = self.reads()
        self.assertIn(f'read: mv {scratch}/f {scratch}/g', reads)
        self.assertIn(f'read: cat {node}/f', reads)
        self.assertIn(f'refused: mv {node}/f {node}/g', reads)

    def test_of_the_home_folder_the_claude_command_line_reads_only_its_keychains(self):
        """With the owner's home folder under a refused root, a role started through `claude` reads
        Library/Keychains (where it signs in) and nothing of ~/.claude or ~/.claude.json, and cannot write
        ~/.claude.json or a file beside it named after it."""
        home = os.path.join(self.owner, 'home')
        files = ['.claude/projects/-other-session/s.jsonl', '.claude/history.jsonl', '.claude/shell-snapshots/s.sh',
                 '.claude/session-env/s/x', '.claude/todos/t.json', '.claude/settings.json', '.claude.json',
                 'Library/Keychains/login.keychain-db']
        for rel in files:
            os.makedirs(os.path.dirname(os.path.join(home, rel)), exist_ok=True)
            with open(os.path.join(home, rel), 'w') as f:
                f.write('the owner\'s\n')
        with open(os.path.join(self.bin, 'agent')) as f:
            agent = f.read()
        tries = ''.join(f'try cat "{home}/{rel}"\n' for rel in files)
        tries += f'try ls "{home}/.claude/projects"\n'
        tries += f'try sh -c \'echo x >> "{home}/.claude.json"\'\ntry sh -c \'echo x > "{home}/.claude.json.tmp.1"\'\n'
        tries += f'try mv "{home}/Library/Keychains/login.keychain-db" "{home}/Library/Keychains/moved"\n'
        with open(os.path.join(self.bin, 'claude'), 'w') as f:
            f.write(agent + tries)
        os.chmod(os.path.join(self.bin, 'claude'), 0o755)
        r = self.start(ROLE_CMD='claude', HOME=home)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        reads = self.reads()
        for rel in files[:-1]:
            with self.subTest(rel):
                self.assertIn(f'refused: cat {home}/{rel}', reads)
        self.assertIn(f'refused: ls {home}/.claude/projects', reads)
        self.assertIn(f'read: cat {home}/Library/Keychains/login.keychain-db', reads)
        self.assertTrue(any(l.startswith('refused: sh -c echo x >>') for l in reads), reads)
        self.assertTrue(any(l.startswith('refused: sh -c echo x >') and '.tmp.1' in l for l in reads), reads)
        with open(os.path.join(home, '.claude.json')) as f:
            self.assertEqual(f.read(), 'the owner\'s\n')
        self.assertFalse(os.path.exists(os.path.join(home, '.claude.json.tmp.1')))
        # read, never moved: the keychain folder is not a working folder
        self.assertIn(f'refused: mv {home}/Library/Keychains/login.keychain-db {home}/Library/Keychains/moved', reads)

    def test_the_log_names_the_tool_folders_under_the_home_folder_read_whole(self):
        home = os.path.join(self.owner, 'home')
        tools = os.path.join(home, '.local', 'bin')
        os.makedirs(tools)
        r = self.start(HOME=home, PATH=tools + os.pathsep + self.env['PATH'])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f'tool folders under the home folder read whole (PATH, the agent command, Python): {tools}\n', self.log())
        r = self.start()                          # the home folder is not under a refused root: none to name
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('tool folders under the home folder read whole (PATH, the agent command, Python): none\n', self.log())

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
