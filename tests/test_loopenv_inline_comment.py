"""scripts/loopenv.py reads loop.env: KEY=VALUE lines, `#` comments on lines of their own, optional quotes around the
value. 2026-12-04 (self-run R20261204-2 D-20, owner's decision): a note after a setting on the same line is an error
that names the line and the setting; it is never part of the value. Before, `NO_FETCH=1  # no remote` gave the value
`1  # no remote`, which every reader takes as "not set".
Run from the repo root: python3 -I -m unittest discover -s tests -p test_loopenv_inline_comment.py
"""
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest

os.environ['LOOP_CONFIG'] = os.devnull  # never read a real loop.env in tests
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location('loopenv_under_test', os.path.join(ROOT, 'scripts', 'loopenv.py'))
LE = importlib.util.module_from_spec(spec)
spec.loader.exec_module(LE)


class InlineComment(unittest.TestCase):
    def refused(self, text, line, key):
        with self.assertRaises(LE.ConfigError) as e:
            LE.parse(text)
        self.assertIn(f'loop.env:{line}: {key} has a note after its value', str(e.exception))

    def test_a_comment_after_a_value_is_an_error_naming_the_line_and_the_setting(self):
        self.refused('NO_FETCH=1  # this copy has no remote\n', 1, 'NO_FETCH')

    def test_a_comment_after_a_quoted_value_is_an_error(self):
        self.refused('# settings\n\nPUBLISH="off"  # a dry run\n', 3, 'PUBLISH')
        self.refused("PUBLISH='off' # a dry run\n", 1, 'PUBLISH')
        self.refused('PUBLISH="off" # "a dry run"\n', 1, 'PUBLISH')   # quotes on both ends, but a note between them

    def test_the_neighbour_forms_of_a_note_are_errors(self):
        for text in ('NO_FETCH=1 #no remote\n', 'NO_FETCH=1\t# no remote\n', 'NO_FETCH=1 #\n',
                     'export NO_FETCH=1  # no remote\n', 'NO_FETCH=  # not set yet\n', 'NO_FETCH=#1\n',
                     'STATE_DIR=~/state # outside the repo\n'):
            with self.subTest(text=text):
                self.refused(text, 1, text.split('=')[0].replace('export ', ''))

    def test_the_error_stops_the_command_that_reads_the_file(self):
        with tempfile.NamedTemporaryFile('w', suffix='.env', delete=False) as f:
            f.write('PUBLISH=off\nNO_FETCH=1  # no remote\n')
        self.addCleanup(os.remove, f.name)
        env = {'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'HOME': os.environ.get('HOME', '/tmp'),
               'LOOP_CONFIG': f.name}
        p = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'scripts', 'loopenv.py'), 'check'], env=env,
                           capture_output=True, text=True, timeout=60)
        self.assertNotEqual(p.returncode, 0, p.stdout)
        self.assertIn(f'{f.name}:2: NO_FETCH has a note after its value', p.stdout + p.stderr)

    def test_control_a_comment_line_and_a_plain_value(self):
        self.assertEqual(LE.parse('# this copy has no remote\nNO_FETCH=1\n'), {'NO_FETCH': '1'})
        self.assertEqual(LE.parse('  # an indented note\nPUBLISH="off"\n'), {'PUBLISH': 'off'})

    def test_control_a_hash_inside_a_value_is_kept(self):
        # a `#` with no space before it, or inside quotes, is part of the value
        self.assertEqual(LE.parse('AGENT_NAME=fixer#2\n'), {'AGENT_NAME': 'fixer#2'})
        self.assertEqual(LE.parse('AGENT_NAME="fixer # 2"\n'), {'AGENT_NAME': 'fixer # 2'})
        self.assertEqual(LE.parse("AGENT_NAME='#2'\n"), {'AGENT_NAME': '#2'})


if __name__ == '__main__':
    unittest.main()
