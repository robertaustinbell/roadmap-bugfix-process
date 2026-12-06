import no_agents  # noqa: F401  (first: no agent command from the environment reaches a test)
import json
import os

os.environ['LOOP_CONFIG'] = os.devnull  # never read a real loop.env in tests
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, 'scripts', 'coordinator', 'session.py')


class Base(unittest.TestCase):
    WATCH = os.path.join(ROOT, 'scripts', 'coach', 'watch.py')

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = dict(os.environ, STATE_DIR=self.tmp.name, OWNERS='austin,brad')
        self.env.pop('COACH_CMD', None)

    def run_(self, *args):
        return subprocess.run([sys.executable, '-I', S, *args], env=self.env, capture_output=True, text=True)

    def state(self):
        with open(os.path.join(self.tmp.name, 'session.json')) as f:
            return json.load(f)

    def watch(self, *args):
        return subprocess.run([sys.executable, '-I', self.WATCH, *args], env=self.env, capture_output=True, text=True)


class Session(Base):

    def test_nothing_runs_before_the_owner_starts_it(self):
        self.assertEqual(self.run_('gate').returncode, 1)
        self.assertEqual(self.run_('may-open-round').returncode, 1)
        self.assertNotEqual(self.run_('round-opened', 'R1').returncode, 0)

    def test_only_an_owner_can_start_stop_or_request(self):
        r = self.run_('start', '--mode', 'automated', '--by', 'someone', '--request', 'go')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('not an owner', r.stderr)
        self.run_('start', '--mode', 'automated', '--by', 'austin', '--request', 'go')
        self.assertNotEqual(self.run_('request', '--by', 'bot', 'x').returncode, 0)
        self.assertNotEqual(self.run_('stop', '--by', 'bot').returncode, 0)
        self.assertEqual(self.state()['status'], 'active')

    def test_automated_runs_rounds_until_stopped(self):
        self.assertEqual(self.run_('start', '--mode', 'automated', '--by', 'austin',
                                   '--request', 'find bugs, health code first').returncode, 0)
        self.assertEqual(self.state()['request_verbatim'], 'find bugs, health code first')
        for rnd in ('R1', 'R2'):
            self.assertEqual(self.run_('may-open-round').returncode, 0)
            self.assertEqual(self.run_('round-opened', rnd).returncode, 0)
            self.assertEqual(self.run_('may-open-round').returncode, 1, 'one round at a time')
            self.assertEqual(self.run_('pass-done', rnd).returncode, 0)
        self.assertEqual(self.state()['status'], 'active')
        self.run_('stop', '--by', 'austin', '--reason', 'done for now')
        self.assertEqual(self.run_('may-open-round').returncode, 1)
        self.assertEqual(self.run_('gate').returncode, 1)

    def test_manual_needs_a_scope_and_runs_one_pass(self):
        r = self.run_('start', '--mode', 'manual', '--by', 'austin', '--request', 'just look')
        self.assertIn('needs a scope', r.stderr)
        self.assertEqual(self.run_('start', '--mode', 'manual', '--by', 'austin', '--request',
                                   'only security issues', '--kinds', 'security',
                                   '--finders', 'trail-of-bits').returncode, 0)
        self.assertEqual(self.state()['scope']['kinds'], ['security'])
        self.run_('round-opened', 'R1')
        self.run_('pass-done', 'R1')
        self.assertEqual(self.state()['status'], 'done')
        self.assertEqual(self.run_('may-open-round').returncode, 1)
        self.assertEqual(self.run_('round-opened', 'R2').returncode, 1)

    def test_a_manual_start_takes_the_owners_scope_words_before_any_map_and_the_areas_after_it(self):
        r = self.run_('plan-areas', 'sleep-import')
        self.assertIn('no active session', r.stderr)
        r = self.run_('start', '--mode', 'manual', '--by', 'austin', '--request', 'go', '--scope', '  ')
        self.assertIn('needs a scope', r.stderr)
        self.assertEqual(self.run_('start', '--mode', 'manual', '--by', 'austin', '--request', 'go',
                                   '--scope', 'the sleep import code').returncode, 0)
        st = self.state()
        self.assertEqual((st['start_scope'], st['scope']['areas']), ('the sleep import code', []))
        self.assertNotEqual(self.run_('plan-areas', ' , ').returncode, 0)
        r = self.run_('plan-areas', 'sleep-import, sleep-sync', '--exclude', 'ios', '--agreed', 'two areas, break-it')
        self.assertEqual(r.returncode, 0, r.stderr)
        st = self.state()
        self.assertEqual(st['scope']['areas'], ['sleep-import', 'sleep-sync'])
        self.assertEqual(st['scope']['exclude'], ['ios'])
        self.assertEqual((st['agreed'], st['start_scope'], st['request_verbatim']),
                         ('two areas, break-it', 'the sleep import code', 'go'))
        self.assertEqual(self.run_('plan-areas', 'value-editing', 'value-display,value-grading').returncode, 0)
        self.assertEqual(self.state()['scope']['areas'], ['value-editing', 'value-display', 'value-grading'],
                         'ids given with spaces are taken like ids given with commas')
        self.assertEqual(self.run_('may-open-round').returncode, 0)

    def test_open_prs_keep_the_follow_up_running_after_stop(self):
        self.run_('start', '--mode', 'manual', '--by', 'austin', '--request', 'iPhone app only',
                  '--areas', 'ios-app')
        self.run_('round-opened', 'R1')
        self.run_('pass-done', 'R1')
        self.run_('prs', '2')
        self.assertEqual(self.run_('gate').returncode, 1, 'the Coordinator that opened R1 is still registered')
        self.watch('end', 'coordinator', '--id', 'R1')          # its close, step 17
        self.assertEqual(self.run_('gate').returncode, 0, 'follow up on PRs Brad has not addressed')
        self.assertEqual(self.run_('may-open-round').returncode, 1, 'but never a new round')
        self.run_('prs', '0')
        self.assertEqual(self.run_('gate').returncode, 1)

    def test_a_second_start_is_refused(self):
        self.run_('start', '--mode', 'automated', '--by', 'austin', '--request', 'go')
        r = self.run_('start', '--mode', 'manual', '--by', 'brad', '--request', 'x', '--areas', 'a')
        self.assertIn('already active', r.stderr)

    def test_requests_are_kept_until_a_plan_takes_them(self):
        self.assertNotEqual(self.run_('request', '--by', 'austin', 'sleep import').returncode, 0,
                            'a request with no session would never run')
        self.run_('start', '--mode', 'automated', '--by', 'austin', '--request', 'go')
        self.run_('request', '--by', 'brad', 'look at the sleep import code', '--areas', 'sleep-import')
        st = json.loads(self.run_('status').stdout)
        self.assertEqual([r['text'] for r in st['open_requests']], ['look at the sleep import code'])
        self.run_('taken', 'R1')
        self.assertEqual(json.loads(self.run_('status').stdout)['open_requests'], [])

    def test_automated_session_expires_after_max_rounds(self):
        self.env['SESSION_MAX_ROUNDS'] = '2'
        self.run_('start', '--mode', 'automated', '--by', 'austin', '--request', 'go')
        for rnd in ('R1', 'R2'):
            self.run_('round-opened', rnd)
            self.run_('pass-done', rnd)
            self.watch('end', 'coordinator', '--id', rnd)       # the Coordinator ends its watch at each close
        r = self.run_('may-open-round')
        self.assertEqual(r.returncode, 1)
        self.assertIn('expired', r.stdout)
        self.assertEqual(self.run_('gate').returncode, 1)
        self.assertEqual(json.loads(self.run_('status').stdout)['session']['status'], 'expired')
        self.run_('prs', '1')
        self.assertEqual(self.run_('gate').returncode, 0, 'open PRs still get follow-up')
        self.assertEqual(self.run_('start', '--mode', 'automated', '--by', 'austin',
                                   '--request', 'again').returncode, 0, 'the owner can start a new one')

    def test_automated_session_expires_after_max_days(self):
        self.run_('start', '--mode', 'automated', '--by', 'austin', '--request', 'go')
        st = self.state()
        st['started_epoch'] -= 15 * 86400
        with open(os.path.join(self.tmp.name, 'session.json'), 'w') as f:
            json.dump(st, f)
        r = self.run_('may-open-round')
        self.assertIn('older than 14 days', r.stdout)
        self.env['SESSION_MAX_DAYS'] = '30'
        self.assertEqual(self.run_('may-open-round').returncode, 0)

    def test_answer_to_a_human_review_item_reaches_the_decider_once(self):
        self.assertNotEqual(self.run_('answer', 'HR-1', '--by', 'mallory', '--words', 'x').returncode, 0)
        self.assertNotEqual(self.run_('answer', 'not-an-id', '--by', 'austin', '--words', 'x').returncode, 0)
        r = self.run_('answer', 'HR-20261103-1', '--by', 'austin', '--choice', '1',
                      '--words', 'Brad: yes, add the spellings that equal mIU/L')
        self.assertEqual(r.returncode, 0, r.stderr)
        open_ = json.loads(self.run_('answers').stdout)
        self.assertEqual([x['item'] for x in open_], ['HR-20261103-1'])
        self.assertEqual(open_[0]['words'], 'Brad: yes, add the spellings that equal mIU/L')
        self.assertEqual(self.run_('answer-used', 'HR-20261103-1', '--round', 'R2').returncode, 0)
        self.assertEqual(json.loads(self.run_('answers').stdout), [])
        self.assertNotEqual(self.run_('answer-used', 'HR-9', '--round', 'R2').returncode, 0)
        with open(os.path.join(self.tmp.name, 'owner-talk.jsonl')) as f:
            talk = [json.loads(x) for x in f]
        self.assertEqual(talk[-1]['kind'], 'answer')
        self.assertEqual(talk[-1]['item'], 'HR-20261103-1')

    def test_say_logs_owner_talk_and_checks_owner_names(self):
        self.assertEqual(self.run_('say', '--who', 'owner', '--name', 'austin', '--kind', 'kit-approval',
                                   '--words', 'ok, use the new kit').returncode, 0)
        self.assertNotEqual(self.run_('say', '--who', 'owner', '--name', 'eve', '--kind', 'start',
                                      '--words', 'go').returncode, 0)

    def test_owner_talk_counts_as_activity_for_the_coach(self):
        self.run_('start', '--mode', 'automated', '--by', 'austin', '--request', 'go')
        self.assertTrue(os.path.isdir(os.path.join(self.tmp.name, 'activity')))
        self.assertIn('active', self.watch('status').stdout, 'the start registers the Coordinator')
        self.run_('stop', '--by', 'austin')
        self.assertIn('cooldown', self.watch('status').stdout, 'and with nobody working, owner talk still counts')


