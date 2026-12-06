"""The kit's own tests never start a real agent, whatever the environment of the person running them holds.

Self-run R20261204-3 (operator finding): run with a run's loop.env values exported (ROLE_MODELS naming the coach),
tests/test_coach_watch.py, tests/test_session.py and tests/test_kit_contracts.py reached scripts/coach/watch.py
`tick`, which started the real Coach through launchers/claude-code.sh: 21 Coach agents in that run, 24 in round 2.

Two checks: the tests that reach the watch, run under an environment whose every agent command writes a marker,
leave no marker; and every test module that hands its own environment to a child imports tests/no_agents.py first.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_tests_start_no_agent.py
"""
import no_agents  # noqa: F401  (first: this module starts the tests below as commands)
import ast
import json
import os
import re
import shutil
import subprocess as sp
import sys
import tempfile
import time
import unittest

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)

# Tests whose code under test reaches watch.py tick: each started a Coach under the run's settings
REACHES_THE_WATCH = (
    'test_coach_watch.Tick.test_activity_starts_exactly_one_coach',
    'test_coach_watch.Tick.test_without_coach_cmd_tick_only_reports',
    'test_coach_watch.MechStartsTheCoach.test_scan_is_registered_and_one_coach_starts',
    'test_session.CoordinatorIsWatchedFromTheStart.test_start_registers_the_coordinator_before_any_run_is_open',
    'test_kit_contracts.SettingsInOneFile.test_environment_wins_and_subprocesses_inherit',
)


class NoRealAgentStarts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.marker = os.path.join(self.tmp, 'agent-started')
        self.bin = os.path.join(self.tmp, 'bin')
        os.makedirs(self.bin)
        for name in ('claude', 'codex', 'gemini'):       # what the kit's launchers start
            p = os.path.join(self.bin, name)
            with open(p, 'w') as f:
                f.write(f'#!/bin/sh\necho "{name} $*" >> "{self.marker}"\n')
            os.chmod(p, 0o755)

    def hostile_env(self):
        writes = f'{sys.executable} -c "import sys; open({self.marker!r}, \'a\').write(\'%s\\n\')"'
        # every key that names an agent command or a launcher, as a filled loop.env would export it
        cfg = os.path.join(self.tmp, 'loop.env')
        with open(cfg, 'w') as f:
            f.write(f'COACH_CMD={writes % "loop.env COACH_CMD"}\nROLE_MODELS=coach=claude-code:m1\n')
        return dict(os.environ, PATH=self.bin + os.pathsep + os.environ.get('PATH', '/usr/bin:/bin'),
                    COACH_CMD=writes % 'COACH_CMD', ROLE_CMD=writes % 'ROLE_CMD', NOTIFY_CMD=writes % 'NOTIFY_CMD',
                    ROLE_MODELS='coach=claude-code:m1,hunter=codex:m1,fixer=claude-code:m1',
                    CODEX_BIN=os.path.join(self.bin, 'codex'), LOOP_CONFIG=cfg)

    def test_the_tests_that_reach_the_watch_start_no_agent_under_a_runs_settings(self):
        boot = (f'import sys, unittest; sys.path.insert(0, {TESTS!r}); '
                f'unittest.main(module=None, argv=["t", *sys.argv[1:]])')
        r = sp.run([sys.executable, '-I', '-c', boot, *REACHES_THE_WATCH], env=self.hostile_env(), cwd=ROOT,
                   capture_output=True, text=True, timeout=600)
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])
        self.assertIn(f'Ran {len(REACHES_THE_WATCH)} tests', r.stderr)
        for _ in range(40):                     # a Coach is started detached: give one time to reach its command
            if os.path.exists(self.marker):
                break
            time.sleep(0.1)
        got = open(self.marker).read() if os.path.exists(self.marker) else ''
        self.assertEqual(got, '', 'a test started an agent command from the environment')


class NoAgentsScrubsEachKey(unittest.TestCase):
    # written out here, not read from no_agents.AGENT_KEYS, so a key dropped there fails this test
    KEYS = ('COACH_CMD', 'ROLE_CMD', 'ROLE_MODELS', 'CODEX_BIN', 'NOTIFY_CMD', 'COACH_TRIGGER', 'COACH_START',
            'WATCH_FILES', 'WATCH_VERBOSE')

    def test_each_agent_key_is_removed_and_no_loop_env_is_read(self):
        code = (f'import sys, os, json; sys.path.insert(0, {TESTS!r}); import no_agents; '
                'print(json.dumps(dict(os.environ)))')
        env = dict(os.environ, LOOP_CONFIG='/some/loop.env', LOOP_ROLE='fixer', **{k: 'agent --go' for k in self.KEYS})
        r = sp.run([sys.executable, '-I', '-c', code], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout)
        self.assertEqual(sorted(k for k in self.KEYS if k in got), [])
        self.assertEqual(got.get('LOOP_CONFIG'), os.devnull)
        # LOOP_ROLE makes scripts/tools.py refuse inside a role: a refusal signal is never scrubbed
        self.assertEqual(got.get('LOOP_ROLE'), 'fixer')


# a module hands its environment to a child when it copies os.environ whole
COPIES_ENV = re.compile(r'dict\(os\.environ\b|os\.environ\.copy\(\)|\*\*os\.environ\b|os\.environ\.items\(\)')


def first_import(path):
    """The name of the first module a test file imports at top level ('' when none)."""
    with open(path) as f:
        tree = ast.parse(f.read(), path)
    for node in tree.body:
        if isinstance(node, ast.Import):
            return node.names[0].name
        if isinstance(node, ast.ImportFrom):
            return node.module or ''
    return ''


class EveryModuleThatCopiesTheEnvironmentScrubsIt(unittest.TestCase):
    def test_each_such_module_imports_no_agents_first(self):
        found, wrong = [], []
        for name in sorted(os.listdir(TESTS)):
            if not (name.startswith('test_') and name.endswith('.py')):
                continue
            path = os.path.join(TESTS, name)
            with open(path) as f:
                text = f.read()
            if COPIES_ENV.search(text):
                found.append(name)
                if first_import(path) != 'no_agents':
                    wrong.append(name)
        self.assertIn('test_coach_watch.py', found)
        self.assertEqual(wrong, [], 'these modules copy os.environ into a child; make `import no_agents` their '
                                    'first import (tests/no_agents.py)')

    def test_first_import_reads_the_first_top_level_import(self):
        p = os.path.join(tempfile.mkdtemp(), 'm.py')
        self.addCleanup(shutil.rmtree, os.path.dirname(p), True)
        with open(p, 'w') as f:
            f.write('"""doc"""\nimport os\nimport no_agents\n')
        self.assertEqual(first_import(p), 'os')


if __name__ == '__main__':
    unittest.main()
