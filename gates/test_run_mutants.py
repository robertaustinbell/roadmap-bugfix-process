#!/usr/bin/env python3
"""Tests for run_mutants.py itself (2026-12-01): the list still matches the scripts, a mutant is a temp copy and never
the real file, and the temp folder is removed when a run is interrupted. Fast: no mutant is run here.
Run: python3 -m unittest test_run_mutants -v"""
import hermetic  # noqa: F401  (first: the commands these tests start read no loop.env; see hermetic.py)
import hashlib, os, subprocess as sp, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_mutants as RM  # noqa: E402


def digest(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


class MutationList(unittest.TestCase):
    def test_every_listed_text_is_on_exactly_one_refusal_line(self):
        for script, line, _, tests in RM.CHECKS:
            with self.subTest(script=script, line=line):
                RM.find(script, line)          # asserts exactly one line
                self.assertTrue(tests)
                self.assertIn(script, RM.ENV_VAR)

    def test_no_check_is_listed_twice(self):
        keys = [(c[0], RM.find(c[0], c[1])[1]) for c in RM.CHECKS]
        self.assertEqual(len(keys), len(set(keys)))


class TempCopies(unittest.TestCase):
    def test_mutant_is_a_copy_and_the_real_script_is_not_edited(self):
        for script, line in (('prepost_check.py', "'{name} contains an em dash'"),
                             ('new_pr.py', 'R.attempt(G.story_checks, wt, head)'),
                             ('new_pr.py', "raise GateError('worktree dirty')"),
                             ('pr_facts.py', 'open PRs, the number one read asks for')):
            with self.subTest(script=script):
                before = digest(RM.source(script))
                with RM.copy_of(script, line) as (d, path):
                    self.assertNotEqual(os.path.realpath(path), os.path.realpath(RM.source(script)))
                    with open(path) as f, open(RM.source(script)) as g:
                        a, b = f.read().split('\n'), g.read().split('\n')
                    changed = [(x, y) for x, y in zip(a, b) if x != y]
                    self.assertEqual(len(a), len(b)); self.assertEqual(len(changed), 1, changed)
                    self.assertIn('(lambda *_: None)(', changed[0][0]); self.assertIn(line, changed[0][1])
                    for h in RM.HELPERS:
                        self.assertTrue(os.path.exists(os.path.join(d, h)) or h == script)
                self.assertFalse(os.path.exists(d))
                self.assertEqual(digest(RM.source(script)), before)

    def test_interrupted_run_removes_its_temp_folder(self):
        for stop in (KeyboardInterrupt, SystemExit, RuntimeError):
            for line in (None, "'{name} contains an em dash'"):
                with self.subTest(stop=stop.__name__, mutant=bool(line)):
                    before = digest(RM.source('prepost_check.py'))
                    with self.assertRaises(stop):
                        with RM.copy_of('prepost_check.py', line) as (d, path):
                            self.assertTrue(os.path.exists(path))
                            raise stop()
                    self.assertFalse(os.path.exists(d))
                    self.assertEqual(digest(RM.source('prepost_check.py')), before)

    def test_sigterm_becomes_an_exit_that_unwinds(self):
        with self.assertRaises(SystemExit) as cm:
            RM._terminated(15, None)
        self.assertEqual(cm.exception.code, 143)


# Run in a fresh Python, started with the flags each row names: load run_mutants.py, then call one step of it.
STOPS = r"""
import importlib.util, subprocess, sys
spec = importlib.util.spec_from_file_location('run_mutants_under_test', sys.argv[1])
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
step = sys.argv[2]
if step == 'control':
    m.run_tests = lambda script, path, tests: subprocess.CompletedProcess([], 1, '', 'a seeded test failed')
if step == 'main-bad-row':   # the whole run, with one listed text that is on no refusal line; nothing caught here
    m.CHECKS = [('prepost_check.py', 'a text that sits on no line of the script', 'none', ['test_x.T.test_y'])]
    sys.exit(m.main())
try:
    if step == 'control':
        m.control()
    elif step == 'find-none':
        m.find('prepost_check.py', 'a text that sits on no line of the script')
    elif step == 'find-two':
        m.find('prepost_check.py', "res('FAIL'")
    else:
        print('found line', m.find('prepost_check.py', "'{name} contains an em dash'")[1] + 1)
except BaseException as e:
    print('STOPPED:', type(e).__name__, e)
else:
    print('NOT STOPPED')
"""


def outcome(step, *flags):
    p = sp.run([sys.executable, *flags, '-I', '-c', STOPS, os.path.join(HERE, 'run_mutants.py'), step],
               capture_output=True, text=True, timeout=120, cwd=HERE)
    return p.stdout + p.stderr


class StopsHoldUnderPythonO(unittest.TestCase):
    """A failing control run, and a listed text on no refusal line or on two, stop the run with and without -O / -OO
    (python -O strips `assert`; self-run R20261204-2 D-10)."""
    FLAGS = ((), ('-O',), ('-OO',))

    def test_a_failing_control_run_stops_the_run_and_prints_no_pass_line(self):
        for flags in self.FLAGS:
            with self.subTest(flags=flags):
                out = outcome('control', *flags)
                self.assertIn('STOPPED: SystemExit control run of prepost_check.py failed', out)
                self.assertNotIn('NOT STOPPED', out)
                self.assertNotIn('seeded tests pass on an unmutated copy', out)

    def test_a_listed_text_on_no_refusal_line_stops_the_run(self):
        for flags in self.FLAGS:
            with self.subTest(flags=flags):
                self.assertIn('STOPPED: RuntimeError prepost_check.py: the text', outcome('find-none', *flags))

    def test_a_listed_text_on_two_refusal_lines_stops_the_run(self):
        for flags in self.FLAGS:
            with self.subTest(flags=flags):
                out = outcome('find-two', *flags)
                self.assertIn('STOPPED: RuntimeError', out)
                self.assertNotIn('NOT STOPPED', out)

    def test_a_listed_text_on_no_refusal_line_ends_the_whole_run_with_one_line_and_status_1(self):
        for flags in self.FLAGS:
            with self.subTest(flags=flags):
                p = sp.run([sys.executable, *flags, '-I', '-c', STOPS, os.path.join(HERE, 'run_mutants.py'),
                            'main-bad-row'], capture_output=True, text=True, timeout=120, cwd=HERE)
                self.assertEqual(p.returncode, 1)
                self.assertEqual(p.stdout, '')
                self.assertEqual(p.stderr.splitlines(), ["prepost_check.py: the text 'a text that sits on no line of "
                                                         "the script' is on 0 refusal lines, not one (lines [])"])

    def test_control_a_text_on_exactly_one_refusal_line_is_found(self):
        for flags in self.FLAGS:
            with self.subTest(flags=flags):
                out = outcome('find-one', *flags)
                self.assertIn('found line', out)
                self.assertIn('NOT STOPPED', out)


if __name__ == '__main__':
    unittest.main()
