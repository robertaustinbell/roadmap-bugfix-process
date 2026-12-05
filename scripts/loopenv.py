#!/usr/bin/env python3
"""One settings file for the whole loop, read by every script.

Every script loads it before reading its settings, so a subagent, a cron job or a Coach started
by the watch gets the same values without anyone exporting them. A variable already set in the
environment wins over the file, so a one-off override still works.

File: $LOOP_CONFIG if set, else `loop.env` in the kit root (git-ignored; copy loop.env.example).
Format: KEY=VALUE lines, `#` comments, optional quotes around the value. Only the keys in KEYS
are accepted, so a typo fails loudly instead of being ignored. A comment goes on a line of its own: a `#` after the
value that follows a space or starts the value (`NO_FETCH=1  # no remote`) is an error naming the line and the
setting, never part of the value (owner, 2026-12-04). A `#` inside a value written in quotes is kept. Secrets never go in this file:
a name that looks like a token, key or password is refused.

    python3 scripts/loopenv.py show     effective settings and where each came from
    python3 scripts/loopenv.py check    exit 1 if the file is invalid or a required key is missing. Under NO_FETCH=1
                                        and PUBLISH=off, GH_FORK_OWNER is not required (DRY_RUN_OPTIONAL).
                                        ROLE_MODELS is checked too: a line that starts `ERROR:` for a pair written
                                        wrong (an unknown role, an empty model), `MISSING:` for a launcher file that
                                        is not in launchers/ or whose --check fails (its command line not installed
                                        or not signed in), `NOTE:` for a launcher with no --check mode. HUNT_SKILLS,
                                        where set: `ERROR:` for a name that is not a skill, `MISSING:` for a skill
                                        whose setting (FMSM_SKILL_DIR, ...) is empty or names nothing. ERROR and
                                        MISSING lines exit 1
    python3 scripts/loopenv.py export   print one `export KEY=value` line for each setting in EXPORT that has a value
                                        (the environment first, else the file), quoted for a POSIX shell. The scripts
                                        under gates/ and publisher/, and ledger/weekly_report.py, read the environment
                                        only (ledger/ledger.py loads the file itself when run as a command), so the
                                        shell that runs one of them takes its settings with:
                                            eval "$(python3 scripts/loopenv.py export)"
"""
import os
import re
import shlex
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

