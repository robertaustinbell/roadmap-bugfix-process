"""save_reads.py: the saved GitHub reads, with a gh runner the tests replace and a real local clone."""
import json
import os
import shutil
import subprocess as sp
import sys
import tempfile
import unittest

os.environ['LOOP_CONFIG'] = os.devnull  # never read a real loop.env in tests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import save_reads as SR  # noqa: E402

STORY = 'docs/user-stories.md'


def git(cwd, *args):
    return sp.run(['git', '-C', cwd, *args], capture_output=True, text=True, check=True).stdout.strip()


class FakeGh:
    """Answers gh calls from a table, runs git for real, and records every gh call."""
    def __init__(self):
        self.calls, self.answers, self.fail = [], {}, set()

    def __call__(self, argv, cwd=None):
        if argv[0] != 'gh':
            return SR.run_cmd(argv, cwd)
        self.calls.append(argv[1:])
        key = ' '.join(argv[1:4])
        for bad in self.fail:
            if bad in ' '.join(argv):
                return 1, '', 'boom'
        for k, v in self.answers.items():
            if k in ' '.join(argv):
                return 0, v if isinstance(v, str) else json.dumps(v), ''
        return 9, '', 'unexpected gh ' + key


def files(n, first='src/a.ts'):
    return [{'path': first if i == 0 else f'src/f{i}.ts', 'additions': 1, 'deletions': 0} for i in range(n)]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.up = os.path.join(self.tmp, 'up.git')
        self.clone = os.path.join(self.tmp, 'clone')
        seed = os.path.join(self.tmp, 'seed')
        sp.run(['git', 'init', '-q', '-b', 'main', seed], check=True)
        for k, v in (('user.name', 't'), ('user.email', 't@example.com')):
            git(seed, 'config', k, v)
        os.makedirs(os.path.join(seed, 'docs', 'ledger'))
        with open(os.path.join(seed, STORY), 'w') as f:
            f.write('# Stories\n\n## US-1\n- AC1 one\n')
        with open(os.path.join(seed, 'docs', 'ledger', 'a.csv'), 'w') as f:
            f.write('id,pr,state\nL1,#41,done\nL2,"42, 43",done\nL3,,open\n')
        with open(os.path.join(seed, 'docs', 'ledger', 'notes.txt'), 'w') as f:
            f.write('pr 999\n')
        git(seed, 'add', '-A'); git(seed, 'commit', '-q', '-m', 'base')
        git(seed, 'checkout', '-q', '-b', 'claude/fix-x')
        with open(os.path.join(seed, STORY), 'a') as f:
            f.write('- AC2 two\n')
        git(seed, 'commit', '-q', '-am', 'story')
        git(seed, 'checkout', '-q', '-b', 'claude/deep/other', 'main')
        with open(os.path.join(seed, 'x.txt'), 'w') as f:
            f.write('x\n')
        git(seed, 'add', '-A'); git(seed, 'commit', '-q', '-m', 'other')
        git(seed, 'checkout', '-q', 'main')
        sp.run(['git', 'clone', '-q', '--bare', seed, self.up], check=True)
        sp.run(['git', 'init', '-q', '-b', 'main', self.clone], check=True)
        git(self.clone, 'remote', 'add', 'upstream', self.up)
        git(self.clone, 'fetch', '-q', 'upstream', 'main:refs/remotes/upstream/main')
        self.sd = os.path.join(self.tmp, 'state')
        self.env = {'STATE_DIR': self.sd, 'WORKDIR': self.clone, 'UPSTREAM_REPO': 'up/repo', 'GH_FORK_OWNER': 'loopbot',
                    'PATH': os.environ['PATH']}
        self.out = os.path.join(self.sd, 'runs', 'R1', 'github')
        self.gh = FakeGh()
        self.gh.answers = {
            'pr list': [{'number': 5, 'title': 't5', 'headRefName': 'a', 'headRefOid': 'a' * 40, 'body': 'b',
                         'author': {'login': 'loopbot'}, 'files': files(2, STORY)},
                        {'number': 6, 'title': 't6', 'headRefName': 'b', 'headRefOid': 'b' * 40, 'body': 'b',
                         'author': {'login': 'someone'}, 'files': files(100)},
                        {'number': 7, 'title': 't7', 'headRefName': 'c', 'headRefOid': 'c' * 40, 'body': 'b',
                         'author': {'login': 'someone'}, 'files': files(3)}],
            'pulls/6/files': '\n'.join(json.dumps(f) for f in files(205)),
            'pr diff 5': 'diff --git a/docs/user-stories.md b/docs/user-stories.md\n+- AC9 nine\n',
            'issue list': [{'number': 70, 'title': 'q', 'body': '', 'url': 'u', 'updatedAt': 'x', 'comments': []}],
        }

    def save(self, *args, **env):
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = SR.main(['--run', 'R1', *args], runner=self.gh, environ=dict(self.env, **env))
        return rc, buf.getvalue()

    def read(self, rel):
        with open(os.path.join(self.out, rel)) as f:
            return f.read()

    def listing(self):
        got = []
        for d, _, fs in os.walk(self.out):
            got += [os.path.relpath(os.path.join(d, f), self.out) for f in fs]
        return sorted(got)


