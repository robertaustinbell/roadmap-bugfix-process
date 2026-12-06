"""Clauses of ledger.py and weekly_report.py that no other test held (self-run R20261204-3 D-24). Each row passes on
the code as it is and fails when the clause it names is removed or changed; the docstring names the clause and, where
the self-run recorded one, its mutant. No network and no model: fetch, the raters, the timeline read, git, the GitHub
reads and the two commands weekly_report runs are stand-ins; the state folder is a temp folder; `now` is fixed.
Run: python3 -m unittest test_ledger_clauses -v   (from this folder)
"""
import contextlib
import datetime as dt
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # callers may run python3 -I
import ledger as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
NOW = L.when('2026-03-21T00:00:00Z')


def rating(cls):
    return {"class": cls, "axis": "clinical", "reach": "unusual", "why": "w"}


def item(number, kind='issue', state='open', created='2026-03-01T00:00:00Z', **more):
    return dict({'id': number, 'kind': kind, 'state': state, 'title': f't{number}', 'created': created}, **more)


def row(number, harm, state='open', kind='issue', age=20, others=0, split=False):
    return {'id': number, 'kind': kind, 'title': f't{number}', 'state': state, 'harm': harm, 'split': split,
            'axis': 'clinical', 'reach': 'unusual', 'age_days': age, 'events_by_others': others, 'merged': None,
            'closed': None}


def iso(days_ago):
    return (NOW - dt.timedelta(days=days_ago)).strftime('%Y-%m-%dT%H:%M:%SZ')


class StateFolder(unittest.TestCase):
    def setUp(self):
        self.state = tempfile.mkdtemp(prefix='ledger-state-')
        self.addCleanup(shutil.rmtree, self.state, True)
        for p in (mock.patch.object(L, 'STATE', self.state), mock.patch.object(L, 'now', lambda: NOW)):
            p.start()
            self.addCleanup(p.stop)

    def path(self, name):
        return os.path.join(self.state, name)

    def read(self, name):
        with open(self.path(name)) as f:
            return f.read()

    def write(self, name, text):
        os.makedirs(os.path.dirname(self.path(name)), exist_ok=True)
        with open(self.path(name), 'w') as f:
            f.write(text)


class BuildRows(StateFolder):
    """ledger.py report_lines: only a read count of 0 is "no visible response", a count that could not be read is
    unknown; responses are counted for issues only; the stale rule needs age_days; a closed row is reported as merged
    or closed from its dates."""
    def rows(self, counts=None):
        items = [item(1), item(2, kind='pr', state='closed', merged='2026-03-10T08:00:00Z', closed='2026-03-10T08:00:00Z'),
                 item(3, state='closed', closed='2026-03-12T09:00:00Z'), item(4, kind='pr', created='2026-02-01T12:00:00Z'),
                 item(5, kind='pr', state='closed', closed='2026-03-11T00:00:00Z', merged=None), item(6), item(7)]
        ratings = tuple({i: rating('H2') for i in range(1, 8)} for _ in range(2))
        counts = counts or {1: None, 6: 0, 7: 3}

        def others_events(number):
            if number not in counts:
                raise AssertionError(f'the timeline of #{number} was read; only open issues are')
            return counts[number]
        with mock.patch.object(L, 'others_events', others_events):
            return {r['id']: r for r in L.build_rows(items, ratings)}

    def test_an_unread_response_count_stays_unknown_in_the_row(self):
        """Mutant M11: the count written as 0."""
        self.assertIsNone(self.rows()[1]['events_by_others'])

    def test_a_read_count_is_kept_as_read(self):
        rows = self.rows()
        self.assertEqual((rows[6]['events_by_others'], rows[7]['events_by_others']), (0, 3))

    def test_an_open_pull_request_gets_no_response_count(self):
        """ledger.py build_rows counts responses for open issues only; the stand-in fails if a PR's timeline is read."""
        self.assertNotIn('events_by_others', self.rows()[4])

    def test_an_open_items_age_is_counted_from_its_creation(self):
        """Mutant M10: age_days written as 0. #4 is a PR created at noon, 47.5 days back: whole days, rounded down."""
        rows = self.rows()
        self.assertEqual((rows[1]['age_days'], rows[4]['age_days']), (20, 47))

    def test_a_closed_item_has_no_age(self):
        self.assertNotIn('age_days', self.rows()[3])

    def test_a_merged_pull_requests_row_holds_its_merge_date(self):
        """Mutant M9: merged written as None."""
        self.assertEqual(self.rows()[2]['merged'], '2026-03-10')

    def test_a_pull_request_closed_unmerged_or_open_has_no_merge_date(self):
        rows = self.rows()
        self.assertEqual((rows[5]['merged'], rows[4]['merged']), (None, None))

    def test_a_closed_items_row_holds_its_close_date(self):
        """Mutant M8: closed written as None."""
        rows = self.rows()
        self.assertEqual((rows[3]['closed'], rows[2]['closed'], rows[5]['closed']), ('2026-03-12', '2026-03-10', '2026-03-11'))

    def test_an_open_items_close_date_is_empty(self):
        self.assertIsNone(self.rows()[1]['closed'])


