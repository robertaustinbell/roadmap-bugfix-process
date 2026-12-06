"""loop.py: preflight, reconcile, adopt, and the role launcher's environment."""
import no_agents  # noqa: F401  (first: no agent command from the environment reaches a test)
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
LOOP = os.path.join(ROOT, 'scripts', 'loop.py')


def exe(path, body):
    with open(path, 'w') as f:
        f.write('#!/bin/sh\n' + textwrap.dedent(body))
    os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bin = os.path.join(self.tmp, 'bin')
        os.makedirs(self.bin)
        self.sd = os.path.join(self.tmp, 'state')
        # gh answers from files the test writes
        exe(os.path.join(self.bin, 'gh'), f"""
            case "$1 $2" in
              "pr list") cat {self.tmp}/open.json ;;
              "api user") echo loopbot ;;
              "api repos/up/repo") cat {self.tmp}/perms.json ;;
              *) echo "unexpected gh $*" >&2; exit 9 ;;
            esac
        """)
        with open(os.path.join(self.tmp, 'open.json'), 'w') as f:
            f.write('[{"number": 5}, {"number": 6}]')
        with open(os.path.join(self.tmp, 'perms.json'), 'w') as f:
            f.write('{"admin": false, "maintain": false, "push": false, "pull": true}')
        self.env = {'PATH': self.bin + ':' + os.environ['PATH'], 'HOME': self.tmp, 'LOOP_CONFIG': os.devnull,
                    'STATE_DIR': self.sd, 'UPSTREAM_REPO': 'up/repo', 'GH_FORK_OWNER': 'loopbot',
                    'OWNERS': 'austin', 'MAINTAINER_LOGINS': 'brad', **RF.READS}

    def run_(self, *args, **extra):
        RF.prepare(self.sd, args)
        return sp.run([sys.executable, '-I', LOOP, *args], env=dict(self.env, **extra),
                      capture_output=True, text=True, timeout=60)


class Reconcile(Base):
    def test_a_new_state_folder_cannot_hide_open_prs(self):
        r = self.run_('reconcile')
        self.assertEqual(r.returncode, 1)
        self.assertIn('#5, #6', r.stdout)

    def test_recorded_and_adopted_prs_are_known(self):
        self.assertEqual(self.run_('record-pr', 'R1', '5').returncode, 0)
        self.assertEqual(self.run_('reconcile').returncode, 1)
        self.assertNotEqual(self.run_('adopt', '--by', 'mallory', '--label', 'x', '6').returncode, 0)
        self.assertEqual(self.run_('adopt', '--by', 'austin', '--label', 'Nov 2 driver', '6').returncode, 0)
        self.assertEqual(self.run_('reconcile').returncode, 0)

    def test_gh_failure_is_a_problem_not_a_pass(self):
        exe(os.path.join(self.bin, 'gh'), 'echo boom >&2; exit 1\n')
        r = self.run_('reconcile')
        self.assertEqual(r.returncode, 1)
        self.assertIn('could not list', r.stdout)


class Preflight(Base):
    def test_lists_every_missing_piece_at_once(self):
        r = self.run_('preflight', '--offline', '--finders', 'fmsm,trail-of-bits')
        self.assertEqual(r.returncode, 1)
        for want in ('WORKDIR is not set', 'COACH_CMD is not set', 'ROLE_CMD is not set',
                     'fmsm: its pinned tool', 'trail-of-bits: its pinned tool'):
            self.assertIn(want, r.stdout)

    def test_write_access_to_upstream_is_refused(self):
        with open(os.path.join(self.tmp, 'perms.json'), 'w') as f:
            f.write('{"admin": false, "maintain": false, "push": true}')
        r = self.run_('preflight', '--finders', '')
        self.assertIn('can write to up/repo', r.stdout)

    def test_wrong_gh_account_and_unknown_prs_are_reported(self):
        r = self.run_('preflight', '--finders', '', GH_FORK_OWNER='someoneelse')
        self.assertIn('signed in as loopbot', r.stdout)


class LoopenvCheckDryRun(unittest.TestCase):
    """loopenv.py check: GH_FORK_OWNER is not required under NO_FETCH=1 and PUBLISH=off (cold-start run R20261203-1)."""
    FULL = {'STATE_DIR': '/s', 'WORKDIR': '/w', 'OWNERS': 'owner1', 'MAINTAINER_LOGINS': 'maint1', 'COACH_CMD': 'coach',
            'ROLE_CMD': 'agent'}

    def check(self, file_text, **env):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        cfg = os.path.join(tmp, 'loop.env')
        with open(cfg, 'w') as f:
            f.write(file_text)
        e = {'PATH': os.environ['PATH'], 'HOME': tmp, 'LOOP_CONFIG': cfg, **env}
        return sp.run([sys.executable, '-I', os.path.join(ROOT, 'scripts', 'loopenv.py'), 'check'], env=e,
                      capture_output=True, text=True, timeout=60)

    def text(self, **extra):
        return ''.join(f'{k}={v}\n' for k, v in dict(self.FULL, **extra).items())

    def test_a_dry_run_in_the_file_needs_no_fork_owner(self):
        r = self.check(self.text(NO_FETCH='1', PUBLISH='off'))
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stdout)

    def test_the_environment_can_make_the_dry_run(self):
        r = self.check(self.text(), NO_FETCH='1', PUBLISH='OFF')
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_either_setting_alone_still_needs_it(self):
        for extra in ({'NO_FETCH': '1'}, {'PUBLISH': 'off'}, {'NO_FETCH': '0', 'PUBLISH': 'off'}):
            r = self.check(self.text(**extra))
            self.assertEqual((r.returncode, r.stdout.strip()), (1, 'missing: GH_FORK_OWNER'), extra)

    def test_a_dry_run_still_needs_every_other_required_key(self):
        r = self.check('NO_FETCH=1\nPUBLISH=off\n')
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout.strip(), 'missing: STATE_DIR, WORKDIR, OWNERS, MAINTAINER_LOGINS, COACH_CMD, ROLE_CMD')


