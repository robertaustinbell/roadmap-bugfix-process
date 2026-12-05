#!/usr/bin/env python3
"""Tests for timeshift.py with a caller's test command (--cmd, 2026-12-01). The runner is python3: a test file is a
small script that reads SHIFT_DAYS (the stand-in for a fake-clock variable a real runner would honour) and exits 1
once its dated value has passed. One planted dated test, one frozen control, and the three ways a run cannot be
measured: no probe, a probe whose clock does not move, a command that does not start. The vitest path is not run here.
Run: python3 -m unittest test_timeshift -v"""
import hermetic  # noqa: F401  (first: the commands these tests start read no loop.env; see hermetic.py)
import bisect, datetime as dt, importlib.util, json, os, shutil, subprocess as sp, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_prepost_check as TP  # noqa: E402  (sets SCRATCH; _tmp, git, write)

SCRIPT = os.environ.get('TIMESHIFT', os.path.join(HERE, 'timeshift', 'timeshift.py'))
NOW = 'import os, time\nnow = time.time() + int(os.environ.get("SHIFT_DAYS", "0")) * 86400 + int(os.environ.get("SHIFT_MS", "0")) / 1000\n'
DATED = NOW + 'import sys\nstart = float(open(os.path.join(os.path.dirname(__file__), "start")).read())\n' \
              'sys.exit(1 if now >= start + 20 * 86400 else 0)\n'          # fails from the twentieth day on
FROZEN = 'import sys\nsys.exit(0)\n'                                         # reads no clock
PROBE = NOW + 'print(int(now))\n'
STUCK = 'import time\nprint(int(time.time()))\n'                            # a runner that ignores the shift


class Repo:
    def __init__(self):
        import time
        self.t = TP._tmp('timeshift-')
        self.wt = f'{self.t}/wt'
        os.makedirs(self.wt)
        TP.git(self.wt, 'init', '-q')
        for name, text in (('tests/dated.py', DATED), ('tests/frozen.py', FROZEN), ('tests/now.py', PROBE),
                           ('tests/stuck.py', STUCK), ('tests/start', str(time.time()))):
            TP.write(f'{self.wt}/{name}', text)
        TP.git(self.wt, 'add', '.'); TP.git(self.wt, 'commit', '-q', '-m', 'tests')

    def run(self, *args, probe='tests/now.py', cmd=None):
        argv = [sys.executable, '-I', SCRIPT, '--worktree', self.wt]
        argv += ['--cmd', json.dumps(cmd or [sys.executable, '{files}'])]
        if probe:
            argv += ['--probe-cmd', json.dumps([sys.executable, probe])]
        p = sp.run(argv + list(args), capture_output=True, text=True, timeout=120)
        return p.returncode, p.stdout + p.stderr


