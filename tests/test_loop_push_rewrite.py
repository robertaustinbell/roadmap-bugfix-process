"""loop.py role_env: in a role's environment git refuses every push to a network remote, lets a push to a local bare
repository go on, and the rewrites and the ssh refusal stay.

scripts/loop.py, "What run-role enforces": a pre-push hook (core.hooksPath, set as command-line config) refuses every
push to a URL that is not a local path or a file:/// URL, and every push through a remote whose config names a remote
helper (remote.<name>.vcs) or a receive-pack command (remote.<name>.receivepack), whatever the remote is called; git reads a role-owned global
config and no system config; credential helpers, askpass programs and plain http.extraHeader values are cleared;
GitHub push URLs are rewritten to an address that fails, and every push over ssh is refused. The two launchers' Coach
branches set the same.
Local only: git is asked which push URL it would use; pushes go to a stand-in ssh that records its arguments, to local
bare repositories, or to git http-backend behind a 127.0.0.1 server (also as an http proxy for github.com URLs);
headers go to a 127.0.0.1 server. Nothing reaches a network. Regression test for self-run R20261204-1 D-16 and its
review, and for R20261204-2's finding that d551441's hook refused the kit's own pushes to local bare repositories
(Coach trial R20261204-2 proposal 1), with their neighbours.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_loop_push_rewrite.py
"""
import no_agents  # noqa: F401  (first: no agent command from the environment reaches a test)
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
import urllib.parse

os.environ['LOOP_CONFIG'] = os.devnull
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location('loop_under_test', os.path.join(ROOT, 'scripts', 'loop.py'))
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)
wspec = importlib.util.spec_from_file_location('watch_under_test', os.path.join(ROOT, 'scripts', 'coach', 'watch.py'))
W = importlib.util.module_from_spec(wspec)
wspec.loader.exec_module(W)
AT = 'git' + '@'
SCP = AT + 'github.com:o/r.git'
OFF = 'push-disabled-by-loop.invalid'
HOOK_SAYS = 'pre-push hook'
OFF_HTTPS = 'https://' + OFF + '/'
# URLs the pre-push hook refuses: every scheme (file with a host included), every host:path form, every remote helper
NETWORK_URLS = (
    '', 'https://github.com/o/r.git', 'https://GitHub.com/o/r.git', 'HTTPS://github.com/o/r.git',
    'https://u' + '@' + 'github.com/o/r.git', 'https://github.com:443/o/r.git', 'https://github.com./o/r.git',
    'https://www.github.com/o/r.git', 'https://x-access-token:not-a-real-token' + '@' + 'github.com/o/r.git',
    'http://github.com/o/r.git', 'ssh://' + AT + 'github.com/o/r.git', 'ssh://github.com:22/o/r.git',
    SCP, 'github.com:o/r.git', AT + 'GitHub.com:o/r.git', 'gh:o/r.git', '[github.com]:o/r.git',
    'git://github.com/o/r.git', 'https://example.invalid/o/r.git', 'http://127.0.0.1:9/o/r.git',
    'file://github.com/o/r.git', 'file://localhost/tmp/r.git', 'ext::ssh github.com %S o/r.git',
    'https::github.com/o/r.git', 'gcrypt::/tmp/r.git', 'persistent-https://github.com/o/r.git', 'C:/tmp/r.git',
    'relative:name/r.git')
# URLs the hook lets through: absolute and relative local paths and file:/// URLs
LOCAL_URLS = ('/tmp/r.git', '/tmp/with:colon/r.git', '/tmp/a b/r.git', 'file:///tmp/r.git', 'r.git', './r.git',
              '../up/r.git', 'github.com/o/r.git')


def backend_handler(root):
    """A request handler that serves the bare repositories under `root` through git http-backend, whatever host the
    request names (so it also answers as an http proxy)."""
    class Backend(http.server.BaseHTTPRequestHandler):
        def body(self):
            if self.headers.get('Transfer-Encoding', '').lower() == 'chunked':
                out = b''
                while True:
                    n = int(self.rfile.readline().split(b';')[0].strip(), 16)
                    chunk = self.rfile.read(n)
                    self.rfile.readline()
                    if not n:
                        return out
                    out += chunk
            return self.rfile.read(int(self.headers.get('Content-Length') or 0))

        def serve(self):
            u = urllib.parse.urlsplit(self.path)
            data = self.body() if self.command == 'POST' else b''
            env = {'PATH': os.environ['PATH'], 'HOME': root, 'GIT_CONFIG_NOSYSTEM': '1',
                   'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_PROJECT_ROOT': root, 'GIT_HTTP_EXPORT_ALL': '1',
                   'REQUEST_METHOD': self.command, 'PATH_INFO': u.path, 'QUERY_STRING': u.query,
                   'CONTENT_TYPE': self.headers.get('Content-Type', ''), 'CONTENT_LENGTH': str(len(data)),
                   'HTTP_CONTENT_ENCODING': self.headers.get('Content-Encoding', ''), 'REMOTE_ADDR': '127.0.0.1'}
            r = sp.run(['git', 'http-backend'], input=data, env=env, capture_output=True, timeout=60)
            head, _, rest = r.stdout.partition(b'\r\n\r\n')
            headers = [ln.split(b':', 1) for ln in head.split(b'\r\n') if b':' in ln]
            status = next((int(v.strip().split()[0]) for k, v in headers if k.lower() == b'status'), 200)
            self.send_response(status)
            for k, v in headers:
                if k.lower() != b'status':
                    self.send_header(k.decode(), v.strip().decode())
            self.send_header('Content-Length', str(len(rest)))
            self.end_headers()
            self.wfile.write(rest)

        do_GET = do_POST = serve

        def log_message(self, *a):
            pass
    return Backend


