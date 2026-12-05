"""scripts/check_kit.py, checks 4 and 5, on the code forms GitHub renders as code that the checker reads as text.

The docstring (check_kit.py:13-18): a rule moved into "a code block" fails check 4, and for check 5 "a file name in
prose, a code span, a code block or an HTML comment is not a link". GitHub renders as code an indented code block (four
spaces after a blank line, outside a list) and a code span opened by two backticks or wrapped over a line break. The
rows run the real checker once on a copy of this repository (as tests/test_check_kit_template_links.py does), with one
template added per case and one README rule moved.
Self-run R20261204-3 D-1. Pinned too: check 3 and check 6 still read a link in an indented block (they fail closed),
a heading in an indented block is no anchor, a copy of a rule in an indented block still counts against its one home,
and the neighbour forms of active() and drop_code_spans() (Forms, below), each in linear time.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_check_kit_code_forms.py
"""
import importlib.util
import os
import shutil
import subprocess as sp
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location('check_kit_under_test', os.path.join(ROOT, 'scripts', 'check_kit.py'))
CK = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CK)
B2 = '`' * 2

# template name -> text appended to docs/process.md that names it
PAGE = {
    'linked-in-indented-block.md': 'An old example follows.\n\n    [old](../agents/linked-in-indented-block.md)\n',
    'linked-in-double-code-span.md': f'Written as {B2}[old](../agents/linked-in-double-code-span.md){B2} once.',
    'linked-in-wrapped-code-span.md': 'Written as `the\n[old](../agents/linked-in-wrapped-code-span.md)` once.',
    'linked-in-list-paragraph.md': '- A list item.\n\n    Its second paragraph: [old](../agents/linked-in-list-paragraph.md).\n',
    'linked-plain-2.md': 'The old helper prompt: [retired helper](../agents/linked-plain-2.md).',
    'linked-in-triple-code-span.md': 'Written as ``` `[old](../agents/linked-in-triple-code-span.md)` ``` once.',
    'linked-in-tab-indented-block.md': 'Another example follows.\n\n\t[old](../agents/linked-in-tab-indented-block.md)\n',
    'linked-after-a-list-closed.md': '- An item.\n\nA paragraph.\n\n    [old](../agents/linked-after-a-list-closed.md)\n',
    'linked-by-a-scheme-link.md': 'Not a page: [old](x:/../../agents/linked-by-a-scheme-link.md).',
}
EXTRA = ('\nA broken link kept in an example:\n\n    [x](missing/indented-nowhere.md)\n'
         '\n    # Not a heading\n\nA link to it: [here](#not-a-heading).\n')
MOVED = 'Never merge'
KEPT = 'One fix per PR'


def caught(name):
    return f'agents/{name}: no page links to this agent template'


def not_under(phrase):
    return f'README.md: rule "{phrase}" is not under "Hard nevers" (outside comments and code)'


