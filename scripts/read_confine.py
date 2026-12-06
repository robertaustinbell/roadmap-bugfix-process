#!/usr/bin/env python3
"""What a role may read, and the macOS sandbox that holds it. Standard library only. Used by scripts/loop.py run-role.

The rule: a role started by run-role reads only its working folders (the kit, the state folder, ROOT, SCRATCH, the
clone and the other folders loop.env names, the worktree --cwd names), the system's tools and libraries, and what the
agent command line itself needs to sign in. Every other folder under /Users and /Volumes is refused: the owner's
other projects and repositories, ~/.ssh, ~/.config/gh, other tools' own folders, and of Claude Code's own files
everything but ~/Library/Keychains (~/.claude, with the other sessions' transcripts, and ~/.claude.json). The agent
and every command it runs (its shell included) are inside the sandbox, so the rule holds for a shell command as
well as for the agent's own file tools.

A file under /Users and /Volumes is moved (renamed), removed, hard-linked or cloned only inside the role's working
folders, so no file of a refused folder can be brought into a folder the role reads. ~/.claude.json, and any file
beside it whose name starts with it, is never written by a role started through `claude`: the command line, unable
to read it, must not write its own defaults over the owner's. Other writes are not confined.

How: on macOS, `/usr/bin/sandbox-exec -p <profile>` around the role's command. The profile allows everything else,
denies every read under /Users and /Volumes and allows reads again under the role's folders; the folders above each
allowed one may be looked up by name (stat), never listed. It denies file-write-unlink (a remove or a rename away),
file-link and file-clone under /Users and /Volumes and allows them again in the working folders only (not in the
tool folders on PATH, nor in ~/Library/Keychains). Found by experiment with Claude Code 2.1.331 on macOS 27.2
(self-run R20261205-4, kit fix 2 and its review repair): inside such a profile the Bash tool, the Read and Grep
tools and a Python child each got "Operation not permitted" outside the allowed folders and read inside them; mv,
os.rename, renamex_np and a move of a whole folder out of a refused folder were refused once file-write-unlink was;
ln, cp -c and ditto were refused by the read rule alone. `claude -p` started, signed in and ran its Bash, Read and
Write tools with nothing of ~/.claude and no ~/.claude.json readable, ~/.claude.json not writable, and
~/Library/Keychains readable (it does not sign in without that); it refuses to start in a folder it cannot read.

Before every start, run-role checks the sandbox: a listing of each denied root (/Users, /Volumes) must be refused
inside it, and a listing of the kit must succeed. A machine without sandbox-exec (Linux), a working folder that is
too wide (the home folder, a folder above it, /Users, /), or a check that fails means "reads not confined", and
run-role starts no role unless the owner's setting ROLE_READS_UNCONFINED=1 says to.
"""
import os
import shutil
import subprocess as sp
import sys

SANDBOX_EXEC = '/usr/bin/sandbox-exec'
DENY_ROOTS = ('/Users', '/Volumes')     # where the owner's folders are on macOS: homes, and other disks
# Settings that name a working folder (or a file whose folder is one) of the loop, from scripts/loopenv.py.
FOLDER_SETTINGS = ('STATE_DIR', 'WORKDIR', 'ROOT', 'SCRATCH', 'PUBLISH_LEDGER_DIR', 'LEDGER_STATE', 'NODE_BIN_DIR',
                   'CODEX_BIN', 'FMSM_SKILL_DIR', 'TOB_SKILLS_DIR', 'TECH_DEBT_SKILL', 'OCR_BIN', 'GITLEAKS_BIN')
# Settings that name a working folder of the loop: a file in it may be moved, removed, linked or cloned. The other
# settings above name tools, which a role reads and never moves.
WORK_SETTINGS = ('STATE_DIR', 'WORKDIR', 'ROOT', 'SCRATCH', 'PUBLISH_LEDGER_DIR', 'LEDGER_STATE')
# What each agent command line reads under the home folder to sign in. Claude Code: its login is in the keychain;
# ~/.claude (the transcripts of every other session among it) and ~/.claude.json are not needed to start or to sign
# in (found by experiment, see the top of this file), so they stay refused.
CLI_HOME = {'claude': (('subpath', 'Library/Keychains'),),
            'codex': (('subpath', '.codex'),)}
# Files under the home folder that a role started through each command line never writes: each path given, and every
# path that starts with it (Claude Code writes ~/.claude.json through ~/.claude.json.lock and ~/.claude.json.tmp.*).
CLI_NO_WRITE = {'claude': ('.claude.json',)}
CLI_OF = {'claude-code': 'claude', 'claude': 'claude', 'codex': 'codex'}


def available(environ):
    """(True, '') where sandbox-exec can confine a role here, else (False, why not)."""
    if environ.get('LOOP_NO_SANDBOX') == '1':
        return False, 'LOOP_NO_SANDBOX=1 (a test stands in for a machine without the sandbox)'
    if sys.platform != 'darwin':
        return False, f'this machine is {sys.platform}; the mechanism is macOS sandbox-exec'
    if not os.access(SANDBOX_EXEC, os.X_OK):
        return False, f'{SANDBOX_EXEC} is not on this machine'
    return True, ''


