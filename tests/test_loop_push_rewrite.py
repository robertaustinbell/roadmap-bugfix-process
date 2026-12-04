"""loop.py role_env: in a role's environment git refuses every push, and the rewrites and the ssh refusal stay.

scripts/loop.py, "What run-role enforces": a pre-push hook (core.hooksPath, set as command-line config) refuses every
push whatever the remote is called; git reads a role-owned global config and no system config; credential helpers,
askpass programs and plain http.extraHeader values are cleared; GitHub push URLs are rewritten to an address that
fails, and every push over ssh is refused. The two launchers' Coach branches set the same.
Local only: git is asked which push URL it would use; pushes go to a stand-in ssh that records its arguments, or to a
local bare repository that the repository's own config (or a stand-in user-global config) names in place of the
GitHub URL; headers go to a 127.0.0.1 server. Nothing reaches a network. Regression test for self-run R20261204-1
D-16 and its review, with their neighbours.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_loop_push_rewrite.py
"""
import http.server
import importlib.util
import json
import os
import shutil
import subprocess as sp
import sys
import tempfile
import threading
import unittest

os.environ['LOOP_CONFIG'] = os.devnull
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location('loop_under_test', os.path.join(ROOT, 'scripts', 'loop.py'))
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)
AT = 'git' + '@'
SCP = AT + 'github.com:o/r.git'
OFF = 'push-disabled-by-loop.invalid'
HOOK_SAYS = 'pre-push hook'