class ReadyBase(Base):
    """A machine on which preflight prints `ready`: a clone with both remotes, stand-in tools, the scanner folder."""
    def setUp(self):
        super().setUp()
        self.wd = os.path.join(self.tmp, 'clone')
        sp.run(['git', 'init', '-q', self.wd], check=True)
        sp.run(['git', '-C', self.wd, 'remote', 'add', 'upstream', 'https://github.com/up/repo'], check=True)
        sp.run(['git', '-C', self.wd, 'remote', 'add', 'origin', 'https://github.com/loopbot/repo'], check=True)
        for name in ('gitleaks', 'agent', 'coach'):
            exe(os.path.join(self.bin, name), 'exit 0\n')
        exe(os.path.join(self.bin, 'openssl'), 'echo "OpenSSL 3.5.9 1 Jan 2026"\n')
        self.root = os.path.join(self.tmp, 'root')
        self.scanner = os.path.join(self.root, 'tools', 'gitleaks')
        os.makedirs(self.scanner)
        exe(os.path.join(self.scanner, 'gitleaks'), 'exit 0\n')
        self.write_hash()
        with open(os.path.join(self.tmp, 'open.json'), 'w') as f:
            f.write('[]')
        self.env.update(WORKDIR=self.wd, ROOT=self.root, COACH_CMD='coach "read the page"', ROLE_CMD='agent -p')

    def write_hash(self):
        import hashlib
        with open(os.path.join(self.scanner, 'gitleaks'), 'rb') as f:
            digest = hashlib.sha256(f.read()).hexdigest()
        with open(os.path.join(self.scanner, 'gitleaks.sha256'), 'w') as f:
            f.write(digest + '  gitleaks\n')

    def pre(self, *args, **extra):
        r = self.run_('preflight', *args, **extra)
        lines = r.stdout.splitlines()
        return r, [ln for ln in lines if ln.startswith('MISSING: ')], [ln for ln in lines if ln.startswith('NOTE: ')]


