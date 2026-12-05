"""scripts/tools.py update of a copied skill folder, after an earlier update was stopped while it wrote the new copy.

The docstring (tools.py:28-29): "Every command writes what it found to $STATE_DIR/tools/LAST.json"; a copy that cannot
be updated safely "is refused and left as it is" (tools.py:19-24), and a refusal is a line and exit 1 (tools.py:548).
update_copy stages the new copy in <folder>.update-<first 12 of the new commit>; an update stopped after it made that
folder leaves it behind, and the next update picks the same name while upstream HEAD has not moved.
The harness is tests/test_tools.py's (Copy: a local upstream repository and a copy with its PROVENANCE file).
Self-run R20261204-3 D-12. Pinned too: a stage folder of another commit, an .old- folder left by a stop between the two
renames, a tool folder missing beside one, and an error part way through an update (each tool still gets a line, and
LAST.json is written).
Run from the repo root: python3 -I -m unittest discover -s tests -p test_tools_interrupted_update.py
"""
import os
import stat
import unittest

import test_tools as T


class InterruptedUpdate(T.Copy):
    def leftover(self, new):
        stage = self.copy + '.update-' + new[:12]
        T.write(os.path.join(stage, 'SKILL.md'), 'half written\n')
        return stage

    def test_a_stage_folder_left_by_a_stopped_update_does_not_end_the_command_without_a_record(self):
        new = self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        self.leftover(new)
        rc, out = self.tools('update')
        self.assertNotIn('Traceback', out)
        self.assertTrue(os.path.isfile(os.path.join(self.sd, 'tools', 'LAST.json')), out)
        self.assertIn('fmsm', self.last())

    def test_a_stage_folder_left_by_a_stopped_update_gives_a_line_for_the_tool(self):
        new = self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        self.leftover(new)
        rc, out = self.tools('update')
        self.assertRegex(out, r'(?m)^(REFUSED|ERROR)?:? ?fmsm: |fmsm: .*updated', out)
        with open(os.path.join(self.copy, 'SKILL.md')) as f:
            self.assertIn(f.read(), ('s1\n', 's2\n'), 'the copy is the old one or the new one, never half written')

    def refused_with(self, name):
        rc, out = self.tools('update')
        self.assertEqual(rc, 1, out)
        self.assertIn(f'REFUSED: fmsm: ', out)
        self.assertIn(f'{name} beside it is left from an update that was stopped', out)
        self.assertEqual(self.last()['fmsm']['action'], 'refused')
        with open(os.path.join(self.copy, 'SKILL.md')) as f:
            self.assertEqual(f.read(), 's1\n', 'nothing was touched')
        return out

    def test_a_stage_folder_of_another_commit_is_refused_too(self):
        self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        self.leftover('0' * 40)
        self.refused_with('fuck-my-shit-mountain.update-000000000000')

    def test_an_old_folder_left_between_the_two_renames_is_refused(self):
        self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        T.write(os.path.join(self.copy + '.old-' + self.first[:12], 'SKILL.md'), 's1\n')
        self.refused_with('fuck-my-shit-mountain.old-' + self.first[:12])

    def test_a_tool_folder_missing_beside_an_old_folder_is_an_error_that_names_it(self):
        os.rename(self.copy, self.copy + '.old-' + self.first[:12])
        rc, out = self.tools('update')
        self.assertEqual(rc, 1, out)
        self.assertIn(f'ERROR: fmsm: ', out)
        self.assertIn(f'fuck-my-shit-mountain.old-{self.first[:12]} beside it is left from an update that was stopped', out)

    def test_control_a_tool_folder_missing_with_nothing_beside_it_is_skipped(self):
        os.rename(self.copy, os.path.join(self.tmp, 'elsewhere'))
        rc, out = self.tools('update')
        self.assertIn('NOTE: fmsm: skipped (FMSM_SKILL_DIR=', out)
        self.assertEqual(self.last()['fmsm']['action'], 'skipped')

    def test_an_error_part_way_through_still_gives_every_tool_a_line_and_a_record(self):
        self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        parent = os.path.dirname(self.copy)
        os.chmod(parent, stat.S_IRUSR | stat.S_IXUSR)        # the stage folder cannot be made
        self.addCleanup(os.chmod, parent, stat.S_IRWXU)
        rc, out = self.tools('update')
        self.assertNotIn('Traceback', out)
        self.assertEqual(rc, 1, out)
        self.assertIn('ERROR: fmsm: ', out)
        self.assertIn('PermissionError', out)
        self.assertEqual(sorted(self.last()), ['fmsm', 'open-code-review', 'tech-debt-audit', 'trail-of-bits'],
                         'the tools after it were looked at and recorded')
        self.assertIn('tools: 0 changed', out)

    def test_a_folder_beside_the_copy_that_cannot_be_listed_is_an_error_not_none_left(self):
        self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        parent = os.path.dirname(self.copy)
        os.chmod(parent, stat.S_IWUSR | stat.S_IXUSR)        # it cannot be read, so what is left in it is unknown
        self.addCleanup(os.chmod, parent, stat.S_IRWXU)
        rc, out = self.tools('update')
        self.assertEqual(rc, 1, out)
        self.assertIn('ERROR: fmsm: ', out)
        os.chmod(parent, stat.S_IRWXU)
        with open(os.path.join(self.copy, 'SKILL.md')) as f:
            self.assertEqual(f.read(), 's1\n', 'nothing was touched')

    def test_a_tool_folder_missing_in_a_folder_that_cannot_be_listed_is_an_error_not_skipped(self):
        # What is left beside the missing folder is unknown, so it is never read as "nothing there" (leftovers()).
        os.rename(self.copy, os.path.join(self.tmp, 'elsewhere'))
        parent = os.path.dirname(self.copy)
        os.chmod(parent, stat.S_IWUSR | stat.S_IXUSR)
        self.addCleanup(os.chmod, parent, stat.S_IRWXU)
        rc, out = self.tools('update')
        self.assertNotIn('Traceback', out)
        self.assertEqual(rc, 1, out)
        self.assertIn('ERROR: fmsm: ', out)
        self.assertIn('PermissionError', out)
        self.assertNotIn('fmsm: skipped', out)
        self.assertEqual(self.last()['fmsm']['action'], 'error', 'LAST.json is written and says error')
        self.assertEqual(sorted(self.last()), ['fmsm', 'open-code-review', 'tech-debt-audit', 'trail-of-bits'])

    def test_control_an_update_with_no_leftover_folder_updates_and_records(self):
        new = self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        rc, out = self.tools('update')
        self.assertEqual(rc, 0, out)
        self.assertIn(f'fmsm: {self.first[:12]} -> {new[:12]}, updated', out)
        self.assertEqual(self.last()['fmsm']['action'], 'updated')


for _name in [n for n in dir(T.Copy) if n.startswith('test_')]:
    setattr(InterruptedUpdate, _name, None)   # the harness only: Copy's own rows run in tests/test_tools.py


if __name__ == '__main__':
    unittest.main()
