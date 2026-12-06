#!/usr/bin/env python3
"""The two replays GATES.md cites as the evidence that a check may block: replay_story_has.py "Prints counts for the
old and the new check" (its docstring), and replay_posted_text.py replays gates.verdict_lines and
gates.harm_class_hits over commit messages, "Prints the totals and up to 10 refused lines; exit 1 if any line is
refused" (its docstring). Each row fails when a counting clause is removed (the hand mutants of self-run R20261205-4,
test-strength on gate-proofs). The story replay counts each check's refusals, the commits with no US id it skips, and
replays no more commits than its second argument. The posted-text replay counts commit messages, lines and refused
lines, lists each refused line with its commit and kind (10 at most), reads at most -n messages and never fewer than
one, and stops with a message and no count on a ref or a clone it may not read. Local repositories only; the harness
of the first is test_story_labels.ReplayReads.
Run: cd gates && python3 -E -s -m unittest test_replay_counts -v"""
import hermetic  # noqa: F401
import contextlib, io, os, shutil, subprocess, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_prepost_check as TP  # noqa: E402,F401  (sets SCRATCH, an allowed folder for gates.safe_path)
import test_story_labels as TS  # noqa: E402
import replay_posted_text as RP  # noqa: E402

V = 'VER' + 'DICT:'          # split, so this file never holds the refused line start whole
HARM = 'Harm' + ': H2'


class StoryReplayCounts(TS.ReplayReads):
    def test_the_new_check_counts_the_commit_that_reuses_an_id_its_parent_has(self):
        self.assertIn('new check refuses: 1', self.replayed_under())

    def test_control_a_history_with_no_reused_id_counts_0(self):
        repo, g = self.clone([('README.md', 'r\n', 'start'), ('docs/user-stories.md', self.STORY1, 'US-01 first'),
                              ('docs/user-stories.md', self.STORY2, 'US-01 second')])
        g('update-ref', 'refs/remotes/upstream/main', 'HEAD')
        self.assertIn('old check refuses: 0   new check refuses: 0', self.replay(repo))

    def test_the_old_check_counts_the_commit_whose_parent_has_the_id_under_no_heading_of_its_story(self):
        # old_story_has reads the whole parent story when the parent has no heading for the subject's story: the
        # parent's US-01 AC1 counts against US-02 AC1. The new check reads per story and refuses nothing here.
        repo, g = self.clone([('README.md', 'r\n', 'start'), ('docs/user-stories.md', self.STORY1, 'US-01 first'),
                              ('docs/user-stories.md', self.STORY1 + '\n## US-02 Two\n- AC1 (b): two.\n',
                               'US-02 second')])
        g('update-ref', 'refs/remotes/upstream/main', 'HEAD')
        self.assertIn('old check refuses: 1   new check refuses: 0', self.replay(repo))

    def test_a_commit_with_no_us_id_in_its_subject_is_skipped_and_counted(self):
        repo, g = self.clone([('README.md', 'r\n', 'start'), ('docs/user-stories.md', self.STORY1, 'US-01 first'),
                              ('docs/user-stories.md', self.STORY2, 'second, no story id')])
        g('update-ref', 'refs/remotes/upstream/main', 'HEAD')
        self.assertIn('commits replayed: 1 (skipped 1 with no US id in the subject)', self.replay(repo))

    def test_the_second_argument_caps_the_commits_replayed(self):
        import contextlib, io
        from unittest import mock
        import replay_story_has as R
        repo, g = self.clone([('README.md', 'r\n', 'start'), ('docs/user-stories.md', self.STORY1, 'US-01 first'),
                              ('docs/user-stories.md', self.STORY2, 'US-01 second')])
        g('update-ref', 'refs/remotes/upstream/main', 'HEAD')
        out = io.StringIO()
        with mock.patch.object(R, 'repo_dir', lambda arg: repo), mock.patch('sys.argv', ['x', repo, '1']), \
                contextlib.redirect_stdout(out):
            R.main()
        self.assertIn('commits replayed: 1 ', out.getvalue())