class PreflightV09(ReadyBase):
    def test_a_complete_machine_is_ready_without_any_finder_tool(self):
        # the four v0.3.1 finder tools are not asked for unless --finders names them
        r, missing, notes = self.pre()
        self.assertEqual((r.returncode, missing), (0, []), r.stdout)
        self.assertEqual(r.stdout.splitlines()[-1], 'ready')
        self.assertTrue(any('METHOD_TOOLS is not set' in n for n in notes), r.stdout)

    def test_output_is_missing_lines_then_note_lines_then_the_summary(self):
        r, missing, notes = self.pre(ROLE_CMD='')
        lines = r.stdout.splitlines()
        self.assertEqual(r.returncode, 1)
        self.assertEqual(lines, missing + notes + [lines[-1]])
        self.assertTrue(missing and notes)
        self.assertIn('1 problem(s)', lines[-1])

    def test_a_named_finder_tool_is_still_checked(self):
        r, missing, _ = self.pre('--finders', 'fmsm')
        self.assertEqual(r.returncode, 1)
        self.assertIn('fmsm: its pinned tool', missing[0])

    def test_method_tools_are_checked_when_listed(self):
        there = os.path.join(self.tmp, 'a-skill-folder')
        os.makedirs(there)
        r, missing, notes = self.pre(METHOD_TOOLS=f'agent, {there}, no-such-tool-xyz')
        self.assertEqual(r.returncode, 1)
        self.assertEqual(len(missing), 1, r.stdout)
        self.assertIn('METHOD_TOOLS: no-such-tool-xyz', missing[0])
        self.assertFalse(any('METHOD_TOOLS is not set' in n for n in notes))
        self.assertEqual(self.pre(METHOD_TOOLS=f'agent,{there}')[0].returncode, 0)

    def test_no_fetch_expects_no_remote_and_calls_no_gh(self):
        exe(os.path.join(self.bin, 'gh'), f'echo called >> {self.tmp}/gh-calls; exit 1\n')
        for remote in ('upstream', 'origin'):
            sp.run(['git', '-C', self.wd, 'remote', 'remove', remote], check=True)
        r, missing, notes = self.pre(NO_FETCH='1')
        self.assertEqual((r.returncode, missing), (0, []), r.stdout)
        self.assertTrue(any('NO_FETCH=1' in n and 'remotes' in n for n in notes))
        self.assertTrue(any('gh was not called' in n for n in notes))
        rec = self.run_('reconcile', NO_FETCH='1')
        self.assertEqual(rec.returncode, 0)
        self.assertIn('NOTE: NO_FETCH=1', rec.stdout)
        self.assertNotIn('every open PR is known', rec.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, 'gh-calls')))
        # without the setting the same clone is not ready
        self.assertEqual(self.pre()[0].returncode, 1)

    def test_a_dry_run_needs_no_fork_owner(self):
        # cold-start run R20261203-1: a local copy with no fork had to invent a GH_FORK_OWNER for preflight
        for remote in ('upstream', 'origin'):
            sp.run(['git', '-C', self.wd, 'remote', 'remove', remote], check=True)
        r, missing, notes = self.pre(NO_FETCH='1', PUBLISH='off', GH_FORK_OWNER='')
        self.assertEqual((r.returncode, missing), (0, []), r.stdout)
        self.assertTrue(any(n.startswith('NOTE: GH_FORK_OWNER is not set') for n in notes), r.stdout)
        # either setting alone still needs it, and so does MAINTAINER_LOGINS on a dry run
        r, missing, _ = self.pre(NO_FETCH='1', GH_FORK_OWNER='')
        self.assertIn('MISSING: GH_FORK_OWNER is not set (loop.env)', missing)
        r, missing, _ = self.pre(NO_FETCH='1', PUBLISH='off', MAINTAINER_LOGINS='')
        self.assertIn('MISSING: MAINTAINER_LOGINS is not set (loop.env)', missing)

    def test_no_fetch_on_the_default_repository_says_openssl_was_not_checked_and_why(self):
        for remote in ('upstream', 'origin'):
            sp.run(['git', '-C', self.wd, 'remote', 'remove', remote], check=True)
        r, missing, notes = self.pre(NO_FETCH='1', UPSTREAM_REPO='')
        self.assertEqual((r.returncode, missing), (0, []), r.stdout)
        self.assertTrue(any('OpenSSL was not checked: NEEDS_OPENSSL is unset and NO_FETCH=1' in n for n in notes), r.stdout)
        exe(os.path.join(self.bin, 'openssl'), 'echo "LibreSSL 3.3.6"\n')
        r, missing, _ = self.pre(NO_FETCH='1', UPSTREAM_REPO='', NEEDS_OPENSSL='1')     # a local copy that says it needs it
        self.assertTrue(any('OpenSSL 3 or later' in m for m in missing), r.stdout)

    def test_attribution_is_not_a_v09_note(self):
        # 2026-12-02, dry run R20261202-1: preflight noted ATTRIBUTION, a key only the v0.3.1 driver read (now removed)
        r, _, notes = self.pre(ATTRIBUTION='')
        self.assertFalse(any('ATTRIBUTION' in n for n in notes), r.stdout)

    def test_a_publish_ledger_inside_the_kit_is_a_note(self):
        _, _, notes = self.pre()
        self.assertTrue(any(n.startswith('NOTE: PUBLISH_LEDGER_DIR is not set') for n in notes), notes)
        _, _, notes = self.pre(PUBLISH_LEDGER_DIR=os.path.join(self.tmp, 'publish'))
        self.assertFalse(any('PUBLISH_LEDGER_DIR' in n for n in notes), notes)

    def test_publish_off_makes_a_missing_origin_and_unknown_prs_notes(self):
        sp.run(['git', '-C', self.wd, 'remote', 'remove', 'origin'], check=True)
        with open(os.path.join(self.tmp, 'open.json'), 'w') as f:
            f.write('[{"number": 5}, {"number": 6}]')
        r, missing, _ = self.pre()
        self.assertEqual(r.returncode, 1)
        self.assertEqual(len(missing), 2, r.stdout)
        r, missing, notes = self.pre(PUBLISH='off')
        self.assertEqual((r.returncode, missing), (0, []), r.stdout)
        self.assertTrue(any('no `origin` remote' in n for n in notes))
        self.assertTrue(any('#5, #6' in n for n in notes))
        rec = self.run_('reconcile', PUBLISH='off')
        self.assertEqual(rec.returncode, 0)
        self.assertTrue(rec.stdout.startswith('NOTE: 2 open PR(s)'), rec.stdout)

    def test_publish_off_does_not_excuse_a_wrong_origin_a_missing_upstream_or_a_failed_read(self):
        sp.run(['git', '-C', self.wd, 'remote', 'set-url', 'origin', 'https://github.com/other/repo'], check=True)
        sp.run(['git', '-C', self.wd, 'remote', 'remove', 'upstream'], check=True)
        r, missing, _ = self.pre(PUBLISH='off')
        self.assertEqual(r.returncode, 1)
        self.assertTrue(any('remote origin' in m for m in missing) and any('remote upstream' in m for m in missing))
        exe(os.path.join(self.bin, 'gh'), 'echo boom >&2; exit 1\n')
        rec = self.run_('reconcile', PUBLISH='off')
        self.assertEqual(rec.returncode, 1)
        self.assertIn('could not list', rec.stdout)

    def test_publish_takes_on_or_off_only(self):
        r, missing, _ = self.pre(PUBLISH='maybe')
        self.assertEqual(r.returncode, 1)
        self.assertIn('PUBLISH must be on or off', missing[0])
        self.assertEqual(self.pre(PUBLISH='on')[0].returncode, 0)

    def test_the_message_says_whose_prs_are_listed_and_what_adopt_means(self):
        with open(os.path.join(self.tmp, 'open.json'), 'w') as f:
            f.write('[{"number": 5}]')
        out = self.run_('reconcile').stdout
        for want in ('opened by GH_FORK_OWNER (loopbot)', 'other contributors', 'changes nothing on GitHub', 'loop.py adopt --by'):
            self.assertIn(want, out)

    def test_openssl_3_or_later_only_where_the_repository_needs_it(self):
        four = 'echo "OpenSSL 4.1.0 1 Jan 2026"\n'
        libre = 'echo "LibreSSL 3.3.6"\n'
        one = 'echo "OpenSSL 1.1.1w 11 Sep 2023"\n'
        for body, setting, ready in ((four, '1', True), (libre, '1', False), (one, '1', False), (libre, '0', True),
                                     (libre, '', True)):
            with self.subTest(body=body, setting=setting):
                exe(os.path.join(self.bin, 'openssl'), body)
                r, missing, notes = self.pre(NEEDS_OPENSSL=setting)
                self.assertEqual(r.returncode == 0, ready, r.stdout)
                if not ready:
                    self.assertIn('OpenSSL 3 or later', missing[0])
                if setting != '1':
                    self.assertTrue(any('OpenSSL was not checked' in n for n in notes))
        # unset, the default repository needs it
        r, missing, _ = self.pre(UPSTREAM_REPO='')
        self.assertTrue(any('OpenSSL 3 or later' in m for m in missing), r.stdout)
        self.assertIn('NEEDS_OPENSSL must be 1 or 0', self.pre(NEEDS_OPENSSL='yes')[1][0])

    def test_the_publishers_scanner_folder_is_checked(self):
        os.rename(os.path.join(self.scanner, 'gitleaks.sha256'), os.path.join(self.scanner, 'kept'))
        r, missing, _ = self.pre()
        self.assertEqual(r.returncode, 1)
        self.assertIn('secret scanner is not installed', missing[0])
        os.rename(os.path.join(self.scanner, 'kept'), os.path.join(self.scanner, 'gitleaks.sha256'))
        exe(os.path.join(self.scanner, 'gitleaks'), 'exit 0 # changed after the hash was written\n')
        r, missing, _ = self.pre()
        self.assertEqual(r.returncode, 1)
        self.assertIn('does not match gitleaks.sha256', missing[0])
        self.write_hash()
        self.assertEqual(self.pre()[0].returncode, 0)
        r, missing, notes = self.pre(ROOT='')
        self.assertEqual(missing, [], r.stdout)
        self.assertTrue(any('ROOT is not set' in n for n in notes))

    def test_the_agent_command_must_exist(self):
        launcher = os.path.join(self.tmp, 'launchers', 'claude-code.sh')
        os.makedirs(os.path.dirname(launcher))
        exe(launcher, 'exit 0\n')
        cases = (('no-such-agent -p', 'ROLE_CMD: no-such-agent is not on PATH'),
                 (os.path.join(self.tmp, 'gone', 'agent.sh') + ' opus', 'does not exist or is not executable'),
                 ('launchers/claude-code.sh opus', 'is a relative path'),
                 ('agent "unclosed', 'is not a command line'))
        for cmd, want in cases:
            with self.subTest(cmd=cmd):
                r, missing, _ = self.pre(ROLE_CMD=cmd)
                self.assertEqual(r.returncode, 1)
                self.assertIn(want, missing[0])
        # the kit's launcher needs the claude command behind it
        path_without_claude = self.bin + ':/usr/bin:/bin'
        if not shutil.which('claude', path=path_without_claude):
            r, missing, _ = self.pre(ROLE_CMD=launcher + ' opus', PATH=path_without_claude)
            self.assertIn('starts the `claude` command, which is not on PATH', ' '.join(missing))
        exe(os.path.join(self.bin, 'claude'), 'exit 0\n')
        self.assertEqual(self.pre(ROLE_CMD=launcher + ' opus')[0].returncode, 0)

    def test_a_repository_without_node_is_not_asked_for_node(self):
        r, _, notes = self.pre()
        self.assertTrue(any('no package.json' in n for n in notes))
        with open(os.path.join(self.wd, 'package.json'), 'w') as f:
            f.write('{}')
        r, missing, _ = self.pre()
        self.assertEqual(r.returncode, 1)
        self.assertIn('cannot tell which Node CI uses', ' '.join(missing))


