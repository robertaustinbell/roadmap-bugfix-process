"""launchers/claude-code.sh: what it hands to `claude`, checked against a stand-in. No agent is started here."""
import json
import os
import shutil
import subprocess as sp
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAUNCHER = os.path.join(ROOT, 'launchers', 'claude-code.sh')
# A stand-in for the agent command: it writes its arguments and its standard input to files, and prints the two
# stream records the launcher's summary reads.
STAND_IN = """#!{py}
import json, os, sys
d = os.path.dirname(os.path.abspath(__file__))
json.dump(sys.argv[1:], open(os.path.join(d, 'argv.json'), 'w'))
open(os.path.join(d, 'stdin.txt'), 'w').write(sys.stdin.read())
print(json.dumps({{'type': 'system', 'subtype': 'init', 'model': 'stand-in', 'tools': ['Bash', 'Read']}}))
print(json.dumps({{'type': 'result', 'subtype': 'success', 'num_turns': 1, 'duration_ms': 1000, 'result': 'done'}}))
"""


class Launcher(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix='launcher-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bin = os.path.join(self.tmp, 'bin')
        os.makedirs(self.bin)
        with open(os.path.join(self.bin, 'claude'), 'w') as f:
            f.write(STAND_IN.format(py=sys.executable))
        os.chmod(os.path.join(self.bin, 'claude'), 0o755)
        # what loop.py run-role sets for a role, by name; the launcher refuses without them
        self.env = {'PATH': self.bin + os.pathsep + os.environ['PATH'], 'HOME': self.tmp, 'ROOT': self.tmp,
                    'GH_CONFIG_DIR': os.path.join(self.tmp, '.no-gh'), 'GH_PROMPT_DISABLED': '1', 'GIT_CONFIG_COUNT': '1',
                    'GIT_CONFIG_KEY_0': 'credential.helper', 'GIT_CONFIG_VALUE_0': '', 'LOOP_CONFIG': os.devnull}

    def start(self, *args, **env):
        p = sp.run(['bash', LAUNCHER, *args], capture_output=True, text=True, env=dict(self.env, **env), timeout=60)
        return p.returncode, p.stdout + p.stderr

    def argv(self):
        with open(os.path.join(self.bin, 'argv.json')) as f:
            return json.load(f)

    def test_the_agent_is_started_with_attribution_off_and_the_six_tools(self):
        rc, out = self.start('opus', 'Read and follow the page.')
        self.assertEqual(rc, 0, out)
        argv = self.argv()
        settings = json.loads(argv[argv.index('--settings') + 1])
        self.assertEqual(settings, {'attribution': {'commit': '', 'pr': ''}})      # no trailer, no "Generated with" line
        self.assertEqual(argv[argv.index('--tools') + 1], 'Bash,Read,Edit,Write,Glob,Grep')
        for flag in ('-p', '--strict-mcp-config', '--safe-mode', '--dangerously-skip-permissions'):
            self.assertIn(flag, argv)
        self.assertEqual(argv[argv.index('--model') + 1], 'opus')
        self.assertNotIn('Read and follow the page.', argv, 'the prompt goes in on standard input')
        with open(os.path.join(self.bin, 'stdin.txt')) as f:
            self.assertEqual(f.read().strip(), 'Read and follow the page.')
        self.assertIn('claude-code.sh: turns 1 | wall seconds 1 | ended as success', out)

    def stand_in(self, *records):
        """the agent stand-in prints these stream records, one JSON record per line, and nothing else"""
        body = '#!{py}\nimport json\nfor r in {recs!r}:\n    print(json.dumps(r))\n'.format(py=sys.executable, recs=list(records))
        with open(os.path.join(self.bin, 'claude'), 'w') as f:
            f.write(body)

    def test_the_summary_sums_turns_and_time_over_every_result_record(self):
        """A stream can hold several result records (the agent goes on after a background task ends): the summary
        line sums num_turns and duration_ms over all of them; the reply and the end are the last record's
        (self-run R20261205-4: one Fixer printed 6 turns and 138 s for 93 turns and 71 minutes)."""
        init = {'type': 'system', 'subtype': 'init', 'model': 'stand-in', 'tools': ['Bash']}
        self.stand_in(init,
                      {'type': 'result', 'subtype': 'success', 'num_turns': 2, 'duration_ms': 1000, 'result': 'reply one'},
                      {'type': 'result', 'subtype': 'success', 'num_turns': 5, 'duration_ms': 2400, 'result': 'reply two'},
                      {'type': 'result', 'subtype': 'error_max_turns', 'num_turns': 3, 'duration_ms': 60000, 'result': 'reply three'})
        rc, out = self.start('opus', 'Read and follow the page.')
        self.assertEqual(rc, 0, out)
        self.assertIn('claude-code.sh: turns 10 | wall seconds 63 | ended as error_max_turns', out)
        self.assertEqual(out.count('claude-code.sh: turns '), 1, out)
        self.assertIn('\nreply three\n', out)
        self.assertNotIn('reply one', out); self.assertNotIn('reply two', out)
        # one record that does not report a count: that count is not reported, never a smaller sum
        self.stand_in(init, {'type': 'result', 'subtype': 'success', 'num_turns': 2, 'duration_ms': 1000, 'result': 'a'},
                      {'type': 'result', 'subtype': 'success', 'duration_ms': 1000, 'result': 'b'})
        rc, out = self.start('opus', 'Read and follow the page.')
        self.assertIn('claude-code.sh: turns not reported | wall seconds 2 | ended as success', out)
        self.stand_in(init, {'type': 'result', 'subtype': 'success', 'num_turns': 2, 'result': 'a'},
                      {'type': 'result', 'subtype': 'success', 'num_turns': 1, 'duration_ms': 1000, 'result': 'b'})
        rc, out = self.start('opus', 'Read and follow the page.')
        self.assertIn('claude-code.sh: turns 3 | wall seconds not reported | ended as success', out)

    def test_it_refuses_outside_the_environment_run_role_builds(self):
        rc, out = self.start('a prompt', GH_PROMPT_DISABLED='')
        self.assertEqual(rc, 2, out)
        self.assertIn('was not started by scripts/loop.py run-role', out)
        rc, out = self.start('a prompt', GH_TOKEN='x')
        self.assertEqual(rc, 2, out)
        self.assertFalse(os.path.exists(os.path.join(self.bin, 'argv.json')), 'the agent was not started')


if __name__ == '__main__':
    unittest.main()
