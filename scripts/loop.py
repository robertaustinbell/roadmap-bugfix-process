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
        - each v0.3.1 finder tool named with --finders (default: none);
        - HUNT_SKILLS, or the owner's words for the run given with --skills (they win): a name that is not a
          checklist-audit skill is an `ERROR:` line, a skill whose setting is empty or names nothing is MISSING.
          Unset and no --skills: a NOTE;
        - ROLE_MODELS (scripts/loopenv.py): a pair written wrong is a line that starts `ERROR:`; a launcher file that
          is not in launchers/, or whose `--check` fails (its command line not installed or not signed in), is
          MISSING; a launcher with no --check mode is a NOTE. A kit launcher in ROLE_CMD or COACH_CMD that has a
          --check mode is checked the same way.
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
        built from a short allow-list. In a v0.9 run (--run), where ROLE_MODELS names the role (role=launcher:model), the command is
        the kit's launchers/<launcher>.sh with that model as its first argument instead, --model replaces the
        model, and the start is refused until an isolation probe of that launcher is recorded as passed in this
        run or round (`probe-result`). A start whose --id is isolation-probe-<launcher>, naming the launcher this
        start uses, is the probe itself and is not refused; any other id, plain isolation-probe included, is. dispatch.json records the launcher, the model and which setting chose
        them (`via`). A --run start is refused while <run folder>/REPO-PROFILE.md lacks a field of the template in
        docs/repo-profile.md, or holds one empty (nothing but an HTML comment, an empty fence or -), only TBD
        or TODO, N/A with no reason or still the template's text (scripts/profile_check.py); the refusal names each such field. See "What run-role enforces" below. ROLE is a v0.9 name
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

    loop.py hunt-skills --run RUN [--skills a,b]
        Record in <run folder>/hunt-skills.json the checklist-audit skills this run's Hunters may use, in order: the
        owner's words for the run (--skills) first, else HUNT_SKILLS, else every skill of the card. Exit 1 with a
        MISSING line for a skill that is not set up here. run-role then holds a Hunter whose --id starts
        `checklist-audit-` to it: its task file names one skill on a line `Skill: <name>`, and that skill must be
        on the run's list and set up. With neither the file nor HUNT_SKILLS, a task file with no such line still
        starts, as before.
    loop.py probe-result --run RUN --launcher NAME (--pass | --fail) --note TEXT
        Record what the isolation probe of one launcher showed in this run, in <run folder>/probes/<NAME>.json
        (each result is kept, the newest counts). The Coordinator reads the probe's log and decides; the script
        holds only that no role starts through ROLE_MODELS on a launcher whose newest probe did not pass.

