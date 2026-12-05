"""ledger.py: only a count of 0 timeline events from others is "no visible response". A count that could not be read
is unknown (docs/code-standard.md, TRUTH-1: "Unknown never becomes 0, false, "" or a default"): the weekly report
says so once and keeps what the last report knew, and others_events gives None, never 0, for a read that failed or
printed no count. The GitHub read is a stand-in `gh` first on PATH; nothing reaches GitHub.
Run: python3 -m unittest test_ledger_unknown_response -v   (from this folder)"""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # callers may run python3 -I
import ledger as L  # noqa: E402

AGE = L.STALE_DAYS + 5
NO_RESPONSE = f"- {L.STALE_DAYS} days with no visible response: H2 #7 (issue, {AGE} d): t7"
UNKNOWN = f"- {L.STALE_DAYS} days or older, response count unknown (timeline not read): H2 #7 (issue, {AGE} d): t7"


def row(others, age=AGE, **extra):
    r = {"id": 7, "kind": "issue", "title": "t7", "state": "open", "harm": "H2", "split": False,
         "age_days": age, "events_by_others": others, "merged": None, "closed": None}
    r.update(extra)
    return r


class UnknownResponseCount(unittest.TestCase):
    def test_an_issue_whose_timeline_could_not_be_read_is_not_reported_as_having_no_response(self):
        lines, _ = L.report_lines([row(None)], {"7": {"stale": False}})
        self.assertFalse([l for l in lines if 'no visible response' in l], lines)

    def test_an_unknown_count_is_said_once_as_unknown(self):
        lines, high = L.report_lines([row(None)], {"7": {"stale": False}})
        self.assertEqual(lines, [UNKNOWN])
        self.assertEqual(L.report_lines([row(None)], high)[0], [])

    def test_a_row_with_no_count_at_all_is_unknown_too(self):
        r = row(None)
        del r["events_by_others"]
        self.assertEqual(L.report_lines([r], {"7": {"stale": False}})[0], [UNKNOWN])

    def test_an_unknown_week_is_not_remembered_as_stale_so_a_later_zero_is_still_reported(self):
        _, high = L.report_lines([row(None)], {"7": {"stale": False}})
        self.assertFalse(high["7"]["stale"])
        self.assertEqual(L.report_lines([row(0)], high)[0], [NO_RESPONSE])

    def test_an_unknown_week_keeps_a_stale_row_stale_so_its_line_is_not_repeated(self):
        _, high = L.report_lines([row(None)], {"7": {"stale": True}})
        self.assertTrue(high["7"]["stale"])
        self.assertEqual(L.report_lines([row(0)], high)[0], [])

    def test_an_unknown_count_under_the_limit_says_nothing(self):
        self.assertEqual(L.report_lines([row(None, age=L.STALE_DAYS - 1)], {"7": {"stale": False}})[0], [])

    def test_control_an_issue_with_zero_events_by_others_is_reported_as_having_no_response(self):
        lines, _ = L.report_lines([row(0)], {"7": {"stale": False}})
        self.assertEqual(lines, [NO_RESPONSE])

    def test_control_an_issue_with_a_response_is_not_reported(self):
        self.assertEqual(L.report_lines([row(2)], {"7": {"stale": False}})[0], [])


GH = '''#!/bin/sh
printf '%s'
exit {}
'''


class OthersEvents(unittest.TestCase):
    def count(self, stdout, rc=0):
        d = tempfile.mkdtemp(prefix='ledger-gh-')
        self.addCleanup(shutil.rmtree, d, True)
        with open(os.path.join(d, 'gh'), 'w') as f:
            f.write(GH.replace('{}', str(rc)) % stdout.replace('\n', '\\n'))
        os.chmod(os.path.join(d, 'gh'), 0o755)
        with mock.patch.dict(os.environ, {'PATH': d + os.pathsep + os.environ['PATH']}):
            return L.others_events(7)

    def test_a_failed_read_is_unknown(self):
        self.assertIsNone(self.count('', rc=1))

    def test_a_read_that_printed_no_count_is_unknown_not_zero(self):
        self.assertIsNone(self.count(''))

    def test_a_read_that_printed_something_else_is_unknown(self):
        self.assertIsNone(self.count('null\n'))

    def test_every_page_is_counted(self):
        self.assertEqual(self.count('0\n2\n'), 2)

    def test_control_zero_and_a_count(self):
        self.assertEqual(self.count('0\n'), 0)
        self.assertEqual(self.count('3\n'), 3)


if __name__ == '__main__':
    unittest.main()
