"""scripts/tools.py: the file names of a copied skill folder and of a clone are read as git stores them.

An update of a copy writes each file of the folder at upstream HEAD into the staged copy under its own name, so a name
with a non-ASCII letter, a quote mark, a backslash or a tab is copied as that name, the copy then equals its commit,
and the changed files are listed by their own names. A name that is not a plain path inside the folder (an empty
part, `.` or `..`) is refused before anything is written, and nothing is touched. Self-run R20261205-4 D-43.
The harness is tests/test_tools.py's (Copy and Clone: local upstream repositories).
Run from the repo root: python3 -I -m unittest discover -s tests -p test_tools_copy_file_names.py
"""
import os
import unittest

import test_tools as T

ODD = ('fuck-my-shit-mountain/résumé.md', 'fuck-my-shit-mountain/say "hi".md',
       'fuck-my-shit-mountain/back\\slash.md', 'fuck-my-shit-mountain/tab\there.md')


class CopyFileNames(T.Copy):
    def beside(self):
        return sorted(os.listdir(os.path.dirname(self.copy)))

    def test_a_non_ascii_name_is_copied_under_its_own_name(self):
        new = self.advance(self.up, {ODD[0]: 'cv\n'})
        rc, out = self.tools('update')
        self.assertEqual(rc, 0, out)
        with open(os.path.join(self.copy, 'résumé.md')) as f:
            self.assertEqual(f.read(), 'cv\n')
        self.assertEqual(self.beside(), ['PROVENANCE-fuck-my-shit-mountain.md', 'fuck-my-shit-mountain'],
                         'nothing is written beside the copy')
        self.assertEqual(self.last()['fmsm']['changed'], [ODD[0]])
        rc, out = self.tools('update')
        self.assertEqual(rc, 0, out)
        self.assertIn(f'fmsm: {new[:12]}, already latest', out)

    def test_names_git_quotes_are_copied_under_their_own_names(self):
        self.advance(self.up, {n: 'x\n' for n in ODD[1:]})
        rc, out = self.tools('update')
        self.assertEqual(rc, 0, out)
        for n in ODD[1:]:
            self.assertTrue(os.path.isfile(os.path.join(self.copy, os.path.basename(n))), n)
        self.assertEqual(self.beside(), ['PROVENANCE-fuck-my-shit-mountain.md', 'fuck-my-shit-mountain'])
        self.assertEqual(sorted(self.last()['fmsm']['changed']), sorted(ODD[1:]))
        rc, out = self.tools('update')
        self.assertEqual(rc, 0, out)
        self.assertIn('already latest', out)

    def test_a_copy_at_a_commit_with_a_non_ascii_name_is_not_read_as_changed(self):
        new = self.advance(self.up, {ODD[0]: 'cv\n'})
        T.write(os.path.join(self.copy, 'résumé.md'), 'cv\n')
        with open(self.prov, 'w') as f:
            f.write(f'Source: {self.up}\nFolder: fuck-my-shit-mountain/\nCommit: {new}\n')
        rc, out = self.tools('update')
        self.assertEqual(rc, 0, out)
        self.assertIn('already latest', out)

    def tree_with_a_dot_dot_part(self):
        """A commit whose folder holds a subtree named `..` (git mktree takes it; git add never makes one)."""
        path = os.path.join(self.tmp, 'payload.md')
        T.write(path, 'outside\n')
        blob = T.git('hash-object', '-w', path, cwd=self.up)
        inner = T.sp.run(T.GIT + ['mktree'], cwd=self.up, input=f'100644 blob {blob}\tpayload.md\n',
                         capture_output=True, text=True, check=True).stdout.strip()
        sub = T.git('ls-tree', 'HEAD', 'fuck-my-shit-mountain', cwd=self.up).split()[2]
        listing = T.git('ls-tree', sub, cwd=self.up) + f'\n040000 tree {inner}\t..\n'
        sub2 = T.sp.run(T.GIT + ['mktree'], cwd=self.up, input=listing, capture_output=True, text=True,
                        check=True).stdout.strip()
        root = T.git('ls-tree', 'HEAD', cwd=self.up).replace(sub, sub2) + '\n'
        top = T.sp.run(T.GIT + ['mktree'], cwd=self.up, input=root, capture_output=True, text=True,
                       check=True).stdout.strip()
        commit = T.git('commit-tree', top, '-p', 'HEAD', '-m', 'odd', cwd=self.up)
        T.git('update-ref', 'HEAD', commit, cwd=self.up)
        return commit

    def test_a_name_with_a_dot_dot_part_is_refused_and_nothing_is_written(self):
        self.tree_with_a_dot_dot_part()
        rc, out = self.tools('update')
        self.assertEqual(rc, 1, out)
        self.assertIn('REFUSED: fmsm: ', out)
        self.assertIn('not a plain path inside the folder', out)
        self.assertEqual(self.last()['fmsm']['action'], 'refused')
        self.assertEqual(self.beside(), ['PROVENANCE-fuck-my-shit-mountain.md', 'fuck-my-shit-mountain'],
                         'nothing is written beside the copy')
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(self.copy), 'payload.md')))
        with open(os.path.join(self.copy, 'SKILL.md')) as f:
            self.assertEqual(f.read(), 's1\n', 'nothing was touched')
        with open(self.prov) as f:
            self.assertIn(f'Commit: {self.first}', f.read())

    def test_a_name_with_a_dot_dot_part_in_the_provenance_commit_is_refused_by_that_rule(self):
        odd = self.tree_with_a_dot_dot_part()
        with open(self.prov, 'w') as f:
            f.write(f'Source: {self.up}\nFolder: fuck-my-shit-mountain/\nCommit: {odd}\n')
        self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})     # HEAD holds plain names only
        rc, out = self.tools('update')
        self.assertEqual(rc, 1, out)
        self.assertIn('not a plain path inside the folder', out)
        with open(os.path.join(self.copy, 'SKILL.md')) as f:
            self.assertEqual(f.read(), 's1\n', 'nothing was touched')

    def test_control_a_plain_ascii_name_is_copied(self):
        self.advance(self.up, {'fuck-my-shit-mountain/resume.md': 'cv\n'})
        rc, out = self.tools('update')
        self.assertEqual(rc, 0, out)
        self.assertTrue(os.path.isfile(os.path.join(self.copy, 'resume.md')))
        self.assertEqual(self.last()['fmsm']['changed'], ['fuck-my-shit-mountain/resume.md'])