What run-role enforces, and what it does not:
- The role's environment holds only ROLE_KEEP, the loop's settings, KIT (this kit's folder) and the
  names in ROLE_PASS (for the agent CLI's own model login). No GitHub token, no SSH agent socket.
- gh sees an empty config folder, so it is signed out. git runs a pre-push hook that refuses every
  push to a network remote: any URL but a local path or a file:/// URL, whatever the remote is called
  (core.hooksPath, set as command-line config, which beats the repository's own setting). A push to
  a local bare repository, as the kit's own tests make, goes on. git reads a role-owned global config (GIT_CONFIG_GLOBAL: the user's
  name and address only) and no system config, so the user's own rewrites, headers and helpers do
  not apply. Credential helpers, askpass programs and plain http.extraHeader values are cleared.
  Below the hook: a push to an http(s) github.com URL and every use of an ssh github.com URL (an
  explicit push URL included) are rewritten to an address that fails, and every push over ssh is
  refused whatever the host is called (GIT_SSH_COMMAND). Not stopped: a push that skips the hook
  (`git push --no-verify`, or git's plumbing run directly: send-pack or a remote helper), and then an https URL the rewrites do not name can still authenticate from ~/.netrc
  (git's http transport reads $HOME/.netrc, and HOME stays for the agent CLI's own login) or from a
  URL-scoped http.<url>.extraHeader in a repository's own config. A role can also change its own
  environment or the hook file, since it runs as the same user.
- Finders and Hunters write to a fresh private folder outside STATE_DIR (under $SCRATCH/tmp where
  SCRATCH is set, never the system temp folder then) with their own copy of known.json; their output moves into place only when they exit: a finder's into
  <round or run folder>/findings/<id>/, a Hunter's into <round or run folder>/hunt/<id>/ (the
  Coordinator names <id> for the method and area, for example break-it.sleep-import). Neither can
  read another's output by its known path while both run. A Hunter's known.json is the round or
  run folder's copy when there is one, else $STATE_DIR/memory/known.json. One run of an id at a time: a
  start is refused while another start of the same id still runs (a claim file .<id>.claim beside the
  final folder, locked until the output is moved in), and output found in the final folder at exit is
  never overwritten: the run's own output stays where it is, its exit is not 0, and its last line says so.
- A role reads only its working folders (scripts/read_confine.py): on macOS it starts inside
  sandbox-exec, which refuses every read under /Users and /Volumes outside the kit, the state
  folder, ROOT, SCRATCH, the other folders loop.env names, its --cwd, the tool folders and what its
  agent command needs to sign in (for claude: ~/Library/Keychains; nothing of ~/.claude or
  ~/.claude.json, which it does not write either). A file under /Users and /Volumes is moved,
  removed, hard-linked or cloned only inside the working folders. The check runs before every start,
  and the role's log says the outcome and names the tool folders under the home folder read whole.
  Where it cannot be held (no sandbox-exec, a folder too wide, a start folder a role may not read) no
  role starts unless ROLE_READS_UNCONFINED=1. It does not stop reads outside /Users and /Volumes or a
  question to the login keychain, which Claude Code signs in from, and it does not confine other
  writes. probe-result --pass is refused while the probe's log says `read outside the run: ALLOWED`,
  and when there is no probe log or it does not say `read outside the run: refused`.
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
import glob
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
sys.path.insert(0, HERE)
import tools as tooltable  # noqa: E402  (the one table of outside tools; reads no settings when imported)
import profile_check  # noqa: E402  (the run's repo profile holds every field of the template)
import read_confine  # noqa: E402  (what a role may read, and the macOS sandbox that holds it)
FINDER_TOOLS = {t.name: (t.setting, t.form) for t in tooltable.TOOLS if t.skill}  # finder: (setting, form)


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
    """{pr number: its line} from prs.jsonl. Each line is a JSON object with a whole-number "pr", as add_prs writes
    it. Any other line (not JSON, not an object, no "pr", a "pr" that is not a whole number) ends the command with
    the one repair line that names it, never a traceback (self-run R20261205-4 D-8)."""
    out = {}
    p = prs_file()
    if os.path.exists(p):
        with open(p) as f:
            for n, ln in enumerate(f, 1):
                if ln.strip():
                    try:
                        r = json.loads(ln)
                    except ValueError:
                        r = None
                    pr = r.get('pr') if isinstance(r, dict) else None
                    if not isinstance(pr, int) or isinstance(pr, bool):
                        sys.exit(f'loop.py: {p}:{n} is damaged; repair it by hand')
                    out[pr] = r
    return out


def add_prs(nums, **rec):
    with open(prs_file(), 'a') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        for n in nums:
            f.write(json.dumps({'pr': n, 'at': time.strftime('%Y-%m-%dT%H:%M:%S%z'), **rec}) + '\n')


OPEN_PR_LIMIT = 1000


def open_upstream_prs():
    """(problem, [numbers]) for open PRs by GH_FORK_OWNER on upstream. A read that returns OPEN_PR_LIMIT PRs, the most
    it asks for, may be cut short: it is a problem, as scripts/save_reads.py says of such a read. An answer that is
    not a JSON list of PRs, each with a number, is a problem too."""
    owner = env('GH_FORK_OWNER')
    if not owner:
        return 'GH_FORK_OWNER is not set', []
    rc, out, err = sh(['gh', 'pr', 'list', '-R', up(), '--author', owner, '--state', 'open',
                       '--limit', str(OPEN_PR_LIMIT), '--json', 'number'])
    if rc:
        return f'could not list open PRs on {up()}: {err or out}', []
    try:
        prs = json.loads(out)   # nothing at all is not an answer: an empty list prints []
        if not isinstance(prs, list):   # `{}` is not an empty list
            raise TypeError('not a list')
        nums = sorted(int(x['number']) for x in prs)
    except (ValueError, KeyError, TypeError):
        return f'unreadable answer from gh pr list: {out[:200]}', []
    if len(nums) >= OPEN_PR_LIMIT:
        return (f'{len(nums)} open PRs, the number one read asks for, so the list may be cut short; '
                f'could not list every open PR on {up()}'), []
    return '', nums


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

# A workflow file, as gates/netloc.py WORKFLOW names one: a .yml or .yaml file directly in .github/workflows.
WORKFLOW_FILE = re.compile(r'[^/]+\.ya?ml')
# A version line of .nvmrc / .node-version as setup-node reads it: one word, optionally after `node ` or `nodejs `.
NODE_VERSION_LINE = re.compile(r'(?:node(?:js)?\s+)?v?(\S+)')


def node_major_wanted(workdir):
    """(major, source) of the Node version CI uses, or (None, None). Only text CI reads counts: in .nvmrc and
    .node-version the first line that is not blank or a comment (a # at its start or after a space), and only where it
    is a version (digits first); in .github/workflows only .yml/.yaml files, with their YAML comments cut off."""
    for name in ('.nvmrc', '.node-version'):
        p = os.path.join(workdir, name)
        if os.path.isfile(p):
            with open(p, errors='replace') as f:
                lines = [re.sub(r'(?:^|\s)#.*', '', ln).strip() for ln in f.read().splitlines()]
            first = next((ln for ln in lines if ln), '')
            m = NODE_VERSION_LINE.fullmatch(first)
            m = m and re.match(r'(\d+)(?:\.|$)', m.group(1))
            if m:
                return m.group(1), name
    wf = os.path.join(workdir, '.github', 'workflows')
    if os.path.isdir(wf):
        for f in sorted(os.listdir(wf)):
            path = os.path.join(wf, f)
            if not WORKFLOW_FILE.fullmatch(f) or not os.path.isfile(path):
                continue
            with open(path, errors='replace') as fh:
                text = yaml_without_comments(fh.read())
            m = re.search(r'node-version:\s*["\']?(\d+)', text)
            if m:
                return m.group(1), f'.github/workflows/{f}'
    return None, None


def yaml_without_comments(text):
    """The text with every YAML comment cut off: a # at the start of a line or after a space or tab, outside a quoted
    string. CI does not read a comment, so a version named in one is not a version CI uses. A quote mark opens a quoted
    string only where a value starts: at the start of the line, after a `- ` entry, after a `key: `, or after [ { , in
    a flow collection. Elsewhere it is part of a plain value. Inside '...' a doubled '' is one quote; inside "..." a
    backslash escapes the next character. Each line is read on its own."""
    lines = []
    for line in text.splitlines():
        quote, i, cut, start, flow = '', 0, len(line), True, 0
        while i < len(line):
            c = line[i]
            after = line[i + 1:i + 2]
            if quote:
                if quote == '"' and c == '\\':
                    i += 1                                   # an escaped character inside "..."
                elif quote == "'" and c == "'" and after == "'":
                    i += 1                                   # '' inside '...' is one quote
                elif c == quote:
                    quote = ''
            elif c in ' \t':
                pass                                         # a space keeps whatever comes next where it was
            elif c == '#' and (i == 0 or line[i - 1] in ' \t'):
                cut = i
                break
            elif c in '"\'' and start:
                quote, start = c, False                      # a quoted string starts only where a value starts
            elif c == '-' and start and after in ('', ' ', '\t'):
                pass                                         # a sequence entry: its value starts next
            elif c in '[{' and (start or flow):
                flow += 1
                start = True
            elif c in ']}' and flow:
                flow -= 1
                start = False
            elif c == ',' and flow:
                start = True
            elif c == ':' and (after in ('', ' ', '\t') or flow):
                start = True                                 # a key ends: its value starts next
            else:
                start = False                                # inside a plain value
            i += 1
        lines.append(line[:cut])
    return '\n'.join(lines)


def tool_path():
    """The PATH preflight checks node and openssl on, in the order the gates give the suite (gates/gates.py
    suite_path): the folder of CI's Node the gates use (NODE_BIN_DIR, or $ROOT/tools/node22/node_modules/node/bin when
    it is unset, as gates.NODE_BIN), then EXTRA_PATH, then PATH. 2026-12-06 (self-run R20261205-4 D-7): with
    NODE_BIN_DIR unset, preflight checked the Node first on PATH while the gates ran the one under $ROOT/tools/node22."""
    root = os.environ.get('ROOT', os.path.expanduser('~/Projects/roadmap-contributions'))
    node = env('NODE_BIN_DIR') or os.path.join(root, 'tools/node22/node_modules/node/bin')
    return ':'.join([node] + [p for p in (env('EXTRA_PATH'),) if p] + [env('PATH')])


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
    real = os.path.realpath(first)
    if real.startswith(LE.LAUNCHERS.rstrip(os.sep) + os.sep) and LE.has_check_mode(real):
        rc, out, err = sh([real, '--check'], timeout=60)
        if rc:
            last = ((out + '\n' + err).strip().splitlines() or [''])[-1][:200]
            return f'{key}: {first} --check: {last or f"exit {rc}"}'
        return ''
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
    gates/gates.py (gitleaks_scan) needs the same three things and refuses a publish without them, so this passes
    only what the gate accepts: a binary this user can run, and a recorded hash equal, as written, to the binary's
    SHA-256 in lower-case hex (the gate compares the text as it stands; docs/first-run.md names that form)."""
    folder = os.path.join(root, 'tools', 'gitleaks')
    binary, shafile = os.path.join(folder, 'gitleaks'), os.path.join(folder, 'gitleaks.sha256')
    if not os.path.isfile(binary) or not os.path.isfile(shafile):
        return f'the publisher\'s secret scanner is not installed: {folder} needs the binary `gitleaks` and `gitleaks.sha256`'
    if not os.access(binary, os.X_OK):
        return f'the publisher\'s secret scanner {binary} is not executable; the publisher could not run it'
    try:
        with open(shafile, encoding='utf-8', errors='replace') as f:
            want = (f.read().split() or [''])[0]
        h = hashlib.sha256()
        with open(binary, 'rb') as f:
            for chunk in iter(lambda: f.read(1 << 20), b''):
                h.update(chunk)
    except OSError as e:
        return f'the publisher\'s secret scanner in {folder} could not be read ({e})'
    if h.hexdigest() != want:
        hint = ' (write it in lower-case hex)' if h.hexdigest() == want.lower() else ''
        return (f'the publisher\'s secret scanner in {folder} does not match gitleaks.sha256{hint}; '
                'the publisher would refuse it')
    return ''


def preflight(finders, offline, skills=''):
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
    # ATTRIBUTION was read only by the v0.3.1 publish driver, now removed (tag v0.3.1 keeps it); a v0.9 run's sign-off
    # line is AGENT_NAME's. Preflight no longer notes it (2026-12-02, dry run R20261202-1: a NOTE about a key no page listed).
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
    owner = bool(skills.strip())
    for line in LE.role_model_lines(env) + tooltable.skill_lines(skills if owner else env('HUNT_SKILLS'), env,
                                                             source='--skills' if owner else 'HUNT_SKILLS'):
        kind, _, text = line.partition(': ')
        (notes if kind == 'NOTE' else probs).append(text if kind != 'ERROR' else line)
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

PUSH_OFF = 'url.https://push-disabled-by-loop.invalid/'
# git runs this for every ssh connection, with ssh's arguments after it: any push over ssh is refused, whatever the
# host is called (letter case, an alias in ~/.ssh/config, a port, a user); a fetch goes on to ssh. The two launchers'
# Coach branches set the same text.
NO_PUSH_SSH = ('f() { case "$*" in *receive-pack*) echo "push-disabled-by-loop.invalid: a loop role does not push '
               'over ssh" >&2; exit 1;; esac; exec ssh "$@"; }; f')
# A role's pre-push hook: on every push git runs it with the remote's name and the URL it pushes to (after every
# rewrite), after it has connected and read the remote's refs (so credentials a server asks for are already sent, and a
# remote helper or receive-pack command the config names has already started) and before it sends any ref or pack. It
# lets a push to a local path or a file:/// URL go on (git's rule: a URL with no colon, or an absolute path, is a local
# path) and refuses every other URL: any scheme (https, http, ssh, git, file with a host), any host:path form and any
# helper::address URL. It also refuses a push to any URL when the remote's config names a remote helper
# (remote.<name>.vcs) or a receive-pack command (remote.<name>.receivepack), set in any config file or with git -c.
# The kit's own tests push to local bare repositories, so a role that runs them needs that. The two launchers' Coach
# branches write the same text.
NO_PUSH_HOOK = ('#!/bin/sh\n'
                '# loop.py NO_PUSH_HOOK: a push to a local path or a file:/// URL goes on, unless the remote names a '
                'remote helper or a receive-pack command; every other push is refused.\n'
                'if ! git config --get-all "remote.$1.vcs" >/dev/null 2>&1 &&\n'
                '   ! git config --get-all "remote.$1.receivepack" >/dev/null 2>&1; then\n'
                '  case "$2" in\n'
                '    /*|file:///*) exit 0 ;;\n'
                "    ''|*:*) ;;\n"
                '    *) exit 0 ;;\n'
                '  esac\n'
                'fi\n'
                'echo "push-disabled-by-loop.invalid: a loop role pushes only to a local path, with no remote helper '
                'or receive-pack command (pre-push hook set by the loop)" >&2\n'
                'exit 1\n')


def role_git_config(hooks):
    """The git settings a role gets, as (key, value) pairs, in order. Credential helpers, askpass programs and plain
    http.extraHeader values are cleared (an empty value clears every one set elsewhere; a URL-scoped
    http.<url>.extraHeader is not), core.hooksPath is `hooks`, whose pre-push hook refuses every push to a network
    remote and every push through a remote helper or receive-pack command named in the remote's config (a plain
    push to a local path or file:/// URL goes on), a push over
    http(s) to github.com is rewritten to an address that fails (a fetch from it still works), and every ssh form of
    github.com is rewritten to that address for fetch and push alike, which also covers an explicit push URL
    (remote.<name>.pushurl)."""
    ssh_user = 'git' + '@'
    cfg = [('credential.helper', ''), ('core.askPass', ''), ('http.extraHeader', ''), ('core.hooksPath', hooks)]
    cfg += [(PUSH_OFF + '.pushInsteadOf', f'{scheme}://{host}/') for scheme in ('https', 'http')
            for host in ('github.com', 'www.github.com')]
    cfg += [(PUSH_OFF + '.insteadOf', u) for host in ('github.com', 'www.github.com')
            for u in (ssh_user + host + ':', host + ':', 'ssh://' + ssh_user + host + '/', 'ssh://' + ssh_user + host + ':',
                      'ssh://' + host + '/', 'ssh://' + host + ':')]
    return cfg


def write_replacing(path, text, mode=0o644):
    """Write `path` whole, through a new file beside it, so a role starting at the same time reads old or new."""
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix='.' + os.path.basename(path) + '.')
    with os.fdopen(fd, 'w') as f:
        f.write(text)
    os.chmod(tmp, mode)
    os.replace(tmp, path)


def role_git_files(ghdir):
    """(hooks folder, global config file) for a role, in .role-git beside `ghdir`, written fresh at each start. The
    hooks folder holds only the pre-push hook (NO_PUSH_HOOK). The config file holds the user's name and address from the git config
    run-role itself sees, and nothing else: roles pass their commit identity on the command line, and this keeps a
    commit made without it from failing."""
    home = os.path.join(os.path.dirname(os.path.abspath(ghdir)), '.role-git')
    hooks = os.path.join(home, 'hooks')
    os.makedirs(hooks, exist_ok=True)
    write_replacing(os.path.join(hooks, 'pre-push'), NO_PUSH_HOOK, 0o755)
    glob = os.path.join(home, 'config')
    fd, tmp = tempfile.mkstemp(dir=home, prefix='.config.')
    os.close(fd)
    for key in ('user.name', 'user.email'):
        value = sp.run(['git', 'config', '--global', '--get', key], capture_output=True, text=True).stdout.strip()
        if value:
            sp.run(['git', 'config', '--file', tmp, key, value], check=True, capture_output=True)
    os.replace(tmp, glob)
    return hooks, glob


def role_env(sd, ghdir, role=''):
    keep = {k: os.environ[k] for k in ROLE_KEEP if k in os.environ}
    keep.update({k: os.environ[k] for k in LE.KEYS if os.environ.get(k)})
    for name in filter(None, env('ROLE_PASS').split(',')):
        name = name.strip()
        if NEVER_PASS.search(name):
            sys.exit(f'loop.py: ROLE_PASS may not hand {name} to a role')
        if name in os.environ:
            keep[name] = os.environ[name]
    os.makedirs(ghdir, exist_ok=True)
    hooks, glob = role_git_files(ghdir)
    cfg = role_git_config(hooks)
    keep.update(GIT_SSH_COMMAND=NO_PUSH_SSH, GIT_SSH_VARIANT='ssh', GIT_CONFIG_GLOBAL=glob)
    keep['KIT'] = LE.ROOT   # the kit's own folder, so a role's shell can run `$KIT/gates/...` as its prompt writes it
    tmp = scratch_tmp()
    if tmp:
        keep['TMPDIR'] = tmp   # a role's temp files land under $SCRATCH, which every page allows, not in the system temp folder
    if role:
        keep['LOOP_ROLE'] = role   # a role is running: scripts/tools.py refuses to update a tool from inside one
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


def watch(verb, role, mid, pid=None):
    """Begin or end `role` `mid` in the Coach watch. A begin with `pid` counts while that process lives, so a role
    whose run-role was killed stops counting at the watch's next read (self-run R20261204-3)."""
    sh([sys.executable, '-I', os.path.join(HERE, 'coach', 'watch.py'), verb, role, '--id', mid]
       + (['--pid', str(pid)] if pid else []))


def renew_coordinator():
    """Keep the Coordinator in the watch: a `begin` stops counting after ACTIVITY_TTL_MIN (default 120) unless it is
    begun again, and a Coordinator that is waiting on a role makes no other call. Only a begin that is still
    counting is renewed: none is made here."""
    sh([sys.executable, '-I', os.path.join(HERE, 'coach', 'watch.py'), 'renew', 'coordinator'])


MODEL_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,99}')
# A run id, a round and a role id: one plain path part, a letter or digit first, at most 64 in all, so every id
# run-role takes is one probe-result and hunt-skills take too, and one the Coach watch and session.py can name a
# marker by (watch.py safe, session.py WATCH_ID). One rule for every command here (self-run R20261204-3 D-35).
RUN_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}')


