#!/usr/bin/env python3
"""test_story_labels.py: attacks on the fixed 'US-n ACm already exists' check in prepost_check.py (2026-12-01).

Functions are loaded the way replay_story_has.py loads them (exec of the _STORY_HEAD .. main_story slice), and each
story diff is made by real `git diff --no-index -U0` between a base and a head story, as the gate makes it.

class Breaks: each test asserts what the check SHOULD do. Six were fixed on 2026-12-01 and pass; six are shapes that
              do not occur in the real story file and stay as expected failures.
class Holds:  shapes that were attacked and the check handles correctly (pass on the current code).

Run: /opt/homebrew/bin/python3 -m unittest test_story_labels
"""
import hermetic  # noqa: F401  (first: the commands these tests start read no loop.env; see hermetic.py)
import os, re, shutil, subprocess, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def _load():
    src = open(os.path.join(HERE, 'prepost_check.py')).read()
    s, e = src.index('_STORY_HEAD = re.compile('), src.index('# --- end of the story-label helpers')
    import sys
    sys.path.insert(0, HERE)
    import netloc
    ns = {'re': re, 'hunk_body': netloc.hunk_body}   # as prepost_check.py names it (self-run R20261205-4 D-45)
    exec(src[s:e], ns)  # noqa: S102  (our own file, fixed path)
    return ns


NS = _load()
taken_labels, new_labels, story_has = NS['taken_labels'], NS['new_labels'], NS['story_has']


def udiff(base, head):
    """`git diff -U0` of base -> head as docs/user-stories.md, made inside this folder."""
    d = tempfile.mkdtemp(prefix='.break-', dir=HERE)
    try:
        a, b = os.path.join(d, 'a'), os.path.join(d, 'b')
        os.makedirs(os.path.join(a, 'docs')); os.makedirs(os.path.join(b, 'docs'))
        with open(os.path.join(a, 'docs/user-stories.md'), 'w', newline='') as f: f.write(base)
        with open(os.path.join(b, 'docs/user-stories.md'), 'w', newline='') as f: f.write(head)
        p = subprocess.run(['git', 'diff', '--no-index', '-U0', 'a/docs/user-stories.md', 'b/docs/user-stories.md'],
                           cwd=d, capture_output=True, text=True)
        return p.stdout
    finally:
        shutil.rmtree(d)


def check(base, head):
    """What the gate refuses when a fix turns `base` (the story on main) into `head`."""
    return taken_labels(udiff(base, head), head, base, base)


BASE = (
    "# User Stories\n\n"
    "## Epic A \u2014 Entering health data\n\n"
    "### US-01 · Progressive first fill\n"
    "As a guest ...\n"
    "- AC1 (first): one.\n"
    "- AC2 (second): two.\n"
    "\n"
    "### US-02 · Vitals entry\n"
    "As a user ...\n"
    "- AC1 (bp pair): one.\n"
    "- AC3 (units): three.\n"
    "\n"
    "## Epic B \u2014 Getting the plan\n\n"
    "### US-07 · Personalized suggestions\n"
    "- AC1 (cards): one.\n"
)


