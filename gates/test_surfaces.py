#!/usr/bin/env python3
"""Tests for surfaces.py (2026-12-01). Synthetic strings for the pure parts; a small git repository in the system temp
folder for the argument and STATE.json sources. Run: python3 -m unittest test_surfaces"""
import hermetic  # noqa: F401  (first: the commands these tests start read no loop.env; see hermetic.py)
import contextlib, io, json, os, subprocess as sp, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import surfaces as S  # noqa: E402


class Universal(unittest.TestCase):
    def test_marks_universal_words(self):
        for s in ('accepts any punctuation', 'Every row is kept', 'it cannot swallow a word',
                  "it can't drop a row", 'no value is lost', 'only the first value', 'same as on main'):
            self.assertEqual(S.mark(s), '[U] ', s)

    def test_leaves_plain_lines_alone(self):
        for s in ('keeps the first value', 'anyone may call it', 'knowledge base', 'company name', 'nobody'):
            self.assertEqual(S.mark(s), '', s)


class TestTitles(unittest.TestCase):
    def titles(self, line):
        return [m.group(2) for m in S.TITLE_CALL.finditer(line)]

    def test_describe_it_and_test(self):
        self.assertEqual(self.titles("describe('parser', () => {"), ['parser'])
        self.assertEqual(self.titles('  it("keeps the first value", () => {'), ['keeps the first value'])
        self.assertEqual(self.titles('test(`refuses an empty name`, async () => {'), ['refuses an empty name'])

    def test_each_form_and_inner_quotes(self):
        self.assertEqual(self.titles("it.each([1, 2])('takes %s', (n) => {"), ['takes %s'])
        self.assertEqual(self.titles('it("says \'no\' once", () => {'), ["says 'no' once"])

    def test_not_a_title(self):
        self.assertEqual(self.titles('const split = (s) => s;'), [])
        self.assertEqual(self.titles('expect(fit("x")).toBe(1);'), [])


class Comments(unittest.TestCase):
    def comment(self, line):
        c = S.comment_text(line)
        return c.strip() if c is not None else None

    def test_comment_forms(self):
        self.assertEqual(self.comment('  // keeps every row'), 'keeps every row')
        self.assertEqual(self.comment('/** Header: why this test */'), 'Header: why this test */')
        self.assertEqual(self.comment('   * a block comment line'), 'a block comment line')

    def test_not_comments(self):
        self.assertIsNone(self.comment('const a = 1; // trailing'))
        self.assertIsNone(self.comment('  */'))
        self.assertEqual(self.comment('//'), '')


class DiffAndBody(unittest.TestCase):
    DIFF = ('diff --git a/app/x.test.ts b/app/x.test.ts\n--- a/app/x.test.ts\n+++ b/app/x.test.ts\n'
            '@@ -0,0 +4,3 @@\n+// refuses any glued name\n+describe("glue", () => {\n+  const a = 1;\n'
            '--- a/app/x.ts\n+++ b/app/x.ts\n@@ -1 +9 @@\n+// only spaces count\n'
            '--- a/docs/user-stories.md\n+++ b/docs/user-stories.md\n@@ -2,0 +3 @@\n+- AC2: keeps all rows\n'
            '--- a/old.ts\n+++ /dev/null\n@@ -1 +0,0 @@\n-// gone\n')

    def test_diff_rows(self):
        self.assertEqual(S.diff_rows(self.DIFF), [
            ('test comment', 'app/x.test.ts:4', 'refuses any glued name'),
            ('test title', 'app/x.test.ts:5', 'glue'),
            ('code comment', 'app/x.ts:9', 'only spaces count'),
            ('story line', 'docs/user-stories.md:3', '- AC2: keeps all rows'),
        ])

    def test_body_rows_skip_hidden_and_table_rules(self):
        body = '## Summary\nFixes the parser.\n<!-- generated -->\n|---|---|\n```\n```\n\n## Limits\nNone known.\n'
        self.assertEqual(S.body_rows(body), [
            ('PR body', 'pr-body.md:2 (Summary)', 'Fixes the parser.'),
            ('PR body', 'pr-body.md:9 (Limits)', 'None known.'),
        ])


def texts(body):
    return [r[2] for r in S.body_rows(body)]