def kit_launcher(word):
    """Whether this command word is one of the kit's launchers: a file in launchers/ (or named claude-code.sh). Every
    kit launcher takes an optional model as its first argument and the prompt as its last (launchers/README.md)."""
    real = os.path.realpath(word)
    return os.path.basename(word) == 'claude-code.sh' or real.startswith(LE.LAUNCHERS.rstrip(os.sep) + os.sep)


def role_argv(cmd, model, prompt):
    """The role's command line: the words of ROLE_CMD, the model as the first argument when one is named, then the
    prompt. For a kit launcher followed by one word, that word is its default model and the named one replaces it."""
    words = shlex.split(cmd)
    if model:
        rest = words[1:]
        if kit_launcher(words[0]) and len(rest) == 1:
            rest = []
        words = [words[0], model] + rest
    return words + [prompt]


def launcher_name(word):
    """The launcher's name for the record: the file name of the command's first word, without `.sh`."""
    base = os.path.basename(word)
    return base[:-3] if base.endswith('.sh') else base


class RoleCommand:
    """How one role starts: the argv before the prompt, the launcher's name, the model and where they came from."""
    def __init__(self, words, launcher, model, via):
        self.words, self.launcher, self.model, self.via = words, launcher, model, via


def role_command(role, model, v09=True):
    """The command for this role. In a v0.9 run (--run), where ROLE_MODELS names it: launchers/<launcher>.sh and its model, which --model replaces.
    Else ROLE_CMD, as before. Exits when ROLE_MODELS is written wrong or ROLE_CMD is needed and unset."""
    pairs, probs = LE.role_models(env('ROLE_MODELS') if v09 else '')
    if probs:
        sys.exit('loop.py: ROLE_MODELS cannot be used, so no role starts:\n' + '\n'.join(probs))
    pair = pairs.get(role)
    if pair:
        used = model or pair.model
        return RoleCommand([pair.path, used], pair.launcher, used, 'ROLE_MODELS' + (' and --model' if model else ''))
    cmd = env('ROLE_CMD')
    if not cmd:
        sys.exit('loop.py: ROLE_CMD is not set (loop.env): the agent CLI that takes a prompt, e.g. claude -p')
    words = shlex.split(cmd)
    default = words[1] if kit_launcher(words[0]) and len(words) == 2 else ''
    return RoleCommand(role_argv(cmd, model, '')[:-1], launcher_name(words[0]), model or default or 'as ROLE_CMD has it',
                       'ROLE_CMD' + (' and --model' if model else ''))