# A stand-in remote helper (git-remote-<name>): speaks enough of git's helper protocol for a push to reach the
# pre-push hook, and records every command it is given; it sends nothing anywhere.
HELPER = """#!/bin/sh
dsts=
while IFS= read -r line; do
  echo "$line" >> {log}
  case "$line" in
    capabilities) printf 'push\\n\\n' ;;
    list|'list for-push') printf '\\n' ;;
    push\\ *) dsts="$dsts ${{line#*:}}" ;;
    '') [ -z "$dsts" ] && exit 0; for d in $dsts; do printf 'ok %s\\n' "$d"; done; printf '\\n'; dsts= ;;
  esac
done
"""
# A stand-in receive-pack command: records that it ran, then runs git's own.
RECEIVE_PACK = """#!/bin/sh
echo "$*" >> {log}
exec git receive-pack "$@"
"""


def other_program_pushes(tc, env):
    """Push, in `env`, to a local bare repository through a remote whose config names another program to run: a
    remote helper (remote.<name>.vcs) or a receive-pack command (remote.<name>.receivepack), each set in the
    repository's config and on git's command line (git -c). The hook must refuse each push: nothing reaches the bare repository and the helper is never asked to push."""
    t = os.path.realpath(tempfile.mkdtemp())
    tc.addCleanup(shutil.rmtree, t, True)
    b = os.path.join(t, 'bin')
    os.makedirs(b)
    log = os.path.join(t, 'calls')
    for name, text in (('git-remote-loopprobe', HELPER), ('recv-standin', RECEIVE_PACK)):
        with open(os.path.join(b, name), 'w') as f:
            f.write(text.format(log=log))
        os.chmod(os.path.join(b, name), 0o755)
    recv = os.path.join(b, 'recv-standin')
    e = dict(env, PATH=b + os.pathsep + env.get('PATH', '/usr/bin:/bin'), HOME=t)

    def git(*args, cwd):
        return sp.run(['git', *args], env=e, cwd=cwd, capture_output=True, text=True, timeout=60)
    repo = os.path.join(t, 'r')
    git('init', '-q', repo, cwd=t)
    git('-c', 'user.name=t', '-c', 'user.email=t@example.invalid', 'commit', '-q', '--allow-empty', '-m', 'x',
        cwd=repo)
    rows = (('remote.<name>.vcs in the repository config', ('vcs', 'loopprobe'), False),
            ('remote.<name>.vcs given with git -c', ('vcs', 'loopprobe'), True),
            ('remote.<name>.receivepack in the repository config', ('receivepack', recv), False),
            ('remote.<name>.receivepack given with git -c', ('receivepack', recv), True))
    for n, (what, (key, value), on_command_line) in enumerate(rows):
        with tc.subTest(row=what):
            bare = os.path.join(t, f'b{n}.git')
            git('init', '-q', '--bare', bare, cwd=t)
            name = f'x{n}'
            git('remote', 'add', name, bare, cwd=repo)
            cfg = ['-c', f'remote.{name}.{key}={value}'] if on_command_line else []
            if not on_command_line:
                git('config', f'remote.{name}.{key}', value, cwd=repo)
            if os.path.exists(log):
                os.remove(log)
            r = git(*cfg, 'push', name, 'HEAD:refs/heads/never-pushed', cwd=repo)
            calls = ''
            if os.path.exists(log):
                with open(log) as f:
                    calls = f.read()
            tc.assertTrue(calls, f'{what}: git did not run the stand-in, so the row tests nothing')
            tc.assertNotEqual(r.returncode, 0, f'{what}: the push went through')
            tc.assertIn(HOOK_SAYS, r.stderr, what)
            tc.assertIn(OFF, r.stderr, what)
            tc.assertNotIn('push ', calls, f'{what}: the helper was asked to push')
            tc.assertEqual(git('for-each-ref', cwd=bare).stdout.strip(), '', f'{what}: the bare repository received a ref')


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

    # the pre-push hook: a push to a network remote is refused before any ref or pack is sent; a push to a local
    # bare repository (as the kit's own tests make) goes on
    def standin(self, name):
        """A local bare repository."""
        b = os.path.join(self.t, name + '.git')
        self.git('init', '-q', '--bare', b, cwd=self.t, check=True)
        return b

    def refs(self, bare):
        return self.git('for-each-ref', cwd=bare).stdout.strip()

    def push_is_refused_by_the_hook(self, remote, bare, or_by_git=False):
        r = self.git('push', remote, 'HEAD:refs/heads/never-pushed')
        self.assertNotEqual(r.returncode, 0, f'the push to {remote} went through')
        self.assertEqual(self.refs(bare), '', 'the remote received a ref')
        if or_by_git and HOOK_SAYS not in r.stderr:
            # An upper-case scheme names a remote helper: on a case-sensitive system (Linux CI) git finds no
            # git-remote-HTTP and stops before the hook runs; on macOS it finds git-remote-http and the hook refuses.
            self.assertIn("remote helper 'HTTP'", r.stderr)
            return
        self.assertIn(HOOK_SAYS, r.stderr)
        self.assertIn(OFF, r.stderr)

    def push_goes_on(self, remote, bare):
        r = self.git('push', remote, 'HEAD:refs/heads/pushed')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('refs/heads/pushed', self.refs(bare))

    # regression of d551441 (Coach trial R20261204-2 proposal 1): a push to a local bare repository inside role_env
    def test_a_push_to_a_local_bare_repository_by_absolute_path_goes_on(self):
        bare = self.standin('local')
        self.git('remote', 'add', 'origin', bare, check=True)
        self.push_goes_on('origin', bare)

    def test_a_push_to_a_file_url_goes_on(self):
        bare = self.standin('file')
        self.git('remote', 'add', 'origin', 'file://' + bare, check=True)
        self.push_goes_on('origin', bare)

    def test_a_push_to_a_relative_path_and_to_an_unnamed_path_goes_on(self):
        bare = self.standin('rel')
        self.git('remote', 'add', 'origin', os.path.relpath(bare, self.repo), check=True)
        self.push_goes_on('origin', bare)
        bare2 = self.standin('unnamed')
        self.push_goes_on(bare2, bare2)

    def test_a_github_url_the_repository_rewrites_to_a_local_bare_repository_goes_there(self):
        # the hook sees the URL git pushes to after every rewrite: here a local path, so nothing leaves the machine
        bare = self.standin('chain')
        self.git('config', f'url.file://{bare}.insteadOf', 'https://github.com/o/r.git', check=True)
        self.git('remote', 'add', 'x', 'https://github.com/o/r.git', check=True)
        self.assertEqual(self.git('remote', 'get-url', '--push', 'x').stdout.strip(), OFF_HTTPS + 'o/r.git')
        self.git('config', f'url.file://{bare}.pushInsteadOf', 'https://github.com/o/r.git', check=True)
        self.push_goes_on('x', bare)

    # pushes over http to a server on 127.0.0.1: the server is real (git http-backend), so only the hook stops them
    def http_server(self):
        root = os.path.join(self.t, 'srv')
        bare = os.path.join(root, 'o', 'r.git')
        self.git('init', '-q', '--bare', bare, cwd=self.t, check=True)
        self.git('config', 'http.receivepack', 'true', cwd=bare, check=True)
        srv = http.server.HTTPServer(('127.0.0.1', 0), backend_handler(root))
        self.addCleanup(srv.server_close)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        return f'http://127.0.0.1:{srv.server_port}', bare

    def test_control_without_the_hook_the_server_takes_a_push(self):
        url, bare = self.http_server()
        plain = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
        plain.update(HOME=self.t, GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)
        r = sp.run(['git', 'push', url + '/o/r.git', 'HEAD:refs/heads/plain'], cwd=self.repo, env=plain,
                   capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('refs/heads/plain', self.refs(bare))

    def test_a_push_to_an_http_server_is_refused_by_the_hook(self):
        url, bare = self.http_server()
        self.git('remote', 'add', 'x', url + '/o/r.git', check=True)
        self.push_is_refused_by_the_hook('x', bare)

    def test_a_push_to_github_com_spellings_is_refused_by_the_hook(self):
        url, bare = self.http_server()
        self.git('config', 'http.proxy', url, check=True)     # the server answers for every host
        for n, u in enumerate(('http://GitHub.com/o/r.git', 'HTTP://github.com/o/r.git', 'http://github.com./o/r.git',
                               'http://github.com:80/o/r.git', 'http://x-access-token:not-a-real-token' + '@'
                               + 'github.com/o/r.git', 'http://WWW.github.com/o/r.git')):
            with self.subTest(url=u):
                self.git('remote', 'add', f'h{n}', u, check=True)
                self.push_is_refused_by_the_hook(f'h{n}', bare, or_by_git=u.startswith('HTTP:'))

    def test_an_explicit_push_url_to_the_server_is_refused_by_the_hook(self):
        url, bare = self.http_server()
        self.git('remote', 'add', 'x', self.standin('fetch-side'), check=True)
        self.git('remote', 'set-url', '--push', 'x', url + '/o/r.git', check=True)
        self.push_is_refused_by_the_hook('x', bare)

    def test_a_local_remote_the_repository_rewrites_to_the_server_is_refused_by_the_hook(self):
        url, bare = self.http_server()
        local = self.standin('looks-local')
        self.git('config', f'url.{url}/o/r.git.pushInsteadOf', local, check=True)
        self.git('remote', 'add', 'x', local, check=True)
        self.push_is_refused_by_the_hook('x', bare)
        self.assertEqual(self.refs(local), '')

    def test_a_hooks_path_in_the_repository_config_does_not_replace_the_hook(self):
        url, bare = self.http_server()
        mine = os.path.join(self.t, 'my-hooks')
        os.makedirs(mine)
        with open(os.path.join(mine, 'pre-push'), 'w') as f:
            f.write('#!/bin/sh\nexit 0\n')
        os.chmod(os.path.join(mine, 'pre-push'), 0o755)
        self.git('config', 'core.hooksPath', mine, check=True)
        self.git('remote', 'add', 'x', url + '/o/r.git', check=True)
        self.push_is_refused_by_the_hook('x', bare)

    def test_a_push_through_a_remote_helper_or_a_receive_pack_command_is_refused_by_the_hook(self):
        # the URL looks local, but the remote's config names another program to run the push
        other_program_pushes(self, self.e)

    # the hook's rule on the URL git hands it, form by form (forms a push in a test cannot reach without a network)
    def hook_says(self, url):
        hooks = dict((self.e[f'GIT_CONFIG_KEY_{i}'], self.e[f'GIT_CONFIG_VALUE_{i}'])
                     for i in range(int(self.e['GIT_CONFIG_COUNT'])))
        r = sp.run([os.path.join(hooks['core.hooksPath'], 'pre-push'), 'x', url], input='', capture_output=True,
                   text=True, env=self.e)
        return r.returncode

    def test_the_hook_refuses_every_network_url_form(self):
        for url in NETWORK_URLS:
            with self.subTest(url=url):
                self.assertNotEqual(self.hook_says(url), 0, f'the hook lets a push to {url} through')

    def test_the_hook_lets_local_paths_and_file_urls_through(self):
        for url in LOCAL_URLS:
            with self.subTest(url=url):
                self.assertEqual(self.hook_says(url), 0, f'the hook refuses a push to {url}')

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


class KitTestsInARole(unittest.TestCase):
    """The kit's own gate tests push to local bare repositories; inside role_env they must still pass."""

    def test_a_gate_test_that_pushes_to_a_local_bare_repository_passes_inside_role_env(self):
        t = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, t, True)
        e = L.role_env(os.path.join(t, 'state'), os.path.join(t, 'nogh'), 'hunter')
        e.setdefault('PATH', os.environ.get('PATH', '/usr/bin:/bin'))
        e['HOME'] = t
        r = sp.run([sys.executable, '-m', 'unittest', 'test_prepost_check.Size.test_at_150_passes'],
                   cwd=os.path.join(ROOT, 'gates'), env=e, capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])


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
               'COACH_START': W.coach_start_record({'dir': os.path.join(t, 'activity')}),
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
        for url in NETWORK_URLS:
            self.assertNotEqual(sp.run([hook, 'x', url], capture_output=True).returncode, 0, url)
        for url in LOCAL_URLS:
            self.assertEqual(sp.run([hook, 'x', url], capture_output=True).returncode, 0, url)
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
        other_program_pushes(self, e)
        for launcher, binary in (('claude-code.sh', 'claude'), ('codex.sh', 'codex')):
            with self.subTest(launcher=launcher):
                got = self.coach_env(launcher, binary)
                self.assertEqual(self.git_settings(got), want)
                self.assertEqual(self.hook_text(got), want_hook)
                self.assertTrue(os.path.isfile(got['GIT_CONFIG_GLOBAL']))
                other_program_pushes(self, got)


if __name__ == '__main__':
    unittest.main()