class RoleBase(Base):
    """A stand-in agent CLI as ROLE_CMD, a round folder with known.json, and credentials in the caller's environment."""
    def setUp(self):
        super().setUp()
        # a stand-in agent CLI: dumps its environment and git's effective config, writes a finding
        self.agent = os.path.join(self.bin, 'agent')
        exe(self.agent, f"""
            {sys.executable} - "$1" <<'EOF'
import json, os, subprocess, sys
out = os.environ.get('OUT') or os.environ['STATE_DIR']
cfg = subprocess.run(['git', 'config', '--get-all', 'credential.helper'], capture_output=True, text=True).stdout
push = subprocess.run(['git', 'ls-remote', '--get-url', '--push', 'https://github.com/x/y'],
                      capture_output=True, text=True).stdout
gh = subprocess.run(['git', 'config', '--get-regexp', 'pushinsteadof'], capture_output=True, text=True).stdout
others = os.path.exists(os.path.join(os.environ['STATE_DIR'], 'rounds', 'R1', 'findings', 'other', 'secret.json'))
json.dump({{'env': dict(os.environ), 'helpers': cfg.split(), 'rewrites': gh, 'prompt': sys.argv[1],
           'sees_other_by_path': others}}, open(os.path.join(out, 'seen.json'), 'w'))
EOF
        """)
        self.prompt = os.path.join(self.sd, 'p.txt')   # run-role reads a prompt only from a folder the loop owns
        os.makedirs(self.sd, exist_ok=True)
        with open(self.prompt, 'w') as f:
            f.write('write to $OUT, read $KNOWN')
        rd = os.path.join(self.sd, 'rounds', 'R1')
        os.makedirs(rd)
        with open(os.path.join(rd, 'known.json'), 'w') as f:
            f.write('{"items": []}')
        self.env.update(ROLE_CMD='agent', GH_TOKEN='ghp_x', GITHUB_TOKEN='y', SSH_AUTH_SOCK='/tmp/s',
                        OPENAI_API_KEY='k', ANTHROPIC_API_KEY='a', ROLE_PASS='ANTHROPIC_API_KEY')


