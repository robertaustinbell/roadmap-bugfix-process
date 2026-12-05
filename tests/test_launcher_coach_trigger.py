"""launchers/README.md: claude-code.sh and codex.sh started any other way than by scripts/loop.py run-role "refuse and
exit 2". The one other start they let through is the Coach's, by scripts/coach/watch.py, which names a one-time start
record of its own in COACH_START (watch.py coach_start_record). The rows start each launcher with a stand-in agent
first on PATH (it writes a marker and exits), ROOT a temp folder, and none of run-role's variables.
Regression test for self-run R20261204-2 D-43, with its neighbours (each property of the start record).
Run from the repo root: python3 -I -m unittest discover -s tests -p test_launcher_coach_trigger.py
"""
import importlib.util
import os
import shutil
import subprocess as sp
import tempfile
import time
import unittest

os.environ['LOOP_CONFIG'] = os.devnull
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAUNCHERS = (('claude-code.sh', 'claude'), ('codex.sh', 'codex'))
spec = importlib.util.spec_from_file_location('watch_under_test', os.path.join(ROOT, 'scripts', 'coach', 'watch.py'))
W = importlib.util.module_from_spec(spec)
spec.loader.exec_module(W)


class StartNotFromRunRole(unittest.TestCase):
    def setUp(self):
        self.d = os.path.realpath(tempfile.mkdtemp(prefix='launcher-'))
        self.addCleanup(shutil.rmtree, self.d, True)
        os.makedirs(os.path.join(self.d, 'bin'))
        for _, binary in LAUNCHERS:
            stub = os.path.join(self.d, 'bin', binary)
            with open(stub, 'w') as f:
                f.write(f'#!/bin/sh\necho started >> "{self.d}/STUB-RAN"\n')
            os.chmod(stub, 0o755)
        self.c = {'dir': os.path.join(self.d, 'state', 'activity')}

    def start(self, launcher='claude-code.sh', **extra):
        marker = os.path.join(self.d, 'STUB-RAN')
        if os.path.exists(marker):
            os.remove(marker)
        env = {'PATH': os.path.join(self.d, 'bin') + ':/usr/bin:/bin', 'HOME': self.d, 'ROOT': self.d,
               'CODEX_BIN': os.path.join(self.d, 'bin', 'codex'), **extra}
        p = sp.run(['bash', os.path.join(ROOT, 'launchers', launcher), 'some-model', 'a prompt'], capture_output=True,
                   text=True, env=env, timeout=60)
        return p.returncode, os.path.exists(marker), p.stderr

    def refused(self, launcher, **extra):
        rc, ran, err = self.start(launcher, **extra)
        self.assertFalse(ran, 'the agent command started')
        self.assertEqual(rc, 2, err)
        return err

    def each(self):
        for launcher, _ in LAUNCHERS:
            with self.subTest(launcher=launcher):
                yield launcher

    # the witness rows
    def test_a_start_by_hand_that_sets_coach_trigger_is_refused(self):
        for launcher in self.each():
            self.assertIn('no start record', self.refused(launcher, COACH_TRIGGER='anything'))

    def test_control_a_start_by_hand_without_coach_trigger_is_refused(self):
        for launcher in self.each():
            self.assertIn('refused: this process was not started by scripts/loop.py run-role.', self.refused(launcher))

    # the start record watch.py writes
    def test_control_a_start_with_a_record_from_watch_runs_the_coach_once(self):
        for launcher in self.each():
            rec = W.coach_start_record(self.c)
            rc, ran, err = self.start(launcher, COACH_TRIGGER='active', COACH_START=rec)
            self.assertTrue(ran, err)
            self.assertFalse(os.path.exists(rec), 'the record was not removed')
            self.refused(launcher, COACH_TRIGGER='active', COACH_START=rec)

    def record_is_refused(self, rec):
        for launcher in self.each():
            self.refused(launcher, COACH_TRIGGER='active', COACH_START=rec)

    def test_a_record_whose_text_is_not_its_name_is_refused(self):
        rec = W.coach_start_record(self.c)
        with open(rec, 'w') as f:
            f.write('0' * 32)
        self.record_is_refused(rec)

    def test_a_record_others_can_read_or_write_is_refused(self):
        for mode in (0o640, 0o604, 0o620, 0o602):
            with self.subTest(mode=oct(mode)):
                rec = W.coach_start_record(self.c)
                os.chmod(rec, mode)
                self.record_is_refused(rec)

    def test_a_record_in_a_folder_others_can_write_is_refused(self):
        rec = W.coach_start_record(self.c)
        os.chmod(os.path.dirname(rec), 0o777)
        self.addCleanup(os.chmod, os.path.dirname(rec), 0o700)
        self.record_is_refused(rec)

    def test_an_old_record_is_refused(self):
        rec = W.coach_start_record(self.c)
        old = time.time() - 11 * 60
        os.utime(rec, (old, old))
        self.record_is_refused(rec)

    def test_a_record_outside_a_coach_start_folder_is_refused(self):
        rec = W.coach_start_record(self.c)
        other = os.path.join(self.d, 'elsewhere')
        os.makedirs(other, mode=0o700)
        moved = os.path.join(other, os.path.basename(rec))
        os.rename(rec, moved)
        self.record_is_refused(moved)

    def test_a_link_to_a_record_is_refused(self):
        rec = W.coach_start_record(self.c)
        name = 'f' * 32
        with open(rec) as f:
            text = f.read()
        os.rename(rec, os.path.join(os.path.dirname(rec), name))
        with open(os.path.join(os.path.dirname(rec), name), 'w') as f:
            f.write(name)
        link = os.path.join(os.path.dirname(rec), text)
        os.symlink(os.path.join(os.path.dirname(rec), name), link)
        self.record_is_refused(link)

    def test_a_record_name_that_is_not_32_hex_letters_is_refused(self):
        d = os.path.dirname(W.coach_start_record(self.c))
        for name in ('x' * 32, 'A' * 32, 'a' * 31, 'a' * 33):
            with self.subTest(name=name):
                p = os.path.join(d, name)
                fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(fd, 'w') as f:
                    f.write(name)
                self.record_is_refused(p)

    def test_a_relative_or_missing_record_is_refused(self):
        rec = W.coach_start_record(self.c)
        self.record_is_refused(os.path.relpath(rec, self.d))
        self.record_is_refused(os.path.join(os.path.dirname(rec), 'a' * 32))
        self.record_is_refused('')

    # watch.py's side
    def test_watch_writes_a_private_record_holding_its_own_name(self):
        rec = W.coach_start_record(self.c)
        self.assertEqual(os.stat(rec).st_mode & 0o777, 0o600)
        self.assertEqual(os.stat(os.path.dirname(rec)).st_mode & 0o777, 0o700)
        with open(rec) as f:
            self.assertEqual(f.read(), os.path.basename(rec))
        self.assertNotEqual(rec, W.coach_start_record(self.c))

    def test_watch_removes_records_no_launcher_took(self):
        rec = W.coach_start_record(self.c)
        old = time.time() - W.START_RECORD_TTL - 60
        os.utime(rec, (old, old))
        W.coach_start_record(self.c)
        self.assertFalse(os.path.exists(rec))


if __name__ == '__main__':
    unittest.main()
