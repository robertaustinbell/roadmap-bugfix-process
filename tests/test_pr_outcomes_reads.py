"""scripts/data/pr_outcomes.py writes the whole outcomes table or says why not (self-run R20261205-4 D-36, D-37).
A list read that returns as many pull requests as it asks for may be cut short: it is refused and nothing is written,
as scripts/save_reads.py refuses such a read. A list read that prints JSON that is not a list, or text that is not
JSON, is refused in one line on stderr and nothing is written. A failed read of one pull request's comments and
reviews marks that row `unknown` with a line on stderr, as a failed read of who closed it does; the other rows are
written. Nothing is printed until every row is built, and --out writes the table through a temporary file and a
rename, so a run that stops leaves the file as it was. The two logins are plain GitHub logins, compared without
letter case.
A stand-in `gh` first on PATH answers the reads; nothing reaches GitHub.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_pr_outcomes_reads.py"""
import no_agents  # noqa: F401  (first: no agent command from the environment reaches a test)
import contextlib
import csv
import importlib.util
import io
import json
import os
import shutil
import subprocess as sp
import sys
import tempfile
import time
import unittest
from unittest import mock

import test_pr_outcomes_addressed as T

GH = '''#!%s
import json, re, sys
a = sys.argv[1:]
cases = json.loads(%r)
if a[:2] == ['pr', 'list']:
    if cases['list'] is None:
        sys.exit('HTTP 502')
    if 'list_text' in cases:                           # prints this text as it is, JSON or not
        print(cases['list_text'])
        sys.exit(0)
    limit = int(a[a.index('--limit') + 1])
    got = cases['list']
    print(json.dumps(got[:limit] if isinstance(got, list) else got))
elif a[:2] == ['pr', 'view']:
    view = cases['views'].get(a[2])
    if view is None:
        sys.exit('HTTP 502')
    if isinstance(view, dict) and 'exit' in view:      # prints a whole answer and still fails
        print(json.dumps(view['out']))
        sys.exit(view['exit'])
    print(view if isinstance(view, str) else json.dumps(view))
elif a[:1] == ['api'] and re.fullmatch(r'repos/[^/]+/[^/]+/issues/[0-9]+/events', a[1]):
    print('\\n'.join(cases['closers'].get(a[1].split('/')[4], [])))
else:
    sys.exit('stand-in gh: unexpected call %%r' %% a)
'''


