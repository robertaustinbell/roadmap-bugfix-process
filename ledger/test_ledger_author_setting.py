"""ledger.py: whose issues and pull requests the ledger follows is a setting (LEDGER_AUTHOR, else GH_FORK_OWNER, else the
first install's login). The value goes into `gh api` paths and jq filters, so it must be a plain GitHub login, checked
as gates/gates.py checks GH_FORK_OWNER; the command line refuses to run while it is not one. GitHub compares logins
without letter case, and so do the ledger's filters (self-run R20261205-4 D-38). No network: the GitHub reads are
stand-ins; the jq rows run the filters with the local jq when there is one.
Run: python3 -m unittest test_ledger_author_setting -v   (from this folder)"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # callers may run python3 -I
import ledger as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT = 'robert' + 'austinbell'
BAD = ('synth"etic', 'synthetic&state=open', 'a/b', '-x', 'a b', 'x' * 40, 'a\n', 'ownér', 'a.b', '..')


class AuthorSetting(unittest.TestCase):
    def test_a_plain_login_is_taken_as_written(self):
        for good in ('fork-owner-x', 'Fork-Owner-9', 'a', 'x' * 39):
            with self.subTest(good):
                self.assertEqual(L.author_setting({'LEDGER_AUTHOR': good}), (good, None))
                self.assertEqual(L.author_setting({'GH_FORK_OWNER': good}), (good, None))

    def test_unset_or_empty_keeps_the_first_installs_login_and_ledger_author_wins(self):
        self.assertEqual(L.author_setting({}), (DEFAULT, None))
        self.assertEqual(L.author_setting({'LEDGER_AUTHOR': '', 'GH_FORK_OWNER': ''}), (DEFAULT, None))
        self.assertEqual(L.author_setting({'LEDGER_AUTHOR': '', 'GH_FORK_OWNER': 'fork-x'}), ('fork-x', None))
        self.assertEqual(L.author_setting({'LEDGER_AUTHOR': 'led-x', 'GH_FORK_OWNER': 'fork-x'}), ('led-x', None))

    def test_a_value_that_is_not_a_plain_login_is_an_error_under_either_name(self):
        for name in ('LEDGER_AUTHOR', 'GH_FORK_OWNER'):
            for bad in BAD:
                with self.subTest(name=name, bad=bad):
                    author, error = L.author_setting({name: bad})
                    self.assertEqual(author, DEFAULT)
                    self.assertEqual(error, f'setting {name}={bad!r} is not a plain GitHub login')

    def test_a_bad_ledger_author_is_not_papered_over_by_a_good_fork_owner(self):
        self.assertIsNotNone(L.author_setting({'LEDGER_AUTHOR': 'a/b', 'GH_FORK_OWNER': 'fork-x'})[1])

    def test_the_login_check_takes_linear_time_on_hostile_input(self):
        for text in ('a' * 200000 + '"', '-' * 200000, 'a-' * 100000 + '&'):
            start = time.time()
            self.assertIsNotNone(L.author_setting({'LEDGER_AUTHOR': text})[1])
            self.assertLess(time.time() - start, 0.5)

    def run_ledger(self, state, **env):
        base = {k: v for k, v in os.environ.items() if k not in ('LEDGER_AUTHOR', 'GH_FORK_OWNER', 'UPSTREAM_REPO',
                                                                 'LEDGER_REPO', 'RATER_MODELS')}
        return subprocess.run([sys.executable, '-I', os.path.join(HERE, 'ledger.py'), 'report'], capture_output=True,
                              text=True, env=dict(base, LEDGER_STATE=state, LOOP_CONFIG=os.devnull, **env))

    def test_the_command_line_refuses_a_bad_login_before_it_reads_or_writes(self):
        with tempfile.TemporaryDirectory() as state:
            for name in ('LEDGER_AUTHOR', 'GH_FORK_OWNER'):
                with self.subTest(name):
                    bad = self.run_ledger(state, **{name: 'synthetic&state=open'})
                    self.assertNotEqual(bad.returncode, 0)
                    self.assertIn(f"ledger: setting {name}='synthetic&state=open' is not a plain GitHub login",
                                  bad.stderr)
                    self.assertNotIn('Traceback', bad.stderr)
                    self.assertEqual(os.listdir(state), [])
            good = self.run_ledger(state, LEDGER_AUTHOR='Fork-Owner-9')
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertEqual(os.listdir(state), ['reported.json'])


class Filters(unittest.TestCase):
    """The login reaches each filter lower-cased, and each filter lower-cases the login it reads."""
    def setUp(self):
        self.state = tempfile.mkdtemp(prefix='ledger-state-')
        self.addCleanup(shutil.rmtree, self.state, True)
        for p in (mock.patch.object(L, 'AUTHOR', 'Synthetic-Owner'), mock.patch.object(L, 'STATE', self.state)):
            p.start()
            self.addCleanup(p.stop)
        self.calls = []

    def gh_lines(self, path, jq):
        self.calls.append((path, jq))
        return []

    def programs(self):
        with mock.patch.object(L, 'gh_lines', self.gh_lines):
            L.fetch()
            with mock.patch.object(L, 'git', lambda *a: ''), mock.patch('sys.stdout'):
                L.held('main')
        ran = []
        with mock.patch.object(L.subprocess, 'run', lambda args, **k: ran.append(args) or
                               subprocess.CompletedProcess(args, 0, '0\n', '')):
            L.others_events(3)
        timeline = ran[0][ran[0].index('-q') + 1]
        return self.calls[0][1], timeline, self.calls[1][1]

    def test_each_filter_holds_the_login_lower_cased(self):
        for jq in self.programs():
            with self.subTest(jq[:40]):
                self.assertIn('"synthetic-owner"', jq)
                self.assertNotIn('Synthetic-Owner', jq)
                self.assertIn('ascii_downcase', jq)

    @unittest.skipUnless(shutil.which('jq'), 'no local jq')
    def test_the_filters_match_the_login_in_any_letter_case(self):
        fetch, timeline, held = self.programs()

        def jq(program, data):
            out = subprocess.run(['jq', '-c', program], input=json.dumps(data), capture_output=True, text=True,
                                 check=True).stdout
            return [json.loads(ln) for ln in out.splitlines() if ln.strip()]
        issues = [{'number': n, 'user': {'login': who}, 'title': 't', 'body': '', 'state': 'open', 'created_at': 'c',
                   'closed_at': None, 'comments': 0, 'merged_at': 'm'}
                  for n, who in ((1, 'synthetic-owner'), (2, 'SYNTHETIC-OWNER'), (3, 'someone-else'))]
        self.assertEqual([r['id'] for r in jq(fetch, issues)], [1, 2])
        self.assertEqual([r['id'] for r in jq(held, issues)], [1, 2])
        events = [{'actor': {'login': 'Synthetic-Owner'}}, {'actor': {'login': 'synthetic-owner'}},
                  {'user': {'login': 'someone-else'}}, {'actor': {'login': ''}}]
        self.assertEqual(jq(timeline, events), [1])


if __name__ == '__main__':
    unittest.main()
