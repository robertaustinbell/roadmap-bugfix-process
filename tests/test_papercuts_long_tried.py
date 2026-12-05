"""gates/papercuts.py "groups repeats by the 'tried' text"; docs/enforced.md: "It groups by the exact `tried` text".
Two papercuts whose tried texts differ anywhere, however far in, are not repeats, from a PAPERCUTS.md file or a
Hunter's run.json alike. Only case and runs of spaces are folded. The rows run the real script on a throwaway
pipeline root.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_papercuts_long_tried.py
"""
import no_agents  # noqa: F401  (first: no agent command from the environment reaches a test)
import json
import os
import shutil
import subprocess as sp
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, 'gates', 'papercuts.py')
PREFIX = 'python3 -I /opt/kit/gates/prepost_check.py --folder /var/pipeline/run/items/D-1 --github-dir '
assert len(PREFIX) > 80


def cut(tried, happened):
    return f'- tried: {tried} | expected: the summary line | happened: {happened} | fix: print it\n'


class LongTriedTexts(unittest.TestCase):
    def collected(self, lines=(), run_json=None):
        d = os.path.realpath(tempfile.mkdtemp(prefix='papercuts-'))
        self.addCleanup(shutil.rmtree, d, True)
        os.makedirs(os.path.join(d, 'items', 'D-1'))
        with open(os.path.join(d, 'items', 'D-1', 'PAPERCUTS.md'), 'w') as f:
            f.write(''.join(lines))
        if run_json is not None:
            os.makedirs(os.path.join(d, 'hunt', 'h1'))
            with open(os.path.join(d, 'hunt', 'h1', 'run.json'), 'w') as f:
                json.dump({'method': 'break-it', 'run_status': 'ok', 'papercuts': run_json}, f)
        p = sp.run([sys.executable, '-I', SCRIPT, d], capture_output=True, text=True, timeout=60,
                   env=dict(os.environ, SCRATCH=d))
        self.assertEqual(p.returncode, 0, p.stderr)
        with open(os.path.join(d, 'PAPERCUTS-ALL.md')) as f:
            return f.read()

    def test_two_tried_texts_that_differ_after_80_characters_are_two_groups(self):
        out = self.collected([
            f'- tried: {PREFIX}saved/one | expected: N/A lines for the saved reads | happened: a FAIL | fix: read the receipt\n',
            f'- tried: {PREFIX}saved/two | expected: the summary line | happened: no summary line | fix: print it\n'])
        self.assertEqual(out.count('## x1: '), 2, out)
        self.assertIn('- happened: no summary line', out)

    def test_tried_texts_that_differ_only_in_their_last_character_far_in_are_two_groups(self):
        long = PREFIX + 'x' * 400
        out = self.collected([cut(long + 'a', 'first'), cut(long + 'b', 'second')])
        self.assertEqual(out.count('## x1: '), 2, out)
        self.assertIn('- happened: first', out)
        self.assertIn('- happened: second', out)

    def test_long_tried_texts_in_a_hunter_run_json_are_kept_apart_too(self):
        out = self.collected(run_json=[cut(PREFIX + 'saved/one', 'first').lstrip('- '),
                                       cut(PREFIX + 'saved/two', 'second').lstrip('- ')])
        self.assertEqual(out.count('## x1: '), 2, out)
        self.assertIn('- happened: second', out)

    def test_control_the_same_long_tried_text_in_both_places_is_one_group_of_two(self):
        out = self.collected([cut(PREFIX + 'saved/one', 'first')], run_json=[cut(PREFIX + 'saved/one', 'first')[2:]])
        self.assertIn(f'## x2: {PREFIX}saved/one', out)

    def test_control_case_and_runs_of_spaces_are_still_folded(self):
        out = self.collected([cut(PREFIX + 'saved/one', 'first'), cut(PREFIX.upper().replace(' ', '   ') + 'SAVED/ONE', 'first')])
        self.assertIn('## x2: ', out)

    def test_control_two_identical_tried_texts_are_one_group_of_two(self):
        line = f'- tried: {PREFIX}saved/one | expected: N/A lines | happened: a FAIL | fix: read the receipt\n'
        out = self.collected([line, line])
        self.assertIn('## x2: ', out)


if __name__ == '__main__':
    unittest.main()