class PushUrlInARole(unittest.TestCase):
    def setUp(self):
        self.t = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.t, True)
        self.bin = os.path.join(self.t, 'bin')
        os.makedirs(self.bin)
        self.calls = os.path.join(self.t, 'ssh-calls')
        with open(os.path.join(self.bin, 'ssh'), 'w') as f:      # a stand-in ssh: records its arguments, connects nowhere
            f.write(f'#!/bin/sh\necho "$*" >> {self.calls}\nexit 7\n')
        os.chmod(os.path.join(self.bin, 'ssh'), 0o755)
        self.e = L.role_env(os.path.join(self.t, 'state'), os.path.join(self.t, 'nogh'), 'hunter')
        self.e.update(PATH=self.bin + ':/usr/bin:/bin', HOME=self.t)
        self.repo = os.path.join(self.t, 'r')
        self.git('init', '-q', self.repo, cwd=self.t)
        self.git('-c', 'user.name=t', '-c', 'user.email=t@example.invalid', 'commit', '-q', '--allow-empty', '-m', 'x')

    def git(self, *args, cwd=None, **kw):
        return sp.run(['git', *args], env=self.e, cwd=cwd or self.repo, capture_output=True, text=True, **kw)

    def push_url(self, url, push=None):
        self.git('remote', 'add', 'x', url, check=True)
        if push:
            self.git('remote', 'set-url', '--push', 'x', push, check=True)
        return self.git('remote', 'get-url', '--push', 'x').stdout.strip()

    def ssh_calls(self):
        if not os.path.exists(self.calls):
            return ''
        with open(self.calls) as f:
            return f.read()

    def push_is_refused(self, url, push=None):
        self.push_url(url, push)
        r = self.git('push', 'x', 'HEAD:refs/heads/never-pushed')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(OFF, r.stderr)
        self.assertNotIn('receive-pack', self.ssh_calls(), 'no push reached ssh')

    # the witness rows
    def test_an_explicit_scp_like_push_url_does_not_name_github(self):
        self.assertNotIn('github.com', self.push_url('https://example.invalid/o/r.git', SCP))

    def test_an_ssh_url_with_a_port_does_not_name_github(self):
        self.assertNotIn('github.com', self.push_url('ssh://' + AT + 'github.com:22/o/r.git'))

    def test_control_a_plain_https_remote_is_rewritten(self):
        self.assertIn(OFF, self.push_url('https://github.com/o/r.git'))

    # other URL forms a rewrite covers
    def test_other_github_url_forms_are_rewritten_for_push(self):
        for url in ('https://www.github.com/o/r.git', 'http://github.com/o/r.git', 'github.com:o/r.git',
                    'ssh://github.com/o/r.git', 'ssh://github.com:22/o/r.git', AT + 'www.github.com:o/r.git'):
            with self.subTest(url=url):
                self.git('remote', 'remove', 'x')
                self.assertIn(OFF, self.push_url(url))

    def test_an_explicit_ssh_push_url_does_not_name_github(self):
        self.assertNotIn('github.com', self.push_url('https://github.com/o/r.git', 'ssh://' + AT + 'github.com/o/r.git'))

    # forms no prefix can cover: the push is refused before ssh is asked to send anything
    def test_a_push_to_github_in_another_letter_case_is_refused(self):
        self.push_is_refused(AT + 'GitHub.com:o/r.git')

    def test_a_push_through_an_ssh_config_alias_is_refused(self):
        self.push_is_refused('gh:o/r.git')

    def test_an_explicit_push_url_in_another_letter_case_is_refused(self):
        self.push_is_refused('https://example.invalid/o/r.git', 'ssh://' + AT + 'GITHUB.COM:22/o/r.git')

    def test_a_push_over_ssh_to_any_host_is_refused(self):
        self.push_is_refused(AT + 'example.invalid:o/r.git')

    def test_control_a_fetch_over_ssh_still_reaches_ssh(self):
        self.push_url(AT + 'example.invalid:o/r.git')
        self.git('fetch', 'x')
        self.assertIn('upload-pack', self.ssh_calls())

    def test_control_an_https_fetch_from_github_is_not_rewritten(self):
        self.push_url('https://github.com/o/r.git')
        self.assertEqual(self.git('remote', 'get-url', 'x').stdout.strip(), 'https://github.com/o/r.git')

    # the pre-push hook: whatever URL git ends up with, the push is refused before anything is sent
    def standin(self, name):
        """A local bare repository standing in for the server a URL would reach."""
        b = os.path.join(self.t, name + '.git')
        self.git('init', '-q', '--bare', b, cwd=self.t, check=True)
        return b

    def refs(self, bare):
        return self.git('for-each-ref', cwd=bare).stdout.strip()

    def push_is_refused_by_the_hook(self, remote, bare):
        r = self.git('push', remote, 'HEAD:refs/heads/never-pushed')
        self.assertNotEqual(r.returncode, 0, f'the push to {remote} went through')
        self.assertIn(HOOK_SAYS, r.stderr)
        self.assertEqual(self.refs(bare), '', 'the stand-in received a ref')

    def push_to_a_url_is_refused_by_the_hook(self, url, push=None, name='x'):
        """`url` (and `push`, an explicit push URL) as a remote; the repository's own config sends the URL git would
        push to, exactly as spelt, to a local bare repository, as a server would receive it."""
        bare = self.standin('standin-' + name)
        self.git('remote', 'add', name, url, check=True)
        if push:
            self.git('remote', 'set-url', '--push', name, push, check=True)
        self.git('config', f'url.{bare}.insteadOf', push or url, check=True)
        self.assertEqual(self.git('remote', 'get-url', '--push', name).stdout.strip(), bare)
        self.push_is_refused_by_the_hook(name, bare)

    def test_an_explicit_https_push_url_is_refused_by_the_hook(self):
        self.push_to_a_url_is_refused_by_the_hook('https://example.invalid/o/r.git', 'https://github.com/o/r.git')

    def test_an_explicit_http_push_url_is_refused_by_the_hook(self):
        self.push_to_a_url_is_refused_by_the_hook('https://example.invalid/o/r.git', 'http://github.com/o/r.git')

    def test_other_spellings_of_the_host_are_refused_by_the_hook(self):
        for n, url in enumerate(('https://GitHub.com/o/r.git', 'HTTPS://github.com/o/r.git',
                                 'https://u' + '@' + 'github.com/o/r.git', 'https://github.com:443/o/r.git',
                                 'https://github.com./o/r.git', 'https://WWW.github.com/o/r.git')):
            with self.subTest(url=url):
                self.push_to_a_url_is_refused_by_the_hook(url, name=f'h{n}')

    def test_a_token_in_the_user_part_is_refused_by_the_hook(self):
        self.push_to_a_url_is_refused_by_the_hook('https://x-access-token:not-a-real-token' + '@' + 'github.com/o/r.git')

    def test_a_push_to_a_local_path_is_refused_by_the_hook(self):
        bare = self.standin('local')
        self.git('remote', 'add', 'x', bare, check=True)
        self.push_is_refused_by_the_hook('x', bare)

    def test_a_hooks_path_in_the_repository_config_does_not_replace_the_hook(self):
        mine = os.path.join(self.t, 'my-hooks')
        os.makedirs(mine)
        with open(os.path.join(mine, 'pre-push'), 'w') as f:
            f.write('#!/bin/sh\nexit 0\n')
        os.chmod(os.path.join(mine, 'pre-push'), 0o755)
        self.git('config', 'core.hooksPath', mine, check=True)
        self.push_to_a_url_is_refused_by_the_hook('https://GitHub.com/o/r.git')

    # the user's own global git config is not read: its rewrites and headers do not reach a role
    def write_user_global(self, text):
        with open(os.path.join(self.t, '.gitconfig'), 'w') as f:     # HOME is self.t
            f.write(text)

    def test_a_user_global_insteadof_chain_is_not_read(self):
        bare = self.standin('global')
        self.write_user_global(f'[url "{bare}"]\n\tinsteadOf = https://github.com/o/r.git\n'
                               f'\tpushInsteadOf = https://github.com/o/r.git\n')
        self.git('remote', 'add', 'x', 'https://github.com/o/r.git', check=True)
        self.assertNotIn(bare, self.git('remote', 'get-url', '--push', 'x').stdout)
        self.assertNotIn(bare, self.git('remote', 'get-url', 'x').stdout)
        self.git('config', 'http.proxy', 'http://127.0.0.1:9', check=True)   # the rewritten address goes nowhere
        r = self.git('push', 'x', 'HEAD:refs/heads/never-pushed')
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.refs(bare), '', 'the stand-in received a ref')

    def test_the_same_chain_in_the_repository_config_is_refused_by_the_hook(self):
        bare = self.standin('chain')
        self.git('config', f'url.{bare}.insteadOf', 'https://github.com/o/r.git', check=True)
        self.git('config', f'url.{bare}.pushInsteadOf', 'https://github.com/o/r.git', check=True)
        self.git('remote', 'add', 'x', 'https://github.com/o/r.git', check=True)
        self.push_is_refused_by_the_hook('x', bare)

    def test_other_settings_in_the_users_global_config_are_not_read(self):
        self.write_user_global('[alias]\n\tpp = push\n')
        self.assertEqual(self.git('config', '--get', 'alias.pp').stdout.strip(), '')

    def test_plain_extra_headers_from_the_user_and_the_repository_are_not_sent(self):
        seen = []

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.headers.get_all('X-Probe') or [])
                self.send_response(404)
                self.send_header('Content-Length', '0')
                self.end_headers()

            def log_message(self, *a):
                pass
        srv = http.server.HTTPServer(('127.0.0.1', 0), H)
        self.addCleanup(srv.server_close)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        self.write_user_global('[http]\n\textraHeader = X-Probe: global\n')
        self.git('config', 'http.extraHeader', 'X-Probe: repository', check=True)
        self.git('ls-remote', f'http://127.0.0.1:{srv.server_port}/o/r.git', timeout=30)
        self.assertTrue(seen, 'the server was not asked')
        self.assertEqual([h for h in seen if h], [], 'an extra header was sent')

    # no askpass program from the user's own git config is asked for a password
    def test_an_askpass_program_in_the_users_git_config_is_not_run(self):
        mark = os.path.join(self.t, 'askpass-ran')
        prog = os.path.join(self.t, 'askpass.sh')
        with open(prog, 'w') as f:
            f.write(f'#!/bin/sh\ntouch {mark}\necho x\n')
        os.chmod(prog, 0o755)
        with open(os.path.join(self.t, '.gitconfig'), 'w') as f:
            f.write(f'[core]\n\taskPass = {prog}\n')
        r = self.git('credential', 'fill', input='protocol=https\nhost=github.com\n\n')
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(mark), 'the askpass program was run')