class Breaks(unittest.TestCase):
    # --- false refusals: a correct change is refused -------------------------------------------------------------
    def test_tests_line_for_existing_criterion_is_refused(self):
        # real shape: docs/user-stories.md US-15 "- AC41 tests: `tools/test-queries.json` ..." (added in dbb789fc02)
        head = BASE.replace("- AC2 (second): two.\n", "- AC2 (second): two.\n- AC2 tests: `x.test.ts` pins it.\n")
        self.assertEqual(check(BASE, head), [], 'a tests line annotates AC2, it claims no id')

    def test_indented_test_list_for_existing_criteria_is_refused(self):
        # real shape: US-06 "    - AC10: suggestions.test.ts 'US-06 AC10: ...' covers ..." (6cb1db8504, lines 169-171)
        head = BASE.replace("- AC2 (second): two.\n",
                            "- AC2 (second): two.\n- Tests:\n    - AC1: a.test.ts covers it.\n    - AC2: b.test.ts covers it.\n")
        self.assertEqual(check(BASE, head), [], 'an indented per-AC test list under "Tests:" claims no id')

    def test_capitalised_or_retired_parked_annotation_is_refused(self):
        # the exemption is lower-case "note|amended|amendment" only; the file also has "AC9 RETIRED", "AC32 PARKED"
        # not "AC2 (amended ...)" or "AC1 (note)": in the real file those are criteria in their own right (US-17 AC2, US-68 AC1)
        for tag in ('AC2 Amended (2026-12-01):', 'AC2 RETIRED 2026-12-01:', 'AC2 PARKED (Brad):'):
            with self.subTest(tag=tag):
                head = BASE.replace("- AC2 (second): two.\n", f"- AC2 (second): two.\n- {tag} x.\n")
                self.assertEqual(check(BASE, head), [], f'"{tag}" annotates the existing AC2')

    def test_non_story_heading_does_not_end_a_story(self):
        # a section after the last story ("## Coverage priorities" in the real file) is read as part of that story
        base = BASE + "\n## Appendix \u2014 retired ids\n"
        head = base + "- AC1 (retired, kept for history): see US-02 AC1.\n"
        self.assertEqual(check(base, head), [], 'a label under "## Appendix" is not in US-07')

    # --- missed clashes: two changes claim the same id and the check lets it through ----------------------------
    def test_edit_of_same_id_in_another_story_hides_a_clash(self):
        # real shape: 6cb1db8504 edits US-10's "- AC11 ..." while adding US-06 AC11. `removed` is keyed by id only.
        head = BASE.replace("- AC1 (first): one.\n", "- AC1 (first): one, reworded.\n") \
                   .replace("- AC3 (units): three.\n", "- AC3 (units): three.\n- AC1 (new criterion): clash.\n")
        self.assertEqual(check(BASE, head), [('02', '1')], 'US-02 already has AC1; the US-01 AC1 edit is unrelated')

    @unittest.expectedFailure  # shape not in the real story file on 2026-12-01; see GATES.md
    def test_heading_naming_two_stories(self):
        base = BASE.replace("### US-02 · Vitals entry", "### US-02 / US-03 · Vitals entry and blood tests")
        head = base.replace("- AC3 (units): three.\n", "- AC3 (units): three.\n- AC3 (again): clash.\n")
        self.assertEqual(check(base, head), [('02', '3')])  # holds; the two-story heading's second id is the hole:
        self.assertTrue(story_has(base, '3', '3'), 'US-03 has AC3 under the joint heading, story_has says no story')

    @unittest.expectedFailure  # shape not in the real story file on 2026-12-01; see GATES.md
    def test_indented_heading(self):
        # CommonMark allows up to 3 spaces before '#'. The labels below are read as US-01's.
        base = BASE.replace("### US-02 · Vitals entry", "   ### US-02 · Vitals entry")
        head = base.replace("- AC3 (units): three.\n", "- AC3 (units): three.\n- AC3 (again): clash.\n")
        self.assertEqual(check(base, head), [('02', '3')])

    def test_second_block_with_same_story_id(self):
        # real state: a8d1714227 / dcf8725766 / adbf479d9f each left two blocks with one story id on main
        base = BASE + "\n### US-02 · A second story that took the same id\n- AC5 (x): five.\n"
        head = base + "- AC5 (again): clash.\n"
        self.assertEqual(check(base, head), [('02', '5')], 'story_block reads only the first US-02 block')

    @unittest.expectedFailure  # shape not in the real story file on 2026-12-01; see GATES.md
    def test_numbered_or_checkbox_or_plus_list(self):
        for bullet in ('1.', '- [ ]', '+'):
            with self.subTest(bullet=bullet):
                base = BASE.replace("- AC3 (units): three.\n", f"{bullet} AC3 (units): three.\n")
                head = base.replace(f"{bullet} AC3 (units): three.\n", f"{bullet} AC3 (units): three.\n{bullet} AC3 (b): clash.\n")
                self.assertEqual(check(base, head), [('02', '3')])

    @unittest.expectedFailure  # shape not in the real story file on 2026-12-01; see GATES.md
    def test_upper_case_suffix(self):
        base = BASE.replace("- AC3 (units): three.\n", "- AC3B (units): three.\n")
        head = base.replace("- AC3B (units): three.\n", "- AC3B (units): three.\n- AC3B (again): clash.\n")
        self.assertEqual(check(base, head), [('02', '3B')])

    @unittest.expectedFailure  # shape not in the real story file on 2026-12-01; see GATES.md
    def test_label_in_table(self):
        base = BASE.replace("- AC3 (units): three.\n", "| id | criterion |\n|---|---|\n| AC3 | three |\n")
        head = base.replace("| AC3 | three |\n", "| AC3 | three |\n| AC3 | clash |\n")
        self.assertEqual(check(base, head), [('02', '3')])

    @unittest.expectedFailure  # shape not in the real story file on 2026-12-01; see GATES.md
    def test_label_inside_code_block_counts_as_taken(self):
        # a fenced example of the label format is not a criterion; the check reads it as one and refuses AC9
        base = BASE.replace("- AC3 (units): three.\n", "- AC3 (units): three.\nFormat:\n```\n- AC9 (example): text\n```\n")
        head = base.replace("```\n\n", "```\n- AC9 (real): the first real AC9.\n\n", 1)
        self.assertEqual(check(base, head), [])