class Reads(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='pr-outcomes-reads-')
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def run_(self, prs, views=None, closers=None, args=(), author=T.AUTHOR, maintainer=T.MAINT, list_text=None):
        data = {'list': prs, 'views': views or {}, 'closers': closers or {}}
        if list_text is not None:
            data['list_text'] = list_text
        gh = os.path.join(self.tmp, 'gh')
        with open(gh, 'w') as f:
            f.write(GH % (sys.executable, json.dumps(data)))
        os.chmod(gh, 0o755)
        return sp.run([sys.executable, '-I', T.SCRIPT, '--author=' + author, '--maintainer=' + maintainer, *args],
                      capture_output=True, text=True, timeout=120, cwd=self.tmp,
                      env=dict(os.environ, PATH=self.tmp + os.pathsep + os.environ['PATH']))

    def rows(self, text):
        return {int(r['number']): r for r in csv.DictReader(io.StringIO(text))}

    def merged(self, n):
        return [T.pr(i, 'MERGED') for i in range(1, n + 1)]

    def test_a_list_that_fills_the_limit_is_refused_and_nothing_is_written(self):
        p = self.run_(self.merged(1001))
        self.assertEqual(p.returncode, 1)
        self.assertEqual(p.stdout, '')
        self.assertIn('1000 pull requests, the number one read asks for, so the list may be cut short', p.stderr)
        self.assertNotIn('Traceback', p.stderr)

    def test_control_a_list_one_short_of_the_limit_is_written_whole(self):
        p = self.run_(self.merged(999))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(len(self.rows(p.stdout)), 999)

    def test_a_list_that_cannot_be_read_is_one_line_and_nothing_is_written(self):
        p = self.run_(None)
        self.assertEqual((p.returncode, p.stdout), (1, ''))
        self.assertIn('pr_outcomes.py: the pull request list could not be read', p.stderr)
        self.assertNotIn('Traceback', p.stderr)

    def test_a_failed_read_of_one_pull_request_marks_that_row_unknown_and_writes_the_rest(self):
        prs = [T.pr(1, 'CLOSED'), T.pr(2, 'CLOSED'), T.pr(3, 'OPEN'), T.pr(4, 'OPEN'), T.pr(5, 'OPEN'),
               T.pr(6, 'OPEN'), T.pr(7, 'OPEN'), T.pr(8, 'OPEN')]
        views = {'1': {'comments': [T.said(T.MAINT, 'closing')], 'reviews': []}, '3': {'comments': [], 'reviews': []},
                 '4': 'not json', '5': {'reviews': []}, '6': [], '7': {'comments': [], 'reviews': 'x'},
                 '8': {'exit': 1, 'out': {'comments': [T.said(T.MAINT, 'partial')], 'reviews': []}}}
        p = self.run_(prs, views, {'1': [T.MAINT], '2': [T.MAINT]})
        self.assertEqual(p.returncode, 0, p.stderr)
        rows = self.rows(p.stdout)
        self.assertEqual({n: r['addressed'] for n, r in rows.items()},
                         {1: 'yes (comment)', 2: 'unknown', 3: 'no', 4: 'unknown', 5: 'unknown', 6: 'unknown',
                          7: 'unknown', 8: 'unknown'})
        for n in (2, 4, 5, 6, 7, 8):
            self.assertIn(f"#{n}: could not read its comments and reviews; addressed = unknown", p.stderr)
        self.assertNotIn('Traceback', p.stderr)

    def test_a_list_that_is_not_a_list_of_pull_requests_is_refused(self):
        for bad in ({'number': 1}, [1], [{'number': '1'}], [dict(T.pr(1, 'OPEN'), number=True)],
                    [{k: v for k, v in T.pr(1, 'OPEN').items() if k != 'headRefName'}]):
            with self.subTest(bad=bad):
                p = self.run_(bad)
                self.assertEqual((p.returncode, p.stdout), (1, ''))
                self.assertIn('pr_outcomes.py: gh did not print a list of pull requests; nothing written', p.stderr)

    def test_a_list_read_that_prints_json_that_is_not_a_list_is_refused(self):
        for text in ('{}', '5'):
            with self.subTest(text=text):
                p = self.run_([], list_text=text)
                self.assertEqual((p.returncode, p.stdout), (1, ''), p.stderr)
                self.assertEqual(p.stderr,
                                 'pr_outcomes.py: gh did not print a list of pull requests; nothing written\n')

    def test_a_list_read_that_prints_text_that_is_not_json_is_one_line_and_nothing_is_written(self):
        for text in ('not json', '[{"number": 1,'):
            with self.subTest(text=text):
                p = self.run_([], list_text=text)
                self.assertEqual((p.returncode, p.stdout), (1, ''), p.stderr)
                self.assertEqual(p.stderr, 'pr_outcomes.py: the pull request list could not be read (JSONDecodeError); '
                                           'nothing written\n')

    def test_a_run_that_stops_part_way_prints_nothing_and_leaves_out_as_it_was(self):
        spec = importlib.util.spec_from_file_location('pr_outcomes_under_test', T.SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        calls = []

        def view(repo, n):
            calls.append(n)
            if len(calls) == 2:
                raise RuntimeError('synthetic stop')
            return {'comments': [], 'reviews': []}
        out = os.path.join(self.tmp, 'pr-outcomes.csv')
        with open(out, 'w') as f:
            f.write('before\n')
        mod.view = view
        mod.gh = lambda *a: [T.pr(1, 'OPEN'), T.pr(2, 'OPEN')]
        here = os.getcwd()
        os.chdir(self.tmp)                 # --out names a file inside the folder the command runs from
        self.addCleanup(os.chdir, here)
        for extra in ([], ['--out', out]):
            with self.subTest(extra=extra):
                calls.clear()
                buf = io.StringIO()
                with mock.patch.object(sys, 'argv', ['pr_outcomes.py', '--author', T.AUTHOR, '--maintainer', T.MAINT,
                                                     *extra]), \
                        contextlib.redirect_stdout(buf), self.assertRaises(RuntimeError):
                    mod.main()
                self.assertEqual(buf.getvalue(), '')
                with open(out) as f:
                    self.assertEqual(f.read(), 'before\n')
        mod.view = lambda repo, n: {'comments': [], 'reviews': []}
        with mock.patch.object(sys, 'argv', ['pr_outcomes.py', '--author', T.AUTHOR, '--maintainer', T.MAINT,
                                             '--out', out]), \
                mock.patch.object(mod.os, 'replace', side_effect=OSError('synthetic stop')), \
                self.assertRaises(OSError):
            mod.main()
        with open(out) as f:
            self.assertEqual(f.read(), 'before\n', 'the table is written to a temporary file first')

    def test_an_out_path_outside_the_folder_it_runs_from_is_refused_before_any_read(self):
        outside = tempfile.mkdtemp(prefix='pr-outcomes-elsewhere-')
        self.addCleanup(shutil.rmtree, outside, True)
        os.symlink(outside, os.path.join(self.tmp, 'link'))
        for out in (os.path.join(outside, 'x.csv'), '../x.csv', os.path.join('link', 'x.csv'), self.tmp):
            with self.subTest(out=out):
                p = self.run_(self.merged(3), args=('--out', out))
                self.assertNotEqual(p.returncode, 0)
                self.assertIn('--out must be a file inside the folder you run this from', p.stderr)
                self.assertEqual(os.listdir(outside), [])
        p = self.run_(self.merged(3), args=('--out', os.path.join('sub', 'x.csv')))   # control: inside is fine
        self.assertIn('No such file', p.stderr)        # the folder sub does not exist: the open fails, not the check
        os.mkdir(os.path.join(self.tmp, 'sub'))
        p = self.run_(self.merged(3), args=('--out', os.path.join('sub', 'x.csv')))
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_a_repo_that_is_not_owner_name_is_refused_before_gh_starts(self):
        for repo in ('o/r/../x', 'o', 'o/r;x', '-o/r', 'o/r --jq x', '../o/r'):
            with self.subTest(repo=repo):
                p = self.run_(None, args=('--repo=' + repo,))   # a list read would fail with HTTP 502
                self.assertNotEqual(p.returncode, 0)
                self.assertIn('--repo must be owner/name', p.stderr)
                self.assertNotIn('HTTP 502', p.stderr)

    def test_a_comment_whose_author_was_deleted_is_read_as_no_one(self):
        views = {'1': {'comments': [{'author': None, 'body': 'x'}, T.said(T.MAINT, 'closing')], 'reviews': []}}
        p = self.run_([T.pr(1, 'CLOSED')], views, {'1': [T.MAINT]})
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.rows(p.stdout)[1]['addressed'], 'yes (comment)')

    def test_out_writes_the_table_whole_and_a_refused_run_leaves_the_file_as_it_was(self):
        out = os.path.join(self.tmp, 'pr-outcomes.csv')
        p = self.run_(self.merged(3), args=('--out', out))
        self.assertEqual((p.returncode, p.stdout), (0, ''), p.stderr)
        with open(out) as f:
            first = f.read()
        self.assertEqual(len(self.rows(first)), 3)
        p = self.run_(self.merged(1000), args=('--out', out))
        self.assertEqual(p.returncode, 1)
        with open(out) as f:
            self.assertEqual(f.read(), first)
        self.assertEqual(sorted(os.listdir(self.tmp)), ['gh', 'pr-outcomes.csv'])

    def test_the_maintainer_login_is_compared_without_letter_case(self):
        prs = [T.pr(1, 'CLOSED'), T.pr(2, 'CLOSED')]
        views = {'1': {'comments': [T.said('The-Maintainer', 'closing')], 'reviews': []},
                 '2': {'comments': [], 'reviews': []}}
        for typed in ('the-maintainer', 'The-MAINTAINER'):
            with self.subTest(typed):
                p = self.run_(prs, views, {'1': ['The-Maintainer'], '2': ['THE-MAINTAINER']}, maintainer=typed)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertEqual({n: r['addressed'] for n, r in self.rows(p.stdout).items()},
                                 {1: 'yes (comment)', 2: 'yes (closed)'})

    def test_a_login_that_is_not_a_plain_github_login_is_refused_before_any_read(self):
        for flag, bad in (('--author', 'synth"etic'), ('--author', '--repo=x'), ('--maintainer', 'a/b'),
                          ('--maintainer', 'x' * 40), ('--author', '')):
            with self.subTest(flag=flag, bad=bad):
                kw = {'author': bad} if flag == '--author' else {'maintainer': bad}
                p = self.run_(None, **kw)
                self.assertEqual((p.returncode, p.stdout), (2, ''))
                self.assertIn(f'pr_outcomes.py: {flag} must be a plain GitHub login', p.stderr)
                self.assertNotIn('the pull request list could not be read', p.stderr)

    def test_the_login_check_takes_linear_time_on_hostile_input(self):
        spec = importlib.util.spec_from_file_location('pr_outcomes_login_timing', T.SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for text in ('a' * 200000 + '"', '-' * 200000, 'a-' * 100000 + '&'):
            start = time.time()
            self.assertIsNone(mod.LOGIN_RE.fullmatch(text))
            self.assertLess(time.time() - start, 0.5)


if __name__ == '__main__':
    unittest.main()
