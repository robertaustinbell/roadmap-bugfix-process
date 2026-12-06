"""ROLE_MODELS: a launcher and a model per role (v0.9.2). The parser, `loopenv.py check`, `loop.py preflight`,
`loop.py run-role` and its probe record, launchers/codex.sh and the --check mode of both kit launchers, and the
Coach's command in scripts/coach/watch.py. Stand-ins for `codex` and `claude`: no agent starts, no network."""
import json
import os
import shutil
import stat
import subprocess as sp
import sys
import tempfile
import textwrap
import unittest
import run_folder as RF  # a whole repo profile before each run-role --run start

os.environ['LOOP_CONFIG'] = os.devnull  # never read a real loop.env in tests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, 'scripts')
LOOP = os.path.join(SCRIPTS, 'loop.py')
LOOPENV = os.path.join(SCRIPTS, 'loopenv.py')
CODEX_SH = os.path.join(ROOT, 'launchers', 'codex.sh')
CLAUDE_SH = os.path.join(ROOT, 'launchers', 'claude-code.sh')
sys.path.insert(0, SCRIPTS)
import loopenv  # noqa: E402

# A stand-in for the Codex command line. `login status` answers from the file `signed-in` beside it. `exec` writes its
# arguments, its standard input and two variables to files beside it, prints the records `codex exec --json` prints,
# and writes the final reply to the file after -o.
CODEX = """#!{py}
import json, os, sys
d = os.path.dirname(os.path.abspath(__file__))
a = sys.argv[1:]
if a[:1] == ['--version']:
    print('codex-cli 0.0.0-stand-in'); sys.exit(0)
if a[:2] == ['login', 'status']:
    ok = os.path.exists(os.path.join(d, 'signed-in'))
    print('Logged in' if ok else 'Not logged in'); sys.exit(0 if ok else 1)
if a[:1] == ['exec']:
    json.dump(a, open(os.path.join(d, 'argv.json'), 'w'))
    open(os.path.join(d, 'stdin.txt'), 'w').write(sys.stdin.read())
    json.dump({{k: os.environ.get(k) for k in ('CODEX_HOME', 'LOOP_ROLE', 'GH_CONFIG_DIR')}},
              open(os.path.join(d, 'env.json'), 'w'))
    home = os.environ.get('CODEX_HOME') or ''
    open(os.path.join(d, 'home.txt'), 'w').write(' '.join(
        n + ('->' + os.readlink(os.path.join(home, n)) if os.path.islink(os.path.join(home, n)) else '')
        for n in sorted(os.listdir(home))) if os.path.isdir(home) else '')
    print(json.dumps({{'type': 'thread.started', 'thread_id': 't1'}}))
    print(json.dumps({{'type': 'item.completed', 'item': {{'id': 'i0', 'type': 'reasoning', 'text': 'thinking'}}}}))
    print(json.dumps({{'type': 'item.completed', 'item': {{'id': 'i1', 'type': 'command_execution', 'command': 'ls'}}}}))
    print(json.dumps({{'type': 'item.completed', 'item': {{'id': 'i2', 'type': 'agent_message', 'text': 'from stream'}}}}))
    print(json.dumps({{'type': 'turn.completed', 'usage': {{'input_tokens': 10, 'cached_input_tokens': 2, 'output_tokens': 3}}}}))
    open(a[a.index('-o') + 1], 'w').write('final reply')
    sys.exit(0)
sys.exit(9)
"""


def exe(path, body):
    with open(path, 'w') as f:
        f.write(body)
    os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)