class CloneFileNames(T.Clone):
    def test_the_changed_files_of_a_clone_are_listed_by_their_own_names(self):
        self.advance(self.up, {'plugins/a/résumé.md': 'cv\n', 'plugins/a/say "hi".md': 'x\n'})
        rc, out = self.tools('update')
        self.assertEqual(rc, 0, out)
        self.assertEqual(sorted(self.last()['trail-of-bits']['changed']),
                         sorted(['plugins/a/résumé.md', 'plugins/a/say "hi".md']))


class TreeFiles(unittest.TestCase):
    """tree_files and plain_path on their own: a listed path outside the folder is never read as a name inside it."""
    def setUp(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('tools_under_test', T.TOOLS)
        self.tools = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.tools)

    def listing(self, raw):
        self.tools.run = lambda *a, **k: (0, raw, b'')
        return self.tools.tree_files('/nowhere', '0' * 40, 'skill')

    def test_a_path_outside_the_folder_is_not_a_plain_path_inside_it(self):
        files = self.listing(b'100644 blob ' + b'1' * 40 + b'\tother/x.md\0')
        self.assertEqual([self.tools.plain_path(n) for n in files], [False], files)

    def test_names_that_are_not_plain_paths(self):
        for name in ('', '.', '..', 'a/../b', 'a//b', '/abs', 'a/', './a'):
            self.assertFalse(self.tools.plain_path(name), name)

    def test_control_a_path_inside_the_folder_is_its_name_in_the_folder(self):
        files = self.listing(b'100644 blob ' + b'1' * 40 + b'\tskill/sub/x y.md\0')
        self.assertEqual(list(files), ['sub/x y.md'])
        self.assertTrue(self.tools.plain_path('sub/x y.md'))


for _base, _cls in ((T.Copy, CopyFileNames), (T.Clone, CloneFileNames)):
    for _name in [n for n in dir(_base) if n.startswith('test_')]:
        setattr(_cls, _name, None)   # the harness only: its own rows run in tests/test_tools.py
del _base, _cls, _name               # a TestCase class left at module level would be run again here


if __name__ == '__main__':
    unittest.main()