class RunRole(RoleBase):
    def test_finder_gets_no_credentials_and_its_own_folder(self):
        r = self.run_('run-role', 'finder', '--round', 'R1', '--id', 'fmsm', '--prompt-file', self.prompt)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        out = os.path.join(self.sd, 'rounds', 'R1', 'findings', 'fmsm')
        with open(os.path.join(out, 'seen.json')) as f:
            seen = json.load(f)
        e = seen['env']
        for k in ('GH_TOKEN', 'GITHUB_TOKEN', 'SSH_AUTH_SOCK', 'OPENAI_API_KEY'):
            self.assertNotIn(k, e)
        self.assertEqual(e['ANTHROPIC_API_KEY'], 'a', 'ROLE_PASS hands the model login through')
        self.assertEqual(os.listdir(e['GH_CONFIG_DIR']), [], 'gh is signed out')
        self.assertEqual(seen['helpers'], [], 'no git credential helper')
        self.assertIn('push-disabled-by-loop.invalid', seen['rewrites'])
        self.assertNotIn(self.sd, e['OUT'], 'finder output is staged outside the state folder')
        self.assertIn(e['OUT'], seen['prompt'])
        self.assertTrue(os.path.exists(os.path.join(out, 'known.json')), 'its own copy of known.json')
        with open(os.path.join(self.sd, 'rounds', 'R1', 'dispatch.json')) as f:
            d = json.load(f)
        self.assertEqual(d['agents'][0]['id'], 'fmsm')
        self.assertNotIn('GH_TOKEN', d['agents'][0]['env_names'])
        self.assertNotIn('ghp_x', json.dumps(d), 'dispatch.json holds names, never values')

    def test_git_push_to_github_cannot_reach_github(self):
        repo = os.path.join(self.tmp, 'r')
        sp.run(['git', 'init', '-q', repo], check=True)
        sp.run(['git', '-C', repo, 'remote', 'add', 'origin', 'https://github.com/x/y.git'], check=True)
        exe(self.agent, f'git -C {repo} remote get-url --push origin > "$STATE_DIR/pushurl"\n')
        self.assertEqual(self.run_('run-role', 'decider', '--round', 'R1', '--prompt-file', self.prompt).returncode, 0)
        with open(os.path.join(self.sd, 'pushurl')) as f:
            self.assertIn('push-disabled-by-loop.invalid', f.read())

    def test_role_pass_cannot_hand_over_github_or_ssh(self):
        r = self.run_('run-role', 'decider', '--round', 'R1', '--prompt-file', self.prompt, ROLE_PASS='GH_TOKEN')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('may not hand GH_TOKEN', r.stderr)

    def test_unknown_role_and_bad_ids_are_refused(self):
        self.assertNotEqual(self.run_('run-role', 'merger', '--round', 'R1', '--prompt-file', self.prompt).returncode, 0)
        self.assertNotEqual(self.run_('run-role', 'finder', '--round', '../x', '--prompt-file', self.prompt).returncode, 0)

    def test_finder_never_overwrites_earlier_output(self):
        self.assertEqual(self.run_('run-role', 'finder', '--round', 'R1', '--id', 'f', '--prompt-file', self.prompt).returncode, 0)
        r = self.run_('run-role', 'finder', '--round', 'R1', '--id', 'f', '--prompt-file', self.prompt)
        self.assertNotEqual(r.returncode, 0)