class Holds(unittest.TestCase):
    def test_true_duplicate(self):
        head = BASE.replace("- AC3 (units): three.\n", "- AC3 (units): three.\n- AC3 (again): clash.\n")
        self.assertEqual(check(BASE, head), [('02', '3')])

    def test_same_id_other_story_is_free(self):
        head = BASE.replace("- AC3 (units): three.\n", "- AC3 (units): three.\n- AC2 (bp): free in US-02.\n")
        self.assertEqual(check(BASE, head), [])

    def test_new_story_is_free(self):
        head = BASE + "\n### US-99 · New\n- AC1 (a): one.\n- AC2 (b): two.\n"
        self.assertEqual(check(BASE, head), [])

    def test_new_story_reusing_an_id_is_refused(self):
        head = BASE + "\n### US-02 · Took a used id\n- AC1 (a): one.\n"
        self.assertEqual(check(BASE, head), [('02', '1')])

    def test_bold_indented_suffix_punctuation(self):
        for shape in ('**AC3**: x', '  - **AC3.** x', '* AC3, x', '- AC3: x', '- AC3\u2014x'):
            with self.subTest(shape=shape):
                head = BASE.replace("- AC3 (units): three.\n", f"- AC3 (units): three.\n{shape}\n")
                self.assertEqual(check(BASE, head), [('02', '3')])

    def test_letter_suffix_is_distinct(self):
        head = BASE.replace("- AC3 (units): three.\n", "- AC3 (units): three.\n- AC3a (sub): new.\n")
        self.assertEqual(check(BASE, head), [])
        head2 = head.replace("- AC3a (sub): new.\n", "- AC3a (sub): new.\n- AC3a (dup): clash.\n")
        self.assertEqual(check(head, head2), [('02', '3a')])

    def test_lower_case_note_amended(self):
        head = BASE.replace("- AC3 (units): three.\n", "- AC3 (units): three.\n- AC3 amended (2026-12-01): x.\n- AC3 note: y.\n")
        self.assertEqual(check(BASE, head), [])

    def test_heading_spacing_and_levels(self):
        for h in ('#US-02 x', '##   US-02 x', '###### US-2 x', '### US-002 x'):
            with self.subTest(h=h):
                base = BASE.replace("### US-02 · Vitals entry", h)
                head = base.replace("- AC3 (units): three.\n", "- AC3 (units): three.\n- AC3 (b): clash.\n")
                self.assertEqual(len(check(base, head)), 1)

    def test_crlf(self):
        base = BASE.replace('\n', '\r\n')
        head = base.replace("- AC3 (units): three.\r\n", "- AC3 (units): three.\r\n- AC3 (b): clash.\r\n- AC4 (c): free.\r\n")
        self.assertEqual(check(base, head), [('02', '3')])

    def test_story_at_end_of_file_without_newline(self):
        head = BASE + "- AC1 (dup): clash."
        self.assertEqual(check(BASE, head), [('07', '1')])

    def test_several_hunks(self):
        head = BASE.replace("- AC2 (second): two.\n", "- AC2 (second): two.\n- AC9 (n): free.\n") \
                   .replace("- AC3 (units): three.\n", "- AC3 (units): three.\n- AC1 (n): clash.\n") \
                   .replace("- AC1 (cards): one.\n", "- AC1 (cards): one.\n- AC2 (n): free.\n")
        self.assertEqual(check(BASE, head), [('02', '1')])

    def test_move_and_reorder_story(self):
        blk = "### US-02 · Vitals entry\nAs a user ...\n- AC1 (bp pair): one.\n- AC3 (units): three.\n\n"
        head = BASE.replace(blk, "") + "\n" + blk
        self.assertEqual(check(BASE, head), [])
        head2 = BASE.replace("- AC1 (bp pair): one.\n- AC3 (units): three.\n", "- AC3 (units): three.\n- AC1 (bp pair): one.\n")
        self.assertEqual(check(BASE, head2), [])

    def test_empty_diff_and_missing_story(self):
        self.assertEqual(taken_labels('', BASE, BASE, BASE), [])
        self.assertEqual(check('', BASE), [])          # no story on the base: nothing is taken
        self.assertEqual(taken_labels(udiff(BASE, ''), '', BASE, BASE), [])  # story deleted / renamed away