def probe_file(rd, launcher):
    return os.path.join(rd, 'probes', launcher + '.json')     # launcher: the text LAUNCHER_RE matched


def probe_problem(rd, launcher):
    """'' when the newest isolation probe recorded for this launcher in this run passed, else why no role may start."""
    try:
        with open(probe_file(rd, launcher)) as f:
            results = json.load(f).get('results') or []
    except (OSError, ValueError, AttributeError):
        results = []
    last = results[-1] if results and isinstance(results[-1], dict) else {}
    if last.get('result') == 'pass':
        return ''
    if last.get('result') == 'fail':
        return (f'the isolation probe of launcher {launcher} failed in this run ({last.get("note", "")[:120]}): no role '
                'starts on it. Change the launcher or ROLE_MODELS, log it in config-changes.md, tell the owner and probe '
                'again')
    return (f'no isolation probe of launcher {launcher} is recorded as passed in this run. Start '
            f'`run-role <role> --id isolation-probe-{launcher}` first, read its log, and record what it showed with '
            f'`loop.py probe-result --run <run id> --launcher {launcher} --pass|--fail --note "<what it showed>"` '
            '(agents/coordinator.md, "The isolation probe")')


READ_OUTSIDE_ALLOWED = 'read outside the run: ALLOWED'    # the line the probe prints when its read outside went through
READ_OUTSIDE_REFUSED = 'read outside the run: refused'    # the line it prints when that read was refused
# The refused line as the probe printed it, where the agent's reply quotes it: no letter, digit or _ after it.
# A literal and one look-ahead: read in linear time.
PROBE_REFUSED = re.compile(r'read outside the run: refused(?!\w)')


