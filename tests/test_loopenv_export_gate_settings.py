"""scripts/loopenv.py export prints an export line for every setting the gates, the publisher and the ledger read from
the environment.

loopenv.py:136-137 names EXPORT "Settings the scripts under gates/, publisher/ and ledger/ read from the environment";
agents/coordinator.md:138-141: `eval "$(python3 $KIT/scripts/loopenv.py export)"` "prints an `export` line for each
setting those scripts read that has a value". gates/gates.py:20-23 reads NODE_BIN_DIR ("from loop.env when set").
A synthetic loop.env in a temp folder; the command runs with an empty environment but PATH.
Self-run R20261204-3 D-16: NODE_BIN_DIR was not exported, so gates run by hand used another Node than preflight checked.
The search reads every quoted loop.env key in the code (os.environ.get, a helper such as gates._setting, a mapping
passed in as env), so a new reading in any of these forms is caught. docs/first-run.md lists the same settings.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_loopenv_export_gate_settings.py
"""
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import unittest

os.environ['LOOP_CONFIG'] = os.devnull  # never read a real loop.env in tests
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, 'scripts', 'loopenv.py')
spec = importlib.util.spec_from_file_location('loopenv_under_test', SCRIPT)
LE = importlib.util.module_from_spec(spec)
spec.loader.exec_module(LE)

READ = re.compile(r"""['"]([A-Z][A-Z0-9_]*)['"]""")   # any quoted upper-case name; only loop.env keys are kept


def keys_read_by(folders):
    """loop.env keys read from the environment by the code files (not the tests) under these folders: (key, file:line)."""
    out = []
    for folder in folders:
        for dirpath, _, files in os.walk(os.path.join(ROOT, folder)):
            for name in sorted(files):
                if not name.endswith(('.py', '.mjs')) or name.startswith('test_'):
                    continue
                path = os.path.join(dirpath, name)
                with open(path, encoding='utf-8') as f:
                    for n, line in enumerate(f, 1):
                        for m in READ.finditer(line):
                            key = m.group(1)
                            if key in LE.KEYS:
                                out.append((key, f'{os.path.relpath(path, ROOT)}:{n}'))
    return out


class ExportGateSettings(unittest.TestCase):
    def export(self, text):
        with tempfile.TemporaryDirectory() as d:
            cfg = os.path.join(d, 'loop.env')
            with open(cfg, 'w') as f:
                f.write(text)
            r = subprocess.run([sys.executable, '-I', SCRIPT, 'export'], capture_output=True, text=True,
                               env={'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'LOOP_CONFIG': cfg})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_node_bin_dir_from_loop_env_is_exported(self):
        out = self.export('ROOT=/synthetic/root\nNODE_BIN_DIR=/synthetic/node22/bin\n')
        self.assertIn('export NODE_BIN_DIR=/synthetic/node22/bin', out)

    def test_every_loop_env_setting_the_gates_publisher_and_ledger_read_is_exported(self):
        missing = sorted({(k, where) for k, where in keys_read_by(('gates', 'publisher', 'ledger'))
                          if k not in LE.EXPORT})
        self.assertEqual(missing, [])

    def test_the_first_run_page_lists_every_exported_setting(self):
        with open(os.path.join(ROOT, 'docs', 'first-run.md'), encoding='utf-8') as f:
            text = f.read()
        m = re.search(r'`loopenv\.py export` prints an `export` line for each of these that has a value:([^.]*)\.', text)
        self.assertIsNotNone(m, 'docs/first-run.md names the exported settings')
        self.assertEqual(sorted(re.findall(r'`([A-Z][A-Z0-9_]*)`', m.group(1))), sorted(LE.EXPORT))

    def test_the_search_finds_a_setting_read_through_a_helper_or_a_mapping(self):
        found = {(k, where.split(':')[0]) for k, where in keys_read_by(('gates', 'ledger'))}
        self.assertIn(('STORY_FILE', 'gates/gates.py'), found)       # _setting('STORY_FILE', ...)
        self.assertIn(('RATER_MODELS', 'ledger/ledger.py'), found)   # env.get("RATER_MODELS")

    def test_control_root_from_loop_env_is_exported(self):
        out = self.export('ROOT=/synthetic/root\nNODE_BIN_DIR=/synthetic/node22/bin\n')
        self.assertIn('export ROOT=/synthetic/root', out)

    def test_control_the_search_finds_the_gates_reading_of_root(self):
        self.assertIn('ROOT', {k for k, _ in keys_read_by(('gates',))})


if __name__ == '__main__':
    unittest.main()
