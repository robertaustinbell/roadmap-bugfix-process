"""loop.py run-role: with SCRATCH set, a Hunter's private output folder is made under $SCRATCH, as the role's own
temp folder is.

scripts/loop.py:474-476: "a role's temp files land under $SCRATCH, which every page allows, not in the system temp
folder"; agents/hunter.md:112-117: nothing a Hunter makes goes in the system temp folder.
Regression test for self-run R20261204-1 D-11, with its neighbours (a finder, a detached start, SCRATCH unset).
Run from the repo root: python3 -I -m unittest discover -s tests -p test_loop_hunter_out_scratch.py
"""
import json
import os
import time
import unittest

from test_loop import RoleBase


class HunterOutputFolderUnderScratch(RoleBase):
    def seen(self, folder):
        with open(os.path.join(folder, 'seen.json')) as f:
            return json.load(f)

    def out_with(self, tmpdir_inside_scratch, role='hunter', *extra):
        scratch = os.path.join(self.tmp, 'scratch')
        elsewhere = os.path.join(self.tmp, 'system-temp')
        os.makedirs(scratch, exist_ok=True)
        os.makedirs(elsewhere, exist_ok=True)
        tmpdir = os.path.join(scratch, 'tmp') if tmpdir_inside_scratch else elsewhere
        os.makedirs(tmpdir, exist_ok=True)
        hid = 'h-in' if tmpdir_inside_scratch else 'h-out'
        where, sub = (('--round', 'R1'), ('rounds', 'R1', 'findings')) if role == 'finder' else (('--run', 'RUN1'), ('runs', 'RUN1', 'hunt'))
        r = self.run_('run-role', role, *where, '--id', hid, '--prompt-file', self.prompt, *extra,
                      SCRATCH=scratch, TMPDIR=tmpdir)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        final = os.path.join(self.sd, *sub, hid)
        for _ in range(300):                                    # a detached start ends on its own
            if os.path.exists(os.path.join(final, 'seen.json')):
                break
            time.sleep(0.1)
        seen = self.seen(final)
        return os.path.realpath(seen['env']['OUT']), os.path.realpath(scratch)

    def assertUnder(self, out, scratch):
        self.assertTrue(out.startswith(scratch + os.sep), f'$OUT {out} is not under SCRATCH {scratch}')

    def test_the_hunter_output_folder_is_under_scratch_when_tmpdir_is_not(self):
        self.assertUnder(*self.out_with(tmpdir_inside_scratch=False))

    def test_the_finder_output_folder_is_under_scratch_when_tmpdir_is_not(self):
        self.assertUnder(*self.out_with(False, 'finder'))

    def test_a_detached_hunter_output_folder_is_under_scratch_when_tmpdir_is_not(self):
        self.assertUnder(*self.out_with(False, 'hunter', '--pid-file', os.path.join(self.sd, 'h.pid'), '--detach'))

    def test_control_the_hunter_output_folder_is_under_scratch_when_tmpdir_is(self):
        self.assertUnder(*self.out_with(tmpdir_inside_scratch=True))

    def test_control_with_scratch_unset_the_hunter_output_folder_is_made_in_tmpdir(self):
        tmpdir = os.path.join(self.tmp, 'system-temp')
        os.makedirs(tmpdir)
        r = self.run_('run-role', 'hunter', '--run', 'RUN1', '--id', 'h', '--prompt-file', self.prompt, TMPDIR=tmpdir)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        out = os.path.realpath(self.seen(os.path.join(self.sd, 'runs', 'RUN1', 'hunt', 'h'))['env']['OUT'])
        self.assertTrue(out.startswith(os.path.realpath(tmpdir) + os.sep), out)


if __name__ == '__main__':
    unittest.main()