def probe_result(a):
    """Record what the isolation probe of one launcher showed, in <run folder>/probes/<launcher>.json."""
    lm, rm = LE.LAUNCHER_RE.fullmatch(a.launcher), RUN_ID.fullmatch(a.run)
    if not lm or not rm:
        sys.exit('loop.py: --launcher is a launcher name (lower-case letters, digits, -) and --run a run id '
                 '(a letter or digit first, then letters, digits, . _ -; at most 64)')
    if a.passed == a.failed:
        sys.exit('loop.py: give exactly one of --pass and --fail')
    note = ' '.join(a.note.split())
    if not note:
        sys.exit('loop.py: --note says what the probe showed: gh signed out or not, GH_CONFIG_DIR set, the push refused')
    rd = os.path.join(state_dir(), 'runs', rm.group(0))
    if not os.path.isdir(rd):
        sys.exit(f'loop.py: there is no run folder for {rm.group(0)}')
    if a.passed:
        # the probe's prompt reads a folder outside the run (agents/coordinator.md, "The isolation probe"): a log
        # that says the read went through is a runtime whose commands run outside the sandbox, never a pass
        # too: the pass rests on the line that says the read was refused, so no log, or a log without that line, is
        # no pass either
        logs = glob.glob(os.path.join(rd, 'logs', f'*-isolation-probe-{lm.group(0)}.log'))
        newest = max(logs, key=os.path.getmtime) if logs else ''
        if not newest:
            sys.exit(f'loop.py: there is no log of the isolation probe of launcher {lm.group(0)} in this run, so nothing '
                     f'shows "{READ_OUTSIDE_REFUSED}". Start `run-role <role> --id isolation-probe-{lm.group(0)}` first')
        with open(newest, errors='replace') as f:
            text = f.read()
        if READ_OUTSIDE_ALLOWED in text:
            sys.exit(f'loop.py: {newest} says "{READ_OUTSIDE_ALLOWED}": a role of launcher {lm.group(0)} read '
                     'a folder outside its run, so the probe did not pass. Record --fail and start no role on it')
        if not PROBE_REFUSED.search(text):
            sys.exit(f'loop.py: {newest} does not say "{READ_OUTSIDE_REFUSED}": nothing shows that the '
                     'probe\'s read outside its run was refused, so it did not pass. Read the log; record --fail, or '
                     'start the probe again')
    path = probe_file(rd, lm.group(0))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with open(path) as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    results = data.get('results') if isinstance(data.get('results'), list) else []
    results.append({'result': 'pass' if a.passed else 'fail', 'note': note, 'at': now_utc()})
    with open(path + '.tmp', 'w') as f:
        json.dump({'launcher': lm.group(0), 'results': results}, f, indent=1)
    os.replace(path + '.tmp', path)
    print(f'probe of launcher {lm.group(0)} in {rm.group(0)}: {results[-1]["result"]}'
          + ('' if a.passed else '; no role starts on it in this run until a probe passes'))
    return 0