class Refresh(StateFolder):
    """docs/process.md: outcomes.jsonl holds the merged, closed and reopened events the refresh logged (a log);
    weekly_report.py reads status.json's ended time."""
    def refresh(self, state):
        patches = [mock.patch.object(L, 'fetch', lambda: [item(1, state=state)]),
                   mock.patch.object(L, 'rate_new', lambda items: ({1: rating('H2')}, {1: rating('H2')})),
                   mock.patch.object(L, 'others_events', lambda number: 0),
                   mock.patch.object(L, 'pair_note', lambda: '')]
        for p in patches:
            p.start()
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                L.refresh()
        finally:
            for p in patches:
                p.stop()

    def events(self):
        return [json.loads(ln)['event'] for ln in self.read('outcomes.jsonl').splitlines()]

    def test_each_refresh_adds_its_outcome_events_to_the_log(self):
        """Mutant M15: outcomes.jsonl opened "w", so each refresh drops the events before."""
        for state in ('open', 'closed', 'open'):
            self.refresh(state)
        self.assertEqual(self.events(), ['closed', 'reopened'])

    def test_a_refresh_with_no_event_keeps_the_events_before(self):
        """Mutant M15, a quiet week: a refresh that logs nothing must not empty the log."""
        for state in ('open', 'closed', 'closed'):
            self.refresh(state)
        self.assertEqual(self.events(), ['closed'])

    def test_status_holds_the_time_the_refresh_ended(self):
        """Mutant M16: a fixed old time written as ended."""
        self.refresh('open')
        self.assertEqual(json.loads(self.read('status.json'))['ended'], NOW.isoformat())


