#!/usr/bin/env python3
"""Start checks, open-PR reconciling and the role launcher for the bug-fix loop.

    loop.py preflight [--finders a,b] [--offline]
        Everything a real run needs, checked before it starts, reported as one list: first the
        lines that start `MISSING:` (each one stops a run), then the lines that start `NOTE:`
        (a check that was not made, or a fact the run goes on with). Exit 1 if anything is
        MISSING. --offline skips the GitHub checks (for a local self-test). What it checks:
        - the required settings (GH_FORK_OWNER only a NOTE under NO_FETCH=1 and PUBLISH=off), and that the first word of ROLE_CMD and COACH_CMD is a command
          that exists (a path must be written in full; the kit's launchers/claude-code.sh also
          needs `claude` on PATH);
        - the clone's remotes `upstream` and `origin`, the gh account (the fork owner, with no
          write role on UPSTREAM_REPO) and open PRs this state folder does not know;
        - Node at the major version the repository's CI names, and node_modules against the
          lockfile, where WORKDIR has a package.json;
        - OpenSSL 3 or later first on PATH, only where the repository needs it: NEEDS_OPENSSL=1,
          or NEEDS_OPENSSL unset on the default UPSTREAM_REPO with a remote (under NO_FETCH=1 an
          unset NEEDS_OPENSSL is not checked, and a NOTE says so);
        - gitleaks on PATH (GITLEAKS_BIN), and the publisher's own scanner folder
          $ROOT/tools/gitleaks/ (the binary, gitleaks.sha256, and that the hash matches);
        - each command or path in METHOD_TOOLS, the tools the method cards of this run need.
          Unset, none is checked and a NOTE says so;
        - each v0.3.1 finder tool named with --finders (default: none).
        Two settings change what is expected:
        - NO_FETCH=1 (a repository with no remote): no `upstream` and no `origin` is expected,
          and the GitHub account and open-PR checks are skipped with a NOTE. No gh call is made.
        - PUBLISH=off (this copy never publishes; the publisher refuses --go): a missing
          `origin` and open PRs this state folder does not know are NOTEs.
    loop.py reconcile
        Open PRs whose author is GH_FORK_OWNER on UPSTREAM_REPO that no round and no owner has
        claimed. Any found: exit 1 ("reconcile first"). A new state folder cannot hide them.
        Pull requests by anyone else are never listed. Under NO_FETCH=1 it makes no gh call,
        prints a NOTE and exits 0. Under PUBLISH=off it lists what it found as a NOTE and exits 0.
    loop.py record-pr ROUND N [N...]
        The Coordinator records each PR it opened (step 11).
    loop.py adopt --by OWNER --label TEXT N [N...]
        The owner claims open PRs this state folder did not open (an older run, a hand PR).
        They then count for follow-up and for the start gate like the loop's own.
    loop.py run-role ROLE (--round R | --run RUN) --prompt-file F [--id ID] [--cwd DIR] [--model NAME]
                     [--pid-file P [--detach]]
        Start one role as its own process, from ROLE_CMD plus the prompt, with an environment
        built from a short allow-list. See "What run-role enforces" below. ROLE is a v0.9 name
        (mapper, hunter, decider, rater, fixer, adversary, reviewer, maintainer-pass, repair,
        question, sweep, coach, coordinator) or a v0.3.1 name (finder, bug-fixer,
        independent-reviewer, drop-recheck). --round R records the start under
        $STATE_DIR/rounds/R/ (v0.3.1); --run RUN records it under $STATE_DIR/runs/RUN/ (v0.9).
        --model NAME starts this one role on another model: NAME goes to the command in ROLE_CMD as its first
        argument, which is where the kit's launchers/claude-code.sh takes an optional model. Where ROLE_CMD is that
        launcher followed by one word (its default model), NAME replaces that word. NAME must be a plain name
        (letters, digits, . _ : -, starting with a letter or digit), and is recorded in dispatch.json. For an agent
        command that does not take a model as its first argument, set the model in ROLE_CMD and do not use --model.
        --pid-file P writes P (JSON: pid, role, id, run, started, log, state) when the role starts, and again when
        it ends with `state: ended`, `exit` and `ended`. A start is refused while P names a process that is still
        running. --detach (needs --pid-file) checks every argument as a start would, then starts the same command
        in a new session with its output in the role's log, writes P with that process's id, prints one line that
        starts `<role> <id> started detached` and exits 0 without waiting. P must sit inside the state folder,
        ROOT or SCRATCH. (2026-12-02, dry run R20261202-1: the Coordinator wrote its own starter scripts to run
        roles in the background.)

What run-role enforces, and what it does not:
- The role's environment holds only ROLE_KEEP, the loop's settings, KIT (this kit's folder) and the
  names in ROLE_PASS (for the agent CLI's own model login). No GitHub token, no SSH agent socket.
- gh sees an empty config folder, so it is signed out. git has every credential helper turned
  off and every github.com push URL rewritten to an address that fails, so `git push` cannot work.
- Finders and Hunters write to a fresh private folder outside STATE_DIR with their own copy of
  known.json; their output moves into place only when they exit: a finder's into
  <round or run folder>/findings/<id>/, a Hunter's into <round or run folder>/hunt/<id>/ (the
  Coordinator names <id> for the method and area, for example break-it.sleep-import). Neither can
  read another's output by its known path while both run. A Hunter's known.json is the round or
  run folder's copy when there is one, else $STATE_DIR/memory/known.json.
- It cannot stop a role that runs as your user from opening files by absolute path (for
  example ~/.config/gh) or asking the macOS keychain directly. Only a separate user account or
  a container stops that. The docs/v0.3.1/roles.md table says the same.
- Each start is recorded in dispatch.json in the round or run folder: the variable NAMES the
  role got (never values) and what was disabled.
- Where SCRATCH is set, the role's TMPDIR is $SCRATCH/tmp, so a tool's temp files land where
  the role pages allow. It cannot stop a role from writing to another folder by its path.
- After a v0.9 role exits, a folder under $STATE_DIR/runs/ that was not there when it started
  and is not this run is printed as a line that starts `NOTE:` and added to the role's log.
  Another run opened at the same time gives the same line. Nothing is stopped or removed.
"""
import argparse
import fcntl
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess as sp
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROLES_V03 = ('finder', 'decider', 'bug-fixer', 'repair', 'independent-reviewer', 'coach', 'drop-recheck')
ROLES_V09 = ('mapper', 'hunter', 'decider', 'rater', 'fixer', 'adversary', 'reviewer', 'maintainer-pass', 'repair',
             'question', 'sweep', 'coach', 'coordinator')