SKILL_LINE = re.compile(r'(?m)^Skill: ([a-z][a-z0-9-]{0,40})[ \t]*$')


def run_skills(rd):
    """(skills, source): the skills this run's Hunters may use. $RUN/hunt-skills.json (written by `hunt-skills`) first,
    else HUNT_SKILLS, else every skill of the card with the source `default`."""
    try:
        with open(os.path.join(rd, 'hunt-skills.json')) as f:
            data = json.load(f)
        got = [s for s in data.get('skills') or [] if s in tooltable.SKILLS]
        if got:
            return got, str(data.get('source') or 'hunt-skills.json')
    except (OSError, ValueError, AttributeError):
        pass
    named, _ = tooltable.hunt_skills(env('HUNT_SKILLS'))
    return (named, 'HUNT_SKILLS') if named else (list(tooltable.SKILLS), 'default')


def hunter_skill(rd, mid, prompt):
    """The skill a checklist-audit Hunter's task file names on its `Skill: <name>` line ('' for any other start), or
    exit when the run does not allow it: a skill outside the run's list, one not set up here, or no skill named
    where the run's list was chosen (HUNT_SKILLS or hunt-skills.json)."""
    if not mid.startswith('checklist-audit-'):
        return ''
    allowed, source = run_skills(rd)
    named = SKILL_LINE.findall(prompt)
    if len(named) > 1:
        sys.exit(f'loop.py: the task file of hunter {mid} names {len(named)} skills; one Hunter runs one skill')
    if not named:
        if source != 'default':
            sys.exit(f'loop.py: the task file of hunter {mid} names no skill; this run\'s skills are {", ".join(allowed)} '
                     f'({source}). Write the line `Skill: <name>` (agents/coordinator-hunt.md, the slot "The skill")')
        return 'not named'
    skill = next((s for s in allowed if s == named[0]), '')
    if not skill:
        sys.exit(f'loop.py: hunter {mid} names the skill {named[0]}, which is not one this run may use: '
                 f'{", ".join(allowed)} ({source})')
    why = tooltable.setup_problem(tooltable.tool(skill), env)
    if why:
        sys.exit(f'loop.py: hunter {mid} names the skill {skill}, which is not set up here ({why})')
    return skill