class Parser(unittest.TestCase):
    def test_pairs_name_a_role_a_launcher_of_the_kit_and_a_model(self):
        pairs, probs = loopenv.role_models('hunter=codex:gpt-5.6-terra, fixer=claude-code:opus,coach=claude-code:fable')
        self.assertEqual(probs, [])
        self.assertEqual({r: (p.launcher, p.model) for r, p in pairs.items()},
                         {'hunter': ('codex', 'gpt-5.6-terra'), 'fixer': ('claude-code', 'opus'),
                          'coach': ('claude-code', 'fable')})
        self.assertEqual(pairs['hunter'].path, os.path.join(ROOT, 'launchers', 'codex.sh'))

    def test_each_way_of_writing_it_wrong_is_named(self):
        cases = {
            'hunter': 'ERROR: ROLE_MODELS: \'hunter\' is not role=launcher:model',
            'hunter=codex': 'is not role=launcher:model',
            'boss=codex:m1': 'unknown role',
            'hunter=codex:m1,hunter=claude-code:opus': 'the role hunter is named twice',
            'hunter=codex:': 'hunter has an empty model',
            'hunter=codex:a b': 'is not a plain model name',
            'hunter=../x:m1': 'is not a launcher name',
            'hunter=gemini:m1': 'MISSING: ROLE_MODELS: hunter=gemini: launchers/gemini.sh is not in the kit',
        }
        for text, want in cases.items():
            pairs, probs = loopenv.role_models(text)
            self.assertTrue(any(want in p for p in probs), (text, probs))
            self.assertTrue(all(p.startswith(('ERROR: ', 'MISSING: ')) for p in probs), probs)

    def test_unset_is_no_pair_and_no_problem(self):
        self.assertEqual(loopenv.role_models(''), ({}, []))

    def test_the_role_names_are_those_run_role_takes(self):
        import loop
        self.assertEqual(loopenv.ROLES_V09, loop.ROLES_V09)

    def test_both_kit_launchers_have_a_check_mode(self):
        for name in ('claude-code', 'codex'):
            self.assertTrue(loopenv.has_check_mode(os.path.join(ROOT, 'launchers', name + '.sh')), name)

    def test_a_launcher_without_a_check_mode_is_a_note_and_a_failed_check_is_missing(self):
        pairs, _ = loopenv.role_models('hunter=codex:m1,fixer=claude-code:opus')
        lines = loopenv.launcher_checks(pairs, run=lambda argv: (1, 'codex.sh: not signed in: x') if 'codex' in argv[0]
                                        else (0, 'ok'))
        self.assertEqual(lines, ['MISSING: ROLE_MODELS: launcher codex (for hunter): codex.sh: not signed in: x'])


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix='role-models-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bin = os.path.join(self.tmp, 'bin')
        os.makedirs(self.bin)
        self.codex = os.path.join(self.bin, 'codex-stand-in')
        exe(self.codex, CODEX.format(py=sys.executable))
        self.sign_in(True)

    def sign_in(self, yes):
        flag = os.path.join(self.bin, 'signed-in')
        if yes:
            open(flag, 'w').close()
        elif os.path.exists(flag):
            os.remove(flag)

    def seen(self, name):
        with open(os.path.join(self.bin, name)) as f:
            return json.load(f) if name.endswith('.json') else f.read()


class LoopenvCheck(Tmp):
    FULL = {'STATE_DIR': '/s', 'WORKDIR': '/w', 'GH_FORK_OWNER': 'bot1', 'OWNERS': 'owner1', 'MAINTAINER_LOGINS': 'maint1',
            'COACH_CMD': 'coach', 'ROLE_CMD': 'agent'}

    def check(self, **extra):
        cfg = os.path.join(self.tmp, 'loop.env')
        with open(cfg, 'w') as f:
            f.write(''.join(f'{k}={v}\n' for k, v in dict(self.FULL, **extra).items()))
        e = {'PATH': self.bin + os.pathsep + os.environ['PATH'], 'HOME': self.tmp, 'LOOP_CONFIG': cfg,
             'CODEX_BIN': self.codex}
        return sp.run([sys.executable, '-I', LOOPENV, 'check'], env=e, capture_output=True, text=True, timeout=60)

    def test_a_signed_in_launcher_passes(self):
        os.makedirs(os.path.join(self.tmp, '.codex'))
        open(os.path.join(self.tmp, '.codex', 'auth.json'), 'w').close()
        r = self.check(ROLE_MODELS='hunter=codex:m1')
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stdout + r.stderr)

    def test_the_launcher_check_gets_the_files_settings(self):
        os.makedirs(os.path.join(self.tmp, '.codex'))
        open(os.path.join(self.tmp, '.codex', 'auth.json'), 'w').close()
        cfg = os.path.join(self.tmp, 'loop.env')
        with open(cfg, 'w') as f:
            f.write(''.join(f'{k}={v}\n' for k, v in dict(self.FULL, ROLE_MODELS='hunter=codex:m1', CODEX_BIN=self.codex).items()))
        e = {'PATH': '/usr/bin:/bin', 'HOME': self.tmp, 'LOOP_CONFIG': cfg}      # CODEX_BIN only in the file
        r = sp.run([sys.executable, '-I', LOOPENV, 'check'], env=e, capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stdout + r.stderr)

    def test_a_launcher_not_signed_in_is_missing(self):
        self.sign_in(False)
        r = self.check(ROLE_MODELS='hunter=codex:m1')
        self.assertEqual(r.returncode, 1)
        self.assertIn('MISSING: ROLE_MODELS: launcher codex (for hunter): codex.sh: not signed in', r.stdout)

    def test_a_pair_written_wrong_is_an_error_line(self):
        r = self.check(ROLE_MODELS='boss=codex:m1')
        self.assertEqual(r.returncode, 1)
        self.assertTrue(r.stdout.startswith('ERROR: ROLE_MODELS: unknown role'), r.stdout)