ROLES = ROLES_V03 + tuple(r for r in ROLES_V09 if r not in ROLES_V03)
# Roles that must not see each other's output while they run: role -> the subfolder their output lands in.
PRIVATE_OUT = {'finder': 'findings', 'hunter': 'hunt'}
ROLE_KEEP = ('PATH', 'HOME', 'USER', 'LOGNAME', 'SHELL', 'LANG', 'LC_ALL', 'LC_CTYPE', 'TERM', 'TMPDIR')
NEVER_PASS = re.compile(r'^(GH_|GITHUB_|SSH_|GIT_)|TOKEN$', re.I)
DEFAULT_UP = 'DrBradStanfield/roadmap'
FINDER_TOOLS = {  # finder: (setting, must be a folder or a file)
    'fmsm': ('FMSM_SKILL_DIR', 'dir'),
    'trail-of-bits': ('TOB_SKILLS_DIR', 'dir'),
    'tech-debt-audit': ('TECH_DEBT_SKILL', 'file'),
    'open-code-review': ('OCR_BIN', 'cmd'),
}


def _loop_settings():
    """Fill unset settings from the kit's loop.env (scripts/loopenv.py)."""
    sys.path.insert(0, HERE)
    import loopenv
    loopenv.load()
    return loopenv


LE = _loop_settings()


def env(k, default=''):
    return os.environ.get(k) or default


def up():
    return env('UPSTREAM_REPO', DEFAULT_UP)


def no_fetch():
    """NO_FETCH=1: the repository has no remote. The gates read the same setting the same way."""
    return env('NO_FETCH') == '1'


def publish_off():
    """PUBLISH=off: this copy never publishes. publisher/new_pr.py refuses --go under it."""
    return env('PUBLISH').strip().lower() == 'off'


def sh(args, **kw):
    try:
        r = sp.run(args, capture_output=True, text=True, timeout=kw.pop('timeout', 120), **kw)
    except (OSError, sp.TimeoutExpired) as e:
        return 127, '', str(e)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def state_dir():
    sd = env('STATE_DIR')
    if not sd:
        sys.exit('loop.py: STATE_DIR is not set (loop.env)')
    os.makedirs(sd, exist_ok=True)
    return sd


# ---------------------------------------------------------------- PRs known to this state folder

def prs_file():
    return os.path.join(state_dir(), 'prs.jsonl')


def known_prs():
    out = {}
    p = prs_file()
    if os.path.exists(p):
        with open(p) as f:
            for n, ln in enumerate(f, 1):
                if ln.strip():
                    try:
                        r = json.loads(ln)
                    except ValueError:
                        sys.exit(f'loop.py: {p}:{n} is damaged; repair it by hand')
                    out[int(r['pr'])] = r
    return out