class TheDefaultSave(Base):
    def test_every_file_of_the_table_is_written_with_receipts(self):
        rc, out = self.save()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.listing(), ['READ-AT.txt', 'branches.json', 'branches.json.exit', 'branches/claude-fix-x.diff',
                                          'issues.json', 'open-prs.json', 'open-prs.json.exit', 'pr-diffs/5.diff'])
        self.assertEqual((self.read('open-prs.json.exit'), self.read('branches.json.exit')), ('0\n', '0\n'))
        self.assertIn('0 read(s) failed', out.splitlines()[-1])
        prs = json.loads(self.read('open-prs.json'))
        self.assertEqual([len(p['files']) for p in prs], [2, 205, 3], 'the pull request that showed 100 files was paged')
        self.assertEqual(prs[1]['files'][204], {'path': 'src/f204.ts', 'additions': 1, 'deletions': 0})
        self.assertEqual(len([c for c in self.gh.calls if c[0] == 'api']), 1, 'only that one was paged')
        base = git(self.clone, 'rev-parse', 'upstream/main')
        self.assertIn('base commit ' + base, self.read('READ-AT.txt'))

    def test_branches_have_the_shape_the_gate_reads(self):
        self.save('--only', 'branches')
        rows = {r['name']: r for r in json.loads(self.read('branches.json'))}
        self.assertEqual(sorted(rows), ['claude/deep/other', 'claude/fix-x'])
        x = rows['claude/fix-x']
        self.assertEqual(x['sha'], git(self.up, 'rev-parse', 'claude/fix-x'))
        self.assertIsInstance(x['committed'], int)
        self.assertEqual(x['story_diff'], 'branches/claude-fix-x.diff')
        self.assertIsNone(rows['claude/deep/other']['story_diff'])
        diff = self.read('branches/claude-fix-x.diff')
        self.assertEqual(diff.count('diff --git'), 1)
        self.assertIn('@@ -1,4 +1,5 @@', diff, 'one hunk from line 1, the whole file as context')
        self.assertEqual(self.gh.calls, [], '--only branches makes no gh call')
        self.assertEqual(self.listing(), ['READ-AT.txt', 'branches.json', 'branches.json.exit', 'branches/claude-fix-x.diff'])

    def test_no_story_file_means_no_story_diffs(self):
        rc, _ = self.save(STORY_FILE='none')
        self.assertEqual(rc, 0)
        self.assertTrue(all(r['story_diff'] is None for r in json.loads(self.read('branches.json'))))
        self.assertNotIn('pr-diffs/5.diff', self.listing())

    def test_touch_adds_the_diff_of_a_pull_request_on_a_named_file(self):
        self.gh.answers['pr diff 7'] = 'diff --git a/src/a.ts b/src/a.ts\n+x\n'
        self.gh.answers['pr diff 6'] = 'diff --git a/src/a.ts b/src/a.ts\n+y\n'
        rc, _ = self.save('--only', 'pr-diffs', '--touch', 'src/a.ts')
        self.assertEqual(rc, 0)
        self.assertEqual([f for f in self.listing() if f.startswith('pr-diffs/')], ['pr-diffs/5.diff', 'pr-diffs/6.diff', 'pr-diffs/7.diff'])