# key: (required for a real run, what it is)
KEYS = {
    'STATE_DIR': (True, 'loop state folder, outside every repo'),
    'WORKDIR': (True, 'roadmap clone: upstream = DrBradStanfield/roadmap, origin = the fork'),
    'GH_FORK_OWNER': (True, 'GitHub login that owns the fork'),
    'OWNERS': (True, 'comma-separated owner names who may start, stop or aim the loop'),
    'MAINTAINER_LOGINS': (True, 'comma-separated GitHub logins whose actions count as addressed'),
    'COACH_CMD': (True, 'command that starts the Coach as a separate agent'),
    'ROLE_CMD': (True, 'agent CLI that takes a prompt as its last argument, for loop.py run-role, with a turn budget '
                       'long enough for a Bug fixer\'s gates (e.g. <kit>/launchers/claude-code.sh <model>, which sets no turn '
                       'limit, or hermes chat --oneshot --max-turns 400 -q)'),
    'ROLE_PASS': (False, 'comma-separated variable NAMES the agent CLI needs for its model login; never GitHub or SSH'),
    'ROLE_MODELS': (False, 'comma-separated role=launcher:model pairs: the role (as loop.py run-role takes it, or coach) starts '
                           'through launchers/<launcher>.sh on that model, e.g. hunter=codex:gpt-5.6-terra,fixer=claude-code:opus,'
                           'coach=claude-code:fable. A role not listed keeps ROLE_CMD (the Coach: COACH_CMD). run-role --model '
                           'still wins for one start (default unset)'),
    'CODEX_BIN': (False, 'the Codex command line for launchers/codex.sh, written out in full (default: codex on PATH)'),
    'FMSM_SKILL_DIR': (False, 'pinned fuck-my-shit-mountain skill folder (finder fmsm)'),
    'TOB_SKILLS_DIR': (False, 'pinned Trail of Bits skills clone (finder trail-of-bits)'),
    'TECH_DEBT_SKILL': (False, 'pinned tech-debt-audit SKILL.md (finder tech-debt-audit)'),
    'TOOL_UPDATE': (False, 'auto, ask or off: what scripts/tools.py start does with the outside tools at Start, before '
                           'preflight. auto: brings each to its newest version. ask: checks, and the Coordinator asks the '
                           'owner. off: no network, the installed versions only. NO_FETCH=1 does not stop tool updates; '
                           'off does (default ask)'),
    'HUNT_SKILLS': (False, 'the checklist-audit skills a run\'s Hunters may use, comma-separated, in preference order: fmsm, '
                           'trail-of-bits, tech-debt-audit, open-code-review (scripts/tools.py). HUNT_SKILLS=fmsm makes FMSM '
                           'the checklist skill and drops the others. The owner\'s words for one run win over it (loop.py '
                           'hunt-skills --skills). Default unset: any of the four, as before'),
    'ATTRIBUTION': (False, 'line added to PR bodies naming who runs the loop'),
    'REPAIR_CAP': (False, '2 or 3 maintainer-requested repair rounds (default 3)'),
    'SESSION_MAX_DAYS': (False, 'an automated session ends after this many days (default 14)'),
    'SESSION_MAX_ROUNDS': (False, 'an automated session ends after this many rounds (default 10)'),
    'UPSTREAM_REPO': (False, 'GitHub repository pull requests are opened on; the gates, the publisher, the ledger and the loop scripts read it (default DrBradStanfield/roadmap)'),
    'UPSTREAM_REMOTE': (False, 'default upstream'),
    'PUSH_REMOTE': (False, 'default origin'),
    'KNOWN_FLAKY': (False, 'comma-separated test files known to be flaky'),
    'DRIVER_MAX_LOAD': (False, 'publish driver waits while load average is above this'),
    'SUITE_TIMEOUT_MIN': (False, 'full suite timeout in minutes (default 45)'),
    'SUITE_MAX_WORKERS': (False, 'test workers for the full suite (default 4)'),
    'GITLEAKS_BIN': (False, 'secret scanner command (default gitleaks)'),
    'KEEP_AWAKE': (False, 'command prefix that keeps the machine awake; empty for none'),
    'NODE_BIN_DIR': (False, 'folder with the node binary CI uses'),
    'EXTRA_PATH': (False, 'extra PATH entries for the suite'),
    'ALLOW_FORCE_WITH_LEASE': (False, '1 allows force-with-lease repair pushes (default off)'),
    'COOLDOWN_MIN': (False, 'Coach keeps watching this many minutes after activity (default 30)'),
    'ACTIVITY_TTL_MIN': (False, 'a begun agent counts as working this long (default 120)'),
    'WATCH_FILES': (False, 'files whose change counts as activity for the Coach'),
    'WATCH_VERBOSE': (False, 'non-empty: watch.py tick always prints'),
    'OCR_PIPELINE_CONFIG': (False, 'path to the OCR pipeline JSON config'),
    'OCR_BASE_DIR': (False, 'OCR pipeline: base folder (or set it in the OCR JSON config)'),
    'OCR_PIPELINE_DIR': (False, 'OCR pipeline: pipeline state folder'),
    'ROADMAP_WORKTREE': (False, 'OCR pipeline: roadmap worktree to scan'),
    'UPSTREAM_BRANCH': (False, 'OCR pipeline: upstream branch (default main)'),
    'OCR_BIN': (False, 'OCR pipeline: the ocr command'),
    'ROUND_DIR': (False, 'OCR pipeline: round folder'),
    'FIXES_DIR': (False, 'OCR pipeline: fixes folder'),
    'PUBLISH_DRIVER': (False, 'OCR pipeline: path to scripts/publish/driver.py'),
    'NOTIFY_CMD': (False, 'command that receives notices on stdin'),
    # Read from the environment by gates/, publisher/ and ledger/weekly_report.py, which do not load this file
    # themselves: the scripts here load it, ledger/ledger.py loads it when run as a command, and loop.py run-role hands
    # these on to each role. Export them for a publisher run by hand.
    'ROOT': (False, 'working root of the gates, publisher and ledger: holds repo/ (the roadmap clone), worktrees, fix folders and tools/ (default ~/Projects/roadmap-contributions)'),
    'SCRATCH': (False, 'second folder the gates accept paths in, beside ROOT and the system temp folder'),
    'AGENT_NAME': (False, 'agent name in the "Prepared by" line of every PR body; the publisher refuses while it is unset'),
    'PUBLISH_LEDGER_DIR': (False, 'where the publisher keeps published.jsonl, ci.jsonl and outbox.txt (default: beside publisher/new_pr.py, inside the kit)'),
    'RATER_MODELS': (False, "the harm raters' two models for ledger/ledger.py, two names with one comma, rater A's first. Keep one pair from run to run: ratings are comparable only within a pair. The owner changes it as new models come out, and a change is logged with the run as breaking comparability with earlier ratings (default opus,sonnet)"),
    'LEDGER_STATE': (False, 'problem-ledger state folder of ledger/ledger.py and ledger/weekly_report.py (default $ROOT/local-audits/problem-ledger)'),
    # The repository the gates run on (gates/GATES.md, "On another repository"). Unset keeps the first repository's values.
    'BASE_REF': (False, 'ref a fix is cut from and compared with by the gates and the publisher; a local ref or a sha on a repository with no remote (default upstream/main)'),
    'NO_FETCH': (False, '1: the gates and the publisher fetch nothing and use BASE_REF as it stands locally; the publisher then only does a dry run (default unset)'),
    'STORY_FILE': (False, 'path of the story file the story-id checks read, or the word none when the repository has no story file (default docs/user-stories.md)'),
    'ALLOW_AI_TRAILER': (False, "1: this repository lets a commit message carry an AI tool's trailer (Co-Authored-By naming an AI tool, a Generated with line); unset, gates/prepost_check.py warns about such a commit, or refuses it under AI_TRAILER_CHECK=block (default unset)"),
    'AI_TRAILER_CHECK': (False, "warn or block: what check 14 of gates/prepost_check.py does with an AI tool's trailer in a commit message. warn: a WARN line. block: a FAIL. It stays warn until the check has been replayed on real history with 0 false refusals and the owner has said so (default warn)"),
    'SCANNER_TESTS': (False, "comma-separated repo-wide scanner test files presync_check.py runs with vitest, * allowed, or the word none (default: the first repository's tests/*.test.ts and three ratchet tests)"),
    'PRIVATE_BY_FILE': (False, '1: the file rule is back. Every item that cites a file with a Boundary part is private, whatever lines it cites: scripts/save_reads.py then sends nothing of such a candidate to a search, and every role reads the private rule that way. The owner sets it when a released item was called security-relevant (default unset: the cited lines decide)'),
    'RELEASE_GUARD': (False, "on or off. on: the owner's guard on items released from the private route is running (docs/process.md, section 4.5), and scripts/save_reads.py holds back every hunt candidate that cites a file with a Boundary part, whatever lines it cites, until the owner's logged word names it (--owner-read). off: the owner has ended the guard, and the cited lines alone decide (default on)"),
    # What a run on this machine needs and may do (loop.py preflight; publisher/new_pr.py reads PUBLISH).
    'PUBLISH': (False, 'on or off. off: this copy never publishes. The publisher refuses --go, and preflight and reconcile list a missing origin remote and open PRs this state folder does not know as notes (default on)'),
    'METHOD_TOOLS': (False, 'comma-separated commands or paths the method cards of this run need (the repo profile, field 11); preflight checks each exists. Unset: preflight checks none and says so'),
    'NEEDS_OPENSSL': (False, '1: the repository needs OpenSSL 3 or later first on PATH and preflight checks it; 0: it does not (default: 1 for the default UPSTREAM_REPO with a remote, else 0; a local copy under NO_FETCH=1 sets it to 1 when its tests need OpenSSL)'),
}
# Required keys a dry run may leave unset: under NO_FETCH=1 and PUBLISH=off nothing pushes, opens a pull request or
# calls gh, so nothing reads the fork owner. Why: cold-start run R20261203-1 had no fork and set a placeholder.
DRY_RUN_OPTIONAL = ('GH_FORK_OWNER',)


