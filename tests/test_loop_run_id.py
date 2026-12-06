"""loop.py: run-role, probe-result and hunt-skills take the same run ids, so a run that can start a role can also
record its launcher probe and its Hunters' skills. One rule for a run id and a role id: a letter or digit first, then
letters, digits, . _ -, at most 64 in all (the longest name scripts/coach/watch.py and session.py take for a marker).
Regression test for self-run R20261204-3 D-35, with its neighbours. Stand-in agent only; no network.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_loop_run_id.py
"""
import importlib.util
import os
import shutil
import subprocess as sp
import sys
import tempfile
import time
import unittest
import run_folder as RF  # a whole repo profile before each run-role --run start

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOOP = os.path.join(ROOT, 'scripts', 'loop.py')

GOOD = ('R1', 'R20261204-3', 'r.1', 'R_1', 'R-', '9', 'R' + 'x' * 63)
# the item's three first characters, the dot-only names, path forms, spaces, non-ASCII and one past the length
BAD = ('_R1', '-R1', '.R1', '.', '..', 'R 1', 'R/1', 'R1/../x', 'R1\n', 'Ré1', 'R' + 'x' * 64, '\\R1', 'R1:x')


def exe(path, text):
    with open(path, 'w') as f:
        f.write(text)
    os.chmod(path, 0o755)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix='run-id-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bin, self.sd = os.path.join(self.tmp, 'bin'), os.path.join(self.tmp, 'state')
        self.fmsm = os.path.join(self.tmp, 'fmsm')
        for d in (self.bin, self.sd, self.fmsm):
            os.makedirs(d)
        exe(os.path.join(self.bin, 'agent'), '#!/bin/sh\nexit 0\n')
        self.prompt = os.path.join(self.sd, 'task.md')
        with open(self.prompt, 'w') as f:
            f.write('task\n')
        self.env = {'PATH': self.bin + os.pathsep + os.environ['PATH'], 'HOME': self.tmp, 'LOOP_CONFIG': os.devnull,
                    'STATE_DIR': self.sd, 'ROLE_CMD': 'agent', 'HUNT_SKILLS': 'fmsm', 'FMSM_SKILL_DIR': self.fmsm,
                    **RF.READS}

    def loop(self, *args):
        RF.prepare(self.sd, args)
        return sp.run([sys.executable, '-I', LOOP, *args], env=self.env, capture_output=True, text=True, timeout=60)

    def runs(self):
        return sorted(os.listdir(os.path.join(self.sd, 'runs'))) if os.path.isdir(os.path.join(self.sd, 'runs')) else []

    def plain_part(self, rid):
        return rid not in ('', '.', '..') and '/' not in rid and '\n' not in rid

    def three(self, rid):
        """(run-role, probe-result, hunt-skills) for one run id, each True when it took the id. A fresh state folder
        for each id, so what one id left behind never answers for the next."""
        self.sd = tempfile.mkdtemp(dir=self.tmp)
        self.prompt = os.path.join(self.sd, 'task.md')
        with open(self.prompt, 'w') as f:
            f.write('task\n')
        self.env['STATE_DIR'] = self.sd
        if self.plain_part(rid):
            os.makedirs(os.path.join(self.sd, 'runs', rid), exist_ok=True)   # a folder is there: only the id decides
            RF.probe_log(os.path.join(self.sd, 'runs', rid), 'claude-code')    # and the probe's log line
        rr = self.loop('run-role', 'fixer', f'--run={rid}', '--prompt-file', self.prompt, '--id', 'f1')
        pr = self.loop('probe-result', f'--run={rid}', '--launcher', 'claude-code', '--pass', '--note', 'synthetic')
        hs = self.loop('hunt-skills', f'--run={rid}')
        took = (rr.returncode == 0, pr.returncode == 0, hs.returncode == 0)
        refused = ('may hold only' in rr.stderr, 'a run id' in pr.stderr, 'a run id' in hs.stderr)
        return took, refused, (rr, pr, hs)


class OneRunIdRule(Base):
    def test_every_good_run_id_is_taken_by_all_three(self):
        for rid in GOOD:
            with self.subTest(rid=rid):
                took, _, outs = self.three(rid)
                self.assertEqual(took, (True, True, True), [o.stderr[-300:] for o in outs])
                self.assertTrue(os.path.isfile(os.path.join(self.sd, 'runs', rid, 'probes', 'claude-code.json')))

    def test_every_bad_run_id_is_refused_by_all_three_before_anything_starts(self):
        for rid in BAD:
            with self.subTest(rid=rid):
                took, refused, outs = self.three(rid)
                self.assertEqual(took, (False, False, False), [o.stdout[-300:] for o in outs])
                self.assertEqual(refused, (True, True, True), [o.stderr[-300:] for o in outs])
                self.assertEqual(self.runs(), [rid] if self.plain_part(rid) else [], 'no folder was made')
                self.assertFalse(os.path.exists(os.path.join(self.sd, 'activity')), 'nothing was registered')

    def test_the_item_witness(self):
        took, refused, _ = self.three('_R1')
        self.assertEqual((took, refused), ((False, False, False), (True, True, True)))

    def test_the_v031_round_takes_the_same_rule(self):
        for rid, ok in (('R1', True), ('_R1', False), ('R' + 'x' * 64, False)):
            with self.subTest(rid=rid):
                r = self.loop('run-role', 'fixer', f'--round={rid}', '--prompt-file', self.prompt, '--id', 'f1')
                self.assertEqual(r.returncode == 0, ok, r.stderr)


class RoleIdRule(Base):
    def test_a_role_id_the_watch_cannot_register_is_refused(self):
        os.makedirs(os.path.join(self.sd, 'runs', 'R1'))
        for mid, ok in (('f' * 64, True), ('f' * 65, False), ('_f1', False), ('.f1', False), ('f1', True)):
            with self.subTest(mid=mid):
                r = self.loop('run-role', 'fixer', '--run=R1', '--prompt-file', self.prompt, f'--id={mid}')
                self.assertEqual(r.returncode == 0, ok, r.stderr)
                if not ok:
                    self.assertIn('may hold only', r.stderr)


def load_loop():
    spec = importlib.util.spec_from_file_location('loop_under_test', LOOP)
    mod = importlib.util.module_from_spec(spec)
    old = os.environ.get('LOOP_CONFIG')
    os.environ['LOOP_CONFIG'] = os.devnull
    try:
        spec.loader.exec_module(mod)
    finally:
        if old is None:
            os.environ.pop('LOOP_CONFIG', None)
        else:
            os.environ['LOOP_CONFIG'] = old
    return mod


class LinearTime(unittest.TestCase):
    def test_long_runs_of_each_repeated_character_are_refused_fast(self):
        L = load_loop()
        for ch in 'a._-':
            for tail in ('', '/', ' '):
                text = 'R' + ch * 200000 + tail
                t = time.monotonic()
                self.assertIsNone(L.RUN_ID.fullmatch(text))
                self.assertLess(time.monotonic() - t, 0.5, repr(ch + tail))


if __name__ == '__main__':
    unittest.main()