class PullRequestFiles(Base):
    def setUp(self):
        super().setUp()
        for n, count in ((41, 3), (42, 100), (43, 1), (5, 2)):
            self.gh.answers[f'pr view {n} '] = {'number': n, 'state': 'MERGED', 'files': files(count), 'body': ''}
        self.gh.answers['pulls/42/files'] = '\n'.join(json.dumps(f) for f in files(121))

    def test_ledger_cited_numbers_are_saved_and_paged_past_100_files(self):
        rc, out = self.save('--only', 'issues', '--ledger-csv', 'docs/ledger/*.csv', '--pr', '41')
        self.assertEqual(rc, 0, out)
        self.assertEqual([f for f in self.listing() if f.startswith('pr/')], ['pr/41.json', 'pr/42.json', 'pr/43.json'])
        self.assertEqual(len(json.loads(self.read('pr/42.json'))['files']), 121)
        self.assertEqual(len(json.loads(self.read('pr/41.json'))['files']), 3)
        self.assertIn('pr/: 3 pull request(s) asked for', out)

    def test_own_prs_are_the_fork_owners_open_ones(self):
        rc, out = self.save('--only', 'issues', '--own-prs')
        self.assertEqual(rc, 0, out)
        self.assertEqual([f for f in self.listing() if f.startswith('pr/')], ['pr/5.json'])

    def test_a_file_list_that_cannot_be_paged_is_not_written_short(self):
        self.gh.fail.add('pulls/42/files')
        rc, out = self.save('--only', 'issues', '--pr', '42', '--pr', '41')
        self.assertEqual(rc, 1)
        self.assertEqual([f for f in self.listing() if f.startswith('pr/')], ['pr/41.json'])
        self.assertIn('FAILED: the file list of pull request 42', out)

    def test_a_ledger_glob_that_matches_nothing_is_a_failed_read(self):
        rc, out = self.save('--only', 'issues', '--ledger-csv', 'docs/nothing/*.csv')
        self.assertEqual(rc, 1)
        self.assertIn('FAILED: the ledger files', out)


class FailedReads(Base):
    def test_a_failed_list_writes_a_receipt_that_is_not_zero_and_no_empty_list(self):
        self.gh.fail.add('pr list')
        rc, out = self.save()
        self.assertEqual(rc, 1)
        self.assertEqual(self.read('open-prs.json.exit'), '1\n')
        self.assertNotIn('open-prs.json', self.listing())
        self.assertIn('FAILED: open-prs.json', out)
        self.assertRegex(out.splitlines()[-1], r'save_reads: \d+ file\(s\) written, [1-9]\d* read\(s\) failed')
        self.assertEqual(self.read('branches.json.exit'), '0\n', 'the reads that worked are still saved')

    def test_an_older_list_stays_and_its_receipt_says_the_new_read_failed(self):
        self.assertEqual(self.save()[0], 0)
        before = self.read('open-prs.json')
        self.gh.fail.add('pulls/6/files')
        self.assertEqual(self.save()[0], 1)
        self.assertEqual(self.read('open-prs.json'), before)
        self.assertEqual(self.read('open-prs.json.exit'), '1\n')

    def test_a_list_as_long_as_the_limit_may_be_cut_short(self):
        self.gh.answers['pr list'] = [{'number': n, 'files': []} for n in range(1, SR.LIMIT + 1)]
        rc, out = self.save('--only', 'open-prs')
        self.assertEqual(rc, 1)
        self.assertIn('may be cut short', out)
        self.assertEqual(self.read('open-prs.json.exit'), '1\n')

    def test_a_failed_fetch_writes_the_branches_receipt_and_no_list(self):
        git(self.clone, 'remote', 'set-url', 'upstream', os.path.join(self.tmp, 'gone.git'))
        rc, out = self.save('--only', 'branches')
        self.assertEqual(rc, 1)
        self.assertNotEqual(self.read('branches.json.exit').strip(), '0')
        self.assertNotIn('branches.json', self.listing())

    def test_a_failed_diff_or_issue_read_writes_no_file(self):
        self.gh.fail.update(('pr diff 5', 'issue list'))
        rc, out = self.save()
        self.assertEqual(rc, 1)
        self.assertNotIn('pr-diffs/5.diff', self.listing())
        self.assertNotIn('issues.json', self.listing())

    def test_gh_printing_something_else_is_a_failed_read(self):
        self.gh.answers['pr list'] = 'not json'
        self.assertEqual(self.save('--only', 'open-prs')[0], 1)
        self.gh.answers['pr list'] = {'message': 'x'}
        self.assertEqual(self.save('--only', 'open-prs')[0], 1)
        self.assertEqual(self.listing(), ['READ-AT.txt', 'open-prs.json.exit'])


class NoRemote(Base):
    def test_no_fetch_writes_two_files_and_calls_nothing(self):
        git(self.clone, 'branch', 'trunk', 'upstream/main')
        pin = git(self.clone, 'rev-parse', 'trunk')
        git(self.clone, 'remote', 'remove', 'upstream')
        rc, out = self.save(NO_FETCH='1', BASE_REF='trunk', GH_FORK_OWNER='')
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.listing(), ['NO-REMOTE.md', 'READ-AT.txt'])
        self.assertIn('base commit ' + pin, self.read('READ-AT.txt'))
        self.assertEqual(self.gh.calls, [])
        self.assertIn('no remote', self.read('NO-REMOTE.md'))
        self.assertIn('gh was not called', out)


