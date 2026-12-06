#!/usr/bin/env python3
"""Clauses of timeshift.py with a one-line mutant that every row of test_timeshift passes (self-run R20261205-4
D-27): the bad arguments below are could-not-run, the bisect dates a failure from day 1 as day 1, the iso and ms
--clock-env formats reach the command, the edge moments leave out a shift-0 failure and a known artifact, and a vitest
report with a failed file is measured. Each row fails when its clause is deleted or weakened in one line. The harness is test_timeshift's (Repo, the python3 runner, the
stand-in vitest). Run: cd gates && python3 -E -s -m unittest test_timeshift_clauses -v"""
import hermetic  # noqa: F401  (first: the commands these tests start read no loop.env)
import json, sys, unittest
import test_timeshift as T
from test_timeshift import Repo, TP, file_result

PY = sys.executable
SHIFT_1 = 'timeshift.py: --workers and every shift must be 1 or more'


def refused(case, rc_out, needle):
    T.OtherRunner.could_not_run(case, rc_out, needle)       # exit 3, the COULD-NOT-RUN line, no "No dated failures"


def rows(cls, table):
    """One test method per row: (name, arguments to Repo.run, keyword arguments, the could-not-run line)."""
    def make(args, kw, needle):
        return lambda self: refused(self, Repo().run(*args, **kw), needle)
    for name, args, kw, needle in table:
        setattr(cls, 'test_' + name, make(args, kw, needle))


class Arguments(unittest.TestCase):
    """timeshift.py:41-43 and :96, :186, :323-327: each argument below is could-not-run (exit 3)."""


OPTION = "timeshift.py: not a test file: "
rows(Arguments, [
    ('a_shift_of_0_is_could_not_run', ('--shifts', '0', 'tests/frozen.py'), {}, SHIFT_1),
    ('a_shift_of_0_before_a_shift_of_31_is_could_not_run', ('--shifts', '0,31', 'tests/frozen.py'), {}, SHIFT_1),
    ('a_shift_of_0_after_a_shift_of_31_is_could_not_run', ('--shifts', '31,0', 'tests/frozen.py'), {}, SHIFT_1),
    ('a_shift_of_minus_1_is_could_not_run', ('--shifts=-1', 'tests/frozen.py'), {}, SHIFT_1),
    ('days_0_is_could_not_run', ('--days', '0', 'tests/frozen.py'), {}, SHIFT_1),
    ('workers_0_is_could_not_run', ('--workers', '0', 'tests/frozen.py'), {}, SHIFT_1),
    ('workers_minus_1_is_could_not_run', ('--workers=-1', 'tests/frozen.py'), {}, SHIFT_1),
    ('suite_with_cmd_and_files_is_could_not_run', ('--suite', 'tests/frozen.py'), {}, '--suite is not available with --cmd'),
    ('a_file_name_that_reads_as_an_option_is_could_not_run', ('--', '-x'), {}, OPTION + "'-x'"),
    ('an_option_file_name_before_a_test_file_is_could_not_run', ('--', '-x', 'tests/frozen.py'), {}, OPTION + "'-x'"),
    ('an_option_file_name_after_a_test_file_is_could_not_run', ('--', 'tests/frozen.py', '-x'), {}, OPTION + "'-x'"),
    ('a_file_name_of_one_dash_is_could_not_run', ('--', '-'), {}, OPTION + "'-'"),
    ('a_file_name_that_is_the_days_option_is_could_not_run', ('--', '--days', '31'), {}, OPTION + "'--days'"),
    ('an_empty_first_element_in_cmd_is_could_not_run', ('tests/frozen.py',), {'cmd': ['', '{files}']},
     'timeshift.py: --cmd must be a JSON list of strings'),
    ('an_empty_middle_element_in_cmd_is_could_not_run', ('tests/frozen.py',), {'cmd': [PY, '', '{files}']},
     'timeshift.py: --cmd must be a JSON list of strings'),
    ('an_empty_last_element_in_cmd_is_could_not_run', ('tests/frozen.py',), {'cmd': [PY, '{files}', '']},
     'timeshift.py: --cmd must be a JSON list of strings'),
    ('an_empty_element_in_the_probe_cmd_is_could_not_run', ('--probe-cmd', json.dumps([PY, '']), 'tests/frozen.py'),
     {'probe': None},
     'timeshift.py: --probe-cmd must be a JSON list of strings'),
])


class KnownList(unittest.TestCase):
    """timeshift.py:333-338: a known-artifact list whose files key is not an object is could-not-run."""
    def check(self, files):
        r = Repo()
        TP.write(f'{r.t}/known.json', json.dumps({'files': files}))
        rc_out = r.run('--known', f'{r.t}/known.json', 'tests/frozen.py')
        refused(self, rc_out, f'timeshift.py: the known-artifact list {r.t}/known.json cannot be read (its files key is not an object)')

    def test_a_known_list_whose_files_is_text_is_could_not_run(self):
        self.check('tests/frozen.py')

    def test_a_known_list_whose_files_is_a_list_is_could_not_run(self):
        self.check(['tests/frozen.py'])

    def test_a_known_list_whose_files_is_a_number_is_could_not_run(self):
        self.check(3)