def add_prs(nums, **rec):
    with open(prs_file(), 'a') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        for n in nums:
            f.write(json.dumps({'pr': n, 'at': time.strftime('%Y-%m-%dT%H:%M:%S%z'), **rec}) + '\n')


def open_upstream_prs():
    """(problem, [numbers]) for open PRs by GH_FORK_OWNER on upstream."""
    owner = env('GH_FORK_OWNER')
    if not owner:
        return 'GH_FORK_OWNER is not set', []
    rc, out, err = sh(['gh', 'pr', 'list', '-R', up(), '--author', owner, '--state', 'open',
                       '--limit', '1000', '--json', 'number'])
    if rc:
        return f'could not list open PRs on {up()}: {err or out}', []
    try:
        return '', sorted(int(x['number']) for x in json.loads(out or '[]'))
    except (ValueError, KeyError, TypeError):
        return f'unreadable answer from gh pr list: {out[:200]}', []


NO_REMOTE_NOTE = 'NO_FETCH=1: this repository has no remote, so there are no pull requests to reconcile; gh was not called'


def reconcile_state():
    """('ok', ''), ('unknown', text) for open PRs by GH_FORK_OWNER that this state folder does not know, or
    ('error', text) when the list could not be read. Callers skip it under NO_FETCH=1."""
    why, nums = open_upstream_prs()
    if why:
        return 'error', why
    unknown = [n for n in nums if n not in known_prs()]
    if not unknown:
        return 'ok', ''
    shown = ', '.join(f'#{n}' for n in unknown[:15]) + (' ...' if len(unknown) > 15 else '')
    return 'unknown', (
        f'{len(unknown)} open PR(s) opened by GH_FORK_OWNER ({env("GH_FORK_OWNER")}) on {up()} that no round in '
        f'this state folder opened and no owner adopted ({shown}). This check reads only pull requests whose '
        'author is GH_FORK_OWNER: pull requests by other contributors, and the maintainer\'s own, are never '
        'listed and need no adopting. `adopt` records that these are the loop account\'s pull requests from '
        'outside this state folder (an older state folder, another machine, opened by hand), so this loop '
        'follows them up and counts them at the start gate. It changes nothing on GitHub. Reconcile first: '
        'the owner runs `loop.py adopt --by <owner> --label <where they came from> N...`. A copy that never '
        'publishes sets PUBLISH=off, and they are then listed as a NOTE')


def reconcile_problems():
    kind, text = reconcile_state()
    return [text] if kind != 'ok' else []


# ---------------------------------------------------------------- preflight

def node_major_wanted(workdir):
    for name in ('.nvmrc', '.node-version'):
        p = os.path.join(workdir, name)
        if os.path.exists(p):
            m = re.search(r'(\d+)', open(p).read())
            if m:
                return m.group(1), name
    wf = os.path.join(workdir, '.github', 'workflows')
    if os.path.isdir(wf):
        for f in sorted(os.listdir(wf)):
            m = re.search(r'node-version:\s*["\']?(\d+)', open(os.path.join(wf, f), errors='replace').read())
            if m:
                return m.group(1), f'.github/workflows/{f}'
    return None, None


def tool_path():
    extra = [p for p in (env('NODE_BIN_DIR'), env('EXTRA_PATH')) if p]
    return ':'.join(extra + [env('PATH')])


def command_problem(key):
    """'' when the first word of the command in setting `key` can be started, else why it cannot."""
    val = env(key)
    if not val:
        return ''   # an unset required setting is reported once, by name
    try:
        words = shlex.split(val)
    except ValueError as e:
        return f'{key} is not a command line a shell could split ({e})'
    if not words:
        return f'{key} holds no command'
    first = words[0]
    if os.sep in first and not os.path.isabs(first):
        return (f'{key}: {first} is a relative path; write it out in full, because a role started with --cwd does '
                'not find a relative one')
    if not shutil.which(first):
        return f'{key}: {first} is not on PATH' if os.sep not in first else f'{key}: {first} does not exist or is not executable'
    if os.path.basename(first) == 'claude-code.sh' and not shutil.which('claude'):
        return f'{key}: {first} starts the `claude` command, which is not on PATH'
    return ''


def openssl_needed(probs):
    """Whether this repository needs OpenSSL 3 or later: NEEDS_OPENSSL=1 or 0; unset, only the default UPSTREAM_REPO does."""
    v = env('NEEDS_OPENSSL').strip()
    if v not in ('', '0', '1'):
        probs.append(f'NEEDS_OPENSSL must be 1 or 0 (got {v[:20]!r})')
        return True
    return v == '1' if v else (up() == DEFAULT_UP and not no_fetch())