class BodyLinesGitHubShows(unittest.TestCase):
    """body_rows lists the lines of a PR body that GitHub shows (2026-12-04). surfaces.py:110 at 5d8d778: "Every
    visible line of a PR body, with its section heading." A line names the section only when GitHub shows it as a
    heading (up to 3 spaces, one to six '#', then a space or the end), outside a code block."""
    def test_a_line_that_starts_with_an_issue_number_is_listed(self):
        self.assertIn('#2262 showed the same overflow on every screen.',
                      texts('## Why\n#2262 showed the same overflow on every screen.\nPlain line.\n'))

    def test_a_line_that_starts_with_an_issue_number_does_not_become_the_section(self):
        rows = S.body_rows('## Why\n#2262 showed the same overflow.\nPlain line.\n')
        self.assertEqual([r[1] for r in rows if r[2] == 'Plain line.'], ['pr-body.md:3 (Why)'])

    def test_hash_lines_github_does_not_show_as_headings_are_listed(self):
        for line in ('#2262', '#hashtag', '####### seven', '    # indented four spaces', '\t# after a tab'):
            with self.subTest(line=line):
                self.assertEqual(texts(f'## Why\n{line}\n'), [line.strip()])

    def test_a_hash_line_inside_a_code_block_is_listed(self):
        self.assertIn('# run this before the test', texts('## How\n```sh\n# run this before the test\nmake x\n```\n'))

    def test_every_line_inside_each_kind_of_block_is_listed_and_the_heading_after_it_names_the_section(self):
        for body, inside in (
                ('```sh\n# run\n## not a heading\n```\n', ['# run', '## not a heading']),
                ('~~~\n# run\n```\n~~~\n', ['# run', '```']),
                ('````\n```\n# run\n```\n````\n', ['```', '# run', '```']),
                ('- ```sh\n  # run\n  ```\n', ['# run']),
                ('1. Run:\n\n   ```sh\n   # run\n   ```\n', ['1. Run:', '# run']),
                ('> ```sh\n> # run\n> ```\n', ['> # run'])):
            with self.subTest(body=body):
                rows = S.body_rows(f'## How\n{body}\n## Limits\nNone.\n')
                self.assertEqual([r[2] for r in rows], inside + ['None.'])
                self.assertTrue(rows[-1][1].endswith('(Limits)'), rows)

    def test_a_block_never_closed_runs_to_the_end_and_every_line_in_it_is_listed(self):
        self.assertEqual(texts('## How\n```\n# run\n\n## Limits\nNone.\n'), ['# run', '## Limits', 'None.'])

    def test_text_after_an_html_comment_on_the_same_line_is_listed(self):
        self.assertTrue(any('This sentence is visible on GitHub.' in t
                            for t in texts('## Why\n<!-- note --> This sentence is visible on GitHub.\n')))

    def test_a_line_with_text_beside_its_comments_is_listed_as_written(self):
        for line in ('A <!-- hidden --> B <!-- also -->', '<!-- a --> shown <!-- open', '- `<!-- shown as code -->`'):
            with self.subTest(line=line):
                self.assertEqual(texts(f'## Why\n{line}\n'), [line])

    def test_a_fence_line_inside_a_comment_over_several_lines_opens_no_block(self):
        rows = S.body_rows('## Why\n<!--\n```\n-->\n## Limits\nNone.\n')
        self.assertEqual(rows[-1], ('PR body', 'pr-body.md:6 (Limits)', 'None.'))

    def test_control_a_heading_is_not_listed_and_names_the_section(self):
        rows = S.body_rows('## Why\nPlain line.\n')
        self.assertEqual(rows, [('PR body', 'pr-body.md:2 (Why)', 'Plain line.')])
        for heading in ('# Why', '###### Why', '   ## Why', '##'):
            with self.subTest(heading=heading):
                self.assertEqual(texts(f'{heading}\nPlain line.\n'), ['Plain line.'])

    def test_control_a_line_that_is_only_a_comment_is_not_listed(self):
        self.assertEqual(texts('## Why\n<!-- generated block -->\nPlain line.\n'), ['Plain line.'])

    def test_a_line_of_inline_code_with_three_backticks_is_listed_and_opens_no_block(self):
        self.assertEqual(texts('## Why\n```x``` here\n## Limits\nNone.\n'), ['```x``` here', 'None.'])


class Render(unittest.TestCase):
    def test_render_groups_marks_and_counts(self):
        rows = [('PR title', 'pr-title.txt', 'Keep every row'), ('commit subject', 'abc1234', 'fix parser'),
                ('commit subject', 'def5678', 'add test')]
        text = S.render(rows, ['app/backup.test.ts'])
        self.assertTrue(text.startswith('# Shipped surfaces (surfaces.py)\n'))
        self.assertIn('## PR title\n\n- [U] `pr-title.txt`: Keep every row\n', text)
        self.assertEqual(text.count('## commit subject'), 1)
        self.assertIn('- [U] `abc1234`: fix parser', text)
        self.assertIn('## WARN: test files git ignores (they are not in the commit)\n\n- app/backup.test.ts', text)
        self.assertTrue(text.endswith('3 surface lines, 3 marked [U] (1 with a universal word), 1 ignored test files.\n'))

    def test_render_without_ignored_files(self):
        text = S.render([], [])
        self.assertNotIn('WARN', text)
        self.assertTrue(text.endswith('0 surface lines, 0 marked [U] (0 with a universal word), 0 ignored test files.\n'))