def deny_roots(environ):
    """The folders whose reads are refused: /Users, /Volumes and each full path in LOOP_READ_DENY (comma-separated;
    tests add a folder of their own; it can only add)."""
    extra = [p.strip() for p in environ.get('LOOP_READ_DENY', '').split(',') if p.strip()]
    return list(DENY_ROOTS) + [os.path.realpath(p) for p in extra if os.path.isabs(p)]


def _under(path, folder):
    return path == folder or path.startswith(folder.rstrip('/') + '/')


def owner_home(environ, roots):
    """The real path of HOME when it sits under a denied root (the owner's home folder), else ''."""
    home = environ.get('HOME', '')
    real = os.path.realpath(home) if home and os.path.isabs(home) else ''
    return real if real and any(_under(real, r) for r in roots) else ''


def too_wide(path, roots, home):
    """Why a folder is too wide to allow ('' when it is not): /, a denied root or a folder above one, the owner's
    home folder or a folder above it."""
    if path == '/' or any(_under(r, path) for r in roots):
        return f'{path} holds {", ".join(r for r in roots if _under(r, path))}'
    if home and _under(home, path):
        return f'{path} is the home folder {home} or holds it'
    return ''


def _forms(path):
    """The path as given and its real path (a link such as /var -> /private/var is read by its real path)."""
    real = os.path.realpath(path)
    return [path] if real == path else [path, real]


def git_common_dir(path):
    """The full path of the git folder that the repository or worktree at path shares, '' when there is none."""
    try:
        r = sp.run(['git', '-C', path, 'rev-parse', '--path-format=absolute', '--git-common-dir'], capture_output=True,
                   text=True, timeout=30)
    except (OSError, sp.SubprocessError):
        return ''
    out = r.stdout.strip()
    return out if r.returncode == 0 and os.path.isabs(out) and os.path.basename(out.rstrip('/')) == '.git' else ''


class Plan:
    """What one start may read. .confined: whether the role starts inside the sandbox; .why: why not; .profile: the
    sandbox profile text; .folders: the folders allowed (each as named, real path beside it); .home_path: the tool
    folders (on PATH, the agent command's, Python's) under the owner's home folder that are allowed whole."""
    def __init__(self, confined, why, profile='', folders=(), home_path=()):
        self.confined, self.why, self.profile, self.folders = confined, why, profile, list(folders)
        self.home_path = list(home_path)

    def argv(self, words):
        return [SANDBOX_EXEC, '-p', self.profile, *words] if self.confined else list(words)


def _quote(path):
    return '"' + path.replace('\\', '\\\\').replace('"', '\\"') + '"'


TOOL_LABELS = ('PATH', 'the agent command', 'Python')   # folders read whole because a tool is in them
MOVE_OPS = 'file-write-unlink file-link file-clone'    # a remove or rename away, a hard link, a clone


def profile_text(subpaths, literals, roots, work=(), no_write=()):
    """The sandbox profile: every read under each denied root refused, then allowed again under subpaths and for
    literals; each folder above an allowed path may be looked up by name (file-read-metadata), not listed. A remove,
    rename, hard link or clone of a file under the roots is refused, then allowed again under work (folders that are
    also in subpaths). Last, since the last rule that matches wins: no write to a path that starts with one of
    no_write."""
    above = set()
    for p in list(subpaths) + list(literals):
        d = os.path.dirname(p)
        while d and d != '/' and d not in above:
            above.add(d)
            d = os.path.dirname(d)
    lines = ['(version 1)', '(allow default)',
             '(deny file-read* ' + ' '.join(f'(subpath {_quote(r)})' for r in roots) + ')']
    allow = [f'(subpath {_quote(p)})' for p in sorted(set(subpaths))] + [f'(literal {_quote(p)})' for p in sorted(set(literals))]
    if allow:
        lines.append('(allow file-read* ' + ' '.join(allow) + ')')
    if above:
        lines.append('(allow file-read-metadata ' + ' '.join(f'(literal {_quote(p)})' for p in sorted(above)) + ')')
    lines.append(f'(deny {MOVE_OPS} ' + ' '.join(f'(subpath {_quote(r)})' for r in roots) + ')')
    if work:
        lines.append(f'(allow {MOVE_OPS} ' + ' '.join(f'(subpath {_quote(p)})' for p in sorted(set(work))) + ')')
    if no_write:
        lines.append('(deny file-write* ' + ' '.join(f'(prefix {_quote(p)})' for p in sorted(set(no_write))) + ')')
    return '\n'.join(lines) + '\n'


