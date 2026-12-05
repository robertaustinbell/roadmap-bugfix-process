"""scripts/loop.py scanner_folder_problem: "gates/gates.py (gitleaks_if_present) needs the same three things and
refuses a publish without them" (loop.py:350-351): preflight passes a scanner folder only when the publisher's
gitleaks check would accept it. The rows build $ROOT/tools/gitleaks with a stand-in binary (a two-line shell script)
and its hash file, and compare preflight's verdict with gates.gitleaks_scan's.
Regression test for self-run R20261204-2 D-48, with its neighbours (other spellings of the hash, a binary that cannot
be run).
Run from the repo root: python3 -I -m unittest discover -s tests -p test_loop_scanner_hash_case.py
"""
import hashlib
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

os.environ['LOOP_CONFIG'] = os.devnull
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, *rel.split('/')))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


L = load('loop_under_test', 'scripts/loop.py')
sys.path.insert(0, os.path.join(ROOT, 'gates'))
G = load('gates_under_test', 'gates/gates.py')


class HashCase(unittest.TestCase):
    def verdicts(self, upper=False, text=None, mode=0o755):
        """(preflight passes, gate passes, preflight's problem text) for a scanner folder whose hash file holds `text`
        ({h} is the binary's lower-case hash; a callable is given the hash), or the hash in upper or lower case."""
        d = os.path.realpath(tempfile.mkdtemp(prefix='scanner-'))
        self.addCleanup(shutil.rmtree, d, True)
        folder = os.path.join(d, 'tools', 'gitleaks')
        os.makedirs(folder)
        wt = os.path.join(d, 'wt')
        os.makedirs(wt)
        # The gate reads gitleaks' rules at a base commit (self-run R20261204-2 D-41), so the folder it scans is a
        # repository with one commit, and the base is that commit.
        for args in (['init', '-q'], ['-c', 'user.name=t', '-c', 'user.email=t@example.invalid', 'commit', '-q',
                                      '--allow-empty', '-m', 'base']):
            subprocess.run(['git', *args], cwd=wt, check=True, capture_output=True)
        binary = os.path.join(folder, 'gitleaks')
        with open(binary, 'w') as f:
            f.write('#!/bin/sh\nexit 0\n')
        os.chmod(binary, mode)
        h = hashlib.sha256(open(binary, 'rb').read()).hexdigest()
        if text is None:
            text = (h.upper() if upper else h) + '  gitleaks\n'
        with open(os.path.join(folder, 'gitleaks.sha256'), 'w') as f:
            f.write(text(h) if callable(text) else text.format(h=h))
        old = G.ROOT
        G.ROOT = d
        self.addCleanup(setattr, G, 'ROOT', old)
        problem = L.scanner_folder_problem(d)
        return problem == '', G.gitleaks_scan(wt, 'HEAD')[0], problem

    def test_preflight_and_the_gate_agree_on_an_upper_case_hash(self):
        preflight_ok, gate_ok, _ = self.verdicts(upper=True)
        self.assertEqual(preflight_ok, gate_ok)

    def test_control_preflight_and_the_gate_agree_on_a_lower_case_hash(self):
        self.assertEqual(self.verdicts(upper=False)[:2], (True, True))

    def test_an_upper_case_hash_is_refused_with_the_form_named(self):
        ok, _, problem = self.verdicts(upper=True)
        self.assertFalse(ok)
        self.assertIn('lower-case hex', problem)

    def test_preflight_and_the_gate_agree_on_other_spellings_of_the_hash_file(self):
        for text in ('{h}', '{h}\n', '  {h}  gitleaks\n', '{h}\tgitleaks', '\n{h}\n', '', '\n', 'sha256:{h}',
                     '{h}x', '0' * 64 + '\n'):
            with self.subTest(text=text):
                got = self.verdicts(text=text)
                self.assertEqual(got[0], got[1], got[2])

    def test_a_mixed_case_hash_is_refused_by_both(self):
        def one_letter_up(h):
            i = next(i for i, c in enumerate(h) if c in 'abcdef')      # a sha256 in hex holds a letter but by rare chance
            return h[:i] + h[i].upper() + h[i + 1:] + '\n'
        got = self.verdicts(text=one_letter_up)
        self.assertEqual(got[:2], (False, False), got[2])

    def test_preflight_and_the_gate_agree_on_a_binary_that_cannot_be_run(self):
        ok, gate_ok, problem = self.verdicts(mode=0o644)
        self.assertEqual((ok, gate_ok), (False, False))
        self.assertIn('not executable', problem)

if __name__ == '__main__':
    unittest.main()