def scanner_folder_problem(root):
    """'' when $ROOT/tools/gitleaks/ holds the binary and a gitleaks.sha256 that matches it, else what is wrong.
    gates/gates.py (gitleaks_if_present) needs the same three things and refuses a publish without them."""
    folder = os.path.join(root, 'tools', 'gitleaks')
    binary, shafile = os.path.join(folder, 'gitleaks'), os.path.join(folder, 'gitleaks.sha256')
    if not os.path.isfile(binary) or not os.path.isfile(shafile):
        return f'the publisher\'s secret scanner is not installed: {folder} needs the binary `gitleaks` and `gitleaks.sha256`'
    try:
        with open(shafile, encoding='utf-8', errors='replace') as f:
            want = (f.read().split() or [''])[0].lower()
        h = hashlib.sha256()
        with open(binary, 'rb') as f:
            for chunk in iter(lambda: f.read(1 << 20), b''):
                h.update(chunk)
    except OSError as e:
        return f'the publisher\'s secret scanner in {folder} could not be read ({e})'
    if h.hexdigest() != want:
        return f'the publisher\'s secret scanner in {folder} does not match gitleaks.sha256; the publisher would refuse it'
    return ''


def preflight(finders, offline):
    """(problems, notes). A problem is printed as MISSING and stops a run. A note is a check that was not made, or
    a fact the run goes on with."""
    probs, notes = [], []
    with_path = dict(os.environ, PATH=tool_path())
    dry = LE.dry_run(env)
    for k in ('STATE_DIR', 'WORKDIR', 'OWNERS', 'MAINTAINER_LOGINS', 'GH_FORK_OWNER', 'COACH_CMD', 'ROLE_CMD'):
        if env(k):
            continue
        if dry and k in LE.DRY_RUN_OPTIONAL:
            # cold-start run R20261203-1: a local copy with no fork had to invent a login for this
            notes.append(f'{k} is not set: under NO_FETCH=1 and PUBLISH=off nothing pushes, opens a pull request or calls gh')
        else:
            probs.append(f'{k} is not set (loop.env)')
    # ATTRIBUTION is read only by the v0.3.1 publish driver (scripts/publish/driver.py); a v0.9 run's sign-off line
    # is AGENT_NAME's. Preflight no longer notes it (2026-12-02, dry run R20261202-1: a NOTE about a key no page listed).
    if not env('PUBLISH_LEDGER_DIR'):
        notes.append('PUBLISH_LEDGER_DIR is not set: the publisher keeps published.jsonl, ci.jsonl and outbox.txt beside '
                     'its own script, inside the kit. Set it to a folder under the state folder (docs/first-run.md, section 3)')
    pub = env('PUBLISH').strip().lower()
    if pub not in ('', 'on', 'off'):
        probs.append(f'PUBLISH must be on or off (got {pub[:20]!r})')
    if publish_off():
        notes.append('PUBLISH=off: this copy never publishes; the publisher refuses --go')
    nf = no_fetch()
    wd = env('WORKDIR')
    if wd:
        if nf:
            notes.append('NO_FETCH=1: this repository has no remote, so the remotes `upstream` and `origin` were not checked')
        else:
            for remote, want in (('upstream', up()), ('origin', f'{env("GH_FORK_OWNER")}/')):
                rc, url, _ = sh(['git', 'remote', 'get-url', remote], cwd=wd)   # WORKDIR is git's cwd, never an argument
                if rc and remote == 'origin' and publish_off():
                    notes.append('WORKDIR has no `origin` remote: nothing can be pushed from this clone, which PUBLISH=off allows')
                elif rc or want.lower() not in url.lower():
                    probs.append(f'WORKDIR remote {remote} should point at {want.rstrip("/")} (got {url or "nothing"})')
        if os.path.exists(os.path.join(wd, 'package.json')):
            major, src = node_major_wanted(wd)
            rc, v, _ = sh(['node', '-v'], env=with_path)
            if rc:
                probs.append('node does not run (NODE_BIN_DIR, PATH)')
            elif not major:
                probs.append('cannot tell which Node CI uses (no .nvmrc, .node-version or node-version: in workflows)')
            elif not v.lstrip('v').startswith(major + '.'):
                probs.append(f'node is {v}, CI uses {major} ({src}); set NODE_BIN_DIR')
        else:
            notes.append('WORKDIR has no package.json: Node and node_modules were not checked')
        lock = os.path.join(wd, 'package-lock.json')
        stamp = os.path.join(wd, 'node_modules', '.package-lock.json')
        if os.path.exists(lock) and not (os.path.exists(stamp) and os.path.getmtime(stamp) >= os.path.getmtime(lock)):
            probs.append('node_modules is missing or older than package-lock.json; run `npm ci --ignore-scripts` in WORKDIR')
    if openssl_needed(probs):
        rc, v, _ = sh(['openssl', 'version'], env=with_path)
        m = re.match(r'OpenSSL (\d+)\.', v or '')
        if rc or not m or int(m.group(1)) < 3:
            probs.append(f'OpenSSL 3 or later is not first on PATH (got {v or "nothing"}); put its bin folder in EXTRA_PATH')
    elif no_fetch() and not env('NEEDS_OPENSSL').strip():
        notes.append('OpenSSL was not checked: NEEDS_OPENSSL is unset and NO_FETCH=1, so nothing says which repository this '
                     'copy is. A local copy of a repository whose tests need OpenSSL 3 sets NEEDS_OPENSSL=1')
    else:
        notes.append('OpenSSL was not checked: no setting says this repository needs it (NEEDS_OPENSSL=1 checks it)')
    rc, _, _ = sh([env('GITLEAKS_BIN', 'gitleaks'), 'version'])
    if rc:
        probs.append('gitleaks does not run (GITLEAKS_BIN)')
    root = env('ROOT')
    if root:
        why = scanner_folder_problem(root)
        if why:
            probs.append(why + ' (docs/first-run.md, section 2)')
    else:
        notes.append('ROOT is not set: the publisher\'s secret scanner folder ($ROOT/tools/gitleaks/) was not checked')
    for k in ('COACH_CMD', 'ROLE_CMD'):
        why = command_problem(k)
        if why:
            probs.append(why)
    tools = [t.strip() for t in env('METHOD_TOOLS').split(',') if t.strip()]
    for t in tools:
        if not (shutil.which(t, path=tool_path()) or os.path.exists(os.path.expanduser(t))):
            probs.append(f'METHOD_TOOLS: {t} is not on PATH and is not a file or a folder')
    if not tools:
        notes.append('METHOD_TOOLS is not set: no tool of a method card was checked; each Hunter proves its own '
                     'instruments, and the repo profile (field 11) says which cards have their tools here')
    for f in finders:
        if f not in FINDER_TOOLS:
            probs.append(f'unknown finder {f}')
            continue
        key, kind = FINDER_TOOLS[f]
        val = env(key)
        ok = bool(val) and (os.path.isdir(val) if kind == 'dir' else os.path.isfile(val) if kind == 'file'
                            else bool(shutil.which(val)))
        if not ok:
            probs.append(f'{f}: its pinned tool is not installed ({key}={val or "unset"})')
    if nf:
        notes.append('NO_FETCH=1: the GitHub sign-in, the account\'s role and open PRs were not checked; gh was not called')
    elif offline:
        notes.append('offline: GitHub sign-in, upstream role and open-PR checks skipped')
    else:
        rc, who, err = sh(['gh', 'api', 'user', '-q', '.login'])
        if rc:
            probs.append(f'gh is not signed in: {err[:120]}')
        elif who != env('GH_FORK_OWNER'):
            probs.append(f'gh is signed in as {who}, not GH_FORK_OWNER {env("GH_FORK_OWNER")}')
        rc, perms, err = sh(['gh', 'api', f'repos/{up()}', '-q', '.permissions'])
        try:
            p = json.loads(perms) if not rc else None
        except ValueError:
            p = None
        if p is None:
            probs.append(f'could not read this account\'s role on {up()}')
        elif any(p.get(k) for k in ('admin', 'maintain', 'push')):
            probs.append(f'the account can write to {up()}; the loop must run from an account that cannot merge')
        kind, text = reconcile_state()
        if kind == 'unknown' and publish_off():
            notes.append(text)
        elif kind != 'ok':
            probs.append(text)
    return probs, notes


