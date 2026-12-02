"""runlog.py: every run-log line gets its time from the clock, and the log has one home, the run folder."""
import json
import os
import shutil
import subprocess as sp
import sys
import tempfile
import unittest

os.environ['LOOP_CONFIG'] = os.devnull  # never read a real loop.env in tests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import runlog as RL  # noqa: E402

T0 = 1796188199          # 2026-12-02T05:09:59Z


class RunLog(unittest.TestCase):
    def setUp(self):
        self.sd = tempfile.mkdtemp(prefix='runlog-state-')
        self.addCleanup(shutil.rmtree, self.sd, True)
        self.env = {'STATE_DIR': self.sd}
        self.log = os.path.join(os.path.realpath(self.sd), 'runs', 'R1', 'RUN-LOG.md')

    def add(self, *argv, now=T0):
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = RL.main(['add', *argv], environ=self.env, now=lambda: now)
        return rc, out.getvalue()

    def lines(self):
        with open(self.log) as f:
            return [ln for ln in f.read().splitlines() if ln.startswith('- ')]

    def test_the_time_is_the_clocks_in_utc_and_the_line_lands_in_the_run_folder(self):
        rc, out = self.add('Mapper exit 0: MAP: BUILT', '--run', 'R1')
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.lines(), ['- 2026-12-02T05:09:59Z Mapper exit 0: MAP: BUILT'])
        self.assertEqual(out.strip(), self.lines()[0])
        self.assertFalse(os.path.exists(os.path.join(self.sd, 'RUN-LOG.md')), 'never at the top of the state folder')

    def test_a_workaround_line_carries_the_word_the_coach_counts(self):
        self.add('first', '--run', 'R1')
        self.add('preflight asked for a tool no card needs', '--run', 'R1', '--workaround', now=T0 + 61)
        self.assertEqual(self.lines()[1], '- 2026-12-02T05:11:00Z WORKAROUND: preflight asked for a tool no card needs')
        self.assertEqual(len(self.lines()), 2, 'lines are appended, never replaced')

    def test_one_call_is_one_line(self):
        self.add('two\nlines\t and   spaces', '--run', 'R1')
        self.assertEqual(self.lines(), ['- 2026-12-02T05:09:59Z two lines and spaces'])

    def test_with_no_run_named_it_takes_the_run_the_session_has_open(self):
        rc, out = self.add('nothing open')
        self.assertEqual(rc, 2)
        self.assertIn('nothing was written', out)
        with open(os.path.join(self.sd, 'session.json'), 'w') as f:
            json.dump({'round_in_progress': 'R1'}, f)
        self.assertEqual(self.add('found it')[0], 0)
        self.assertEqual(len(self.lines()), 1)

    def test_after_pass_done_the_line_goes_to_the_newest_run_and_the_output_says_so(self):
        os.makedirs(os.path.join(self.sd, 'runs', 'R1'))
        with open(os.path.join(self.sd, 'session.json'), 'w') as f:      # as session.py pass-done leaves it
            json.dump({'round_in_progress': None, 'rounds': ['R0', 'R1', '../x', 'R2-no-folder']}, f)
        rc, out = self.add('Coach report read; 3 items answered')
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.lines(), ['- 2026-12-02T05:09:59Z Coach report read; 3 items answered'])
        self.assertEqual(out.splitlines()[0], self.lines()[0])
        self.assertIn('no run is open, so the line went to the newest run the session recorded, R1', out.splitlines()[1])
        rc, out = self.add('named', '--run', 'R1')
        self.assertEqual(len(out.splitlines()), 1, 'a named run needs no note')
        with open(os.path.join(self.sd, 'session.json'), 'w') as f:
            json.dump({'round_in_progress': None, 'rounds': []}, f)
        rc, out = self.add('nowhere to go')
        self.assertEqual(rc, 2)
        self.assertIn('has recorded none', out)

    def test_bad_input_writes_nothing(self):
        for argv in (['x', '--run', '../R1'], ['x', '--run', '/abs'], ['  ', '--run', 'R1'], ['x', '--run=-R']):
            rc, out = self.add(*argv)
            self.assertEqual(rc, 2, argv)
        self.assertFalse(os.path.exists(self.log))
        self.env = {}
        self.assertEqual(self.add('x', '--run', 'R1')[0], 2, 'no STATE_DIR')

    def test_a_run_folder_that_links_out_of_the_state_folder_is_refused(self):
        outside = tempfile.mkdtemp(prefix='runlog-outside-')
        self.addCleanup(shutil.rmtree, outside, True)
        os.makedirs(os.path.join(self.sd, 'runs'))
        os.symlink(outside, os.path.join(self.sd, 'runs', 'R1'))
        rc, out = self.add('x', '--run', 'R1')
        self.assertEqual(rc, 2)
        self.assertEqual(os.listdir(outside), [])

    def test_the_command_line_reads_state_dir_and_the_real_clock(self):
        r = sp.run([sys.executable, '-I', os.path.join(ROOT, 'scripts', 'runlog.py'), 'add', 'from the shell', '--run', 'R1'],
                   env={'PATH': os.environ['PATH'], 'STATE_DIR': self.sd, 'LOOP_CONFIG': os.devnull},
                   capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(self.lines()[0], r'^- 20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ from the shell$')


if __name__ == '__main__':
    unittest.main()
