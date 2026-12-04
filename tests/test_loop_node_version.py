"""loop.py preflight reads the Node major version the repository's CI names, not one in a YAML comment.

scripts/loop.py:14-15 (preflight): it checks "Node at the major version the repository's CI names ... where WORKDIR
has a package.json". A commented-out `node-version:` line in a workflow is not a version CI uses.
Regression test for self-run R20261204-1 D-9, with its neighbours (comment shapes, quoted values).
Run from the repo root: python3 -I -m unittest discover -s tests -p test_loop_node_version.py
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


class NodeVersionFromWorkflows(unittest.TestCase):
    def repo(self, workflow):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        os.makedirs(os.path.join(d, '.github', 'workflows'))
        with open(os.path.join(d, '.github', 'workflows', 'ci.yml'), 'w') as f:
            f.write('on: push\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n' + workflow)
        return d

    def test_a_commented_node_version_above_the_active_one_is_not_read(self):
        d = self.repo('      # node-version: 18 (old runners)\n' + ACTIVE)
        self.assertEqual(L.node_major_wanted(d), ('22', '.github/workflows/ci.yml'))

    def test_a_trailing_comment_naming_a_version_is_not_read(self):
        d = self.repo('      - run: echo hi  # was node-version: 18\n' + ACTIVE)
        self.assertEqual(L.node_major_wanted(d), ('22', '.github/workflows/ci.yml'))

    def test_control_the_active_setting_alone_is_read(self):
        d = self.repo(ACTIVE)
        self.assertEqual(L.node_major_wanted(d), ('22', '.github/workflows/ci.yml'))

    # neighbours (self-run R20261204-1 D-9): other comment shapes, quoted values, and a # that is not a comment

    def test_a_comment_with_no_space_after_the_hash_is_not_read(self):
        d = self.repo('#node-version: 18\n' + ACTIVE)
        self.assertEqual(L.node_major_wanted(d), ('22', '.github/workflows/ci.yml'))

    def test_a_trailing_comment_on_the_active_line_does_not_hide_it(self):
        d = self.repo('      - uses: actions/setup-node@v4\n        with:\n          node-version: "22"  # was 18\n')
        self.assertEqual(L.node_major_wanted(d), ('22', '.github/workflows/ci.yml'))

    def test_a_hash_inside_a_quoted_string_does_not_cut_the_line(self):
        d = self.repo('      - with: { cache: "a # b", node-version: \'20\' }\n')
        self.assertEqual(L.node_major_wanted(d), ('20', '.github/workflows/ci.yml'))

    def test_a_workflow_that_names_a_version_only_in_a_comment_names_none(self):
        d = self.repo('      # node-version: 18\n      - run: npm test  # node-version: 16\n')
        self.assertEqual(L.node_major_wanted(d), (None, None))

    def test_the_next_workflow_is_read_when_the_first_names_a_version_only_in_a_comment(self):
        d = self.repo('      # node-version: 18\n')
        with open(os.path.join(d, '.github', 'workflows', 'test.yml'), 'w') as f:
            f.write('jobs:\n  t:\n    steps:\n' + ACTIVE)
        self.assertEqual(L.node_major_wanted(d), ('22', '.github/workflows/test.yml'))

    def test_a_number_in_nvmrc_still_wins(self):
        d = self.repo('      # node-version: 18\n' + ACTIVE)
        with open(os.path.join(d, '.nvmrc'), 'w') as f:
            f.write('v20.11.0\n')
        self.assertEqual(L.node_major_wanted(d), ('20', '.nvmrc'))


if __name__ == '__main__':
    unittest.main()
