#!/usr/bin/env python3
"""Tests for run_mutants.py itself (2026-12-01): the list still matches the scripts, a mutant is a temp copy and never
the real file, and the temp folder is removed when a run is interrupted. Fast: no mutant is run here.
Run: python3 -m unittest test_run_mutants -v"""
import hermetic  # noqa: F401  (first: the commands these tests start read no loop.env; see hermetic.py)
import contextlib, hashlib, io, json, os, shutil, subprocess as sp, sys, tempfile, time, unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_mutants as RM  # noqa: E402


def digest(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


class MutationList(unittest.TestCase):
    def test_every_listed_text_is_on_exactly_one_refusal_line(self):
        for script, line, _, tests in RM.CHECKS:
            with self.subTest(script=script, line=line):
                RM.find(script, line)          # asserts exactly one line
                self.assertTrue(tests)
                self.assertIn(script, RM.ENV_VAR)

    def test_no_check_is_listed_twice(self):
        keys = [(c[0], RM.find(c[0], c[1])[1]) for c in RM.CHECKS]
        self.assertEqual(len(keys), len(set(keys)))


class TempCopies(unittest.TestCase):
    def test_mutant_is_a_copy_and_the_real_script_is_not_edited(self):
        for script, line in (('prepost_check.py', "'{name} contains an em dash'"),
                             ('new_pr.py', 'R.attempt(G.story_checks, wt, head)'),
                             ('new_pr.py', "raise GateError('worktree dirty')"),
                             ('pr_facts.py', 'open PRs, the number one read asks for')):
            with self.subTest(script=script):
                before = digest(RM.source(script))
                with RM.copy_of(script, line) as (d, path):
                    self.assertNotEqual(os.path.realpath(path), os.path.realpath(RM.source(script)))
                    with open(path) as f, open(RM.source(script)) as g:
                        a, b = f.read().split('\n'), g.read().split('\n')
                    changed = [(x, y) for x, y in zip(a, b) if x != y]
                    self.assertEqual(len(a), len(b)); self.assertEqual(len(changed), 1, changed)
                    self.assertIn('(lambda *_: None)(', changed[0][0]); self.assertIn(line, changed[0][1])
                    for h in RM.HELPERS:
                        self.assertTrue(os.path.exists(os.path.join(d, h)) or h == script)
                self.assertFalse(os.path.exists(d))
                self.assertEqual(digest(RM.source(script)), before)

    def test_interrupted_run_removes_its_temp_folder(self):
        for stop in (KeyboardInterrupt, SystemExit, RuntimeError):
            for line in (None, "'{name} contains an em dash'"):
                with self.subTest(stop=stop.__name__, mutant=bool(line)):
                    before = digest(RM.source('prepost_check.py'))
                    with self.assertRaises(stop):
                        with RM.copy_of('prepost_check.py', line) as (d, path):
                            self.assertTrue(os.path.exists(path))
                            raise stop()
                    self.assertFalse(os.path.exists(d))
                    self.assertEqual(digest(RM.source('prepost_check.py')), before)

    def test_sigterm_becomes_an_exit_that_unwinds(self):
        with self.assertRaises(SystemExit) as cm:
            RM._terminated(15, None)
        self.assertEqual(cm.exception.code, 143)


# Run in a fresh Python, started with the flags each row names: load run_mutants.py, then call one step of it.
STOPS = r"""
import importlib.util, subprocess, sys
spec = importlib.util.spec_from_file_location('run_mutants_under_test', sys.argv[1])
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
step = sys.argv[2]
if step == 'control':
    m.run_tests = lambda script, path, tests: subprocess.CompletedProcess([], 1, '', 'a seeded test failed')
if step == 'main-bad-row':   # the whole run, with one listed text that is on no refusal line; nothing caught here
    m.CHECKS = [('prepost_check.py', 'a text that sits on no line of the script', 'none', ['test_x.T.test_y'])]
    sys.exit(m.main())
try:
    if step == 'control':
        m.control()
    elif step == 'find-none':
        m.find('prepost_check.py', 'a text that sits on no line of the script')
    elif step == 'find-two':
        m.find('prepost_check.py', "res('FAIL'")
    else:
        print('found line', m.find('prepost_check.py', "'{name} contains an em dash'")[1] + 1)
except BaseException as e:
    print('STOPPED:', type(e).__name__, e)
else:
    print('NOT STOPPED')
"""


def outcome(step, *flags):
    p = sp.run([sys.executable, *flags, '-I', '-c', STOPS, os.path.join(HERE, 'run_mutants.py'), step],
               capture_output=True, text=True, timeout=120, cwd=HERE)
    return p.stdout + p.stderr


class StopsHoldUnderPythonO(unittest.TestCase):
    """A failing control run, and a listed text on no refusal line or on two, stop the run with and without -O / -OO
    (python -O strips `assert`; self-run R20261204-2 D-10)."""
    FLAGS = ((), ('-O',), ('-OO',))

    def test_a_failing_control_run_stops_the_run_and_prints_no_pass_line(self):
        for flags in self.FLAGS:
            with self.subTest(flags=flags):
                out = outcome('control', *flags)
                self.assertIn('STOPPED: SystemExit control run of prepost_check.py failed', out)
                self.assertNotIn('NOT STOPPED', out)
                self.assertNotIn('seeded tests pass on an unmutated copy', out)

    def test_a_listed_text_on_no_refusal_line_stops_the_run(self):
        for flags in self.FLAGS:
            with self.subTest(flags=flags):
                self.assertIn('STOPPED: RuntimeError prepost_check.py: the text', outcome('find-none', *flags))

    def test_a_listed_text_on_two_refusal_lines_stops_the_run(self):
        for flags in self.FLAGS:
            with self.subTest(flags=flags):
                out = outcome('find-two', *flags)
                self.assertIn('STOPPED: RuntimeError', out)
                self.assertNotIn('NOT STOPPED', out)

    def test_a_listed_text_on_no_refusal_line_ends_the_whole_run_with_one_line_and_status_1(self):
        for flags in self.FLAGS:
            with self.subTest(flags=flags):
                p = sp.run([sys.executable, *flags, '-I', '-c', STOPS, os.path.join(HERE, 'run_mutants.py'),
                            'main-bad-row'], capture_output=True, text=True, timeout=120, cwd=HERE)
                self.assertEqual(p.returncode, 1)
                self.assertEqual(p.stdout, '')
                self.assertEqual(p.stderr.splitlines(), ["prepost_check.py: the text 'a text that sits on no line of "
                                                         "the script' is on 0 refusal lines, not one (lines [])"])

    def test_control_a_text_on_exactly_one_refusal_line_is_found(self):
        for flags in self.FLAGS:
            with self.subTest(flags=flags):
                out = outcome('find-one', *flags)
                self.assertIn('found line', out)
                self.assertIn('NOT STOPPED', out)


SCRIPTS = list(RM.ENV_VAR)


def gates_text(runs, total=None, last=None, per=None, rows=None):
    """A GATES.md in the shape of the real one: one table row per script with its count, and a Run: paragraph whose
    sentence wraps across lines. runs: {script: (killed, survived)}; the keywords overwrite one stated piece."""
    k, s = sum(a for a, _ in runs.values()), sum(b for _, b in runs.values())
    per = per if per is not None else ', '.join(f'{x} {sum(runs[x])}' for x in runs)
    table = ['| Script | Role | Refuses | Tests | Seeded | Mutants |', '|---|---|---|---|---|---|']
    for x, (a, b) in runs.items():
        cell = rows.get(x, f'{a} killed, {b} survived (`run_mutants.py`)') if rows else f'{a} killed, {b} survived (`run_mutants.py`)'
        name = f'../publisher/{x}' if x == 'new_pr.py' else x
        table.append(f'| `{name}` | gate | 12 checks, 3 tests | `test_x.py` (40 tests) | yes | {cell} |')
    run = (f'Run: `python3 -m unittest test_gates` and `python3\nrun_mutants.py` ({total if total is not None else k + s}'
           f'\nmutants, about 15 minutes; its last\nline reads `{last or f"{k} killed, {s} survived"} (rows per\nscript: '
           f'{per}; GATES.md gives the same counts)`) from this folder.')   # wrapped inside the phrases, as a reflow may
    return '\n'.join(['# Gates', ''] + table + ['', run, 'Run them with `f(x)` unset and `g(y)` set.', ''])


RUNS = {'prepost_check.py': (45, 0), 'presync_check.py': (18, 0), 'new_pr.py': (36, 0), 'pr_facts.py': (3, 0),
        'gates.py': (3, 0)}


class GatesMdCounts(unittest.TestCase):
    """run_mutants.py says "GATES.md gives the same counts" only after reading GATES.md and finding them the same
    (self-run R20261204-3 D-10)."""

    def test_control_the_same_counts_give_no_difference(self):
        self.assertEqual(RM.register_problems(gates_text(RUNS), RUNS), [])
        prose = 'Earlier | `gates.py` | 9 killed, 0 survived, before the table was kept.\n'
        self.assertEqual(RM.register_problems(prose + gates_text(RUNS), RUNS), [], 'only table rows are read')
        with_survivor = dict(RUNS, **{'new_pr.py': (35, 1)})
        self.assertEqual(RM.register_problems(gates_text(with_survivor), with_survivor), [])

    def test_each_stated_count_that_differs_is_named(self):
        old = dict(RUNS, **{'pr_facts.py': (2, 0)})
        cases = (
            (gates_text(RUNS, total=104), ['the Run: paragraph: 104 mutants there, 105 in this run']),
            (gates_text(RUNS, last='104 killed, 0 survived'),
             ['the Run: paragraph: `104 killed, 0 survived` there, `105 killed, 0 survived` in this run']),
            (gates_text(RUNS, last='105 killed, 1 survived'),
             ['the Run: paragraph: `105 killed, 1 survived` there, `105 killed, 0 survived` in this run']),
            (gates_text(RUNS, per='prepost_check.py 45, presync_check.py 18, new_pr.py 36, pr_facts.py 2, gates.py 3'),
             ['the Run: paragraph: pr_facts.py 2 there, 3 in this run']),
            (gates_text(RUNS, rows={'pr_facts.py': '2 killed, 0 survived'}),
             ['the pr_facts.py row: 2 killed, 0 survived there, 3 killed, 0 survived in this run']),
            (gates_text(RUNS, rows={'new_pr.py': '36 killed, 1 survived'}),
             ['the new_pr.py row: 36 killed, 1 survived there, 36 killed, 0 survived in this run']),
            (gates_text(old), ['the Run: paragraph: 104 mutants there, 105 in this run',
                               'the Run: paragraph: `104 killed, 0 survived` there, `105 killed, 0 survived` in this run',
                               'the Run: paragraph: pr_facts.py 2 there, 3 in this run',
                               'the pr_facts.py row: 2 killed, 0 survived there, 3 killed, 0 survived in this run']),
        )
        for text, want in cases:
            with self.subTest(want=want[0]):
                self.assertEqual(RM.register_problems(text, RUNS), want)

    def test_a_script_missing_or_extra_in_the_rows_per_script_is_named(self):
        per = 'prepost_check.py 45, presync_check.py 18, new_pr.py 36, gates.py 3'
        self.assertEqual(RM.register_problems(gates_text(RUNS, per=per), RUNS),
                         ['the Run: paragraph: pr_facts.py not listed there, 3 in this run'])
        per = 'prepost_check.py 45, presync_check.py 18, new_pr.py 36, pr_facts.py 3, gates.py 3, other.py 1'
        self.assertEqual(RM.register_problems(gates_text(RUNS, per=per), RUNS),
                         ['the Run: paragraph: other.py 1 there, not listed in this run'])

    def test_a_piece_that_cannot_be_read_or_is_stated_twice_is_named(self):
        per = 'prepost_check.py 45, presync_check.py 18, new_pr.py 36, pr_facts.py three, gates.py 3'
        self.assertIn("the Run: paragraph: cannot read 'pr_facts.py three' in its rows per script",
                      RM.register_problems(gates_text(RUNS, per=per), RUNS))
        per = 'prepost_check.py 45, presync_check.py 18, new_pr.py 36, pr_facts.py 3, gates.py 3, gates.py 3'
        self.assertEqual(RM.register_problems(gates_text(RUNS, per=per), RUNS),
                         ["the Run: paragraph: cannot read 'gates.py 3' in its rows per script"])
        text = gates_text(RUNS)
        run = text[text.index('Run:'):]
        self.assertEqual(RM.register_problems(text + '\n' + run, RUNS),
                         ['the Run: paragraph holds 2 "`python3 run_mutants.py` (N mutants" phrases, not one',
                          'the Run: paragraph holds 2 quoted last lines, not one'])
        self.assertEqual(RM.register_problems(text[:text.index('Run:')], RUNS),
                         ['the Run: paragraph holds 0 "`python3 run_mutants.py` (N mutants" phrases, not one',
                          'the Run: paragraph holds 0 quoted last lines, not one'])

    def test_a_table_row_with_no_count_or_two_counts_is_named(self):
        self.assertEqual(RM.register_problems(gates_text(RUNS, rows={'gates.py': 'not recorded'}), RUNS),
                         ['the gates.py row of the table holds 0 "N killed, M survived" counts, not one'])
        two = '3 killed, 0 survived; earlier 2 killed, 0 survived'
        self.assertEqual(RM.register_problems(gates_text(RUNS, rows={'gates.py': two}), RUNS),
                         ['the gates.py row of the table holds 2 "N killed, M survived" counts, not one'])
        text = gates_text(RUNS).replace('| `gates.py` |', '| gates |')
        self.assertEqual(RM.register_problems(text, RUNS),
                         ['the gates.py row of the table holds 0 "N killed, M survived" counts, not one'])

    def test_the_real_gates_md_states_every_count_that_is_compared(self):
        """Its numbers may trail CHECKS until GATES.md is edited; every piece the comparison reads must be there."""
        with open(RM.GATES_MD, encoding='utf-8') as f:
            got = RM.register_problems(f.read(), {x: (0, 0) for x in SCRIPTS})
        self.assertEqual([p for p in got if 'not one' in p or 'cannot read' in p or 'not listed' in p], [])
        self.assertEqual(len(got), 2 + len(SCRIPTS) + len(SCRIPTS), got)   # each count read and found to differ from 0

    def test_long_runs_of_the_repeated_characters_are_read_in_linear_time(self):
        """In a fresh Python with a hard timeout, so a super-linear read fails in seconds instead of running for hours."""
        chunks = ('1', '`', '(', ' ', '|', 'last line reads `1 killed, 0 survived (rows per script: ',
                  '`python3 run_mutants.py` (1', '1 killed, ', 'a 1, ', '| `gates.py` | 1 killed, 0 survived ')
        code = (
            'import importlib.util, json, sys, time\n'
            'spec = importlib.util.spec_from_file_location("rm_timed", sys.argv[1])\n'
            'm = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n'
            'base, runs, chunks = json.loads(sys.stdin.read())\n'
            'worst = 0.0\n'
            'for c in chunks:\n'
            '    for n in (20000, 80000):\n'
            '        text = base + c * n + "x\\n| `gates.py` | " + c * n + "x |"\n'
            '        t = time.perf_counter(); m.register_problems(text, {k: tuple(v) for k, v in runs.items()})\n'
            '        worst = max(worst, time.perf_counter() - t)\n'
            'print(worst)\n')
        try:
            p = sp.run([sys.executable, '-I', '-c', code, os.path.join(HERE, 'run_mutants.py')], text=True,
                       input=json.dumps([gates_text(RUNS), RUNS, chunks]), capture_output=True, timeout=60)
        except sp.TimeoutExpired:
            self.fail('reading GATES.md text with long runs of repeated characters took over 60 s')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertLess(float(p.stdout), 3.0)

    def main_with(self, text, checks):
        """main() with the given GATES.md text (None: no file), each listed check killed, no test or control run."""
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        path = os.path.join(d, 'GATES.md')
        if text is not None:
            with open(path, 'w', encoding='utf-8', errors='surrogateescape') as f:
                f.write(text)   # a lone \udcff is written as the byte 0xff, which is not UTF-8
        out = io.StringIO()
        with mock.patch.object(RM, 'GATES_MD', path), mock.patch.object(RM, 'CHECKS', checks), \
                mock.patch.object(RM, 'control', lambda: None), \
                mock.patch.object(RM, 'run_tests', lambda *_: sp.CompletedProcess([], 1, '', '')), \
                contextlib.redirect_stdout(out):
            code = RM.main()
        return code, out.getvalue().splitlines()

    def test_main_prints_the_differences_and_exits_1(self):
        checks = [c for c in RM.CHECKS if c[0] == 'pr_facts.py']
        runs = {x: (sum(c[0] == x for c in checks), 0) for x in SCRIPTS}
        stale = dict(runs, **{'pr_facts.py': (runs['pr_facts.py'][0] - 1, 0)})
        code, lines = self.main_with(gates_text(stale), checks)
        self.assertEqual(code, 1)
        self.assertIn('GATES.md differs: the Run: paragraph: pr_facts.py '
                      f'{stale["pr_facts.py"][0]} there, {runs["pr_facts.py"][0]} in this run', lines)
        self.assertEqual(sum(x.startswith('GATES.md differs: ') for x in lines), 4)
        self.assertTrue(lines[-1].endswith('GATES.md gives other counts: 4 listed above)'), lines[-1])
        self.assertNotIn('same counts', '\n'.join(lines))

    def test_main_with_no_gates_md_exits_1(self):
        code, lines = self.main_with(None, [c for c in RM.CHECKS if c[0] == 'pr_facts.py'])
        self.assertEqual(code, 1)
        self.assertIn('GATES.md differs: it could not be read (FileNotFoundError)', lines)
        self.assertNotIn('same counts', '\n'.join(lines))
        checks = [c for c in RM.CHECKS if c[0] == 'pr_facts.py']
        text = gates_text({x: (sum(c[0] == x for c in checks), 0) for x in SCRIPTS})
        code, lines = self.main_with(text.replace('# Gates', '# Gates \udcff'), checks)
        self.assertEqual(code, 1)
        self.assertIn('GATES.md differs: it could not be read (UnicodeDecodeError)', lines)

    def test_control_main_with_the_same_counts_says_so_and_exits_0(self):
        checks = [c for c in RM.CHECKS if c[0] == 'pr_facts.py']
        runs = {x: (sum(c[0] == x for c in checks), 0) for x in SCRIPTS}
        code, lines = self.main_with(gates_text(runs), checks)
        self.assertEqual(code, 0)
        self.assertFalse([x for x in lines if x.startswith('GATES.md differs')])
        self.assertEqual(lines[-1], f'{len(checks)} killed, 0 survived (rows per script: prepost_check.py 0, '
                                    f'presync_check.py 0, new_pr.py 0, pr_facts.py {len(checks)}, gates.py 0; '
                                    'GATES.md gives the same counts)')

    def test_main_counts_a_survivor_against_its_script(self):
        checks = [c for c in RM.CHECKS if c[0] == 'pr_facts.py']
        n = len(checks)
        runs = dict({x: (0, 0) for x in SCRIPTS}, **{'pr_facts.py': (n - 1, 1)})
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        with open(os.path.join(d, 'GATES.md'), 'w') as f:
            f.write(gates_text(runs))
        seq = iter([0] + [1] * (n - 1))   # the first listed check survives
        out = io.StringIO()
        with mock.patch.object(RM, 'GATES_MD', os.path.join(d, 'GATES.md')), mock.patch.object(RM, 'CHECKS', checks), \
                mock.patch.object(RM, 'control', lambda: None), \
                mock.patch.object(RM, 'run_tests', lambda *_: sp.CompletedProcess([], next(seq), '', '')), \
                contextlib.redirect_stdout(out):
            code = RM.main()
        self.assertEqual(code, 1)
        self.assertNotIn('GATES.md differs', out.getvalue())
        self.assertTrue(out.getvalue().rstrip().endswith('GATES.md gives the same counts)'))


def fails_on(*names):
    """A stand-in for run_tests that runs nothing: the run fails when it is given a seeded test named here."""
    return lambda script, path, tests: sp.CompletedProcess([], 1 if set(tests) & set(names) else 0, '', '')


# Run in a fresh Python: load run_mutants.py, keep its first listed check, and send this process SIGTERM while
# run_tests has the control copy (argv[2] 'control') or the mutant copy ('mutant') in its temp folder; then main().
SIGTERM_RUN = r"""
import importlib.util, os, signal, subprocess, sys, time
spec = importlib.util.spec_from_file_location('run_mutants_under_test', sys.argv[1])
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
m.CHECKS = m.CHECKS[:1]
def run_tests(script, path, tests):
    folder = os.path.dirname(path)
    if os.path.basename(folder).startswith(sys.argv[2] + '-'):
        print(folder, flush=True)
        os.kill(os.getpid(), signal.SIGTERM)
        time.sleep(60)
    return subprocess.CompletedProcess([], 0, '', '')
m.run_tests = run_tests
sys.exit(m.main())
"""


class ControlFirstAndSigterm(unittest.TestCase):
    """control(): "every seeded test passes against an unmutated copy, so a kill means the deleted check". The rows:
    main() stops at a failing control before any mutant; the control runs the first and the second seeded test of a
    row, the test of a second row of one script, and the test of a row of the last script. The module docstring: a
    SIGTERM during the control run or a mutant run ends the run with that temp folder removed. Each row fails on a
    one-line mutant of the clause it holds (self-run R20261205-4 D-29). run_tests is replaced: no seeded test runs."""
    A, B = 'test_x.T.test_first', 'test_x.T.test_second'

    def control_stops(self, checks, failing):
        with mock.patch.object(RM, 'CHECKS', checks), mock.patch.object(RM, 'run_tests', fails_on(failing)), \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as cm:
            RM.control()
        return str(cm.exception.code)

    def test_main_stops_at_a_failing_control_before_any_mutant(self):
        row, folders = RM.CHECKS[0], []

        def seeded_fails(script, path, tests):
            folders.append(os.path.basename(os.path.dirname(path)).split('-')[0])
            return sp.CompletedProcess([], 1 if tests else 0, '', 'a seeded test failed')
        out = io.StringIO()
        with mock.patch.object(RM, 'CHECKS', [row]), mock.patch.object(RM, 'run_tests', seeded_fails), \
                contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as cm:
            RM.main()
        self.assertIn(f'control run of {row[0]} failed, so no mutant was run', str(cm.exception.code))
        self.assertEqual(folders, ['control'])
        self.assertNotIn('killed', out.getvalue())

    def test_the_control_runs_the_second_seeded_test_of_a_row(self):
        row = ('prepost_check.py', 'unused', 'unused', [self.A, self.B])
        self.assertIn('control run of prepost_check.py failed', self.control_stops([row], self.B))

    def test_the_control_runs_the_first_seeded_test_of_a_row(self):
        row = ('prepost_check.py', 'unused', 'unused', [self.A, self.B])
        self.assertIn('control run of prepost_check.py failed', self.control_stops([row], self.A))

    def test_the_control_runs_the_seeded_test_of_a_second_row_of_one_script(self):
        rows = [('prepost_check.py', 'one', 'one', [self.A]), ('prepost_check.py', 'two', 'two', [self.B])]
        self.assertIn('control run of prepost_check.py failed', self.control_stops(rows, self.B))

    def test_the_control_runs_the_seeded_test_of_the_last_script(self):
        last = list(RM.ENV_VAR)[-1]
        rows = [('prepost_check.py', 'one', 'one', [self.A]), (last, 'two', 'two', [self.B])]
        self.assertIn(f'control run of {last} failed', self.control_stops(rows, self.B))

    def test_a_control_run_that_passes_says_so_for_each_script_and_returns(self):
        out = io.StringIO()
        with mock.patch.object(RM, 'CHECKS', [('prepost_check.py', 'unused', 'unused', [self.A, self.B])]), \
                mock.patch.object(RM, 'run_tests', fails_on()), contextlib.redirect_stdout(out):
            RM.control()
        self.assertEqual(out.getvalue().splitlines(),
                         [f'control: {2 if s == "prepost_check.py" else 0} seeded tests pass on an unmutated copy of {s}'
                          for s in RM.ENV_VAR])

    def sigterm_during(self, copy):
        p = sp.run([sys.executable, '-I', '-c', SIGTERM_RUN, os.path.join(HERE, 'run_mutants.py'), copy],
                   capture_output=True, text=True, timeout=120, cwd=HERE)
        folder = p.stdout.splitlines()[-1] if p.stdout else ''   # printed last, after the control lines
        if folder:
            self.addCleanup(shutil.rmtree, folder, True)   # left behind when no handler unwinds the run
        self.assertTrue(os.path.basename(folder).startswith(copy + '-'), p.stdout + p.stderr)
        self.assertEqual(p.returncode, 143, p.stderr)
        self.assertFalse(os.path.exists(folder))

    def test_a_sigterm_during_the_control_run_exits_143_and_removes_the_control_copy(self):
        self.sigterm_during('control')

    def test_a_sigterm_during_a_mutant_run_exits_143_and_removes_the_mutant_copy(self):
        self.sigterm_during('mutant')


if __name__ == '__main__':
    unittest.main()
