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

    def test_a_list_read_that_prints_json_that_is_not_a_list_is_a_failed_read(self):
        # `{}` is not an empty list: neither list is written (self-run R20261205-4 D-36). open-prs.json, a list the
        # gate reads, gets a receipt of 1; issues.json has no receipt on a read of GitHub.
        for only, key, name, left in (('open-prs', 'pr list', 'open-prs.json', ['READ-AT.txt', 'open-prs.json.exit']),
                                      ('issues', 'issue list', 'issues.json', ['READ-AT.txt'])):
            for text in ('{}', '5'):
                with self.subTest(read=key, text=text):
                    shutil.rmtree(self.sd, True)
                    self.gh.answers[key] = text
                    rc, out = self.save('--only', only)
                    self.assertEqual(rc, 1, out)
                    self.assertIn('FAILED: ' + name, out)
                    self.assertEqual(self.listing(), left)
                    if only == 'open-prs':
                        self.assertEqual(self.read('open-prs.json.exit'), '1\n')


class NoRemote(Base):
    def test_no_fetch_writes_none_by_fact_and_calls_nothing(self):
        git(self.clone, 'branch', 'trunk', 'upstream/main')
        pin = git(self.clone, 'rev-parse', 'trunk')
        git(self.clone, 'remote', 'remove', 'upstream')
        rc, out = self.save(NO_FETCH='1', BASE_REF='trunk', GH_FORK_OWNER='')
        self.assertEqual(rc, 0, out)
        lists = ['branches.json', 'issues.json', 'open-prs.json']
        self.assertEqual(self.listing(), sorted(['NO-REMOTE.md', 'READ-AT.txt'] + lists + [n + '.exit' for n in lists]))
        for n in lists:        # an empty list and a receipt of 0: what the text gate reads as "none, by fact"
            self.assertEqual(json.loads(self.read(n)), [], n)
            self.assertEqual(self.read(n + '.exit'), '0\n', n)
        self.assertIn('base commit ' + pin, self.read('READ-AT.txt'))
        self.assertEqual(self.gh.calls, [])
        self.assertIn('no remote', self.read('NO-REMOTE.md'))
        self.assertIn('each with a receipt', self.read('NO-REMOTE.md'))
        self.assertIn('gh was not called; 8 file(s) written, 0 read(s) failed', out)

    def test_no_fetch_ignores_every_option_that_would_read(self):
        git(self.clone, 'branch', 'trunk', 'upstream/main')
        git(self.clone, 'remote', 'remove', 'upstream')
        rc, out = self.save('--pr', '7', '--own-prs', '--search', 'a=some words', '--touch', 'app/x.ts',
                            NO_FETCH='1', BASE_REF='trunk', GH_FORK_OWNER='')
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.gh.calls, [])
        self.assertEqual(len(self.listing()), 8)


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


class UserDiffSettings(Base):
    """Self-run R20261204-3 D-9, review repair: a branch's saved story diff is git's own plain text diff of the story
    file whatever the user's git config says about colour, an external diff tool, a textconv driver or the binary
    attribute. The clone's own config stands in for the user's."""

    def saved_diff(self, *config):
        for c in config:
            git(self.clone, 'config', *c)
        rc, out = self.save('--only', 'branches')
        self.assertEqual(rc, 0, out)
        return self.read('branches/claude-fix-x.diff')

    def test_control_the_saved_story_diff_with_no_setting(self):
        diff = self.saved_diff()
        self.assertIn('diff --git a/docs/user-stories.md b/docs/user-stories.md\n', diff)
        self.assertIn('\n+- AC2 two\n', diff)

    def test_the_saved_story_diff_is_the_same_under_each_setting(self):
        plain = self.saved_diff()
        tools = os.path.join(self.tmp, 'tools')
        os.makedirs(tools)
        for name, text in (('extdiff', '#!/bin/sh\necho external\n'), ('conv', '#!/bin/sh\ntr A-Z a-z < "$1"\n'),
                           ('textconv.attributes', '*.md diff=conv\n'), ('binary.attributes', '*.md binary\n')):
            with open(os.path.join(tools, name), 'w') as f:
                f.write(text)
        os.chmod(os.path.join(tools, 'extdiff'), 0o755)
        os.chmod(os.path.join(tools, 'conv'), 0o755)
        for name, config in (('color.ui', [('color.ui', 'always')]),
                             ('diff.external', [('diff.external', os.path.join(tools, 'extdiff'))]),
                             ('textconv', [('diff.conv.textconv', os.path.join(tools, 'conv')),
                                           ('core.attributesFile', os.path.join(tools, 'textconv.attributes'))]),
                             ('binary', [('core.attributesFile', os.path.join(tools, 'binary.attributes'))])):
            with self.subTest(name):
                try:
                    self.assertEqual(self.saved_diff(*config), plain)
                finally:
                    for c in config:
                        git(self.clone, 'config', '--unset', c[0])


