#!/usr/bin/env python3
"""timeshift.py --edges runs the caller's tests at "risky wall-clock moments in the next year: either side of year
and month ends" (edge_instants: a month start, UTC, plus 13 h before, 30 min before or 30 min after), and names each
moment in its report. These rows hold that the clock a test sees during an edge run is that moment, for every
moment, when each run takes time. The runner is python3 as in test_timeshift: the test file reads the shifted clock
(time.time() + SHIFT_MS / 1000), writes it to a log, and takes one second, as a real test file takes time.
Run: cd gates && python3 -E -s -m unittest test_timeshift_edge_clock -v"""
import hermetic  # noqa: F401
import datetime as dt, os, unittest
import test_timeshift as T

SEEN = ('import os, time\n'
        'ms = int(os.environ.get("SHIFT_MS", "0"))\n'
        'if ms:\n'
        '    with open(os.path.join(os.path.dirname(__file__), "seen.log"), "a") as f:\n'
        '        f.write(str(time.time() + ms / 1000) + "\\n")\n'
        'time.sleep(1)\n')
OFFSETS = (dt.timedelta(hours=-13), dt.timedelta(minutes=-30), dt.timedelta(minutes=30))


def off_by(seen):
    """Seconds from the clock a test saw to the nearest edge moment (a month start, UTC, plus one of OFFSETS)."""
    at = dt.datetime.fromtimestamp(seen, dt.timezone.utc)
    starts = []
    for k in (-1, 0, 1):
        y, m = at.year + (at.month - 1 + k) // 12, (at.month - 1 + k) % 12 + 1
        starts.append(dt.datetime(y, m, 1, tzinfo=dt.timezone.utc))
    return min(abs((s + o - at).total_seconds()) for s in starts for o in OFFSETS)


class EdgeClock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = T.Repo()
        T.TP.write(f'{r.wt}/tests/seen.py', SEEN)
        cls.rc, cls.out = r.run('--shifts', '1', '--edges', 'tests/seen.py')
        with open(f'{r.wt}/tests/seen.log') as f:
            cls.seen = [float(x) for x in f.read().split()]

    def test_every_edge_run_sees_its_moment(self):
        self.assertGreater(len(self.seen), 10, self.out)
        self.assertEqual([round(off_by(s)) for s in self.seen if off_by(s) > 5], [], self.out)

    def test_control_the_first_edge_run_sees_its_moment(self):
        self.assertLess(off_by(self.seen[0]), 5, self.out)



# The rows below drive main() in this process with only the first two of edge_instants' moments, so each takes
# seconds: the second moment runs after shift 0, shift +1 and the first moment, each taking 3 s or more, and a run
# that sees its moment is within 1.5 s of it (the time a process takes to start, with room for a busy machine).
def run_main(m, wt, *args):
    import contextlib, io
    from unittest import mock
    out, every = io.StringIO(), m.edge_instants
    with mock.patch.object(m, 'edge_instants', lambda now: every(now)[:2]), \
            mock.patch('sys.argv', ['timeshift.py', '--worktree', wt, '--shifts', '1', '--edges', *args]), \
            contextlib.redirect_stdout(out):
        try:
            m.main()
        except SystemExit as e:
            return e.code, out.getvalue()
    return None, out.getvalue()


class EdgeClockPerFile(unittest.TestCase):
    """Under --cmd one edge moment runs the command once per test file: the second file sees the moment too, when the
    first file takes 3 s."""
    def test_the_second_file_of_an_edge_moment_sees_the_moment(self):
        import json, sys
        r = T.Repo()
        T.TP.write(f'{r.wt}/tests/slow.py', SEEN.replace('time.sleep(1)', 'time.sleep(3)'))
        T.TP.write(f'{r.wt}/tests/quick.py', SEEN.replace('time.sleep(1)', 'pass'))
        m = T.load_timeshift()
        rc, out = run_main(m, r.wt, '--cmd', json.dumps([sys.executable, '{files}']), '--probe-cmd',
                           json.dumps([sys.executable, 'tests/now.py']), 'tests/slow.py', 'tests/quick.py')
        self.assertEqual(rc, 0, out)
        with open(f'{r.wt}/tests/seen.log') as f:
            seen = [float(x) for x in f.read().split()]
        # SEEN writes only when SHIFT_MS is set, so only at the edges: at each moment slow.py, then quick.py.
        self.assertEqual(len(seen), 4, out)
        self.assertEqual([round(off_by(s), 1) for s in seen if off_by(s) > 1.5], [], out)


# A stand-in vitest: when SHIFT_MS is set, writes the clock it sees as it starts (Date.now(), which the clock shim
# shift.mjs moves by SHIFT_MS), writes a report in which app/a.test.ts passed, and takes 3 s.
SEEN_VITEST = r"""
import fs from 'node:fs';
const ms = Number(process.env.SHIFT_MS || 0);
if (ms) fs.appendFileSync('seen.log', String(Date.now() / 1000) + '\n');
const out = process.argv.find((a) => a.startsWith('--outputFile=')).slice('--outputFile='.length);
fs.writeFileSync(out, JSON.stringify({testResults: [{name: process.cwd() + '/app/a.test.ts', status: 'passed',
  assertionResults: [{status: 'passed', fullName: 't', title: 't'}]}]}));
const end = Date.now() + 3000; while (Date.now() < end) {}
"""


@unittest.skipUnless(T.NODE, 'node not found (NODE22_BIN, NODE_BIN_DIR or PATH)')
class EdgeClockVitest(unittest.TestCase):
    """Without --cmd each edge moment starts vitest once: it starts at the moment too."""
    def test_every_vitest_edge_run_sees_its_moment(self):
        r = T.Repo()
        T.TP.write(f'{r.wt}/node_modules/vitest/vitest.mjs', SEEN_VITEST)
        m = T.load_timeshift()
        m.NODE = T.NODE
        rc, out = run_main(m, r.wt, 'app/a.test.ts')
        self.assertEqual(rc, 0, out)
        with open(f'{r.wt}/seen.log') as f:
            seen = [float(x) for x in f.read().split()]
        self.assertEqual(len(seen), 2, out)
        self.assertEqual([round(off_by(s), 1) for s in seen if off_by(s) > 1.5], [], out)


if __name__ == '__main__':
    unittest.main()
