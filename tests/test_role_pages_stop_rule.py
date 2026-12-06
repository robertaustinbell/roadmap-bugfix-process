"""A role stops only a process it started itself, by its process id, never by a name or a pattern.

Self-run R20261204-3 (operator finding): a Hunter ran `pkill -f "unittest" -P 1` to stop its own test runs; on macOS
that matched about 58 processes of the owner's user, among them two other Hunters, the Coordinator's jobs and the
Coach. The rule is written on every v0.9 role's page (the three checkers read it in checker-common.md), and a
detached role's pid file names the process group run-role leads, so the Coordinator can stop that role and its own
children and nothing else.
What is enforced: the text on the pages (this test) and the pid file's `pgid`. What is not: a role's shell can
still run pkill; nothing on the machine stops it (the rule is asked of each role, not enforced).
Run from the repo root: python3 -I -m unittest discover -s tests -p test_role_pages_stop_rule.py
"""
import json
import os
import re
import shutil
import signal
import subprocess as sp
import sys
import tempfile
import time
import unittest
import run_folder as RF  # a whole repo profile before each run-role --run start

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGENTS = os.path.join(ROOT, 'agents')
LOOP = os.path.join(ROOT, 'scripts', 'loop.py')
ANCHOR = '- **Stop only a process you started yourself, by its process id; never by a name or a pattern.**'
CHECKERS_PAGE = 'checker-common.md'
READS_CHECKERS = '**First read [checker-common.md](checker-common.md) in full. It is part of this prompt.**'
BY_NAME = re.compile(r'\bpkill\b|\bkillall\b|\bpgrep\b|xargs\s+kill|\bkill\s+(?:-\w+\s+)?(?:0|-1)\b')


def roles():
    """The v0.9 roles run-role starts (scripts/loopenv.py ROLES_V09), read from the file, not imported."""
    with open(os.path.join(ROOT, 'scripts', 'loopenv.py')) as f:
        text = f.read()
    m = re.search(r'ROLES_V09 = \(([^)]*)\)', text)
    return re.findall(r"'([a-z-]+)'", m.group(1))


def bullet(text):
    """The rule's bullet: from the anchor to the next bullet, heading or blank line ('' when absent)."""
    i = text.find(ANCHOR)
    if i < 0:
        return ''
    rest = text[i + len(ANCHOR):]
    end = re.search(r'\n(?:- |#|\n)', rest)
    return ANCHOR + (rest[:end.start()] if end else rest)


def read(name):
    with open(os.path.join(AGENTS, name)) as f:
        return f.read()


class EveryRolePageHasTheRule(unittest.TestCase):
    def test_every_role_page_holds_the_rule_or_reads_the_checkers_page_that_does(self):
        names = roles()
        self.assertGreaterEqual(len(names), 13)
        missing = []
        for role in names:
            text = read(f'{role}.md')
            if bullet(text):
                continue
            if READS_CHECKERS in text and bullet(read(CHECKERS_PAGE)):
                continue
            missing.append(role)
        self.assertEqual(missing, [])

    def test_the_checkers_page_holds_it_and_each_checker_reads_that_page(self):
        self.assertTrue(bullet(read(CHECKERS_PAGE)))
        for role in ('adversary', 'reviewer', 'maintainer-pass'):
            self.assertIn(READS_CHECKERS, read(f'{role}.md'), role)

    def test_the_rule_names_each_form_it_forbids_and_why(self):
        for name in [f'{r}.md' for r in roles()] + [CHECKERS_PAGE]:
            b = bullet(read(name))
            if not b:
                continue
            with self.subTest(page=name):
                for word in ('`pkill`', '`killall`', '`pgrep ... | xargs kill`', '`kill 0`', '`kill -1`',
                             'process id', 'Why:', 'stays running'):
                    self.assertIn(word, b)

    def test_no_page_tells_a_role_to_stop_processes_by_name_outside_the_rule(self):
        found = []
        for dirpath, _, files in os.walk(AGENTS):
            for f in files:
                if not f.endswith('.md'):
                    continue
                with open(os.path.join(dirpath, f)) as fh:
                    text = fh.read()
                rest = text.replace(bullet(text), '') if bullet(text) else text
                found += [f'{f}: {m.group(0)}' for m in BY_NAME.finditer(rest)]
        self.assertEqual(found, [])

    def test_bullet_ends_at_the_next_bullet(self):
        text = f'x\n{ANCHOR} a\n  b `pkill`\n- next pkill\n'
        self.assertEqual(bullet(text), f'{ANCHOR} a\n  b `pkill`')


STOP_START = "A detached start's pid file also names `pgid`"
STOP_END = 'Never stop a role any other way'
# The checks the Coordinator makes before a stop, in this order, then the stop itself.
STOP_STEPS = ('To stop that role, first check all of these, in this order:',
              'the file says `state: running`',
              'its `pgid` is the same number as its `pid`',
              'that number is above 1',
              '`kill -0 <pid>` succeeds',
              'Then run `kill -TERM -<pgid>` with that number.')
STOP_ELSE = ('When any check fails, stop nothing by group',
             'a `pgid` of 0 or 1 would turn that command into a stop of your own group or of every process you own',
             'which the rule forbids',
             'tell the owner')