def dry_run(get):
    """NO_FETCH=1 and PUBLISH=off, read through get(key) (the environment first, else the file)."""
    return (get('NO_FETCH') or '') == '1' and (get('PUBLISH') or '').strip().lower() == 'off'


def required(get):
    """The required keys for these settings: every key KEYS marks required, less DRY_RUN_OPTIONAL on a dry run."""
    skip = DRY_RUN_OPTIONAL if dry_run(get) else ()
    return [k for k, (req, _) in KEYS.items() if req and k not in skip]


# Settings the scripts under gates/, publisher/ and ledger/ read from the environment. Only ledger/ledger.py, run as a
# command, loads the file too. tests/test_loopenv_export_gate_settings.py fails when one of them reads a loop.env key
# that is not here. Why NODE_BIN_DIR: self-run R20261204-3 D-16, the gates run by hand took another Node than the one
# preflight checked.
EXPORT = ('GH_FORK_OWNER', 'UPSTREAM_REPO', 'ROOT', 'SCRATCH', 'AGENT_NAME', 'PUBLISH_LEDGER_DIR', 'LEDGER_STATE',
          'BASE_REF', 'NO_FETCH', 'STORY_FILE', 'SCANNER_TESTS', 'PUBLISH', 'ALLOW_AI_TRAILER', 'AI_TRAILER_CHECK', 'RATER_MODELS',
          'NODE_BIN_DIR')
