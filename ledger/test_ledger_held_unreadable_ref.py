"""ledger.py held: "Test files added by PRs merged 30+ days ago that are not at `ref` under the same path". A file is
"not at ref" only when the ref was read: a ref the clone does not have, or a clone that is not there, is not an empty
tree (docs/code-standard.md, TRUTH-1: "Unknown never becomes 0, false, "" or a default"). held then stops, names the
failed git call, and leaves HELD.md as it was. The GitHub reads are replaced by a stand-in; git runs on a throwaway
clone.
Run: python3 -m unittest test_ledger_held_unreadable_ref -v   (from this folder)"""
import datetime as dt
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # callers may run python3 -I
import ledger as L  # noqa: E402

TEST = 'src/reminders.test.ts'
GONE = 'src/old.test.ts'


def git(clone, *a):
    subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', *a], cwd=clone, check=True,
                   capture_output=True)


class HeldWithAnUnreadableRef(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp(prefix='held-')
        self.addCleanup(shutil.rmtree, self.t, True)
        self.clone = clone = os.path.join(self.t, 'clone')
        os.makedirs(os.path.join(clone, 'src'))
        for name in (TEST, GONE):
            with open(os.path.join(clone, name), 'w') as f:
                f.write("it('keeps the reminder', () => {});\n")
        git(clone, 'init', '-q', '-b', 'main')
        git(clone, 'add', '-A')
        git(clone, 'commit', '-q', '-m', 'm')
        git(clone, 'rm', '-q', GONE)
        git(clone, 'commit', '-q', '-m', 'drop the old test')
        merged = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=40)).strftime('%Y-%m-%dT%H:%M:%SZ')

        def gh_lines(path, jq):
            if '/files' in path:
                return [{'f': TEST, 'a': 1}, {'f': GONE, 'a': 1}]
            return [{'id': 12, 'merged': merged}]
        for name, value in (('CLONE', clone), ('STATE', self.t), ('gh_lines', gh_lines)):
            old = getattr(L, name)
            setattr(L, name, value)
            self.addCleanup(setattr, L, name, old)
        self.held_path = os.path.join(self.t, 'HELD.md')

    def held_md(self, ref):
        L.held(ref)
        with open(self.held_path) as f:
            return f.read()

    def refused(self, ref):
        with open(self.held_path, 'w') as f:
            f.write('the last report\n')
        with self.assertRaises(SystemExit) as e:
            L.held(ref)
        with open(self.held_path) as f:
            self.assertEqual(f.read(), 'the last report\n')
        return str(e.exception.code)

    def test_a_test_file_is_not_reported_gone_from_a_ref_the_clone_does_not_have(self):
        why = self.refused('upstream/main')
        self.assertIn('git ls-tree failed', why)
        self.assertIn('nothing written', why)

    def test_a_clone_that_is_not_there_is_refused_too(self):
        L.CLONE = os.path.join(self.t, 'no-such-clone')
        self.assertIn('git ls-tree failed', self.refused('main'))

    def test_control_a_test_file_present_at_a_readable_ref_is_not_reported(self):
        out = self.held_md('main')
        self.assertNotIn(TEST, out)

    def test_control_a_test_file_deleted_at_a_readable_ref_names_its_delete_commit(self):
        out = self.held_md('main')
        self.assertRegex(out, rf'- #12 `{GONE}`: deleted in [0-9a-f]+ \d{{4}}-\d\d-\d\d drop the old test')

    def test_control_the_witness_ref_reads_none_when_nothing_is_gone(self):
        git(self.clone, 'checkout', '-q', '-b', 'kept', 'HEAD~1')
        self.assertIn('\nnone\n', self.held_md('kept'))


if __name__ == '__main__':
    unittest.main()