for _name in [n for n in dir(TS.ReplayReads) if n.startswith('test_')]:
    setattr(StoryReplayCounts, _name, None)   # the harness only: its own rows run in test_story_labels


class PostedTextReplay(unittest.TestCase):
    def clone(self, messages):
        d = tempfile.mkdtemp(prefix='replay-posted-', dir=os.environ['SCRATCH'])
        self.addCleanup(shutil.rmtree, d, True)
        g = lambda *a: subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', *a], cwd=d,
                                      check=True, capture_output=True)
        g('init', '-q', '-b', 'main')
        for i, m in enumerate(messages):
            g('commit', '-q', '--allow-empty', '-m', m)
        return d

    def run_main(self, d):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = RP.main([d, '--ref', 'main'])
        return rc, out.getvalue()

    def test_a_verdict_line_in_a_commit_message_is_refused(self):
        rc, out = self.run_main(self.clone(['plain', f'fix\n\n{V} APPROVE']))
        self.assertEqual((rc, out.splitlines()[0]), (1, '2 commit messages, 4 lines, 1 refused'), out)

    def test_the_private_class_line_in_a_commit_message_is_refused(self):
        rc, out = self.run_main(self.clone(['plain', f'fix\n\n{HARM}']))
        self.assertEqual((rc, out.splitlines()[0]), (1, '2 commit messages, 4 lines, 1 refused'), out)

    def run_n(self, d, n):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = RP.main([d, '--ref', 'main', '-n', n])
        return rc, out.getvalue()

    def test_each_refused_line_is_listed_with_its_commit_and_kind(self):
        d = self.clone(['plain', f'fix\n\n{V} APPROVE', f'more\n\n{HARM}'])
        rc, out = self.run_main(d)
        sha = lambda rev: subprocess.run(['git', 'log', '-1', '--format=%h', rev], cwd=d, capture_output=True,
                                         text=True, check=True).stdout.strip()
        self.assertEqual((rc, out.splitlines()), (1, ['3 commit messages, 7 lines, 2 refused',
                                                      f'  {sha("HEAD")} harm class: {HARM}',
                                                      f'  {sha("HEAD~1")} verdict line: {V} APPROVE']), out)

    def test_at_most_10_refused_lines_are_listed(self):
        rc, out = self.run_main(self.clone([f'fix {i}\n\n{V} APPROVE' for i in range(11)]))
        self.assertEqual((rc, out.splitlines()[0], len(out.splitlines())),
                         (1, '11 commit messages, 33 lines, 11 refused', 11), out)

    def test_n_caps_the_commit_messages_read(self):
        rc, out = self.run_n(self.clone([f'fix\n\n{V} APPROVE', 'plain']), '1')
        self.assertEqual((rc, out.splitlines()[0]), (0, '1 commit messages, 1 lines, 0 refused'), out)

    def test_n_of_0_still_reads_one_commit_message(self):
        rc, out = self.run_n(self.clone(['plain', f'fix\n\n{V} APPROVE']), '0')
        self.assertEqual((rc, out.splitlines()[0]), (1, '1 commit messages, 3 lines, 1 refused'), out)

    def test_a_ref_that_reads_as_an_option_stops_the_replay_with_no_count(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as cm:
            RP.main([self.clone(['plain']), '--ref=-p'])
        self.assertEqual(str(cm.exception.code), "replay_posted_text: not a valid ref: '-p'")
        self.assertEqual(out.getvalue(), '')

    def test_a_clone_outside_the_allowed_folders_stops_the_replay_with_no_count(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as cm:
            RP.main(['/', '--ref', 'main'])
        self.assertTrue(str(cm.exception.code).startswith("replay_posted_text: path '/' is outside the allowed"),
                        cm.exception.code)
        self.assertEqual(out.getvalue(), '')

    def test_control_plain_messages_are_not_refused(self):
        rc, out = self.run_main(self.clone(['plain', 'fix\n\nmore words']))
        self.assertEqual((rc, out.splitlines()[0]), (0, '2 commit messages, 4 lines, 0 refused'), out)


if __name__ == '__main__':
    unittest.main()