class BranchFileNames(Base):
    """Self-run R20261205-4 D-18: the story_diff of each saved branch names a file that holds that branch's own story
    diff, also for two branch names that differ only by '/' against '-'. A name that has no other branch's file keeps
    the file name it had."""
    def add_branch(self, name, line):
        seed = os.path.join(self.tmp, 'seed')
        git(seed, 'checkout', '-q', '-b', name, 'main')
        with open(os.path.join(seed, STORY), 'a') as f:
            f.write(line)
        git(seed, 'commit', '-q', '-am', name)
        git(seed, 'push', '-q', self.up, f'{name}:{name}')
        git(seed, 'checkout', '-q', 'main')

    def rows(self):
        return {r['name']: r for r in json.loads(self.read('branches.json'))}

    def test_two_names_that_differ_only_by_slash_or_dash_each_keep_their_own_diff(self):
        self.add_branch('claude/fix/x', '- AC3 three\n')
        rc, out = self.save('--only', 'branches')
        self.assertEqual(rc, 0, out)
        rows = self.rows()
        self.assertEqual(rows['claude/fix-x']['story_diff'], 'branches/claude-fix-x.diff')
        other = rows['claude/fix/x']['story_diff']
        self.assertNotEqual(other, 'branches/claude-fix-x.diff')
        self.assertIn('+- AC2 two', self.read('branches/claude-fix-x.diff'))
        self.assertNotIn('+- AC3 three', self.read('branches/claude-fix-x.diff'))
        self.assertIn('+- AC3 three', self.read(other))
        self.assertNotIn('+- AC2 two', self.read(other))

    def test_control_a_name_with_no_twin_keeps_its_file_name(self):
        self.add_branch('claude/fix-y', '- AC3 three\n')
        rc, out = self.save('--only', 'branches')
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.rows()['claude/fix-y']['story_diff'], 'branches/claude-fix-y.diff')

    def test_a_second_file_name_another_branch_has_taken_is_a_failed_read(self):
        import hashlib
        self.add_branch('claude/fix/x', '- AC3 three\n')
        self.add_branch('claude/fix-x-' + hashlib.sha256(b'claude/fix/x').hexdigest()[:12], '- AC4 four\n')
        rc, out = self.save('--only', 'branches')
        self.assertNotEqual(rc, 0, out)
        self.assertEqual(self.read('branches.json.exit'), '1\n')
        self.assertFalse(os.path.exists(os.path.join(self.out, 'branches.json')))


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


class CitedPathForms(unittest.TestCase):
    """A cited path names a Boundary file in every form it can be written in: as the map spells it, with `./`, `//` or
    `a/../` folded, or as an absolute, home or Windows path that ends in the map's path (self-run R20261204-2 D-44).
    A Boundary file named with no line the script can read counts as inside."""
    B = {'gates/g.py': ((100, 120),)}
    HOME = '/' + 'home' + '/someone/worktrees/hunt-x'      # assembled, so this file holds no home-folder path
    MAC = '/' + 'Users' + '/someone/wt'

    def cites(self, **cand):
        return SR.cites_boundary(cand, self.B)

    def test_a_trace_step_names_the_file_in_any_written_form(self):
        for step in ('./gates/g.py:110 reads it', self.HOME + '/gates/g.py:110 reads it',
                     'gates//g.py:110', 'src/../gates/g.py:110', '././gates/g.py:L110', '~/copy/gates/g.py:110',
                     '`' + self.MAC + '/gates/g.py:105-130`', 'https://example.com/o/r/blob/abc/gates/g.py#L110',
                     'C:\\copy\\gates\\g.py:110', '../wt/gates/g.py:110', 'see (gates/g.py:L95-L101)'):
            with self.subTest(step=step):
                self.assertTrue(self.cites(trace=[step]))
                self.assertTrue(self.cites(trace=step))

    def test_a_location_names_the_file_in_any_written_form(self):
        for path in ('./gates/g.py', self.HOME + '/gates/g.py', 'gates/./g.py', 'x/../gates/g.py',
                     'C:\\copy\\gates\\g.py'):
            with self.subTest(path=path):
                self.assertTrue(self.cites(locations=[{'path': path, 'line': 110}]))
                self.assertTrue(self.cites(locations=[{'path': path}]), 'no line: cannot be shown outside')
                self.assertFalse(self.cites(locations=[{'path': path, 'line': 10}]))

    def test_a_location_path_written_with_its_line(self):
        self.assertTrue(self.cites(locations=[{'path': './gates/g.py:110'}]))
        self.assertTrue(self.cites(locations=[{'path': 'gates/g.py:10', 'line': 110}]))
        self.assertTrue(self.cites(locations=[{'path': 'gates/g.py:10'}]), 'the location itself has no line')
        self.assertFalse(self.cites(locations=[{'path': 'gates/g.py:10', 'line': 10}]))

    def test_a_trace_step_that_names_the_file_with_no_line_counts_as_inside(self):
        for step in ('the check in gates/g.py reads it', 'see ./gates/g.py.', '/abs/wt/gates/g.py'):
            with self.subTest(step=step):
                self.assertTrue(self.cites(trace=[step]))

    def test_lines_outside_the_range_and_other_files_are_still_outside(self):
        for step in ('gates/g.py:10 reads it', './gates/g.py:121', '/abs/wt/gates/g.py:99', 'gates/g.py#L5',
                     'lib/gates/g.py:110', 'gates/g.pyc:110', 'gates/gg.py:110', '/abs/wt/gates/other.py:110',
                     '/abs/wt/xgates/g.py:110', 'src/forms/day.ts:110'):
            with self.subTest(step=step):
                self.assertFalse(self.cites(trace=[step]))


