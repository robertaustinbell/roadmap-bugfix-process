"""Tests for the pure parts of ledger.py. No network, no model calls.
Run: python3 -m unittest test_ledger -v   (from this folder)"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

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


def week(rows, seen):
    """One report, with `seen` passed through JSON as reported.json carries it from one week to the next."""
    lines, seen = L.report_lines(rows, seen)
    return lines, json.loads(json.dumps(seen))


class ClassChanges(unittest.TestCase):
    """An open listed row whose class changes gets one line saying from what to what. One lowered below H2 leaves
    the list with that line and is not reported as new when it comes back (self-run R20261204-3 D-25)."""

    def test_an_open_row_lowered_below_h2_gets_one_line_then_none(self):
        for old, new in (("H2", "H1"), ("H3", "H0"), ("H2", "U")):
            with self.subTest(old=old, new=new):
                _, seen = week([row(1, old, age=3)], {})
                lines, seen = week([row(1, new, age=3)], seen)
                self.assertEqual(lines, [f"- lowered from {old} to {new}, so it leaves this list: #1 (issue, 3 d): t1"])
                self.assertEqual(seen["1"], {"listed": False, "harm": new})
                self.assertEqual(week([row(1, new, age=3)], seen)[0], [])
                self.assertEqual(week([row(1, "H0", age=3)], seen)[0], [], "a change below H2 is not this list's")

    def test_a_lowered_row_raised_again_is_said_raised_not_new(self):
        _, seen = week([row(1, "H3", age=3)], {})
        _, seen = week([row(1, "H1", age=3)], seen)
        for back in ("H2", "H3"):
            with self.subTest(back=back):
                lines, after = week([row(1, back, age=3)], seen)
                self.assertEqual(lines, [f"- raised from H1 to {back}: {back} #1 (issue, 3 d): t1"])
                self.assertEqual(week([row(1, back, age=3)], after)[0], [])

    def test_a_class_change_inside_the_list_is_said_once(self):
        _, seen = week([row(1, "H3", age=3)], {})
        lines, seen = week([row(1, "H2", age=3)], seen)
        self.assertEqual(lines, ["- lowered from H3 to H2: H2 #1 (issue, 3 d): t1"])
        lines, seen = week([row(1, "H3", age=3)], seen)
        self.assertEqual(lines, ["- raised from H2 to H3: H3 #1 (issue, 3 d): t1"])
        self.assertEqual(week([row(1, "H3", age=3)], seen)[0], [])

    def test_a_class_change_and_turning_stale_are_both_said(self):
        _, seen = week([row(1, "H3", age=3)], {})
        lines, _ = week([row(1, "H2", age=L.STALE_DAYS)], seen)
        self.assertEqual(lines, [f"- lowered from H3 to H2: H2 #1 (issue, {L.STALE_DAYS} d): t1",
                                 f"- {L.STALE_DAYS} days with no visible response: H2 #1 (issue, {L.STALE_DAYS} d): t1"])

    def test_an_entry_from_before_the_class_was_kept(self):
        old_seen = {"1": {"stale": False, "unknown": False}, "2": {"stale": False}}
        lines, seen = week([row(1, "H1", age=3), row(2, "H2", age=3)], old_seen)
        self.assertEqual(lines, ["- lowered from H3 or H2 to H1, so it leaves this list: #1 (issue, 3 d): t1"])
        self.assertEqual(seen["2"]["harm"], "H2")

    def test_a_lowered_row_that_closes_gets_the_closed_line_and_leaves_seen(self):
        _, seen = week([row(1, "H2", age=3)], {})
        _, seen = week([row(1, "H1", age=3)], seen)
        lines, seen = week([row(1, "H1", state="closed")], seen)
        self.assertEqual((lines, seen), (["- closed: H1 #1: t1"], {}))

    def test_control_a_row_that_was_never_listed_is_new_when_it_reaches_h2(self):
        _, seen = week([row(1, "H1", age=3)], {})
        self.assertEqual(seen, {})
        self.assertEqual(week([row(1, "H2", age=3)], seen)[0], ["- new: H2 #1 (issue, 3 d): t1"])

    def test_report_writes_the_lowered_row_to_reported_json(self):
        with tempfile.TemporaryDirectory() as d:
            old = L.STATE
            L.STATE = d
            self.addCleanup(setattr, L, "STATE", old)

            def run(harm):
                with open(os.path.join(d, "PROBLEMS.jsonl"), "w") as f:
                    f.write(json.dumps(row(1, harm, age=3)) + "\n")
                with unittest.mock.patch("sys.stdout", new_callable=__import__("io").StringIO) as out:
                    L.report()
                return out.getvalue()
            self.assertIn("- new: H2 #1", run("H2"))
            self.assertIn("- lowered from H2 to H1, so it leaves this list: #1", run("H1"))
            with open(os.path.join(d, "reported.json")) as f:
                self.assertEqual(json.load(f), {"1": {"listed": False, "harm": "H1"}})
            self.assertIn("- raised from H1 to H2: H2 #1", run("H2"))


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


class RateSource(unittest.TestCase):
    """rate-source with the raters replaced: what they are given, and where the two lines go."""
    DETAIL = "PRIVATE-DETAIL: the guard can be passed by a synthetic request"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = os.path.join(self.tmp.name, "items", "P-1")
        os.makedirs(self.folder)
        self.given = []
        self.old = (L.run_rater, L.CONTRIB)
        self.addCleanup(lambda: (setattr(L, "run_rater", self.old[0]), setattr(L, "CONTRIB", self.old[1])))
        L.CONTRIB = self.tmp.name

        def fake(model, items):
            self.given.append(items[0])
            cls = "U" if "PRIVATE-DETAIL" not in items[0]["body"] and "wrong dose" not in items[0]["body"] else "H2"
            return {1: {"class": cls, "axis": "security", "reach": "unusual", "why": "WHY " + items[0]["body"][:40]}}
        L.run_rater = fake

    def put(self, name, text, mode=None):
        path = os.path.join(self.folder, name)
        with open(path, "w") as f:
            f.write(text)
        if mode:
            os.chmod(path, mode)
        return path

    def rate(self):
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            L.rate_source(self.folder)
        return out.getvalue()

    def read(self, name):
        with open(os.path.join(self.folder, name)) as f:
            return f.read()

    def test_a_public_item_is_rated_from_source_md_and_gets_the_lines_there(self):
        self.put("SOURCE.md", "# Finding\nA person is shown the wrong dose.\n")
        out = self.rate()
        self.assertTrue(self.read("SOURCE.md").startswith("Harm: H2 (raters H2/H2) | axis security | reach unusual\nWhy: WHY"))
        self.assertTrue(self.read("SOURCE.md").endswith("\n\n# Finding\nA person is shown the wrong dose.\n"))
        self.assertIn("Harm: H2", out)
        with self.assertRaises(SystemExit):
            L.rate_source(self.folder)                      # a second run is refused

    def test_a_private_item_is_rated_from_the_private_file_and_nothing_of_it_leaves_that_file(self):
        source = "# private item\nSee SECURITY-ROUTE.md in this folder.\n"
        self.put("SOURCE.md", source)
        route = self.put("SECURITY-ROUTE.md", self.DETAIL + "\n", 0o600)
        out = self.rate()
        self.assertEqual(len(self.given), 2)
        for item in self.given:
            self.assertIn(self.DETAIL, item["body"], "the raters read the private text")
            self.assertEqual(item["title"], "P-1")
        self.assertEqual(self.read("SOURCE.md"), source, "SOURCE.md is not touched")
        got = self.read("SECURITY-ROUTE.md")
        self.assertTrue(got.startswith("Harm: H2 (raters H2/H2) | axis security | reach unusual\nWhy: WHY PRIVATE-DETAIL"))
        self.assertTrue(got.endswith("\n\n" + self.DETAIL + "\n"))
        self.assertEqual(os.stat(route).st_mode & 0o777, 0o600, "the private file keeps its mode")
        self.assertEqual(out.strip(), L.PRIVATE_DONE)
        for word in ("H2", "PRIVATE-DETAIL", "WHY", "security"):
            self.assertNotIn(word, out.replace("SECURITY-ROUTE.md", ""), "neither the class nor the reason is printed")
        self.assertEqual(sorted(os.listdir(self.folder)), ["SECURITY-ROUTE.md", "SOURCE.md"])
        with self.assertRaises(SystemExit):
            L.rate_source(self.folder)                      # the private file now has its Harm line

    def test_an_item_rated_before_it_turned_private_is_not_rated_twice(self):
        self.put("SOURCE.md", "Harm: H1 (raters H1/H1) | axis none | reach common\nWhy: w\n\n# Finding\n")
        self.put("SECURITY-ROUTE.md", "review.md finding R3\n")
        with self.assertRaises(SystemExit) as stop:
            L.rate_source(self.folder)
        self.assertIn("already has a Harm line", str(stop.exception))
        self.assertEqual(self.given, [])

    def test_the_raters_text_is_capped_and_the_private_file_comes_first(self):
        text = L.rater_text("S" * 9000, "P" * 9000)
        self.assertEqual((len(text), text[:5000], text[-10:]), (6000, "P" * 5000, "S" * 10))
        self.assertEqual(L.rater_text("S" * 9000, None), "S" * 6000)
        self.assertEqual(L.rater_text("src", "priv"), "priv\n\nsrc")


class RateSourceReadsLoopEnv(unittest.TestCase):
    """The bare command of the Coordinator's step 7: no setting exported, loop.env holds ROOT."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.realpath(self.tmp.name)
        self.folder = os.path.join(self.root, "state", "runs", "R1", "items", "D-R1-1")
        os.makedirs(self.folder)
        with open(os.path.join(self.folder, "SOURCE.md"), "w") as f:
            f.write("# A wrong dose is shown\n\nbody\n")
        self.conf = os.path.join(self.root, "loop.env")
        with open(self.conf, "w") as f:
            f.write(f"ROOT={self.root}\n")
        # a stand-in for the rater command line: it rates the one item in the folder it is started in
        self.bin = os.path.join(self.root, "bin")
        os.makedirs(self.bin)
        with open(os.path.join(self.bin, "claude"), "w") as f:
            f.write("#!/bin/sh\nprintf '%s\\n' '{\"id\": 1, \"class\": \"H2\", \"axis\": \"clinical\", "
                    "\"reach\": \"unusual\", \"why\": \"stand-in\"}' > ratings.jsonl\n")
        os.chmod(os.path.join(self.bin, "claude"), 0o755)
        names = ("ROOT", "ROADMAP_CONTRIB", "LEDGER_STATE", "UPSTREAM_REPO", "LEDGER_REPO", "LOOP_CONFIG", "RATER_MODELS")
        self.env = {k: v for k, v in os.environ.items() if k not in names}
        self.env["PATH"] = self.bin + os.pathsep + self.env["PATH"]

    def rate(self, **env):
        return subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ledger.py"),
                               "rate-source", self.folder], env=dict(self.env, **env), capture_output=True, text=True)

    def test_the_bare_command_takes_root_from_loop_env(self):
        r = self.rate(LOOP_CONFIG=self.conf)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(self.folder, "SOURCE.md")) as f:
            self.assertTrue(f.read().startswith("Harm: H2 (raters H2/H2)"))

    def models_started(self):
        with open(os.path.join(self.root, "models.txt")) as f:
            return f.read().split()

    def record_models(self):
        """The stand-in also writes down the name after --model, one per start."""
        with open(os.path.join(self.bin, "claude"), "a") as f:
            f.write('while [ $# -gt 0 ]; do if [ "$1" = "--model" ]; then echo "$2" >> "%s"; fi; shift; done\n'
                    % os.path.join(self.root, "models.txt"))

    def test_the_raters_start_on_the_default_pair_and_no_note_is_printed(self):
        self.record_models()
        r = self.rate(LOOP_CONFIG=self.conf)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.models_started(), ["opus", "sonnet"])
        self.assertNotIn("NOTE:", r.stdout)

    def test_the_pair_from_loop_env_reaches_the_rater_command_and_is_said_once(self):
        self.record_models()
        with open(self.conf, "a") as f:
            f.write("RATER_MODELS=fable,opus\n")
        r = self.rate(LOOP_CONFIG=self.conf)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.models_started(), ["fable", "opus"])
        self.assertEqual(r.stdout.count("NOTE: the raters are fable and opus (setting RATER_MODELS)"), 1)
        self.assertIn("not comparable", r.stdout)

    def test_a_private_item_rated_by_another_pair_prints_the_pair_and_still_no_class(self):
        with open(os.path.join(self.folder, "SECURITY-ROUTE.md"), "w") as f:
            f.write("the private text\n")
        r = self.rate(LOOP_CONFIG=self.conf, RATER_MODELS="fable,opus")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        lines = r.stdout.strip().splitlines()
        self.assertEqual(len(lines), 2, r.stdout)
        self.assertTrue(lines[1].startswith("NOTE: the raters are fable and opus"))
        for word in ("H2", "clinical", "stand-in"):
            self.assertNotIn(word, r.stdout, "neither the class nor the reason is printed")

    def test_a_bad_pair_is_refused_and_no_rater_starts(self):
        self.record_models()
        r = self.rate(LOOP_CONFIG=self.conf, RATER_MODELS="opus,opus")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("RATER_MODELS='opus,opus' is not two different plain model names", r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.root, "models.txt")))
        with open(os.path.join(self.folder, "SOURCE.md")) as f:
            self.assertTrue(f.read().startswith("# A wrong dose"))

    def test_without_the_file_the_folder_is_outside_the_default_root_and_nothing_is_written(self):
        r = self.rate(LOOP_CONFIG=os.devnull, HOME=self.root)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("is outside", r.stderr)
        with open(os.path.join(self.folder, "SOURCE.md")) as f:
            self.assertTrue(f.read().startswith("# A wrong dose"))

    def test_a_variable_in_the_environment_wins_over_the_file(self):
        other = os.path.join(self.root, "elsewhere")
        os.makedirs(other)
        r = self.rate(LOOP_CONFIG=self.conf, ROOT=other)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("is outside", r.stderr)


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


