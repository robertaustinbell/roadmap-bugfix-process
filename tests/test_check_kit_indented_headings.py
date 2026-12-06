"""check_kit.py reads Markdown as GitHub (CommonMark) renders it (active(), check_kit.py docstring): a line indented
1 to 3 spaces before its #s is a heading (HEADING_RE, self-run R20261204-3 D-1), and anchors() gives "the anchor
GitHub gives a heading". These rows hold that the anchor and section readers take the same lines as headings: one
reader, heading(), for active(), anchors() and sections() (self-run R20261205-4 D-15). A heading is up to 3 spaces,
1 to 6 '#', then a space, a tab or the end of the line; an optional closing run of '#' after a space or a tab is not
part of its text; a heading with no text has no anchor but still ends the section above it.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_check_kit_indented_headings.py"""
import os
import shutil
import subprocess as sp
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts'))
import check_kit  # noqa: E402


class IndentedHeading(unittest.TestCase):
    def test_a_heading_indented_one_space_has_its_anchor(self):
        self.assertEqual(check_kit.anchors(' ## Indented title\n'), {'indented-title'})

    def test_a_heading_indented_three_spaces_has_its_section(self):
        self.assertIn('Indented title', check_kit.sections('   ## Indented title\nText.\n'))

    def test_control_a_heading_with_no_indent_has_its_anchor_and_section(self):
        self.assertEqual(check_kit.anchors('## Plain title\n'), {'plain-title'})
        self.assertIn('Plain title', check_kit.sections('## Plain title\nText.\n'))

    def test_control_a_line_indented_four_spaces_is_code_not_a_heading(self):
        self.assertEqual(check_kit.anchors('Text.\n\n    ## Not a heading\n'), set())
        self.assertNotIn('Not a heading', check_kit.sections('Text.\n\n    ## Not a heading\n'))


class OneHeadingReader(unittest.TestCase):
    def test_a_tab_after_the_marks_makes_a_heading(self):
        self.assertEqual(check_kit.anchors('##\tTab title\n'), {'tab-title'})
        self.assertIn('Tab title', check_kit.sections('##\tTab title\nText.\n'))

    def test_an_indented_heading_ends_the_section_above_it(self):
        secs = check_kit.sections('## First\nRule one.\n  ## Second\nRule two.\n')
        self.assertEqual(secs['First'], ['Rule one.'])
        self.assertEqual(secs['Second'], ['Rule two.\n'])

    def test_a_heading_with_no_text_has_no_anchor_and_ends_the_section_above_it(self):
        self.assertEqual(check_kit.anchors('## First\n\n##\nText.\n'), {'first'})
        secs = check_kit.sections('## First\nRule one.\n##\nRule two.\n')
        self.assertEqual(secs['First'], ['Rule one.'])
        self.assertEqual(list(secs), ['First'], 'a heading with no text has no section of its own')

    def test_white_space_after_the_text_is_not_part_of_it(self):
        self.assertIn('Title', check_kit.sections('## Title\t \nText.\n'))

    def test_a_closing_run_after_a_space_is_not_part_of_the_text(self):
        self.assertEqual(check_kit.anchors('## Title ##\n'), {'title'})
        self.assertEqual(check_kit.anchors('## Title\t#\n'), {'title'})
        self.assertEqual(check_kit.anchors('### ###\n'), set())

    def test_the_section_is_named_by_the_text_without_its_closing_run(self):
        self.assertEqual(list(check_kit.sections('## Title ##\nText.\n')), ['Title'])
        self.assertEqual(list(check_kit.sections('## Title ## \t\nText.\n')), ['Title'])
        self.assertEqual(list(check_kit.sections('## C# \nText.\n')), ['C#'])
        self.assertEqual(list(check_kit.sections('## Title\t#\nText.\n')), ['Title'])

    def test_a_line_indented_four_spaces_inside_a_paragraph_is_not_a_heading(self):
        self.assertEqual(check_kit.anchors('Text.\n    ## Not a heading\n'), set())
        self.assertEqual(check_kit.sections('## Real\nText.\n    ## Not a heading\nMore.\n')['Real'],
                         ['Text.\n    ## Not a heading\nMore.\n'])

    def test_a_closing_mark_with_no_space_before_it_is_part_of_the_text(self):
        self.assertEqual(check_kit.anchors('## C#\n'), {'c'})
        self.assertEqual(check_kit.headings('## C#\n'), ['C#'])

    def test_control_seven_marks_or_no_space_is_not_a_heading(self):
        self.assertEqual(check_kit.anchors('####### Seven\n#NoSpace\n'), set())

    def test_hostile_lines_are_read_in_linear_time(self):
        for line in ('## a' + ' ' * 40000 + 'b', '## ' + ' \t' * 20000 + '#' * 20000 + 'x', ' ' * 3 + '#' * 6 + ' ' * 40000):
            start = time.perf_counter()
            check_kit.sections(line + '\n' + line + '\n')
            check_kit.anchors(line + '\n')
            self.assertLess(time.perf_counter() - start, 1.0, repr(line[:20]))


class LinkToAnIndentedHeading(unittest.TestCase):
    def test_a_link_to_a_heading_indented_two_spaces_is_not_reported(self):
        d = tempfile.mkdtemp(prefix='ck-')
        self.addCleanup(shutil.rmtree, d, True)
        os.makedirs(os.path.join(d, 'docs'))
        for i in range(24):
            with open(os.path.join(d, 'docs', f'p{i}.md'), 'w') as f:
                f.write(f'# Page {i}\n\nText.\n')
        with open(os.path.join(d, 'docs', 'b.md'), 'w') as f:
            f.write('# B\n\n  ## Indented title\n\nText.\n')
        with open(os.path.join(d, 'docs', 'a.md'), 'w') as f:
            f.write('# A\n\nSee [x](b.md#indented-title) and [y](b.md#no-such-title).\n')
        sp.run(['git', 'init', '-q'], cwd=d, check=True)
        sp.run(['git', 'add', '-A'], cwd=d, check=True)
        out = check_kit.check(d)
        self.assertFalse([p for p in out if 'indented-title' in p], out)
        self.assertTrue([p for p in out if 'no-such-title' in p], out)


if __name__ == '__main__':
    unittest.main()
