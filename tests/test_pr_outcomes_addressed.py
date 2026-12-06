"""scripts/data/pr_outcomes.py writes data/pr-outcomes.csv with an `addressed` column. "Credit comes only from events
the loop did not write: a maintainer merge, close, review or comment, or CI" (docs/scorecard-and-test-set.md). A PR
closed by anyone but the maintainer, with no maintainer comment or review, is not addressed; a closer that could not
be read is unknown, never addressed. A stand-in `gh` first on PATH answers the reads the script makes (pr list,
pr view, the issue events); nothing reaches GitHub.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_pr_outcomes_addressed.py
"""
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, 'scripts', 'data', 'pr_outcomes.py')
AUTHOR, MAINT = 'loop-author', 'the-maintainer'


def pr(n, state):
    return {'number': n, 'state': state, 'createdAt': '2026-11-01T00:00:00Z',
            'mergedAt': '2026-11-04T00:00:00Z' if state == 'MERGED' else None,
            'closedAt': None if state == 'OPEN' else '2026-11-04T00:00:00Z',
            'headRefName': f'fix/n{n}', 'title': f't{n}', 'url': f'u{n}'}


def said(login, body='a note'):
    return {'author': {'login': login}, 'body': body}


# number: (state, comments, reviews, closers in order or None for a read that fails)
CASES = {
    1: ('CLOSED', [said(AUTHOR, 'Closing: superseded by #2.')], [], [AUTHOR]),
    2: ('CLOSED', [said(MAINT, 'Not a bug, closing.')], [], [MAINT]),
    3: ('MERGED', [], [], [MAINT]),
    4: ('CLOSED', [], [], [MAINT]),
    5: ('CLOSED', [said(AUTHOR)], [], None),
    6: ('CLOSED', [], [], [MAINT, AUTHOR]),
    7: ('CLOSED', [], [said(MAINT, '')], [AUTHOR]),
    8: ('CLOSED', [], [], ['github-actions[bot]']),
    9: ('OPEN', [said(AUTHOR)], [], []),
    10: ('OPEN', [], [said(MAINT, '')], []),
    11: ('CLOSED', [said(AUTHOR)], [], []),
}
GH = '''#!%s
import json, re, sys
a = sys.argv[1:]
cases = json.loads(%r)
if a[:2] == ['pr', 'list']:
    print(json.dumps(cases['prs']))
elif a[:2] == ['pr', 'view']:
    print(json.dumps(cases['views'][a[2]]))
elif a[:1] == ['api'] and re.fullmatch(r'repos/[^/]+/[^/]+/issues/[0-9]+/events', a[1]):
    closers = cases['closers'][a[1].split('/')[4]]
    if closers is None:
        sys.exit('HTTP 502')
    print('\\n'.join(closers))
else:
    sys.exit('stand-in gh: unexpected call %%r' %% a)
'''


class ClosedPullRequests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.mkdtemp(prefix='pr-outcomes-')
        cls.addClassCleanup(shutil.rmtree, d, True)
        data = {'prs': [pr(n, c[0]) for n, c in CASES.items()],
                'views': {str(n): {'comments': c[1], 'reviews': c[2]} for n, c in CASES.items()},
                'closers': {str(n): c[3] for n, c in CASES.items()}}
        gh = os.path.join(d, 'gh')
        with open(gh, 'w') as f:
            f.write(GH % (sys.executable, json.dumps(data)))
        os.chmod(gh, 0o755)
        p = sp.run([sys.executable, '-I', SCRIPT, '--author', AUTHOR, '--maintainer', MAINT],
                   capture_output=True, text=True, env=dict(os.environ, PATH=d + os.pathsep + os.environ['PATH']),
                   timeout=60)
        assert p.returncode == 0, p.stderr
        cls.stderr = p.stderr
        cls.rows = {int(r['number']): r for r in csv.DictReader(io.StringIO(p.stdout))}

    def addressed(self, n):
        return self.rows[n]['addressed']

    def test_a_pull_request_its_author_closed_with_no_maintainer_action_is_not_addressed(self):
        self.assertEqual(self.addressed(1), 'no', self.rows[1])

    def test_a_pull_request_a_bot_closed_is_not_addressed(self):
        self.assertEqual(self.addressed(8), 'no')

    def test_the_last_close_decides_when_a_pull_request_was_reopened(self):
        self.assertEqual(self.addressed(6), 'no')

    def test_a_closer_that_could_not_be_read_is_unknown_not_addressed(self):
        self.assertEqual(self.addressed(5), 'unknown')
        self.assertIn('#5: could not read who closed it', self.stderr)

    def test_a_closed_pull_request_with_no_close_event_is_unknown_not_addressed(self):
        self.assertEqual(self.addressed(11), 'unknown')

    def test_a_pull_request_the_maintainer_closed_without_a_comment_is_addressed(self):
        self.assertEqual(self.addressed(4), 'yes (closed)')

    def test_a_maintainer_review_on_a_pull_request_the_author_closed_is_addressed(self):
        self.assertEqual(self.addressed(7), 'yes (comment)')

    def test_control_a_closed_pull_request_the_maintainer_commented_on_is_addressed(self):
        self.assertTrue(self.addressed(2).startswith('yes'))

    def test_control_a_merged_pull_request_is_addressed(self):
        self.assertEqual(self.addressed(3), 'yes')

    def test_control_open_pull_requests(self):
        self.assertEqual(self.addressed(9), 'no')
        self.assertEqual(self.addressed(10), 'yes (comment)')


if __name__ == '__main__':
    unittest.main()