def plan(environ, kit, cwd, words, launcher, cwd_given=False):
    """The Plan for one start: kit is the kit folder, cwd the folder the role starts in (cwd_given: named with
    --cwd, the role's worktree; else the folder run-role was started in, which is not added to what a role may read),
    words the command before the prompt, launcher the launcher's name (claude-code, codex, or the first word of
    ROLE_CMD)."""
    ok, why = available(environ)
    if not ok:
        return Plan(False, why)
    roots = deny_roots(environ)
    home = owner_home(environ, roots)
    subpaths, literals, named, wide, work, home_path = [], [], [], [], [], []

    def folder(path, label, strict=True, working=False):
        if not path or not os.path.isabs(path) or any(c in path for c in '\n\r\0'):
            return
        real = os.path.realpath(path)
        if os.path.isfile(real):
            literals.extend(_forms(path))
            path, real = os.path.dirname(path), os.path.dirname(real)
        bad = too_wide(real, roots, home)
        if bad:
            if strict:
                wide.append(f'{label}: {bad}')
            return
        if not any(_under(real, r) for r in roots):
            return                      # outside every denied root and holding none: readable as it is
        subpaths.extend(_forms(path))
        named.append(f'{label} {path}')
        if working:
            work.extend(_forms(path))
        if label in TOOL_LABELS and home and _under(real, home) and path not in home_path:
            home_path.append(path)

    folder(kit, 'the kit', working=True)
    if cwd_given:
        folder(cwd, '--cwd', working=True)
    # a worktree's git folder can sit in the clone it was cut from: the kit's and the --cwd's are read too (the git
    # folder only, never that clone's other files)
    for path in [kit] + ([cwd] if cwd_given else []):
        folder(git_common_dir(path), 'its git folder', strict=False, working=True)
    for key in FOLDER_SETTINGS:
        folder(environ.get(key, ''), key, working=key in WORK_SETTINGS)
    for p in environ.get('ROLE_READ_ALLOW', '').split(','):
        folder(p.strip(), 'ROLE_READ_ALLOW', working=True)
    if environ.get('LOOP_CONFIG') and os.path.isabs(environ['LOOP_CONFIG']):
        literals.extend(_forms(environ['LOOP_CONFIG']))
    # system tools: each folder on PATH that is not too wide (one that is, such as the home folder, is left out)
    for p in environ.get('PATH', '').split(os.pathsep):
        folder(p, 'PATH', strict=False)
    # the Python that runs run-role, and the command the role starts (its real folder: a link on PATH points there)
    folder(sys.base_prefix, 'Python', strict=False)
    folder(os.path.dirname(os.path.realpath(sys.executable)), 'Python', strict=False)
    cli = CLI_OF.get(launcher) or CLI_OF.get(os.path.basename(words[0]) if words else '')
    for w in (words[:1] + ([cli] if cli else [])):
        found = shutil.which(w, path=environ.get('PATH')) if w and not os.path.isabs(w) else w
        if found:
            folder(os.path.dirname(os.path.realpath(found)), 'the agent command', strict=False)
    real_home = os.path.realpath(environ.get('HOME', '')) if environ.get('HOME') else ''
    for kind, rel in CLI_HOME.get(cli, ()):
        if real_home:
            (subpaths if kind == 'subpath' else literals).append(os.path.join(real_home, rel))
    no_write = [os.path.join(real_home, rel) for rel in CLI_NO_WRITE.get(cli, ()) if real_home]
    if wide:
        return Plan(False, 'a folder a role would read is too wide: ' + '; '.join(wide))
    cwd_real = os.path.realpath(cwd)
    if any(_under(cwd_real, r) for r in roots) and not any(_under(cwd_real, os.path.realpath(s)) for s in subpaths):
        return Plan(False, f'the folder it would start in ({cwd}) is not one a role may read: start run-role from '
                           'inside the kit, ROOT or the state folder, or name the role\'s worktree with --cwd')
    return Plan(True, '', profile_text(subpaths, literals, roots, work, no_write), named, home_path)


def self_check(p, kit, environ):
    """'' when, inside p's sandbox, a listing of each denied root that exists is refused and a listing of the kit
    succeeds; else what went wrong. A plan that is not confined is returned as it is."""
    if not p.confined:
        return ''
    ls = '/bin/ls'
    for r in deny_roots(environ):
        if os.path.isdir(r):
            rc = sp.run(p.argv([ls, r]), stdout=sp.DEVNULL, stderr=sp.DEVNULL).returncode
            if rc == 0:
                return f'a listing of {r} was not refused inside the sandbox'
    rc = sp.run(p.argv([ls, kit]), stdout=sp.DEVNULL, stderr=sp.DEVNULL).returncode
    if rc != 0:
        return f'a listing of the kit ({kit}) was refused inside the sandbox, so a role could not run'
    return ''


def checked_plan(environ, kit, cwd, words, launcher, cwd_given=False, check=self_check):
    """plan(), then the check before a start: a plan whose sandbox does not hold is not confined, and says why."""
    p = plan(environ, kit, cwd, words, launcher, cwd_given)
    failed = check(p, kit, environ)
    return Plan(False, failed) if failed else p