class Repo(unittest.TestCase):
    """The GitHub repository: UPSTREAM_REPO (the name every other script reads), then the older LEDGER_REPO."""
    HERE = os.path.dirname(os.path.abspath(__file__))
    DEFAULT = "DrBradStanfield/roadmap"

    def test_upstream_repo_is_read_first_and_the_old_name_still_works(self):
        self.assertEqual(L.repo_setting({}), (self.DEFAULT, None))
        self.assertEqual(L.repo_setting({"UPSTREAM_REPO": "up/repo"}), ("up/repo", None))
        self.assertEqual(L.repo_setting({"LEDGER_REPO": "old/name"}), ("old/name", None))
        self.assertEqual(L.repo_setting({"UPSTREAM_REPO": "up/repo", "LEDGER_REPO": "old/name"}), ("up/repo", None))
        # empty means unset, as in the gates: the next name is read
        self.assertEqual(L.repo_setting({"UPSTREAM_REPO": "", "LEDGER_REPO": "old/name"}), ("old/name", None))
        self.assertEqual(L.repo_setting({"UPSTREAM_REPO": "", "LEDGER_REPO": ""}), (self.DEFAULT, None))

    def test_a_value_that_is_not_owner_name_is_an_error_under_either_name(self):
        for name in ("UPSTREAM_REPO", "LEDGER_REPO"):
            for bad in ("--repo=x", "owner", "a/b/c", "../x/y", "a/..", "/abs/path", "a b/c", "a/b?per_page=1", "a/b\n"):
                with self.subTest(name=name, bad=bad):
                    repo, error = L.repo_setting({name: bad})
                    self.assertEqual(repo, self.DEFAULT)
                    self.assertIn(f"setting {name}={bad!r} is not a plain repository name (owner/name)", error)
        # a bad UPSTREAM_REPO is not papered over by a good LEDGER_REPO
        self.assertIsNotNone(L.repo_setting({"UPSTREAM_REPO": "--repo=x", "LEDGER_REPO": "old/name"})[1])

    def run_ledger(self, state, **env):
        base = {k: v for k, v in os.environ.items() if k not in ("UPSTREAM_REPO", "LEDGER_REPO")}
        return subprocess.run([sys.executable, "-I", os.path.join(self.HERE, "ledger.py"), "report"], capture_output=True,
                              text=True, env=dict(base, LEDGER_STATE=state, LOOP_CONFIG=os.devnull, **env))

    def test_the_command_line_reads_the_environment_and_refuses_a_bad_value_before_it_writes(self):
        code = "import sys; sys.path.insert(0, sys.argv[1]); import ledger; print(ledger.REPO)"
        base = {k: v for k, v in os.environ.items() if k not in ("UPSTREAM_REPO", "LEDGER_REPO")}
        for env, want in (({}, self.DEFAULT), ({"UPSTREAM_REPO": "up/repo", "LEDGER_REPO": "old/name"}, "up/repo"),
                          ({"LEDGER_REPO": "old/name"}, "old/name")):
            out = subprocess.run([sys.executable, "-I", "-c", code, self.HERE], capture_output=True, text=True,
                                 env=dict(base, **env), check=True).stdout.strip()
            self.assertEqual(out, want)
        with tempfile.TemporaryDirectory() as state:
            bad = self.run_ledger(state, UPSTREAM_REPO="--repo=x")
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("ledger: setting UPSTREAM_REPO='--repo=x' is not a plain repository name", bad.stderr)
            self.assertNotIn("Traceback", bad.stderr)
            self.assertEqual(os.listdir(state), [], "refused before reported.json was written")
            good = self.run_ledger(state, UPSTREAM_REPO="up/repo")       # quiet: a plain name runs the command
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertEqual(os.listdir(state), ["reported.json"])


