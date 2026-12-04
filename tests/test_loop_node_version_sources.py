"""loop.py preflight checks "Node at the major version the repository's CI names" (scripts/loop.py:14-15), and "CI does
not read a comment, so a version named in one is not a version CI uses" (scripts/loop.py:284-285, self-run
R20261204-1 D-9). The rows below are text CI does not read as its Node version: a comment line of .nvmrc, a file in
.github/workflows that is not a workflow (gates/netloc.py:31 names a workflow file `.github/workflows/*.yml|yaml`),
and a YAML comment after a quote mark that does not open a quoted string.
Regression test for self-run R20261204-2 D-6, with its neighbours.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_loop_node_version_sources.py
"""
import importlib.util
import os
import shutil
import tempfile
import unittest

os.environ['LOOP_CONFIG'] = os.devnull  # never read a real loop.env in tests
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location('loop_under_test', os.path.join(ROOT, 'scripts', 'loop.py'))
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)

ACTIVE = '      - uses: actions/setup-node@v4\n        with:\n          node-version: 22\n'
HEAD = 'on: push\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n'


class NodeVersionSources(unittest.TestCase):
    def repo(self, files):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        for path, text in files.items():
            os.makedirs(os.path.join(d, os.path.dirname(path) or '.'), exist_ok=True)
            with open(os.path.join(d, path), 'w') as f:
                f.write(text)
        return d

    def test_a_number_in_an_nvmrc_comment_line_is_not_read(self):
        d = self.repo({'.nvmrc': '# Node 18 is end of life; CI uses this file\n20\n'})
        self.assertEqual(L.node_major_wanted(d), ('20', '.nvmrc'))

    def test_a_file_in_the_workflows_folder_that_is_not_a_workflow_is_not_read(self):
        d = self.repo({'.github/workflows/README.md': 'Each job sets `node-version: 18` in setup-node.\n',
                       '.github/workflows/ci.yml': HEAD + ACTIVE})
        self.assertEqual(L.node_major_wanted(d), ('22', '.github/workflows/ci.yml'))

    def test_a_comment_after_a_quote_mark_inside_a_plain_value_is_not_read(self):
        d = self.repo({'.github/workflows/ci.yml': HEAD + '      - name: Node 20 "LTS # node-version: 16\n' + ACTIVE})
        self.assertEqual(L.node_major_wanted(d), ('22', '.github/workflows/ci.yml'))

    def test_a_comment_after_a_single_quoted_value_with_an_escaped_quote_is_not_read(self):
        d = self.repo({'.github/workflows/ci.yml': HEAD + "      - name: 'Don''t cache, ' # node-version: 16\n" + ACTIVE})
        self.assertEqual(L.node_major_wanted(d), ('22', '.github/workflows/ci.yml'))

    def test_control_an_nvmrc_holding_only_the_version_is_read(self):
        d = self.repo({'.nvmrc': '20\n', '.github/workflows/ci.yml': HEAD + ACTIVE})
        self.assertEqual(L.node_major_wanted(d), ('20', '.nvmrc'))

    def test_control_a_workflow_with_a_quoted_name_and_a_comment_is_read_past_the_comment(self):
        d = self.repo({'.github/workflows/ci.yml': HEAD + '      - name: "LTS" # node-version: 16\n' + ACTIVE})
        self.assertEqual(L.node_major_wanted(d), ('22', '.github/workflows/ci.yml'))

    # neighbours (self-run R20261204-2 D-6): other text CI does not read, and forms it does
    def test_a_trailing_comment_in_an_nvmrc_is_not_read(self):
        d = self.repo({'.nvmrc': 'v20.11.0 # was 18\n'})
        self.assertEqual(L.node_major_wanted(d), ('20', '.nvmrc'))

    def test_a_comment_line_in_a_node_version_file_is_not_read(self):
        d = self.repo({'.node-version': '\n# 18 until March\n  22.1.0\n'})
        self.assertEqual(L.node_major_wanted(d), ('22', '.node-version'))

    def test_an_nvmrc_naming_an_alias_falls_through_to_the_workflows(self):
        d = self.repo({'.nvmrc': '# Node 18 is end of life\nlts/iron\n', '.github/workflows/ci.yml': HEAD + ACTIVE})
        self.assertEqual(L.node_major_wanted(d), ('22', '.github/workflows/ci.yml'))

    def test_an_nvmrc_line_of_prose_is_not_a_version(self):
        d = self.repo({'.nvmrc': 'use 18 for now\n', '.github/workflows/ci.yml': HEAD + ACTIVE})
        self.assertEqual(L.node_major_wanted(d), ('22', '.github/workflows/ci.yml'))

    def test_control_an_nvmrc_in_the_asdf_form_is_read(self):
        d = self.repo({'.nvmrc': 'nodejs 20.1.0\n'})
        self.assertEqual(L.node_major_wanted(d), ('20', '.nvmrc'))

    def test_files_in_the_workflows_folder_that_are_not_workflows_are_not_read(self):
        for name in ('A.txt', 'ci.yml.bak', 'Notes.md', 'old.yml~', 'ci.json'):
            with self.subTest(name=name):
                d = self.repo({f'.github/workflows/{name}': 'node-version: 18\n', '.github/workflows/z.yml': HEAD + ACTIVE})
                self.assertEqual(L.node_major_wanted(d), ('22', '.github/workflows/z.yml'))

    def test_a_folder_named_like_a_workflow_is_skipped(self):
        d = self.repo({'.github/workflows/a.yml/node-version.yml': 'node-version: 18\n', '.github/workflows/ci.yml': HEAD + ACTIVE})
        self.assertEqual(L.node_major_wanted(d), ('22', '.github/workflows/ci.yml'))

    def test_control_a_yaml_workflow_is_read(self):
        d = self.repo({'.github/workflows/ci.yaml': HEAD + ACTIVE})
        self.assertEqual(L.node_major_wanted(d), ('22', '.github/workflows/ci.yaml'))

    def test_a_quote_mark_inside_a_plain_value_does_not_open_a_string(self):
        for line in ("      - name: x 'y # node-version: 16\n", '      - run: echo a"b # node-version: 16\n',
                     '      - name: a:b "c # node-version: 16\n', '      - name: Node, "LTS # node-version: 16\n',
                     "      - name: Don't cache # node-version: 16\n"):
            with self.subTest(line=line):
                d = self.repo({'.github/workflows/ci.yml': HEAD + line + ACTIVE})
                self.assertEqual(L.node_major_wanted(d), ('22', '.github/workflows/ci.yml'))

    def test_quoted_strings_where_a_value_starts_keep_their_hash(self):
        for line, want in (('      - with: { cache: "a # b", node-version: \'20\' }\n', '20'),
                           ('      - with: [ "x # y", node-version: 20 ]\n', '20'),
                           ("      - 'a # b' \n          node-version: 20\n", '20'),
                           ('      - name: "a \\" # b" \n          node-version: 20\n', '20')):
            with self.subTest(line=line):
                d = self.repo({'.github/workflows/ci.yml': HEAD + line})
                self.assertEqual(L.node_major_wanted(d), (want, '.github/workflows/ci.yml'))

    def test_escaped_quotes_inside_quoted_strings_do_not_end_them(self):
        for line in ("      - name: 'it''s # here' # node-version: 16\n", "      - name: '''' # node-version: 16\n",
                     '      - name: "say \\"hi\\"" # node-version: 16\n'):
            with self.subTest(line=line):
                d = self.repo({'.github/workflows/ci.yml': HEAD + line + ACTIVE})
                self.assertEqual(L.node_major_wanted(d), ('22', '.github/workflows/ci.yml'))

if __name__ == '__main__':
    unittest.main()
