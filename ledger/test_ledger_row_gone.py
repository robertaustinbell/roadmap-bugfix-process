"""ledger.py report says what changed in the open H3/H2 set since the last report (docstring, `report`): a listed
row that is closed gets a "closed" line, one lowered below H2 gets a "lowered ... so it leaves this list" line and is
said "raised", not "new", if it comes back (self-run R20261204-3 D-25). These rows hold the third way a listed row
leaves the set: its row is no longer in PROBLEMS.jsonl at all (refresh rebuilds the ledger from what GitHub returns).
It gets one "no longer in the ledger" line, stays remembered, and is said "back", not "new", if it returns; refresh
logs a "gone" outcome event for it (self-run R20261205-4 D-14).
Run: python3 -m unittest test_ledger_row_gone -v   (from this folder)"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # callers may run python3 -I
import ledger as L  # noqa: E402
from test_ledger import row  # noqa: E402


class RowGone(unittest.TestCase):
    def listed_both(self):
        lines, seen = L.report_lines([row(1, 'H3', age=3), row(2, 'H3', age=3)], {})
        self.assertEqual(len(lines), 2, lines)
        return seen

    def test_a_listed_row_gone_from_the_ledger_gets_a_line(self):
        lines, _ = L.report_lines([row(2, 'H3', age=3)], self.listed_both())
        self.assertEqual(len([l for l in lines if '#1' in l]), 1, lines)

    def test_a_listed_row_that_comes_back_is_not_said_new(self):
        _, seen = L.report_lines([row(2, 'H3', age=3)], self.listed_both())
        lines, _ = L.report_lines([row(1, 'H3', age=3), row(2, 'H3', age=3)], seen)
        self.assertEqual([l for l in lines if l.startswith('- new:')], [], lines)

    def test_the_line_names_the_class_the_row_was_listed_at(self):
        lines, _ = L.report_lines([row(2, 'H3', age=3)], self.listed_both())
        self.assertEqual(lines, ['- no longer in the ledger (the last refresh did not return it): H3 #1'])

    def test_a_row_still_gone_a_week_later_is_not_said_again_and_stays_remembered(self):
        _, seen = L.report_lines([row(2, 'H3', age=3)], self.listed_both())
        lines, seen = L.report_lines([row(2, 'H3', age=3)], seen)
        self.assertEqual(lines, [])
        self.assertIn('1', seen)

    def test_a_listed_row_that_comes_back_is_said_back(self):
        _, seen = L.report_lines([row(2, 'H3', age=3)], self.listed_both())
        lines, seen = L.report_lines([row(1, 'H3', age=3), row(2, 'H3', age=3)], seen)
        self.assertEqual(lines, ['- back in the ledger: H3 #1 (issue, 3 d): t1'])
        lines, _ = L.report_lines([row(1, 'H3', age=3), row(2, 'H3', age=3)], seen)
        self.assertEqual(lines, [])

    def test_an_entry_from_before_the_class_was_kept_gets_a_line(self):
        lines, _ = L.report_lines([], {'1': {'stale': False, 'unknown': False}})
        self.assertEqual(lines, ['- no longer in the ledger (the last refresh did not return it): H3 or H2 #1'])

    def test_a_row_lowered_off_the_list_that_then_goes_gets_no_line_and_stays_remembered(self):
        _, seen = L.report_lines([row(1, 'H1', age=3), row(2, 'H3', age=3)], self.listed_both())
        lines, seen = L.report_lines([row(2, 'H3', age=3)], seen)
        self.assertEqual(lines, [])
        lines, _ = L.report_lines([row(1, 'H2', age=3), row(2, 'H3', age=3)], seen)
        self.assertNotIn('- new: H2 #1 (issue, 3 d): t1', lines)

    def test_a_row_that_leaves_the_ledger_is_an_outcome_event(self):
        events = L.outcome_events([row(1, 'H3'), row(2, 'H1', state='closed')], [row(2, 'H1', state='closed')])
        self.assertEqual([(e['id'], e['event'], e['harm']) for e in events], [(1, 'gone', 'H3')])

    def test_control_a_listed_row_that_closes_gets_the_closed_line(self):
        lines, _ = L.report_lines([row(1, 'H3', state='closed', age=3), row(2, 'H3', age=3)], self.listed_both())
        self.assertEqual(lines, ['- closed: H3 #1: t1'])


if __name__ == '__main__':
    unittest.main()
