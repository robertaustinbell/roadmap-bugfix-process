"""scripts/mutation_check.py: "remove each publish gate in turn and confirm tests/test_driver.py notices ... Exit 0 =
every mutation was caught by at least one test" (mutation_check.py:2-9). A removal is caught only when a test fails
because of it: a copy that cannot even be imported fails every test whatever was removed. gates/run_mutants.py:163-165
puts scripts/loopenv.py beside its copies for that reason. The rows run mutation_check.main() with a mutation that
removes nothing (the replacement equals the text) and with a real one. Each unittest run it starts is narrowed to the
Verdict classes of tests/test_driver.py (`-k Verdict`), which hold the test for 'verdict is approve' and push nothing.
Regression test for self-run R20261204-2 D-9, with its neighbours: a copy layout that cannot be imported stops the
check instead of counting every removal as caught.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_mutation_check_copy.py
"""
import no_agents  # noqa: F401  (first: no agent command from the environment reaches a test)
import contextlib
import importlib.util
import io
import os
import subprocess as sp
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEXT = "    if r.get('verdict') != 'approve':"


def load():
    spec = importlib.util.spec_from_file_location('mutation_check_under_test',
                                                  os.path.join(ROOT, 'scripts', 'mutation_check.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    real_run = m.sp.run

    def narrowed(args, **kw):
        return real_run(list(args) + ['-k', 'Verdict'], **kw)
    m.sp = type('sp', (), {'run': staticmethod(narrowed)})
    return m


def run_main(mutations, m=None):
    m = m or load()
    m.MUTATIONS = mutations
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        try:
            m.main()
            code = 0
        except SystemExit as e:
            code = e.code
    return code, out.getvalue()


class MutantCopyImports(unittest.TestCase):
    def test_a_mutation_that_removes_nothing_survives(self):
        code, out = run_main([('removes nothing', TEXT, TEXT)])
        self.assertIn('SURVIVED removes nothing', out)
        self.assertEqual(code, 1, out)

    def test_control_removing_the_approve_check_is_caught(self):
        code, out = run_main([('verdict is approve', TEXT, '    if False:')])
        self.assertIn('caught   verdict is approve', out)
        self.assertEqual(code, 0, out)

    def test_a_copy_that_cannot_be_imported_stops_the_check(self):
        m = load()
        real = m.copy_folder

        def broken(t):
            path = real(t)
            os.remove(os.path.join(t, 'scripts', 'loopenv.py'))
            return path
        m.copy_folder = broken
        code, out = run_main([('verdict is approve', TEXT, '    if False:')], m)
        self.assertNotIn('caught', out)
        self.assertIn('unmutated copy', str(code))

    def test_the_copy_imports_with_loop_config_set(self):
        m = load()
        with tempfile.TemporaryDirectory() as t:
            path = m.copy_folder(t)
            with open(os.path.join(ROOT, 'scripts', 'publish', 'driver.py')) as f, open(path, 'w') as g:
                g.write(f.read())
            code = ('import importlib.util, sys; s = importlib.util.spec_from_file_location("d", sys.argv[1]); '
                    'm = importlib.util.module_from_spec(s); s.loader.exec_module(m)')
            r = sp.run([sys.executable, '-I', '-c', code, path], capture_output=True, text=True, cwd=t,
                       env=dict(os.environ, LOOP_CONFIG=os.devnull))
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])


if __name__ == '__main__':
    unittest.main()