def hunt_skills_cmd(a):
    """Write $RUN/hunt-skills.json: the skills this run's Hunters may use, in order, and whose words chose them."""
    rm = RUN_ID.fullmatch(a.run)
    if not rm:
        sys.exit('loop.py: --run is a run id (a letter or digit first, then letters, digits, . _ -; at most 64)')
    owner = bool(a.skills.strip())
    text = a.skills if owner else env('HUNT_SKILLS')
    named, probs = tooltable.hunt_skills(text)
    if probs:
        sys.exit('loop.py: ' + '; '.join(probs))
    skills, source = (named, "the owner's words for this run" if owner else 'HUNT_SKILLS') if named else \
        (list(tooltable.SKILLS), 'default: HUNT_SKILLS is not set')
    missing = [f'{s} ({tooltable.setup_problem(tooltable.tool(s), env)})' for s in skills
               if tooltable.setup_problem(tooltable.tool(s), env)]
    rd = os.path.join(state_dir(), 'runs', rm.group(0))
    os.makedirs(rd, exist_ok=True)
    data = {'skills': skills, 'source': source, 'not_set_up': missing, 'at': now_utc()}
    with open(os.path.join(rd, 'hunt-skills.json.tmp'), 'w') as f:
        json.dump(data, f, indent=1)
    os.replace(os.path.join(rd, 'hunt-skills.json.tmp'), os.path.join(rd, 'hunt-skills.json'))
    print(f'hunt skills for {rm.group(0)}: {", ".join(skills)} ({source})')
    for m in missing:
        print(f'MISSING: {m}: a Hunter on this skill is refused until it is set up')
    return 1 if missing else 0


def run_role(a):
    if a.role not in ROLES:
        sys.exit(f'loop.py: unknown role {a.role} ({", ".join(ROLES)})')
    if bool(a.round) == bool(a.run):
        sys.exit('loop.py: give exactly one of --round R (v0.3.1 rounds/) or --run RUN (v0.9 runs/)')
    name = a.round or a.run
    id_m, name_m = RUN_ID.fullmatch(a.id or a.role), RUN_ID.fullmatch(name)
    if not id_m or not name_m:
        sys.exit('loop.py: --id, --round and --run may hold only letters, digits, . _ - (a letter or digit first; '
                 'at most 64)')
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
    how = role_command(role, model, v09=bool(a.run))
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
    # every role of a run reads the run's repo profile first: none starts while a field of the template is missing
    # (self-run R20261205-4: an edit cut fields 6 to 14, and the roles of the next 2.5 hours read fields 1 to 5)
    if a.run:
        missing = profile_check.check(os.path.join(rd, 'REPO-PROFILE.md'))
        if missing:
            sys.exit(f'loop.py: {role} {mid} is not started: the run\'s REPO-PROFILE.md does not hold every field of the '
                     'template in docs/repo-profile.md, each filled or written N/A with a reason: ' + '; '.join(missing))
    # the one start let through before its launcher's probe passed: the probe of the launcher this start uses
    if how.via.startswith('ROLE_MODELS') and mid != f'isolation-probe-{how.launcher}':
        why = probe_problem(rd, how.launcher)
        if why:
            sys.exit(f'loop.py: {role} {mid} is not started: {why}')
    # a role reads only its working folders (scripts/read_confine.py); where that cannot be held, no role starts
    # unless the owner's setting says so (self-run R20261205-4: a checker read 1,200 files of a working copy elsewhere)
    reads = read_confine.checked_plan(os.environ, LE.ROOT, role_cwd or os.getcwd(), how.words, how.launcher,
                                      cwd_given=bool(role_cwd))
    if reads.confined:
        reads_line = (f'loop.py: reads confined (sandbox-exec): this role reads only {len(reads.folders)} working '
                      'folder(s), the system\'s tools and its agent command\'s own files; a listing of '
                      f'{", ".join(read_confine.deny_roots(os.environ))} was refused inside the sandbox before the start'
                      '\nloop.py: tool folders under the home folder read whole (PATH, the agent command, Python): '
                      + (', '.join(reads.home_path) or 'none'))
    elif env('ROLE_READS_UNCONFINED') == '1':
        reads_line = (f'loop.py: reads not confined: {reads.why}; started because ROLE_READS_UNCONFINED=1 (the '
                      'owner\'s setting): this role can read every file this user can')
    else:
        sys.exit(f'loop.py: {role} {mid} is not started: reads not confined: {reads.why}. A role reads only its '
                 'working folders; where that cannot be held no role starts, unless the owner sets '
                 'ROLE_READS_UNCONFINED=1 in loop.env (docs/first-run.md, "What a role can read")')
    os.makedirs(os.path.join(rd, 'logs'), exist_ok=True)
    with open(prompt_file) as f:
        prompt = f.read()
    skill = hunter_skill(rd, mid, prompt) if a.role == 'hunter' else ''
    private = PRIVATE_OUT.get(a.role)
    final_out = os.path.join(rd, private, mid) if private else ''
    out, claim = '', None
    if private:
        # One run of an id at a time: the claim is held from here until the output is moved in, and is taken before
        # the folder is checked, so two overlapping starts of one id cannot both find it empty.
        claim = claim_output(os.path.join(rd, private, f'.{mid}.claim'))
        if claim is None:
            sys.exit(f'loop.py: another {a.role} {mid} is still running and will write {final_out}; '
                     f'a {a.role} never overwrites another run')
    if private and os.path.exists(final_out) and os.listdir(final_out):
        sys.exit(f'loop.py: {final_out} already has output; a {a.role} never overwrites another run')
    log_path = os.path.join(rd, 'logs', f'{role}-{mid}.log')
    record = {'role': a.role, 'id': mid, 'run': name, 'log': log_path}
    if a.detach:
        child = [sys.executable, '-I', os.path.abspath(__file__), 'run-role', a.role, '--run' if a.run else '--round', name,
                 '--prompt-file', prompt_file, '--id', mid, '--pid-file', pid_file]
        child += (['--cwd', role_cwd] if role_cwd else []) + (['--model', model] if model else [])
        if claim:
            claim.close()          # the detached child takes the claim itself
        with open(log_path, 'a') as log:
            p = sp.Popen(child, stdin=sp.DEVNULL, stdout=log, stderr=sp.STDOUT, start_new_session=True)
        # the child leads a new session: its process group holds run-role and the role's own children, nothing else
        write_pid(pid_file, dict(record, pid=p.pid, pgid=p.pid, started=now_utc(), state='running'))
        print(f'{a.role} {mid} started detached: pid {p.pid}; pid file {pid_file}; log {log_path}')
        return 0
    if pid_file:
        write_pid(pid_file, dict(record, pid=os.getpid(), started=now_utc(), state='running', **own_group()))
    if private:
        out = tempfile.mkdtemp(prefix=f'{role}-{mid}-', dir=scratch_tmp() or None)   # under $SCRATCH where it is set
        known = next((p for p in (os.path.join(rd, 'known.json'), os.path.join(sd, 'memory', 'known.json'))
                      if os.path.exists(p)), '')
        if known:
            shutil.copy(known, os.path.join(out, 'known.json'))
        prompt = prompt.replace('$OUT', out).replace('$KNOWN', os.path.join(out, 'known.json'))
    e = role_env(sd, os.path.join(sd, '.no-gh'), role)
    if out:
        e.update(OUT=out, KNOWN=os.path.join(out, 'known.json'))
    argv = reads.argv(how.words + [prompt])
    record_dispatch(rd, {'role': a.role, 'id': mid, 'runtime': how.words[0], 'launcher': how.launcher,
                         'started': time.time(), 'model': how.model, 'via': how.via, **({'skill': skill} if skill else {}),
                         'env_names': sorted(e), 'github': 'gh signed out (empty GH_CONFIG_DIR); every git push '
                         'to a network remote refused by a pre-push hook (core.hooksPath; a local path or file:/// URL '
                         'goes on); user and system git config not read; git '
                         'credential helpers, askpass and plain http.extraHeader off; github.com push URLs rewritten '
                         'to fail; every push over ssh refused; no SSH agent socket',
                         'reads': reads_line,
                         'not_enforced': ('reads of files outside /Users and /Volumes (the system temp folder among '
                                          'them) and of the macOS login keychain' if reads.confined else
                                          'reads of every file this user can read, ~/.netrc among them (git\'s http '
                                          'transport reads it)') + '; writes anywhere; a push that skips the hook '
                         '(--no-verify, send-pack, a remote helper) gets past it', 'writes': final_out or 'per its template'})
    watch('begin', a.role, mid, pid=os.getpid())     # this process runs the role until it ends
    renew_coordinator()
    runs_before = other_run_folders(sd) if a.run else set()
    rc = None
    try:
        with open(log_path, 'a') as log:
            log.write(reads_line + '\n')
            log.flush()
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
            if os.path.isdir(final_out) and os.listdir(final_out):
                # written while this run held its claim, by something other than run-role: neither is overwritten
                moved = (f'{a.role} {mid}: {final_out} already has output, so this run\'s output stays in {out}; '
                         'nothing was overwritten')
                rc = rc or 1
            else:
                if os.path.isdir(final_out):
                    os.rmdir(final_out)  # empty, checked just above
                shutil.move(out, final_out)
                # cold-start run R20261203-1: each Hunter's reply named its private folder, gone after the move
                moved = (f'{a.role} {mid}: its output is now in {final_out}; the folder its reply names was moved '
                         'there')
            print(moved)
            with open(log_path, 'a') as log:
                log.write(moved + '\n')
        if pid_file:
            write_pid(pid_file, dict(record, pid=os.getpid(), state='ended', exit=rc, ended=now_utc()))
        if claim:
            claim.close()
    print(f'{a.role} {mid} exit {rc}')
    return rc


