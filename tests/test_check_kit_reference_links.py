"""scripts/check_kit.py, checks 3 and 6, on reference-style links ([text][r] with a "[r]: path" line), which GitHub
renders as links like inline ones.

The docstring (check_kit.py:12): "Relative links in Markdown resolve to a file"; (check_kit.py:21-22) a skill has "no
links that leave the skill folder (it may be installed on its own)". The rows run the real checker once on a copy of
this repository (as tests/test_check_kit_template_links.py does) with one page and one skill added.
Self-run R20261204-3 D-2. Pinned too: a definition in <>, with its path on the next line, or with a title; full,
collapsed and shortcut references in any case for check 5 (a template linked only by a used reference is linked; one
named only by an unused definition, or by a definition in a code block, is not); and each reading in linear time.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_check_kit_reference_links.py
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
SKILL = 'refcheck'
_spec = importlib.util.spec_from_file_location('check_kit_under_test', os.path.join(ROOT, 'scripts', 'check_kit.py'))
CK = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CK)
TEMPLATES = ('ref-full.md', 'ref-collapsed.md', 'ref-shortcut.md', 'ref-unused.md', 'ref-in-code.md')


def orphan(name):
    return f'agents/{name}: no page links to this agent template'


class ReferenceLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.addClassCleanup(shutil.rmtree, cls.tmp, True)
        repo = os.path.join(cls.tmp, 'repo')
        shutil.copytree(ROOT, repo, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '.git'))
        tracked_ignored = sp.run(['git', 'ls-files', '-z', '--cached', '--ignored', '--exclude-standard'], cwd=ROOT,
                                 capture_output=True, text=True, check=True).stdout.split('\0')
        with open(os.path.join(repo, 'docs', 'refpage.md'), 'w', encoding='utf-8') as f:
            f.write('# Reference links\n\n'
                    'A reference link to a page that is gone: [gone][g].\n'
                    'An inline link to a page that is gone: [also gone](missing/inline-nowhere.md).\n'
                    'A reference link to a page that exists: [process][p].\n\n'
                    '[g]: missing/ref-nowhere.md\n'
                    '[p]: process.md\n'
                    '[angle]: <missing/angle-nowhere.md>\n'
                    '[next]:\n  missing/next-nowhere.md\n'
                    '[titled]: missing/titled-nowhere.md "A title"\n\n'
                    'Templates: [one][Full Ref], [Collapsed][] and [SHORTCUT].\n\n'
                    '[full  ref]: ../agents/ref-full.md\n'
                    '[collapsed]: ../agents/ref-collapsed.md\n'
                    '[shortcut]: ../agents/ref-shortcut.md\n'
                    '[unused]: ../agents/ref-unused.md\n\n'
                    'Used, but defined in an example: [code ref].\n\n'
                    '    [code ref]: ../agents/ref-in-code.md\n')
        for name in TEMPLATES:
            with open(os.path.join(repo, 'agents', name), 'w', encoding='utf-8') as f:
                f.write('# Agent template: x\n\nThis page is a template.\n')
        sk = os.path.join(repo, 'skills', SKILL)
        os.makedirs(sk)
        with open(os.path.join(sk, 'SKILL.md'), 'w', encoding='utf-8') as f:
            f.write('---\nname: refcheck\ndescription: Checks a synthetic case. Used only by this test.\n---\n\n'
                    '# Refcheck\n\nSee [the process][out] and [the inline process](../../docs/process.md) and '
                    '[a file here][in].\n\n[out]: ../../docs/process.md\n[in]: notes.md\n'
                    '[out2]: <../../docs/angle.md>\n[out3]:\n  ../../docs/next.md "t"\n')
        with open(os.path.join(sk, 'notes.md'), 'w', encoding='utf-8') as f:
            f.write('# Notes\n\nSynthetic.\n')
        for args in (['init', '-q'], ['add', '-A'], ['add', '-f', '--', *[p for p in tracked_ignored if p]]):
            if args[-1] != '--':
                sp.run(['git', *args], cwd=repo, capture_output=True, text=True, check=True)
        r = sp.run([sys.executable, '-I', os.path.join(repo, 'scripts', 'check_kit.py'), repo], capture_output=True,
                   text=True)
        cls.out = r.stdout

    def test_a_broken_reference_style_link_is_reported(self):
        self.assertIn('broken link to docs/missing/ref-nowhere.md', self.out)

    def test_a_reference_style_link_that_leaves_a_skill_folder_is_refused(self):
        self.assertEqual(self.out.count(f'skills/{SKILL}/SKILL.md: link ../../docs/process.md leaves the skill folder'),
                         2, self.out)

    def test_each_form_of_a_definition_is_read(self):
        for target in ('angle', 'next', 'titled'):
            with self.subTest(target):
                self.assertIn(f'broken link to docs/missing/{target}-nowhere.md', self.out)
        for target in ('angle', 'next'):
            with self.subTest(target):
                self.assertIn(f'skills/{SKILL}/SKILL.md: link ../../docs/{target}.md leaves the skill folder', self.out)

    def test_a_template_linked_only_by_a_used_reference_is_linked(self):
        for name in ('ref-full.md', 'ref-collapsed.md', 'ref-shortcut.md'):
            with self.subTest(name):
                self.assertNotIn(orphan(name), self.out)

    def test_a_template_named_only_by_an_unused_definition_or_one_in_code_is_not_linked(self):
        self.assertIn(orphan('ref-unused.md'), self.out)
        self.assertIn(orphan('ref-in-code.md'), self.out)

    def test_control_a_broken_inline_link_is_reported(self):
        self.assertIn('broken link to docs/missing/inline-nowhere.md', self.out)

    def test_control_an_inline_link_that_leaves_a_skill_folder_is_refused(self):
        self.assertIn(f'skills/{SKILL}/SKILL.md: link ../../docs/process.md leaves the skill folder', self.out)

    def test_control_a_reference_link_to_a_page_that_exists_is_not_reported(self):
        self.assertNotIn('broken link to docs/process.md', self.out)
        self.assertNotIn('notes.md leaves the skill folder', self.out)


class Readings(unittest.TestCase):
    """link_targets() and ref_definitions() without a repository copy."""
    def test_definitions(self):
        text = '[a]: x.md\n[h]x: y.md\n   [B  c]: <y z.md>\n[d]:\n  w.md "t"\n    [e]: code.md\n[f]: \n\n[g]:'
        self.assertEqual([(lab, t) for _, lab, t in CK.ref_definitions(text)],
                         [('a', 'x.md'), ('b c', 'y z.md'), ('d', 'w.md')])

    def test_only_used_definitions_with_used_only(self):
        text = ('See [x][A], [b][], [C] and [inline](i.md) and [D](d.md), and [y][E](e) and [f][F]: x.\n\n'
                '[a]: a.md\n[b]: b.md\n[c]: c.md\n[d]: dd.md\n[e]: e.md\n[f]: f.md\n[g]: g.md\n')
        self.assertEqual(sorted(t for _, t in CK.link_targets(text, used_only=True)),
                         ['a.md', 'b.md', 'c.md', 'd.md', 'e', 'e.md', 'f.md', 'i.md'])
        self.assertEqual(sorted(t for _, t in CK.link_targets(text)),
                         ['a.md', 'b.md', 'c.md', 'd.md', 'dd.md', 'e', 'e.md', 'f.md', 'g.md', 'i.md'])

    def test_each_reading_takes_linear_time(self):
        n = 200000
        for text in ('[' * n, ']' * n, '[a' * n, '[a]' * n, '[a]:' + ' ' * n + '<', ('[a]:' + ' ' * 50 + '\n') * (n // 50),
                     '   [' + 'a' * n, '[a][' * n, '[]' * n, '\n' * n, '](' * n, '[](a "' * n, '[](a "' + 'x' * n,
                     '![' * n, '[a [b](c) ' * (n // 10), '[](' * (n // 10), '[a][b](' * (n // 10), '[]([](' * (n // 10),
                     '[](x' + '(x)' * (n // 10)):
            with self.subTest(text=text[:12]):
                start = time.monotonic()
                CK.link_targets(text, used_only=True)
                CK.ref_definitions(text)
                self.assertLess(time.monotonic() - start, 5)


if __name__ == '__main__':
    unittest.main()
