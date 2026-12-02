"""gates/papercuts.py: the collector reads PAPERCUTS.md files and the `papercuts` list of each Hunter's run.json."""
import json
import os
import shutil
import subprocess as sp
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, 'gates', 'papercuts.py')
LINE = 'tried: {} | expected: one button | happened: two | fix: match the whole word'


class SeededRun(unittest.TestCase):
    def setUp(self):
        self.run_dir = tempfile.mkdtemp(prefix='papercuts-run-')
        self.addCleanup(shutil.rmtree, self.run_dir, True)

    def put(self, rel, text):
        p = os.path.join(self.run_dir, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w') as f:
            f.write(text)

    def hunter(self, hid, lines, key='papercuts'):
        self.put(f'hunt/{hid}/run.json', json.dumps({'method': 'break-it', 'run_status': 'ok', key: lines}))

    def collect(self):
        r = sp.run([sys.executable, '-I', SCRIPT, self.run_dir], capture_output=True, text=True, timeout=60)
        with open(os.path.join(self.run_dir, 'PAPERCUTS-ALL.md')) as f:
            return r, f.read()

    def test_the_lines_inside_hunt_run_json_are_collected(self):
        # the first dry run on the home repository: 7 lines in 3 run.json files, and the collector printed 0
        self.hunter('break-it-a', [LINE.format('click Male'), LINE.format('vite build'), LINE.format('playwright')])
        self.hunter('unwritten-rules-a', [LINE.format('grep include'), LINE.format('cat the page')])
        self.hunter('unwritten-rules-b', [LINE.format('scratch copy'), LINE.format('items open')])
        r, out = self.collect()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('papercuts: 7 lines in 7 groups; 0 malformed', r.stdout)
        self.assertIn('seen: hunt/break-it-a/run.json papercuts:1', out)
        self.assertIn('## x1: click Male', out)

    def test_a_line_two_roles_wrote_is_one_group_across_both_places(self):
        self.hunter('break-it-a', [LINE.format('npm  test')])
        self.put('items/D-1/PAPERCUTS.md', '# Papercuts\n- ' + LINE.format('npm test') + '\n')
        r, out = self.collect()
        self.assertIn('papercuts: 2 lines in 1 groups; 0 malformed', r.stdout)
        self.assertIn('## x2: npm  test', out)

    def test_a_string_that_is_not_a_papercut_and_a_broken_file_are_named_not_dropped(self):
        self.hunter('break-it-a', ['the browser was slow', 7, LINE.format('ok line')])
        self.put('hunt/break-it-b/run.json', '{not json')
        self.hunter('break-it-c', 'tried: a | expected: b | happened: c | fix: d')   # a string, not a list
        r, out = self.collect()
        self.assertIn('papercuts: 1 lines in 1 groups; 4 malformed', r.stdout)
        for want in ('hunt/break-it-a/run.json papercuts:1', 'hunt/break-it-a/run.json:papercuts[2]',
                     'hunt/break-it-b/run.json: does not parse', 'hunt/break-it-c/run.json: `papercuts` is not a list'):
            self.assertIn(want, out)

    def test_a_run_json_with_no_papercuts_key_is_not_a_problem(self):
        self.put('hunt/break-it-a/run.json', json.dumps({'run_status': 'ok'}))
        self.hunter('break-it-b', [LINE.format('x')], key='paper_cuts')        # another key is not read
        r, _ = self.collect()
        self.assertIn('papercuts: 0 lines in 0 groups; 0 malformed', r.stdout)

    def test_the_coach_folder_and_private_folders_are_not_read(self):
        self.hunter('break-it-a', [LINE.format('real')])
        self.put('coach/counts/copy/hunt/break-it-a/run.json', json.dumps({'papercuts': [LINE.format('real')]}))
        self.put('hunt/break-it-a/private/run.json', json.dumps({'papercuts': [LINE.format('never read')]}))
        self.put('hunt/break-it-a/private/PAPERCUTS.md', '- ' + LINE.format('never read') + '\n')
        r, out = self.collect()
        self.assertIn('papercuts: 1 lines in 1 groups; 0 malformed', r.stdout)
        self.assertNotIn('never read', out)


if __name__ == '__main__':
    unittest.main()