class TitleAndSubjectsMarked(unittest.TestCase):
    """The PR title and each commit subject are marked [U] whatever their words (Coach trial R20261204-1, 1). Why: 3
    of the 9 blocking findings of that run sat on a title or commit subject that held no universal word, so the
    claim-property rule (agents/fixer.md, "Claim properties") never reached them."""
    ROWS = [('PR title', 'pr-title.txt', 'Fix the parser'), ('commit subject', 'abc1234', 'fix parser'),
            ('commit subject', 'def5678', 'add test'), ('code comment', 'app/x.ts:3', 'keeps the first value'),
            ('PR body', 'pr-body.md:2 (Summary)', 'Keeps the first value.')]

    def test_title_and_each_subject_are_marked_and_other_plain_lines_are_not(self):
        text = S.render(self.ROWS, [])
        for line in ('- [U] `pr-title.txt`: Fix the parser', '- [U] `abc1234`: fix parser', '- [U] `def5678`: add test',
                     '- `app/x.ts:3`: keeps the first value', '- `pr-body.md:2 (Summary)`: Keeps the first value.'):
            self.assertIn(line + '\n', text)
        self.assertTrue(text.endswith('5 surface lines, 3 marked [U] (0 with a universal word), 0 ignored test files.\n'), text)

    def test_since_marks_a_new_title_and_subject_too(self):
        text = S.render_since(self.ROWS[:2], [], 'surfaces-round1.md')
        self.assertIn('- [U] `pr-title.txt`: Fix the parser\n', text)
        self.assertIn('- [U] `abc1234`: fix parser\n', text)

    def test_a_saved_list_with_the_marks_reads_back(self):
        self.assertEqual(S.saved_rows(S.render(self.ROWS, [])), self.ROWS)


class Since(unittest.TestCase):
    """--since: only what changed since a saved list (2026-12-02, dry run R20261202-1)."""
    ROWS = [('PR title', 'pr-title.txt', 'Keep every row'), ('commit subject', 'abc1234', 'fix parser'),
            ('test title', 'app/x.test.ts:5', 'control: ends the day'), ('PR body', 'pr-body.md:4 (Limits)', 'None.')]

    def test_saved_rows_read_back_what_render_wrote(self):
        self.assertEqual(S.saved_rows(S.render(self.ROWS, ['app/ignored.test.ts'])), self.ROWS)

    def test_where_with_a_backtick_in_the_section(self):
        rows = [('PR body', 'pr-body.md:3 (`x` limits)', 'a `code` word')]
        self.assertEqual(S.saved_rows(S.render(rows, [])), rows)

    def test_moved_lines_are_the_same_and_changed_lines_are_new(self):
        now = [('PR title', 'pr-title.txt', 'Keep every row'), ('commit subject', 'abc1234', 'fix parser'),
               ('commit subject', 'fed4321', 'the control row checks the next day'),
               ('test title', 'app/x.test.ts:9', 'control: ends the day, and the next day runs'),
               ('PR body', 'pr-body.md:7 (Limits)', 'None.')]
        new, removed = S.since(now, self.ROWS)
        self.assertEqual(new, [now[2], now[3]])
        self.assertEqual(removed, [self.ROWS[2]])

    def test_same_text_on_another_surface_is_new(self):
        new, removed = S.since([('PR body', 'pr-body.md:1 ()', 'fix parser')], [('commit subject', 'a', 'fix parser')])
        self.assertEqual(len(new), 1); self.assertEqual(len(removed), 1)

    def test_render_since(self):
        text = S.render_since([('test title', 'app/x.test.ts:9', 'never stops')], [('PR body', 'pr-body.md:2 ()', 'old')],
                              'surfaces-round1.md')
        self.assertTrue(text.startswith('# Surfaces changed or added since surfaces-round1.md'))
        self.assertIn('## test title\n\n- [U] `app/x.test.ts:9`: never stops', text)
        self.assertIn('## Removed since (not a surface any more)\n\n- PR body, `pr-body.md:2 ()`: old', text)
        self.assertTrue(text.endswith('1 changed or added surface lines, 1 removed.\n'))
        self.assertTrue(S.render_since([], [], 'x').endswith('0 changed or added surface lines, 0 removed.\n'))


class Arguments(unittest.TestCase):
    def test_folder_outside_allowed_roots_is_refused(self):
        with self.assertRaises(SystemExit) as cm:
            S.main(['/'])
        self.assertIn('outside the allowed folders', str(cm.exception.code))


def git(cwd, *a):
    return sp.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', *a], cwd=cwd, check=True,
                  capture_output=True, text=True).stdout.strip()


def write(p, t):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w') as f:
        f.write(t)