class RunRoleRouting(Tmp):
    """run-role starts a role that ROLE_MODELS names through the kit's launcher, and only after its probe passed."""
    def setUp(self):
        super().setUp()
        self.sd = os.path.join(self.tmp, 'state')
        self.root = os.path.join(self.tmp, 'root')
        os.makedirs(self.sd)
        os.makedirs(self.root)
        self.agent_out = os.path.join(self.tmp, 'agent-argv.json')
        exe(os.path.join(self.bin, 'agent'), f'#!/bin/sh\n{sys.executable} -c "import json,sys; '
            f'json.dump(sys.argv[1:], open(\'{self.agent_out}\', \'w\'))" "$@"\n')
        self.prompt = os.path.join(self.sd, 'p.md')
        with open(self.prompt, 'w') as f:
            f.write('Report and stop.')
        self.env = {'PATH': self.bin + os.pathsep + os.environ['PATH'], 'HOME': self.tmp, 'LOOP_CONFIG': os.devnull,
                    'STATE_DIR': self.sd, 'ROOT': self.root, 'ROLE_CMD': 'agent', 'CODEX_BIN': self.codex,
                    'ROLE_MODELS': 'decider=codex:m1', **RF.READS}

    def loop(self, *args, **extra):
        RF.prepare(self.sd, args)
        return sp.run([sys.executable, '-I', LOOP, *args], env=dict(self.env, **extra), capture_output=True, text=True,
                      timeout=60)

    def start(self, role='decider', rid='decider-prove', *extra, **env):
        return self.loop('run-role', role, '--run', 'R1', '--id', rid, '--prompt-file', self.prompt, *extra, **env)

    def dispatch(self):
        with open(os.path.join(self.sd, 'runs', 'R1', 'dispatch.json')) as f:
            return json.load(f)['agents']

    def test_no_role_starts_on_a_launcher_before_its_probe_passed(self):
        r = self.start()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('no isolation probe of launcher codex is recorded as passed', r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.bin, 'argv.json')), 'nothing was started')

    def test_the_probe_starts_and_then_its_record_lets_roles_start(self):
        r = self.start('mapper', 'isolation-probe-codex', ROLE_MODELS='mapper=codex:m1,decider=codex:m1')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        RF.probe_log(os.path.join(self.sd, 'runs', 'R1'), 'codex', role='mapper')   # what the probe printed
        r = self.loop('probe-result', '--run', 'R1', '--launcher', 'codex', '--pass', '--note', 'gh signed out; push refused')
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.start()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        argv = self.seen('argv.json')
        self.assertEqual(argv[argv.index('-m') + 1], 'm1')
        self.assertEqual(argv[argv.index('--sandbox') + 1], 'workspace-write')
        last = self.dispatch()[-1]
        self.assertEqual((last['launcher'], last['model'], last['via']), ('codex', 'm1', 'ROLE_MODELS'))
        self.assertEqual(self.seen('env.json')['LOOP_ROLE'], 'decider')

    def test_model_on_the_command_line_wins_for_one_start(self):
        os.makedirs(os.path.join(self.sd, 'runs', 'R1'))
        RF.probe_log(os.path.join(self.sd, 'runs', 'R1'), 'codex')
        self.loop('probe-result', '--run', 'R1', '--launcher', 'codex', '--pass', '--note', 'ok')
        r = self.start('decider', 'decider-prove', '--model', 'm2')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        argv = self.seen('argv.json')
        self.assertEqual(argv[argv.index('-m') + 1], 'm2')
        self.assertEqual(self.dispatch()[-1]['via'], 'ROLE_MODELS and --model')

    def test_a_failed_probe_refuses_the_launcher(self):
        os.makedirs(os.path.join(self.sd, 'runs', 'R1'))
        self.loop('probe-result', '--run', 'R1', '--launcher', 'codex', '--fail', '--note', 'gh signed in as bot1')
        r = self.start()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('failed in this run', r.stderr)

    def test_a_role_not_listed_keeps_role_cmd_and_needs_no_probe(self):
        r = self.start('fixer', 'fix-1')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(self.agent_out) as f:
            self.assertEqual(json.load(f), ['Report and stop.'])
        last = self.dispatch()[-1]
        self.assertEqual((last['launcher'], last['model'], last['via']), ('agent', 'as ROLE_CMD has it', 'ROLE_CMD'))

    def test_a_kit_launcher_in_role_cmd_records_its_default_model(self):
        r = self.start('fixer', 'fix-1', ROLE_CMD=CLAUDE_SH + ' opus', PATH=self.bin + os.pathsep + '/usr/bin:/bin')
        self.assertEqual(self.dispatch()[-1]['model'], 'opus', r.stdout + r.stderr)
        self.assertEqual(self.dispatch()[-1]['launcher'], 'claude-code')

    def test_role_models_written_wrong_starts_nothing(self):
        r = self.start(ROLE_MODELS='decider=codex:')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('ROLE_MODELS cannot be used', r.stderr)

    def test_a_v031_round_does_not_read_role_models(self):
        r = self.loop('run-role', 'decider', '--round', 'R0', '--prompt-file', self.prompt)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.exists(self.agent_out))

    def test_probe_result_needs_a_run_folder_one_answer_and_a_note(self):
        self.assertIn('no run folder', self.loop('probe-result', '--run', 'R9', '--launcher', 'codex', '--pass',
                                                 '--note', 'x').stderr)
        os.makedirs(os.path.join(self.sd, 'runs', 'R1'))
        self.assertIn('exactly one', self.loop('probe-result', '--run', 'R1', '--launcher', 'codex', '--note', 'x').stderr)
        self.assertIn('--note', self.loop('probe-result', '--run', 'R1', '--launcher', 'codex', '--pass').stderr)
        self.assertIn('launcher name', self.loop('probe-result', '--run', 'R1', '--launcher', '../x', '--pass',
                                                 '--note', 'x').stderr)

    def test_role_models_lines_are_in_preflight(self):
        r = self.loop('preflight', '--offline', ROLE_MODELS='boss=codex:m1,hunter=gemini:m1')
        lines = r.stdout.splitlines()
        self.assertEqual(r.returncode, 1)
        self.assertTrue(lines[0].startswith('ERROR: ROLE_MODELS: unknown role'), r.stdout)
        self.assertIn('MISSING: ROLE_MODELS: hunter=gemini: launchers/gemini.sh is not in the kit or is not executable', lines)

    def test_a_launcher_not_signed_in_is_missing_in_preflight(self):
        self.sign_in(False)
        r = self.loop('preflight', '--offline', ROLE_MODELS='hunter=codex:m1')
        self.assertIn('MISSING: ROLE_MODELS: launcher codex (for hunter): codex.sh: not signed in', r.stdout)