class CodeForms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.addClassCleanup(shutil.rmtree, cls.tmp, True)
        repo = os.path.join(cls.tmp, 'repo')
        shutil.copytree(ROOT, repo, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '.git'))
        tracked_ignored = sp.run(['git', 'ls-files', '-z', '--cached', '--ignored', '--exclude-standard'], cwd=ROOT,
                                 capture_output=True, text=True, check=True).stdout.split('\0')
        for name in PAGE:
            with open(os.path.join(repo, 'agents', name), 'w') as f:
                f.write('# Agent template: x\n\nThis page is a template.\n')
        with open(os.path.join(repo, 'docs', 'process.md'), 'a', encoding='utf-8') as f:
            f.write(''.join(f'\n{text}\n' for text in PAGE.values()) + EXTRA)
        sk = os.path.join(repo, 'skills', 'codeform')
        os.makedirs(sk)
        with open(os.path.join(sk, 'SKILL.md'), 'w', encoding='utf-8') as f:
            f.write('---\nname: codeform\ndescription: Checks a synthetic case. Used only by this test.\n---\n\n'
                    '# Codeform\n\nAn example:\n\n    [the process](../../docs/indented-out.md)\n')
        # README: the rule "Never merge" leaves its list line and is kept only in an indented code block that still
        # sits under "## Hard nevers"; "One fix per PR" stays where it is.
        path = os.path.join(repo, 'README.md')
        with open(path, encoding='utf-8') as f:
            readme = f.read()
        line = '- Never merge. Never mark our own work approved.\n'
        assert line in readme and readme.count(MOVED) == 1
        readme = readme.replace(line, '- Never mark our own work approved.\n')
        end = '- No push to a pull request the maintainer is reviewing. His pause request stops the loop.\n'
        assert end in readme
        readme = readme.replace(end, end + f'\nAn old rule, kept as an example:\n\n    Never merge.\n    {KEPT}.\n')
        with open(path, 'w', encoding='utf-8') as f:
            f.write(readme)
        for args in (['init', '-q'], ['add', '-A'], ['add', '-f', '--', *[p for p in tracked_ignored if p]]):
            if args[-1] != '--':
                sp.run(['git', *args], cwd=repo, capture_output=True, text=True, check=True)
        r = sp.run([sys.executable, '-I', os.path.join(repo, 'scripts', 'check_kit.py'), repo], capture_output=True,
                   text=True)
        cls.out = r.stdout

    def test_a_link_inside_an_indented_code_block_is_not_a_link(self):
        self.assertIn(caught('linked-in-indented-block.md'), self.out)

    def test_a_link_inside_a_double_backtick_code_span_is_not_a_link(self):
        self.assertIn(caught('linked-in-double-code-span.md'), self.out)

    def test_a_link_inside_a_code_span_that_wraps_a_line_is_not_a_link(self):
        self.assertIn(caught('linked-in-wrapped-code-span.md'), self.out)

    def test_a_rule_moved_into_an_indented_code_block_is_not_in_force(self):
        self.assertIn(not_under(MOVED), self.out)

    def test_a_link_inside_a_triple_backtick_code_span_is_not_a_link(self):
        self.assertIn(caught('linked-in-triple-code-span.md'), self.out)

    def test_a_link_inside_a_tab_indented_code_block_is_not_a_link(self):
        self.assertIn(caught('linked-in-tab-indented-block.md'), self.out)

    def test_a_link_inside_an_indented_code_block_after_a_closed_list_is_not_a_link(self):
        self.assertIn(caught('linked-after-a-list-closed.md'), self.out)

    def test_a_link_with_a_scheme_is_not_a_link_to_a_template(self):
        self.assertIn(caught('linked-by-a-scheme-link.md'), self.out)

    def test_a_broken_link_inside_an_indented_code_block_is_still_reported(self):
        self.assertIn('broken link to docs/missing/indented-nowhere.md', self.out)

    def test_a_heading_inside_an_indented_code_block_is_no_anchor(self):
        self.assertIn('no heading #not-a-heading in docs/process.md', self.out)

    def test_a_link_inside_an_indented_code_block_of_a_skill_is_still_refused(self):
        self.assertIn('skills/codeform/SKILL.md: link ../../docs/indented-out.md leaves the skill folder', self.out)

    def test_a_copy_of_a_rule_in_an_indented_code_block_still_counts_against_its_one_home(self):
        self.assertIn(f'README.md: rule "{KEPT}" appears 2 times; keep one home for it', self.out)

    def test_control_a_link_in_an_indented_paragraph_of_a_list_item_is_a_link(self):
        self.assertNotIn(caught('linked-in-list-paragraph.md'), self.out)

    def test_control_a_plain_link_is_a_link(self):
        self.assertNotIn(caught('linked-plain-2.md'), self.out)

    def test_control_a_rule_left_in_its_list_is_in_force(self):
        self.assertNotIn(not_under(KEPT), self.out)