class Sources(unittest.TestCase):
    """Where the worktree, base, head, title and body come from: STATE.json by default, the command line when given."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()            # the system temp folder is an allowed root
        self.addCleanup(self.tmp.cleanup)
        t = self.t = os.path.realpath(self.tmp.name)
        self.wt, self.folder = f'{t}/wt', f'{t}/item'
        os.makedirs(self.wt); os.makedirs(self.folder)
        git(self.wt, 'init', '-q', '-b', 'main')
        write(f'{self.wt}/app/x.ts', 'export const a = 1;\n')
        git(self.wt, 'add', '.'); git(self.wt, 'commit', '-q', '-m', 'base'); self.base = git(self.wt, 'rev-parse', 'HEAD')
        write(f'{self.wt}/app/x.ts', '// keeps every row\nexport const a = 2;\n')
        git(self.wt, 'commit', '-q', '-am', 'fix: keep the first value'); self.mid = git(self.wt, 'rev-parse', 'HEAD')
        write(f'{self.wt}/app/x.test.ts', "it('never drops a row', () => {});\n")
        git(self.wt, 'add', '.'); git(self.wt, 'commit', '-q', '-m', 'test: rows'); self.head = git(self.wt, 'rev-parse', 'HEAD')
        write(f'{t}/title.txt', 'Keep the first value\n'); write(f'{t}/body.md', '## Summary\nOnly spaces count.\n')

    def out(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            S.main(list(argv))
        return buf.getvalue()

    def refused(self, *argv):
        with self.assertRaises(SystemExit) as cm, contextlib.redirect_stdout(io.StringIO()):
            S.main(list(argv))
        return str(cm.exception.code)

    def test_runs_from_arguments_before_state_json_exists(self):
        text = self.out('--worktree', self.wt, '--base', self.base, '--title-file', f'{self.t}/title.txt',
                        '--body-file', f'{self.t}/body.md')
        self.assertIn('- [U] `title.txt`: Keep the first value', text)
        self.assertIn(f'- [U] `{self.mid[:7]}`: fix: keep the first value', text)
        self.assertIn('- [U] `app/x.ts:1`: keeps every row', text)
        self.assertIn('- [U] `app/x.test.ts:1`: never drops a row', text)
        self.assertIn('- [U] `body.md:2 (Summary)`: Only spaces count.', text)
        self.assertTrue(text.endswith('6 surface lines, 6 marked [U] (3 with a universal word), 0 ignored test files.\n'), text)

    def test_folder_without_state_json_takes_its_title_and_body(self):
        write(f'{self.folder}/pr-title.txt', 'Folder title\n')
        text = self.out(self.folder, '--worktree', self.wt, '--base', self.base, '--head', self.mid)
        self.assertIn('- [U] `pr-title.txt`: Folder title', text)
        self.assertNotIn('never drops a row', text, '--head stops at the first commit')
        self.assertIn('keeps every row', text)

    def test_state_json_is_the_default_and_an_argument_replaces_one_value(self):
        write(f'{self.folder}/STATE.json', json.dumps({'worktree': self.wt, 'base': self.base, 'head': self.mid}))
        write(f'{self.folder}/pr-title.txt', 'Folder title\n'); write(f'{self.folder}/pr-body.md', 'Folder body.\n')
        text = self.out(self.folder)
        self.assertIn('- [U] `pr-title.txt`: Folder title', text); self.assertIn('pr-body.md:1 ()`: Folder body.', text)
        self.assertNotIn('never drops a row', text)
        text = self.out(self.folder, '--head', self.head, '--title-file', f'{self.t}/title.txt')
        self.assertIn('never drops a row', text); self.assertIn('- [U] `title.txt`: Keep the first value', text)
        self.assertIn('Folder body.', text)
        out = f'{self.folder}/surfaces.md'
        self.out(self.folder, '--out', out)
        with open(out) as fh:
            self.assertTrue(fh.read().startswith('# Shipped surfaces'))

    def test_missing_sources_are_refused(self):
        self.assertIn('give a fix folder, or --worktree and --base', self.refused('--worktree', self.wt))
        self.assertIn('give a fix folder, or --worktree and --base', self.refused('--base', self.base))
        self.assertIn('give --worktree and --base', self.refused(self.folder))
        self.assertIn('give --worktree and --base', self.refused(self.folder, '--worktree', self.wt))

    def test_every_value_is_checked_where_it_enters(self):
        ok = ('--worktree', self.wt, '--base', self.base)
        for argv, needle in ((('--worktree', '/', '--base', self.base), 'outside the allowed folders'),
                             (('--worktree', self.wt, '--base=--output=x'), 'not a valid base ref'),
                             (('--worktree', self.wt, '--base', 'a..b'), 'not a valid base ref'),
                             (ok + ('--head=-n1',), 'not a valid head ref'),
                             (ok + ('--title-file', '/etc/hosts'), 'outside the allowed folders'),
                             (ok + ('--body-file', '/etc/hosts'), 'outside the allowed folders'),
                             (ok + ('--title-file', f'{self.t}/none.txt'), 'no such file'),
                             (ok + ('--out', '/etc/surfaces.md'), 'outside the allowed folders')):
            with self.subTest(argv=argv[-1]):
                self.assertIn(needle, self.refused(*argv))

    def test_state_json_values_are_still_checked(self):
        write(f'{self.folder}/STATE.json', json.dumps({'worktree': '/', 'base': self.base}))
        self.assertIn('outside the allowed folders', self.refused(self.folder))
        write(f'{self.folder}/STATE.json', json.dumps({'worktree': self.wt, 'base': '--all'}))
        self.assertIn('not a valid base ref', self.refused(self.folder))

    def test_since_lists_what_a_repair_changed(self):
        write(f'{self.folder}/STATE.json', json.dumps({'worktree': self.wt, 'base': self.base, 'head': self.mid}))
        write(f'{self.folder}/pr-title.txt', 'Folder title\n'); write(f'{self.folder}/pr-body.md', '## Limits\nRed from 2027.\n')
        saved = f'{self.folder}/surfaces-round1.md'
        self.out(self.folder, '--out', saved)
        self.assertIn('0 changed or added surface lines, 0 removed.', self.out(self.folder, '--since', saved))
        write(f'{self.folder}/pr-body.md', '## Limits\nRed on 2026-12-31 and from 2027.\n')    # a body-only repair
        text = self.out(self.folder, '--head', self.head, '--since', saved)
        self.assertIn('- [U] `app/x.test.ts:1`: never drops a row', text)
        self.assertIn('`pr-body.md:2 (Limits)`: Red on 2026-12-31 and from 2027.', text)
        self.assertIn(f'- [U] `{self.head[:7]}`: test: rows', text)
        self.assertNotIn('Folder title', text.split('## Removed')[0])
        self.assertIn('- PR body, `pr-body.md:2 (Limits)`: Red from 2027.', text)
        self.assertIn('3 changed or added surface lines, 1 removed.', text)

    def test_since_refuses_a_file_that_is_no_saved_list(self):
        write(f'{self.folder}/STATE.json', json.dumps({'worktree': self.wt, 'base': self.base}))
        write(f'{self.folder}/notes.md', '# Notes\nnothing listed\n')
        self.assertIn('lists no surface line', self.refused(self.folder, '--since', f'{self.folder}/notes.md'))
        self.assertIn('outside the allowed folders', self.refused(self.folder, '--since', '/etc/hosts'))

    def test_a_folder_file_that_links_out_of_the_folder_is_refused(self):
        ok = (self.folder, '--worktree', self.wt, '--base', self.base)
        for name in ('STATE.json', 'pr-title.txt', 'pr-body.md'):
            with self.subTest(name=name):
                os.symlink(f'{self.t}/title.txt', f'{self.folder}/{name}')   # inside an allowed root, outside the folder
                self.assertIn('outside the allowed folders', self.refused(*ok))
                os.remove(f'{self.folder}/{name}')
        self.assertIn('surface lines', self.out(*ok))


SENTENCE = 'No reading is ever lost.'


def committed_rows(case, files, *config):
    """(folder, diff_rows) for one commit that writes `files` ({path: text}) into a new repository in the system temp
    folder, with git's own diff. The folder is removed when the test ends."""
    tmp = tempfile.TemporaryDirectory(prefix='surfaces-diff-')
    case.addCleanup(tmp.cleanup)
    d = os.path.realpath(tmp.name)
    git(d, 'init', '-q')
    for c in config:
        git(d, 'config', *c)
    write(f'{d}/README.md', 'base\n')
    git(d, 'add', '-A'); git(d, 'commit', '-q', '-m', 'base')
    for path, text in files.items():
        os.makedirs(os.path.dirname(f'{d}/{path}'), exist_ok=True)
        with open(f'{d}/{path}', 'w', encoding='utf-8') as f:
            f.write(text)
    git(d, 'add', '-A'); git(d, 'commit', '-q', '-m', 'fix')
    return d, S.diff_rows(git_diff(d))


