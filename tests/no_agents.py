"""Imported first by every test module that hands its environment to a child process.

Self-run R20261204-3: run with a run's loop.env values exported, the tests of the Coach watch and the session
reached scripts/coach/watch.py `tick`, and ROLE_MODELS (coach=claude-code:<model>) won over the tests' stand-in
COACH_CMD, so each such test started a real Coach agent: 21 in that run, 24 in round 2.

Here every key that names an agent command, a launcher or a Coach start is removed from this process's environment
before any test runs, and LOOP_CONFIG is pointed at an empty file, so no setting comes back from a loop.env either.
Forced, not defaulted: what the person running the tests has set must never reach them. A test that needs one of
these keys sets it to a stand-in in its own child's environment (tests/test_tests_start_no_agent.py checks both).
"""
import os

AGENT_KEYS = (
    'COACH_CMD', 'ROLE_CMD', 'ROLE_MODELS',          # the commands that start an agent (scripts/loopenv.py)
    'CODEX_BIN', 'NOTIFY_CMD',                        # a launcher's command line; a command run on a notice
    'COACH_TRIGGER', 'COACH_START',                   # set only by watch.py for the Coach it starts
    'WATCH_FILES', 'WATCH_VERBOSE', 'LOOP_ROLE',
)

for _key in AGENT_KEYS:
    os.environ.pop(_key, None)
os.environ['LOOP_CONFIG'] = os.devnull
