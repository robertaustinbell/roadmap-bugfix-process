"""Tests for the pure parts of ledger.py. No network, no model calls.
Run: python3 -m unittest test_ledger -v   (from this folder)"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # callers may run python3 -I
import ledger as L  # noqa: E402


def rating(cls, why="w"):
    return {"class": cls, "axis": "clinical", "reach": "unusual", "why": why}


def row(number, harm, state="open", kind="issue", age=20, others=0, merged=None):
    return {"id": number, "kind": kind, "title": f"t{number}", "state": state, "harm": harm, "split": False,
            "age_days": age, "events_by_others": others, "merged": merged, "closed": None}


class Combine(unittest.TestCase):
    def test_agreement_is_not_a_split(self):
        out = L.combine(rating("H2"), rating("H2"))
        self.assertEqual((out["harm"], out["split"]), ("H2", False))

    def test_split_takes_the_higher_class_whichever_rater_gave_it(self):
        self.assertEqual(L.combine(rating("H1"), rating("H3", "b"))["harm"], "H3")
        self.assertEqual(L.combine(rating("H3", "a"), rating("H1"))["harm"], "H3")
        self.assertEqual(L.combine(rating("H1"), rating("H3", "b"))["why"], "b")
        self.assertTrue(L.combine(rating("H1"), rating("H3"))["split"])

    def test_undetermined_never_outranks_a_class(self):
        self.assertEqual(L.combine(rating("U"), rating("H0"))["harm"], "H0")


class Outcomes(unittest.TestCase):
    def test_merge_close_and_reopen_are_logged_and_no_change_is_not(self):
        old = [row(1, "H3", kind="pr"), row(2, "H1"), row(3, "H2", state="closed"), row(4, "H0")]
        new = [row(1, "H3", state="closed", kind="pr", merged="2026-12-02"), row(2, "H1", state="closed"),
               row(3, "H2"), row(4, "H0"), row(5, "H3")]
        events = {e["id"]: e["event"] for e in L.outcome_events(old, new)}
        self.assertEqual(events, {1: "merged", 2: "closed", 3: "reopened"})


class Report(unittest.TestCase):
    def test_new_high_rows_are_reported_and_low_rows_are_not(self):
        lines, seen = L.report_lines([row(1, "H3", age=2), row(2, "H1"), row(3, "H0")], {})
        self.assertEqual(len(lines), 1)
        self.assertIn("new: H3 #1", lines[0])
        self.assertEqual(list(seen), ["1"])

    def test_a_row_is_reported_once_when_it_turns_stale(self):
        rows = [row(1, "H2", age=L.STALE_DAYS)]
        lines, seen = L.report_lines(rows, {"1": {"stale": False}})
        self.assertIn("no visible response", lines[0])
        again, _ = L.report_lines(rows, seen)
        self.assertEqual(again, [])

    def test_a_row_with_a_response_or_under_the_limit_is_not_stale(self):
        answered = [row(1, "H3", age=40, others=2)]
        young = [row(2, "H3", age=L.STALE_DAYS - 1)]
        self.assertEqual(L.report_lines(answered, {"1": {"stale": False}})[0], [])
        self.assertEqual(L.report_lines(young, {"2": {"stale": False}})[0], [])

    def test_a_closed_high_row_is_reported_once(self):
        rows = [row(1, "H3", state="closed", kind="pr", merged="2026-12-02")]
        lines, seen = L.report_lines(rows, {"1": {"stale": False}})
        self.assertIn("merged: H3 #1", lines[0])
        self.assertEqual(L.report_lines(rows, seen)[0], [])

    def test_nothing_changed_gives_no_lines(self):
        rows = [row(1, "H3", age=3)]
        _, seen = L.report_lines(rows, {})
        self.assertEqual(L.report_lines(rows, seen)[0], [])


class Header(unittest.TestCase):
    def test_header_names_class_raters_axis_and_reach(self):
        text = L.harm_header(L.combine(rating("H2"), rating("H3", "could hide a follow-up")))
        self.assertTrue(text.startswith("Harm: H3 split (raters H2/H3) | axis clinical | reach unusual\n"))
        self.assertIn("Why: could hide a follow-up", text)


class Escape(unittest.TestCase):
    NOTES = ("# Notes\n\n## Broken rule\nx\n\n## Escape\n- Born: abc123, wrong from its first commit\n"
             "- Missed by: no test\n- Class: Units and number parsing\n\n## Other\ny\n")

    def test_the_three_lines_are_read(self):
        got = L.parse_escape(self.NOTES)
        self.assertEqual(got["class"], "Units and number parsing")
        self.assertEqual(got["missed_by"], "no test")
        self.assertTrue(got["born"].startswith("abc123"))

    def test_notes_without_the_section_give_none(self):
        self.assertIsNone(L.parse_escape("# Notes\n\n## Broken rule\nClass: not this one\n"))

    def test_component_skips_tests_and_docs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "STATE.json")
            with open(path, "w") as f:
                json.dump({"changed_files": ["docs/user-stories.md", "packages/health-core/src/a.test.ts",
                                             "packages/health-core/src/a.ts"]}, f)
            self.assertEqual(L.component_of(path), "packages/health-core")
            self.assertEqual(L.component_of(os.path.join(tmp, "missing.json")), "unknown")


class SafeFolder(unittest.TestCase):
    def test_a_folder_inside_the_root_is_returned_and_one_outside_is_refused(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as other:
            inside = os.path.join(root, "fixes", "slug")
            os.makedirs(inside)
            self.assertEqual(L.safe_folder(inside, (root,)), os.path.realpath(inside))
            self.assertEqual(L.safe_folder(root, (root,)), os.path.realpath(root))
            with self.assertRaises(SystemExit):
                L.safe_folder(other, (root,))
            with self.assertRaises(SystemExit):
                L.safe_folder(os.path.join(inside, "..", "..", "..", os.path.basename(other)), (root,))
            with self.assertRaises(SystemExit):
                L.safe_folder(root + "-sibling", (root,))


class Scope(unittest.TestCase):
    def test_old_closed_prs_stay_out_unless_already_known(self):
        old_pr = {"id": 9, "kind": "pr", "state": "closed", "created": "2026-01-01T00:00:00Z"}
        self.assertFalse(L.in_scope(old_pr, set()))
        self.assertTrue(L.in_scope(old_pr, {9}))
        self.assertTrue(L.in_scope({"id": 8, "kind": "issue", "state": "closed", "created": "2026-01-01T00:00:00Z"}, set()))


class Settings(unittest.TestCase):
    """ledger.py and weekly_report.py find one state folder from the same variables; the fork owner is a setting."""
    HERE = os.path.dirname(os.path.abspath(__file__))
    NAMES = ("LEDGER_STATE", "ROADMAP_CONTRIB", "ROOT", "LEDGER_AUTHOR", "GH_FORK_OWNER")

    def values(self, **env):
        base = {k: v for k, v in os.environ.items() if k not in self.NAMES}
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import ledger, weekly_report; "
                "print(ledger.STATE); print(weekly_report.STATE); print(ledger.AUTHOR)")
        out = subprocess.run([sys.executable, "-I", "-c", code, self.HERE], capture_output=True, text=True,
                             env=dict(base, **env), check=True).stdout.split("\n")
        return out[0], out[1], out[2]

    def test_unset_keeps_the_old_default_folder_and_author_for_both(self):
        old = os.path.join(os.path.expanduser("~/Projects/roadmap-contributions"), "local-audits", "problem-ledger")
        self.assertEqual(self.values(), (old, old, "robert" + "austinbell"))

    def test_ledger_state_is_read_by_both(self):
        led, weekly, _ = self.values(LEDGER_STATE="/s/ledger", ROOT="/r", ROADMAP_CONTRIB="/c")
        self.assertEqual((led, weekly), ("/s/ledger", "/s/ledger"))

    def test_root_alone_still_places_the_weekly_report_and_now_the_ledger_too(self):
        want = os.path.join("/r", "local-audits", "problem-ledger")
        self.assertEqual(self.values(ROOT="/r")[:2], (want, want))

    def test_roadmap_contrib_wins_over_root_for_both(self):
        want = os.path.join("/c", "local-audits", "problem-ledger")
        self.assertEqual(self.values(ROOT="/r", ROADMAP_CONTRIB="/c")[:2], (want, want))

    def test_author_is_ledger_author_then_the_fork_owner_setting(self):
        self.assertEqual(self.values(GH_FORK_OWNER="fork-owner-x")[2], "fork-owner-x")
        self.assertEqual(self.values(GH_FORK_OWNER="fork-owner-x", LEDGER_AUTHOR="other-login")[2], "other-login")


if __name__ == "__main__":
    unittest.main()