def git_diff(d, *args):
    """git's own -U0 diff of the last commit, decoded without turning a '\\r' into a line break."""
    return sp.run(['git', *(args or ('diff', '-U0', '--no-color', 'HEAD~1..HEAD', '--'))], cwd=d, check=True,
                  capture_output=True).stdout.decode('utf-8', 'replace')


class DiffPaths(unittest.TestCase):
    """Every added line of every file is read: whatever the file is named, and whatever the line starts with
    (self-run R20261204-2 D-5). The diff is git's own, as surfaces.py asks for it."""
    def listed(self, files, where, *config):
        _, rows = committed_rows(self, files, *config)
        self.assertIn(('code comment', where, SENTENCE), rows, rows)

    def test_a_comment_in_a_file_whose_name_has_a_space_is_listed(self):
        self.listed({'app/my notes.ts': f'// {SENTENCE}\n'}, 'app/my notes.ts:1')

    def test_a_comment_in_a_file_whose_name_is_not_ascii_is_listed(self):
        self.listed({'app/café.ts': f'// {SENTENCE}\n'}, 'app/café.ts:1')
        self.listed({'app/café.ts': f'// {SENTENCE}\n'}, 'app/café.ts:1', ('core.quotePath', 'false'))

    def test_a_comment_in_a_file_whose_name_git_quotes_for_another_reason_is_listed(self):
        for name in ('app/my café.ts', 'app/q"x.ts', 'app/back\\slash.ts', 'app/tab\tx.ts', 'app/日本.swift'):
            with self.subTest(name=name):
                self.listed({name: f'// {SENTENCE}\n'}, f'{name}:1')

    def test_a_comment_after_an_added_line_that_starts_with_two_plus_signs_is_listed(self):
        self.listed({'app/a.js': f'let i = 0;\n++ i;\n// {SENTENCE}\n'}, 'app/a.js:3')
        self.listed({'app/a.js': f'let i = 0;\n++i;\n++ b/x;\n// {SENTENCE}\n'}, 'app/a.js:4')

    def test_a_removed_line_that_starts_with_two_minus_signs_beside_an_added_one_with_two_plus_signs(self):
        d, _ = committed_rows(self, {'app/a.js': 'let i = 0;\n-- i;\n'})
        write(f'{d}/app/a.js', f'let i = 0;\n++ i;\n// {SENTENCE}\n')
        git(d, 'commit', '-q', '-am', 'swap')
        self.assertEqual(S.diff_rows(git_diff(d)), [('code comment', 'app/a.js:3', SENTENCE)])

    def test_a_comment_after_a_line_holding_a_form_feed_or_a_unicode_line_break_is_listed_at_its_line(self):
        for sep in ('\x0c', '\x0b', '\x1c', '\x85', '\u2028', '\u2029', '\r'):
            with self.subTest(sep=repr(sep)):
                self.listed({'app/s.ts': f'const s = "a{sep}b";\n// {SENTENCE}\n'}, 'app/s.ts:2')
        d, _ = committed_rows(self, {'app/s.ts': f'const s = "a\rb";\r\n// {SENTENCE}\r\n'})   # CRLF, read by collect
        rows, _ = S.collect(worktree=d, base=git(d, 'rev-parse', 'HEAD~1'), head='HEAD')
        self.assertIn(('code comment', 'app/s.ts:2', SENTENCE), rows)

    def test_a_comment_in_the_file_after_a_deleted_or_a_binary_file_is_listed(self):
        d, _ = committed_rows(self, {'app/old.ts': '// gone\n', 'app/img.bin': 'a\x00b'})
        os.remove(f'{d}/app/old.ts')
        with open(f'{d}/app/img.bin', 'wb') as f:
            f.write(b'c\x00d')
        write(f'{d}/app/z.ts', f'// {SENTENCE}\n')
        git(d, 'add', '-A'); git(d, 'commit', '-q', '-m', 'more')
        self.assertEqual(S.diff_rows(git_diff(d)), [('code comment', 'app/z.ts:1', SENTENCE)])

    def test_a_diff_git_does_not_write_is_refused_not_read(self):
        head = 'diff --git a/x.ts b/x.ts\n--- a/x.ts\n+++ b/x.ts\n'
        for bad in (head + '@@ garbled @@\n+// x\n',                     # a hunk header it cannot read
                    head + '@@ -0,0 +1,2 @@\n+// x\n',                    # cut short
                    head + '@@ -0,0 +1 @@\n+// x\nstray\n+// y\n',      # an added line outside a hunk
                    head + '@@ -1 +1 @@\nstray\n',                        # a line the counts do not allow
                    'diff --git x.ts x.ts\n--- x.ts\n+++ x.ts\n@@ -0,0 +1 @@\n+// x\n'):   # no b/ prefix
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                S.diff_rows(bad)

    def test_collect_asks_for_the_prefixes_whatever_the_repository_sets(self):
        for setting in (('diff.noprefix', 'true'), ('diff.mnemonicPrefix', 'true'), ('core.quotePath', 'true')):
            with self.subTest(setting=setting):
                d, _ = committed_rows(self, {'app/my café.ts': f'// {SENTENCE}\n'})
                git(d, 'config', *setting)                     # after the plain diff above, before collect's own
                rows, _ = S.collect(worktree=d, base=git(d, 'rev-parse', 'HEAD~1'), head='HEAD')
                self.assertIn(('code comment', 'app/my café.ts:1', SENTENCE), rows)

    def test_control_a_comment_in_a_plain_file_name_is_listed(self):
        self.listed({'app/b.js': f'let i = 0;\n// {SENTENCE}\n'}, 'app/b.js:2')


