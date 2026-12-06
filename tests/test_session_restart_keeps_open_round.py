"""session.py: a round open when the owner stops the session is still recorded by its own pass-done
(test_session.PassDoneNeedsTheOpenRound.test_control_the_open_round_is_recorded_even_after_stop), and no second round
opens while one is open (may_open). These rows hold the same when the owner starts a new session before that round's
pass-done: the open round is not erased by the start. `start` is refused while the session on file has a round open,
and names the round; the owner closes it with its pass-done first (self-run R20261205-4 D-19, option 1 of the
question draft).
Run from the repo root: python3 -I -m unittest discover -s tests -p test_session_restart_keeps_open_round.py"""
import json
import os
import unittest

import test_session as T


class StartAfterStopMidRound(T.PassDoneNeedsTheOpenRound):
    def stopped_mid_round_then_started(self):
        self.automated()
        self.run_('round-opened', 'R1')
        self.run_('stop', '--by', 'austin')
        return self.run_('start', '--mode', 'automated', '--by', 'austin', '--request', 'go again')

    def test_the_open_round_is_still_recorded_by_its_pass_done_after_a_new_start(self):
        self.stopped_mid_round_then_started()
        r = self.run_('pass-done', 'R1')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('R1', self.state()['rounds'])

    def test_a_second_round_does_not_open_while_the_first_is_open(self):
        self.stopped_mid_round_then_started()
        r = self.run_('may-open-round')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_the_start_is_refused_by_the_round_and_writes_nothing(self):
        self.automated()
        self.run_('round-opened', 'R1')
        self.run_('stop', '--by', 'austin')
        before = self.raw()
        r = self.run_('start', '--mode', 'manual', '--by', 'austin', '--request', 'x', '--kinds', 'security')
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn('round R1 is still open; close it with pass-done first', r.stderr)
        self.assertEqual(self.raw(), before, 'a refused start writes nothing')

    def test_an_expired_session_with_a_round_open_refuses_the_start_too(self):
        self.automated()
        self.run_('round-opened', 'R1')
        st = self.state()
        st['started_epoch'] -= 15 * 86400
        with open(os.path.join(self.tmp.name, 'session.json'), 'w') as f:
            json.dump(st, f)
        r = self.run_('start', '--mode', 'automated', '--by', 'austin', '--request', 'go again')
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn('round R1 is still open', r.stderr)

    def test_after_the_rounds_pass_done_a_new_start_works(self):
        self.stopped_mid_round_then_started()
        self.assertEqual(self.run_('pass-done', 'R1').returncode, 0)
        r = self.run_('start', '--mode', 'automated', '--by', 'austin', '--request', 'go again')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.state()['rounds'], self.state()['round_in_progress']), ([], None))

    def test_control_with_no_open_round_a_new_start_after_stop_works(self):
        self.automated()
        self.run_('stop', '--by', 'austin')
        r = self.run_('start', '--mode', 'automated', '--by', 'austin', '--request', 'go again')
        self.assertEqual(r.returncode, 0, r.stderr)


for _name in [n for n in dir(T.PassDoneNeedsTheOpenRound) if n.startswith('test_')]:
    setattr(StartAfterStopMidRound, _name, None)   # the harness only


if __name__ == '__main__':
    unittest.main()