class HunkCounts(unittest.TestCase):
    """Self-run R20261205-4 D-45: the lines of a hunk are counted by its @@ header, so a story line whose own text starts
    with '--' or '++' is a line of the story like any other, not a '---' or '+++' file header."""
    B_REMOVED = '# T\n## US-5 a\n- AC1: x\n-- old note one\n-- old note two\n## US-6 b\n- AC1: y\n'
    H_EDITED = '# T\n## US-5 a\n- AC1: x\n## US-6 b renamed\n- AC1: y changed\n'
    B_TAKEN = '# T\n## US-5 a\n- AC1: x\n## US-6 b\n- AC1: y\n- AC2: w\n'
    H_ADDED = '# T\n## US-5 a\n- AC1: x\n++ n1\n++ n2\n## US-6 b renamed\n- AC2: z\n- AC1: y\n- AC2: w\n'

    def test_an_edited_criterion_after_removed_lines_starting_with_two_dashes_is_not_new(self):
        self.assertEqual(new_labels(udiff(self.B_REMOVED, self.H_EDITED), self.H_EDITED, self.B_REMOVED), [])

    def test_a_new_criterion_after_removed_lines_starting_with_two_dashes_is_read(self):
        head = self.H_EDITED + '- AC2: new\n'
        self.assertEqual(new_labels(udiff(self.B_REMOVED, head), head, self.B_REMOVED), [('6', '2')])

    def test_control_an_edited_criterion_after_removed_plain_lines_is_not_new(self):
        base = self.B_REMOVED.replace('-- old', 'old')
        self.assertEqual(new_labels(udiff(base, self.H_EDITED), self.H_EDITED, base), [])

    def test_an_id_the_story_has_added_after_lines_starting_with_two_pluses_is_refused(self):
        self.assertEqual(check(self.B_TAKEN, self.H_ADDED), [('6', '2')])

    def test_control_an_id_the_story_has_added_after_plain_lines_is_refused(self):
        self.assertEqual(check(self.B_TAKEN, self.H_ADDED.replace('++ n', 'n')), [('6', '2')])

    def test_a_line_after_the_hunk_is_not_read_as_part_of_it(self):
        d = '@@ -3,0 +4 @@\n+- AC2: z\n+- AC3: not in the hunk\n'
        self.assertEqual(new_labels(d, self.B_TAKEN.replace('- AC2: w\n', '- AC2: z\n'), self.B_TAKEN), [('6', '2')])

    def test_story_lines_are_numbered_as_git_numbers_them(self):
        """A form feed or a U+2028 inside a story line does not end it: git ends a line at '\\n' only."""
        for mark in ('\x0c', '\u2028'):
            with self.subTest(mark=repr(mark)):
                head = self.B_TAKEN.replace('# T\n', f'# T\na{mark}b{mark}c\n').replace('## US-6 b\n', '## US-6 b\n- AC2: again\n')
                base = self.B_TAKEN.replace('# T\n', f'# T\na{mark}b{mark}c\n')
                self.assertEqual(check(base, head), [('6', '2')])

    def test_control_story_lines_with_no_such_mark_are_numbered_as_git_numbers_them(self):
        head = self.B_TAKEN.replace('# T\n', '# T\na b c\n').replace('## US-6 b\n', '## US-6 b\n- AC2: again\n')
        self.assertEqual(check(self.B_TAKEN.replace('# T\n', '# T\na b c\n'), head), [('6', '2')])

    def test_a_hunk_with_no_count_holds_one_line(self):
        d = '@@ -5 +5 @@\n-- AC1: y\n+- AC2: z\n+- AC4: not in the hunk\n'
        head = self.B_TAKEN.replace('- AC1: y', '- AC2: z')
        self.assertEqual(new_labels(d, head, self.B_TAKEN), [('6', '2')])

    def test_a_file_header_ends_a_hunk_whose_counts_are_not_used_up(self):
        d = '@@ -5,0 +6,2 @@\n+- AC2: z\ndiff --git a/x b/x\n+- AC4: another file\n'
        head = self.B_TAKEN.replace('- AC1: y\n', '- AC1: y\n- AC2: z\n- AC4: q\n')
        self.assertEqual(new_labels(d, head, self.B_TAKEN), [('6', '2')])

    def test_lines_after_a_no_newline_marker_are_read(self):
        base = self.B_TAKEN.rstrip('\n')
        self.assertEqual(check(base, base + '\n- AC1: again'), [('6', '1')])


