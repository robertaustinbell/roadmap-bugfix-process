"""scripts/tools.py: a copied skill folder with its PROVENANCE file beside it, kept inside some other git repository
(a dotfiles or project repository that holds the skills folder). The docstring (tools.py:17-24) gives two kinds of
folder: a git clone of the tool "(or sits inside one)", updated by a fetch and a fast-forward; and a copy with a
PROVENANCE-*.md beside it, updated by a fresh copy of upstream's folder. These rows hold that such a copy is updated
as a copy and that the outer repository is not fetched or moved: a folder that is not the top of its repository and
has a PROVENANCE file beside it is a copy (self-run R20261205-4 D-16). A folder that is the top of its own clone is
a clone, and a folder inside a clone with no PROVENANCE file beside it is still read as part of that clone. A folder
with two or more PROVENANCE files beside it, not exactly one of them naming it, is a copy whose file cannot be told:
it is refused by name and nothing is touched, in or outside a repository (D-16, review repair).
Local repositories only.
The harness is tests/test_tools.py's Copy.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_tools_copy_inside_a_repo.py"""
import os
import unittest

import test_tools as T


class CopyInsideARepo(T.Copy):
    def outer_repo_one_commit_behind(self):
        """Make the folder that holds skills/ a clean clone of a repository whose origin is one commit ahead."""
        work = self.upstream('dotfiles', {'notes.md': 'n1\n'})
        origin = os.path.join(self.tmp, 'upstream', 'dotfiles.git')
        T.git('clone', '-q', '--bare', work, origin)
        outer = self.tmp
        T.git('init', '-q', outer)
        T.git('remote', 'add', 'origin', origin, cwd=outer)
        T.git('fetch', '-q', 'origin', cwd=outer)
        T.git('checkout', '-q', '-b', 'main', '--track', 'origin/main', cwd=outer)
        T.write(os.path.join(outer, '.git', 'info', 'exclude'), 'bin/\nstate/\nupstream/\nskills/\n')
        before = T.git('rev-parse', 'HEAD', cwd=outer)
        T.write(os.path.join(work, 'notes.md'), 'n2\n')
        T.git('commit', '-q', '-am', 'second', cwd=work)
        T.git('push', '-q', origin, 'HEAD:main', cwd=work)
        return outer, before

    def test_a_copy_inside_another_repository_is_updated_as_a_copy(self):
        outer, before = self.outer_repo_one_commit_behind()
        new = self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        rc, out = self.tools('update')
        with open(os.path.join(self.copy, 'SKILL.md')) as f:
            self.assertEqual(f.read(), 's2\n', out)

    def test_the_outer_repository_is_not_moved(self):
        outer, before = self.outer_repo_one_commit_behind()
        self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        rc, out = self.tools('update')
        self.assertEqual(T.git('rev-parse', 'HEAD', cwd=outer), before, out)

    def test_check_reads_the_commit_from_the_provenance_file_and_leaves_the_outer_repository(self):
        outer, before = self.outer_repo_one_commit_behind()
        new = self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        rc, out = self.tools('check')
        self.assertEqual(rc, 0, out)
        self.assertIn(f'fmsm: installed {self.first[:12]}, latest {new[:12]}, update available', out)
        self.assertEqual(self.last()['fmsm']['kind'], 'copy')
        self.assertEqual(T.git('rev-parse', 'HEAD', cwd=outer), before, out)

    def test_control_a_copy_outside_any_repository_is_updated_as_a_copy(self):
        self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        rc, out = self.tools('update')
        self.assertEqual(rc, 0, out)
        with open(os.path.join(self.copy, 'SKILL.md')) as f:
            self.assertEqual(f.read(), 's2\n', out)

    # Two or more PROVENANCE files beside the folder and not exactly one of them names it: the folder is still a copy
    # (the repository around it is never fetched or moved), and which file is its own cannot be told, so the copy is
    # refused by name and nothing is touched (self-run R20261205-4 D-16, review repair).
    def two_provenance_files(self, names=('PROVENANCE-fmsm.md', 'PROVENANCE-other.md')):
        parent = os.path.dirname(self.copy)
        os.rename(self.prov, os.path.join(parent, names[0]))
        for name in names[1:]:
            T.write(os.path.join(parent, name), f'Source: {self.up}\nFolder: .\nCommit: {"0" * 40}\n')

    def assert_unclear_and_untouched(self, rc, out, which):
        self.assertEqual(rc, 1, out)
        self.assertIn('REFUSED: fmsm', out)
        self.assertIn(f'2 PROVENANCE-*.md files are beside it and {which} names the folder', out)
        with open(os.path.join(self.copy, 'SKILL.md')) as f:
            self.assertEqual(f.read(), 's1\n', out)
        self.assertNotEqual(self.last()['fmsm']['kind'], 'clone', out)

    def test_two_provenance_files_naming_none_leave_the_outer_repository_unmoved(self):
        outer, before = self.outer_repo_one_commit_behind()
        self.two_provenance_files()
        self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        rc, out = self.tools('update')
        self.assertEqual(T.git('rev-parse', 'HEAD', cwd=outer), before, out)
        self.assert_unclear_and_untouched(rc, out, 'none')

    def test_two_provenance_files_both_naming_the_folder_leave_the_outer_repository_unmoved(self):
        outer, before = self.outer_repo_one_commit_behind()
        self.two_provenance_files(('PROVENANCE-fuck-my-shit-mountain.md', 'PROVENANCE-fuck-my-shit-mountain-old.md'))
        self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        rc, out = self.tools('update')
        self.assertEqual(T.git('rev-parse', 'HEAD', cwd=outer), before, out)
        self.assert_unclear_and_untouched(rc, out, 'more than one')

    def test_check_with_two_provenance_files_does_not_record_the_outer_repository(self):
        outer, before = self.outer_repo_one_commit_behind()
        self.two_provenance_files()
        rc, out = self.tools('check')
        self.assertEqual(rc, 0, out)
        got = self.last()['fmsm']
        self.assertEqual((got['kind'], got['before'], got['action']), ('unknown', None, 'refused'), out)
        self.assertEqual(T.git('rev-parse', 'HEAD', cwd=outer), before, out)

    def test_two_provenance_files_naming_none_outside_any_repository_are_refused(self):
        self.two_provenance_files()
        self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        rc, out = self.tools('update')
        self.assert_unclear_and_untouched(rc, out, 'none')

    def test_control_two_provenance_files_one_naming_the_folder_is_updated_as_a_copy(self):
        outer, before = self.outer_repo_one_commit_behind()
        self.two_provenance_files(('PROVENANCE-fuck-my-shit-mountain.md', 'PROVENANCE-other.md'))
        new = self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        rc, out = self.tools('update')
        self.assertEqual(rc, 0, out)
        self.assertIn(f'fmsm: {self.first[:12]} -> {new[:12]}, updated', out)
        self.assertEqual(T.git('rev-parse', 'HEAD', cwd=outer), before, out)


class CloneWithAProvenanceFileBeside(T.Clone):
    def test_control_a_folder_that_is_the_top_of_its_clone_is_a_clone(self):
        T.write(os.path.join(os.path.dirname(self.clone), 'PROVENANCE-tob.md'),
                f'Source: {self.up}\nFolder: .\nCommit: {"0" * 40}\n')
        new = self.advance(self.up, {'plugins/a/SKILL.md': 'a2\n'})
        rc, out = self.tools('update')
        self.assertEqual(rc, 0, out)
        self.assertEqual(T.git('rev-parse', 'HEAD', cwd=self.clone), new)
        self.assertEqual(self.last()['trail-of-bits']['kind'], 'clone')


for _base, _cls in ((T.Copy, CopyInsideARepo), (T.Clone, CloneWithAProvenanceFileBeside)):
    for _name in [n for n in dir(_base) if n.startswith('test_')]:
        setattr(_cls, _name, None)   # the harness only: its own rows run in tests/test_tools.py
del _base, _cls, _name               # a TestCase class left at module level would be run again here


if __name__ == '__main__':
    unittest.main()