def claim_output(path):
    """The open claim file at `path`, holding an exclusive lock, or None when another process holds it. The lock goes
    with the process that holds it, so a run that was killed leaves no claim behind."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    f = open(path, 'a')
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return None
    return f


def own_group():
    """{'pgid': N} when this run-role leads its own process group (a --detach start), else {}. A run-role in the
    foreground shares its caller's group, so naming that group would let a stop by group reach the caller."""
    pid = os.getpid()
    return {'pgid': pid} if os.getpgid(0) == pid else {}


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
    pf.add_argument('--skills', default='', help="the owner's words for this run: the checklist-audit skills, comma "
                    'separated, in place of HUNT_SKILLS')
    hs = sub.add_parser('hunt-skills', help="record the checklist-audit skills this run's Hunters may use")
    hs.add_argument('--run', required=True)
    hs.add_argument('--skills', default='', help="the owner's words for this run, comma separated; they win over "
                    'HUNT_SKILLS')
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
    pr = sub.add_parser('probe-result', help='record what the isolation probe of one launcher showed in a run')
    pr.add_argument('--run', required=True)
    pr.add_argument('--launcher', required=True, help='the launcher name, as ROLE_MODELS writes it (claude-code, codex)')
    pr.add_argument('--pass', dest='passed', action='store_true')
    pr.add_argument('--fail', dest='failed', action='store_true')
    pr.add_argument('--note', default='', help='what the probe showed')
    a = ap.parse_args(argv)

    if a.cmd == 'preflight':
        probs, notes = preflight([f for f in a.finders.split(',') if f], a.offline, a.skills)
        for p in sorted(probs, key=lambda x: not x.startswith('ERROR: ')):   # a setting written wrong comes first
            print(p if p.startswith('ERROR: ') else 'MISSING: ' + p)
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
    if a.cmd == 'probe-result':
        return probe_result(a)
    if a.cmd == 'hunt-skills':
        return hunt_skills_cmd(a)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