class PythonCodeComments(unittest.TestCase):
    """A '#' comment (alone or after code) and each docstring line a fix adds to a Python file that is not a test_*.py
    file are listed; a comment after code in a '//' language too (self-run R20261204-2 D-4)."""
    def rows(self, path, text):
        return committed_rows(self, {path: text})[1]

    def texts(self, path, text):
        return [r[2] for r in self.rows(path, text)]

    def test_a_hash_comment_added_to_a_python_file_is_listed(self):
        self.assertEqual(self.rows('gates/fix.py', '# The guard never lets an empty list through.\nX = 1\n'),
                         [('code comment', 'gates/fix.py:1', 'The guard never lets an empty list through.')])

    def test_an_indented_hash_comment_in_a_python_function_is_listed(self):
        self.assertIn('every refusal now fires on any input',
                      self.texts('gates/fix.py', 'def f(xs):\n    # every refusal now fires on any input\n    return xs\n'))

    def test_a_hash_comment_after_code_is_listed_and_a_hash_inside_a_string_is_not(self):
        self.assertEqual(self.texts('a.py', 'x = 1  # never zero\ns = "a # b"\nt = \'c # d\'  # real one\n'
                                            'u = """e # f"""\nv = f"{x} # g"\n'), ['never zero', 'real one'])

    def test_a_one_line_docstring_added_to_a_python_function_is_listed(self):
        self.assertEqual(self.rows('gates/fix.py', 'def f(xs):\n    """Always refuse an empty list."""\n    return xs\n'),
                         [('code comment', 'gates/fix.py:2', 'Always refuse an empty list.')])

    def test_every_line_of_a_docstring_that_spans_lines_is_listed_at_its_own_line(self):
        text = 'def f():\n    """Refuse it.\n\n    Every row is kept.\n    No row is lost."""\n    return 1\n'
        self.assertEqual(self.rows('m.py', text), [('code comment', 'm.py:2', 'Refuse it.'),
                                                   ('code comment', 'm.py:4', 'Every row is kept.'),
                                                   ('code comment', 'm.py:5', 'No row is lost.')])
        text = '"""\nModule text, never empty.\n"""  # and a note\nimport os\n'
        self.assertEqual(self.texts('m.py', text), ['Module text, never empty.', 'and a note'])

    def test_each_quote_and_prefix_form_of_a_docstring_is_listed(self):
        q3 = "'" * 3
        for doc in ("'Single.'", '"Double."', f'{q3}Triple single.{q3}', 'r"""Raw."""', 'u"Unicode."',
                    f'R{q3}Raw.{q3}', '"Ends with a semicolon.";'):
            with self.subTest(doc=doc):
                self.assertEqual(len(self.texts('m.py', f'class C:\n    {doc}\n')), 1)

    def test_a_string_that_is_not_a_statement_by_itself_is_not_listed(self):
        text = ('x = """data, every row"""\nfoo("a message, never shown")\ncall(\n    "an argument, always",\n)\n'
                'y = """\n# not a comment\nmore data\n"""\nz = """a {}""".format(1)\nw = ("text"\n     "more")\n')
        self.assertEqual(self.texts('m.py', text), [])

    def test_a_docstring_on_the_line_of_its_def_async_def_or_class_header_is_listed(self):
        q3 = "'" * 3
        for text, want in (('def f(): """Never empty."""', {1: ['Never empty.']}),
                           ('async def g(x): "Always set."', {1: ['Always set.']}),
                           ('class C: "Always set."', {1: ['Always set.']}),
                           (f'    class D(Base): r{q3}Raw, never empty.{q3}  # and a note',
                            {1: ['Raw, never empty.', 'and a note']}),
                           ('def f(x="a", y={1: 2}) -> "T": "Every row."', {1: ['Every row.']}),
                           ('def f(): """Opens here.\n    Ends here."""', {1: ['Opens here.'], 2: ['Ends here.']}),
                           ('def f(\n    x,\n) -> int: "Never empty."', {3: ['Never empty.']}),
                           ('def f(x): \\\n    "Never empty."', {2: ['Never empty.']}),
                           ('def f() -> lambda: 1: "Never empty."', {1: ['Never empty.']})):
            with self.subTest(text=text):
                self.assertEqual(S.python_notes(text.split('\n')), want)
        self.assertEqual(self.rows('gates/fix.py', 'class C: "Always set."\n'),
                         [('code comment', 'gates/fix.py:1', 'Always set.')])

    def test_control_a_string_after_other_code_on_its_line_or_a_line_joined_to_it_is_not_a_docstring(self):
        for line in ('if x: "never shown"', 'x = 1; "never shown"', 'def f(): return "never shown"',
                     'def f(): x = "never shown"', 'class C: x = 1; "never shown"', 'f = lambda: "never shown"',
                     'd = {"k": "never shown"}', 'define: "never shown"', 'classes: "never shown"',
                     'def f(): "never shown".upper()', 'def f(x=lambda: "never shown"): pass',
                     'x = (\n    1): "never shown"', 'def f(): pass\n"never shown" if x else 1',
                     'def f(): x: "never shown"', 'def f(): g = lambda: "never shown"',
                     'class C: x: "never shown"', 'def f():\n    g = lambda: "never shown"',
                     'assert x, \\\n    "never shown"', 'x = 1 + \\\n    \\\n    "never shown"'):
            with self.subTest(line=line):
                self.assertEqual(S.python_notes(line.split('\n')), {})

    def test_a_line_added_inside_an_older_docstring_or_string_is_read_from_the_whole_file(self):
        d, _ = committed_rows(self, {'m.py': 'def f():\n    """Refuse it.\n\n    Old text.\n    """\n'
                                             'S = """\nold data\n"""\n'})
        write(f'{d}/m.py', 'def f():\n    """Refuse it.\n\n    Every row is kept.\n    """\nS = """\n# data, never a comment\n"""\n')
        git(d, 'commit', '-q', '-am', 'edit')
        rows, _ = S.collect(worktree=d, base=git(d, 'rev-parse', 'HEAD~1'), head='HEAD')
        self.assertIn(('code comment', 'm.py:4', 'Every row is kept.'), rows)
        self.assertNotIn('data, never a comment', [r[2] for r in rows])

    def test_a_shebang_is_not_a_comment_and_a_note_beside_an_import_is(self):
        self.assertEqual(self.texts('s.py', '#!/usr/bin/env python3\nimport os  # noqa: F401 (read by the caller)\n'),
                         ['noqa: F401 (read by the caller)'])

    def test_control_a_python_test_file_is_still_written_by_hand(self):
        self.assertEqual(self.rows('gates/test_fix.py', '# every row\ndef test_x():\n    """Always."""\n'), [])

    def test_a_comment_after_code_in_a_slash_language_is_listed_and_one_inside_a_string_is_not(self):
        for path, line, want in (('app/a.ts', 'const n = 2; // never zero', ['never zero']),
                                 ('app/a.ts', 'const n = 2; /* never zero */', ['never zero */']),
                                 ('app/a.swift', 'let n = 2 // never zero', ['never zero']),
                                 ('app/a.js', 'const u = "http://x"; // the real one', ['the real one']),
                                 ('app/a.js', "const u = 'a // b', v = `c /* d`;", []),
                                 ('app/a.js', 'const e = "say \\"//\\" twice";', [])):
            with self.subTest(line=line):
                self.assertEqual(self.texts(path, line + '\n'), want)
        self.assertEqual(self.rows('app/a.test.ts', "it('keeps rows', () => {}); // every row\n"),
                         [('test title', 'app/a.test.ts:1', 'keeps rows'), ('test comment', 'app/a.test.ts:1', 'every row')])

    def test_control_a_slash_comment_added_to_a_typescript_file_is_listed(self):
        self.assertEqual(self.rows('app/fix.ts', '// The guard never lets an empty list through.\nexport const x = 1;\n'),
                         [('code comment', 'app/fix.ts:1', 'The guard never lets an empty list through.')])