PATHS = ('STATE_DIR', 'WORKDIR', 'NODE_BIN_DIR', 'OCR_PIPELINE_CONFIG', 'ROOT', 'SCRATCH', 'PUBLISH_LEDGER_DIR', 'LEDGER_STATE',
         'CODEX_BIN')
# Read by scripts but never from the file: set per process, not per installation.
INTERNAL = {'LOOP_CONFIG', 'COACH_TRIGGER', 'COACH_START', 'DRIVER_PATH', 'PATH', 'LOOP_ROLE'}
SECRET = re.compile(r'TOKEN|SECRET|PASSWORD|PASSWD|API_KEY|PRIVATE_KEY|CREDENTIAL|^GH_TOKEN$|^GITHUB_TOKEN$', re.I)
LINE = re.compile(r'^(?:export\s+)?([A-Z][A-Z0-9_]*)=(.*)$')
NOTE = re.compile(r'(?:^|\s)#')   # a `#` that starts the value or follows a space: a note, refused in parse


# ---------------------------------------------------------------- ROLE_MODELS: a launcher and a model per role
# The v0.9 role names loop.py run-role takes (tests/test_loop.py checks they match loop.ROLES_V09). coach is one of them.
ROLES_V09 = ('mapper', 'hunter', 'decider', 'rater', 'fixer', 'adversary', 'reviewer', 'maintainer-pass', 'repair',
             'question', 'sweep', 'coach', 'coordinator')
LAUNCHERS = os.path.join(ROOT, 'launchers')
LAUNCHER_RE = re.compile(r'[a-z0-9][a-z0-9-]{0,40}')
MODEL_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,99}')
# A launcher that has a --check mode says so with this line in its header. --check starts no agent: it says whether
# the launcher's command line is installed and signed in, in one line, and exits 0 when both are true.
CHECK_MARK = '# LAUNCHER-CHECK: --check'