class CitedTailsAndLaterLines(unittest.TestCase):
    """A placed path that is the tail of a Boundary path, segment by segment (a bare file name or a short relative
    path), names that file; in a step that names a Boundary file, later lines written as L<n>, :<n> or in a comma list
    are lines of that file (review repair of self-run R20261204-2 D-44)."""
    B = {'gates/g.py': ((100, 120),), 'scripts/send/sender.py': ((700, 760),)}

    def cites(self, **cand):
        return SR.cites_boundary(cand, self.B)

    def test_a_bare_file_name_or_a_short_path_names_the_file(self):
        for step in ('sender.py:736', 'send/sender.py:736 reads it', '`sender.py:L736`', 'g.py:110',
                     'see (g.py#L110)', './send/sender.py:705-709'):
            with self.subTest(step=step):
                self.assertTrue(self.cites(trace=[step]))
        for path in ('sender.py', 'send/sender.py', './g.py'):
            with self.subTest(path=path):
                self.assertTrue(self.cites(locations=[{'path': path, 'line': 736 if 'sender' in path else 110}]))
                self.assertTrue(self.cites(locations=[{'path': path}]), 'no line: cannot be shown outside')
                self.assertFalse(self.cites(locations=[{'path': path, 'line': 10}]))

    def test_later_lines_in_the_same_step_are_lines_of_the_named_file(self):
        for step in ('sender.py:10 then L736', 'gates/g.py:90; :110', 'gates/g.py:10,110', 'gates/g.py:10, L110',
                     'sender.py:10,736-740', 'gates/g.py:L90-L95, L101', 'send/sender.py:12 calls it at L700',
                     'gates/g.py:5 -> :7 -> #L119'):
            with self.subTest(step=step):
                self.assertTrue(self.cites(trace=[step]))
        self.assertTrue(self.cites(locations=[{'path': 'gates/g.py:10,110', 'line': 10}]))
        self.assertTrue(self.cites(locations=[{'path': 'sender.py:10; L736', 'line': 10}]))

    def test_controls_other_files_and_lines_outside_stay_outside(self):
        for step in ('lib/gates/g.py:110', 'lib/gates/g.py:10, L110', 'lib/gates/g.py:10; :110', 'ender.py:736',
                     'ender.py:10 then L736', 'sender.pyc:736', 'other/sender.py:736', 'gates/g.py:10, L20; :30',
                     'gates/g.py:10, then 110 tests ran', 'L110 in other.py:3', 'send/sender.py:10,12'):
            with self.subTest(step=step):
                self.assertFalse(self.cites(trace=[step]))
        self.assertFalse(self.cites(locations=[{'path': 'lib/gates/g.py', 'line': 110}]))
        self.assertFalse(self.cites(locations=[{'path': 'gates/g.py:10,20', 'line': 10}]))