class Inputs(Base):
    def test_bad_values_are_refused_before_any_read(self):
        cases = ((['--pr', '0'], {}), (['--branches', 'claude'], {}), (['--branches=--upload-pack=x/*'], {}),
                 (['--only', 'everything'], {}), (['--search', 'nowords'], {}), (['--search', 'n=-R evil/x'], {}),
                 (['--ledger-csv', '../x/*.csv'], {}), (['--touch', '/etc/passwd'], {}), (['--pin=--all'], {}),
                 ([], {'UPSTREAM_REPO': '--repo=x'}), ([], {'GH_FORK_OWNER': '--author x'}), ([], {'STORY_FILE': '../x'}),
                 ([], {'BASE_REF': '-x'}), ([], {'STATE_DIR': ''}), ([], {'WORKDIR': os.path.join(self.tmp, 'none')}))
        for args, env in cases:
            with self.subTest(args=args, env=env):
                rc, out = self.save(*args, **env)
                self.assertEqual(rc, 2, out)
                self.assertIn('nothing was read or written', out)
        self.assertEqual(self.gh.calls, [])
        self.assertFalse(os.path.exists(self.out))
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = SR.main(['--run', '../R1'], runner=self.gh, environ=self.env)
        self.assertEqual(rc, 2, buf.getvalue())

    def test_a_search_is_saved_under_its_name(self):
        self.gh.answers['search issues'] = [{'number': 3, 'title': 't', 'state': 'open', 'url': 'u'}]
        rc, out = self.save('--only', 'issues', '--search', 'D-1-1=sleep import midnight')
        self.assertEqual(rc, 0, out)
        self.assertEqual(json.loads(self.read('searches/D-1-1.json'))[0]['number'], 3)
        call = next(c for c in self.gh.calls if c[0] == 'search')
        self.assertEqual(call[:3], ['search', 'issues', 'sleep import midnight'])

    def test_a_run_folder_that_links_out_of_the_state_folder_is_refused(self):
        elsewhere = os.path.join(self.tmp, 'elsewhere')
        os.makedirs(elsewhere)
        os.makedirs(os.path.join(self.sd, 'runs'))
        os.symlink(elsewhere, os.path.join(self.sd, 'runs', 'R1'))
        rc, out = self.save('--only', 'issues')
        self.assertEqual(rc, 2, out)
        self.assertIn('is outside', out)
        self.assertEqual((self.gh.calls, os.listdir(elsewhere)), ([], []))

    def test_a_file_that_links_out_of_the_run_folder_is_a_failed_read(self):
        outside = os.path.join(self.tmp, 'outside.json')
        with open(outside, 'w') as f:
            f.write('kept\n')
        os.makedirs(self.out)
        os.symlink(outside, os.path.join(self.out, 'issues.json'))
        self.gh.answers['issue list'] = [{'number': 1}]
        rc, out = self.save('--only', 'issues')
        self.assertEqual(rc, 1, out)
        self.assertIn('FAILED: issues.json', out)
        with open(outside) as f:
            self.assertEqual(f.read(), 'kept\n')

    def test_git_runs_in_the_clone_and_never_takes_it_as_an_argument(self):
        seen = []

        def runner(argv, cwd=None):
            seen.append((list(argv), cwd))
            return self.gh(argv, cwd)
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            SR.main(['--run', 'R1', '--only', 'branches'], runner=runner, environ=self.env)
        gits = [(argv, cwd) for argv, cwd in seen if argv[0] == 'git']
        self.assertTrue(gits)
        for argv, cwd in gits:
            self.assertEqual(cwd, os.path.realpath(self.clone))
            self.assertNotIn('-C', argv)


class TheGateReadsWhatWasSaved(Base):
    def test_prepost_check_shapes(self):
        """The same shape checks gates/prepost_check.py applies to open-prs.json and branches.json."""
        self.assertEqual(self.save()[0], 0)
        prs = json.loads(self.read('open-prs.json'))
        self.assertTrue(all(isinstance(p['number'], int) and all(isinstance(f['path'], str) for f in p['files']) for p in prs))
        for b in json.loads(self.read('branches.json')):
            self.assertRegex(b['sha'], r'^[0-9a-f]{7,40}$')
            self.assertIsInstance(b['committed'], int)
            self.assertTrue(b['story_diff'] is None or os.path.exists(os.path.join(self.out, b['story_diff'])))


if __name__ == '__main__':
    unittest.main()