class CodexLauncher(Tmp):
    """launchers/codex.sh: what it hands to `codex exec`, checked against the stand-in."""
    def setUp(self):
        super().setUp()
        self.root = os.path.join(self.tmp, 'root')
        self.home = os.path.join(self.tmp, 'home')
        os.makedirs(self.root)
        os.makedirs(os.path.join(self.home, '.codex'))
        open(os.path.join(self.home, '.codex', 'auth.json'), 'w').close()
        # what loop.py run-role sets for a role, by name; the launcher refuses without them
        self.env = {'PATH': os.environ['PATH'], 'HOME': self.home, 'ROOT': self.root, 'CODEX_BIN': self.codex,
                    'GH_CONFIG_DIR': os.path.join(self.tmp, '.no-gh'), 'GH_PROMPT_DISABLED': '1', 'GIT_CONFIG_COUNT': '1',
                    'GIT_CONFIG_KEY_0': 'credential.helper', 'GIT_CONFIG_VALUE_0': '', 'LOOP_CONFIG': os.devnull}

    def start(self, *args, **env):
        p = sp.run(['bash', CODEX_SH, *args], capture_output=True, text=True, env=dict(self.env, **env), timeout=60,
                   cwd=self.root)
        return p.returncode, p.stdout + p.stderr

    def test_the_agent_runs_sandboxed_headless_with_no_web_and_no_sub_agents(self):
        rc, out = self.start('m1', '-starts with a dash')
        self.assertEqual(rc, 0, out)
        argv = self.seen('argv.json')
        self.assertEqual(argv[:2], ['exec', '--json'])
        self.assertEqual(argv[argv.index('--sandbox') + 1], 'workspace-write')
        self.assertEqual(argv[argv.index('-m') + 1], 'm1')
        self.assertEqual(argv[-1], '-', 'the prompt goes in on standard input')
        self.assertEqual(self.seen('stdin.txt').strip(), '-starts with a dash')
        for flag in ('--skip-git-repo-check', '--ephemeral', '--ignore-user-config', '--ignore-rules'):
            self.assertIn(flag, argv)
        for cfg in ('approval_policy="never"', 'web_search="disabled"', 'sandbox_workspace_write.network_access=false',
                    'project_doc_max_bytes=0'):
            self.assertIn(cfg, argv)
        disabled = {argv[i + 1] for i, a in enumerate(argv) if a == '--disable'}
        self.assertLessEqual({'multi_agent', 'apps', 'plugins', 'hooks', 'goals'}, disabled)
        self.assertIn('allow_login_shell=false', argv)
        self.assertIn(self.root, [argv[i + 1] for i, a in enumerate(argv) if a == '--add-dir'])
        self.assertEqual(argv[argv.index('-C') + 1], self.root)

    def test_each_start_has_its_own_codex_home_with_only_a_link_to_the_sign_in_removed_after(self):
        rc, out = self.start('a prompt')
        self.assertEqual(rc, 0, out)
        homes = os.path.join(self.root, 'role-runs', '.codex-home')
        role_home = self.seen('env.json')['CODEX_HOME']
        self.assertEqual(os.path.dirname(role_home), homes)
        self.assertEqual(self.seen('home.txt').split(), ['auth.json->' + os.path.join(self.home, '.codex', 'auth.json')])
        self.assertEqual(os.listdir(homes), [], 'the home of a start is removed when the agent ends')

    def test_the_summary_names_model_tools_steps_and_the_final_reply(self):
        rc, out = self.start('m1', 'a prompt')
        self.assertEqual(rc, 0, out)
        self.assertIn('codex.sh: stream log ' + os.path.join(self.root, 'role-runs'), out)
        self.assertIn('codex.sh: model m1', out)
        self.assertIn('codex.sh: tools used: shell commands 1, file changes 0, MCP calls 0, web searches 0', out)
        self.assertRegex(out, r'codex\.sh: turns not reported \| steps 2 \| wall seconds \d+ \| ended as completed')
        self.assertIn('codex.sh: tokens in 10 (cached 2) out 3', out)
        self.assertIn('\nfinal reply\n', out)
        self.assertIn('codex.sh: agent exit code 0', out)
        rc, out = self.start('a prompt')
        self.assertIn("codex.sh: model Codex's default (the stream does not name it)", out)

    def test_it_refuses_outside_the_environment_run_role_builds(self):
        rc, out = self.start('a prompt', GH_PROMPT_DISABLED='')
        self.assertEqual(rc, 2, out)
        self.assertIn('was not started by scripts/loop.py run-role', out)
        rc, out = self.start('a prompt', GH_TOKEN='x')
        self.assertEqual(rc, 2, out)
        self.assertFalse(os.path.exists(os.path.join(self.bin, 'argv.json')), 'the agent was not started')

    def test_a_missing_codex_is_exit_127(self):
        rc, out = self.start('a prompt', CODEX_BIN=os.path.join(self.tmp, 'nothing'))
        self.assertEqual(rc, 127, out)

    def test_check_says_installed_and_signed_in_or_why_not(self):
        rc, out = self.start('--check', GH_PROMPT_DISABLED='')
        self.assertEqual((rc, out.strip()), (0, 'codex.sh: ok: codex-cli 0.0.0-stand-in, signed in'))
        self.sign_in(False)
        rc, out = self.start('--check')
        self.assertEqual(rc, 1)
        self.assertIn('not signed in', out)
        self.sign_in(True)
        os.remove(os.path.join(self.home, '.codex', 'auth.json'))
        rc, out = self.start('--check')
        self.assertEqual(rc, 1)
        self.assertIn('no sign-in file', out)
        rc, out = self.start('--check', CODEX_BIN='', PATH='/usr/bin:/bin')
        self.assertEqual(rc, 1)
        self.assertIn('not installed', out)
        self.assertFalse(os.path.exists(os.path.join(self.bin, 'argv.json')), 'no agent was started')