class Searches(Base):
    """Issue searches saved before the Decider and before the Question writer, with receipts. All text is made up."""
    HIT = [{'number': 3, 'title': 't', 'state': 'closed', 'url': 'u'}]

    def setUp(self):
        super().setUp()
        self.run_dir = os.path.join(self.sd, 'runs', 'R1')
        self.gh.answers['search issues'] = self.HIT
        # A map that names no Boundary part: the run's Mapper wrote it. With no map nothing of a candidate is searched
        # (tests/test_save_reads_unread_map.py, self-run R20261204-3 D-27).
        self.put('map/areas.json', {'areas': []})

    def put(self, rel, data):
        p = os.path.join(self.run_dir, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w') as f:
            f.write(data if isinstance(data, str) else json.dumps(data))
        return p

    def candidates(self, hid, rows):
        self.put(f'hunt/{hid}/candidates.json', {'finder': 'break-it', 'round': 'R1', 'pinned_commit': 'a' * 40,
                                                'coverage': {'scope': 'x', 'not_assessed': []}, 'candidates': rows})

    def searches(self):
        return [c for c in self.gh.calls if c[:2] == ['search', 'issues']]

    def index(self):
        return json.loads(self.read('searches/INDEX.json'))

    def test_candidate_titles_and_the_symbols_they_name_are_searched_before_the_decider(self):
        self.candidates('break-it-forms', [{'id': 'break-it-forms-1', 'title': 'The date box saves the 31st of a short month as the next month',
                                            'claim': 'The rule `parseDayBox` keeps is broken where dayOfMonth is over the month length.',
                                            'locations': [{'path': 'src/forms/day.ts', 'line': 4}], 'security_sensitive': False}])
        rc, out = self.save('--only', 'searches', '--searches-for', 'hunt')
        self.assertEqual(rc, 0, out)
        got = [c[2:c.index('--repo')] for c in self.searches()]
        self.assertEqual(got, [['parseDayBox'], ['dayOfMonth'], ['date', 'box', 'saves', '31st', 'short', 'month']])
        for call in self.searches():
            tail = call[call.index('--repo'):]
            self.assertEqual(tail, ['--repo', 'up/repo', '--include-prs', '--limit', '100', '--json', 'number,title,state,url'])
            self.assertNotIn('--state', call, 'no state filter: open and closed are both searched')
        self.assertEqual(self.listing(), ['searches/INDEX.json'] + sorted(
            f'searches/break-it-forms-1-{n}.json{ext}' for n in (1, 2, 3) for ext in ('', '.exit')))
        self.assertEqual(self.read('searches/break-it-forms-1-1.json.exit'), '0\n')
        self.assertEqual(json.loads(self.read('searches/break-it-forms-1-3.json')), self.HIT, 'saved as gh returned it')
        row = self.index()[2]
        self.assertEqual((row['file'], row['id'], row['words'], row['exit'], row['hits'], row['states'], row['may_be_cut']),
                         ('searches/break-it-forms-1-3.json', 'break-it-forms-1', ['date', 'box', 'saves', '31st', 'short', 'month'], 0, 1,
                          'open and closed', False))
        self.assertIn('1 candidate(s) or item(s) read, 3 search(es) made, 0 left out as private', out)
        self.assertFalse(os.path.exists(os.path.join(self.out, 'READ-AT.txt')), '--only searches reads none of the four parts')

    def test_the_candidates_of_a_superseded_hunter_run_are_searched_too(self):
        # 2026-12-02, dry run R20261202-1: three candidates of a run cut short and started again became proved items
        self.put('hunt-superseded/break-it-forms-attempt1/candidates.json', {'candidates': [
            {'id': 'break-it-forms-1', 'title': 'The merge compares `savedAt` stamps as text', 'locations': [{'path': 'src/forms/day.ts', 'line': 4}]}]})
        rc, out = self.save('--only', 'searches', '--searches-for', 'hunt-superseded')
        self.assertEqual(rc, 0, out)
        self.assertEqual([c[2:c.index('--repo')] for c in self.searches()][0], ['savedAt'])
        self.assertIn('searches for hunt-superseded: 1 candidate(s) or item(s) read', out)

    def test_nothing_of_a_private_candidate_or_item_is_sent_to_a_search(self):
        self.put('map/areas.json', {'areas': [{'area': 'forms', 'files': [
            {'path': 'src/forms/session.ts', 'shapes': [{'shape': 'Boundary', 'lines': 'L1-L9'}]},
            {'path': 'src/forms/day.ts', 'shapes': [{'shape': 'Value', 'lines': 'L1-L9'}]}]}]})
        self.candidates('break-it-forms', [
            {'id': 'P-break-it-forms-1', 'title': 'SECRET-MARKED title', 'security_sensitive': True},
            {'id': 'break-it-forms-2', 'title': 'SECRET-BOUNDARY title about `guardThing`', 'locations': [{'path': 'src/forms/session.ts', 'line': 2}]},
            {'id': 'break-it-forms-3', 'title': 'A plain public title', 'locations': [{'path': 'src/forms/day.ts', 'line': 2}]}])
        self.put('hunt/break-it-forms/private/P-break-it-forms-1.md', 'SECRET-FILE `leakName`\n')
        self.put('hunt/private/candidates.json', {'candidates': [{'id': 'x-1', 'title': 'SECRET-FOLDER title here'}]})
        self.put('items/D-R1-2/SECURITY-ROUTE.md', 'SECRET-ROUTE\n')
        self.put('items/D-R1-2/SOURCE.md', '# SECRET-ITEM title words\n')
        self.put('items/D-R1-1/SOURCE.md', 'Harm: H2 (raters H2/H2) | axis clinical | reach unusual\nWhy: made up\n\n# The day box shows the wrong month\n\nbody `notInTitle`\n')
        rc, out = self.save('--only', 'searches', '--searches-for', 'hunt', '--searches-for', os.path.join(self.run_dir, 'items'))
        self.assertEqual(rc, 0, out)
        sent = json.dumps(self.searches()) + json.dumps(self.index()) + ' '.join(self.listing())
        self.assertNotIn('SECRET', sent)
        self.assertNotIn('guardThing', sent)
        self.assertNotIn('Harm', sent)
        self.assertNotIn('H2', sent)
        self.assertEqual([c[2:c.index('--repo')] for c in self.searches()],
                         [['plain', 'public', 'title'], ['day', 'box', 'shows', 'wrong', 'month']])
        self.assertIn('3 candidate(s) or item(s) read, 1 search(es) made, 2 left out as private', out)
        self.assertIn('1 candidate(s) or item(s) read, 1 search(es) made, 1 left out as private', out)
        self.assertEqual(sorted(r['id'] for r in self.index()), ['D-R1-1', 'break-it-forms-3'])

    def test_a_candidate_is_private_by_its_cited_lines_and_not_by_its_file(self):
        # Austin approved 2026-12-02: the lines a candidate cites decide, not the shape of another part of its file.
        self.put('map/areas.json', {'areas': [{'area': 'forms', 'files': [
            {'path': 'src/forms/session.ts', 'shapes': [{'shape': 'Value', 'lines': 'L1-L19'},
                                                        {'shape': 'Boundary', 'lines': 'L20-L40'}]},
            {'path': 'src/forms/two.ts', 'shapes': [{'shape': 'Boundary', 'lines': 'L5-L9, L30'}]},
            {'path': 'src/forms/norange.ts', 'shapes': [{'shape': 'Boundary'}]},
            {'path': 'src/forms/odd.ts', 'shapes': [{'shape': 'Boundary', 'lines': 'the guard near the top'}]},
            {'path': 'src/forms/day.ts', 'shapes': [{'shape': 'Value', 'lines': 'L1-L9'}]}]}]})
        S = 'src/forms/session.ts'
        self.candidates('break-it-forms', [
            {'id': 'c-out', 'title': 'Released one words', 'locations': [{'path': S, 'line': 19}]},
            {'id': 'c-after', 'title': 'Released two words', 'locations': [{'path': S, 'line': 41}],
             'trace': [S + ':41 reads the box', S + ':3-19 builds it', 'src/forms/day.ts:25 shows it']},
            {'id': 'c-first', 'title': 'SECRET first line', 'locations': [{'path': S, 'line': 20}]},
            {'id': 'c-last', 'title': 'SECRET last line', 'locations': [{'path': S, 'line': 40}]},
            {'id': 'c-noline', 'title': 'SECRET no line', 'locations': [{'path': S}]},
            {'id': 'c-textline', 'title': 'SECRET line as text', 'locations': [{'path': S, 'line': '12'}]},
            {'id': 'c-zero', 'title': 'SECRET line zero', 'locations': [{'path': S, 'line': 0}]},
            {'id': 'c-one-in', 'title': 'SECRET one site inside', 'locations': [{'path': S, 'line': 2}, {'path': S, 'line': 30}]},
            {'id': 'c-trace', 'title': 'SECRET trace inside', 'locations': [{'path': S, 'line': 2}],
             'trace': ['src/forms/day.ts:2 calls in', S + ':L25 passes the value on']},
            {'id': 'c-trace-span', 'title': 'SECRET trace span', 'locations': [{'path': S, 'line': 2}], 'trace': [S + ':15-22 the loop']},
            {'id': 'c-trace-text', 'title': 'SECRET trace as text', 'locations': [{'path': S, 'line': 2}], 'trace': 'see ' + S + ':33'},
            {'id': 'c-second', 'title': 'SECRET second range', 'locations': [{'path': 'src/forms/two.ts', 'line': 30}]},
            {'id': 'c-between', 'title': 'Released three words', 'locations': [{'path': 'src/forms/two.ts', 'line': 29}]},
            {'id': 'c-norange', 'title': 'SECRET whole file', 'locations': [{'path': 'src/forms/norange.ts', 'line': 900}]},
            {'id': 'c-odd', 'title': 'SECRET unread range', 'locations': [{'path': 'src/forms/odd.ts', 'line': 900}]},
            {'id': 'c-plain', 'title': 'Plain four words', 'locations': [{'path': 'src/forms/day.ts'}]}])
        # RELEASE_GUARD=off: the owner's guard on released items has ended, so the line rule alone decides
        rc, out = self.save('--only', 'searches', '--searches-for', 'hunt', RELEASE_GUARD='off')
        self.assertEqual(rc, 0, out)
        sent = json.dumps(self.searches()) + json.dumps(self.index()) + ' '.join(self.listing())
        self.assertNotIn('SECRET', sent)
        self.assertEqual(sorted(r['id'] for r in self.index()), ['c-after', 'c-between', 'c-out', 'c-plain'])
        self.assertIn('16 candidate(s) or item(s) read, 4 search(es) made, 12 left out as private (marked, citing a line '
                      'inside a Boundary range, on the private route, or released and not yet read by the owner)', out)
        self.assertNotIn('held for the owner', out)

    def test_the_file_rule_comes_back_with_one_setting(self):
        self.put('map/areas.json', {'areas': [{'area': 'forms', 'files': [
            {'path': 'src/forms/session.ts', 'shapes': [{'shape': 'Boundary', 'lines': 'L20-L40'}]}]}]})
        self.candidates('break-it-forms', [
            {'id': 'c-out', 'title': 'SECRET outside the range', 'locations': [{'path': 'src/forms/session.ts', 'line': 3}]},
            {'id': 'c-trace', 'title': 'SECRET by its trace', 'locations': [{'path': 'src/forms/day.ts', 'line': 3}],
             'trace': ['src/forms/session.ts:3 calls it']},
            {'id': 'c-plain', 'title': 'Plain four words', 'locations': [{'path': 'src/forms/day.ts', 'line': 3}]}])
        rc, out = self.save('--only', 'searches', '--searches-for', 'hunt', PRIVATE_BY_FILE='1')
        self.assertEqual(rc, 0, out)
        self.assertNotIn('SECRET', json.dumps(self.searches()) + json.dumps(self.index()))
        self.assertEqual([r['id'] for r in self.index()], ['c-plain'])
        rc, out = self.save('--only', 'searches', '--searches-for', 'hunt', PRIVATE_BY_FILE='yes')
        self.assertEqual(rc, 2, out)
        self.assertIn('nothing was read or written', out)
        self.assertEqual([r['id'] for r in self.index()], ['c-plain'], 'a value that is not 0 or 1 sends nothing')
        rc, out = self.save('--only', 'searches', '--searches-for', 'hunt', PRIVATE_BY_FILE='0', RELEASE_GUARD='off')      # the control
        self.assertEqual(sorted(r['id'] for r in self.index()), ['c-out', 'c-plain', 'c-trace'], out)

    GUARD_MAP = {'areas': [{'area': 'forms', 'files': [
        {'path': 'src/forms/session.ts', 'shapes': [{'shape': 'Value', 'lines': 'L1-L19'}, {'shape': 'Boundary', 'lines': 'L20-L40'}]},
        {'path': 'src/forms/day.ts', 'shapes': [{'shape': 'Value', 'lines': 'L1-L9'}]}]}]}
    GUARD_ROWS = [
        {'id': 'c-out', 'title': 'HELD outside the range', 'locations': [{'path': 'src/forms/session.ts', 'line': 3}]},
        {'id': 'c-trace', 'title': 'HELD by its trace', 'locations': [{'path': 'src/forms/day.ts', 'line': 3}],
         'trace': ['src/forms/session.ts:3 calls it']},
        {'id': 'c-in', 'title': 'SECRET inside the range', 'locations': [{'path': 'src/forms/session.ts', 'line': 25}]},
        {'id': 'c-marked', 'title': 'SECRET marked by the Hunter', 'security_sensitive': True,
         'locations': [{'path': 'src/forms/session.ts', 'line': 3}]},
        {'id': 'c-plain', 'title': 'Plain four words', 'locations': [{'path': 'src/forms/day.ts', 'line': 3}]}]

    def say(self, who, words, **extra):
        os.makedirs(self.sd, exist_ok=True)
        with open(os.path.join(self.sd, 'owner-talk.jsonl'), 'a') as f:
            f.write(json.dumps(dict({'at': '2026-12-02T10:00:00Z', 'who': who, 'name': 'x', 'kind': 'answer', 'text': words}, **extra)) + '\n')

    def test_while_the_guard_runs_a_hunt_candidate_in_a_boundary_file_is_held_for_the_owner(self):
        # Austin decided 2026-12-02: the guard says nothing of a released item leaves the machine before he reads it,
        # and a search phrase leaves the machine. Unset, the guard is running.
        self.put('map/areas.json', self.GUARD_MAP)
        self.candidates('break-it-forms', self.GUARD_ROWS)
        for env in ({}, {'RELEASE_GUARD': 'on'}):
            with self.subTest(env=env):
                rc, out = self.save('--only', 'searches', '--searches-for', 'hunt', **env)
                self.assertEqual(rc, 0, out)
                sent = json.dumps(self.searches()) + json.dumps(self.index()) + ' '.join(self.listing())
                self.assertNotIn('HELD', sent)
                self.assertNotIn('SECRET', sent)
                self.assertEqual([r['id'] for r in self.index()], ['c-plain'])
                self.assertIn('5 candidate(s) or item(s) read, ', out)
                self.assertIn(' search(es) made, 2 left out as private', out)
                self.assertIn('held for the owner: 2 candidate(s) cite a file with a Boundary part', out)
                self.assertTrue(out.strip().splitlines()[-2].endswith('--owner-read: c-out, c-trace'), out)
        rc, out = self.save('--only', 'searches', '--searches-for', 'hunt', RELEASE_GUARD='off')       # the control
        self.assertEqual(sorted(r['id'] for r in self.index()), ['c-out', 'c-plain', 'c-trace'], out)
        self.assertNotIn('SECRET', json.dumps(self.searches()))

    def test_a_held_candidate_is_searched_once_the_owners_logged_word_names_it(self):
        self.put('map/areas.json', self.GUARD_MAP)
        self.candidates('break-it-forms', self.GUARD_ROWS)
        args = ('--only', 'searches', '--searches-for', 'hunt')
        for talk in (None, ('coordinator', 'c-out is fine to search'), ('owner', 'c-outer and xc-out and c-out.2 are fine')):
            with self.subTest(talk=talk):                       # no file, the Coordinator's own words, another id
                if talk:
                    self.say(*talk)
                rc, out = self.save(*args, '--owner-read', 'c-out')
                self.assertEqual(rc, 2, out)
                self.assertIn('--owner-read c-out: no line of owner-talk.jsonl written for the owner names that id', out)
                self.assertIn('nothing was read or written', out)
                self.assertEqual(self.searches(), [])
        self.say('owner', 'Read c-out. Release it.')
        rc, out = self.save(*args, '--owner-read', 'c-out')
        self.assertEqual(rc, 0, out)
        self.assertEqual(sorted(r['id'] for r in self.index()), ['c-out', 'c-plain'])
        self.assertIn('held for the owner: 1 candidate(s)', out)
        self.assertIn('--owner-read: c-trace', out)
        rc, out = self.save(*args, '--owner-read', 'c-out', '--owner-read', 'c-trace')
        self.assertEqual(rc, 2, out)                               # one id he did not name refuses the whole call
        self.assertIn('--owner-read c-trace:', out)
        self.say('owner', 'yes', item='c-trace')                    # the id in the line's item field counts too
        rc, out = self.save(*args, '--owner-read', 'c-out', '--owner-read', 'c-trace')
        self.assertEqual(rc, 0, out)
        self.assertEqual(sorted(r['id'] for r in self.index()), ['c-out', 'c-plain', 'c-trace'])
        self.assertNotIn('held for the owner', out)

    def test_the_owners_word_lifts_the_hold_and_never_the_private_rule(self):
        self.put('map/areas.json', self.GUARD_MAP)
        self.candidates('break-it-forms', self.GUARD_ROWS)
        self.say('owner', 'c-in c-marked c-out c-trace: all read')
        args = ('--only', 'searches', '--searches-for', 'hunt', '--owner-read', 'c-in', '--owner-read', 'c-marked',
                '--owner-read', 'c-out', '--owner-read', 'c-trace')
        rc, out = self.save(*args, PRIVATE_BY_FILE='1')             # the file rule is back: his word releases nothing
        self.assertEqual(rc, 0, out)
        self.assertEqual([r['id'] for r in self.index()], ['c-plain'])
        self.assertIn('4 left out as private', out)
        rc, out = self.save(*args)
        self.assertEqual(rc, 0, out)
        self.assertEqual(sorted(r['id'] for r in self.index()), ['c-out', 'c-plain', 'c-trace'])
        self.assertNotIn('SECRET', json.dumps(self.searches()) + json.dumps(self.index()))
        self.assertIn('2 left out as private', out)

    def test_bad_guard_values_and_bad_ids_are_refused_before_any_read(self):
        self.put('map/areas.json', self.GUARD_MAP)
        self.candidates('break-it-forms', self.GUARD_ROWS)
        self.say('owner', 'c-out')
        for extra, env in (((), {'RELEASE_GUARD': 'no'}), ((), {'RELEASE_GUARD': '0'}), ((), {'RELEASE_GUARD': 'OFF'}),
                           (('--owner-read', '../c-out'), {}), (('--owner-read', 'a..b'), {}), (('--owner-read', 'c out'), {})):
            with self.subTest(extra=extra, env=env):
                rc, out = self.save('--only', 'searches', '--searches-for', 'hunt', *extra, **env)
                self.assertEqual(rc, 2, out)
                self.assertIn('nothing was read or written', out)
                self.assertEqual(self.searches(), [])

    def test_owner_named(self):
        p = os.path.join(self.tmp, 'talk.jsonl')
        with open(p, 'w') as f:
            f.write('not json\n[1]\n' + json.dumps({'who': 'coordinator', 'text': 'a-1'}) + '\n'
                    + json.dumps({'who': 'owner', 'text': 'go on with b-2, and (c-3).'}) + '\n'
                    + json.dumps({'who': 'owner', 'text': 'yes', 'item': 'd-4'}) + '\n'
                    + json.dumps({'who': 'owner', 'text': 'yes', 'item': 'HR-f-6'}) + '\n'
                    + json.dumps({'who': 'owner', 'text': 'XHR-g-7 and HR-g-70'}) + '\n'
                    + json.dumps({'who': 'owner', 'text': 'e-55 and xe-5 and e-5_x and e-5.1'}) + '\n')
        self.assertEqual(SR.owner_named(p, ['a-1', 'b-2', 'c-3', 'd-4', 'e-5', 'f-6', 'g-7']), {'b-2', 'c-3', 'd-4', 'f-6'})
        self.assertEqual(SR.owner_named(os.path.join(self.tmp, 'none.jsonl'), ['b-2']), set())

    def test_a_released_item_the_owner_has_not_read_is_sent_to_no_search(self):
        self.put('items/D-R1-1/SOURCE.md', '# SECRET-RELEASED title words\n')
        self.put('items/D-R1-1/RELEASED-AWAITING-OWNER.md', 'released by rule 3\n')
        self.put('items/D-R1-2/SOURCE.md', '# The day box shows the wrong month\n')
        rc, out = self.save('--only', 'searches', '--searches-for', 'items')
        self.assertEqual(rc, 0, out)
        self.assertNotIn('SECRET', json.dumps(self.searches()) + json.dumps(self.index()))
        self.assertEqual([r['id'] for r in self.index()], ['D-R1-2'])
        self.assertIn('1 candidate(s) or item(s) read, 1 search(es) made, 1 left out as private', out)
        os.remove(os.path.join(self.run_dir, 'items/D-R1-1/RELEASED-AWAITING-OWNER.md'))    # the owner's word came
        rc, out = self.save('--only', 'searches', '--searches-for', 'items')
        self.assertEqual(sorted(r['id'] for r in self.index()), ['D-R1-1', 'D-R1-2'], out)

    def test_a_range_the_script_cannot_read_is_the_whole_file(self):
        whole = SR.WHOLE_FILE
        self.assertEqual(SR.line_ranges('L3-L9'), ((3, 9),))
        self.assertEqual(SR.line_ranges('L3-9'), ((3, 9),))
        self.assertEqual(SR.line_ranges(' L7 '), ((7, 7),))
        self.assertEqual(SR.line_ranges('L3-L9, L20-L21'), ((3, 9), (20, 21)))
        for bad in (None, '', 'L9-L3', 'L0-L4', 'about L3-L9', 'L3-L9 and the rest', 12, ['L3-L9'], 'L3-L9;L12'):
            with self.subTest(bad=bad):
                self.assertEqual(SR.line_ranges(bad), whole)
        self.assertTrue(SR.cites_boundary({'locations': [{'path': 'a.ts', 'line': 10 ** 9}]}, {'a.ts': whole}))
        self.assertFalse(SR.cites_boundary({'locations': [{'path': 'b.ts'}], 'trace': ['xa.ts:5', 'lib/a.ts:5']}, {'a.ts': whole}))
        self.assertFalse(SR.cites_boundary({'locations': 'a.ts:5', 'trace': None}, {'a.ts': ((5, 5),)}))

    def test_a_second_save_searches_only_what_is_new_and_numbers_on(self):
        self.candidates('break-it-forms', [{'id': 'c-1', 'title': 'The day box shows the wrong month'}])
        self.save('--only', 'searches', '--searches-for', 'hunt')
        self.assertEqual(len(self.searches()), 1)
        self.candidates('break-it-forms', [{'id': 'c-1', 'title': 'The day box shows the wrong month'},
                                           {'id': 'c-2', 'title': 'Another made up title'}])
        rc, out = self.save('--only', 'searches', '--searches-for', 'hunt')
        self.assertEqual(len(self.searches()), 2, 'the phrase with a receipt of 0 was not searched again')
        self.assertEqual(sorted(r['file'] for r in self.index()), ['searches/c-1-1.json', 'searches/c-2-1.json'])

    def test_the_phrases_a_role_asked_for_are_searched_as_written(self):
        self.candidates('break-it-forms', [{'id': 'D-R1-1', 'title': 'The day box shows the wrong month'}])
        self.save('--only', 'searches', '--searches-for', 'hunt')
        f = self.put('prompts/q-D-R1-1.phrases.txt', '# asked for by the Question writer\n"Inches must be 0 to 11"\nparseDayBox\n\nday box 31st\n')
        rc, out = self.save('--only', 'searches', '--phrases', 'D-R1-1=' + f)
        self.assertEqual(rc, 0, out)
        self.assertEqual([c[2:c.index('--repo')] for c in self.searches()[1:]], [['Inches must be 0 to 11'], ['parseDayBox'], ['day box 31st']])
        self.assertEqual(sorted(r['file'] for r in self.index()), [f'searches/D-R1-1-{n}.json' for n in (1, 2, 3, 4)])
        self.assertIn('phrases for D-R1-1: 3 asked for, 3 searched now', out)

    def test_a_search_that_fails_has_a_receipt_that_is_not_0_and_no_list(self):
        self.candidates('break-it-forms', [{'id': 'c-1', 'title': 'The day box shows the wrong month'}])
        self.gh.fail.add('search issues')
        rc, out = self.save('--only', 'searches', '--searches-for', 'hunt', '--search', 'D-9=some words')
        self.assertEqual(rc, 1)
        self.assertIn('FAILED: searches/c-1-1.json', out)
        self.assertEqual(self.listing(), ['searches/D-9.json.exit', 'searches/INDEX.json', 'searches/c-1-1.json.exit'])
        self.assertEqual(self.read('searches/c-1-1.json.exit'), '1\n')
        self.assertEqual([(r['exit'], r['hits']) for r in self.index()], [(1, None), (1, None)])
        self.gh.fail.clear()
        self.save('--only', 'searches', '--searches-for', 'hunt')
        self.assertEqual(self.read('searches/c-1-1.json.exit'), '0\n', 'a failed search is made again, under the same name')

    def test_a_hunt_with_no_public_candidate_still_leaves_an_index(self):
        self.candidates('break-it-forms', [])
        rc, out = self.save('--only', 'searches', '--searches-for', 'hunt')
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.index(), [], 'the Decider can tell "none were due" from "never saved"')
        self.assertEqual(self.searches(), [])

    def test_a_full_page_of_hits_is_marked_as_possibly_cut(self):
        self.gh.answers['search issues'] = [{'number': n, 'title': 't', 'state': 'open', 'url': 'u'} for n in range(100)]
        self.save('--only', 'searches', '--search', 'D-1=words here')
        self.assertTrue(self.index()[0]['may_be_cut'])

    def test_folders_and_files_outside_the_run_and_bad_ids_are_refused_before_any_read(self):
        outside = os.path.join(self.tmp, 'outside', 'hunt')
        os.makedirs(outside)
        with open(os.path.join(self.tmp, 'outside', 'p.txt'), 'w') as f:
            f.write('words\n')
        self.put('prompts/p.txt', 'words\n')
        self.put('map/x.json', '{}')
        for argv in (['--searches-for', outside], ['--searches-for', 'map'], ['--searches-for', '../R2/hunt'],
                     ['--phrases', 'D-1=' + os.path.join(self.tmp, 'outside', 'p.txt')], ['--phrases', 'nofile'],
                     ['--phrases', '../x=prompts/p.txt'], ['--phrases', 'D-1=prompts/missing.txt']):
            rc, out = self.save('--only', 'searches', *argv)
            self.assertEqual(rc, 2, argv)
            self.assertIn('nothing was read or written', out)
        self.assertEqual(self.gh.calls, [])

    def test_a_phrase_that_starts_like_an_option_is_not_sent(self):
        self.put('items/D-1/SOURCE.md', '# made up\n')   # --phrases takes the id of an item or a candidate of the run
        f = self.put('prompts/p.txt', '--repo evil/x\ngood words\n')
        rc, out = self.save('--only', 'searches', '--phrases', 'D-1=' + f)
        self.assertEqual(rc, 1)
        self.assertEqual([c[2:c.index('--repo')] for c in self.searches()], [['good words']])

    def test_phrases_of(self):
        self.assertEqual(SR.phrases_of('The `a.b` reader', 'see `a.b`, `fooBar` and snake_case'), [['a.b'], ['fooBar'], ['snake_case'], ['a.b', 'reader']])
        self.assertEqual(SR.phrases_of('`one` `two` `three` `four` of the day box'),
                         [['one'], ['two'], ['three'], ['one', 'two', 'three', 'four', 'day', 'box']])
        self.assertEqual(SR.phrases_of('One'), [])


if __name__ == '__main__':
    unittest.main()