class Dating(unittest.TestCase):
    """timeshift.py:267 (bisect): the first shift in (0, hi] at which the test fails."""
    def test_a_test_failing_from_day_1_is_dated_day_1(self):
        r = Repo()
        TP.write(f'{r.wt}/tests/day1.py', T.DATED.replace('20 * 86400', '1 * 86400'))
        rc, out = r.run('--days', '31', 'tests/day1.py')
        self.assertEqual(rc, 1, out)
        self.assertIn('(shift +1) `tests/day1.py` > (exit status 1)', out)


class ClockEnv(unittest.TestCase):
    """timeshift.py:26-28 and :84-86: iso is the shifted moment as %Y-%m-%dT%H:%M:%SZ; ms is the offset in
    milliseconds (31 days is 2678400000). A file exits 1 when it sees the right value, so rc 1 means it got there."""
    def seen(self, pair, check):
        r = Repo()
        TP.write(f'{r.wt}/tests/env.py', 'import datetime as dt, os, sys, time\nv = os.environ["V"]\n' + check)
        return r.run('--shifts', '31', '--clock-env', pair, 'tests/env.py')

    def test_iso_is_the_shifted_moment_to_the_second(self):
        rc, out = self.seen('V=iso', 'try:\n    at = dt.datetime.strptime(v, "%Y-%m-%dT%H:%M:%SZ").replace('
                            'tzinfo=dt.timezone.utc).timestamp()\nexcept ValueError:\n    at = 0\n'
                            'sys.exit(1 if abs(at - (time.time() + 31 * 86400)) < 60 else 0)\n')
        self.assertEqual(rc, 1, out)

    def test_ms_is_the_offset_in_milliseconds(self):
        rc, out = self.seen('V=ms', 'sys.exit(1 if v == "2678400000" else 0)\n')
        self.assertEqual(rc, 1, out)


class EdgeFilters(unittest.TestCase):
    """timeshift.py:14-15, 29-30 and :393: at the edge moments a file that fails at shift 0 is not counted, and a
    known artifact is skipped."""
    def test_at_the_edge_moments_a_file_failing_at_shift_0_is_not_reported(self):
        r = Repo()   # exit status 1 from shift 0, 2 from day 100: the edge moments see the other status
        TP.write(f'{r.wt}/tests/always_fail.py', T.status_runner((0, 1), (100, 2)))
        rc, out = r.run('--shifts', '1', '--edges', 'tests/always_fail.py', 'tests/frozen.py')
        self.assertEqual(rc, 0, out)
        self.assertIn('tests failing at one: 0', out)
        self.assertIn('## No dated failures', out)

    def test_at_the_edge_moments_a_known_artifact_is_not_reported(self):
        r = Repo()
        TP.write(f'{r.t}/known.json', json.dumps({'files': {'tests/dated.py': 'a synthetic known artifact'}}))
        rc, out = r.run('--shifts', '1', '--edges', '--known', f'{r.t}/known.json', 'tests/dated.py', 'tests/frozen.py')
        self.assertEqual(rc, 0, out)
        self.assertIn('tests failing at one: 0', out)
        self.assertIn('## No dated failures', out)


DID_NOT_LOAD = {'name': '{wt}/app/b.test.ts', 'status': 'failed', 'assertionResults': [], 'message': 'boom'}


class VitestReports(T.VitestReportWithNoTestThatRan):
    """timeshift.py:196-198, :211 and :228-229: a report with a failed file is measured even when it counts no test
    that passed or no test at all; a file with status failed and no assertion results is listed as a failure."""
    def test_a_report_with_a_failed_file_and_no_test_that_passed_is_measured(self):
        rc, out = self.run_vitest({'numPassedTests': 0, 'testResults': [file_result('app/a.test.ts', 'failed')]})
        self.assertEqual(rc, 0, out)
        self.assertIn('Failing at shift 0 (not counted): 1\n- shift 0: `app/a.test.ts` > app/a.test.ts t0', out)

    def test_a_report_with_a_failed_file_and_no_test_at_all_is_measured(self):
        rc, out = self.run_vitest({'numTotalTests': 0, 'testResults': [dict(DID_NOT_LOAD, name='{wt}/app/a.test.ts')]})
        self.assertEqual(rc, 0, out)
        self.assertIn('Failing at shift 0 (not counted): 1\n- shift 0: `app/a.test.ts` > (file did not load)', out)

    def test_a_file_that_fails_to_load_is_listed_as_a_failure(self):
        rc, out = self.run_vitest({'testResults': [file_result('app/a.test.ts', 'passed'), DID_NOT_LOAD]})
        self.assertEqual(rc, 0, out)
        self.assertIn('Failing at shift 0 (not counted): 1\n- shift 0: `app/b.test.ts` > (file did not load)', out)

    def test_a_file_that_passed_with_no_assertion_results_is_not_listed_as_a_failure(self):
        rc, out = self.run_vitest({'testResults': [file_result('app/a.test.ts', 'passed'),
                                                   dict(DID_NOT_LOAD, status='passed')]})
        self.assertEqual(rc, 0, out)
        self.assertIn('Failing at shift 0 (not counted): 0\n', out)


for _name in [n for n in dir(T.VitestReportWithNoTestThatRan) if n.startswith('test_')]:
    setattr(VitestReports, _name, None)   # the harness only: its own rows run in test_timeshift


if __name__ == '__main__':
    unittest.main()
