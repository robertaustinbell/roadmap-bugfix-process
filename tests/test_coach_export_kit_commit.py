"""scripts/coach/export.py kit_commit(): the "Kit commit:" line of the bundle marks local changes, and a status read that
failed is not shown as a clean copy.

The docstring (export.py:11) puts in the bundle "the kit commit this script lives in (or `unknown`)", and kit_commit adds
" (with local changes)" when `git status` lists a change (export.py:154-158). docs/code-standard.md TRUTH-1: unknown
never becomes 0, false, "" or a default. The rows replace export.sp.run, so no real git runs.
Self-run R20261204-3 D-5: every way the status read can fail (an exit that is not 0, also with output; a time-out;
git missing) gives the mark " (local changes not read)".
Run from the repo root: python3 -I -m unittest discover -s tests -p test_coach_export_kit_commit.py
"""
import os
import subprocess as sp
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'coach'))
import export as EX  # noqa: E402

HEAD = 'a' * 40


class FakeGit:
    """rev-parse prints HEAD; status answers as told: (rc, stdout) or an exception to raise."""
    def __init__(self, status):
        self.status = status

    def __call__(self, argv, **kw):
        if 'rev-parse' in argv:
            return sp.CompletedProcess(argv, 0, HEAD + '\n', '')
        if isinstance(self.status, BaseException):
            raise self.status
        rc, out = self.status
        return sp.CompletedProcess(argv, rc, out, 'fatal: synthetic' if rc else '')


class KitCommit(unittest.TestCase):
    def commit(self, status):
        real = EX.sp.run
        EX.sp.run = FakeGit(status)
        try:
            return EX.kit_commit()
        finally:
            EX.sp.run = real

    def test_a_status_read_that_fails_is_not_shown_as_a_clean_copy(self):
        got = self.commit((128, ''))
        self.assertNotEqual(got, HEAD)
        self.assertTrue(got.startswith(HEAD), got)

    def test_a_status_read_that_times_out_is_not_shown_as_a_clean_copy(self):
        got = self.commit(sp.TimeoutExpired(['git'], 20))
        self.assertNotEqual(got, HEAD)
        self.assertTrue(got.startswith(HEAD), got)

    def test_each_unread_status_is_marked_as_not_read(self):
        for status in ((128, ''), (1, ' M scripts/x.py\n'), sp.TimeoutExpired(['git'], 20), OSError('no git'),
                       sp.SubprocessError('synthetic')):
            with self.subTest(status=repr(status)):
                self.assertEqual(self.commit(status), HEAD + ' (local changes not read)')

    def test_control_a_clean_copy_is_the_bare_commit(self):
        self.assertEqual(self.commit((0, '')), HEAD)

    def test_control_a_changed_copy_is_marked(self):
        self.assertEqual(self.commit((0, ' M scripts/x.py\n')), HEAD + ' (with local changes)')


if __name__ == '__main__':
    unittest.main()
