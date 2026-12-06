"""scripts/data/pr_outcomes.py writes the whole outcomes table or says why not (self-run R20261205-4 D-36).
A list read that returns as many pull requests as it asks for may be cut short: it is refused and nothing is written,
as scripts/save_reads.py refuses such a read.
A stand-in `gh` first on PATH answers the reads; nothing reaches GitHub.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_pr_outcomes_reads.py"""
import no_agents  # noqa: F401  (first: no agent command from the environment reaches a test)
import csv
import io
import json
import os
import shutil
import subprocess as sp
import sys
import tempfile
import unittest

import test_pr_outcomes_addressed as T

GH = '''#!%s
import json, re, sys
a = sys.argv[1:]
cases = json.loads(%r)
if a[:2] == ['pr', 'list']:
    if cases['list'] is None:
        sys.exit('HTTP 502')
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

    def run_(self, prs, views=None, closers=None, args=(), author=T.AUTHOR, maintainer=T.MAINT):
        data = {'list': prs, 'views': views or {}, 'closers': closers or {}}
        gh = os.path.join(self.tmp, 'gh')
        with open(gh, 'w') as f:
            f.write(GH % (sys.executable, json.dumps(data)))
        os.chmod(gh, 0o755)
        return sp.run([sys.executable, '-I', T.SCRIPT, '--author=' + author, '--maintainer=' + maintainer, *args],
                      capture_output=True, text=True, timeout=120,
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

    def test_a_list_that_is_not_a_list_of_pull_requests_is_refused(self):
        for bad in ({'number': 1}, [1], [{'number': '1'}], [dict(T.pr(1, 'OPEN'), number=True)],
                    [{k: v for k, v in T.pr(1, 'OPEN').items() if k != 'headRefName'}]):
            with self.subTest(bad=bad):
                p = self.run_(bad)
                self.assertEqual((p.returncode, p.stdout), (1, ''))
                self.assertIn('pr_outcomes.py: gh did not print a list of pull requests; nothing written', p.stderr)



if __name__ == '__main__':
    unittest.main()