class Report(StateFolder):
    """ledger.py: report prints what changed in the open H3/H2 rows since the last report (prints nothing when nothing
    changed); weekly_report.py: empty stdout sends nothing."""
    def report(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            L.report()
        return buf.getvalue()

    def test_a_second_report_of_an_unchanged_list_prints_nothing(self):
        """Mutant M26: the header printed when no line changed; mutant M27: reported.json keeps the old `seen`."""
        self.write('PROBLEMS.jsonl', json.dumps(row(1, 'H3', age=2)) + '\n')
        self.assertIn('new: H3 #1', self.report())
        self.assertEqual(self.report(), '')

    def test_a_report_with_no_high_row_prints_nothing(self):
        """Mutant M26 on the first report: an empty ledger, and one holding only H1 rows, print no header."""
        self.write('PROBLEMS.jsonl', '')
        self.assertEqual(self.report(), '')
        self.write('PROBLEMS.jsonl', json.dumps(row(1, 'H1', age=2)) + '\n')
        self.assertEqual(self.report(), '')

    def test_the_report_remembers_the_set_it_reported(self):
        """Mutant M27: reported.json written from the old `seen` (empty here) and not the set just reported."""
        self.write('PROBLEMS.jsonl', json.dumps(row(1, 'H3', age=2)) + '\n' + json.dumps(row(2, 'H1')) + '\n')
        self.report()
        self.assertEqual(json.loads(self.read('reported.json')), {'1': {'stale': False, 'unknown': False, 'harm': 'H3'}})

    def test_a_pull_request_past_the_limit_with_no_count_gets_no_unknown_line(self):
        """Only issues get a response count. Mutant M19: the issue-only rule dropped."""
        self.assertEqual(L.report_lines([row(1, 'H3', kind='pr', age=30, others=None)], {'1': {'stale': False}})[0], [])

    def test_a_pull_request_past_the_limit_is_never_stale(self):
        """Mutant M19, the other arm: a PR row that holds a count of 0 is not "no visible response"."""
        lines, seen = L.report_lines([row(1, 'H3', kind='pr', age=30, others=0)], {'1': {'stale': False}})
        self.assertEqual((lines, seen['1']), ([], {'stale': False, 'unknown': False, 'harm': 'H3'}))

    def test_control_an_issue_past_the_limit_with_no_count_gets_the_unknown_line(self):
        lines, _ = L.report_lines([row(1, 'H3', age=30, others=None)], {'1': {'stale': False}})
        self.assertEqual(len(lines), 1)
        self.assertIn('response count unknown', lines[0])

    def test_h3_lines_come_before_h2_lines(self):
        """report_lines orders the open set by class, then age. Mutant M25: the class order reversed."""
        lines, _ = L.report_lines([row(1, 'H2', age=30), row(2, 'H3', age=2)], {})
        self.assertEqual([ln.split()[2] for ln in lines], ['H3', 'H2'])


class Scope(StateFolder):
    """ledger.py in_scope: "All issues; PRs that are open, recent, or already in the ledger"."""
    def test_an_open_pull_request_created_long_ago_is_in_scope(self):
        """Mutant M3b: the open clause dropped."""
        self.assertTrue(L.in_scope(item(9, kind='pr', created='2025-01-01T00:00:00Z'), set()))

    def test_control_a_closed_pull_request_created_long_ago_and_not_known_is_out(self):
        self.assertFalse(L.in_scope(item(9, kind='pr', state='closed', created='2025-01-01T00:00:00Z'), set()))

    def test_recent_is_45_days_or_fewer(self):
        """Mutant M4: `<= 45` read as `< 45`."""
        self.assertTrue(L.in_scope(item(9, kind='pr', state='closed', created=iso(45)), set()))
        self.assertFalse(L.in_scope(item(9, kind='pr', state='closed', created=iso(46)), set()))


class Digest(StateFolder):
    """ledger.py digest: open items "by harm class, then age"; `split` means the raters differed; others empty = the
    timeline could not be read, 0 = no visible response."""
    def table(self, rows=None):
        L.digest(rows or [row(1, 'H1', age=5), row(2, 'H3', age=2, others=None, split=True), row(3, 'H1', age=30)])
        return [ln for ln in self.read('OPEN-ANOMALIES.md').splitlines() if ln.startswith('| H')]

    def test_the_higher_class_comes_first(self):
        """Mutant M12: the class order reversed."""
        self.assertTrue(self.table()[0].startswith('| H3'), self.table())

    def test_inside_a_class_the_older_item_comes_first(self):
        self.assertEqual([ln.split('|')[2].strip() for ln in self.table()], ['2', '3', '1'])

    def test_a_closed_item_is_not_listed(self):
        self.assertEqual(self.table([row(1, 'H3', state='closed'), row(2, 'H1')])[0].split('|')[2].strip(), '2')

    def test_a_split_rating_is_marked(self):
        """Mutant M13: the split label dropped."""
        self.assertTrue(any(ln.startswith('| H3 split |') for ln in self.table()), self.table())

    def test_an_agreed_rating_is_not_marked(self):
        self.assertFalse(any('split' in ln for ln in self.table() if ln.startswith('| H1')), self.table())

    def test_an_unread_count_is_an_empty_cell_not_0(self):
        """Mutant M14: an unread count printed as 0."""
        h3 = [ln for ln in self.table() if ln.startswith('| H3')][0]
        self.assertEqual(h3.split('|')[7].strip(), '', h3)

    def test_control_a_read_count_of_0_is_printed_as_0(self):
        h1 = [ln for ln in self.table() if ln.startswith('| H1')][0]
        self.assertEqual(h1.split('|')[7].strip(), '0', h1)


class Rater(StateFolder):
    """ledger.py run_rater: a rater that left out or mis-classed ids stops with nothing written."""
    def ratings_file(self, *lines):
        def fake_run(argv, **kw):
            with open(os.path.join(kw['cwd'], 'ratings.jsonl'), 'w') as f:
                f.write(''.join(json.dumps(x) + '\n' for x in lines))
        return mock.patch.object(L.subprocess, 'run', fake_run)

    ITEM = [{'id': 1, 'kind': 'issue', 'title': 't', 'body': ''}]

    def test_a_rating_with_a_class_outside_the_rubric_stops_the_rater(self):
        """Mutant M42: only left-out ids are caught. Each form: a class not in the rubric, lower case, none, null."""
        for bad in ({'class': 'H9'}, {'class': 'h2'}, {'class': 'H2 '}, {}, {'class': None}):
            with self.subTest(bad=bad), self.ratings_file(dict({'id': 1, 'axis': 'x', 'reach': 'x', 'why': 'w'}, **bad)):
                with self.assertRaisesRegex(SystemExit, r'mis-classed ids \[1\]'):
                    L.run_rater('synthetic-model', self.ITEM)

    def test_a_left_out_id_stops_the_rater(self):
        with self.ratings_file({'id': 2, 'class': 'H2'}):
            with self.assertRaisesRegex(SystemExit, r'mis-classed ids \[1\]'):
                L.run_rater('synthetic-model', self.ITEM)

    def test_a_mis_classed_rating_writes_nothing_to_the_cache(self):
        """Mutant M42 through rate_new: the bad rating would be cached and never asked again."""
        with self.ratings_file({'id': 1, 'class': 'H9'}), mock.patch.object(L, 'RATERS', (('A', 'a'), ('B', 'b'))):
            with self.assertRaises(SystemExit):
                L.rate_new([dict(item(1), body='')])
        self.assertFalse(os.path.exists(self.path(os.path.join('ratings', 'A.jsonl'))))

    def test_control_a_rating_in_the_rubric_is_returned(self):
        for cls in L.RANK:
            with self.subTest(cls=cls), self.ratings_file({'id': 1, 'class': cls}):
                self.assertEqual(L.run_rater('synthetic-model', self.ITEM)[1]['class'], cls)


class Escape(unittest.TestCase):
    """ledger.py escape_lines: the lines under the `## Escape` heading, up to the next `## ` heading."""
    def test_a_heading_that_only_holds_the_word_escape_is_not_the_escape_section(self):
        """Mutant M32: any heading holding "Escape"."""
        for heading in ('## Escape notes', '## Escapes', '## No Escape', '## Escape: none', '## Pre-Escape'):
            with self.subTest(heading=heading):
                self.assertIsNone(L.parse_escape(f'{heading}\nClass: x\n'))

    def test_the_section_ends_at_the_next_heading(self):
        self.assertEqual(L.parse_escape('## Escape\nClass: x\n## Escape notes\nBorn: y\n'), {'class': 'x'})

    def test_control_the_escape_section_is_read(self):
        for heading in ('## Escape', '## Escape  '):
            with self.subTest(heading=heading):
                self.assertEqual(L.parse_escape(f'{heading}\nClass: x\n'), {'class': 'x'})


class Trend(StateFolder):
    """ledger.py trend: escape notes of the last `days` days, by component and class; three or more is a cluster."""
    def setUp(self):
        super().setUp()
        self.contrib = tempfile.mkdtemp(prefix='ledger-contrib-')
        self.addCleanup(shutil.rmtree, self.contrib, True)
        p = mock.patch.object(L, 'CONTRIB', self.contrib)
        p.start()
        self.addCleanup(p.stop)

    def note(self, slug, body, days_ago=1):
        folder = os.path.join(self.contrib, 'code-standard', 'fixes-x', slug)
        os.makedirs(folder)
        path = os.path.join(folder, 'NOTES.md')
        with open(path, 'w') as f:
            f.write(body)
        t = NOW.timestamp() - days_ago * 86400
        os.utime(path, (t, t))

    def trend(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            L.trend()
        return buf.getvalue(), [ln for ln in self.read('TREND.md').splitlines() if ln.startswith('| unknown')]

    def test_a_note_older_than_the_window_is_not_counted(self):
        """Mutant M35: the age filter dropped."""
        self.note('a', '## Escape\nClass: wrong-unit\n')
        self.note('b', '## Escape\nClass: wrong-unit\n', days_ago=31)
        self.assertEqual(self.trend()[1], ['| unknown | wrong-unit | 1: a |'])

    def test_a_section_without_a_class_line_is_not_counted(self):
        """Mutant M36: an Escape section with no Class line counted (and stopped on the missing key)."""
        self.note('a', '## Escape\nClass: wrong-unit\n')
        self.note('b', '## Escape\nBorn: x\nMissed by: y\n')
        self.assertEqual(self.trend()[1], ['| unknown | wrong-unit | 1: a |'])

    def test_three_notes_of_one_class_are_a_cluster_and_two_are_not(self):
        """Mutant M37: a cluster of 2."""
        self.note('a', '## Escape\nClass: wrong-unit\n')
        self.note('b', '## Escape\nClass: Wrong-Unit\n')
        self.assertEqual(self.trend()[0], '')
        self.note('c', '## Escape\nClass: wrong-unit\n', days_ago=29)
        out, _ = self.trend()
        self.assertIn('Cluster: 3 fixes in unknown of class "wrong-unit"', out)


class Held(StateFolder):
    """ledger.py held: "Test files added by PRs merged 30+ days ago that are not at `ref` under the same path";
    held-known.json holds the paths already explained."""
    def held(self, files, merged_days_ago=40, known=None, tree=('src/kept.test.ts',)):
        if known is not None:
            self.write('held-known.json', json.dumps(known))

        def gh_lines(path, jq):
            return [{'f': f, 'a': a} for f, a in files] if '/files' in path else [{'id': 12, 'merged': iso(merged_days_ago)}]

        def git(*args):
            return '\n'.join(tree) + '\n' if args[0] == 'ls-tree' else ''
        with mock.patch.object(L, 'gh_lines', gh_lines), mock.patch.object(L, 'git', git), \
                contextlib.redirect_stdout(io.StringIO()):
            L.held('main')
        return [ln for ln in self.read('HELD.md').splitlines() if ln.startswith('- #')]

    def test_control_a_gone_test_file_is_listed(self):
        self.assertEqual(self.held([('src/gone.test.ts', 3)]), ['- #12 `src/gone.test.ts`: no delete commit found'])

    def test_a_path_in_held_known_is_not_listed(self):
        """Mutant M44: the known list ignored."""
        self.assertEqual(self.held([('src/gone.test.ts', 3)], known={'src/gone.test.ts': 'moved'}), [])

    def test_a_test_file_the_pr_added_no_lines_to_is_not_listed(self):
        """Mutant M46: the additions filter dropped."""
        self.assertEqual(self.held([('src/gone.test.ts', 0)]), [])

    def test_a_file_still_at_ref_or_not_a_test_is_not_listed(self):
        self.assertEqual(self.held([('src/kept.test.ts', 3), ('src/gone.ts', 3)]), [])

    def test_a_pr_merged_30_days_ago_is_checked_and_29_is_not(self):
        """Mutant M45: `>= 30` read as `> 30`."""
        self.assertEqual(len(self.held([('src/gone.test.ts', 3)], merged_days_ago=30)), 1)
        self.assertEqual(self.held([('src/gone.test.ts', 3)], merged_days_ago=29), [])


class Weekly(unittest.TestCase):
    """weekly_report.py: prints only what report prints; empty stdout sends nothing; a refresh that fails is reported
    only once the ledger is more than 8 days old; a status that cannot be read, or that ends in the future, counts as
    old."""
    def setUp(self):
        self.state = tempfile.mkdtemp(prefix='weekly-state-')
        self.addCleanup(shutil.rmtree, self.state, True)
        spec = importlib.util.spec_from_file_location('weekly_report_under_test', os.path.join(HERE, 'weekly_report.py'))
        self.W = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.W)
        self.W.STATE = self.state
        self.ran = []

    def status(self, text):
        with open(os.path.join(self.state, 'status.json'), 'w') as f:
            f.write(text)

    def main(self, refresh_rc, report_out='', ended_days_ago=None):
        if ended_days_ago is not None:
            ended = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=ended_days_ago)
            self.status(json.dumps({'ended': ended.isoformat()}))
        answers = {'refresh': (refresh_rc, 'synthetic refresh'), 'report': (0, report_out)}

        def run(command, timeout):
            self.ran.append(command)
            return subprocess.CompletedProcess([], answers[command][0], answers[command][1], '')
        self.W.run = run
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.W.main()
        return buf.getvalue()

    def test_a_failed_refresh_of_a_recent_ledger_sends_nothing(self):
        """Mutants W1 (8 days read as 0) and W2b (any failed refresh reported); a refresh that ended a minute ago is
        not counted as one that ends in the future."""
        for days in (1 / 1440, 2, 7.9):
            with self.subTest(days=days):
                self.assertEqual(self.main(1, ended_days_ago=days), '')

    def test_a_failed_refresh_of_a_recent_ledger_still_sends_the_report(self):
        self.assertEqual(self.main(1, report_out='- new: H3 #1\n', ended_days_ago=2), '- new: H3 #1\n')

    def test_a_failed_refresh_with_no_status_is_reported(self):
        """An unreadable status counts as old. Mutant W3: it counts as fresh."""
        self.assertIn('has failed for more than 8 days', self.main(1))
        self.assertEqual(self.ran, ['refresh'])

    def test_a_failed_refresh_with_a_status_that_cannot_be_read_is_reported(self):
        """Every form of a status.json that does not hold a time with its zone counts as old: empty, not JSON, not an
        object, no `ended`, `ended` not text, not a time, or a time with no zone (it cannot be compared)."""
        recent = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1)).replace(tzinfo=None).isoformat()
        for text in ('', '{', '[]', '["ended"]', '{}', '{"ended": 5}', '{"ended": null}', '{"ended": "soon"}',
                     json.dumps({'ended': recent})):
            with self.subTest(status=text):
                self.status(text)
                self.assertIn('has failed for more than 8 days', self.main(1))

    def test_an_empty_report_sends_nothing(self):
        """Mutant W4: the report's output printed even when empty."""
        for out in ('', '\n', '  \n\n'):
            with self.subTest(out=out):
                self.assertEqual(self.main(0, report_out=out), '')

    def test_control_a_report_is_sent_as_report_printed_it(self):
        self.assertEqual(self.main(0, report_out='\nRoadmap high-harm list\n- new: H3 #1\n\n'),
                         'Roadmap high-harm list\n- new: H3 #1\n')

    def test_each_run_adds_a_line_to_the_refresh_log(self):
        """Mutant W6: refresh.log opened "w", so only the last run is kept."""
        self.main(0)
        self.main(1, ended_days_ago=1)
        with open(os.path.join(self.state, 'refresh.log')) as f:
            self.assertEqual([ln.split()[1] for ln in f.read().splitlines()], ['rc=0', 'rc=1'])

    def test_control_a_failed_refresh_of_a_ledger_9_days_old_is_reported(self):
        self.assertIn('has failed for more than 8 days', self.main(1, ended_days_ago=9))

    def test_a_failed_refresh_of_a_ledger_8_days_and_an_hour_old_is_reported(self):
        """The limit is 8 days, not more. Mutants: the limit read as 8.5 or 9 days."""
        self.assertIn('has failed for more than 8 days', self.main(1, ended_days_ago=8 + 1 / 24))
        self.assertEqual(self.ran, ['refresh'])

    def test_a_failed_refresh_with_an_end_time_in_the_future_is_reported(self):
        """A refresh cannot end after now; an `ended` time ahead of the clock does not say when it ended, so it counts
        as old. Each form: an hour, a day and a year ahead."""
        for days in (-1 / 24, -1, -365):
            with self.subTest(days_ago=days):
                self.assertIn('has failed for more than 8 days', self.main(1, ended_days_ago=days))


if __name__ == '__main__':
    unittest.main()
