"""Preflight checks the Node and the OpenSSL the gates then use (2026-12-06, self-run R20261205-4 D-7).

gates/GATES.md (NODE_BIN_DIR row): "The folder of CI's Node, the one preflight checked: gates.py runs secret_check.mjs
and the suite with it"; scripts/loopenv.py: EXTRA_PATH is "extra PATH entries for the suite". So preflight's PATH
(scripts/loop.py tool_path) puts the gates' Node folder first ($ROOT/tools/node22 when NODE_BIN_DIR is unset), then
EXTRA_PATH, and the gates put EXTRA_PATH on the PATH of the suite they run, right after that Node folder
(gates.suite_path). These rows compare the two PATHs. No tool is run.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_preflight_node_path.py"""
import no_agents  # noqa: F401
import importlib, os, shutil, subprocess as sp, sys, tempfile, unittest
from unittest import mock

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KIT, 'scripts'))
sys.path.insert(0, os.path.join(KIT, 'gates'))
OPENSSL = '/opt/homebrew/opt/openssl@3/bin'     # the folder rerun_file adds after EXTRA_PATH (gates.py)


class PathPreflightChecks(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix='nodepath-'))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.extra = os.path.join(self.root, 'openssl3', 'bin')
        env = {k: v for k, v in os.environ.items() if k not in ('NODE_BIN_DIR', 'EXTRA_PATH')}
        env.update(ROOT=self.root, LOOP_CONFIG=os.devnull, PATH='/usr/bin:/bin')
        p = mock.patch.dict(os.environ, env, clear=True)
        p.start()
        self.addCleanup(p.stop)

    def gates(self):
        import gates
        return importlib.reload(gates)

    def first_entry(self, path):
        return path.split(':')[0]

    def test_with_node_bin_dir_unset_preflight_checks_the_node_folder_the_gates_use(self):
        import loop
        G = self.gates()
        self.assertEqual(self.first_entry(loop.tool_path()), G.NODE_BIN)

    def test_control_with_node_bin_dir_set_preflight_checks_the_node_folder_the_gates_use(self):
        os.environ['NODE_BIN_DIR'] = os.path.join(self.root, 'node22', 'bin')
        import loop
        G = self.gates()
        self.assertEqual(self.first_entry(loop.tool_path()), G.NODE_BIN)

    def suite_path(self):
        """The PATH gates.rerun_file gives the test runner."""
        G = self.gates()
        wt = tempfile.mkdtemp(prefix='wt-', dir=self.root)
        os.makedirs(os.path.join(wt, 'app'))
        open(os.path.join(wt, 'app', 'a.test.ts'), 'w').close()
        seen = []
        with mock.patch.object(G.sp, 'run', lambda *a, **k: seen.append(k['env']) or sp.CompletedProcess(a, 0, '', '')):
            G.rerun_file(wt, 'app/a.test.ts', runs=1)
        return seen[0]['PATH'].split(':')

    def test_extra_path_that_preflight_checks_openssl_in_reaches_the_suite_the_gates_run(self):
        os.environ['EXTRA_PATH'] = self.extra
        import loop
        self.assertIn(self.extra, loop.tool_path().split(':'))   # preflight checks OpenSSL here
        self.assertIn(self.extra, self.suite_path())

    def test_preflight_and_the_suite_find_tools_in_the_same_order(self):
        """Node folder, then EXTRA_PATH, then the caller's PATH, on both; the suite adds only the fixed OpenSSL
        folder after EXTRA_PATH."""
        os.environ['EXTRA_PATH'] = self.extra
        import loop
        G = self.gates()
        self.assertEqual(loop.tool_path().split(':'), [G.NODE_BIN, self.extra, '/usr/bin', '/bin'])
        self.assertEqual(self.suite_path(), [G.NODE_BIN, self.extra, OPENSSL, '/usr/bin', '/bin'])
        self.assertEqual(G.suite_path().split(':'), [G.NODE_BIN, self.extra, '/usr/bin', '/bin'])

    def test_control_with_extra_path_unset_the_suite_path_has_no_empty_entry(self):
        G = self.gates()
        self.assertEqual(self.suite_path(), [G.NODE_BIN, OPENSSL, '/usr/bin', '/bin'])

    def test_control_the_gates_node_folder_reaches_the_suite(self):
        G = self.gates()
        self.assertEqual(self.suite_path()[0], G.NODE_BIN)


if __name__ == '__main__':
    unittest.main()