# ---------------------------------------------------------------- run-role

def role_env(sd, ghdir):
    keep = {k: os.environ[k] for k in ROLE_KEEP if k in os.environ}
    keep.update({k: os.environ[k] for k in LE.KEYS if os.environ.get(k)})
    for name in filter(None, env('ROLE_PASS').split(',')):
        name = name.strip()
        if NEVER_PASS.search(name):
            sys.exit(f'loop.py: ROLE_PASS may not hand {name} to a role')
        if name in os.environ:
            keep[name] = os.environ[name]
    os.makedirs(ghdir, exist_ok=True)
    ssh_user = 'git' + '@'
    cfg = [('credential.helper', '')]  # an empty value clears every helper set elsewhere
    cfg += [('url.https://push-disabled-by-loop.invalid/.pushInsteadOf', u)
            for u in ('https://github.com/', ssh_user + 'github.com:', 'ssh://' + ssh_user + 'github.com/')]
    keep['KIT'] = LE.ROOT   # the kit's own folder, so a role's shell can run `$KIT/gates/...` as its prompt writes it
    tmp = scratch_tmp()
    if tmp:
        keep['TMPDIR'] = tmp   # a role's temp files land under $SCRATCH, which every page allows, not in the system temp folder
    keep.update(GH_CONFIG_DIR=ghdir, GH_PROMPT_DISABLED='1', GIT_TERMINAL_PROMPT='0', GIT_CONFIG_NOSYSTEM='1',
                GIT_CONFIG_COUNT=str(len(cfg)), LOOP_CONFIG=LE.path() if os.path.exists(LE.path()) else os.devnull)
    for i, (k, v) in enumerate(cfg):
        keep[f'GIT_CONFIG_KEY_{i}'], keep[f'GIT_CONFIG_VALUE_{i}'] = k, v
    return keep


