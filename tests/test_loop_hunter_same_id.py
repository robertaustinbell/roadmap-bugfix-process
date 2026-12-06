"""loop.py run-role: two starts of one Hunter id never lose a run's output.

scripts/loop.py: "a hunter never overwrites another run"; a Hunter's output moves into <run folder>/hunt/<id>/ when it
exits. A second start of an id that is still running is refused before its agent starts; the first run's output
lands. The same holds for a finder's findings/<id>/. A run that was killed leaves no claim behind.
Regression test for self-run R20261204-1 D-10, with its neighbours.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_loop_hunter_same_id.py
"""
import glob
import json
import os
import signal
import subprocess as sp
import sys
import time
import unittest
import run_folder as RF  # a whole repo profile before each run-role --run start

from test_loop import LOOP, RoleBase, exe


class TwoStartsOfOneHunterId(RoleBase):
    def setUp(self):
        super().setUp()
        self.gate = os.path.join(self.tmp, 'gate')
        os.makedirs(self.gate)
        self.env['TMPDIR'] = self.tmp            # the private output folders are made here, and removed with it
        # a stand-in agent: writes its run.json, says it started, and waits until the test lets it end
        exe(self.agent, f"""
            echo '{{"run_status": "ok", "by": "'$$'"}}' > "$OUT/run.json"
            touch "{self.gate}/started-$$"
            n=0; while [ ! -e "{self.gate}/go-$$" ] && [ $n -lt 300 ]; do sleep 0.1; n=$((n+1)); done
        """)

    def argv(self, role='hunter', hid='same-id', *extra):
        where = ['--round', 'R1'] if role == 'finder' else ['--run', 'RUN1']
        argv = [sys.executable, '-I', LOOP, 'run-role', role, *where, '--id', hid, '--prompt-file', self.prompt, *extra]
        RF.prepare(self.sd, argv)
        return argv

    def start(self, role='hunter', hid='same-id'):
        return sp.Popen(self.argv(role, hid), env=self.env, stdout=sp.PIPE, stderr=sp.PIPE, text=True)

    def started(self, n):
        for _ in range(300):
            got = sorted(glob.glob(os.path.join(self.gate, 'started-*')), key=os.path.getmtime)
            if len(got) >= n:
                return [g.rsplit('-', 1)[1] for g in got]
            time.sleep(0.1)
        self.fail(f'{n} agent(s) did not start')

    def let_end(self, agent_pid, proc):
        open(os.path.join(self.gate, f'go-{agent_pid}'), 'w').close()
        out, err = proc.communicate(timeout=60)
        return proc.returncode, out, err

    def run_json(self, *parts):
        with open(os.path.join(self.sd, *parts, 'run.json')) as f:
            return json.load(f)

    def refused_while_first_runs(self, role, parts, *extra):
        first = self.start(role)
        a = self.started(1)[0]
        second = sp.run(self.argv(role, 'same-id', *extra), env=self.env, capture_output=True, text=True, timeout=60)
        self.assertNotEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertIn('is still running', second.stderr)
        self.assertNotIn('Traceback', second.stderr)
        rc1, out1, err1 = self.let_end(a, first)
        self.assertEqual(rc1, 0, err1)
        self.assertIn('its output is now in', out1)
        self.assertEqual(len(glob.glob(os.path.join(self.gate, 'started-*'))), 1, 'the second agent never started')
        self.assertEqual(self.run_json(*parts)['by'], a, 'the first run\'s output is the one that landed')

    def test_a_second_start_while_the_first_runs_loses_no_output(self):
        self.refused_while_first_runs('hunter', ('runs', 'RUN1', 'hunt', 'same-id'))

    def test_a_second_finder_start_while_the_first_runs_is_refused(self):
        self.refused_while_first_runs('finder', ('rounds', 'R1', 'findings', 'same-id'))

    def test_a_detached_second_start_while_the_first_runs_is_refused(self):
        self.refused_while_first_runs('hunter', ('runs', 'RUN1', 'hunt', 'same-id'),
                                      '--pid-file', os.path.join(self.sd, 'second.pid'), '--detach')

    def test_a_run_that_was_killed_leaves_no_claim_behind(self):
        first = self.start()
        a = self.started(1)[0]
        first.send_signal(signal.SIGKILL)
        first.communicate(timeout=60)
        os.kill(int(a), signal.SIGKILL)
        again = self.start()
        b = [p for p in self.started(2) if p != a][0]
        rc, out, err = self.let_end(b, again)
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.run_json('runs', 'RUN1', 'hunt', 'same-id')['by'], b)

    def test_output_written_by_hand_during_a_run_is_not_overwritten_and_the_run_says_where_its_own_is(self):
        first = self.start()
        a = self.started(1)[0]
        final = os.path.join(self.sd, 'runs', 'RUN1', 'hunt', 'same-id')
        os.makedirs(final)
        with open(os.path.join(final, 'run.json'), 'w') as f:
            f.write('{"by": "hand"}')
        rc, out, err = self.let_end(a, first)
        self.assertNotIn('Traceback', err)
        self.assertNotEqual(rc, 0)
        self.assertIn('nothing was overwritten', out)
        self.assertEqual(self.run_json('runs', 'RUN1', 'hunt', 'same-id'), {'by': 'hand'})
        kept = out.split("this run's output stays in ", 1)[1].split(';', 1)[0]
        with open(os.path.join(kept, 'run.json')) as f:
            self.assertEqual(json.load(f)['by'], a)

    def test_control_two_starts_with_different_ids_both_land(self):
        procs = [self.start('hunter', hid) for hid in ('id-one', 'id-two')]
        for agent_pid in self.started(2):
            open(os.path.join(self.gate, f'go-{agent_pid}'), 'w').close()
        for p in procs:
            out, err = p.communicate(timeout=60)
            self.assertEqual(p.returncode, 0, err)
        for hid in ('id-one', 'id-two'):
            self.assertEqual(self.run_json('runs', 'RUN1', 'hunt', hid)['run_status'], 'ok')

    def test_control_a_start_after_the_first_ended_is_refused_as_before(self):
        first = self.start()
        rc, out, err = self.let_end(self.started(1)[0], first)
        self.assertEqual(rc, 0, err)
        again = sp.run(self.argv(), env=self.env, capture_output=True, text=True, timeout=60)
        self.assertNotEqual(again.returncode, 0)
        self.assertIn('already has output', again.stderr)


if __name__ == '__main__':
    unittest.main()