class ReplayReads(unittest.TestCase):
    """replay_story_has.py stops when a git read fails (a ref the clone cannot read is not an empty history), and
    still replays a story's first commit and a history whose first commit adds the story."""

    def clone(self, steps):
        d = tempfile.mkdtemp(prefix='replay-')
        self.addCleanup(shutil.rmtree, d, True)
        g = lambda *a: subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', *a], cwd=d,
                                      check=True, capture_output=True)
        g('init', '-q', '-b', 'main')
        for path, text, subject in steps:
            os.makedirs(os.path.dirname(os.path.join(d, path)) or d, exist_ok=True)
            with open(os.path.join(d, path), 'w') as f:
                f.write(text)
            g('add', '-A')
            g('commit', '-q', '-m', subject)
        return d, g

    def replay(self, repo):
        import contextlib, io
        from unittest import mock
        import replay_story_has as R
        out = io.StringIO()
        with mock.patch.object(R, 'repo_dir', lambda arg: repo), mock.patch('sys.argv', ['x', repo]), \
                contextlib.redirect_stdout(out):
            R.main()
        return out.getvalue()

    STORY1 = '## US-01 One\n- AC1 (a): one.\n'
    STORY2 = STORY1 + '- AC2 (b): two.\n'

    def test_a_clone_without_upstream_main_stops_and_does_not_print_counts(self):
        repo, _ = self.clone([('docs/user-stories.md', self.STORY1, 'US-01 first')])
        import contextlib, io
        out = io.StringIO()
        with self.assertRaises(SystemExit) as e, contextlib.redirect_stdout(out):
            self.replay(repo)
        self.assertIn('git log failed', str(e.exception.code))
        self.assertNotIn('commits replayed', out.getvalue())

    def test_control_a_story_added_after_the_first_commit_is_replayed_from_an_empty_parent(self):
        repo, g = self.clone([('README.md', 'r\n', 'start'), ('docs/user-stories.md', self.STORY1, 'US-01 first'),
                              ('docs/user-stories.md', self.STORY2, 'US-01 second')])
        g('update-ref', 'refs/remotes/upstream/main', 'HEAD')
        self.assertIn('commits replayed: 2 ', self.replay(repo))

    def test_control_a_story_added_in_the_first_commit_is_skipped_not_fatal(self):
        repo, g = self.clone([('docs/user-stories.md', self.STORY1, 'US-01 first'),
                              ('docs/user-stories.md', self.STORY2, 'US-01 second')])
        g('update-ref', 'refs/remotes/upstream/main', 'HEAD')
        self.assertIn('commits replayed: 1 ', self.replay(repo))

    MAIN = '## US-01 One\n- AC1 (a): one.\n\n\n## US-02 Two\n- AC1 (b): other.\n'

    def replayed_under(self, *config):
        """Self-run R20261204-3 D-9: a merged commit that edits line 2 of the story and adds US-02 AC1, which its
        parent already has, four lines further on; the clone's own config stands in for the user's. Review repair: a
        textconv driver or the binary attribute on the story is one of those settings."""
        repo, g = self.clone([('README.md', 'r\n', 'start'), ('docs/user-stories.md', self.MAIN, 'US-01 first'),
                              ('docs/user-stories.md', self.MAIN.replace('one.', 'one, now two.') + '- AC1 (c): again.\n',
                               'US-02 again')])
        g('update-ref', 'refs/remotes/upstream/main', 'HEAD')
        for c in config:
            g('config', *c)
        return self.replay(repo)

    def test_the_new_check_refuses_an_id_the_parent_has_under_each_diff_setting(self):
        ext = os.path.join(tempfile.mkdtemp(prefix='replay-ext-'), 'extdiff')
        self.addCleanup(shutil.rmtree, os.path.dirname(ext), True)
        with open(ext, 'w') as f:
            f.write('#!/bin/sh\nexit 0\n')
        os.chmod(ext, 0o755)
        conv = os.path.join(os.path.dirname(ext), 'conv')
        with open(conv, 'w') as f:
            f.write('#!/bin/sh\ntr A-Z a-z < "$1"\n')
        os.chmod(conv, 0o755)
        attrs = {}
        for name, line in (('textconv', '*.md diff=conv\n'), ('binary', '*.md binary\n')):
            attrs[name] = os.path.join(os.path.dirname(ext), name + '.attributes')
            with open(attrs[name], 'w') as f:
                f.write(line)
        for name, config in (('diff.interHunkContext', [('diff.interHunkContext', '5')]),
                             ('color.ui', [('color.ui', 'always')]), ('diff.external', [('diff.external', ext)]),
                             ('textconv', [('diff.conv.textconv', conv), ('core.attributesFile', attrs['textconv'])]),
                             ('binary', [('core.attributesFile', attrs['binary'])])):
            with self.subTest(name):
                self.assertIn('NEW FAIL', self.replayed_under(*config))

    def test_control_the_new_check_refuses_an_id_the_parent_has_with_no_diff_setting(self):
        self.assertIn('NEW FAIL', self.replayed_under())


if __name__ == '__main__':
    unittest.main()