class CoordinatorIsWatchedFromTheStart(Base):
    """session.py registers the Coordinator with the Coach watch when a session starts and when a run opens."""

    def markers(self):
        d = os.path.join(self.tmp.name, 'activity')
        return sorted(n for n in os.listdir(d) if n.startswith('coordinator--')) if os.path.isdir(d) else []

    def test_start_registers_the_coordinator_before_any_run_is_open(self):
        self.assertEqual(self.watch('status').stdout.strip(), 'idle')
        r = self.run_('start', '--mode', 'manual', '--by', 'austin', '--request', 'look', '--scope', 'the forms')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('watch: the Coordinator is registered as coordinator--session', r.stdout)
        self.assertEqual(self.markers(), ['coordinator--session.json'])
        self.assertEqual(self.watch('status').stdout.strip(), 'active')

    def test_round_opened_registers_the_run_and_leaves_one_marker(self):
        self.run_('start', '--mode', 'manual', '--by', 'austin', '--request', 'look', '--scope', 'the forms')
        before = time.time()
        r = self.run_('round-opened', 'R20261202-1')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('watch: the Coordinator is registered as coordinator--R20261202-1', r.stdout)
        self.assertEqual(self.markers(), ['coordinator--R20261202-1.json'])
        with open(os.path.join(self.tmp.name, 'activity', 'coordinator--R20261202-1.json')) as f:
            self.assertLess(abs(json.load(f)['t'] - before), 5, 'the marker is written when the run opens')
        self.assertEqual(json.loads(self.watch('status', '--json').stdout)['working'], ['coordinator'])
        # the Coordinator ends its own watch at close, by the id the script used
        self.watch('end', 'coordinator', '--id', 'R20261202-1')
        self.assertEqual(self.watch('status').stdout.strip(), 'cooldown')

    def test_a_refused_open_registers_nothing(self):
        r = self.run_('round-opened', 'R1')                     # no session
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.markers(), [])

    def test_a_run_id_that_is_not_a_plain_name_is_refused_and_nothing_opens(self):
        self.run_('start', '--mode', 'manual', '--by', 'austin', '--request', 'look', '--scope', 'the forms')
        for bad in ('../x', 'a b', '-R1', 'a/b'):
            r = self.run_('round-opened', bad)
            self.assertNotEqual(r.returncode, 0, bad)
        self.assertIsNone(self.state()['round_in_progress'])
        self.assertEqual(self.markers(), ['coordinator--session.json'])

    def test_stop_before_any_run_ends_the_session_marker(self):
        self.run_('start', '--mode', 'automated', '--by', 'austin', '--request', 'go')
        self.run_('stop', '--by', 'austin')
        self.assertEqual(self.markers(), [])


