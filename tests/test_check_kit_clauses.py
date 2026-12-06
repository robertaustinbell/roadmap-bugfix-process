"""Clauses of scripts/check_kit.py that refuse a Markdown link that leaves the repository, a skill whose name is over
64 characters, a skill with an empty body or nested metadata or a compatibility over 500 characters, and that read an
unclosed HTML comment or a shorter closing fence as GitHub does, each held by one row that fails when the clause is
removed or changed (the hand mutants of self-run R20261205-4 D-31, test-strength on kit-scrub). Synthetic files only.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_check_kit_clauses.py"""
import os, shutil, subprocess as sp, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts'))
import check_kit  # noqa: E402


def skill(name, extra='', body='Body text.\n', folder=None):
    """check_skills on one skills/<folder>/SKILL.md; the frontmatter is valid unless extra or name makes it not."""
    text = f'---\nname: {name}\ndescription: Short.\n{extra}metadata:\n  kit_ref: "v1.2.3"\n---\n{body}'
    with tempfile.TemporaryDirectory() as d:
        rel = f'skills/{folder or name}/SKILL.md'
        os.makedirs(os.path.dirname(os.path.join(d, rel)))
        with open(os.path.join(d, rel), 'w') as f:
            f.write(text)
        return check_kit.check_skills(d, [rel])


class Skills(unittest.TestCase):
    """check_kit.py docstring (skills) and the messages at :414-426."""
    def test_a_name_of_65_characters_is_refused(self):
        self.assertTrue(any('64 or less' in p for p in skill('a' * 65)), skill('a' * 65))

    def test_an_empty_body_is_refused_for_its_own_reason(self):
        self.assertTrue(any('empty body' in p for p in skill('demo-skill', body='')))

    def test_nested_metadata_is_refused_for_its_own_reason(self):
        out = skill('demo-skill', extra='other:\n  hermes: [a, b]\n')
        self.assertTrue(any('lists and inline maps' in p for p in out), out)

    def test_a_compatibility_of_501_characters_is_refused(self):
        out = skill('demo-skill', extra='compatibility: ' + 'x' * 501 + '\n')
        self.assertTrue(any('compatibility must be' in p for p in out), out)

    def test_control_a_compatibility_of_500_characters_passes(self):
        self.assertEqual(skill('demo-skill', extra='compatibility: ' + 'x' * 500 + '\n'), [])

    def test_control_a_name_of_64_characters_passes(self):
        self.assertEqual(skill('a' * 64), [])


class Active(unittest.TestCase):
    """check_kit.py:104-112 (active): HTML comments and fenced code are blanked as GitHub (CommonMark) renders them."""
    def test_an_unclosed_html_comment_blanks_the_rest_of_the_page(self):
        self.assertNotIn('Never merge', check_kit.active('a\n<!--\nNever merge\n'))

    def test_a_closing_fence_shorter_than_its_opening_fence_does_not_close_it(self):
        self.assertNotIn('Never merge', check_kit.active('````\n```\nNever merge\n````\n'))

    def test_control_text_after_a_closed_comment_and_a_closed_fence_is_live(self):
        self.assertIn('Never merge', check_kit.active('<!-- x -->\nNever merge\n'))
        self.assertIn('Never merge', check_kit.active('```\nx\n```\nNever merge\n'))


class LinkOutside(unittest.TestCase):
    """check_kit.py:323-325: a relative link must resolve inside the repository; one that leaves it is a problem,
    also when the file it names exists outside."""
    def checkout(self, link):
        d = tempfile.mkdtemp(prefix='ck-')
        self.addCleanup(shutil.rmtree, d, True)
        repo = os.path.join(d, 'repo')
        os.makedirs(os.path.join(repo, 'docs'))
        for i in range(24):
            with open(os.path.join(repo, 'docs', f'p{i}.md'), 'w') as f:
                f.write(f'# Page {i}\n\nText.\n')
        with open(os.path.join(repo, 'docs', 'a.md'), 'w') as f:
            f.write(f'# A\n\nSee [x]({link}).\n')
        with open(os.path.join(d, 'outside.md'), 'w') as f:
            f.write('# Outside\n')
        sp.run(['git', 'init', '-q'], cwd=repo, check=True)
        sp.run(['git', 'add', '-A'], cwd=repo, check=True)
        return repo

    def test_a_link_to_a_file_outside_the_repository_that_exists_is_refused(self):
        out = check_kit.check(self.checkout('../../outside.md'))
        self.assertTrue(any('link leaves the repo' in p for p in out), out)

    def test_control_a_link_inside_the_repository_is_not_refused(self):
        out = check_kit.check(self.checkout('p1.md'))
        self.assertFalse(any('docs/a.md' in p and 'link' in p for p in out), out)


if __name__ == '__main__':
    unittest.main()