class Forms(unittest.TestCase):
    """active() and drop_code_spans() on each form, without a repository copy."""
    def live(self, md):
        return CK.active(md)

    def test_indented_code_blocks_are_blanked_and_text_is_kept(self):
        cases = {
            'Para.\n\n    [c](x)\n': False,                       # after a blank line
            'Para.\n    [c](x)\n': True,                         # a paragraph's own line
            '# H\n    [c](x)\n': False,                          # after a heading
            '\t[c](x)\n': False,                                 # a tab, at the start of the page
            '  \t[c](x)\n': False,                               # spaces then a tab: past column 4
            '- item\n\n    [c](x)\n': True,                       # a list item's second paragraph
            '- item\n\n      [c](x)\n': False,                    # 4 past the item's content
            '1) item\n\n     [c](x)\n': True,                     # an ordered item: content at 3
            '- a\n  - b\n\n    [c](x)\n': True,                    # the inner item's paragraph
            '- a\n  - b\n\n        [c](x)\n': False,               # code inside the inner item
            '- item\n\nPara.\n\n    [c](x)\n': False,               # the paragraph closed the list
            '- item\n## H\n    [c](x)\n': False,                  # the heading closed the list
            'Para.\n\n    one\n\n    [c](x)\n': False,              # a code block goes on past a blank line
            'Para.\n\n    one\n    [c](x)\n': False,               # and line after line
            'Para.\n\n    one\n[c](x)\n': True,                    # a line left of it ends it
            '- item\n```\none\n```\n    [c](x)\n': False,           # the fence closed the list; code after it
            '```\none\n```\n    [c](x)\n': False,                   # after a fence's end, as after a blank line
            '-     a\n\n      [c](x)\n': False,                    # 5 spaces after the marker: content at 2
            '-\n  foo\n\n     [c](x)\n': True,                      # an item that opens empty: content at 2
            '- a\n  - b\n- c\n\n     [c](x)\n': True,                # after a sibling item: content at 2
            '-   a\n\n      [c](x)\n': True,                       # 3 spaces after the marker: content at 4
            '1. item\n\n      [c](x)\n': True,                      # "1. ": content at 3
            'Para.\n    - x\n\n      [c](x)\n': False,              # an indented marker in a paragraph is no item
        }
        for md, kept in cases.items():
            with self.subTest(md=md):
                out = self.live(md)
                self.assertEqual(out.count('\n'), md.count('\n'), 'line numbers are kept')
                self.assertEqual('[c](x)' in out, kept)

    def test_fences_are_read_relative_to_the_open_list_item(self):
        self.assertNotIn('[c](x)', self.live('10. item\n\n    ```\n    [c](x)\n    ```\n'))
        self.assertNotIn('[c](x)', self.live('```\n    ```\n[c](x)\n```\n'), 'a fence 4 spaces in does not close')
        self.assertIn('[c](x)', self.live('```\none\n   ```\n[c](x)\n'), 'one 3 spaces in does')
        self.assertIn('[c](x)', self.live('Para.\n\n    ```\n[c](x)\n'), 'an indented block is no fence')

    def test_the_checks_that_fail_closed_read_indented_blocks_as_text(self):
        for md in ('Para.\n\n    [c](x)\n', '\t[c](x)\n', '- item\n\n      [c](x)\n'):
            with self.subTest(md=md):
                self.assertIn('[c](x)', CK.active(md, indented=False))
        self.assertNotIn('[c](x)', CK.active('```\n[c](x)\n```\n', indented=False))

    def test_code_spans_of_any_length_and_across_a_line_break_are_dropped(self):
        drop = CK.drop_code_spans
        for text in ('``[c](x)``', '`a\n[c](x)`', '``` `[c](x)` ```', '`` a ` [c](x) ``', '\\``[c](x)`'):
            with self.subTest(text=text):
                self.assertNotIn('[c](x)', drop(text))
                self.assertEqual(drop(text).count('\n'), text.count('\n'))
        for text in ('`a\n\n[c](x)`', '`a\n \t\n[c](x)`', '`` [c](x) `', '\\`[c](x)`', '\\\\\\`[c](x)`', '[c](x) `'):
            with self.subTest(text=text):
                self.assertIn('[c](x)', drop(text), 'no span: a blank line, no closer of the same length, or escaped')
        self.assertEqual(drop('a `b` c `d` e'), 'a  c  e')
        self.assertEqual(drop('\\\\`b` c'), '\\\\ c', 'an escaped backslash escapes nothing')

    def test_inline_links_and_images(self):
        text = '[a](a.md) ![b](b.png "t") [c [d](d.md) [e](e.md "a title") [f]( f.md) [g](g.md'
        self.assertEqual([t for _, t in CK.link_targets(text)], ['a.md', 'b.png', 'd.md', 'e.md'])
        text = '[y](y.md#h) [h](h(1).md) [i](i.md\n"t") [j](j.md "a\nb")'
        self.assertEqual([t for _, t in CK.link_targets(text)], ['y.md#h', 'h(1).md', 'i.md', 'j.md'],
                         'a path may hold one level of balanced parentheses; a title may follow on the next line')
        # GitHub reads a backslash-escaped character in a path as part of it: the link is x(1.md
        self.assertEqual([t for _, t in CK.link_targets(r'[e](x\(1.md) [f](a\)b.md) [g](c\\d.md)')],
                         ['x(1.md', 'a)b.md', 'c\\d.md'], 'an escaped character is part of the path')

    def test_each_reading_takes_linear_time(self):
        n = 200000
        for text in ('`' * n, '`x' * n, '``x`' * (n // 2), '\\' * n + '`', ' ' * n + 'x', '\n' * n,
                     ('- a\n' + ' ' * 6 + 'b\n\n') * (n // 20), '\t' * n + 'x', '\n \n' * n, '[' * n, '[a' * n,
                     '](' * n, '[](a "' * n, '[](a "' + 'x' * n, '![' * n, '[a [b](c) ' * (n // 10),
                     '[](' * (n // 10), '[a][b](' * (n // 10), '[]([](' * (n // 10), '[](x' + '(x)' * (n // 10),
                     '[](\\' * (n // 10), '[](\\(' * (n // 10)):
            with self.subTest(text=text[:12]):
                start = time.monotonic()
                CK.active(text)
                CK.drop_code_spans(text)
                CK.link_targets(text)
                self.assertLess(time.monotonic() - start, 5)


if __name__ == '__main__':
    unittest.main()