class RunRoleV09(RoleBase):
    """The v0.9 role names and --run: same isolation, the start recorded under runs/<run>/."""
    V09 = ('mapper', 'hunter', 'decider', 'rater', 'fixer', 'adversary', 'reviewer', 'maintainer-pass', 'repair',
           'question', 'sweep', 'coach', 'coordinator')

    def seen(self, folder):
        with open(os.path.join(folder, 'seen.json')) as f:
            return json.load(f)

    def test_every_v09_role_starts_isolated_and_is_recorded_under_the_run(self):
        run = os.path.join(self.sd, 'runs', 'RUN1')
        for role in self.V09:
            with self.subTest(role):
                r = self.run_('run-role', role, '--run', 'RUN1', '--id', f'{role}-1', '--prompt-file', self.prompt)
                self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
                e = self.seen(os.path.join(run, 'hunt', 'hunter-1') if role == 'hunter' else self.sd)['env']
                for k in ('GH_TOKEN', 'GITHUB_TOKEN', 'SSH_AUTH_SOCK', 'OPENAI_API_KEY'):
                    self.assertNotIn(k, e)
                self.assertEqual(os.listdir(e['GH_CONFIG_DIR']), [], 'gh is signed out')
                self.assertEqual(e.get('KIT'), ROOT, 'the role shell knows the kit folder its prompt names as $KIT')
                self.assertTrue(os.path.exists(os.path.join(run, 'logs', f'{role}-{role}-1.log')))
        with open(os.path.join(run, 'dispatch.json')) as f:
            d = json.load(f)
        self.assertEqual([x['role'] for x in d['agents']], list(self.V09))
        self.assertNotIn('ghp_x', json.dumps(d), 'dispatch.json holds names, never values')
        self.assertFalse(os.path.exists(os.path.join(self.sd, 'rounds', 'RUN1')), '--run writes nothing under rounds/')

    def test_hunter_gets_a_private_folder_and_its_own_copy_of_known(self):
        os.makedirs(os.path.join(self.sd, 'memory'))
        with open(os.path.join(self.sd, 'memory', 'known.json'), 'w') as f:
            f.write('{"items": ["m"]}')
        r = self.run_('run-role', 'hunter', '--run', 'RUN1', '--id', 'break-it.sleep', '--prompt-file', self.prompt)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        out = os.path.join(self.sd, 'runs', 'RUN1', 'hunt', 'break-it.sleep')
        seen = self.seen(out)
        self.assertNotIn(self.sd, seen['env']['OUT'], 'hunter output is staged outside the state folder')
        self.assertIn(seen['env']['OUT'], seen['prompt'], '$OUT in the prompt is the private folder')
        self.assertEqual(seen['env']['KNOWN'], os.path.join(seen['env']['OUT'], 'known.json'))
        with open(os.path.join(out, 'known.json')) as f:
            self.assertEqual(json.load(f), {'items': ['m']}, 'its own copy of memory/known.json')
        with open(os.path.join(self.sd, 'runs', 'RUN1', 'dispatch.json')) as f:
            self.assertEqual(json.load(f)['agents'][0]['writes'], out)
        # cold-start run R20261203-1: the launcher names the final folder, in its output and in the role's log
        moved = f'hunter break-it.sleep: its output is now in {os.path.realpath(out)}'
        self.assertIn(moved, r.stdout.replace(self.sd, os.path.realpath(self.sd)))
        with open(os.path.join(self.sd, 'runs', 'RUN1', 'logs', 'hunter-break-it.sleep.log')) as f:
            self.assertIn(moved, f.read().replace(self.sd, os.path.realpath(self.sd)))
        again = self.run_('run-role', 'hunter', '--run', 'RUN1', '--id', 'break-it.sleep', '--prompt-file', self.prompt)
        self.assertNotEqual(again.returncode, 0)
        self.assertIn('never overwrites another run', again.stderr)

    def test_a_v09_role_that_is_not_a_hunter_gets_no_private_folder(self):
        r = self.run_('run-role', 'fixer', '--run', 'RUN1', '--prompt-file', self.prompt,
                      ROOT='/work', SCRATCH='/scratch', AGENT_NAME='Agent Example')
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        seen = self.seen(self.sd)
        for k, v in (('ROOT', '/work'), ('SCRATCH', '/scratch'), ('AGENT_NAME', 'Agent Example')):
            self.assertEqual(seen['env'].get(k), v, 'the gate settings reach a role, so its gate runs use them')
        self.assertNotIn('OUT', seen['env'])
        self.assertIn('$OUT', seen['prompt'])

    def test_a_roles_temp_folder_is_under_scratch_where_scratch_is_set(self):
        scratch = os.path.join(self.tmp, 'scratch')
        os.makedirs(scratch)
        r = self.run_('run-role', 'mapper', '--run', 'RUN1', '--prompt-file', self.prompt, SCRATCH=scratch, TMPDIR='/tmp')
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        tmp = self.seen(self.sd)['env']['TMPDIR']
        self.assertEqual(tmp, os.path.join(os.path.realpath(scratch), 'tmp'))
        self.assertTrue(os.path.isdir(tmp))
        r = self.run_('run-role', 'mapper', '--run', 'RUN1', '--id', 'm2', '--prompt-file', self.prompt, SCRATCH='', TMPDIR='/tmp')
        self.assertEqual(self.seen(self.sd)['env']['TMPDIR'], '/tmp', 'with no scratch folder it is as the caller has it')

    def test_a_run_folder_that_appears_beside_this_run_is_said(self):
        # a role that writes to a path with a mistyped run id, as a Fixer did in the third dry run
        exe(os.path.join(self.bin, 'strayer'), 'mkdir -p "$STATE_DIR/runs/RUN1-1/items/D-1"\n')
        os.makedirs(os.path.join(self.sd, 'runs', 'OLDER'))
        r = self.run_('run-role', 'fixer', '--run', 'RUN1', '--id', 'fix-D-1', '--prompt-file', self.prompt, ROLE_CMD='strayer')
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        note = 'NOTE: while fixer fix-D-1 ran, 1 new folder(s) appeared under runs/ beside this run (RUN1): RUN1-1.'
        self.assertIn(note, r.stdout)
        with open(os.path.join(self.sd, 'runs', 'RUN1', 'logs', 'fixer-fix-D-1.log')) as f:
            self.assertIn(note, f.read())
        r = self.run_('run-role', 'fixer', '--run', 'RUN1', '--id', 'fix-D-2', '--prompt-file', self.prompt)
        self.assertNotIn('NOTE:', r.stdout, 'a role that stays in its run folder gets no such line')

    def test_round_still_works_for_a_v09_role_and_a_hunter(self):
        r = self.run_('run-role', 'hunter', '--round', 'R1', '--id', 'h1', '--prompt-file', self.prompt)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        out = os.path.join(self.sd, 'rounds', 'R1', 'hunt', 'h1')
        self.assertTrue(os.path.exists(os.path.join(out, 'known.json')), 'the round folder copy of known.json')
        with open(os.path.join(self.sd, 'rounds', 'R1', 'dispatch.json')) as f:
            self.assertEqual(json.load(f)['agents'][0]['role'], 'hunter')

    def test_exactly_one_of_round_and_run(self):
        both = self.run_('run-role', 'fixer', '--round', 'R1', '--run', 'RUN1', '--prompt-file', self.prompt)
        neither = self.run_('run-role', 'fixer', '--prompt-file', self.prompt)
        for r in (both, neither):
            self.assertNotEqual(r.returncode, 0)
            self.assertIn('exactly one of --round', r.stderr)
        for bad in ('../x', '..', 'a/b'):
            with self.subTest(bad):
                self.assertNotEqual(self.run_('run-role', 'fixer', '--run', bad, '--prompt-file', self.prompt).returncode, 0)
        self.assertFalse(os.path.exists(os.path.join(self.sd, 'runs')))