class RoleModel:
    """One pair of ROLE_MODELS: the role, the launcher's name and file, and the model."""
    def __init__(self, role, launcher, model):
        self.role, self.launcher, self.model = role, launcher, model
        self.path = os.path.join(LAUNCHERS, launcher + '.sh')     # launcher is the text LAUNCHER_RE matched


def role_models(text):
    """(pairs, problems) for the text of ROLE_MODELS. pairs: {role: RoleModel}. problems: lines that start `ERROR:`
    (the setting is written wrong) or `MISSING:` (a launcher file is not in launchers/). Nothing is started."""
    pairs, probs = {}, []
    for raw in (text or '').split(','):
        item = raw.strip()
        if not item:
            continue
        role, eq, rest = item.partition('=')
        launcher, colon, model = rest.partition(':')
        role, launcher, model = role.strip(), launcher.strip(), model.strip()
        if not eq or not colon:
            probs.append(f'ERROR: ROLE_MODELS: {item[:60]!r} is not role=launcher:model')
            continue
        known = next((r for r in ROLES_V09 if r == role), '')
        lm, mm = LAUNCHER_RE.fullmatch(launcher), MODEL_RE.fullmatch(model)
        if not known:
            probs.append(f'ERROR: ROLE_MODELS: unknown role {role[:40]!r} (one of {", ".join(ROLES_V09)})')
        elif known in pairs:
            probs.append(f'ERROR: ROLE_MODELS: the role {known} is named twice')
        if not lm:
            probs.append(f'ERROR: ROLE_MODELS: {launcher[:40]!r} is not a launcher name (lower-case letters, digits, -)')
        if not model:
            probs.append(f'ERROR: ROLE_MODELS: {role[:40]} has an empty model')
        elif not mm:
            probs.append(f'ERROR: ROLE_MODELS: {model[:40]!r} is not a plain model name (letters, digits, . _ : -)')
        if not (known and known not in pairs and lm and mm):
            continue
        pair = RoleModel(known, lm.group(0), mm.group(0))
        if not (os.path.isfile(pair.path) and os.access(pair.path, os.X_OK)):
            probs.append(f'MISSING: ROLE_MODELS: {known}={pair.launcher}: launchers/{pair.launcher}.sh is not in the kit '
                         'or is not executable')
            continue
        pairs[known] = pair
    return pairs, probs


def has_check_mode(path):
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            return any(line.strip() == CHECK_MARK for line in f)
    except OSError:
        return False


def launcher_checks(pairs, run=None, environ=None):
    """Lines that start `MISSING:` or `NOTE:`, one per launcher ROLE_MODELS names: its --check result. run(argv) returns
    (exit code, output); the default starts the launcher with --check, the environment `environ` (default: this
    process's) and a 60-second limit."""
    import subprocess
    if run is None:
        def run(argv):
            try:
                p = subprocess.run(argv, capture_output=True, text=True, timeout=60, env=environ)
            except (OSError, subprocess.TimeoutExpired) as e:
                return 127, str(e)
            return p.returncode, (p.stdout + p.stderr).strip()
    out, seen = [], {}
    for pair in pairs.values():
        seen.setdefault(pair.launcher, [pair.path, []])[1].append(pair.role)
    for name, (path, roles) in sorted(seen.items()):
        who = f'launcher {name} (for {", ".join(roles)})'
        if not has_check_mode(path):
            out.append(f'NOTE: ROLE_MODELS: {who} has no --check mode: whether its command line is installed and '
                       'signed in was not checked')
            continue
        rc, text = run([path, '--check'])
        last = (text.splitlines() or [''])[-1][:200]
        if rc:
            out.append(f'MISSING: ROLE_MODELS: {who}: {last or f"--check exited {rc}"}')
    return out


