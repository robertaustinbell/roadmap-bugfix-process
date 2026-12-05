"""publisher/selftest.py: the publisher's dry run on the kit's fixture, run at Start under PUBLISH=off or NO_FETCH=1
(2026-12-02, dry run R20261202-1: no fix reached Ready, so the publisher's dry run was exercised on no folder).
A stand-in gitleaks under a throwaway ROOT; everything else is the real publisher and the real gates. Needs git."""
import no_agents  # noqa: F401  (first: no agent command from the environment reaches a test)
import hashlib
import os
import shutil
import subprocess as sp
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SELFTEST = os.path.join(ROOT, 'publisher', 'selftest.py')
STUB = '''import subprocess, sys
subprocess.run(["gh", "pr", "list"])
print("new_pr: 0 REFUSED, 0 WARN, 0 N/A; dry run (nothing pushed)")
'''


class SelfTest(unittest.TestCase):
    def setUp(self):
        self.t = os.path.realpath(tempfile.mkdtemp(prefix='selftest-root-'))
        self.addCleanup(shutil.rmtree, self.t, True)
        d = os.path.join(self.t, 'tools', 'gitleaks')
        os.makedirs(d)
        with open(os.path.join(d, 'gitleaks'), 'w') as f:
            f.write('#!/bin/sh\nexit 0\n')
        os.chmod(os.path.join(d, 'gitleaks'), 0o755)
        with open(os.path.join(d, 'gitleaks'), 'rb') as f, open(os.path.join(d, 'gitleaks.sha256'), 'w') as out:
            out.write(hashlib.sha256(f.read()).hexdigest() + '\n')
        self.scratch = os.path.join(self.t, 'scratch')

    def run_it(self, *argv, **over):
        env = {k: v for k, v in os.environ.items() if k not in ('NO_FETCH', 'PUBLISH', 'BASE_REF', 'STORY_FILE', 'NEW_PR')}
        env.update(ROOT=self.t, SCRATCH=self.scratch, AGENT_NAME='Agent Example', LOOP_CONFIG=os.devnull)
        for k, v in over.items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = v
        p = sp.run([sys.executable, '-I', SELFTEST, *argv], capture_output=True, text=True, env=env, timeout=300)
        return p.returncode, p.stdout + p.stderr

    def last(self, out):
        return [line for line in out.splitlines() if line.startswith('publisher-selftest: ')][0]

    def test_the_dry_run_passes_on_the_fixture_and_starts_no_gh(self):
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        self.assertRegex(self.last(out), r'^publisher-selftest: PASS: new_pr: 0 REFUSED, \d+ WARN, \d+ N/A; dry run .*; gh calls: 0$')
        self.assertIn('N/A: the push and the pull request are not available on this repository (NO_FETCH=1', out)
        self.assertIn('presync_check: 0 FAIL', out)
        self.assertEqual(os.listdir(self.scratch), [], 'the folder it built is removed')

    def test_keep_leaves_the_folder_and_names_it(self):
        rc, out = self.run_it('--keep')
        self.assertEqual(rc, 0, out)
        kept = [line for line in out.splitlines() if line.startswith('publisher-selftest: kept ')][0].split('kept ', 1)[1]
        self.assertTrue(os.path.isfile(os.path.join(kept, 'items', 'SELFTEST', 'prepost-check.log')))
        with open(os.path.join(kept, 'items', 'SELFTEST', 'pr-body.md')) as f:
            self.assertIn('Prepared by Agent Example', f.read())

    def test_a_refusal_is_a_fail(self):
        shutil.rmtree(os.path.join(self.t, 'tools'))                  # no secret scanner: the publisher refuses
        rc, out = self.run_it()
        self.assertEqual(rc, 1, out)
        self.assertRegex(self.last(out), r'^publisher-selftest: FAIL: new_pr: [1-9]\d* REFUSED')
        rc, out = self.run_it(AGENT_NAME=None)                     # no attribution name: the text gate fails
        self.assertEqual(rc, 1, out)
        self.assertIn('FAIL', self.last(out))

    def test_the_settings_file_names_the_agent_when_the_environment_does_not(self):
        conf = os.path.join(self.t, 'loop.env')
        with open(conf, 'w') as f:
            f.write("AGENT_NAME=Agent From File\n")
        rc, out = self.run_it('--keep', AGENT_NAME=None, LOOP_CONFIG=conf)
        self.assertEqual(rc, 0, out)
        self.assertRegex(self.last(out), r'^publisher-selftest: PASS')
        kept = [line for line in out.splitlines() if line.startswith('publisher-selftest: kept ')][0].split('kept ', 1)[1]
        with open(os.path.join(kept, 'items', 'SELFTEST', 'pr-body.md')) as f:
            self.assertIn('Prepared by Agent From File', f.read())

    def test_a_gh_call_is_a_fail_even_with_a_clean_summary(self):
        stub = os.path.join(self.t, 'stub_new_pr.py')
        with open(stub, 'w') as f:
            f.write(STUB)
        rc, out = self.run_it(NEW_PR=stub)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.last(out), 'publisher-selftest: FAIL: new_pr: 0 REFUSED, 0 WARN, 0 N/A; dry run (nothing pushed); gh calls: 1')

    # 2026-12-05 (self-run R20261204-3 D-23): each clause of the PASS rule (the docstring: "Exit 0 only when the
    # publisher exited 0, its summary line says `0 REFUSED` and `dry run`, and gh was called 0 times", and no PUSHED
    # file), broken alone by a stand-in publisher that starts no gh.
    CLEAN = 'new_pr: 0 REFUSED, 0 WARN, 0 N/A; dry run (nothing pushed)'

    def stub(self, summary=CLEAN, rc=0, extra=''):
        path = os.path.join(self.t, 'stub_new_pr.py')
        with open(path, 'w') as f:
            f.write(f'import os, sys\n{extra}\nprint({summary!r})\nsys.exit({rc})\n')
        return self.run_it(NEW_PR=path)

    def failed(self, rc_out, summary):
        rc, out = rc_out
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.last(out), f'publisher-selftest: FAIL: {summary}; gh calls: 0')

    def test_a_publisher_that_exits_1_after_a_clean_summary_is_a_fail(self):
        self.failed(self.stub(rc=1), self.CLEAN)

    def test_a_summary_that_does_not_say_dry_run_is_a_fail(self):
        for mode in ('--go', '--ci'):
            with self.subTest(mode=mode):
                s = f'new_pr: 0 REFUSED, 0 WARN, 0 N/A; {mode}'
                self.failed(self.stub(summary=s), s)

    def test_a_summary_with_a_refusal_is_a_fail_even_when_the_publisher_exits_0(self):
        for n in (1, 10, 20):
            with self.subTest(n=n):
                s = f'new_pr: {n} REFUSED, 0 WARN, 0 N/A; dry run (nothing pushed)'
                self.failed(self.stub(summary=s), s)

    def test_no_summary_line_is_a_fail(self):
        self.failed(self.stub(summary='new_pr: something else'), 'no summary line')

    def test_a_pushed_file_in_the_folder_is_a_fail(self):
        self.failed(self.stub(extra="open(os.path.join(sys.argv[1], 'PUSHED'), 'w').write('x')"), self.CLEAN)

    def test_control_a_clean_stand_in_publisher_is_a_pass(self):
        rc, out = self.stub()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.last(out), f'publisher-selftest: PASS: {self.CLEAN}; gh calls: 0')


if __name__ == '__main__':
    unittest.main()