class Detach(RoleBase):
    """run-role --detach --pid-file (2026-12-02, dry run R20261202-1: the Coordinator wrote its own starter scripts
    to run roles in the background). The stand-in agent waits for a file named in its prompt, then exits 3."""
    def setUp(self):
        super().setUp()
        exe(os.path.join(self.bin, 'waiter'), 'i=0; while [ ! -f "$1" ] && [ $i -lt 300 ]; do sleep 0.1; i=$((i+1)); done; exit 3\n')
        self.go = os.path.join(self.tmp, 'go')
        with open(self.prompt, 'w') as f:
            f.write(self.go)
        self.pid = os.path.join(self.sd, 'runs', 'RUN1', 'pids', 'fixer-fix-D-1.json')
        self.env.update(ROLE_CMD='waiter')

    def pidfile(self):
        with open(self.pid) as f:
            return json.load(f)

    def wait_for(self, cond, seconds=30):
        import time
        end = time.time() + seconds
        while time.time() < end:
            if cond():
                return True
            time.sleep(0.1)
        return False

    def start(self, *extra, **env):
        return self.run_('run-role', 'fixer', '--run', 'RUN1', '--id', 'fix-D-1', '--prompt-file', self.prompt, *extra, **env)

    def test_detach_returns_at_once_and_the_pid_file_follows_the_role_to_its_end(self):
        self.addCleanup(lambda: open(self.go, 'w').close())
        r = self.start('--pid-file', self.pid, '--detach')
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertRegex(r.stdout, r'^fixer fix-D-1 started detached: pid \d+; pid file ')
        d = self.pidfile()
        self.assertEqual((d['role'], d['id'], d['run'], d['state']), ('fixer', 'fix-D-1', 'RUN1', 'running'))
        os.kill(d['pid'], 0)                                          # alive while the agent waits
        again = self.start('--pid-file', self.pid, '--detach')
        self.assertNotEqual(again.returncode, 0)
        self.assertIn('still running: never two copies of one role', again.stderr)
        open(self.go, 'w').close()
        self.assertTrue(self.wait_for(lambda: self.pidfile().get('state') == 'ended'), self.pidfile())
        d = self.pidfile()
        self.assertEqual((d['exit'], d['pid']), (3, d['pid']))
        with open(d['log']) as f:
            self.assertIn('fixer fix-D-1 exit 3', f.read())
        with open(os.path.join(self.sd, 'runs', 'RUN1', 'dispatch.json')) as f:
            self.assertEqual([x['id'] for x in json.load(f)['agents']], ['fix-D-1'], 'the detached start is recorded once')
        r = self.start('--pid-file', self.pid)                        # ended: a new start is allowed, and waits
        self.assertEqual(r.returncode, 3)
        self.assertEqual(self.pidfile()['state'], 'ended')

    def test_detach_checks_every_argument_before_it_starts_anything(self):
        self.assertIn('--detach needs --pid-file', self.start('--detach').stderr)
        self.assertIn('is not a file path inside the state folder', self.start('--pid-file', '/tmp/x.json', '--detach').stderr)
        bad = self.run_('run-role', 'fixer', '--run', 'RUN1', '--prompt-file', '/nowhere/p.txt', '--pid-file', self.pid, '--detach')
        self.assertNotEqual(bad.returncode, 0)
        self.assertFalse(os.path.exists(self.pid), 'nothing started, so no pid file')
        self.assertNotEqual(self.start('--pid-file', self.pid, '--detach', ROLE_CMD='').returncode, 0)
        self.assertFalse(os.path.exists(self.pid))

    def test_a_pid_file_of_a_process_that_is_gone_does_not_block(self):
        os.makedirs(os.path.dirname(self.pid))
        with open(self.pid, 'w') as f:
            json.dump({'pid': 999999, 'state': 'running'}, f)
        open(self.go, 'w').close()
        r = self.start('--pid-file', self.pid)
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual((self.pidfile()['state'], self.pidfile()['exit']), ('ended', 3))


class RunRoleKeepsTheCoordinatorWatched(RoleBase):
    def marker(self):
        with open(os.path.join(self.sd, 'activity', 'coordinator--RUN1.json')) as f:
            return json.load(f)

    def test_starting_a_role_renews_the_coordinators_begin(self):
        watch = os.path.join(ROOT, 'scripts', 'coach', 'watch.py')
        env = dict(self.env)
        env.pop('COACH_CMD', None)
        sp.run([sys.executable, '-I', watch, 'begin', 'coordinator', '--id', 'RUN1'], env=env, check=True,
               capture_output=True)
        p = os.path.join(self.sd, 'activity', 'coordinator--RUN1.json')
        old = dict(self.marker(), t=self.marker()['t'] - 100 * 60)   # begun 100 minutes ago: 20 minutes left
        with open(p, 'w') as f:
            json.dump(old, f)
        r = self.run_('run-role', 'fixer', '--run', 'RUN1', '--prompt-file', self.prompt)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertGreater(self.marker()['t'], old['t'] + 99 * 60, 'the begin was given a fresh start time')

    def test_a_role_start_begins_no_coordinator_that_never_began(self):
        r = self.run_('run-role', 'fixer', '--run', 'RUN1', '--prompt-file', self.prompt)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.sd, 'activity', 'coordinator--RUN1.json')))