class PassDoneNeedsTheOpenRound(Base):
    """pass-done records the close of the round that is open now; with no round open it is refused, records nothing
    and ends nothing (runlog.py and manifest.py send later lines to the newest round it recorded)."""

    def automated(self):
        self.assertEqual(self.run_('start', '--mode', 'automated', '--by', 'austin', '--request', 'go').returncode, 0)

    def manual(self):
        self.assertEqual(self.run_('start', '--mode', 'manual', '--by', 'austin', '--request', 'only security issues',
                                   '--kinds', 'security').returncode, 0)

    def raw(self):
        with open(os.path.join(self.tmp.name, 'session.json'), 'rb') as f:
            return f.read()

    def assert_refused_and_unchanged(self, rnd):
        before = self.raw()
        r = self.run_('pass-done', rnd)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn('no round is open', r.stderr)
        self.assertEqual(r.stdout, '')
        self.assertEqual(self.raw(), before, 'a refused pass-done writes nothing')

    def test_a_round_never_opened_is_refused(self):
        self.automated()
        self.run_('round-opened', 'R1')
        self.assertEqual(self.run_('pass-done', 'R1').returncode, 0)
        self.assert_refused_and_unchanged('R0')
        self.assertEqual(self.state()['rounds'], ['R1'])

    def test_before_any_round_nothing_is_recorded(self):
        self.automated()
        self.assert_refused_and_unchanged('R1')
        self.assertEqual(self.state()['rounds'], [])

    def test_an_id_round_opened_refuses_is_refused(self):
        self.automated()
        for bad in ('bad id/..', '../x', ''):
            self.assert_refused_and_unchanged(bad)
        self.assertEqual(self.state()['rounds'], [])

    def test_a_manual_session_is_not_ended_by_a_pass_done_before_its_round(self):
        self.manual()
        self.assert_refused_and_unchanged('R1')
        st = self.state()
        self.assertEqual((st['status'], st['rounds']), ('active', []))
        self.assertNotIn('done_at', st)
        self.assertEqual(self.run_('may-open-round').returncode, 0, 'the pass can still run')

    def test_a_second_pass_done_of_a_closed_round_is_refused(self):
        self.manual()
        self.run_('round-opened', 'R1')
        self.assertEqual(self.run_('pass-done', 'R1').returncode, 0)
        self.assertEqual(self.state()['status'], 'done')
        self.assert_refused_and_unchanged('R1')
        self.assertEqual(self.state()['rounds'], ['R1'])

    def test_a_round_other_than_the_open_one_is_refused(self):
        self.automated()
        self.run_('round-opened', 'R1')
        before = self.raw()
        r = self.run_('pass-done', 'R2')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('open round is R1, not R2', r.stderr)
        self.assertEqual(self.raw(), before)

    def test_an_empty_open_round_is_no_open_round_as_round_opened_reads_it(self):
        # round-opened (may_open) reads a round_in_progress that is empty as no round open; pass-done reads it the
        # same way, so an empty value written into session.json is not a round pass-done can record or close.
        self.manual()
        path = os.path.join(self.tmp.name, 'session.json')
        st = self.state()
        st['round_in_progress'] = ''
        with open(path, 'w') as f:
            json.dump(st, f)
        self.assertEqual(self.run_('may-open-round').returncode, 0, 'round-opened reads it as no round open')
        for rnd in ('', 'R1'):
            with self.subTest(round=rnd):
                self.assert_refused_and_unchanged(rnd)
        st = self.state()
        self.assertEqual((st['status'], st['rounds']), ('active', []))

    def test_control_the_open_round_is_recorded_even_after_stop(self):
        self.automated()
        self.run_('round-opened', 'R1')
        self.run_('stop', '--by', 'austin')
        r = self.run_('pass-done', 'R1')
        self.assertEqual(r.returncode, 0, r.stderr)
        st = self.state()
        self.assertEqual((st['rounds'], st['round_in_progress'], st['status']), (['R1'], None, 'stopped'))

    def test_control_a_manual_pass_ends_the_session(self):
        self.manual()
        self.run_('round-opened', 'R1')
        r = self.run_('pass-done', 'R1')
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'recorded R1; session done'))


if __name__ == '__main__':
    unittest.main()
