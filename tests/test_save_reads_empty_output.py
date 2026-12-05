"""save_reads.py: a gh read that exits 0 and prints nothing is a read that failed, not an answer.

The module's rule (save_reads.py:103-106): "A read that fails is never written as an empty file ... Every failed read is
printed as a line that starts FAILED: ... the exit status is 1 when M is not 0", and the paged file read "replaces
files" of a pull request that showed 100 (save_reads.py:23-26). docs/code-standard.md TRUTH-1: unknown never becomes 0,
false, "" or a default. A paged `gh api ... -q` that printed nothing is how ledger.py's others_events gave 0 for an
unread count (commit 9ee94b6, R20261204-2 D-16). The harness is tests/test_save_reads.py's (Base, FakeGh).
Self-run R20261204-3 D-3. Neighbour forms pinned too: output that is only white space, and a paged list shorter than
the 100 files the first read showed.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_save_reads_empty_output.py
"""
import json
import os
import unittest

from test_save_reads import Base, files


class EmptyOutput(Base):
    def test_a_paged_file_read_that_prints_nothing_is_a_failed_read(self):
        self.gh.answers['pulls/6/files'] = ''
        rc, out = self.save('--only', 'open-prs')
        self.assertIn('FAILED: the file list of pull request 6', out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.read('open-prs.json.exit'), '1\n')

    def test_an_open_pull_request_list_that_prints_nothing_is_a_failed_read(self):
        self.gh.answers['pr list'] = ''
        rc, out = self.save('--only', 'open-prs')
        self.assertIn('FAILED: open-prs.json', out)
        self.assertEqual(rc, 1, out)

    def test_an_issue_list_that_prints_nothing_is_a_failed_read(self):
        self.assertEqual(self.save('--only', 'issues')[0], 0)
        self.gh.answers['issue list'] = ''
        rc, out = self.save('--only', 'issues')
        self.assertIn('FAILED: issues.json', out)
        self.assertEqual(rc, 1, out)

    def test_a_pull_request_view_that_prints_nothing_is_a_failed_read(self):
        self.gh.answers['pr view 41 '] = ''
        rc, out = self.save('--only', 'issues', '--pr', '41')
        self.assertIn('FAILED: pr/41.json', out)
        self.assertEqual(rc, 1, out)

    def test_a_paged_file_read_that_prints_only_white_space_is_a_failed_read(self):
        self.gh.answers['pulls/6/files'] = '\n  \n'
        rc, out = self.save('--only', 'open-prs')
        self.assertIn('FAILED: the file list of pull request 6', out)
        self.assertEqual(self.read('open-prs.json.exit'), '1\n')

    def test_a_list_read_that_prints_only_white_space_is_a_failed_read(self):
        self.gh.answers['issue list'] = ' \n'
        rc, out = self.save('--only', 'issues')
        self.assertIn('FAILED: issues.json: exit 1: gh exited 0 and printed nothing', out)
        self.assertEqual(rc, 1, out)

    def test_a_paged_file_read_shorter_than_the_first_read_is_a_failed_read(self):
        self.gh.answers['pulls/6/files'] = '\n'.join(json.dumps(f) for f in files(99))
        rc, out = self.save('--only', 'open-prs')
        self.assertIn('FAILED: the file list of pull request 6', out)
        self.assertIn('fewer than the 100', out)
        self.assertEqual(self.read('open-prs.json.exit'), '1\n')

    def test_control_a_paged_file_read_of_exactly_the_files_shown_replaces_the_list(self):
        self.gh.answers['pulls/6/files'] = '\n'.join(json.dumps(f) for f in files(100))
        rc, out = self.save('--only', 'open-prs')
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.read('open-prs.json.exit'), '0\n')

    def test_control_an_empty_list_printed_as_brackets_is_a_read_that_worked(self):
        self.gh.answers['issue list'] = []
        rc, out = self.save('--only', 'issues')
        self.assertEqual(rc, 0, out)
        self.assertEqual(json.loads(self.read('issues.json')), [])

    def test_control_a_paged_file_read_that_prints_every_file_replaces_the_list(self):
        rc, out = self.save('--only', 'open-prs')
        self.assertEqual(rc, 0, out)
        prs = json.loads(self.read('open-prs.json'))
        self.assertEqual(len([p for p in prs if p['number'] == 6][0]['files']), 205)
        self.assertEqual(self.read('open-prs.json.exit'), '0\n')


if __name__ == '__main__':
    unittest.main()