class RepositorySettingsReachTheGates(RoleBase):
    """BASE_REF, NO_FETCH, STORY_FILE, SCANNER_TESTS and PUBLISH are loop.env keys. The gates read the environment
    only: a role gets them from run-role, and the Coordinator's own shell from `loopenv.py export`."""
    def setUp(self):
        super().setUp()
        self.cfg = os.path.join(self.tmp, 'loop.env')
        with open(self.cfg, 'w') as f:
            f.write("BASE_REF=0123abc\nNO_FETCH=1\nSTORY_FILE=none\nSCANNER_TESTS=none\nPUBLISH=off\n"
                    "AGENT_NAME=\"Agent O'Example\"\n")
        self.env['LOOP_CONFIG'] = self.cfg

    def test_run_role_hands_the_files_repository_settings_to_the_role(self):
        r = self.run_('run-role', 'fixer', '--run', 'RUN1', '--prompt-file', self.prompt)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        with open(os.path.join(self.sd, 'seen.json')) as f:
            e = json.load(f)['env']
        for k, v in (('BASE_REF', '0123abc'), ('NO_FETCH', '1'), ('STORY_FILE', 'none'), ('SCANNER_TESTS', 'none'),
                     ('PUBLISH', 'off')):
            self.assertEqual(e.get(k), v, k)

    def test_export_prints_lines_a_shell_can_eval(self):
        loopenv = os.path.join(ROOT, 'scripts', 'loopenv.py')
        env = {k: v for k, v in self.env.items() if k not in ('GH_FORK_OWNER', 'UPSTREAM_REPO')}
        env['STORY_FILE'] = 'docs/stories.md'   # the environment wins over the file
        out = sp.run([sys.executable, '-I', loopenv, 'export'], env=env, capture_output=True, text=True, check=True).stdout
        lines = out.splitlines()
        self.assertIn('export BASE_REF=0123abc', lines)
        self.assertIn('export NO_FETCH=1', lines)
        self.assertIn('export STORY_FILE=docs/stories.md', lines)
        self.assertIn('export PUBLISH=off', lines)
        self.assertFalse([ln for ln in lines if not ln.startswith('export ')])
        self.assertFalse([ln for ln in lines if ln.startswith(('export STATE_DIR', 'export ROLE_CMD', 'export UPSTREAM_REPO'))],
                         'only the settings the gates, the publisher and the ledger read; an unset one is left out')
        got = sp.run(['sh', '-c', out + '\nprintf %s "$AGENT_NAME"'], env={'PATH': os.environ['PATH']},
                     capture_output=True, text=True, check=True).stdout
        self.assertEqual(got, "Agent O'Example")


if __name__ == '__main__':
    unittest.main()


class PerRoleModel(RoleBase):
    """--model hands one role another model: the launcher takes it as its first argument."""
    def setUp(self):
        super().setUp()
        # a stand-in for launchers/claude-code.sh: [model] <prompt>, and it writes what it was given
        self.launcher = os.path.join(self.bin, 'claude-code.sh')
        exe(self.launcher, """
            case "$#" in
              1) model="(none)" ;;
              2) model="$1" ;;
              *) echo "usage: claude-code.sh [model] <prompt>" >&2; exit 2 ;;
            esac
            printf '%s' "$model" > "$STATE_DIR/model.txt"
        """)

    def model_seen(self):
        with open(os.path.join(self.sd, 'model.txt')) as f:
            return f.read()

    def start(self, *extra, **env):
        return self.run_('run-role', 'decider', '--run', 'RUN1', '--id', 'decider-prove', '--prompt-file', self.prompt,
                         *extra, **env)

    def test_the_named_model_is_the_launchers_first_argument(self):
        r = self.start('--model', 'fable-5', ROLE_CMD=self.launcher)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.model_seen(), 'fable-5')
        with open(os.path.join(self.sd, 'runs', 'RUN1', 'dispatch.json')) as f:
            self.assertEqual(json.load(f)['agents'][-1]['model'], 'fable-5')

    def test_it_replaces_the_default_model_written_in_role_cmd(self):
        self.assertEqual(self.start(ROLE_CMD=self.launcher + ' opus').returncode, 0)
        self.assertEqual(self.model_seen(), 'opus')
        r = self.start('--model', 'sonnet', ROLE_CMD=self.launcher + ' opus')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.model_seen(), 'sonnet')

    def test_without_it_the_command_is_as_before(self):
        self.assertEqual(self.start(ROLE_CMD=self.launcher).returncode, 0)
        self.assertEqual(self.model_seen(), '(none)')
        with open(os.path.join(self.sd, 'runs', 'RUN1', 'dispatch.json')) as f:
            self.assertEqual(json.load(f)['agents'][-1]['model'], 'as ROLE_CMD has it')

    def test_a_model_that_is_not_a_plain_name_is_refused_before_anything_starts(self):
        for bad in ('--dangerous', 'a b', '../x', 'm;rm', '-p'):
            r = self.run_('run-role', 'decider', '--run', 'RUN1', '--prompt-file', self.prompt, '--model=' + bad,
                          ROLE_CMD=self.launcher)
            self.assertNotEqual(r.returncode, 0, bad)
            self.assertIn('plain model name', r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.sd, 'model.txt')))
        self.assertFalse(os.path.exists(os.path.join(self.sd, 'runs', 'RUN1', 'dispatch.json')))

    def test_for_another_command_the_model_goes_right_after_its_first_word(self):
        sys.path.insert(0, os.path.join(ROOT, 'scripts'))
        import loop
        self.assertEqual(loop.role_argv('agent --max-turns 5', 'm1', 'P'), ['agent', 'm1', '--max-turns', '5', 'P'])
        self.assertEqual(loop.role_argv('agent --max-turns 5', '', 'P'), ['agent', '--max-turns', '5', 'P'])
        self.assertEqual(loop.role_argv('/k/launchers/claude-code.sh opus', 'm1', 'P'), ['/k/launchers/claude-code.sh', 'm1', 'P'])


class PromptFileStaysInside(RoleBase):
    def test_a_prompt_file_outside_the_loops_folders_is_refused(self):
        outside = os.path.join(self.tmp, 'outside.txt')
        with open(outside, 'w') as f:
            f.write('do the task\n')
        r = self.run_('run-role', 'fixer', '--run', 'RUN1', '--prompt-file', outside)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('outside the state folder', r.stderr + r.stdout)