# A stand-in agent for both launchers: it writes its environment beside itself and prints a stream record.
STAND_IN = """#!{py}
import json, os, sys
json.dump(dict(os.environ), open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'env.json'), 'w'))
sys.stdin.read()
print(json.dumps({{'type': 'result', 'subtype': 'success', 'num_turns': 1, 'duration_ms': 1000, 'result': 'done'}}))
"""


class CoachBranchOfEachLauncher(unittest.TestCase):
    """watch.py starts the Coach through a launcher, which scrubs itself: it sets what role_env sets for git."""

    def coach_env(self, launcher, binary):
        t = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, t, True)
        b = os.path.join(t, 'bin')
        os.makedirs(b)
        with open(os.path.join(b, binary), 'w') as f:
            f.write(STAND_IN.format(py=sys.executable))
        os.chmod(os.path.join(b, binary), 0o755)
        env = {'PATH': b + os.pathsep + os.environ['PATH'], 'HOME': t, 'ROOT': t, 'COACH_TRIGGER': 'test',
               'CODEX_BIN': os.path.join(b, binary), 'LOOP_CONFIG': os.devnull}
        sp.run(['bash', os.path.join(ROOT, 'launchers', launcher), 'm1', 'coach prompt'], env=env, cwd=t,
               capture_output=True, text=True, timeout=60)
        with open(os.path.join(b, 'env.json')) as f:
            return json.load(f)

    def git_settings(self, e):
        """The git settings, with each path written relative to the folder that holds GH_CONFIG_DIR."""
        base = os.path.dirname(e['GH_CONFIG_DIR'])
        n = int(e['GIT_CONFIG_COUNT'])
        cfg = [(e[f'GIT_CONFIG_KEY_{i}'], e[f'GIT_CONFIG_VALUE_{i}']) for i in range(n)]
        cfg = [(k, os.path.relpath(v, base) if k == 'core.hooksPath' else v) for k, v in cfg]
        glob = e.get('GIT_CONFIG_GLOBAL')
        return (cfg, glob and os.path.relpath(glob, base), e.get('GIT_CONFIG_NOSYSTEM'), e.get('GIT_SSH_COMMAND'),
                e.get('GIT_SSH_VARIANT'))

    def hook_text(self, e):
        hooks = dict((e[f'GIT_CONFIG_KEY_{i}'], e[f'GIT_CONFIG_VALUE_{i}']) for i in range(int(e['GIT_CONFIG_COUNT'])))
        hook = os.path.join(hooks['core.hooksPath'], 'pre-push')
        self.assertTrue(os.access(hook, os.X_OK), f'{hook} is not an executable file')
        self.assertNotEqual(sp.run([hook], capture_output=True).returncode, 0, 'the pre-push hook lets a push through')
        with open(hook) as f:
            return f.read()

    def test_each_coach_branch_sets_the_git_settings_role_env_sets(self):
        t = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, t, True)
        e = L.role_env(t, os.path.join(t, 'nogh'))
        want = self.git_settings(e)
        self.assertIn('core.hooksPath', [k for k, _ in want[0]])
        self.assertTrue(want[1], 'role_env sets no GIT_CONFIG_GLOBAL')
        want_hook = self.hook_text(e)
        for launcher, binary in (('claude-code.sh', 'claude'), ('codex.sh', 'codex')):
            with self.subTest(launcher=launcher):
                got = self.coach_env(launcher, binary)
                self.assertEqual(self.git_settings(got), want)
                self.assertEqual(self.hook_text(got), want_hook)
                self.assertTrue(os.path.isfile(got['GIT_CONFIG_GLOBAL']))


if __name__ == '__main__':
    unittest.main()
