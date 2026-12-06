#!/usr/bin/env python3
"""Tests for netloc.py and prepost_check check 12 (2026-11-29). Local temp repos only. Run: python3 -m unittest test_netloc"""
import hermetic  # noqa: F401  (first: the commands these tests start read no loop.env; see hermetic.py)
import os, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import netloc as NL  # noqa: E402
import test_pr_facts as T  # noqa: E402  (Repo, git, write, prepost, BODY_OK, PF)

OLD = {
    'app/a.ts': 'const x = 1;\n/* a long note\n   that goes on */\nexport const y = x;\n',
    'app/gone.ts': 'export const g = 1;\n// why\nexport const h = 2;\n',
    'widget-src/src/V.tsx': 'export const V = () => (\n  <div>\n    <p/>\n  </div>\n);\n',
    'app/b.css': '/* base rules,\n   so these win. */\n.a { color: red; }\n',
    '.github/workflows/ci.yml': 'on: push\n# a note\njobs: {}\n',
}
NEW = {
    'app/a.ts': ('const x = 2; // new\n// a comment line\n/* a long note, edited,\n   that goes on */\n'
                 'export const y = x * 2;\nexport function* gen() {\n  yield 1;\n}\n'),
    'widget-src/src/V.tsx': ('export const V = () => (\n  <div>\n    {/*\n      why the p is here\n    */}\n'
                             '    <p/>\n  </div>\n);\n'),
    'app/b.css': '/* base rules,\n   edited, so these win. */\n.a { color: blue; }\n',
    '.github/workflows/ci.yml': 'on: push\n# a note\n# another note\njobs: {}\nenv: {A: 1}\n',
    'app/a.test.ts': "it('x', () => {});\n",
    'app/a.test-helpers.ts': 'export const h = 1;\n',
    'ios/AppTests/ATests.swift': 'let t = 1\n',
    'roadmap_text.html': '<p>x</p>\n',
    'app/lib/chat-prompt.md': 'You are a helper.\n\nBe brief.\n',
    'docs/user-stories.md': '- AC2: two\n',
    'scripts/file-size-baseline.json': '{"a": 2}\n',
}


def repo(old, new):
    t = tempfile.mkdtemp(prefix='netloc-', dir=T.SCRATCH)
    T.git(t, 'init', '-q', '-b', 'main')
    for p, c in old.items():
        T.write(f'{t}/{p}', c)
    T.git(t, 'add', '-A'); T.git(t, 'commit', '-q', '-m', 'base')
    for p in old:
        if p not in new:
            os.remove(f'{t}/{p}')
    for p, c in new.items():
        T.write(f'{t}/{p}', c)
    T.git(t, 'add', '-A'); T.git(t, 'commit', '-q', '-m', 'fix')
    return t