STOP_BY_PID = ('is stopped by its `pid` alone', '`kill -TERM <pid>`', 'only when that `pid` is above 1',
               '`kill -0 <pid>` succeeds')


def stop_paragraph(text):
    """The Coordinator's paragraph on stopping a detached role ('' when absent)."""
    i = text.find(STOP_START)
    if i < 0:
        return ''
    j = text.find(STOP_END, i)
    return ' '.join(text[i:j if j > 0 else len(text)].split())


class CoordinatorStopsARoleByItsOwnGroup(unittest.TestCase):
    """A wrong pid file (pgid 0 or 1, or a pgid that is not its pid) must never become a stop by group."""
    def setUp(self):
        self.p = stop_paragraph(read('coordinator.md'))

    def test_the_paragraph_is_there(self):
        self.assertTrue(self.p)

    def test_every_check_comes_before_the_stop_in_order(self):
        at = [self.p.find(step) for step in STOP_STEPS]
        self.assertNotIn(-1, at, [s for s, i in zip(STOP_STEPS, at) if i < 0])
        self.assertEqual(at, sorted(at))

    def test_a_failed_check_stops_nothing_by_group(self):
        for words in STOP_ELSE:
            self.assertIn(words, self.p)

    def test_a_pid_file_with_no_group_is_stopped_by_a_checked_pid(self):
        for words in STOP_BY_PID:
            self.assertIn(words, self.p.split('A pid file with no `pgid`', 1)[-1])
        self.assertIn('A pid file with no `pgid`', self.p)

    def test_the_paragraph_reader_ends_at_the_closing_sentence(self):
        text = f'x\n{STOP_START}: a\nb. {STOP_END} c'
        self.assertEqual(stop_paragraph(text), f'{STOP_START}: a b.')


class PidFileNamesTheRolesOwnGroup(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix='stop-rule-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bin, self.sd = os.path.join(self.tmp, 'bin'), os.path.join(self.tmp, 'state')
        for d in (self.bin, self.sd):
            os.makedirs(d)
        self.agent = os.path.join(self.bin, 'agent')
        self.prompt = os.path.join(self.sd, 'task.md')
        with open(self.prompt, 'w') as f:
            f.write('task\n')
        self.env = {'PATH': self.bin + os.pathsep + os.environ['PATH'], 'HOME': self.tmp, 'LOOP_CONFIG': os.devnull,
                    'STATE_DIR': self.sd, 'ROLE_CMD': 'agent', **RF.READS}
        RF.write_profile(os.path.join(self.sd, 'runs', 'R1'))

    def agent_does(self, script):
        with open(self.agent, 'w') as f:
            f.write('#!/bin/sh\n' + script)
        os.chmod(self.agent, 0o755)

    def pidfile(self, path):
        with open(path) as f:
            return json.load(f)

    def test_a_detached_role_leads_its_own_group_and_its_pid_file_names_it(self):
        ready = os.path.join(self.tmp, 'child-pid')
        self.agent_does(f'sleep 60 & echo $! > {ready}.tmp; mv {ready}.tmp {ready}; wait\n')
        pf = os.path.join(self.sd, 'pids', 'h1.json')
        r = sp.run([sys.executable, '-I', LOOP, 'run-role', 'fixer', '--run', 'R1', '--id', 'h1', '--prompt-file',
                    self.prompt, '--pid-file', pf, '--detach'], env=self.env, capture_output=True, text=True,
                   timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        first = self.pidfile(pf)
        pid = first['pid']
        self.addCleanup(self.stop_group, pid)
        self.assertEqual(first.get('pgid'), pid, 'the pid file written at the start names the group')
        self.assertGreater(first['pgid'], 1, 'the group the Coordinator stops is above 1')
        for _ in range(100):
            if os.path.exists(ready):
                break
            time.sleep(0.1)
        with open(ready) as f:
            grandchild = int(f.read())
        self.assertEqual(os.getpgid(grandchild), pid, "the role's own children are in that group")
        self.assertNotEqual(os.getpgid(0), pid, 'and this test is not')
        self.assertEqual(self.pidfile(pf).get('pgid'), pid, 'run-role rewrites the file and keeps the group')
        os.killpg(pid, signal.SIGTERM)          # what the Coordinator's page says: kill -TERM -<pgid>
        for _ in range(100):
            try:
                os.kill(grandchild, 0)
            except ProcessLookupError:
                break
            time.sleep(0.1)
        self.assertRaises(ProcessLookupError, os.kill, grandchild, 0)

    def stop_group(self, pgid):
        try:
            os.killpg(pgid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    def test_a_foreground_role_names_no_group(self):
        self.agent_does('exit 0\n')
        pf = os.path.join(self.sd, 'pids', 'f1.json')
        seen = os.path.join(self.tmp, 'seen.json')
        self.agent_does(f'cp {pf} {seen}\n')
        r = sp.run([sys.executable, '-I', LOOP, 'run-role', 'fixer', '--run', 'R1', '--id', 'f1', '--prompt-file',
                    self.prompt, '--pid-file', pf], env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.pidfile(seen)['state'], 'running')
        self.assertNotIn('pgid', self.pidfile(seen), 'a foreground run-role shares its caller\'s group: no group '
                                                     'is named, so no stop by group can reach the caller')


if __name__ == '__main__':
    unittest.main()
