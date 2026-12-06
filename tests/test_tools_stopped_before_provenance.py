"""scripts/tools.py update of a copied skill folder, after an earlier update was stopped after the swap and before the
PROVENANCE file was rewritten (update_copy: the .old- folder is deleted, then `git diff` runs, then the PROVENANCE
file is replaced). That stop leaves no .update- or .old- folder: the copy holds the new commit's files and its
PROVENANCE file still names the old commit. These rows hold that such a copy is not refused as one the owner edited
by hand: the .old- folder is kept until the PROVENANCE file is rewritten (self-run R20261205-4 D-5, the option the
owner was offered as 2), so the next update refuses the copy as an update that was stopped and names that folder.
The harness is tests/test_tools.py's (Copy: a local upstream repository and a copy with its PROVENANCE file).
Run from the repo root: python3 -I -m unittest discover -s tests -p test_tools_stopped_before_provenance.py
"""
import os
import unittest

import test_tools as T


class StoppedBeforeProvenance(T.Copy):
    def stopped_after_the_swap(self):
        """An update stopped by SIGTERM while it lists the changed files (`git diff --name-only`, which update_copy
        runs after the .old- folder is deleted and before the PROVENANCE file is replaced). A `git` first on PATH
        sends SIGTERM to the update at that call and is the real git for every other call."""
        new = self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        stopper = os.path.join(self.bin, 'git')
        T.write(stopper, '#!/bin/sh\n'
                         'if [ "$1" = diff ] && [ "$2" = --name-only ]; then kill -TERM $PPID; sleep 5; exit 1; fi\n'
                         'exec /usr/bin/git "$@"\n')
        os.chmod(stopper, 0o755)
        rc, out = self.tools('update')
        self.assertEqual(rc, -15, out)        # the update was stopped by the signal
        os.remove(stopper)
        return new

    def test_a_copy_left_at_the_new_commit_is_not_refused_as_changed_by_hand(self):
        self.stopped_after_the_swap()
        rc, out = self.tools('update')
        self.assertNotIn('the copy differs from', out)

    def test_the_next_update_names_the_stopped_update_and_touches_nothing(self):
        new = self.stopped_after_the_swap()
        rc, out = self.tools('update')
        self.assertEqual(rc, 1, out)
        self.assertIn(f'fuck-my-shit-mountain.old-{self.first[:12]} beside it is left from an update that was stopped',
                      out)
        self.assertEqual(self.last()['fmsm']['action'], 'refused')
        with open(self.prov) as f:
            self.assertIn(f'Commit: {self.first}', f.read(), 'the PROVENANCE file is not rewritten by the refusal')
        with open(os.path.join(self.copy, 'SKILL.md')) as f:
            self.assertEqual(f.read(), 's2\n', 'nothing was touched')
        with open(os.path.join(self.copy + '.old-' + self.first[:12], 'SKILL.md')) as f:
            self.assertEqual(f.read(), 's1\n', 'the .old- folder holds the copy from before the update')

    def test_control_a_finished_update_leaves_no_old_folder(self):
        new = self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        rc, out = self.tools('update')
        self.assertEqual(rc, 0, out)
        self.assertEqual(sorted(os.listdir(os.path.dirname(self.copy))),
                         ['PROVENANCE-fuck-my-shit-mountain.md', 'fuck-my-shit-mountain'])
        with open(self.prov) as f:
            self.assertIn(f'Commit: {new}', f.read())

    def test_control_a_copy_edited_by_hand_is_still_refused_as_changed(self):
        self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        T.write(os.path.join(self.copy, 'rules', 'save.md'), 'edited by hand\n')
        rc, out = self.tools('update')
        self.assertEqual(rc, 1, out)
        self.assertIn('the copy differs from', out)


for _name in [n for n in dir(T.Copy) if n.startswith('test_')]:
    setattr(StoppedBeforeProvenance, _name, None)   # the harness only: Copy's own rows run in tests/test_tools.py


if __name__ == '__main__':
    unittest.main()
