"""scripts/coach/export.py keeps a copy of the kit's secret-shape rules (_LOCAL_SHAPES, _local_shape_rules) for when
gates/gates.py cannot be loaded. The copy must be the same rules: the same names and patterns as gates.KIT_SHAPES, and
the same answer as gates.kit_shape_rules on every probe. An export run where gates.py is missing uses the copy, and
refuses secret-shaped text with it as the kit's rules do (self-run R20261205-4 D-40).
Run from the repo root: python3 -I -m unittest discover -s tests -p test_coach_export_local_shapes.py"""
import importlib.util
import os
import shutil
import subprocess as sp
import sys
import tempfile
import unittest

import test_coach_export as T

GATES = os.path.join(T.ROOT, 'gates', 'gates.py')


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


G = load('kit_gates_for_local_shapes_test', GATES)
E = load('coach_export_for_local_shapes_test', T.SCRIPT)

# Synthetic values, assembled here so this file holds no secret-shaped text.
SK = 's' + 'k-'
PROBES = {
    'github_token': T.GH_TOKEN,
    'github_pat': 'github' + '_pat_' + 'A1b2C3d4E5f6G7h8I9j0K1',
    'sk_key': SK + 'aB3dE6gH9jK2mN5pQ8sT1v',
    'aws_key_id': T.AWS_ID,
    'aws_key_id (ASIA)': 'AS' + 'IA' + 'QZ7W3KXPT9RM2B4N',
    'slack_token': 'xo' + 'xb-' + '1234567890-abcdefghij',
    'jwt': 'ey' + 'J' + 'hbGciOiJIUzI1' + '.' + 'eyJzdWIiOiIx' + '.' + 'SflKxwRJSMeK',
    'private_key': T.KEY_HEAD,
    # sk- followed by 20 or more characters is a key only with a digit, a lower-case and an upper-case letter in the
    # match; the match starts with the lower-case 'sk', so an upper-case rest with a digit is a key
    'sk- with no digit': SK + 'Loader-Spinning-Circle-Fade-Large',
    'sk- with an upper-case rest': SK + 'AB3DE6GH9JK2MN5PQ8ST1V',
    'sk- with no upper-case letter': SK + 'ab3de6gh9jk2mn5pq8st1v',
    'a plain hyphenated class name': 'class="sk-loader-spinning-circle-fade-large"',
    'a short token-like word': "const t = 'test-token-good';",
}


class SameRules(unittest.TestCase):
    def test_the_local_copy_has_every_kit_rule_with_the_same_pattern(self):
        kit = [(name, rx.pattern, rx.flags) for name, rx in G.KIT_SHAPES]
        local = [(name, rx.pattern, rx.flags) for name, rx in E._LOCAL_SHAPES]
        self.assertEqual(local, kit)

    def test_the_local_copy_gives_the_kit_rules_answer_on_every_probe(self):
        for label, text in PROBES.items():
            with self.subTest(label):
                self.assertEqual(E._local_shape_rules(f'x = {text} y'), G.kit_shape_rules(f'x = {text} y'))

    def test_control_the_probes_reach_every_kit_rule(self):
        hit = {rule for text in PROBES.values() for rule in G.kit_shape_rules(text)}
        self.assertEqual(hit, {name for name, _ in G.KIT_SHAPES})
        for label in ('sk- with no digit', 'sk- with no upper-case letter', 'a plain hyphenated class name',
                      'a short token-like word'):
            self.assertEqual(G.kit_shape_rules(PROBES[label]), [], label)
        self.assertEqual(G.kit_shape_rules(PROBES['sk- with an upper-case rest']), ['sk_key'])


class WithoutGates(T.Base):
    """export.py copied alone into a kit folder with no gates/gates.py, so it runs on its local copy."""
    def setUp(self):
        super().setUp()
        kit = os.path.join(self.tmp, 'kit-without-gates')
        os.makedirs(os.path.join(kit, 'scripts', 'coach'))
        self.script = os.path.join(kit, 'scripts', 'coach', 'export.py')
        shutil.copy(T.SCRIPT, self.script)

    def run_copy(self, feeds):
        self.put(T.CLEAN.replace("Feeds: the Fixer's READY decision", 'Feeds: ' + feeds, 1))
        env = {'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'HOME': self.home, 'LANG': 'C.UTF-8'}
        r = sp.run([sys.executable, '-I', self.script, '--run', self.run_dir, '--check'], capture_output=True,
                   text=True, env=env, cwd=self.tmp)
        self.assertNotIn('Traceback', r.stderr)
        return r

    def test_each_secret_shape_is_refused_by_the_local_copy(self):
        for label in ('github_token', 'github_pat', 'sk_key', 'aws_key_id', 'aws_key_id (ASIA)', 'slack_token', 'jwt',
                      'private_key'):
            with self.subTest(label):
                r = self.run_copy('the value ' + PROBES[label] + ' in the log')
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn('secret-shaped text (' + label.split(' ')[0] + ')', r.stderr)
                self.assertNotIn(PROBES[label], r.stdout + r.stderr)

    def test_a_long_hyphenated_word_with_no_digit_is_exported(self):
        r = self.run_copy('the widget ' + PROBES['sk- with no digit'])
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_control_the_copy_cannot_load_gates(self):
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(self.script))),
                                                     'gates', 'gates.py')))
        self.assertEqual(self.run_copy("the Fixer's READY decision").returncode, 0)



if __name__ == '__main__':
    unittest.main()