def scratch_tmp():
    """$SCRATCH/tmp, made if missing, or '' when SCRATCH is unset or is not a folder. Why: in the third dry run a
    Mapper and a Hunter each wrote a file to the system temp folder, which their pages forbid, through a tool's
    default."""
    scratch = env('SCRATCH')
    if not scratch or not os.path.isdir(scratch):
        return ''
    root = os.path.realpath(scratch)
    tmp = os.path.realpath(os.path.join(root, 'tmp'))
    if not tmp.startswith(root.rstrip(os.sep) + os.sep):      # a link named tmp that points out of scratch
        return ''
    os.makedirs(tmp, exist_ok=True)
    return tmp


def other_run_folders(sd):
    """The names of the folders under $STATE_DIR/runs."""
    runs = os.path.join(sd, 'runs')
    return {n for n in os.listdir(runs) if os.path.isdir(os.path.join(runs, n))} if os.path.isdir(runs) else set()


def record_dispatch(rd, entry):
    p = os.path.join(rd, 'dispatch.json')
    with open(os.path.join(rd, '.dispatch.lock'), 'w') as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        d = {'agents': []}
        if os.path.exists(p):
            with open(p) as f:
                d = json.load(f)
        d.setdefault('agents', []).append(entry)
        with open(p + '.tmp', 'w') as f:
            json.dump(d, f, indent=1)
        os.replace(p + '.tmp', p)


def watch(verb, role, mid):
    sh([sys.executable, '-I', os.path.join(HERE, 'coach', 'watch.py'), verb, role, '--id', mid])


def renew_coordinator():
    """Keep the Coordinator in the watch: a `begin` stops counting after ACTIVITY_TTL_MIN (default 120) unless it is
    begun again, and a Coordinator that is waiting on a role makes no other call. Only a begin that is still
    counting is renewed: none is made here."""
    sh([sys.executable, '-I', os.path.join(HERE, 'coach', 'watch.py'), 'renew', 'coordinator'])


MODEL_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,99}')


def role_argv(cmd, model, prompt):
    """The role's command line: the words of ROLE_CMD, the model as the first argument when one is named, then the
    prompt. For the kit's launcher followed by one word, that word is its default model and the named one replaces it."""
    words = shlex.split(cmd)
    if model:
        rest = words[1:]
        if os.path.basename(words[0]) == 'claude-code.sh' and len(rest) == 1:
            rest = []
        words = [words[0], model] + rest
    return words + [prompt]