class UserDiffSettings(unittest.TestCase):
    """Self-run R20261204-3 D-9: two edits a few lines apart, with a blank line between, are each listed whatever the
    user's git config says about context between hunks (diff.interHunkContext) or blank context lines
    (diff.suppressBlankEmpty). The repository's own config stands in for the user's."""
    FIRST, SECOND = 'No reading is ever lost.', 'Every row is kept.'
    BASE = ''.join('\n' if i == 10 else f'const v{i} = {i};\n' for i in range(1, 21))

    def rows(self, *config):
        tmp = tempfile.TemporaryDirectory(prefix='surfaces-ihc-')     # the system temp folder is an allowed root
        self.addCleanup(tmp.cleanup)
        d = os.path.realpath(tmp.name)
        git(d, 'init', '-q')
        for c in config:
            git(d, 'config', *c)
        write(f'{d}/app/a.ts', self.BASE)
        git(d, 'add', '-A'); git(d, 'commit', '-q', '-m', 'base')
        lines = self.BASE.split('\n')
        lines[7], lines[11] = f'// {self.FIRST}', f'// {self.SECOND}'   # lines 8 and 12; line 10 stays blank
        write(f'{d}/app/a.ts', '\n'.join(lines))
        git(d, 'commit', '-q', '-am', 'fix')
        try:
            rows, _ = S.collect(worktree=d, base=git(d, 'rev-parse', 'HEAD~1'), head='HEAD')
        except ValueError as e:
            self.fail(f'surfaces.py read no list from a diff git wrote: {e}')
        self.assertIn(('code comment', 'app/a.ts:8', self.FIRST), rows, rows)
        self.assertIn(('code comment', 'app/a.ts:12', self.SECOND), rows, rows)

    def test_two_near_edits_are_listed_under_inter_hunk_context_and_suppress_blank_empty(self):
        self.rows(('diff.interHunkContext', '5'), ('diff.suppressBlankEmpty', 'true'))

    def test_two_near_edits_are_listed_under_inter_hunk_context_alone(self):
        self.rows(('diff.interHunkContext', '5'))

    def test_control_two_near_edits_are_listed_with_no_diff_setting(self):
        self.rows()