class RaterModels(unittest.TestCase):
    """The raters' pair is the setting RATER_MODELS (2026-12-02). Unset keeps the pair the script always had."""
    HERE = os.path.dirname(os.path.abspath(__file__))
    DEFAULT = (("A", "opus"), ("B", "sonnet"))

    def test_unset_or_empty_is_the_pair_the_script_always_had(self):
        self.assertEqual(L.DEFAULT_RATER_MODELS, ("opus", "sonnet"))
        self.assertEqual(L.raters_setting({}), (self.DEFAULT, None))
        self.assertEqual(L.raters_setting({"RATER_MODELS": ""}), (self.DEFAULT, None))

    def test_two_plain_names_become_rater_a_and_rater_b_in_that_order(self):
        self.assertEqual(L.raters_setting({"RATER_MODELS": "fable,opus"}), ((("A", "fable"), ("B", "opus")), None))
        self.assertEqual(L.raters_setting({"RATER_MODELS": " model-x.1 , vendor:model_y "}),
                         ((("A", "model-x.1"), ("B", "vendor:model_y")), None))

    def test_anything_else_is_an_error_and_gives_the_default_pair(self):
        for bad in ("opus", "opus,opus", "opus,sonnet,fable", "opus,", ",sonnet", "--model=x,sonnet", "opus,-p",
                    "opus sonnet", "opus,son net", "opus;rm,sonnet", "../x,sonnet", "opus,$(id)", "a" * 101 + ",b"):
            with self.subTest(bad=bad):
                pair, error = L.raters_setting({"RATER_MODELS": bad})
                self.assertEqual(pair, self.DEFAULT)
                self.assertIn("is not two different plain model names", error)

    def test_the_pair_note_is_silent_for_the_default_and_names_another_pair(self):
        old = L.RATERS
        self.addCleanup(lambda: setattr(L, "RATERS", old))
        L.RATERS = self.DEFAULT
        self.assertEqual(L.pair_note(), "")
        L.RATERS = (("A", "fable"), ("B", "opus"))
        note = L.pair_note()
        self.assertTrue(note.startswith("NOTE: the raters are fable and opus (setting RATER_MODELS)"))
        self.assertIn("Log this pair with the run", note)
        self.assertIn("not comparable", note)
        L.RATERS = (("A", "sonnet"), ("B", "opus"))            # the default's two names the other way round is a change too
        self.assertNotEqual(L.pair_note(), "")

    def test_cached_ratings_by_another_model_are_counted(self):
        rows = [{"id": 1}, {"id": 2, "model": "opus"}, {"id": 3, "model": "fable"}]
        self.assertEqual(L.other_model_rows(rows, "A", "opus"), 1)       # no model: written by the seat's default
        self.assertEqual(L.other_model_rows(rows, "A", "fable"), 2)
        self.assertEqual(L.other_model_rows(rows, "B", "sonnet"), 2)
        self.assertEqual(L.other_model_rows([], "B", "sonnet"), 0)

    def test_a_new_rating_is_cached_with_its_model_and_an_old_pair_is_said(self):
        import contextlib
        import io
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        old = (L.RATERS, L.STATE, L.run_rater)
        self.addCleanup(lambda: (setattr(L, "RATERS", old[0]), setattr(L, "STATE", old[1]), setattr(L, "run_rater", old[2])))
        L.STATE = tmp.name
        started = []

        def fake(model, items):
            started.append(model)
            return {i["id"]: {"id": i["id"], "class": "H1"} for i in items}
        L.run_rater = fake
        item = {"id": 7, "kind": "issue", "title": "t", "body": "b"}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            L.rate_new([item])
        self.assertEqual(started, ["opus", "sonnet"])
        self.assertEqual(out.getvalue(), "")
        self.assertEqual([r["model"] for n in "AB" for r in L.read_jsonl(os.path.join(tmp.name, "ratings", n + ".jsonl"))],
                         ["opus", "sonnet"])
        L.RATERS = (("A", "opus"), ("B", "fable"))               # the owner changes rater B
        with contextlib.redirect_stdout(out):
            L.rate_new([item, dict(item, id=8)])
        self.assertEqual(started[2:], ["opus", "fable"])
        self.assertIn("NOTE: 1 cached rating(s) of rater B were made by another model than fable", out.getvalue())
        self.assertNotIn("rater A", out.getvalue())

    def run_ledger(self, state, **env):
        base = {k: v for k, v in os.environ.items() if k not in ("UPSTREAM_REPO", "LEDGER_REPO", "RATER_MODELS")}
        return subprocess.run([sys.executable, "-I", os.path.join(self.HERE, "ledger.py"), "report"], capture_output=True,
                              text=True, env=dict(base, LEDGER_STATE=state, LOOP_CONFIG=os.devnull, **env))

    def test_the_command_line_refuses_a_bad_pair_before_it_writes(self):
        with tempfile.TemporaryDirectory() as state:
            bad = self.run_ledger(state, RATER_MODELS="opus,--dangerously")
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("ledger: setting RATER_MODELS='opus,--dangerously' is not two different plain model names", bad.stderr)
            self.assertNotIn("Traceback", bad.stderr)
            self.assertEqual(os.listdir(state), [], "refused before reported.json was written")
            good = self.run_ledger(state, RATER_MODELS="fable,opus")
            self.assertEqual(good.returncode, 0, good.stderr)


if __name__ == "__main__":
    unittest.main()