class Count(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = NL.count_revs(repo(OLD, NEW), 'HEAD~1', 'HEAD')

    def test_per_file(self):
        f = self.r['files']
        self.assertEqual(f['app/a.ts'], (5, 2))              # x=2, y=x*2, gen, yield, } vs x=1, y=x
        self.assertEqual(f['app/gone.ts'], (0, 2))           # deleted file: its two code lines, not its comment
        self.assertNotIn('widget-src/src/V.tsx', f)          # a multi-line JSX comment, closing '*/}' included
        self.assertEqual(f['app/b.css'], (1, 1))             # a comment opened above the hunk stays a comment
        self.assertEqual(f['.github/workflows/ci.yml'], (1, 0))
        for p in ('app/a.test.ts', 'app/a.test-helpers.ts', 'ios/AppTests/ATests.swift', 'roadmap_text.html'):
            self.assertNotIn(p, f)
        self.assertEqual(f['app/lib/chat-prompt.md'], (2, 0))      # runtime prompt text counts, blank lines do not
        self.assertEqual(self.r['data_files'], ['scripts/file-size-baseline.json'])

    def test_total(self):
        self.assertEqual((self.r['add'], self.r['dele'], self.r['net']), (9, 5, 4))


class PythonTestFileOutsideTests(unittest.TestCase):
    """Coach trial R20261204-1, 3: a Python test_*.py file is a test wherever it sits, as a *.test.ts file is. Why: in
    that run gates/test_surfaces.py was counted as production and the net went from +14 to +91."""
    def test_a_test_py_file_outside_tests_is_a_test(self):
        for p in ('gates/test_x.py', 'test_x.py', 'scripts/sub/test_netloc_cases.py'):
            with self.subTest(p=p):
                self.assertEqual(NL.kind(p), 'test')

    def test_end_to_end_its_lines_are_not_counted(self):
        r = NL.count_revs(repo({'gates/x.py': 'A = 1\n'}, {'gates/x.py': 'A = 2\n', 'gates/test_x.py':
                                                           'def test_a():\n    assert 1\n'}), 'HEAD~1', 'HEAD')
        self.assertNotIn('gates/test_x.py', r['files'])
        self.assertEqual((r['add'], r['dele'], r['net']), (1, 1, 0))

    def test_control_other_python_files_still_count(self):
        for p in ('gates/x.py', 'gates/x_test.py', 'gates/contest_x.py', 'gates/test_x.pyc.py.txt', 'gates/test_x.pyi',
                  'gates/my_test_x.py', 'test_dir/x.py'):
            with self.subTest(p=p):
                self.assertNotEqual(NL.kind(p), 'test')

    def test_control_the_test_forms_before_it_are_unchanged(self):
        for p, k in (('app/a.test.ts', 'test'), ('app/a.spec.jsx', 'test'), ('tests/x.py', 'test'),
                     ('src/__tests__/a.ts', 'test'), ('ios/AppTests/A.swift', 'test'), ('run.test.sh', 'test'),
                     ('prototype/a.ts', 'test'), ('app/a.ts', 'code'), ('scripts/a.sh', 'code')):
            with self.subTest(p=p):
                self.assertEqual(NL.kind(p), k)


class BlockOpenedAfterCode(unittest.TestCase):
    """A /* ... */ block opened after code on a line (2026-12-04): the lines inside it and the line closing it are
    comment lines; netloc.py:11-13 "a line inside or closing a /* ... */ block" is not counted."""
    def lines(self, text):
        return NL.code_lines(text, 'x.ts')

    def test_lines_inside_and_closing_a_block_opened_after_code_are_not_code(self):
        self.assertEqual(self.lines('a(); /* one\n two\n three */\nb();\n'), {1, 4})

    def test_a_block_reopened_after_code_on_a_closing_line_is_still_a_block(self):
        self.assertEqual(self.lines('/* a\n b */ c(); /* d\n e */\nf();\n'), {2, 4})
        self.assertEqual(self.lines('/* a */ b(); /* c\n d */\ne();\n'), {1, 3})

    def test_a_jsx_comment_opened_after_code_is_still_a_block(self):
        self.assertEqual(NL.code_lines('{x} {/* note\n  more */}\n<p/>\n', 'x.tsx'), {1, 3})

    def test_end_to_end_the_count_leaves_the_comment_lines_out(self):
        r = NL.count_revs(repo({'app/a.ts': 'a();\n'}, {'app/a.ts': 'a(); /* one\n two\n three */\nb();\n'}),
                          'HEAD~1', 'HEAD')
        self.assertEqual(r['files']['app/a.ts'], (2, 1))   # a(); with its comment, and b(); in place of a();

    def test_control_code_after_the_close_of_a_block_opened_after_code_still_counts(self):
        self.assertEqual(self.lines('const n = 3; /* three because\n the API caps it */ f(n);\n'), {1, 2})

    def test_control_a_block_on_its_own_lines_is_not_code(self):
        self.assertEqual(self.lines('a();\n/* one\n two\n three */\nb();\n'), {1, 5})

    def test_control_a_block_closed_on_the_same_line_after_code_counts_once(self):
        self.assertEqual(self.lines('a(); /* one */\nb();\n'), {1, 2})

    def test_control_a_slash_star_in_a_string_or_after_a_line_comment_opens_nothing(self):
        for line in ("const g = 'src/**/*.ts';", 'const s = "/*";', 'const t = `a /* b`;', "const e = 'it\\'s /*';",
                     'a(); // see /* here'):
            with self.subTest(line=line):
                self.assertEqual(self.lines(f'{line}\nb();\n'), {1, 2})


class TwoBlockCommentsOnALine(unittest.TestCase):
    """A line that holds only block comments after the first close is a comment line; netloc.py:11-13 "lines that are
    only a comment (... a line inside or closing a /* ... */ block, {/* ... */} ...)" are not counted."""
    def lines(self, text, path='x.ts'):
        return NL.code_lines(text, path)

    def test_a_line_of_two_block_comments_is_not_code(self):
        self.assertEqual(self.lines('/* a */ /* b */'), set())

    def test_two_empty_block_comments_with_no_space_between_are_not_code(self):
        self.assertEqual(self.lines('/**//**/'), set())

    def test_a_line_closing_a_block_then_holding_another_block_comment_is_not_code(self):
        self.assertEqual(self.lines('/* x\n */ /* y */'), set())

    def test_a_line_of_three_block_comments_is_not_code(self):
        self.assertEqual(self.lines('/* a */ /* b */ /* c */\nd();\n'), {2})

    def test_a_line_of_two_jsx_comments_is_not_code(self):
        self.assertEqual(self.lines('{/* a */} {/* b */}\n<p/>\n', 'x.tsx'), {2})

    def test_a_line_of_three_jsx_comments_is_not_code(self):
        self.assertEqual(self.lines('{/* a */} {/* b */} {/* c */}', 'x.tsx'), set())

    def test_a_jsx_comment_with_a_space_before_its_brace_is_not_code(self):
        self.assertEqual(self.lines('{/* a */} {/* b */ }', 'x.tsx'), set())

    def test_a_jsx_comment_whose_text_starts_with_a_slash_is_not_code(self):
        self.assertEqual(self.lines('{/* a */} {/*/ b */}', 'x.tsx'), set())

    def test_a_block_comment_then_a_block_left_open_is_not_code(self):
        self.assertEqual(self.lines('/* a */ /* b\n c */\nd();\n'), {3})

    def test_end_to_end_the_count_leaves_a_line_of_two_block_comments_out(self):
        r = NL.count_revs(repo({'app/a.ts': 'a();\n'}, {'app/a.ts': 'a();\n/* a */ /* b */\nb();\n'}), 'HEAD~1', 'HEAD')
        self.assertEqual(r['files']['app/a.ts'], (1, 0))   # b(); only

    def test_control_code_after_the_last_block_comment_counts(self):
        self.assertEqual(self.lines('/* a */ /* b */ c();'), {1})

    def test_control_code_between_two_block_comments_counts(self):
        self.assertEqual(self.lines('/* a */ c(); /* b */'), {1})

    def test_control_code_after_two_comments_on_a_closing_line_counts(self):
        self.assertEqual(self.lines('/* x\n */ /* y */ c();'), {2})

    def test_control_a_block_comment_then_code_is_code(self):
        self.assertEqual(self.lines('/* a */ x();'), {1})

    def test_control_one_block_comment_alone_is_not_code(self):
        self.assertEqual(self.lines('/* a */'), set())

    def test_control_a_block_comment_then_a_line_comment_is_not_code(self):
        self.assertEqual(self.lines('/* a */ // b'), set())

    def test_control_a_slash_star_in_a_string_after_a_block_comment_is_code(self):
        self.assertEqual(self.lines("/* a */ '/* b */'"), {1})

    def test_control_a_closing_brace_after_two_block_comments_is_code(self):
        self.assertEqual(self.lines('/* a */ /* b */ }'), {1})

    def test_control_a_closing_brace_after_a_block_comment_holding_a_brace_is_code(self):
        self.assertEqual(self.lines('/* a */ /* b { */ }'), {1})

    def test_control_a_second_closing_brace_after_two_jsx_comments_is_code(self):
        self.assertEqual(self.lines('{/* a */} {/* b */}}', 'x.tsx'), {1})

    def test_control_code_after_a_jsx_comment_left_in_its_brace_is_code(self):
        self.assertEqual(self.lines('{/* a */} {/* b */ (', 'x.tsx'), {1})

    def test_control_a_jsx_expression_after_a_jsx_comment_is_code(self):
        self.assertEqual(self.lines('{/* a */} {x}', 'x.tsx'), {1})


class HeaderNamesAndLineBreaks(unittest.TestCase):
    """A file's path is read back from any header git writes, and lines split at '\\n' only, as git numbers them
    (self-run R20261204-2 D-5: the same header reader as surfaces.py)."""
    CODE = 'const a = 1;\nconst b = 2;\n'

    def counted(self, new):
        return NL.count_revs(repo({'README.md': 'x\n'}, dict(new, **{'README.md': 'x\n'})), 'HEAD~1', 'HEAD')

    def test_a_code_file_whose_name_git_quotes_is_counted_under_its_own_name(self):
        for name in ('app/q"x.ts', 'app/back\\slash.ts', 'app/tab\tx.ts', 'app/my café.ts', 'app/my notes.ts'):
            with self.subTest(name=name):
                r = self.counted({name: self.CODE})
                self.assertEqual(r['files'], {name: (2, 0)})
                self.assertEqual(r['data_files'], [])

    def test_lines_after_a_form_feed_or_a_unicode_line_break_inside_a_line_are_counted(self):
        for sep in ('\x0c', '\x0b', '\x1c', '\x85', '\u2028', '\u2029', '\r'):
            with self.subTest(sep=repr(sep)):
                r = self.counted({'app/s.ts': f'const s = "a{sep}b";\nconst c = 3;\nconst d = 4;\n'})
                self.assertEqual(r['files'], {'app/s.ts': (3, 0)})

    def test_header_path_reads_each_form_and_refuses_one_it_cannot(self):
        self.assertEqual(NL.header_path('+++ b/app/x.ts'), 'app/x.ts')
        self.assertEqual(NL.header_path('--- a/app/my notes.ts\t'), 'app/my notes.ts')
        self.assertEqual(NL.header_path('+++ "b/app/my caf\\303\\251.ts"\t'), 'app/my café.ts')
        self.assertEqual(NL.header_path('+++ "b/q\\"x\\\\y\\tz"'), 'q"x\\y\tz')
        self.assertIsNone(NL.header_path('+++ /dev/null'))
        for bad in ('+++ app/x.ts', '--- b/app/x.ts', '+++ "b/open', '+++ "b/x\\q"', '+++ "b/x\\"'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                NL.header_path(bad)

    def test_control_a_plain_name_and_plain_lines_count_as_before(self):
        self.assertEqual(self.counted({'app/plain.ts': self.CODE})['files'], {'app/plain.ts': (2, 0)})


class Stated(unittest.TestCase):
    def test_numbers(self):
        t = ('Net prod-LOC: +7 (4 comment lines).\nnet production LOC -4\nnet prod-LOC \u22123\n'
             'Net prod-LOC 0, nothing deletable.\nNet production code: +5/-10 lines\nnet prod LOCs: +3\n'
             'Net prod-LOC: +3 / -1 = net +2\nNet prod-LOC is +6\nNet prod-LOC for the PR: -4')
        self.assertEqual(NL.stated_numbers(t), [7, -4, -3, 0, -5, 3, 2, 6, -4])

    def test_not_numbers(self):
        for t in ('every change states its net prod-LOC and what it deleted (#2257)',
                  'Net prod-LOC across PR #2244: +1', 'net prod-LOC for US-12 AC3: +4', 'Net prod-LOC: n/a, 3 tests',
                  'net prod-LOC for this commit: 0; for the branch: +3'):
            got = NL.stated_numbers(t)
            for bad in (2257, 2244, -12, 12, 3 if 'n/a' in t else None, 0 if 'this commit' in t else None):
                if bad is not None:
                    self.assertNotIn(bad, got, t)
        self.assertEqual(NL.stated_numbers('Net prod-LOC: 0 in this commit (+10 for the change)'), [])

    def test_branch_number_of_one_message(self):
        self.assertEqual(NL.branch_number('net prod-LOC for this commit: 0; for the branch: +3'), 3)
        self.assertEqual(NL.branch_number('Net prod-LOC: 0 in this commit (+10 for the change)'), 10)
        self.assertEqual(NL.branch_number('Net prod-LOC: +1 (first head said net prod-LOC +5)'), 1)
        self.assertEqual(NL.branch_number('Net prod-LOC for the PR: -4'), -4)
        self.assertIsNone(NL.branch_number('Docs only, no code.'))
        self.assertEqual(NL.override('Net prod-LOC: +3 (netloc.py +2: the prompt line counts)'), 2)

    def test_a_message_with_no_net_prod_phrase_gives_no_branch_number(self):
        """Only a net prod-LOC phrase makes a number one; a number tied to 'the branch' alone is not one (self-run
        R20261204-3 D-20)."""
        for msg in ('Tests: +4 for the whole branch', 'Docs: 12 across the PR', 'Added 3 for the change'):
            with self.subTest(msg=msg):
                self.assertIsNone(NL.branch_number(msg))

    def test_a_written_net_that_differs_from_the_two_counts_is_the_number_read(self):
        """In '+3 / -1 = net +5' the person's written net is read, not the sum (self-run R20261204-3 D-20)."""
        self.assertEqual(NL.stated_numbers('Net prod-LOC: +3 / -1 = net +5'), [5])
        self.assertEqual(NL.stated_numbers('Net prod-LOC: +3/-1 lines = net \u22122'), [-2])
        self.assertEqual(NL.stated_numbers('Net prod-LOC: +3 / -1'), [2])           # no written net: the sum


class Check12(unittest.TestCase):
    def _repo(self, msg):
        r = T.Repo()
        T.git(r.wt, 'commit', '-q', '--amend', '-m', msg)
        return r

    def test_wrong_number_in_commit_fails(self):
        out = T.prepost(self._repo('fix\n\nNet prod-LOC: +5'), T.BODY_OK, claims='x\n')
        self.assertIn('FAIL: newest commit message states net prod-LOC +5; netloc.py counts +1 / -1 = net +0 ', out)
        self.assertIn('INFO: netloc.py net prod-LOC +1 / -1 = net +0', out)

    def test_right_number_passes_and_missing_warns(self):
        out = T.prepost(self._repo('fix\n\nNet prod-LOC: 0, nothing deletable'), T.BODY_OK, claims='x\n')
        self.assertNotIn('net prod-LOC', '\n'.join(l for l in out.splitlines() if l.startswith(('FAIL', 'WARN'))), out)
        out = T.prepost(self._repo('fix'), T.BODY_OK, claims='x\n')
        self.assertIn('WARN: the newest commit message states no net prod-LOC', out)

    def test_only_the_newest_message_counts(self):
        r = self._repo('fix\n\nNet prod-LOC: +5')
        T.write(f'{r.wt}/docs/user-stories.md', '# Stories\n### US-01 \u00b7 One\n- AC1: one\n- AC2: two, narrowed\n')
        T.git(r.wt, 'commit', '-q', '-am', 'repair\n\nNet prod-LOC for this commit: 0; for the branch: 0')
        out = T.prepost(r, T.BODY_OK, claims='x\n')
        self.assertNotIn('states net prod-LOC +5', out)
        self.assertNotIn('FAIL: newest commit', out)

    def test_override_turns_fail_into_warn(self):
        out = T.prepost(self._repo('fix\n\nNet prod-LOC: +1 (netloc.py +0: the renamed constant counts)'), T.BODY_OK, claims='x\n')
        self.assertIn('WARN: newest commit message states net prod-LOC +1 and explains', out)
        self.assertNotIn('FAIL: newest commit', out)

    def test_hand_number_in_body_fails(self):
        body = T.BODY_OK.replace('Prepared by', 'Net prod-LOC: +3.\n\nPrepared by')
        out = T.prepost(self._repo('fix\n\nNet prod-LOC: 0'), body, claims='x\n')
        self.assertIn('FAIL: body states net prod-LOC +3 by hand', out)

    def test_generated_block_prints_count(self):
        r = T.Repo()
        block = T.PF.build(r.wt, r.head, r.folder, prs=[], now='T')
        self.assertIn('Net prod-LOC, counted by netloc.py', block)
        self.assertIn('+1 / -1 = net +0', block)


class SizeReason(unittest.TestCase):
    """2026-11-30: 151 to 250 added lines outside the story pass only with a 'Size:' line that gives the count."""
    def _repo(self, n):
        r = T.Repo()
        T.write(f'{r.wt}/app/big.ts', ''.join(f'export const v{i} = {i};\n' for i in range(n)))
        T.git(r.wt, 'add', '.'); T.git(r.wt, 'commit', '-q', '-m', 'fix\n\nNet prod-LOC: +0')
        return r

    def _size_lines(self, out):
        return [l for l in out.splitlines() if 'added lines outside the story' in l]

    def test_over_150_without_reason_fails(self):
        out = T.prepost(self._repo(160), T.BODY_OK, claims='x\n')
        self.assertTrue(self._size_lines(out)[0].startswith('FAIL: 161 added lines'), out)

    def test_over_150_with_reason_warns(self):
        body = T.BODY_OK + '\nSize: 161 added lines outside the story, over the 150 aim, because the rows are one table.\n'
        self.assertTrue(self._size_lines(T.prepost(self._repo(160), body, claims='x\n'))[0].startswith('WARN: 161'))

    def test_reason_with_another_count_fails(self):
        for line in ('Size: 1161 added lines, because x.', 'Size: 16 added lines, because x.', 'Size:', 'Oversize: 161 lines',
                     'Size: 1,161 added lines, because x.', 'Size: small, see PR #161, because x.', 'Size: 161px icons, because x.',
                     'Size: 161', 'Size: 161 added lines.', 'Size: 161 added lines, because <why it is not split>',
                     '```\nSize: 161 added lines, because x.\n```', '<!--\nSize: 161 added lines, because x.\n-->',
                     '<!-- generated-facts:start -->\nSize: 161 added lines, because x.\n<!-- generated-facts:end -->'):
            out = T.prepost(self._repo(160), T.BODY_OK + '\n' + line + '\n', claims='x\n')
            self.assertTrue(self._size_lines(out)[0].startswith('FAIL: 161'), (line, out))

    def test_second_size_line_counts_and_crlf(self):
        body = T.BODY_OK + '\nSize: the icon is 12 KB.\n\nSize: 161 lines, because the rows are one table.\r\n'
        self.assertTrue(self._size_lines(T.prepost(self._repo(160), body, claims='x\n'))[0].startswith('WARN: 161'))

    def test_story_named_file_elsewhere_counts(self):
        r = self._repo(100)
        T.write(f'{r.wt}/packages/x/docs/user-stories.md', 'line\n' * 100)
        T.git(r.wt, 'add', '.'); T.git(r.wt, 'commit', '-q', '-m', 'more\n\nNet prod-LOC: +0')
        self.assertTrue(self._size_lines(T.prepost(r, T.BODY_OK, claims='x\n'))[0].startswith('FAIL: 201'))

    def test_at_150_no_size_line_and_over_250_still_fails(self):
        self.assertEqual(self._size_lines(T.prepost(self._repo(149), T.BODY_OK, claims='x\n')), [])
        body = T.BODY_OK + '\nSize: 261 added lines, because x.\n'
        self.assertTrue(self._size_lines(T.prepost(self._repo(260), body, claims='x\n'))[0].startswith('FAIL: 261'))



class UserDiffSettings(unittest.TestCase):
    """Self-run R20261204-3 D-9: the net prod-LOC count is the same whatever the user's git config says about context
    between hunks (diff.interHunkContext) or a text conversion of the file (a diff driver's textconv). The
    repository's own config stands in for the user's."""
    BASE = ''.join('\n' if i == 10 else f'const v{i} = {i};\n' for i in range(1, 41))

    def counts(self, *config, attributes=None):
        new = self.BASE.replace('const v8 = 8;', 'const v8 = 80;').replace('const v12 = 12;', 'const v12 = 120;')
        old = {'app/a.ts': self.BASE, **({'.gitattributes': attributes} if attributes else {})}
        t = repo(old, {**old, 'app/a.ts': new})
        for c in config:
            T.git(t, 'config', *c)
        r = NL.count_revs(t, 'HEAD~1', 'HEAD')
        return r['add'], r['dele']

    def test_two_near_edits_both_count_under_inter_hunk_context(self):
        self.assertEqual(self.counts(('diff.interHunkContext', '5')), (2, 2))

    def test_a_textconv_driver_does_not_change_the_count(self):
        self.assertEqual(self.counts(('diff.twice.textconv', 'sed p'), attributes='*.ts diff=twice\n'), (2, 2))

    def test_control_two_near_edits_both_count_with_no_diff_setting(self):
        self.assertEqual(self.counts(), (2, 2))

    def test_a_code_file_git_would_call_binary_is_counted(self):
        """A NUL byte in a code file makes git print "Binary files differ" unless asked for text: its lines count."""
        old = {'app/a.ts': self.BASE.replace('const v1 = 1;', 'const v1 = "\0";')}
        new = old['app/a.ts'].replace('const v8 = 8;', 'const v8 = 80;').replace('const v12 = 12;', 'const v12 = 120;')
        r = NL.count_revs(repo(old, {'app/a.ts': new}), 'HEAD~1', 'HEAD')
        self.assertEqual((r['add'], r['dele']), (2, 2))


class NumstatRows(unittest.TestCase):
    """numstat_rows reads `git diff --numstat -z` (self-run R20261205-4 D-2): every name as written, a rename as one
    row with both names, and nothing it cannot read is guessed."""
    def test_names_with_a_space_a_tab_and_a_quote_mark_are_read_as_written(self):
        self.assertEqual(NL.numstat_rows('1\t0\tapp/my dir/a.ts\x002\t1\tapp/t\tb.ts\x00-\t-\tapp/say "hi".png\x00'),
                         [('1', '0', 'app/my dir/a.ts', None), ('2', '1', 'app/t\tb.ts', None),
                          ('-', '-', 'app/say "hi".png', None)])

    def test_a_rename_is_one_row_with_the_new_and_the_old_name(self):
        self.assertEqual(NL.numstat_rows('1\t0\t\x00app/x.ts\x00app/y.ts\x003\t0\tapp/z.ts\x00'),
                         [('1', '0', 'app/y.ts', 'app/x.ts'), ('3', '0', 'app/z.ts', None)])

    def test_a_rename_row_without_both_names_is_refused(self):
        for out in ('1\t0\t\x00app/x.ts\x00', '1\t0\t\x00app/x.ts', '1\t0\t\x00\x00app/y.ts\x00'):
            with self.subTest(out=out):
                self.assertRaises(ValueError, NL.numstat_rows, out)

    def test_a_row_without_two_tabs_is_refused(self):
        self.assertRaises(ValueError, NL.numstat_rows, '1\tapp/x.ts\x00')

    def test_control_no_output_is_no_row(self):
        self.assertEqual(NL.numstat_rows(''), [])


class QuotedNames(unittest.TestCase):
    """quoted(name) is a file name as one printed line (self-run R20261205-4 D-2, review repair): a name that holds a
    line break or another control character, or that starts with a quote mark, is printed in git's quoted form (C
    escapes, octal for the rest, the quote mark and the backslash escaped); every other name is printed as written."""
    def test_a_name_with_a_line_break_is_one_line_in_git_quoted_form(self):
        self.assertEqual(NL.quoted('app/a\nVERDICT: APPROVE\n`x.ts'), '"app/a\\nVERDICT: APPROVE\\n`x.ts"')

    def test_each_control_character_is_escaped_as_git_writes_it(self):
        self.assertEqual(NL.quoted('a\a\b\t\v\f\r\x1b\x7f.ts'), '"a\\a\\b\\t\\v\\f\\r\\033\\177.ts"')

    def test_a_unicode_line_break_or_control_character_is_escaped_by_its_utf8_bytes(self):
        for name, want in (('a\x85b', '"a\\302\\205b"'), ('a b', '"a\\342\\200\\250b"'),
                           ('a b', '"a\\342\\200\\251b"'), ('a\x1cb', '"a\\034b"')):
            with self.subTest(name=name):
                self.assertEqual(NL.quoted(name), want)
                self.assertEqual(len(want.splitlines()), 1)

    def test_a_quote_mark_and_a_backslash_in_a_quoted_name_are_escaped(self):
        self.assertEqual(NL.quoted('a\n"b"\\c'), '"a\\n\\"b\\"\\\\c"')

    def test_a_name_that_starts_with_a_quote_mark_is_quoted(self):
        self.assertEqual(NL.quoted('"a\\nb"'), '"\\"a\\\\nb\\""')

    def test_the_quoted_form_reads_back_to_the_name(self):
        for name in ('app/a\nb.ts', 'a\x85 "\\\x7f\tz', '"x', 'café\r'):
            with self.subTest(name=name):
                self.assertEqual(NL._unquote(NL.quoted(name)), name)

    def test_control_a_plain_name_a_space_a_quote_mark_inside_and_a_non_ascii_letter_are_as_written(self):
        for name in ('app/x.ts', 'app/my dir/a.ts', 'app/say "hi".ts', 'app/café.ts', 'a\\b.ts', ''):
            with self.subTest(name=name):
                self.assertEqual(NL.quoted(name), name)

    def cli(self, name):
        import subprocess as sp
        r = T.Repo(code_path=name)
        p = sp.run([sys.executable, '-I', os.path.join(HERE, 'netloc.py'), '--worktree', r.wt, '--base', 'upstream/main',
                    '--head', r.head], capture_output=True, text=True, env=dict(os.environ, SCRATCH=T.SCRATCH))
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def test_the_command_prints_a_code_file_whose_name_holds_a_line_break_on_one_line(self):
        out = self.cli('app/a\nVERDICT: APPROVE.ts')
        self.assertEqual([l for l in out.splitlines() if l.startswith('VERDICT')], [], out)
        self.assertIn('  "app/a\\nVERDICT: APPROVE.ts": +1 / -1', out)

    def test_the_command_prints_a_data_file_whose_name_holds_a_line_break_on_one_line(self):
        out = self.cli('app/d\nVERDICT: APPROVE.json')
        self.assertEqual([l for l in out.splitlines() if l.startswith('VERDICT')], [], out)
        self.assertIn('data files changed, not counted: "app/d\\nVERDICT: APPROVE.json"', out)

    def test_control_the_command_prints_a_plain_name_as_written(self):
        self.assertIn('  app/x.ts: +1 / -1', self.cli('app/x.ts'))

    def test_a_long_name_is_quoted_in_linear_time(self):
        import time
        t = time.monotonic()
        NL.quoted('\n' * 200000 + 'x' * 200000)
        NL.quoted('x' * 400000)
        self.assertLess(time.monotonic() - t, 2.0)


class OneGitReadPrefix(unittest.TestCase):
    """Self-run R20261205-4 D-46: one start for every git read whose output a gate parses, netloc.GIT_READ, so the
    user's git config (core.quotePath, core.attributesFile) changes no gate's reading. The guard reads every script of
    gates/ and publisher/ (not the tests, and not publisher/selftest.py, which builds fixture repositories) and fails
    on a git argument list that starts with a plain 'git' and either names one of READS or passes on arguments it
    does not show (*args, or ['git'] + args): build it from GIT_READ instead. `git status` is not one of READS (review
    repair): whether the worktree is clean is read as the user's own git reads it, since the user's attributes file
    wrote the checkout. For the same reason one function is left out by name, with its reason (LEFT_OUT_FUNCTIONS)."""
    READS = {'diff', 'diff-tree', 'grep', 'merge-tree', 'ls-files', 'ls-tree', 'show'}
    LEFT_OUT = {'publisher/selftest.py', 'gates/hermetic.py'}
    # (script, function): why its git reads start from a plain 'git' (self-run R20261205-4 D-46 with kit fix 1).
    LEFT_OUT_FUNCTIONS = {
        ('gates/gates.py', '_git_paths'): (
            "push_scope's lists of what could be pushed. Its `git diff -z --name-only` of the index against the "
            "worktree is read as the user's own git reads it, as `git status` is: the user's attributes file (a filter "
            "or an eol rule) wrote the checkout, and from netloc.GIT_READ that list names other files (a probe with a "
            "clean filter and an eol rule in the user's attributes file: files dropped and files added). Its ls-tree "
            "and ls-files lists are the same from either start."),
    }

    def offenders(self, source, name='x.py'):
        import ast
        out = []
        tree = ast.parse(source)
        left_out = [(f.lineno, f.end_lineno) for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)
                    and (name, f.name) in self.LEFT_OUT_FUNCTIONS]
        for node in ast.walk(tree):
            tail = []   # what ['git', ...] + tail adds; None when it is not a list written out
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add) and isinstance(node.left, (ast.List, ast.Tuple)):
                tail = node.right.elts if isinstance(node.right, (ast.List, ast.Tuple)) else None
                node = node.left
            elif not isinstance(node, (ast.List, ast.Tuple)):
                continue
            if not node.elts or not (isinstance(node.elts[0], ast.Constant) and node.elts[0].value == 'git'):
                continue
            elts = node.elts + (tail or [])
            words = {e.value for e in elts if isinstance(e, ast.Constant) and isinstance(e.value, str)}
            if any(start <= node.lineno <= end for start, end in left_out):
                continue
            if tail is None or words & self.READS or any(isinstance(e, ast.Starred) for e in elts):
                out.append(f'{name}:{node.lineno}')
        return sorted(set(out))

    def scripts(self):
        import glob
        root = os.path.dirname(HERE)
        for path in sorted(glob.glob(os.path.join(HERE, '**', '*.py'), recursive=True)
                           + glob.glob(os.path.join(root, 'publisher', '*.py'))):
            rel = os.path.relpath(path, root)
            if os.path.basename(path).startswith('test_') or rel in self.LEFT_OUT:
                continue
            yield rel, path

    def test_every_parsed_git_read_in_gates_and_publisher_starts_from_git_read(self):
        found = []
        for rel, path in self.scripts():
            with open(path, encoding='utf-8') as f:
                found += self.offenders(f.read(), rel)
        self.assertEqual(found, [])

    def test_the_guard_reads_the_scripts_it_names(self):
        names = [rel for rel, _ in self.scripts()]
        for want in ('gates/prepost_check.py', 'gates/presync_check.py', 'gates/pr_facts.py', 'gates/surfaces.py',
                     'gates/gates.py', 'gates/netloc.py', 'gates/timeshift/timeshift.py', 'publisher/new_pr.py'):
            self.assertIn(want, names)

    def test_the_guard_flags_a_read_and_hidden_arguments_and_passes_the_prefix(self):
        for src, want in (("sp.run(['git', 'diff', '--numstat'])", ['x.py:1']),
                          ("sp.run(['git', '-c', 'a=b', 'grep', '-n'])", ['x.py:1']),
                          ("sp.run(('git', 'ls-files', '-z'))", ['x.py:1']),
                          ("sp.run(['git', *args])", ['x.py:1']),
                          ("sp.run(['git'] + args)", ['x.py:1']),
                          ("sp.run(['git', '-c', 'a=b'] + list(args))", ['x.py:1']),
                          ("sp.run(['git'] + ['diff', '--numstat'])", ['x.py:1']),
                          ("sp.run(['git', 'show', f'{rev}:{path}'])", ['x.py:1']),
                          ("sp.run(['git'] + ['rev-parse', 'HEAD'])", []),
                          ("sp.run(['git', 'status', '--porcelain'])", []),
                          ("sp.run([*NL.GIT_READ, 'diff', '--numstat'])", []),
                          ("sp.run(['git', 'rev-parse', 'HEAD'])", []),
                          ("sp.run(['gh', 'pr', 'diff', '5'])", [])):
            with self.subTest(src=src):
                self.assertEqual(self.offenders(src), want)

    def test_the_guard_leaves_out_only_the_function_it_names_in_its_script(self):
        src = "def _git_paths(wt, *args):\n    return sp.run(['git', *args])\n"
        self.assertEqual(self.offenders(src, 'gates/gates.py'), [])
        self.assertEqual(self.offenders(src, 'gates/netloc.py'), ['gates/netloc.py:2'])
        other = src.replace('_git_paths', 'push_scope')
        self.assertEqual(self.offenders(other, 'gates/gates.py'), ['gates/gates.py:2'])
        after = src + "def push_scope(wt):\n    return sp.run(['git', 'ls-files', '-z'])\n"
        self.assertEqual(self.offenders(after, 'gates/gates.py'), ['gates/gates.py:4'])

    def test_each_function_left_out_is_in_its_script_with_a_reason(self):
        import ast
        root = os.path.dirname(HERE)
        for (rel, func), reason in self.LEFT_OUT_FUNCTIONS.items():
            with self.subTest(func=func):
                with open(os.path.join(root, rel), encoding='utf-8') as f:
                    tree = ast.parse(f.read())
                self.assertIn(func, [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)])
                self.assertTrue(reason.strip())

    def test_git_read_pins_the_two_settings(self):
        self.assertEqual(NL.GIT_READ, ('git', '-c', 'core.quotePath=false', '-c', f'core.attributesFile={os.devnull}'))

if __name__ == '__main__':
    unittest.main()
