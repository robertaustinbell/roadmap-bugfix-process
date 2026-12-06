"""loop.py run-role registers each role with the Coach watch under its own process id, so a role whose process is
gone stops counting as working at the next read of the watch, not ACTIVITY_TTL_MIN later.
Self-run R20261204-3 (operator finding): a detached role that was killed left state/activity/<role>--<id>.json with
pid null, and the watch read `active` until the TTL ran out. Stand-in agent only; no network.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_loop_detach_watch.py
"""
import json
import os
import shutil
import signal
import subprocess as sp
import sys
import tempfile
import time
import unittest
import run_folder as RF  # a whole repo profile before each run-role --run start

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOOP = os.path.join(ROOT, 'scripts', 'loop.py')
WATCH = os.path.join(ROOT, 'scripts', 'coach', 'watch.py')


def gone(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    return False


def wait_for(check, seconds=15):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        got = check()
        if got:
            return got
        time.sleep(0.1)
    return check()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix='detach-watch-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bin, self.sd = os.path.join(self.tmp, 'bin'), os.path.join(self.tmp, 'state')
        for d in (self.bin, self.sd):
            os.makedirs(d)
        agent = os.path.join(self.bin, 'agent')
        with open(agent, 'w') as f:
            f.write('#!/bin/sh\nsleep 60\n')
        os.chmod(agent, 0o755)
        self.prompt = os.path.join(self.sd, 'task.md')
        with open(self.prompt, 'w') as f:
            f.write('task\n')
        # no COACH_CMD and no ROLE_MODELS: the watch only reports, it starts no Coach
        self.env = {'PATH': self.bin + os.pathsep + os.environ['PATH'], 'HOME': self.tmp, 'LOOP_CONFIG': os.devnull,
                    'STATE_DIR': self.sd, 'ROLE_CMD': 'agent', **RF.READS}
        RF.write_profile(os.path.join(self.sd, 'runs', 'R1'))

    def status(self):
        r = sp.run([sys.executable, '-I', WATCH, 'status', '--json'], env=self.env, capture_output=True, text=True,
                   timeout=60)
        return json.loads(r.stdout)

    def watch(self, *args):
        return sp.run([sys.executable, '-I', WATCH, *args], env=self.env, capture_output=True, text=True, timeout=60)

    def marker(self, name):
        return os.path.join(self.sd, 'activity', name)


class AKilledDetachedRoleStopsCounting(Base):
    def test_killing_a_detached_role_ends_its_registration_at_the_next_read(self):
        pid_file = os.path.join(self.sd, 'pids', 'f1.json')
        r = sp.run([sys.executable, '-I', LOOP, 'run-role', 'fixer', '--run', 'R1', '--id', 'f1', '--prompt-file',
                    self.prompt, '--pid-file', pid_file, '--detach'], env=self.env, capture_output=True, text=True,
                   timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(pid_file) as f:
            pid = json.load(f)['pid']
        # the detached run-role leads its own session; this test started it, so it stops that group and nothing else
        self.addCleanup(lambda: gone(pid) or os.killpg(pid, signal.SIGKILL))
        self.assertTrue(wait_for(lambda: os.path.exists(self.marker('fixer--f1.json'))), 'the role registered')
        with open(self.marker('fixer--f1.json')) as f:
            self.assertEqual(json.load(f).get('pid'), pid, 'registered under the process that runs the role')
        self.assertEqual(self.status()['working'], ['fixer'])
        os.killpg(pid, signal.SIGKILL)     # killed: nothing of run-role's own runs after this
        self.assertTrue(wait_for(lambda: gone(pid)), 'the stand-in role was stopped')
        self.assertEqual(self.status()['working'], [], 'a killed role no longer counts as working')
        self.assertFalse(os.path.exists(self.marker('fixer--f1.json')), 'its registration was ended')

    def test_a_role_that_ends_by_itself_still_ends_its_registration(self):
        with open(os.path.join(self.bin, 'agent'), 'w') as f:
            f.write('#!/bin/sh\nexit 0\n')
        r = sp.run([sys.executable, '-I', LOOP, 'run-role', 'fixer', '--run', 'R1', '--id', 'f2', '--prompt-file',
                    self.prompt], env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(os.path.exists(self.marker('fixer--f2.json')))
        self.assertEqual(self.status()['status'], 'cooldown')


class WatchBeginTakesAPid(Base):
    def test_a_begin_under_a_live_pid_counts_and_under_a_dead_one_does_not(self):
        self.assertEqual(self.watch('begin', 'hunter', '--id', 'h1', '--pid', str(os.getpid())).returncode, 0)
        self.assertEqual(self.status()['working'], ['hunter'])
        p = sp.Popen([sys.executable, '-c', ''])
        p.wait()
        self.assertEqual(self.watch('begin', 'mapper', '--id', 'm1', '--pid', str(p.pid)).returncode, 0)
        self.assertEqual(self.status()['working'], ['hunter'], 'a begin under a process that is gone never counts')
        self.assertFalse(os.path.exists(self.marker('mapper--m1.json')))

    def test_a_begin_under_a_live_pid_outlasts_the_ttl(self):
        self.env['ACTIVITY_TTL_MIN'] = '0.001'
        self.assertEqual(self.watch('begin', 'hunter', '--id', 'h1', '--pid', str(os.getpid())).returncode, 0)
        self.assertEqual(self.watch('begin', 'mapper', '--id', 'm1').returncode, 0)
        time.sleep(0.2)
        self.assertEqual(self.status()['working'], ['hunter'], 'the pid-less begin expired, the live process did not')

    def test_a_begin_without_a_pid_still_counts_until_its_ttl(self):
        self.assertEqual(self.watch('begin', 'coordinator', '--id', 'R1').returncode, 0)
        self.assertEqual(self.status()['working'], ['coordinator'])
        with open(self.marker('coordinator--R1.json')) as f:
            self.assertIsNone(json.load(f)['pid'])

    def test_a_pid_that_is_not_a_process_id_is_refused_and_nothing_is_registered(self):
        for bad in ('', 'abc', '0', '1', '-5', '+12', '1_2', '12x', ' 12', '1e3', '\u0661\u0662', '2147483648',
                    '99999999999999999999', '--id'):
            with self.subTest(bad=bad):
                r = self.watch('begin', 'hunter', '--id', 'h9', '--pid', bad)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn('--pid', r.stderr)
                self.assertFalse(os.path.exists(self.marker('hunter--h9.json')))
        r = self.watch('begin', 'hunter', '--id', 'h9', '--pid')
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(self.marker('hunter--h9.json')))


if __name__ == '__main__':
    unittest.main()