def hunt_skill_lines(get):
    """ERROR: and MISSING: lines about HUNT_SKILLS (scripts/tools.py holds the skills and their settings). Empty when
    it is unset."""
    if not (get('HUNT_SKILLS') or '').strip():
        return []
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import tools
    return tools.skill_lines(get('HUNT_SKILLS'), get)


def role_model_lines(get, check_launchers=True):
    """Every ERROR:, MISSING: and NOTE: line about ROLE_MODELS for these settings (get(key): environment first, else
    the file). Empty when ROLE_MODELS is unset."""
    pairs, probs = role_models(get('ROLE_MODELS') or '')
    if check_launchers and pairs:
        # the launcher reads its settings (CODEX_BIN, ROOT) from its environment, so the file's values go there too
        environ = dict(os.environ, **{k: get(k) for k in KEYS if get(k) and not os.environ.get(k)})
        probs += launcher_checks(pairs, environ=environ)
    return probs


class ConfigError(Exception):
    pass


def path():
    return os.environ.get('LOOP_CONFIG') or os.path.join(ROOT, 'loop.env')


def parse(text, where='loop.env'):
    out = {}
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        m = LINE.match(line)
        if not m:
            raise ConfigError(f'{where}:{n}: not KEY=VALUE')
        key, val = m.group(1), m.group(2).strip()
        if SECRET.search(key):
            raise ConfigError(f'{where}:{n}: {key} looks like a secret; secrets never go in this file')
        if key not in KEYS:
            raise ConfigError(f'{where}:{n}: unknown setting {key} (see loop.env.example)')
        quoted = len(val) >= 2 and val[0] == val[-1] and val[0] in '"\'' and val[0] not in val[1:-1]
        if not quoted and NOTE.search(val):
            raise ConfigError(f'{where}:{n}: {key} has a note after its value; a note goes on a line of its own that '
                              'starts with #, and a value that holds " #" is written in quotes')
        if len(val) >= 2 and val[0] == val[-1] and val[0] in '"\'':
            val = val[1:-1]
        if not val:
            continue  # an empty line from loop.env.example means "not set"
        out[key] = os.path.expanduser(val) if key in PATHS else val
    return out


def read():
    p = path()
    if not os.path.exists(p):
        if os.environ.get('LOOP_CONFIG'):
            raise ConfigError(f'LOOP_CONFIG points at {p}, which does not exist')
        return {}
    with open(p, encoding='utf-8') as f:
        return parse(f.read(), p)


def load():
    """Fill unset environment variables from the file. Returns the keys it set."""
    try:
        vals = read()
    except ConfigError as e:
        sys.exit(f'loop settings: {e}')
    set_ = []
    for k, v in vals.items():
        if not os.environ.get(k):  # unset or empty both mean "not set", as in the file
            os.environ[k] = v
            set_.append(k)
    return set_


def main(argv):
    cmd = argv[0] if argv else 'show'
    try:
        vals = read()
    except ConfigError as e:
        print(f'invalid: {e}')
        return 1

    def get(k):
        return os.environ.get(k) or vals.get(k)
    need = required(get)
    if cmd == 'show':
        print(f'file: {path()}{"" if os.path.exists(path()) else " (missing)"}')
        for k in KEYS:
            req = k in need
            if os.environ.get(k):
                src, v = 'environment', os.environ[k]
            elif k in vals:
                src, v = 'file', vals[k]
            else:
                src, v = 'default' if not req else 'MISSING', ''
            print(f'{k:22} {src:11} {v}')
        return 0
    if cmd == 'export':
        for k in EXPORT:
            v = os.environ.get(k) or vals.get(k)
            if v:
                print(f'export {k}={shlex.quote(v)}')
        return 0
    if cmd == 'check':
        missing = [k for k in need if not get(k)]
        lines = role_model_lines(get) + hunt_skill_lines(get)
        for line in lines:
            print(line)
        bad = [ln for ln in lines if not ln.startswith('NOTE:')]
        if missing:
            print('missing: ' + ', '.join(missing))
        if missing or bad:
            return 1
        print('ok')
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