class ClaudeCheck(Tmp):
    def test_check_starts_no_agent_and_says_signed_in_or_not(self):
        exe(os.path.join(self.bin, 'claude'), textwrap.dedent(f"""\
            #!/bin/sh
            case "$1 $2" in
              "--version ") echo "9.9.9 (stand-in)" ;;
              "auth status") test -e {self.bin}/signed-in ;;
              *) touch {self.bin}/started; exit 9 ;;
            esac
        """))
        e = {'PATH': self.bin + os.pathsep + '/usr/bin:/bin', 'HOME': self.tmp}
        r = sp.run(['bash', CLAUDE_SH, '--check'], env=e, capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'claude-code.sh: ok: claude 9.9.9 (stand-in), signed in'))
        self.sign_in(False)
        r = sp.run(['bash', CLAUDE_SH, '--check'], env=e, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 1)
        self.assertIn('not signed in', r.stdout)
        r = sp.run(['bash', CLAUDE_SH, '--check'], env=dict(e, PATH='/usr/bin:/bin'), capture_output=True, text=True,
                   timeout=60)
        self.assertEqual(r.returncode, 1)
        self.assertIn('not installed', r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.bin, 'started')))


class CoachCommand(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, os.path.join(SCRIPTS, 'coach'))
        import watch
        self.W = watch
        self.old = {k: os.environ.get(k) for k in ('ROLE_MODELS', 'COACH_CMD')}
        self.addCleanup(self.restore)

    def restore(self):
        for k, v in self.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_role_models_names_the_coachs_launcher_and_model(self):
        os.environ.update(ROLE_MODELS='coach=claude-code:fable,hunter=codex:m1', COACH_CMD='other "x"')
        argv, why = self.W.coach_argv()
        self.assertEqual(argv, [os.path.join(ROOT, 'launchers', 'claude-code.sh'), 'fable',
                                f'Read and follow {os.path.join(ROOT, "agents", "coach.md")} exactly.'])

    def test_without_a_coach_pair_coach_cmd_is_used_as_before(self):
        os.environ.update(ROLE_MODELS='hunter=codex:m1', COACH_CMD='other "read the page"')
        self.assertEqual(self.W.coach_argv(), (['other', 'read the page'], ''))
        os.environ.pop('COACH_CMD')
        self.assertEqual(self.W.coach_argv(), ([], 'COACH_CMD not set'))

    def test_role_models_written_wrong_starts_no_coach(self):
        os.environ.update(ROLE_MODELS='coach=claude-code:', COACH_CMD='other')
        argv, why = self.W.coach_argv()
        self.assertEqual(argv, [])
        self.assertIn('ROLE_MODELS is written wrong', why)


if __name__ == '__main__':
    unittest.main()