def run_role(a):
    if a.role not in ROLES:
        sys.exit(f'loop.py: unknown role {a.role} ({", ".join(ROLES)})')
    if bool(a.round) == bool(a.run):
        sys.exit('loop.py: give exactly one of --round R (v0.3.1 rounds/) or --run RUN (v0.9 runs/)')
    name = a.round or a.run
    id_m, name_m = re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', a.id or a.role), re.fullmatch(r'[A-Za-z0-9._-]+', name)
    if not id_m or not name_m or not name.strip('.'):
        sys.exit('loop.py: --id, --round and --run may hold only letters, digits, . _ -')
    name, mid = name_m.group(0), id_m.group(0)   # the text the patterns matched: one plain path part each
    role = ROLES[ROLES.index(a.role)] if isinstance(ROLES, (list, tuple)) else next(r for r in ROLES if r == a.role)
    model = ''
    if a.model:
        model_m = MODEL_RE.fullmatch(a.model)
        if model_m is None:
            sys.exit('loop.py: --model must be a plain model name (letters, digits, . _ : -)')
        model = model_m.group(0)                 # the matched text is what reaches the command
    prompt_file, role_cwd = os.path.realpath(a.prompt_file), (os.path.realpath(a.cwd) if a.cwd else None)
    if not os.path.isfile(prompt_file):
        sys.exit(f'loop.py: --prompt-file {a.prompt_file!r} is not a file')
    if role_cwd is not None and not os.path.isdir(role_cwd):
        sys.exit(f'loop.py: --cwd {a.cwd!r} is not a folder')
    cmd = env('ROLE_CMD')
    if not cmd:
        sys.exit('loop.py: ROLE_CMD is not set (loop.env): the agent CLI that takes a prompt, e.g. claude -p')
    sd = state_dir()
    # the prompt file must sit in a folder the loop owns: the state folder, the working root or scratch
    roots = [os.path.realpath(r) for r in (sd, env('ROOT'), env('SCRATCH')) if r]
    real = os.path.realpath(a.prompt_file)
    if not any(real.startswith(r.rstrip(os.sep) + os.sep) for r in roots):
        sys.exit(f'loop.py: --prompt-file {a.prompt_file!r} is outside the state folder, ROOT and SCRATCH')
    prompt_file = real
    pid_file = ''
    if a.detach and not a.pid_file:
        sys.exit('loop.py: --detach needs --pid-file P, so the Coordinator can find the process again')
    if a.pid_file:
        pid_file = os.path.realpath(a.pid_file)
        if not any(pid_file.startswith(r.rstrip(os.sep) + os.sep) for r in roots) or os.path.isdir(pid_file):
            sys.exit(f'loop.py: --pid-file {a.pid_file!r} is not a file path inside the state folder, ROOT or SCRATCH')
        alive = live_pid(pid_file)
        if alive:
            sys.exit(f'loop.py: {pid_file} names process {alive}, which is still running: never two copies of one role')
    rd = os.path.join(sd, 'rounds' if a.round else 'runs', name)
    os.makedirs(os.path.join(rd, 'logs'), exist_ok=True)
    with open(prompt_file) as f:
        prompt = f.read()
    private = PRIVATE_OUT.get(a.role)
    final_out = os.path.join(rd, private, mid) if private else ''
    out = ''
    if private and os.path.exists(final_out) and os.listdir(final_out):
        sys.exit(f'loop.py: {final_out} already has output; a {a.role} never overwrites another run')
    log_path = os.path.join(rd, 'logs', f'{role}-{mid}.log')
    record = {'role': a.role, 'id': mid, 'run': name, 'log': log_path}
    if a.detach:
        child = [sys.executable, '-I', os.path.abspath(__file__), 'run-role', a.role, '--run' if a.run else '--round', name,
                 '--prompt-file', prompt_file, '--id', mid, '--pid-file', pid_file]
        child += (['--cwd', role_cwd] if role_cwd else []) + (['--model', model] if model else [])
        with open(log_path, 'a') as log:
            p = sp.Popen(child, stdin=sp.DEVNULL, stdout=log, stderr=sp.STDOUT, start_new_session=True)
        write_pid(pid_file, dict(record, pid=p.pid, started=now_utc(), state='running'))
        print(f'{a.role} {mid} started detached: pid {p.pid}; pid file {pid_file}; log {log_path}')
        return 0
    if pid_file:
        write_pid(pid_file, dict(record, pid=os.getpid(), started=now_utc(), state='running'))
    if private:
        out = tempfile.mkdtemp(prefix=f'{role}-{mid}-')
        known = next((p for p in (os.path.join(rd, 'known.json'), os.path.join(sd, 'memory', 'known.json'))
                      if os.path.exists(p)), '')
        if known:
            shutil.copy(known, os.path.join(out, 'known.json'))
        prompt = prompt.replace('$OUT', out).replace('$KNOWN', os.path.join(out, 'known.json'))
    e = role_env(sd, os.path.join(sd, '.no-gh'))
    if out:
        e.update(OUT=out, KNOWN=os.path.join(out, 'known.json'))
    argv = role_argv(cmd, model, prompt)
    record_dispatch(rd, {'role': a.role, 'id': mid, 'runtime': shlex.split(cmd)[0], 'started': time.time(),
                         'model': model or 'as ROLE_CMD has it',
                         'env_names': sorted(e), 'github': 'gh signed out (empty GH_CONFIG_DIR); git credential '
                         'helpers off; github.com push URLs rewritten to fail; no SSH agent socket',
                         'not_enforced': 'files under HOME and the macOS keychain stay reachable to a process '
                         'running as this user', 'writes': final_out or 'per its template'})
    watch('begin', a.role, mid)
    renew_coordinator()
    runs_before = other_run_folders(sd) if a.run else set()
    rc = None
    try:
        with open(log_path, 'a') as log:
            rc = sp.run(argv, env=e, stdout=log, stderr=sp.STDOUT, cwd=role_cwd).returncode
    finally:
        # A run folder that appeared while the role ran and is not this run: most likely a path with a mistyped
        # run id (in the third dry run a Fixer wrote edges.md under runs/<run id>-1/ and two checkers found it gone).
        strays = sorted(other_run_folders(sd) - runs_before - {name}) if a.run else []
        if strays:
            note = (f'NOTE: while {a.role} {mid} ran, {len(strays)} new folder(s) appeared under runs/ beside this run '
                    f'({name}): {", ".join(strays[:10])}. A role writes only inside its own run folder: look for a file '
                    'written to a mistyped path, and tell the owner')
            print(note)
            with open(os.path.join(rd, 'logs', f'{role}-{mid}.log'), 'a') as log:
                log.write(note + '\n')
        watch('end', a.role, mid)
        renew_coordinator()
        if out:
            os.makedirs(os.path.dirname(final_out), exist_ok=True)
            if os.path.exists(final_out):
                os.rmdir(final_out)  # empty, checked above
            shutil.move(out, final_out)
            # cold-start run R20261203-1: each Hunter's reply named its private folder, gone after the move
            moved = (f'{a.role} {mid}: its output is now in {final_out}; the folder its reply names was moved '
                     'there')
            print(moved)
            with open(log_path, 'a') as log:
                log.write(moved + '\n')
        if pid_file:
            write_pid(pid_file, dict(record, pid=os.getpid(), state='ended', exit=rc, ended=now_utc()))
    print(f'{a.role} {mid} exit {rc}')
    return rc


