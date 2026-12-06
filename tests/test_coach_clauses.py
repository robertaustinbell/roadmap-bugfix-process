"""Clauses of scripts/coach/items.py and scripts/coach/watch.py that keep one reply per item and role, make a role's
end or renewal count as activity, let one tick run at a time, and keep the Coach's start record private, fresh and
handed to the Coach, each held by one row that fails when the clause is removed (the hand mutants of self-run
R20261205-4, test-strength on coach). Harness: tests/test_coach_watch.py.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_coach_clauses.py"""
import no_agents  # noqa: F401
import fcntl, json, os, subprocess as sp, sys, time, unittest

import test_coach_watch as T

W = T.W


class Replies(T.Items):
    """items.py:15: "Replies are append-only and one per item: a second reply to the same item is refused"."""
    def setUp(self):
        super().setUp()
        T.put(self.items, json.dumps({'id': 'C-5', 'to': 'decider', 'suggestion': 'another'}) + '\n', mode='a')
        self.resp = os.path.join(self.tmp, 'coach-responses.jsonl')

    def reply(self, item):
        return self.items_cli('reply', item, 'applied', '--role', 'decider', '--note', 'done in this run')

    def test_a_reply_to_one_item_does_not_refuse_a_reply_to_another(self):
        self.assertEqual(self.reply('C-1').returncode, 0)
        r = self.reply('C-5')
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_reply_waits_for_the_lock_and_then_sees_a_reply_written_meanwhile(self):
        with open(self.resp, 'a+') as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            p = sp.Popen([sys.executable, '-I', T.ITEMS, 'reply', 'C-1', 'applied', '--role', 'decider', '--note', 'n'],
                         env=self.env, stdout=sp.PIPE, stderr=sp.PIPE, text=True)
            deadline = time.time() + 3      # a reply that does not take the lock ends well inside this, even on a busy machine
            while p.poll() is None and time.time() < deadline:
                time.sleep(0.1)
            waiting = p.poll() is None
            f.write(json.dumps({'item': 'C-1', 'role': 'decider', 'reply': 'applied', 'note': 'first'}) + '\n')
            f.flush()
        out, err = p.communicate(timeout=30)
        self.assertTrue(waiting, 'the reply did not wait for the lock')
        self.assertNotEqual(p.returncode, 0, out)
        self.assertIn('already replied', err)

    def test_control_a_second_reply_to_the_same_item_is_refused(self):
        self.assertEqual(self.reply('C-1').returncode, 0)
        r = self.reply('C-1')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('already replied', r.stderr)


class Activity(T.Base):
    """watch.py:221-236 (status) and the comments on end and renew: a role ending, or a renewed marker, moves the last
    activity to that time, so the cool-down runs from then."""
    def old_last(self):
        W.write_json(os.path.join(self.c['dir'], 'last.json'), {'t': time.time() - 3600})

    def test_a_role_that_ends_starts_the_cool_down(self):
        W.begin(self.c, 'decider', 'd1')
        self.old_last()
        W.end(self.c, 'decider', 'd1')
        self.assertEqual(W.status(self.c)['status'], 'cooldown')

    def test_a_renewed_marker_moves_the_last_activity_to_now(self):
        W.begin(self.c, 'decider', 'd1')
        self.old_last()
        self.assertEqual(W.renew(self.c, 'decider'), 1)
        self.assertGreater(W.last_activity(self.c, time.time()), time.time() - 60)

    def test_control_a_role_that_begins_is_active(self):
        W.begin(self.c, 'decider', 'd1')
        self.assertEqual(W.status(self.c)['status'], 'active')


class OneTick(T.Base):
    """watch.py:305-311: one tick at a time; a tick that cannot take .tick.lock returns busy."""
    def test_a_tick_while_another_holds_the_lock_is_busy(self):
        W.begin(self.c, 'decider', 'd1')
        with open(os.path.join(self.c['dir'], '.tick.lock'), 'w') as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            self.assertEqual(W.tick(self.c), 'busy')

    def test_control_a_tick_with_the_lock_free_is_not_busy(self):
        W.begin(self.c, 'decider', 'd1')
        self.assertNotEqual(W.tick(self.c), 'busy')



class StartRecord(T.Base):
    """watch.py coach_start_record and tick: the Coach's one-time start record is a fresh file in
    <activity>/coach-start, a folder only this user can open, readable by nobody else, holding its own name; tick
    hands its path to the Coach as COACH_START."""
    def folder(self):
        return os.path.join(self.c['dir'], 'coach-start')

    def test_an_existing_wider_coach_start_folder_is_narrowed_to_the_owner(self):
        os.makedirs(self.folder())
        os.chmod(self.folder(), 0o755)
        rec = W.coach_start_record(self.c)
        self.assertEqual(os.stat(self.folder()).st_mode & 0o777, 0o700)
        self.assertEqual(os.stat(rec).st_mode & 0o777, 0o600)

    def test_a_record_name_that_already_exists_is_refused_and_left_as_it_was(self):
        os.makedirs(self.folder(), mode=0o700)
        name = 'a' * 32
        T.put(os.path.join(self.folder(), name), 'written before')
        real = W.secrets.token_hex
        W.secrets.token_hex = lambda n=None: name
        self.addCleanup(setattr, W.secrets, 'token_hex', real)
        with self.assertRaises(FileExistsError):
            W.coach_start_record(self.c)
        self.assertEqual(T.read(os.path.join(self.folder(), name)), 'written before')

    def test_tick_hands_the_coach_its_own_start_record(self):
        out = os.path.join(self.tmp, 'coach-env.json')
        code = ('import json, os, sys; json.dump({k: os.environ.get(k) for k in ("COACH_START", "COACH_TRIGGER")}, '
                'open(sys.argv[1] + ".tmp", "w")); os.replace(sys.argv[1] + ".tmp", sys.argv[1])')
        self.c['argv'] = ([sys.executable, '-I', '-c', code, out], '')
        W.begin(self.c, 'decider', 'd1')
        self.assertIn('started coach', W.tick(self.c))
        for _ in range(100):
            if os.path.exists(out):
                break
            time.sleep(0.1)
        with open(out) as f:
            got = json.load(f)
        rec = got['COACH_START'] or ''
        self.assertEqual(os.path.dirname(rec), self.folder())
        self.assertTrue(os.path.isfile(rec), got)
        self.assertEqual(os.stat(rec).st_mode & 0o777, 0o600)
        self.assertEqual(T.read(rec), os.path.basename(rec))
        self.assertEqual(got['COACH_TRIGGER'], 'active')

    def test_control_a_record_is_a_private_file_holding_its_own_name(self):
        rec = W.coach_start_record(self.c)
        self.assertEqual((os.stat(rec).st_mode & 0o777, T.read(rec)), (0o600, os.path.basename(rec)))

for _cls, _base in ((Replies, T.Items), (Activity, T.Base), (OneTick, T.Base), (StartRecord, T.Base)):
    for _name in [n for n in dir(_base) if n.startswith('test_')]:
        setattr(_cls, _name, None)   # the harness only: its own rows run in tests/test_coach_watch.py


if __name__ == '__main__':
    unittest.main()
