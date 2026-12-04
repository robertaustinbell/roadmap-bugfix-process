"""loop.py run-role: the start the isolation-probe id lets through is the probe of the launcher it starts on (see the
item folder). Stand-in launchers only; no agent starts, no network.
Regression test for self-run R20261204-1 D-17, with its neighbours (plain, suffixed and other-case probe ids).
Run from the repo root: python3 -I -m unittest discover -s tests -p test_loop_probe_id.py
"""
import os
import unittest

import test_role_models as TRM


class ProbeIdNamesItsLauncher(TRM.RunRoleRouting):
    # reuses RunRoleRouting's stand-ins; only the tests written here run (load_tests below)

    def failed_codex_probe(self):
        os.makedirs(os.path.join(self.sd, 'runs', 'R1'))
        self.loop('probe-result', '--run', 'R1', '--launcher', 'codex', '--fail', '--note', 'gh signed in as bot1')

    def test_an_id_naming_another_launcher_does_not_skip_a_failed_probe(self):
        self.failed_codex_probe()
        r = self.start('hunter', 'isolation-probe-claude-code', ROLE_MODELS='hunter=codex:m1')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_an_id_naming_no_launcher_does_not_skip_a_failed_probe(self):
        self.failed_codex_probe()
        r = self.start('hunter', 'isolation-probe-anything', ROLE_MODELS='hunter=codex:m1')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_plain_probe_id_does_not_skip_a_failed_probe(self):
        self.failed_codex_probe()
        r = self.start('hunter', 'isolation-probe', ROLE_MODELS='hunter=codex:m1')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('failed in this run', r.stderr)

    def test_a_suffixed_or_other_case_probe_id_of_the_launcher_does_not_skip_a_failed_probe(self):
        self.failed_codex_probe()
        for rid in ('isolation-probe-codex-2', 'isolation-probe-codex.again', 'Isolation-Probe-codex'):
            with self.subTest(rid=rid):
                r = self.start('mapper', rid, ROLE_MODELS='mapper=codex:m1')
                self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn('failed in this run', r.stderr)

    def test_an_id_naming_another_launcher_does_not_skip_a_missing_probe(self):
        r = self.start('mapper', 'isolation-probe-claude-code', ROLE_MODELS='mapper=codex:m1')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('isolation-probe-codex', r.stderr, 'the refusal names the id that would start')

    def test_control_the_probe_of_its_own_launcher_starts_again_after_a_failed_probe(self):
        self.failed_codex_probe()
        r = self.start('mapper', 'isolation-probe-codex', ROLE_MODELS='mapper=codex:m1')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_control_another_id_is_refused_after_a_failed_probe(self):
        self.failed_codex_probe()
        r = self.start('hunter', 'hunt-1', ROLE_MODELS='hunter=codex:m1')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('failed in this run', r.stderr)

    def test_control_the_probe_id_of_its_own_launcher_starts(self):
        r = self.start('hunter', 'isolation-probe-codex', ROLE_MODELS='hunter=codex:m1')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


def load_tests(loader, tests, pattern):
    own = [n for n in vars(ProbeIdNamesItsLauncher) if n.startswith('test_')]
    return unittest.TestSuite(ProbeIdNamesItsLauncher(n) for n in sorted(own))


if __name__ == '__main__':
    unittest.main()