def now_utc():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


def write_pid(path, data):
    """The pid file, written whole through a temp file beside it, so a reader never sees half of it."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(data, f)
    os.replace(tmp, path)


def live_pid(path):
    """The process id a pid file names, when its state is running and that process is alive (not this one)."""
    try:
        with open(path) as f:
            data = json.load(f)
        pid = int(data.get('pid'))
    except (OSError, ValueError, TypeError, AttributeError):
        return 0
    if data.get('state') != 'running' or pid == os.getpid() or pid <= 0:
        return 0
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return 0
    except PermissionError:
        return pid
    return pid


# ---------------------------------------------------------------- main

def main(argv):
    ap = argparse.ArgumentParser(prog='loop.py', description='Start checks and role launcher.')
    sub = ap.add_subparsers(dest='cmd', required=True)
    pf = sub.add_parser('preflight')
    pf.add_argument('--finders', default='', help='v0.3.1 finder tools to check, comma separated (default: none): '
                    + ', '.join(FINDER_TOOLS))
    pf.add_argument('--offline', action='store_true')
    sub.add_parser('reconcile')
    rp = sub.add_parser('record-pr')
    rp.add_argument('round')
    rp.add_argument('n', type=int, nargs='+')
    ad = sub.add_parser('adopt')
    ad.add_argument('--by', required=True)
    ad.add_argument('--label', required=True)
    ad.add_argument('n', type=int, nargs='+')
    rr = sub.add_parser('run-role')
    rr.add_argument('role')
    rr.add_argument('--round', default='', help='v0.3.1: record the start under $STATE_DIR/rounds/<round>/')
    rr.add_argument('--run', default='', help='v0.9: record the start under $STATE_DIR/runs/<run>/')
    rr.add_argument('--prompt-file', required=True)
    rr.add_argument('--id', default='')
    rr.add_argument('--cwd', default='')
    rr.add_argument('--model', default='', help='the model for this one role: handed to the ROLE_CMD command as its first argument')
    rr.add_argument('--pid-file', default='', help='write the role process id here at the start, and its exit at the end')
    rr.add_argument('--detach', action='store_true', help='start the role in the background and return at once (needs --pid-file)')
    a = ap.parse_args(argv)

    if a.cmd == 'preflight':
        probs, notes = preflight([f for f in a.finders.split(',') if f], a.offline)
        for p in probs:
            print('MISSING: ' + p)
        for n in notes:
            print('NOTE: ' + n)
        print('ready' if not probs else f'{len(probs)} problem(s); fix them before starting')
        return 1 if probs else 0
    if a.cmd == 'reconcile':
        if no_fetch():
            print('NOTE: ' + NO_REMOTE_NOTE)
            return 0
        kind, text = reconcile_state()
        if kind == 'unknown' and publish_off():
            print('NOTE: ' + text)
            print('NOTE: PUBLISH=off: this copy never publishes, so a run may go on. None of these is followed up '
                  'from this state folder until an owner adopts it')
            return 0
        print(text if kind != 'ok' else 'every open PR is known to this state folder')
        return 0 if kind == 'ok' else 1
    if a.cmd == 'record-pr':
        add_prs(a.n, round=a.round, by='coordinator')
        print(f'recorded {len(a.n)} PR(s) for {a.round}')
        return 0
    if a.cmd == 'adopt':
        owners = [o.strip().lower() for o in env('OWNERS', 'austin').split(',') if o.strip()]
        if a.by.lower() not in owners:
            sys.exit(f'loop.py: {a.by!r} is not an owner; only an owner adopts PRs')
        add_prs(a.n, round='adopted', label=a.label, by=a.by.lower())
        print(f'adopted {len(a.n)} PR(s): they now count for follow-up and the start gate')
        return 0
    if a.cmd == 'run-role':
        return run_role(a)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
