"""scripts/loop.py known_prs() reads $STATE_DIR/prs.jsonl, one JSON object per line with a whole-number "pr" (add_prs,
the one writer, writes {"pr": n, ...} with n an int). Every line it cannot use ends the command with the one line
"loop.py: <file>:<n> is damaged; repair it by hand", never a traceback: a line that is not JSON, that is not an
object, that has no "pr", or whose "pr" is not a whole number (self-run R20261205-4 D-8).
Run from the repo root: python3 -I -m unittest discover -s tests -p test_loop_known_prs_damaged_line.py"""
import os
import shutil
import subprocess as sp
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, 'scripts')
READ = 'import sys; sys.path.insert(0, sys.argv[1]); import loop; print(sorted(loop.known_prs()))'


class KnownPrs(unittest.TestCase):
    def setUp(self):
        self.sd = tempfile.mkdtemp(prefix='known-prs-')
        self.addCleanup(shutil.rmtree, self.sd, True)
        self.path = os.path.join(self.sd, 'prs.jsonl')

    def read(self, *lines):
        with open(self.path, 'w') as f:
            f.write(''.join(ln + '\n' for ln in lines))
        env = {'PATH': '/usr/bin:/bin', 'HOME': self.sd, 'STATE_DIR': self.sd, 'LOOP_CONFIG': os.devnull}
        r = sp.run([sys.executable, '-I', '-c', READ, SCRIPTS], env=env, capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout, r.stderr

    def test_a_json_line_it_cannot_use_ends_with_the_repair_line(self):
        for bad in ('{"at": "x"}', '{"pr": "#9"}', '{"pr": "7"}', '[5]', '5', 'null', '"pr"', '{"pr": 5.5}',
                    '{"pr": 7.0}', '{"pr": true}', '{"pr": null}', '{"pr": [5]}'):
            with self.subTest(line=bad):
                rc, out, err = self.read('{"pr": 1, "at": "x"}', bad)
                self.assertEqual(rc, 1, (out, err))
                self.assertEqual(err, f'loop.py: {self.path}:2 is damaged; repair it by hand\n')
                self.assertEqual(out, '')

    def test_control_a_line_that_is_not_json_ends_with_the_repair_line(self):
        rc, out, err = self.read('{"pr": 1}', '{"pr": 5')
        self.assertEqual((rc, err), (1, f'loop.py: {self.path}:2 is damaged; repair it by hand\n'))

    def test_control_lines_add_prs_writes_are_read(self):
        rc, out, err = self.read('{"pr": 12, "at": "2026-12-06T10:00:00+0000", "round": "R1"}', '', '{"pr": 3}')
        self.assertEqual((rc, out, err), (0, '[3, 12]\n', ''))


if __name__ == '__main__':
    unittest.main()