class StoryFileSetting(unittest.TestCase):
    """Self-run R20261205-4 D-22: the story file is the STORY_FILE setting (GATES.md, "On another repository"; the
    path gates.py reads for prepost_check.py), so an added criterion in it is listed. A file named user-stories.md is
    listed as before. Each row runs diff_rows in a fresh interpreter with the setting in its environment, as a Fixer's
    shell has it. The first two rows are the item's sealed witness."""
    def story_rows(self, story_file, path):
        diff = f'diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -3,0 +4 @@\n+- AC9: every x is listed\n'
        code = ('import json, sys; sys.path.insert(0, sys.argv[1]); import surfaces; '
                'print(json.dumps([r for r in surfaces.diff_rows(sys.stdin.read()) if r[0] == "story line"]))')
        env = dict(os.environ, STORY_FILE=story_file)
        p = sp.run([sys.executable, '-I', '-c', code, os.path.dirname(os.path.abspath(__file__))], input=diff, capture_output=True, text=True, env=env)
        if p.returncode:
            raise AssertionError(p.stderr)
        return json.loads(p.stdout)

    def test_an_added_criterion_in_the_story_file_the_setting_names_is_listed(self):
        self.assertEqual(self.story_rows('docs/stories.md', 'docs/stories.md'),
                         [['story line', 'docs/stories.md:4', '- AC9: every x is listed']])

    def test_control_an_added_criterion_in_the_default_story_file_is_listed(self):
        self.assertEqual(self.story_rows('docs/user-stories.md', 'docs/user-stories.md'),
                         [['story line', 'docs/user-stories.md:4', '- AC9: every x is listed']])

    def test_another_markdown_file_is_not_a_story_file(self):
        self.assertEqual(self.story_rows('docs/stories.md', 'docs/other.md'), [])

    def test_control_a_file_named_user_stories_md_is_still_listed_under_another_setting(self):
        self.assertEqual(self.story_rows('docs/stories.md', 'old/user-stories.md'),
                         [['story line', 'old/user-stories.md:4', '- AC9: every x is listed']])

    def test_control_with_no_story_file_a_file_named_user_stories_md_is_still_listed(self):
        self.assertEqual(self.story_rows('none', 'docs/user-stories.md'),
                         [['story line', 'docs/user-stories.md:4', '- AC9: every x is listed']])

if __name__ == '__main__':
    unittest.main()
