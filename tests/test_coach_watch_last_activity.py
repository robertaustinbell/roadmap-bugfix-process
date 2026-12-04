"""scripts/coach/watch.py keeps the time of the latest loop activity in last.json. It only moves forward: a watched
file that changed before the stored time, seen at a later poll, leaves it as it was, in whatever order the files are
read. The stored time is pulled back only for "a clock jump or a bad write", and then to the real time of the poll,
never to an older event's time. The cool-down that keeps the Coach running "for a while after" an agent ends counts
from it.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_coach_watch_last_activity.py
"""
import importlib.util
import json
import os
import shutil
import tempfile
import unittest

os.environ['LOOP_CONFIG'] = os.devnull  # never read a real loop.env in tests
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location('watch_under_test', os.path.join(ROOT, 'scripts', 'coach', 'watch.py'))
W = importlib.util.module_from_spec(spec)
spec.loader.exec_module(W)

LAST = 1_000_000.0      # the stored latest activity (an agent ended)
NOW = LAST + 60         # the poll that notices the file


class LastActivityNeverMovesBack(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix='watch-')
        self.addCleanup(shutil.rmtree, self.d, True)
        self.files = [os.path.join(self.d, f'watched-{n}.md') for n in (1, 2)]
        for f in self.files:
            with open(f, 'w') as fh:
                fh.write('one\n')
            os.utime(f, (LAST - 7200, LAST - 7200))
        self.c = {'dir': os.path.join(self.d, 'activity'), 'files': self.files, 'cooldown': 30 * 60, 'ttl': 7200}
        W.pulse_from_files(self.c, LAST - 7000)                 # first sighting: a baseline, not an event
        self.store(LAST)

    def store(self, t):
        W.write_json(os.path.join(self.c['dir'], 'last.json'), {'t': t})

    def stored(self):
        with open(os.path.join(self.c['dir'], 'last.json')) as fh:
            return json.load(fh)['t']

    def changed_at(self, *mtimes):
        for f, mtime in zip(self.files, mtimes):
            with open(f, 'w') as fh:
                fh.write('two, longer\n')
            os.utime(f, (mtime, mtime))
        W.pulse_from_files(self.c, NOW)
        return self.stored()

    def test_a_file_change_older_than_the_last_activity_leaves_the_last_activity_as_it_was(self):
        self.assertEqual(self.changed_at(LAST - 3600), LAST)

    def test_the_cool_down_after_an_agent_ends_is_not_cut_short_by_an_older_file_change(self):
        self.changed_at(LAST - 3600)
        s = W.status(self.c, NOW)
        self.assertEqual(s['status'], 'cooldown')
        self.assertEqual(s['cooldown_ends'], LAST + 30 * 60)

    def test_a_newer_and_an_older_change_in_one_poll_keep_the_newer_in_either_order(self):
        self.assertEqual(self.changed_at(LAST + 30, LAST - 3600), LAST + 30)
        self.setUp()
        self.assertEqual(self.changed_at(LAST - 3600, LAST + 30), LAST + 30)

    def test_a_stored_time_in_the_future_is_pulled_back_to_the_poll_not_to_the_older_change(self):
        self.store(NOW + 10 ** 6)
        self.assertEqual(self.changed_at(LAST - 3600), NOW)

    def test_control_a_file_change_newer_than_the_last_activity_moves_it_forward(self):
        self.assertEqual(self.changed_at(LAST + 30), LAST + 30)

    def test_control_a_change_stamped_after_the_poll_counts_at_the_poll(self):
        self.assertEqual(self.changed_at(NOW + 500), NOW)

    def test_control_activity_now_still_moves_it_forward_and_a_future_time_is_still_corrected(self):
        W.touch_last(self.c, NOW)
        self.assertEqual(self.stored(), NOW)
        self.store(NOW + 10 ** 6)
        W.touch_last(self.c, NOW + 5)
        self.assertEqual(self.stored(), NOW + 5)


if __name__ == '__main__':
    unittest.main()