def rd(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


class OtherRunner(unittest.TestCase):
    def test_planted_dated_test_is_found_and_bisected_to_its_day(self):
        rc, out = Repo().run('--shifts', '1,31', 'tests/dated.py', 'tests/frozen.py')
        self.assertEqual(rc, 1, out)
        self.assertIn('probe clock moved 400.0 days under +400', out)
        self.assertIn('Shift +1: 0 new failures', out); self.assertIn('Shift +31: 1 new failures', out)
        self.assertIn('## Dated failures', out)
        self.assertIn('(shift +20) `tests/dated.py` > (exit status 1)', out)
        self.assertNotIn('frozen.py', out.split('## Dated failures')[1])

    def test_tests_that_fail_with_no_shift_are_listed_by_name_and_not_counted(self):
        r = Repo()
        TP.write(f'{r.wt}/tests/broken.py', 'import sys\nsys.exit(1)\n')
        rc, out = r.run('--shifts', '1,31', 'tests/broken.py', 'tests/frozen.py')
        self.assertEqual(rc, 0, out)
        self.assertIn('Failing at shift 0 (not counted): 1\n- shift 0: `tests/broken.py` > (exit status 1)\n', out)
        self.assertIn('## No dated failures', out)
        self.assertNotIn('- shift 0:', Repo().run('--shifts', '1', 'tests/frozen.py')[1])

    def test_frozen_control_is_clean(self):
        rc, out = Repo().run('--shifts', '1,31,366', 'tests/frozen.py')
        self.assertEqual(rc, 0, out)
        self.assertIn('## No dated failures', out)

    def test_clock_env_formats_reach_the_command(self):
        r = Repo()
        TP.write(f'{r.wt}/tests/env.py', 'import os, sys\nd, s, f = os.environ["A"], os.environ["B"], os.environ["C"]\n'
                                         'sys.exit(1 if (d, s, f) == ("31", "2678400", "+2678400s") else 0)\n')
        rc, out = r.run('--shifts', '31', '--clock-env', 'A=days', '--clock-env', 'B=seconds', '--clock-env', 'C=faketime',
                        'tests/env.py')
        self.assertEqual(rc, 1, out)                 # the command saw all three values at shift +31, and only there
        self.assertIn('`tests/env.py` > (exit status 1)', out)

    # 2026-12-02, dry run R20261202-1: with a file list --days was ignored, known.json was not applied (a known artifact
    # was bisected test by test under load), and the report was written only at the end, so a run cut short left none.
    def test_days_gives_one_shift_with_a_file_list(self):
        rc, out = Repo().run('--days', '31', 'tests/dated.py', 'tests/frozen.py')
        self.assertEqual(rc, 1, out)
        self.assertIn('Shift +31: 1 new failures', out)
        self.assertNotIn('Shift +1:', out)
        self.assertIn('(shift +20) `tests/dated.py`', out)
        self.could_not_run(Repo().run('--days', '31', '--shifts', '1', 'tests/dated.py'), 'timeshift.py: give --days or --shifts, not both')

    def test_known_artifacts_are_skipped_with_a_file_list_and_never_bisected(self):
        r = Repo()
        counted = NOW + 'open(os.path.join(os.path.dirname(__file__), "runs.log"), "a").write("x")\n' + DATED.split(NOW, 1)[1]
        TP.write(f'{r.wt}/tests/counted.py', counted)
        TP.write(f'{r.t}/known.json', json.dumps({'files': {'tests/counted.py': 'keeps real time outside the shift'}}))
        rc, out = r.run('--days', '31', '--known', f'{r.t}/known.json', 'tests/counted.py')
        self.assertEqual(rc, 0, out)
        self.assertIn('Skipped as known artifacts (known.json): 1', out)
        self.assertIn('## No dated failures', out)
        self.assertEqual(rd(f'{r.wt}/tests/runs.log'), 'xx', 'run at 0 and at +31, and not bisected')
        os.remove(f'{r.wt}/tests/runs.log')
        rc, out = r.run('--days', '31', 'tests/counted.py')                    # the control: not on the default list
        self.assertEqual(rc, 1, out)
        self.assertGreater(len(rd(f'{r.wt}/tests/runs.log')), 2, 'bisected')

    def test_the_kits_own_known_list_applies_to_a_file_list(self):
        r = Repo()
        TP.write(f'{r.wt}/tests/worktree-guard.test.ts', DATED)                # a file known.json names; python runs it
        rc, out = r.run('--days', '31', 'tests/worktree-guard.test.ts')
        self.assertEqual(rc, 0, out)
        self.assertIn('Skipped as known artifacts (known.json): 1', out)
        self.could_not_run(r.run('--known', f'{r.t}/none.json', 'tests/frozen.py'), 'timeshift.py: the known-artifact list')

    def test_the_report_is_written_after_each_pass_so_a_run_cut_short_leaves_one(self):
        r = Repo()
        TP.write(f'{r.wt}/tests/killer.py', NOW + 'import signal\nif now > time.time() + 10 * 86400:\n'
                                              '    os.kill(os.getppid(), signal.SIGKILL)\n')
        report = f'{r.t}/timeshift.md'
        rc, out = r.run('--shifts', '1,31', '--report', report, 'tests/killer.py', 'tests/frozen.py')
        self.assertEqual(rc, -9, out)                                         # killed during the +31 pass
        text = rd(report)
        self.assertIn('Status: not finished: shift +1 has run; still to run: +31', text)
        self.assertIn('Shift +1: 0 new failures', text)
        self.assertEqual(json.loads(rd(report + '.json')), [])
        rc, out = r.run('--shifts', '1,31', '--report', report, 'tests/dated.py')
        self.assertEqual(rc, 1, out)
        text = rd(report)
        self.assertIn('Status: complete', text)
        self.assertEqual([x['file'] for x in json.loads(rd(report + '.json'))], ['tests/dated.py'])

    def could_not_run(self, rc_out, needle):
        rc, out = rc_out
        self.assertEqual(rc, 3, out)
        self.assertIn('COULD-NOT-RUN: ' + needle, out)
        self.assertIn('timeshift: could not run; this is not a clean run and not a dated failure (exit 3)', out)
        self.assertNotIn('No dated failures', out)

    def test_runner_whose_clock_does_not_move_is_could_not_run(self):
        self.could_not_run(Repo().run('tests/dated.py', probe='tests/stuck.py'),
                           "this runner cannot be clock-shifted this way: the probe's clock moved 0.0 days under a +400 day shift")

    def test_no_probe_is_could_not_run(self):
        self.could_not_run(Repo().run('tests/frozen.py', probe=None), '--cmd was given without --probe-cmd')

    def test_command_or_probe_that_does_not_start_is_could_not_run(self):
        r = Repo()
        self.could_not_run(r.run('tests/frozen.py', cmd=['no-such-runner-xyz', '{files}']), 'the test command did not start')
        self.could_not_run(r.run('tests/frozen.py', probe='tests/no-such-probe.py'), 'the probe did not print a Unix time at shift +0')

    def test_bad_arguments_are_could_not_run(self):
        r = Repo()
        self.could_not_run(r.run('tests/frozen.py', cmd=[sys.executable, 'x']), 'timeshift.py: --cmd needs exactly one "{files}" element')
        self.could_not_run(r.run('--suite'), '--suite is not available with --cmd')
        self.could_not_run(r.run('../outside.py'), 'timeshift.py: path')
        self.could_not_run(r.run('--clock-env', 'A=weeks', 'tests/frozen.py'), "timeshift.py: --clock-env 'A=weeks' is not NAME=FORMAT")
        p = sp.run([sys.executable, '-I', SCRIPT, '--worktree', r.wt, '--cmd', 'python3 {files}', 'tests/frozen.py'],
                   capture_output=True, text=True)
        self.could_not_run((p.returncode, p.stdout), 'timeshift.py: --cmd must be a JSON list of strings')

    # 2026-12-04, self-run R20261204-1 D-6: an edge moment is given in SHIFT_MS with SHIFT_DAYS 0, and the probe moved
    # the runner by whole days only, so a runner that read SHIFT_DAYS was never moved and the edges were reported clean.
    def edge_runner(self, r, now):
        """A dated test and a probe for a runner whose clock is `now` (python text that sets now from the environment)."""
        TP.write(f'{r.wt}/tests/dated_x.py', now + DATED.split(NOW, 1)[1])
        TP.write(f'{r.wt}/tests/now_x.py', now + 'print(int(now))\n')

    def test_edges_with_a_runner_that_reads_only_whole_days_is_could_not_run(self):
        for what, now, extra in (
                ('SHIFT_DAYS', 'import os, time\nnow = time.time() + float(os.environ.get("SHIFT_DAYS", "0")) * 86400\n', ()),
                ('--clock-env X=days', 'import os, time\nnow = time.time() + int(os.environ["X"]) * 86400\n', ('--clock-env', 'X=days')),
                ('SHIFT_MS to the hour', 'import os, time\nnow = time.time() + int(os.environ.get("SHIFT_DAYS", "0")) * 86400'
                                         ' + int(os.environ.get("SHIFT_MS", "0")) // 3600000 * 3600\n', ())):
            with self.subTest(runner=what):
                r = Repo()
                self.edge_runner(r, now)
                rc_out = r.run('--shifts', '1', '--edges', *extra, 'tests/dated_x.py', probe='tests/now_x.py')
                self.could_not_run(rc_out, '--edges: this runner does not reach the edge moments: probe clock moved 400.0 '
                                           'days under +400, but ')
                self.assertNotIn('Edge instants tried', rc_out[1])     # refused before any test ran
                rc, out = r.run('--shifts', '1,31', *extra, 'tests/dated_x.py', probe='tests/now_x.py')
                self.assertEqual(rc, 1, out)               # the control: without --edges the same runner is measured
                self.assertIn('(shift +20) `tests/dated_x.py`', out)

    def test_edges_with_a_runner_that_reads_the_offset_to_the_second_reach_the_far_edges(self):
        for what, now, extra in (
                ('SHIFT_DAYS + SHIFT_MS', NOW, ()),
                ('--clock-env X=seconds', 'import os, time\nnow = time.time() + int(os.environ["X"])\n', ('--clock-env', 'X=seconds')),
                ('--clock-env X=epoch', 'import os\nnow = float(os.environ["X"])\n', ('--clock-env', 'X=epoch'))):
            with self.subTest(runner=what):
                r = Repo()
                self.edge_runner(r, now)
                rc, out = r.run('--shifts', '1', '--edges', *extra, 'tests/dated_x.py', probe='tests/now_x.py')
                self.assertEqual(rc, 1, out)
                self.assertIn('days under SHIFT_MS=34605000000 (as at an edge moment)', out)
                self.assertNotIn('tests failing at one: 0', out)
                self.assertRegex(out.split('## Dated failures')[1], r'UTC \(edge\)\*\* +`tests/dated_x.py` > \(exit status 1\)')

    def test_vitest_that_is_not_there_is_could_not_run_not_a_finding(self):
        r = Repo()
        p = sp.run([sys.executable, '-I', SCRIPT, '--worktree', r.wt, 'tests/frozen.py'], capture_output=True, text=True)
        self.could_not_run((p.returncode, p.stdout), 'vitest wrote no JSON report at shift 0')


# 2026-12-04, self-run R20261204-2 D-11: under --cmd a failure was keyed by its exit status, so a runner that exits with
# its count of failing tests was bisected to the day its status first reached the last value seen, not to its first
# failing day. The runners below read the offset (SHIFT_DAYS + SHIFT_MS) as whole days.
DAYS = 'import os, sys\nday = int(os.environ.get("SHIFT_DAYS", "0")) + int(os.environ.get("SHIFT_MS", "0")) // 86400000\n'


def status_runner(*steps):
    """A test file that exits with the status of the last (day, status) step reached, 0 before the first."""
    return DAYS + 'sys.exit(max([0] + [s for d, s in %r if day >= d][-1:]))\n' % (list(steps),)


class CmdExitStatus(unittest.TestCase):
    """A file is one failure whatever exit status the command gives: shift 0, the bisect and the edge moments compare
    the file, and the report has one row for it."""
    def run_with(self, text, *args):
        r = Repo()
        TP.write(f'{r.wt}/tests/counted.py', text)
        return r.run(*args, 'tests/counted.py')

    @staticmethod
    def rows(out, name='tests/counted.py'):
        return [l for l in out.split('\n') if l.startswith('- **') and f'`{name}`' in l]

    def test_a_runner_whose_exit_status_counts_failures_is_bisected_to_the_first_failing_day(self):
        rc, out = self.run_with(status_runner((10, 1), (20, 2)), '--shifts', '31')
        self.assertEqual(rc, 1, out)
        self.assertIn('(shift +10) `tests/counted.py` > (exit status 2)', out)
        self.assertEqual(len(self.rows(out)), 1, out)

    def test_a_status_that_falls_after_the_first_failing_day_is_still_bisected_to_that_day(self):
        rc, out = self.run_with(status_runner((10, 2), (20, 1)), '--shifts', '31')
        self.assertEqual(rc, 1, out)
        self.assertIn('(shift +10) `tests/counted.py` > (exit status 1)', out)

    def test_a_file_found_at_two_shifts_with_two_statuses_is_one_row(self):
        rc, out = self.run_with(status_runner((10, 1), (20, 2)), '--shifts', '15,31')
        self.assertEqual(rc, 1, out)
        self.assertIn('(shift +10) `tests/counted.py` > (exit status 1)', out)
        self.assertEqual(len(self.rows(out)), 1, out)

    def test_a_file_that_fails_at_shift_0_is_not_counted_whatever_status_it_gives_later(self):
        rc, out = self.run_with(status_runner((0, 1), (20, 2)), '--shifts', '31')
        self.assertEqual(rc, 0, out)
        self.assertIn('Failing at shift 0 (not counted): 1\n- shift 0: `tests/counted.py` > (exit status 1)', out)
        self.assertIn('Shift +31: 0 new failures', out)
        self.assertEqual(self.rows(out), [], out)

    def test_a_file_failing_at_edge_moments_with_two_statuses_is_one_edge_row(self):
        rc, out = self.run_with(status_runner((100, 1), (200, 2)), '--shifts', '1', '--edges')
        self.assertEqual(rc, 1, out)
        self.assertIn('tests failing at one: 1', out)
        self.assertEqual(len(self.rows(out)), 1, out)
        self.assertRegex(self.rows(out)[0], r'UTC \(edge\)\*\* +`tests/counted.py` > \(exit status 1\)')

    def test_control_a_runner_with_one_failure_status_is_bisected_to_the_first_failing_day(self):
        rc, out = self.run_with(status_runner((10, 1)), '--shifts', '31')
        self.assertEqual(rc, 1, out)
        self.assertIn('(shift +10) `tests/counted.py` > (exit status 1)', out)


def load_timeshift():
    spec = importlib.util.spec_from_file_location('timeshift_under_test', SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


UTC = dt.timezone.utc


class EdgeWindow(unittest.TestCase):
    """edge_instants(now) holds every month start plus 13 h before, 30 min before and 30 min after that lies in
    (now, now + 366 days]: also when the window reaches into a second new year (self-run R20261204-2 D-12)."""
    T = load_timeshift()

    @staticmethod
    def every_moment(first_year, last_year):
        """All the moments of every month start from first_year to last_year, built without the window."""
        return sorted(dt.datetime(y, m, 1, tzinfo=UTC) + off for y in range(first_year, last_year + 1)
                      for m in range(1, 13) for off in (dt.timedelta(hours=-13), dt.timedelta(minutes=-30),
                                                        dt.timedelta(minutes=30)))

    def test_run_on_31_december_the_year_end_366_days_later_is_tried(self):
        got = self.T.edge_instants(dt.datetime(2026, 12, 31, 12, 0, tzinfo=UTC))
        for at in (dt.datetime(2027, 12, 31, 11, 0, tzinfo=UTC), dt.datetime(2027, 12, 31, 23, 30, tzinfo=UTC),
                   dt.datetime(2028, 1, 1, 0, 30, tzinfo=UTC)):
            self.assertIn(at, got)

    def test_run_on_30_december_the_moment_13_hours_before_the_year_end_in_the_window_is_tried(self):
        self.assertIn(dt.datetime(2027, 12, 31, 11, 0, tzinfo=UTC),
                      self.T.edge_instants(dt.datetime(2026, 12, 30, 11, 0, tzinfo=UTC)))

    def test_run_before_a_leap_year_end_the_window_of_366_days_is_kept(self):
        # 2027-12-31 23:00 + 366 days is 2028-12-31 23:00 (2028 is a leap year): the 23:30 and 00:30 moments are past it
        got = self.T.edge_instants(dt.datetime(2027, 12, 31, 23, 0, tzinfo=UTC))
        self.assertIn(dt.datetime(2028, 12, 31, 11, 0, tzinfo=UTC), got)
        self.assertNotIn(dt.datetime(2028, 12, 31, 23, 30, tzinfo=UTC), got)
        self.assertIn(dt.datetime(2027, 12, 31, 23, 30, tzinfo=UTC), got)

    def test_every_hour_of_2026_to_2028_gets_exactly_the_moments_in_its_window(self):
        moments = self.every_moment(2025, 2031)
        now = dt.datetime(2026, 1, 1, tzinfo=UTC)
        while now.year < 2029:
            with self.subTest(now=now):
                lo = bisect.bisect_right(moments, now)
                hi = bisect.bisect_right(moments, now + dt.timedelta(days=366))
                self.assertEqual(self.T.edge_instants(now), moments[lo:hi])
            now += dt.timedelta(hours=1)

    def test_a_moment_at_now_is_not_kept_and_one_at_the_window_end_is(self):
        now = dt.datetime(2026, 12, 31, 23, 30, tzinfo=UTC)                 # a moment itself
        got = self.T.edge_instants(now)
        self.assertNotIn(now, got)
        self.assertEqual(got[0], dt.datetime(2027, 1, 1, 0, 30, tzinfo=UTC))
        now = dt.datetime(2026, 12, 31, 0, 30, tzinfo=UTC)                  # 366 days on is 2028-01-01 00:30
        self.assertEqual(self.T.edge_instants(now)[-1], dt.datetime(2028, 1, 1, 0, 30, tzinfo=UTC))

    def test_control_run_in_june_the_next_year_end_is_tried(self):
        got = self.T.edge_instants(dt.datetime(2026, 6, 15, 12, 0, tzinfo=UTC))
        for at in (dt.datetime(2026, 12, 31, 11, 0, tzinfo=UTC), dt.datetime(2026, 12, 31, 23, 30, tzinfo=UTC),
                   dt.datetime(2027, 1, 1, 0, 30, tzinfo=UTC)):
            self.assertIn(at, got)


# 2026-12-04, self-run R20261204-1 D-8: under a shift the shim made Date a class, and Date() called without new threw,
# so a test whose code stamps a string with Date() failed at every shift and was reported as a dated failure.
SHIM = os.path.join(HERE, 'timeshift', 'shift.mjs')
NODE = os.environ.get('NODE22_BIN') or shutil.which(
    'node', path=os.pathsep.join((os.environ.get('NODE_BIN_DIR') or '/opt/homebrew/opt/node@22/bin', os.environ.get('PATH', ''))))
DAY = 86400000
SHIM_PROGRAM = r"""
const out = {};
try { out.call = typeof Date(); out.callYear = new Date(Date()).getUTCFullYear(); out.callArgs = typeof Date(2020, 0, 1); }
catch (e) { out.call = 'throws ' + e.name; }
const d = new Date();
class Sub extends Date { tag() { return 'sub'; } }
const s = new Sub();
Object.assign(out, {
  made: typeof d, year: d.getUTCFullYear(), nowAhead: Date.now() - performance.timeOrigin - performance.now(),
  instance: d instanceof Date, ctor: d.constructor === Date, fixed: new Date(0).getTime(), utc: Date.UTC(2020, 0, 1),
  parse: Date.parse('2020-01-01T00:00:00Z'), sub: s instanceof Sub && s instanceof Date && s.tag() === 'sub',
  subYear: s.getUTCFullYear(), realYear: new Date(Date.now()).getUTCFullYear(),
});
console.log(JSON.stringify(out));
"""


def under_shim(**env):
    e = dict(os.environ, SHIFT_DAYS='0', SHIFT_MS='0', TZ='UTC', NODE_OPTIONS=f'--import {SHIM}')
    e.update({k: str(v) for k, v in env.items()})
    p = sp.run([NODE, '-e', SHIM_PROGRAM], env=e, capture_output=True, text=True, timeout=60)
    if p.returncode:
        raise AssertionError(f'node did not run: {p.stderr[-400:]}')
    return json.loads(p.stdout.strip().splitlines()[-1])


@unittest.skipUnless(NODE, 'node not found (NODE22_BIN, NODE_BIN_DIR or PATH)')
class Shim(unittest.TestCase):
    def test_date_called_without_new_returns_a_string_at_every_shift(self):
        for env in ({'SHIFT_DAYS': 1}, {'SHIFT_DAYS': 400}, {'SHIFT_MS': 400 * DAY + 45000000}, {'SHIFT_DAYS': 0}):
            with self.subTest(**env):
                got = under_shim(**env)
                self.assertEqual((got['call'], got.get('callArgs')), ('string', 'string'))

    def test_date_called_without_new_shows_the_shifted_time(self):
        got = under_shim(SHIFT_DAYS=400)
        self.assertEqual((got['call'], got.get('callYear')), ('string', got['year']))
        self.assertGreater(got['year'], under_shim()['year'])            # 400 days is always a later year

    def test_the_rest_of_date_behaves_as_before_under_a_shift(self):
        for env, ms in (({'SHIFT_DAYS': 400}, 400 * DAY), ({'SHIFT_MS': 400 * DAY + 45000000}, 400 * DAY + 45000000)):
            with self.subTest(**env):
                got = under_shim(**env)
                self.assertEqual(got['made'], 'object')
                self.assertLess(abs(got['nowAhead'] - ms), 60000)        # Date.now() is shifted by the offset
                self.assertTrue(got['instance']); self.assertTrue(got['ctor']); self.assertTrue(got['sub'])
                self.assertEqual((got['subYear'], got['realYear']), (got['year'], got['year']))
                self.assertEqual((got['fixed'], got['utc'], got['parse']), (0, 1577836800000, 1577836800000))

# 2026-12-04, self-run R20261204-2 (the twin of D-1 in presync_check.py): a vitest report in which no test ran was read
# as "no dated failure". A stand-in vitest (node_modules/vitest/vitest.mjs in the worktree) writes the report the
# row gives: {wt} becomes the worktree, "{at20}" becomes "failed" from day 20 on and "passed" before it.
FAKE_VITEST = r"""
import fs from 'node:fs';
const out = process.argv.find((a) => a.startsWith('--outputFile=')).slice('--outputFile='.length);
const day = Number(process.env.SHIFT_DAYS || 0) + Math.floor(Number(process.env.SHIFT_MS || 0) / 86400000);
const text = process.env.FAKE_REPORT.split('{wt}').join(process.cwd()).split('"{at20}"').join(day >= 20 ? '"failed"' : '"passed"');
fs.writeFileSync(out, text);
"""


def file_result(name, *statuses, status=None):
    tests = [{'status': s, 'fullName': f'{name} t{i}', 'title': f't{i}', 'failureMessages': ['boom'] if s != 'passed' else []}
             for i, s in enumerate(statuses)]
    return {'name': '{wt}/' + name, 'status': status or ('failed' if 'failed' in statuses else 'passed'),
            'assertionResults': tests}


@unittest.skipUnless(NODE, 'node not found (NODE22_BIN, NODE_BIN_DIR or PATH)')
class VitestReportWithNoTestThatRan(unittest.TestCase):
    """Without --cmd, a report in which no test of a named file ran is could-not-run (exit 3), at every shift."""
    def run_vitest(self, report, *files, args=('--shifts', '31')):
        r = Repo()
        TP.write(f'{r.wt}/node_modules/vitest/vitest.mjs', FAKE_VITEST)
        p = sp.run([sys.executable, '-I', SCRIPT, '--worktree', r.wt, *args, *(files or ('app/a.test.ts',))],
                   capture_output=True, text=True, timeout=300,
                   env=dict(os.environ, NODE22_BIN=NODE, FAKE_REPORT=json.dumps(report), SCRATCH=r.t))
        return p.returncode, p.stdout + p.stderr

    def refused(self, report, why, *files):
        rc, out = self.run_vitest(report, *files)
        self.assertEqual(rc, 3, out)
        self.assertIn('COULD-NOT-RUN: vitest at shift 0: ' + why, out)
        self.assertNotIn('No dated failures', out)

    def test_an_empty_or_missing_test_result_list_is_could_not_run(self):
        for report in ({'testResults': []}, {}, {'testResults': 'x'}, {'testResults': [1]}, []):
            with self.subTest(report=report):
                self.refused(report, 'the report holds no test result')

    def test_a_report_that_counts_no_test_that_passed_is_could_not_run(self):
        self.refused({'numTotalTests': 0, 'testResults': [file_result('app/a.test.ts', 'passed')]},
                     'the report counts no test that passed')
        self.refused({'numPassedTests': 0, 'testResults': [file_result('app/a.test.ts', 'passed')]},
                     'the report counts no test that passed')

    def test_a_named_file_the_report_does_not_list_or_whose_tests_were_all_skipped_is_could_not_run(self):
        self.refused({'testResults': [file_result('app/b.test.ts', 'passed')]}, 'no test ran in app/a.test.ts')
        self.refused({'testResults': [file_result('app/a.test.ts', 'skipped', 'todo')]}, 'no test ran in app/a.test.ts')
        self.refused({'testResults': [file_result('app/a.test.ts', 'passed'), file_result('app/b.test.ts', 'pending')]},
                     'no test ran in app/b.test.ts', 'app/a.test.ts', 'app/b.test.ts')

    def test_control_a_report_where_the_named_file_ran_is_measured(self):
        rc, out = self.run_vitest({'testResults': [file_result('app/a.test.ts', 'passed', 'skipped')]})
        self.assertEqual(rc, 0, out)
        self.assertIn('## No dated failures', out)
        dated = {'testResults': [{'name': '{wt}/app/a.test.ts', 'status': '{at20}', 'assertionResults': [
            {'status': '{at20}', 'fullName': 'a dated test', 'failureMessages': ['boom']}]}]}
        rc, out = self.run_vitest(dated)
        self.assertEqual(rc, 1, out)
        self.assertIn('(shift +20) `app/a.test.ts` > a dated test: boom', out)


if __name__ == '__main__':
    unittest.main()
