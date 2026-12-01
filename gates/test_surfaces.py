#!/usr/bin/env python3
"""Tests for surfaces.py's pure parts (2026-12-01). Synthetic strings only. Run: python3 -m unittest test_surfaces"""
import os, sys, unittest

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
        body = '## Summary\nFixes the parser.\n<!-- generated -->\n|---|---|\n```\n\n## Limits\nNone known.\n'
        self.assertEqual(S.body_rows(body), [
            ('PR body', 'pr-body.md:2 (Summary)', 'Fixes the parser.'),
            ('PR body', 'pr-body.md:8 (Limits)', 'None known.'),
        ])


class Render(unittest.TestCase):
    def test_render_groups_marks_and_counts(self):
        rows = [('PR title', 'pr-title.txt', 'Keep every row'), ('commit subject', 'abc1234', 'fix parser'),
                ('commit subject', 'def5678', 'add test')]
        text = S.render(rows, ['app/backup.test.ts'])
        self.assertTrue(text.startswith('# Shipped surfaces (surfaces.py)\n'))
        self.assertIn('## PR title\n\n- [U] `pr-title.txt`: Keep every row\n', text)
        self.assertEqual(text.count('## commit subject'), 1)
        self.assertIn('- `abc1234`: fix parser', text)
        self.assertIn('## WARN: test files git ignores (they are not in the commit)\n\n- app/backup.test.ts', text)
        self.assertTrue(text.endswith('3 surface lines, 1 with a universal word, 1 ignored test files.\n'))

    def test_render_without_ignored_files(self):
        text = S.render([], [])
        self.assertNotIn('WARN', text)
        self.assertTrue(text.endswith('0 surface lines, 0 with a universal word, 0 ignored test files.\n'))


class Arguments(unittest.TestCase):
    def test_folder_outside_allowed_roots_is_refused(self):
        with self.assertRaises(SystemExit) as cm:
            S.main(['/'])
        self.assertIn('outside the allowed folders', str(cm.exception.code))


if __name__ == '__main__':
    unittest.main()
