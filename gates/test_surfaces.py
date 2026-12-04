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


if __name__ == '__main__':
    unittest.main()
