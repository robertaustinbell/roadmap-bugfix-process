"""A weekly report that cannot run is said, not sent as silence (self-run R20261205-4 D-20).
weekly_report.py: empty stdout sends nothing, so a report that ends with a non-zero status gets one line that says it
failed, every week it fails. ledger.py report: a reported.json that does not parse, or is not an object of entries,
stops the report with a line naming the file, and is left as it was. ledger.py writes each of its state files
whole through a temporary file and a rename, so a write that stops part way leaves the file as it was.
No network and no model. Run: python3 -m unittest test_ledger_report_failure -v   (from this folder)"""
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
ROW = {'id': 1, 'kind': 'issue', 'title': 't1', 'state': 'open', 'harm': 'H3', 'split': False, 'axis': 'clinical',
       'reach': 'unusual', 'age_days': 2, 'events_by_others': 0, 'merged': None, 'closed': None}


class Weekly(unittest.TestCase):
    def setUp(self):
        self.state = tempfile.mkdtemp(prefix='weekly-state-')
        self.addCleanup(shutil.rmtree, self.state, True)
        spec = importlib.util.spec_from_file_location('weekly_report_failure_under_test',
                                                      os.path.join(HERE, 'weekly_report.py'))
        self.W = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.W)
        self.W.STATE = self.state
        with open(os.path.join(self.state, 'status.json'), 'w') as f:
            json.dump({'ended': dt.datetime.now(dt.timezone.utc).isoformat()}, f)

    def main(self, refresh_rc, report):
        answers = {'refresh': subprocess.CompletedProcess([], refresh_rc, 'synthetic refresh', ''), 'report': report}
        self.W.run = lambda command, timeout: answers[command]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.W.main()
        return buf.getvalue()

    def test_a_report_that_fails_with_no_output_is_said(self):
        out = self.main(0, subprocess.CompletedProcess([], 1, '', 'Traceback ...\nValueError: synthetic\n'))
        self.assertIn('the weekly report failed (exit 1)', out)
        self.assertIn('ValueError: synthetic', out)

    def test_a_report_that_fails_after_a_recent_failed_refresh_is_said(self):
        out = self.main(1, subprocess.CompletedProcess([], 1, '', 'ledger: synthetic\n'))
        self.assertIn('the weekly report failed (exit 1): ledger: synthetic', out)

    def test_a_report_that_printed_lines_and_then_failed_sends_both(self):
        out = self.main(0, subprocess.CompletedProcess([], 2, '- new: H3 #1\n', ''))
        self.assertEqual(out.splitlines()[0], '- new: H3 #1')
        self.assertIn('the weekly report failed (exit 2)', out)

    def test_the_failure_line_holds_at_most_300_characters_of_the_error(self):
        out = self.main(0, subprocess.CompletedProcess([], 1, '', 'x' * 1000 + '\n'))
        self.assertIn('x' * 300, out)
        self.assertNotIn('x' * 301, out)

    def test_a_cut_short_reported_json_is_said_by_the_weekly_job(self):
        """End to end: the real ledger.py report on a reported.json cut short; refresh is a stand-in that succeeds."""
        with open(os.path.join(self.state, 'PROBLEMS.jsonl'), 'w') as f:
            f.write(json.dumps(ROW) + '\n')
        with open(os.path.join(self.state, 'reported.json'), 'w') as f:
            f.write('{"1": {"stale": fal')
        real_run = self.W.run
        self.W.ENV = dict(self.W.ENV, LEDGER_STATE=self.state, LOOP_CONFIG=os.devnull)
        self.W.TOOL = os.path.join(HERE, 'ledger.py')
        self.W.run = lambda command, timeout: (subprocess.CompletedProcess([], 0, 'synthetic refresh', '')
                                               if command == 'refresh' else real_run(command, timeout))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.W.main()
        self.assertIn('the weekly report failed (exit 1): ledger: ', buf.getvalue())
        self.assertIn('reported.json cannot be read as JSON', buf.getvalue())

    def test_control_a_report_with_nothing_to_say_sends_nothing(self):
        self.assertEqual(self.main(0, subprocess.CompletedProcess([], 0, '', '')), '')


class Report(unittest.TestCase):
    def setUp(self):
        self.state = tempfile.mkdtemp(prefix='ledger-state-')
        self.addCleanup(shutil.rmtree, self.state, True)
        p = mock.patch.object(L, 'STATE', self.state)
        p.start()
        self.addCleanup(p.stop)
        self.put('PROBLEMS.jsonl', json.dumps(ROW) + '\n')

    def put(self, name, text):
        with open(os.path.join(self.state, name), 'w') as f:
            f.write(text)

    def get(self, name):
        with open(os.path.join(self.state, name)) as f:
            return f.read()

    def report(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            L.report()
        return buf.getvalue()

    def test_a_reported_json_that_does_not_parse_stops_the_report_and_is_kept(self):
        for text in ('{"1": {"stale": fal', '', '[]', '{"1": 5}', '"text"'):
            with self.subTest(text=text):
                self.put('reported.json', text)
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf), self.assertRaises(SystemExit) as stop:
                    L.report()
                self.assertIn('reported.json', str(stop.exception.code))
                self.assertEqual(buf.getvalue(), '')
                self.assertEqual(self.get('reported.json'), text)

    def test_a_reported_json_write_that_stops_part_way_leaves_the_file_as_it_was(self):
        before = json.dumps({'1': {'stale': False, 'unknown': False, 'harm': 'H2'}})
        self.put('reported.json', before)
        with mock.patch.object(L.os, 'replace', side_effect=OSError('synthetic stop')), \
                self.assertRaises(OSError), contextlib.redirect_stdout(io.StringIO()):
            L.report()
        self.assertEqual(self.get('reported.json'), before)

    def test_each_state_file_is_written_whole_or_not_at_all(self):
        """write_jsonl (PROBLEMS.jsonl, the ratings cache), status.json, OPEN-ANOMALIES.md, HELD.md and TREND.md go
        through write_text; a write that stops before the rename leaves the old file."""
        self.put('status.json', 'old')
        with mock.patch.object(L.os, 'replace', side_effect=OSError('synthetic stop')):
            with self.assertRaises(OSError):
                L.write_jsonl(os.path.join(self.state, 'PROBLEMS.jsonl'), [])
            with self.assertRaises(OSError):
                L.write_text(os.path.join(self.state, 'status.json'), 'new')
        self.assertEqual((self.get('PROBLEMS.jsonl'), self.get('status.json')), (json.dumps(ROW) + '\n', 'old'))
        with open(L.__file__) as f:
            src = f.read()
        self.assertEqual([ln.strip() for ln in src.splitlines() if 'open(' in ln and '"w"' in ln],
                         ['with open(tmp, "w") as f:'])

    def test_control_a_good_reported_json_is_read_and_rewritten(self):
        self.put('reported.json', json.dumps({'1': {'stale': False, 'unknown': False, 'harm': 'H2'}}))
        self.assertIn('raised from H2 to H3', self.report())
        self.assertEqual(json.loads(self.get('reported.json'))['1']['harm'], 'H3')
        self.assertFalse(os.path.exists(os.path.join(self.state, 'reported.json.tmp')))


if __name__ == '__main__':
    unittest.main()
