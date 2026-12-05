"""scripts/check_kit.py check 5: "Every agent template in agents/ is linked from at least one page, so none is
orphaned"; its refusal reads "no page links to this agent template". Only a Markdown link from another page that
resolves to the template's path is a link: a file name in prose, a code span, a code block or an HTML comment is not,
nor is a link to a different file whose name contains the template's. The rows run the real checker once on a copy
of this repository (as tests/test_kit_contracts.py class CheckKit does) with one template added per case.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_check_kit_template_links.py
"""
import os
import shutil
import subprocess as sp
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FENCE = '`' * 3

# template name -> text appended to docs/process.md that names it
PAGE = {
    'named-in-prose.md': 'The old helper prompt was named-in-prose.md.',
    'named-in-fence.md': f'{FENCE}\ncat agents/named-in-fence.md\n{FENCE}',
    'linked-in-fence.md': f'{FENCE}md\n[old](../agents/linked-in-fence.md)\n{FENCE}',
    'linked-in-tilde-fence.md': '~~~\n[old](../agents/linked-in-tilde-fence.md)\n~~~',
    'linked-in-code-span.md': 'Written as `[old](../agents/linked-in-code-span.md)` once.',
    'linked-in-comment.md': '<!-- [old](../agents/linked-in-comment.md) -->',
    'helper.md': 'The new one: [new](../agents/old-helper.md).',
    'old-helper.md': '',
    'linked-in-wrong-folder.md': 'See [old](linked-in-wrong-folder.md).',
    'links-to-itself.md': '',
    'named-nowhere.md': '',
    'linked-plain.md': 'The old helper prompt: [retired helper](../agents/linked-plain.md).',
    'linked-with-fragment.md': 'Its rules: [rules](../agents/linked-with-fragment.md#agent-template-x).',
}


def caught(name):
    return f'agents/{name}: no page links to this agent template'


class TemplateLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.addClassCleanup(shutil.rmtree, cls.tmp, True)
        repo = os.path.join(cls.tmp, 'repo')
        shutil.copytree(ROOT, repo, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '.git'))
        tracked_ignored = sp.run(['git', 'ls-files', '-z', '--cached', '--ignored', '--exclude-standard'], cwd=ROOT,
                                 capture_output=True, text=True, check=True).stdout.split('\0')
        for name in PAGE:
            body = f'[me](./{name})\n' if name == 'links-to-itself.md' else 'This page is a template.\n'
            with open(os.path.join(repo, 'agents', name), 'w') as f:
                f.write(f'# Agent template: x\n\n{body}')
        with open(os.path.join(repo, 'agents', 'README.md'), 'a', encoding='utf-8') as f:
            f.write('\n[Linked from the agents index](linked-from-agents-index.md)\n')
        with open(os.path.join(repo, 'agents', 'linked-from-agents-index.md'), 'w') as f:
            f.write('# Agent template: y\n\nThis page is a template.\n')
        with open(os.path.join(repo, 'docs', 'process.md'), 'a', encoding='utf-8') as f:
            f.write(''.join(f'\n{text}\n' for text in PAGE.values() if text))
        for args in (['init', '-q'], ['add', '-A'], ['add', '-f', '--', *[p for p in tracked_ignored if p]]):
            if args[-1] != '--':
                sp.run(['git', *args], cwd=repo, capture_output=True, text=True, check=True)
        r = sp.run([sys.executable, '-I', os.path.join(repo, 'scripts', 'check_kit.py'), repo], capture_output=True,
                   text=True)
        cls.out = r.stdout

    def test_a_template_named_only_in_prose_is_not_linked(self):
        self.assertIn(caught('named-in-prose.md'), self.out)

    def test_a_template_named_only_in_a_code_block_is_not_linked(self):
        self.assertIn(caught('named-in-fence.md'), self.out)

    def test_a_link_inside_a_code_block_is_not_a_link(self):
        self.assertIn(caught('linked-in-fence.md'), self.out)
        self.assertIn(caught('linked-in-tilde-fence.md'), self.out)

    def test_a_link_inside_a_code_span_is_not_a_link(self):
        self.assertIn(caught('linked-in-code-span.md'), self.out)

    def test_a_link_inside_an_html_comment_is_not_a_link(self):
        self.assertIn(caught('linked-in-comment.md'), self.out)

    def test_a_link_to_a_file_whose_name_contains_the_template_name_is_not_a_link_to_it(self):
        self.assertIn(caught('helper.md'), self.out)
        self.assertNotIn(caught('old-helper.md'), self.out)

    def test_a_link_that_resolves_to_another_folder_is_not_a_link_to_the_template(self):
        self.assertIn(caught('linked-in-wrong-folder.md'), self.out)

    def test_a_template_that_links_only_to_itself_is_not_linked(self):
        self.assertIn(caught('links-to-itself.md'), self.out)

    def test_control_a_template_named_nowhere_is_not_linked(self):
        self.assertIn(caught('named-nowhere.md'), self.out)

    def test_control_a_template_with_a_link_from_a_page_is_linked(self):
        self.assertNotIn(caught('linked-plain.md'), self.out)
        self.assertNotIn(caught('linked-with-fragment.md'), self.out)
        self.assertNotIn(caught('linked-from-agents-index.md'), self.out)


if __name__ == '__main__':
    unittest.main()
