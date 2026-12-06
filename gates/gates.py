"""Shared publish gates, 2026-11-04 (code-standard/QUALITY-GATES-2026-11-04.md, Austin approved).

Used by the publisher (publisher/new_pr.py), by prepost_check.py and presync_check.py, and by the helpers beside
them. Every git/gh call is an argv list. Pure functions (classify_ci, in_review_hits, adversary_verdict,
review_verdict, story/AC parsers) take data so they can be checked offline (test_gates.py).

Callers run with python3 -I, so they add this folder to sys.path explicitly.
"""
import glob, json, os, re, shutil, subprocess as sp, tempfile, time

DEFAULT_UP = 'DrBradStanfield/roadmap'
# The GitHub login that owns the fork: the PR author and head owner the read-back must see. The setting
# GH_FORK_OWNER (loop.env, exported) names it; unset or empty keeps the login this pipeline first ran under.
DEFAULT_FORK_OWNER = 'robertaustinbell'
AUSTIN = os.environ.get('GH_FORK_OWNER') or DEFAULT_FORK_OWNER
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get('ROOT', os.path.expanduser('~/Projects/roadmap-contributions'))   # public kit: local paths come from env
# The agent's name in the sign-off line every PR body ends with: "Prepared by <AGENT_NAME>, Austin's AI agent."
AGENT_NAME = os.environ.get('AGENT_NAME', '')
# The folder of CI's Node: NODE_BIN_DIR from loop.env when set, else the owner's layout under $ROOT/tools/node22.
# 2026-12-02, dry run R20261202-1: the gates looked only at $ROOT/tools/node22, which that machine did not have, and ran
# only because a Node 22 happened to be first on PATH.
NODE_BIN = os.environ.get('NODE_BIN_DIR') or os.path.join(ROOT, 'tools/node22/node_modules/node/bin')


def suite_path(*more):
    """The PATH the gates run the repository's suite with: CI's Node folder (NODE_BIN), then EXTRA_PATH when it is set
    (loop.env: "extra PATH entries for the suite", where preflight checks OpenSSL), then `more`, then the caller's PATH.
    Preflight checks node and openssl in the same order (scripts/loop.py tool_path). 2026-12-06 (self-run R20261205-4
    D-7): the suite ran without EXTRA_PATH, so preflight could pass an OpenSSL the suite did not use."""
    extra = os.environ.get('EXTRA_PATH', '')
    return ':'.join([NODE_BIN] + ([extra] if extra else []) + list(more) + [os.environ.get('PATH', '')])
# ---------- settings that name the repository (2026-12-01: the gates ran on one repository only) ----------
# Read from the environment under the names loop.env uses, so one export line serves the loop scripts and the gates.
# Unset or empty keeps the value of the repository these gates were written for. GATES.md, "On another repository".
SETTING_ERRORS = []                      # a setting that is not a plain name; check_settings() refuses while it is not empty
_PATH_RE = re.compile(r'[A-Za-z0-9._][A-Za-z0-9._/-]{0,254}')        # a story file: a plain relative path
_GLOB_RE = re.compile(r'[A-Za-z0-9._*][A-Za-z0-9._/*-]{0,254}')      # a scanner test: a relative path, * allowed


def _setting(name, default, rx):
    v = os.environ.get(name) or default
    m = rx.fullmatch(v)
    if not m or '..' in v or v.startswith('/'):
        SETTING_ERRORS.append(f'setting {name}={v!r} is not a plain {"repository name (owner/name)" if name == "UPSTREAM_REPO" else "name"}')
        return default
    return m.group(0)   # the text the pattern matched, not the environment's own string


DEFAULT_SCANNER_TESTS = 'tests/*.test.ts,scripts/file-size-ratchet.test.ts,scripts/glossary-words-ratchet.test.ts,scripts/glossary-words.test.ts'
UP = _setting('UPSTREAM_REPO', DEFAULT_UP, re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9_.-]+'))   # the GitHub repository a PR is opened on
BASE_REF = _setting('BASE_REF', 'upstream/main', re.compile(r'[A-Za-z0-9][A-Za-z0-9._/-]{0,254}'))   # the ref a fix is cut from and compared with
NO_FETCH = os.environ.get('NO_FETCH') == '1'          # no script fetches or calls gh; BASE_REF is used as it stands locally
ALLOW_AI_TRAILER = os.environ.get('ALLOW_AI_TRAILER') == '1'   # 1: this repository lets a commit carry an AI tool's trailer
# AI_TRAILER_CHECK: what check 14 of prepost_check.py does with such a trailer. warn (the default, Austin decided
# 2026-12-02): a WARN line. block: a FAIL. It stays warn until the check has been replayed on real history with 0 false
# refusals and the owner has said so (GATES.md, "Check 14"). Any other value is refused by every script.
_AI_TRAILER_CHECK = os.environ.get('AI_TRAILER_CHECK') or 'warn'
if _AI_TRAILER_CHECK not in ('warn', 'block'):
    SETTING_ERRORS.append('setting AI_TRAILER_CHECK is neither warn nor block')
AI_TRAILER_BLOCKS = _AI_TRAILER_CHECK == 'block'
STORY_FILE = _setting('STORY_FILE', 'docs/user-stories.md', _PATH_RE)
NO_STORY = STORY_FILE == 'none'                       # the repository has no story file: story-id checks print N/A
NA_STORY = 'no story file on this repository (STORY_FILE=none)'   # the start of every such N/A line
SCANNER_TESTS = [x for x in (t.strip() for t in (os.environ.get('SCANNER_TESTS') or DEFAULT_SCANNER_TESTS).split(',')) if x]
SCANNER_TESTS_SET = bool(os.environ.get('SCANNER_TESTS'))    # False: the default list of the first repository
NO_SCANNER_TESTS = SCANNER_TESTS == ['none']
if not NO_SCANNER_TESTS:
    for _t in SCANNER_TESTS:
        if not _GLOB_RE.fullmatch(_t) or '..' in _t or _t.startswith('/'):
            SETTING_ERRORS.append(f'setting SCANNER_TESTS holds {_t!r}, which is not a plain relative path')
MD = None if NO_STORY else STORY_FILE
HTML = None if NO_STORY else os.path.splitext(STORY_FILE)[0] + '.html'   # the generated page beside the story file
IN_REVIEW_HEADS = ('claude/batch-', 'claude/group-')
GREEN = {'success', 'skipped', 'neutral'}
REQUIRED_WORKFLOWS = ('CI',)          # a head is not green until this workflow has a run and it finished
CI_TIMEOUT_S = 30 * 60
CI_POLL_S = 30
# LOCAL_SUITE: the old local full suite, default off (gate list, "Optional, off by default"). A folder opts in with
# a file named LOCAL-SUITE (for changes to shared record/sync/storage code); env ROADMAP_LOCAL_SUITE=1 turns it on
# for every folder.
LOCAL_SUITE = os.environ.get('ROADMAP_LOCAL_SUITE') == '1'
NO_SUITE_CLAIM = re.compile(r'full[- ]suite|test:all', re.I)


class GateError(Exception):
    pass


# ---------- values from argv and state files (2026-11-29) ----------
# Agents run these tools with arguments they choose, so each path, sha, ref or repo that enters from argv or a state
# file is checked once, where it enters: a path must resolve inside an allowed root; a sha is hex; a ref, branch or
# repo is a plain name that cannot be read as an option.
SHA_RE = re.compile(r'[0-9a-f]{7,40}')
REF_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._/-]{0,254}')
REPO_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9_.-]+')
LOGIN_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}')   # a GitHub login (GH_FORK_OWNER) before it reaches gh


def allowed_roots():
    """$ROOT (worktrees, fix folders, the shared clone), $SCRATCH and the system temp folder (tests)."""
    return [r for r in (ROOT, os.environ.get('SCRATCH'), tempfile.gettempdir()) if r]


def check_settings():
    """GateError when a setting read above is not a plain name. Each script calls this where its arguments enter."""
    if SETTING_ERRORS:
        raise GateError('; '.join(SETTING_ERRORS))


def base_branch(base_ref=None):
    """The branch a PR is opened against: BASE_REF without its remote ('upstream/main' gives 'main')."""
    b = base_ref or BASE_REF
    return b.split('/', 1)[1] if '/' in b else b


def fetch_plan(base_ref=None, no_fetch=None):
    """What to do about fetching the base before it is read, always three values: ('na', why, '') under NO_FETCH=1,
    ('fetch', remote, branch) for a base of the form <remote>/<branch>, ('error', why, '') for a base that names no
    remote while NO_FETCH is unset (a local ref or a sha cannot be fetched, and using it unfetched without being told
    to would hide a stale base)."""
    b = base_ref or BASE_REF
    if NO_FETCH if no_fetch is None else no_fetch:
        return ('na', f'fetch not run (NO_FETCH=1): the base {b} is used as it stands locally', '')
    if '/' not in b:
        return ('error', f'the base {b!r} is not <remote>/<branch>, so there is nothing to fetch it from; '
                         'set NO_FETCH=1 to use it as it stands locally', '')
    remote, branch = b.split('/', 1)
    return ('fetch', remote, branch)


def resolve(wt, rev):
    """The full sha of rev in the repository at wt; None when it does not name a commit there."""
    r = sp.run(['git', 'rev-parse', '--verify', '-q', '--end-of-options', f'{rev}^{{commit}}'], cwd=wt, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def safe_path(p, roots=None):
    """The real path of p; GateError unless it lies inside one of roots (default: allowed_roots())."""
    real = os.path.realpath(os.path.expanduser(str(p)))
    for r in roots or allowed_roots():
        base = os.path.realpath(os.path.expanduser(r))
        if real == base or real.startswith(base.rstrip(os.sep) + os.sep):
            return real
    raise GateError(f'path {p!r} is outside the allowed folders {roots or allowed_roots()}')


def checked(value, rx, what):
    """The text rx (SHA_RE, REF_RE, REPO_RE) matched when it matches all of value and value has no '..'; else
    GateError. What is returned is the match, so what reaches a command is a plain name and never an option."""
    m = rx.fullmatch(value) if isinstance(value, str) else None
    if m is None or '..' in value:
        raise GateError(f'not a valid {what}: {value!r}')
    return m.group(0)


def run(args, cwd=None, check=True, timeout=None):
    r = sp.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if check and r.returncode:
        raise GateError(f'FAILED: {args[:5]}\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}')
    return r.stdout.strip()


def no_gh_under_no_fetch(what):
    """GateError under NO_FETCH=1: a repository with no remote has nothing for gh to read, so no script in gates/ or
    publisher/ starts gh there. Every gh call in this file passes through here first."""
    if NO_FETCH:
        raise GateError(f'{what} was not run: under NO_FETCH=1 gh is never called (this repository has no remote)')


def gh_json(args, tries=3, timeout=None):
    no_gh_under_no_fetch('gh ' + ' '.join(str(a) for a in args[:3]))
    last = None
    for i in range(tries):
        try:
            r = sp.run(['gh'] + args, capture_output=True, text=True, timeout=timeout)
        except sp.TimeoutExpired:
            last = f'timed out after {timeout}s'
            continue
        if r.returncode == 0:
            return json.loads(r.stdout or 'null')
        last = r.stderr.strip()
        if i + 1 < tries:
            time.sleep(3 * (i + 1))
    raise GateError(f'gh {args[:3]} failed: {last}')


def local_suite_on(folder):
    return LOCAL_SUITE or os.path.exists(os.path.join(folder, 'LOCAL-SUITE'))


# ---------- review and adversary files ----------

def report_series(folder, stem):
    """(paths oldest first, problem) for the reports stem.md, stem2.md, stem3.md, ... in folder. The last path is the
    newest. Every stem*.md in the folder must belong to that series and the series must have no gap; otherwise the
    paths are [] and problem names the files, so which report is the newest is never a guess (owner, 2026-12-04:
    a dated, suffixed, copied or zero-padded name, or a gap, is refused). No stem*.md at all: ([], '')."""
    names = sorted(os.path.basename(p) for p in glob.glob(os.path.join(glob.escape(folder), f'{stem}*.md')))
    series = [f'{stem}.md'] + [f'{stem}{k}.md' for k in range(2, len(names) + 1)]
    if sorted(series[:len(names)]) == names:
        return [os.path.join(folder, n) for n in series[:len(names)]], ''
    off = [n for n in names if n not in series[:len(names)]]
    return [], (f'{", ".join(off)} not in the series {stem}.md, {stem}2.md, {stem}3.md, ... with no gap, so two '
                f'reports could each be the newest; rename or remove it so the newest report is known')


def _head_line(line, head):
    m = re.match(r'\s*HEAD:\s*([0-9a-f]{7,40})\b', line or '')
    return bool(m) and head.startswith(m.group(1))


def review_verdict(text, head):
    """(ok, why) for a review file: line 1 is exactly `VERDICT: APPROVE` (trailing spaces aside), line 2 `HEAD: <sha>`
    matching head. Any other first line is refused (owner, 2026-12-04, self-run R20261204-2 D-38)."""
    rl = text.splitlines()
    if len(rl) < 2:
        return False, 'review file has fewer than 2 lines'
    if rl[0].rstrip() != 'VERDICT: APPROVE':
        return False, f'latest review is not APPROVE: line 1 must be exactly "VERDICT: APPROVE": {rl[0][:80]!r}'
    if not _head_line(rl[1], head):
        return False, f'latest review HEAD line does not match {head[:12]}: {rl[1][:80]!r}'
    return True, 'review APPROVE on head'


# A finding line: a B number then the word BLOCKING at the start of a line, after any Markdown that can lead a line
# (a list marker -, *, + or 1. / 1), a quote >, a heading #, a table |, a task box [ ] / [x], bold or italic marks), or
# none. It is open unless fixed, resolved or closed follows BLOCKING. 2026-12-04 (self-run R20261204-2 D-3): a
# numbered list item was not read, so a CLEAR report listing an open blocking finding that way passed.
# Each mark is read one way only, on its own line: a run of # is one heading mark, and a * before the B number is a list
# or bold mark of _LEAD, so a line of many such marks is read in linear time (review repair of D-3: a line of 24 # took
# 4 s and grew exponentially).
# Between the B number and BLOCKING, and between BLOCKING and its status, each run of bold, italic and space marks is
# one character class ([*_\s]) with at most one : | ( or - between two such runs, so no two quantifiers can share a
# mark and a long run is read in linear time (review repair of D-3: BLOCKING then 16 KB of * took 10 s).
_LEAD = r'(?:(?:>|[-*+]|\d+[.)]|#+(?!#)|\||\[[ xX]\])[^\S\n]*)*'
_MARKS = r'[*_\s]*'
OPEN_BLOCKING = re.compile(r'^[^\S\n]*' + _LEAD + r'(?:_[*_]*)?\[?B\d+\]?' + _MARKS + r'(?:[:|]' + _MARKS + r')?BLOCKING\b'
                           r'(?!' + _MARKS + r'(?:[:(|-]' + _MARKS + r')?(fixed|resolved|closed)\b)', re.I | re.M)


def adversary_verdict(text, head):
    """(ok, why). Contract: line 1 `ADVERSARY: CLEAR` or `ADVERSARY: BLOCKING`; line 2 `HEAD: <sha>`; then findings,
    each `- [B<n>] BLOCKING open|fixed: ...` or `- [R<n>] RESIDUAL: ...`. Pass only on CLEAR at this head with no
    blocking finding still open, in whatever list or Markdown form it is written (OPEN_BLOCKING)."""
    rl = text.splitlines()
    if len(rl) < 2:
        return False, 'adversary file has fewer than 2 lines'
    first = rl[0].strip()
    if first == 'ADVERSARY: BLOCKING':
        return False, 'adversary: BLOCKING'
    if first != 'ADVERSARY: CLEAR':
        return False, f'adversary line 1 is not ADVERSARY: CLEAR|BLOCKING: {first[:80]!r}'
    if not _head_line(rl[1], head):
        return False, f'adversary HEAD line does not match {head[:12]}: {rl[1][:80]!r}'
    m = OPEN_BLOCKING.search('\n'.join(rl[2:]))
    if m:
        return False, f'adversary says CLEAR but lists an open blocking finding: {m.group(0).strip()[:80]!r}'
    return True, 'adversary CLEAR on head'


def latest_review_ok(folder, head):
    revs, off = report_series(folder, 'review')
    if off:
        return False, off
    if not revs:
        return False, 'no review*.md'
    return review_verdict(open(revs[-1]).read(), head)


def latest_adversary_ok(folder, head):
    adv, off = report_series(folder, 'adversary')
    if off:
        return False, off
    if not adv:
        return False, 'no adversary*.md (gate 6: fresh adversarial pass required)'
    return adversary_verdict(open(adv[-1]).read(), head)


# ---------- in-review push guard (gate 10) ----------

def in_review_hits(sha, open_prs):
    """Numbers of open claude/batch-* / claude/group-* PRs whose body names `sha` (full, or any 7+ hex prefix)."""
    sha = sha.lower()
    hits = []
    for p in open_prs:
        if not str(p.get('headRefName', '')).startswith(IN_REVIEW_HEADS):
            continue
        toks = re.findall(r'(?<![0-9a-f])[0-9a-f]{7,40}(?![0-9a-f])', (p.get('body') or '').lower())
        if any(sha.startswith(t) for t in toks):
            hits.append(p['number'])
    return hits


def open_prs_with_bodies():
    prs = gh_json(['pr', 'list', '-R', UP, '--state', 'open', '--limit', '1000', '--json', 'number,headRefName,body'])
    if not isinstance(prs, list):
        raise GateError('gh pr list returned no list')
    return prs


def in_review_guard(sha, open_prs=None):
    """Raises GateError when sha is in Brad's review. Fails closed if the PR list cannot be read."""
    prs = open_prs if open_prs is not None else open_prs_with_bodies()
    hits = in_review_hits(sha, prs)
    if hits:
        raise GateError(f'IN REVIEW: head {sha[:12]} is listed in open batch/group PR(s) {hits}; never push (gate 10)')
    return [p['number'] for p in prs if str(p.get('headRefName', '')).startswith(IN_REVIEW_HEADS)]


# ---------- secret-shaped fixtures (gate 8) ----------

RULES_FILE = 'tools/secret-rules.mjs'    # the repository's own secret rules, read at the base (secret_check.mjs)
# The kit's own shape rules, used when the repository has no rules file: seven token shapes, each anchored so that an
# ordinary word or class name does not match. No generic high-entropy rule: gitleaks' default rules carry that.
KIT_SHAPES = (
    ('github_token', re.compile(r'(?<![A-Za-z0-9_])gh[pousr]_[A-Za-z0-9]{36,}')),
    ('github_pat', re.compile(r'(?<![A-Za-z0-9_])github_pat_[A-Za-z0-9_]{22,}')),
    ('sk_key', re.compile(r'(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{20,}')),
    ('aws_key_id', re.compile(r'(?<![A-Z0-9])A[KS]IA[0-9A-Z]{16}(?![0-9A-Z])')),
    ('slack_token', re.compile(r'(?<![A-Za-z0-9])xox[abprs]-[A-Za-z0-9-]{10,}')),
    ('jwt', re.compile(r'(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{8,}[.][A-Za-z0-9_-]{8,}[.][A-Za-z0-9_-]{8,}')),
    ('private_key', re.compile(r'-----BEGIN [A-Z ]{0,40}PRIVATE KEY-----')),
)


def kit_shape_rules(line):
    """Names of the kit's shape rules that one line of text trips. 'sk_key' needs a digit, a lower-case and an
    upper-case letter in the match, so a long hyphenated word ('sk-' at the start of a class name) is not a key."""
    hits = []
    for name, rx in KIT_SHAPES:
        for m in rx.finditer(line):
            t = m.group(0)
            if name == 'sk_key' and not (any(c.isdigit() for c in t) and any(c.islower() for c in t) and any(c.isupper() for c in t)):
                continue
            hits.append(name)
            break
    return hits


def kit_shape_hits(wt, base, head):
    """(['file:line rule', ...], added lines read) for the lines head adds since its merge base with base. The value
    is never printed. GateError when the diff cannot be read or the rules miss their own canary."""
    canary = 'gh' + 'p_' + 'A1b2C3d4' * 4 + 'E5f6'     # assembled here so this file is not itself token-shaped
    if kit_shape_rules(f"const t = '{canary}';") != ['github_token'] or kit_shape_rules("const t = 'test-token-good';"):
        raise GateError('secret check could not run: the kit shape rules miss their own canary; refusing')
    # --text and --no-textconv: every added line is shown as text, whatever the file's content or attributes say.
    # --inter-hunk-context=0: no context lines between hunks, whatever diff.interHunkContext says.
    import netloc   # GIT_READ, from netloc.py beside this file (imported here: scripts load this file by path for
    #                 kit_shape_rules alone, with no gates folder on sys.path)
    r = sp.run([*netloc.GIT_READ, 'diff', '-U0', '--inter-hunk-context=0', '--no-color', '--no-ext-diff', '--text',
                '--no-textconv', '--src-prefix=a/', '--dst-prefix=b/', '--end-of-options', f'{base}...{head}'], cwd=wt,
               capture_output=True)
    if r.returncode:
        raise GateError('secret check could not run (git diff failed); refusing:\n' + r.stderr.decode('utf-8', 'replace')[-600:])
    hits, path, n, read = [], '?', 0, 0
    left_o = left_n = 0       # lines of the current hunk still to come, by its @@ counts
    for line in r.stdout.decode('utf-8', 'replace').split('\n'):
        if left_o or left_n:  # inside a hunk every line is content, whatever it starts with (as netloc.count_revs)
            if line.startswith('+') and left_n:
                left_n -= 1
                read += 1
                hits += [f'{path}:{n} {rule}' for rule in kit_shape_rules(line[1:])]
                n += 1
                continue
            if line.startswith('-') and left_o:
                left_o -= 1
                continue
            if (line.startswith(' ') or not line) and left_o and left_n:   # a context line: one of each count
                left_o -= 1
                left_n -= 1
                n += 1
                continue
            if line.startswith('\\'):
                continue
            left_o = left_n = 0
        if line.startswith('+++ '):
            path = line[6:] if line[4:6] == 'b/' else line[4:]
        elif line.startswith('@@'):
            m = re.match(r'@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', line)
            if not m:
                raise GateError(f'secret check could not run (a hunk header it cannot read: {line[:80]!r}); refusing')
            left_o, n, left_n = int(m.group(1) or 1), int(m.group(2)), int(m.group(3) or 1)
        elif line.startswith('+'):   # git prints none outside a hunk; one that is there is read all the same
            read += 1
            hits += [f'{path}:{n} {rule}' for rule in kit_shape_rules(line[1:])]
            n += 1
    return hits, read


def secret_check(wt, head, base=None):
    """The secret scan of the lines the branch adds. With the repository's own rules file at the base
    (tools/secret-rules.mjs): those rules through secret_check.mjs, failing closed on any error, as before. Without it:
    the kit's shape rules on the same lines, and a first line starting 'WARN: ' that says the repository's own rules
    were not found. The scan is never skipped: a base or a head that cannot be read is a GateError."""
    base = base or BASE_REF
    checked(head, SHA_RE, 'sha'); checked(base, REF_RE, 'ref')
    if resolve(wt, base) is None or resolve(wt, head) is None:
        raise GateError(f'secret check could not run (base {base} or head {head[:12]} is not a commit in this repository); refusing')
    if blob(wt, base, RULES_FILE) is None:
        hits, read = kit_shape_hits(wt, base, head)
        if hits:
            raise GateError("SECRET-SHAPED text on added lines (the kit's shape rules; gate 8):\n" + '\n'.join(hits))
        return (f"WARN: the repository's own secret rules were not found ({RULES_FILE} is not on {base}): the kit's "
                f'{len(KIT_SHAPES)} shape rules ran on the added lines in their place\n'
                f"secret check ok (kit shape rules): no secret-shaped text on {read} added lines")
    env = dict(os.environ, PATH=NODE_BIN + ':' + os.environ.get('PATH', ''))
    r = sp.run(['node', os.path.join(HERE, 'secret_check.mjs'), wt, base, head], capture_output=True, text=True, env=env)
    out = (r.stdout + r.stderr).strip()
    if r.returncode == 5:
        raise GateError('SECRET-SHAPED test values on added lines (gate 8):\n' + out)
    if r.returncode != 0:
        raise GateError(f'secret check could not run (rc={r.returncode}); refusing:\n' + out)
    return out


# ---------- user stories (gate 9) and AC numbering (gate 7) ----------

STORY_RE = re.compile(r'^###\s+(US-\d+[a-z]?)\b')
AC_RE = re.compile(r'^\s*[-*]\s+\**(AC\d+[a-z]?)\b')


def parse_stories(md):
    """{story: [(label, line), ...]} in file order."""
    out, cur = {}, None
    for line in md.splitlines():
        m = STORY_RE.match(line)
        if m:
            cur = m.group(1); out.setdefault(cur, [])
            continue
        if line.startswith('## ') or line.startswith('# '):
            cur = None
            continue
        a = AC_RE.match(line)
        if a and cur:
            out[cur].append((a.group(1), line.rstrip()))
    return out


def dropped_stories(base_md, head_md):
    b, h = parse_stories(base_md), parse_stories(head_md)
    return sorted(set(b) - set(h))


def ac_collisions(mergebase_md, main_md, head_md):
    """AC labels this branch introduces that collide. A label already in the merge base with no more lines in the head
    than there is an amendment (allowed; main itself carries some duplicate labels). A label the branch adds lines
    for collides when the head then holds more lines with it than the merge base did, or when main uses it for
    another criterion. [(story, label, why)]"""
    mb, mn, hd = parse_stories(mergebase_md), parse_stories(main_md), parse_stories(head_md)
    out = []
    for story, rows in hd.items():
        old = {}
        for l, t in mb.get(story, []):
            old.setdefault(l, []).append(t)
        main_rows = {}
        for l, t in mn.get(story, []):
            main_rows.setdefault(l, set()).add(t)
        seen = {}
        for l, t in rows:
            seen.setdefault(l, []).append(t)
        for l, texts in seen.items():
            if l in old:
                if len(texts) > len(old[l]):
                    out.append((story, l, f'a new line reuses {l}, which the base already has; take the next free number on main'))
                continue
            if len(texts) > 1:
                out.append((story, l, f'{len(texts)} lines in the head carry {l}'))
            elif l in main_rows and texts[0] not in main_rows[l]:
                out.append((story, l, f'main already uses {story} {l} for another criterion; take the next free number on main'))
    return out


def blob(wt, rev, path):
    """Blob id of path at rev, None when absent."""
    r = sp.run(['git', 'rev-parse', '--verify', '-q', f'{rev}:{path}'], cwd=wt, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def git_show(wt, rev, path):
    import netloc   # GIT_READ (imported here, as in kit_shape_hits)
    r = sp.run([*netloc.GIT_READ, 'show', f'{rev}:{path}'], cwd=wt, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ''


def story_checks(wt, head, base=None, since=None):
    """Gate 9 + gate 7 on the head. `since`: for a returned PR, the GitHub head we push over; the HTML at the head must
    equal its copy there (left alone) or main's (absent, after a clean merge of main). For a new PR it must equal the
    merge base's or main's, i.e. never appear in the diff. Then: no story of the merge base dropped; no new AC label
    that main already uses for another criterion or that appears twice."""
    base = base or BASE_REF
    if NO_STORY:
        raise GateError('story_checks called with STORY_FILE=none: the caller prints the N/A line and does not call it')
    mbase = run(['git', 'merge-base', base, head], wt)
    h, m = blob(wt, head, HTML), blob(wt, base, HTML)
    if since:
        # left as it was, or gone exactly as on main (a clean merge of main deletes an unmodified copy); never edited
        if h not in (blob(wt, since, HTML), m):
            raise GateError(f'{HTML} edited or regenerated since {since[:12]}: leave it as it was (gate 9)')
    elif h not in (blob(wt, mbase, HTML), m):
        raise GateError(f'{HTML} is in the diff: it is untracked on main; never commit it (gate 9)')
    head_md, mb_md, main_md = git_show(wt, head, MD), git_show(wt, mbase, MD), git_show(wt, base, MD)
    if not head_md:
        raise GateError(f'{MD} missing at head')
    gone = dropped_stories(mb_md, head_md)
    if gone:
        raise GateError(f'{MD} drops stories its base defines: {gone} (CI refuses this)')
    col = ac_collisions(mb_md, main_md, head_md)
    if col:
        raise GateError('AC number collision (gate 7): ' + '; '.join(f'{s} {l}: {w}' for s, l, w in col))
    return mbase


def no_suite_claim(text, what):
    bad = [l.strip() for l in text.splitlines() if NO_SUITE_CLAIM.search(l)]
    if bad:
        raise GateError(f'{what} still mentions the local full suite (no longer a gate; the maintainer\'s CI runs on the push, '
                        f'and publisher/new_pr.py --ci records its result): {bad[0][:120]!r}')


# ---------- text that must never be posted (v0.9; process.md rules 8 and 11) ----------
# Checked by prepost_check.py over the PR title, the PR body and every commit message of the branch.
# Narrow on purpose: a bare "H2" is ordinary text (a heading level, a version), so only the SOURCE.md line shape
# "Harm: H0" to "Harm: H3" and the two words together are refused. Replayed over the maintainer's history before it
# was allowed to block (GATES.md).
HARM_LINE = re.compile(r'(?<![A-Za-z])harm:[ \t]{0,3}H[0-3](?![0-9A-Za-z])', re.I)
HARM_WORDS = re.compile(r'(?<![A-Za-z])harm[ \t]{1,3}class(?![A-Za-z])', re.I)


def verdict_lines(text):
    """Lines that start with 'VERDICT:' after optional whitespace or '>' quote markers. The maintainer's auto-ship
    workflow reacts to such a line in a comment, so the loop posts none anywhere. Plain string work, no regex."""
    return [l.strip() for l in text.splitlines() if l.lstrip(' \t>').startswith('VERDICT:')]


def harm_class_hits(text):
    """The loop's private harm class in text: 'Harm: H0'..'Harm: H3' or the words 'harm class', any letter case.
    The words are looked for with line breaks folded to spaces, so a wrapped line does not hide them."""
    hits = [m.group(0) for m in HARM_LINE.finditer(text)]
    hits += [m.group(0) for m in HARM_WORDS.finditer(' '.join(text.split()))]
    return hits


# ---------- an AI tool's trailer in a commit message (2026-12-02) ----------
# Checked by prepost_check.py over every commit message of the branch. An agent runtime adds such lines by default,
# and a repository's own rules can forbid them: in the third dry run one fix was blocked on a co-author line the
# runtime added, and removing it meant rewriting a commit three checkers had read. Line scans and word lists only,
# no regex. Not yet replayed on the maintainer's history, so it warns unless AI_TRAILER_CHECK=block (GATES.md).
AI_TOOL_WORDS = frozenset(('claude', 'anthropic', 'copilot', 'openai', 'codex', 'cursor', 'cursoragent', 'gemini',
                           'devin', 'aider', 'codeium', 'windsurf'))
AI_ALSO_A_PERSON = frozenset(('claude', 'devin', 'gemini'))    # tool names that are also first names
AI_SIGNAL_WORDS = frozenset(('opus', 'sonnet', 'haiku', 'fable', 'code', 'ai', 'bot', 'agent', 'assistant'))


def _plain_words(text):
    """The lower-case runs of letters and digits in text, in order."""
    out, cur = [], []
    for ch in text.lower():
        if ch.isalnum():
            cur.append(ch)
        elif cur:
            out.append(''.join(cur))
            cur = []
    if cur:
        out.append(''.join(cur))
    return out


def _names_ai_tool(words):
    return any(w in AI_TOOL_WORDS or 'gpt' in w for w in words)


def _co_author_is_ai(rest):
    """True when the value of a Co-Authored-By line names an AI tool. A person whose first name is also a tool's name
    ('Claude Monet <m@example.org>') is not one: a name of two or more words that starts with such a name, with no
    other tool word and no word such as 'opus', 'code', 'bot' or 'agent' anywhere on the line."""
    words = _plain_words(rest)
    if not _names_ai_tool(words):
        return False
    name = _plain_words(rest.split('<', 1)[0])
    tools = {w for w in words if w in AI_TOOL_WORDS or 'gpt' in w}
    person = (len(name) >= 2 and name[0] in AI_ALSO_A_PERSON and tools == {name[0]}
              and not AI_SIGNAL_WORDS.intersection(words))
    return not person


def ai_trailer_hits(text):
    """The lines of a commit message that are an AI tool's trailer: 'Co-Authored-By:' naming an AI tool, a
    'Claude-Session:' line, and a line that starts 'Generated with' or 'Generated by' (after any symbols) and names
    an AI tool. Any letter case; '>' quote marks and list marks in front are skipped."""
    hits = []
    for line in text.splitlines():
        s = line.strip().lstrip('>*- \t')
        low = s.lower()
        if low.startswith('co-authored-by:'):
            if _co_author_is_ai(s[len('co-authored-by:'):]):
                hits.append(s)
        elif low.startswith('claude-session:'):
            hits.append(s)
        else:
            for start in ('generated with', 'generated by'):
                i = low.find(start)
                if i != -1 and not any(c.isalnum() for c in low[:i]) and _names_ai_tool(_plain_words(low[i:])):
                    hits.append(s)
                    break
    return hits


# ---------- CI gate (gate 11) ----------
# 2026-11-04b (Austin: respond to CI failures quickly, so repairs can start):
# shard completeness (every job of ci.yml at upstream/main, each `success`), CI-INCOMPLETE.md after the timeout,
# flaky-vs-real triage of a red head (failing vitest files re-run locally 3x at the exact head), CI-FLAKY.md.

REPO = os.path.join(ROOT, 'repo')
CI_YML = '.github/workflows/ci.yml'
# Fallback when ci.yml at upstream/main cannot be read or parsed: the 2026-11-04 layout (US-64 AC12).
FALLBACK_CI_JOBS = ('checks',) + tuple(f'unit ({k})' for k in range(1, 7)) + ('test',)
FALLBACK_AGGREGATE = 'test'
INFRA = {'cancelled', 'timed_out', 'startup_failure', 'stale'}
FLAKY_RUNS = 3
TRIAGE_MAX_FILES = 6
RERUN_TIMEOUT_S = 10 * 60


def _latest(items, key, order):
    best = {}
    for it in items:
        k = key(it)
        if k not in best or order(it) > order(best[k]):
            best[k] = it
    return list(best.values())


def parse_ci_jobs(text):
    """(check-run names of every job, aggregate job name) for a workflow file, matrix jobs expanded the way GitHub
    names them (`unit (1)`). The aggregate is the job that needs every other job. None when the file is not in a
    shape this small reader trusts (multi-dimension or include/exclude matrix, expressions in names)."""
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if re.match(r'^jobs:\s*(#.*)?$', l)), None)
    if start is None:
        return None
    jobs, cur = [], None
    for l in lines[start + 1:]:
        if not l.strip() or l.lstrip().startswith('#'):
            continue
        if not l.startswith(' '):
            break
        m = re.match(r'^  ([A-Za-z0-9_-]+):\s*(#.*)?$', l)
        if m:
            cur = dict(key=m.group(1), name=None, needs=[], matrix=None, body=[])
            jobs.append(cur)
        elif cur is not None:
            cur['body'].append(l)
    if not jobs:
        return None
    for j in jobs:
        body = j['body']
        for i, l in enumerate(body):
            m = re.match(r'^    name:(.*)$', l)
            if m and m.group(1).strip():
                if '${{' in m.group(1):
                    return None
                j['name'] = m.group(1).strip().strip('\'"')
            m = re.match(r'^    needs:(.*)$', l)
            if m:
                v = m.group(1).strip()
                if v.startswith('['):
                    j['needs'] = [x.strip().strip('\'"') for x in v.strip('[]').split(',') if x.strip()]
                elif v:
                    j['needs'] = [v.strip('\'"')]
                else:
                    for x in body[i + 1:]:
                        mm = re.match(r'^      -\s*(\S+)', x)
                        if not mm:
                            break
                        j['needs'].append(mm.group(1).strip('\'"'))
            if re.match(r'^      matrix:\s*$', l):
                # One literal dimension (`shard: [1..6]`) names the jobs to count. A dimension whose values come
                # from an expression (`tz: ${{ fromJSON(...) }}`, which differs by event) becomes `*` in the name,
                # so `unit (1, *)` stands for whichever zones this run used (classify_ci matches it).
                dims = []
                for x in body[i + 1:]:
                    if not x.startswith('        '):
                        break
                    mm = re.match(r'^        ([A-Za-z0-9_-]+):\s*\[(.*)\]\s*$', x)
                    if mm:
                        dims.append([v.strip().strip('\'"') for v in mm.group(2).split(',') if v.strip()])
                    elif re.match(r'^        ([A-Za-z0-9_-]+):\s*\$\{\{.*\}\}\s*$', x):
                        dims.append(None)
                    else:
                        return None
                literal = [d for d in dims if d is not None]
                if len(literal) != 1 or not literal[0]:
                    return None
                j['matrix'] = [', '.join(v if d is not None else '*' for d in dims) for v in literal[0]]
    keys = {j['key'] for j in jobs}

    def after(key):
        """Keys of the jobs that need `key`, directly or through another job (they run after it)."""
        found, grew = set(), True
        while grew:
            grew = False
            for j in jobs:
                if j['key'] not in found and j['key'] != key and (key in j['needs'] or found & set(j['needs'])):
                    found.add(j['key'])
                    grew = True
        return found

    # The aggregate needs every job except itself and the jobs that run after it (2026-12-01: ci.yml gained a
    # `flake-watch` job that needs `test`; the old rule "needs every other job" then found no aggregate and the
    # caller fell back to a job list from 2026-11-04 whose names no longer exist). Jobs after the aggregate are
    # not required: on a pull request they are skipped, and a skipped required job reads as incomplete.
    # A failed late job still turns the head red: classify_ci reads every check run for failures, required or not.
    agg = [j for j in jobs if len(jobs) > 1 and j['needs'] and set(j['needs']) >= keys - {j['key']} - after(j['key'])]
    late = after(agg[-1]['key']) if agg else set()
    names = []
    for j in jobs:
        if j['key'] in late:
            continue
        base = j['name'] or j['key']
        names += [f'{base} ({v})' for v in j['matrix']] if j['matrix'] else [base]
    return names, ((agg[-1]['name'] or agg[-1]['key']) if agg else None)


def ci_required_jobs(repo=REPO, ref=None):
    """(names, aggregate, source): every job of ci.yml at upstream/main (what a PR's CI run uses unless the PR edits
    ci.yml); the 2026-11-04 fallback (checks, unit (1..6), test) when it cannot be read or parsed."""
    ref = ref or BASE_REF
    try:
        import netloc   # GIT_READ (imported here, as in kit_shape_hits)
        r = sp.run([*netloc.GIT_READ, 'show', f'{ref}:{CI_YML}'], cwd=repo, capture_output=True, text=True, timeout=20)
        got = parse_ci_jobs(r.stdout) if r.returncode == 0 else None
    except (OSError, sp.TimeoutExpired):
        got = None
    if got and got[1]:
        return list(got[0]), got[1], f'{ref}:{CI_YML}'
    return list(FALLBACK_CI_JOBS), FALLBACK_AGGREGATE, 'fallback'


def classify_ci(check_runs, workflow_runs, statuses=(), required=REQUIRED_WORKFLOWS, required_jobs=FALLBACK_CI_JOBS):
    """('green'|'red'|'pending'|'blocked'|'incomplete', detail). Re-runs: the newest check run per name and the
    newest workflow run per (name, event) count. Red as soon as anything finished badly. Green only when every
    workflow run and check run finished success/skipped/neutral, the required workflows have runs, no status is
    pending/failed, AND every required CI job (all unit shards + the aggregate, from ci.yml) is present among the CI
    workflow's check runs with conclusion `success`. A required job missing or still running = pending; finished
    but skipped/neutral = incomplete (it will not change without a re-run)."""
    crs = _latest(check_runs, lambda c: c.get('name'), lambda c: (c.get('started_at') or '', c.get('id') or 0))
    wrs = _latest(workflow_runs, lambda w: (w.get('name'), w.get('event')), lambda w: (w.get('run_attempt') or 0, w.get('id') or 0))
    sts = _latest(list(statuses), lambda s: s.get('context'), lambda s: (s.get('updated_at') or '', s.get('id') or 0))
    ci_wrs = [w for w in wrs if w.get('name') in required]
    base = {'ci_attempt': max([w.get('run_attempt') or 1 for w in ci_wrs] or [0]),
            'ci_created_at': max([w.get('created_at') or '' for w in ci_wrs] or ['']) or None}
    if any('action_required' in (x.get('status'), x.get('conclusion')) for x in crs + wrs):
        return 'blocked', dict(base, why='a workflow waits for maintainer approval (action_required)',
                               runs=[x.get('name') for x in crs + wrs if 'action_required' in (x.get('status'), x.get('conclusion'))])
    failed = [{'name': c.get('name'), 'conclusion': c.get('conclusion'), 'id': c.get('id'),
               'url': c.get('html_url') or c.get('details_url'), 'output': (c.get('output') or {}).get('summary') or (c.get('output') or {}).get('title') or ''}
              for c in crs if c.get('status') == 'completed' and c.get('conclusion') not in GREEN]
    failed += [{'name': f"workflow {w.get('name')}", 'conclusion': w.get('conclusion'), 'id': None, 'url': w.get('html_url'), 'output': ''}
               for w in wrs if w.get('status') == 'completed' and w.get('conclusion') not in GREEN]
    failed += [{'name': f"status {s.get('context')}", 'conclusion': s.get('state'), 'id': None, 'url': s.get('target_url'), 'output': s.get('description') or ''}
               for s in sts if s.get('state') in ('failure', 'error')]
    if failed:
        return 'red', dict(base, failed=failed)
    names = {w.get('name') for w in wrs}
    missing = [n for n in required if n not in names]
    pending = [c.get('name') for c in crs if c.get('status') != 'completed']
    pending += [f"workflow {w.get('name')}" for w in wrs if w.get('status') != 'completed']
    pending += [f"status {s.get('context')}" for s in sts if s.get('state') == 'pending']
    # shard completeness: required jobs among the CI workflow's own check runs (same check suite when known)
    suites = {w.get('check_suite_id') for w in ci_wrs if w.get('check_suite_id')}
    mine = [c for c in check_runs if not suites or (c.get('check_suite') or {}).get('id') in (None, *suites)]
    by_name = {c.get('name'): c for c in _latest(mine, lambda c: c.get('name'), lambda c: (c.get('started_at') or '', c.get('id') or 0))}
    req = list(required_jobs or ())

    def runs_for(n):  # a `*` (from parse_ci_jobs) stands for one matrix value: no comma or bracket inside it
        if '*' not in n:
            return [by_name[n]] if n in by_name else []
        p = re.compile('^' + re.escape(n).replace(r'\*', r'[^,()]+') + '$')
        return [c for k, c in by_name.items() if p.match(k or '')]
    missing_jobs = [n for n in req if not runs_for(n)]
    running = [n for n in req if any(c.get('status') != 'completed' for c in runs_for(n))]
    not_success = [f"{c.get('name')}={c.get('conclusion')}" for n in req for c in runs_for(n)
                   if c.get('status') == 'completed' and c.get('conclusion') != 'success']
    if missing or pending or not crs or missing_jobs or running:
        return 'pending', dict(base, missing_workflows=missing, missing_jobs=missing_jobs, pending=pending, check_runs=len(crs))
    if not_success:
        return 'incomplete', dict(base, not_success=not_success, missing_jobs=[],
                                  why='a required CI job finished without success (skipped or neutral is not a pass)')
    return 'green', dict(base, check_runs=sorted(f"{c.get('name')}={c.get('conclusion')}" for c in crs),
                         workflows=sorted(f"{w.get('name')}={w.get('conclusion')}" for w in wrs), required_jobs=req)


def fetch_ci(sha, tries=3, timeout=None):
    crs, page = [], 1
    while True:
        d = gh_json(['api', f'repos/{UP}/commits/{sha}/check-runs?per_page=100&page={page}'], tries, timeout)
        crs += d.get('check_runs', [])
        if len(crs) >= d.get('total_count', 0) or not d.get('check_runs'):
            break
        page += 1
    wrs = gh_json(['api', f'repos/{UP}/actions/runs?head_sha={sha}&per_page=100'], tries, timeout).get('workflow_runs', [])
    st = gh_json(['api', f'repos/{UP}/commits/{sha}/status'], tries, timeout)
    return crs, wrs, (st or {}).get('statuses', [])


ANSI = re.compile(r'\x1b\[[0-9;]*[A-Za-z]')
TS = re.compile(r'^\ufeff?\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z ?')
TEST_FILE = r'[\w./@+-]+\.(?:test|spec)\.[cm]?[jt]sx?'

# ---------- secret masking for anything copied out of a CI log ----------
_SECRET_RES = [
    re.compile(r'gh[pousr]_[A-Za-z0-9]{20,}'),
    re.compile(r'github_pat_[A-Za-z0-9_]{20,}'),
    re.compile(r'sk-(?:ant-|proj-)?[A-Za-z0-9_-]{16,}'),
    re.compile(r'(?:AKIA|ASIA)[0-9A-Z]{16}'),
    re.compile(r'xox[abprs]-[A-Za-z0-9-]{10,}'),
    re.compile(r'eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}'),
    re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)'),
]
# A key: a secret key word (token, password, api_key, ...), alone or as the last part of a name joined by _ or -
# (GITHUB_TOKEN, DB_PASSWORD, x-api-key), not followed by a letter, digit, _ or -. Then the value: after : or = an auth
# scheme word (Authorization: Basic ...) is part of the key; a quoted value runs to its closing quote or the end of the
# line, spaces included; an unquoted value runs to a space, quote, comma, semicolon or ) and has no shortest length.
# A key word standing where the value would be is not a value ("a bearer token is required").
_KEY_WORD = r'(?:bearer|token|secret|password|passwd|api[_-]?key|access[_-]?key|authorization|client[_-]?secret)'
_SECRET_KV = re.compile(
    r'(?i)(?<![A-Za-z0-9_-])(?P<key>[_-]*(?:[A-Za-z0-9]+[_-]+)*(?P<word>' + _KEY_WORD + r')(?![A-Za-z0-9_-])["\']?\s*'
    r'(?:(?P<sep>[:=])\s*(?:(?:bearer|basic|digest|token)[^\S\n]+)?)?)'
    r'(?:(?<=[\s:=])(?P<q>["\'])(?P<qval>(?:\\.|(?!(?P=q))[^\\\n])+)(?:(?P<close>(?P=q))|(?=\n|\Z))'
    r'|(?!' + _KEY_WORD + r'(?![A-Za-z0-9_-]))(?P<val>[^\s"\',;)]+))')
_LONG = re.compile(r'(?<![A-Za-z0-9+/=_])[A-Za-z0-9+=_]{32,}(?![A-Za-z0-9+/=_])')
# Words that stand in for a value in ordinary error or settings text ("token: required", "password: none").
_PLACEHOLDER = re.compile(r'(?i)required|undefined|missing|optional|redacted|placeholder|unconfigured|configured|'
                          r'incorrect|invalid|mismatch|malformed|unauthorized|forbidden|rejected|truncated|unchanged|'
                          r'disabled|provided|supplied|unknown|unavailable|expected|none|null|nil|empty|unset|set|'
                          r'true|false')


def _kv_value(m):
    """The value after a key (_SECRET_KV) is masked unless it is already masked or one placeholder word (_PLACEHOLDER).
    When only spaces (or the key name's closing quote) stand between the key and an unquoted value, and the key word is
    not bearer, one lower-case word, a commit sha (7 to 40 hex) or a value with no letter or digit also stays, as prose.
    After : or =, a quoted value, a sha-shaped value is masked: an API key can be hex.
    2026-12-04 (self-run R20261204-2 D-42 and its review repair)."""
    key, quoted = m.group('key'), m.group('q') is not None
    val = m.group('qval') if quoted else m.group('val')
    if re.fullmatch(r'\*+', val) or _PLACEHOLDER.fullmatch(val):
        keep = True
    elif quoted or m.group('sep') or m.group('word').lower() == 'bearer':
        keep = False
    else:
        keep = bool(re.fullmatch(r'[a-z]+|[0-9a-f]{7,40}|[^A-Za-z0-9]+', val))
    if not quoted:
        return key + (val if keep else '***')
    return key + m.group('q') + (val if keep else '***') + (m.group('close') or '')


def mask_secrets(text):
    """Mask token-shaped strings (GitHub/OpenAI/AWS/Slack tokens, JWTs, private keys, key=value secrets, long mixed-case
    random strings). Plain hex (commit shas) and ordinary words stay; a value after a secret key (_SECRET_KV) is masked
    unless it is one of the few forms _kv_value keeps."""
    if not text:
        return text or ''
    for rx in _SECRET_RES:
        text = rx.sub('***', text)
    text = _SECRET_KV.sub(_kv_value, text)

    def long_one(m):
        s = m.group(0)
        if re.fullmatch(r'[0-9a-fA-F]+', s) or not (re.search(r'[a-z]', s) and re.search(r'[A-Z]', s) and re.search(r'\d', s)):
            return s
        return '***'
    return _LONG.sub(long_one, text)


def masked_value(v):
    """v with every string in it masked (mask_secrets), through dicts and lists: a CI detail is masked field by field
    before it is turned into JSON and cut, so each value is masked whole and as written (self-run R20261204-3 D-32)."""
    if isinstance(v, str):
        return mask_secrets(v)
    if isinstance(v, dict):
        return {k: masked_value(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [masked_value(x) for x in v]
    return v


def clean_log(text):
    return [TS.sub('', ANSI.sub('', l)) for l in (text or '').splitlines()]


def parse_vitest_failures(text):
    """[(file, test)] from a vitest run in a GitHub job log (timestamp-prefixed), in log order, deduped. Reads the
    `FAIL  file > suite > test` lines, `FAIL  file [ file ]` (suite failed to load) and `::error file=...,title=...`
    annotations. test is '(suite failed to load)' for a suite failure, '' when only the file is known."""
    out = []
    for l in clean_log(text):
        m = re.match(rf'^\s*FAIL\s+({TEST_FILE})\s+\[\s*({TEST_FILE})\s*\]', l)
        if m:
            out.append((m.group(1), '(suite failed to load)')); continue
        m = re.match(rf'^\s*FAIL\s+({TEST_FILE})\s+>\s+(.+?)\s*$', l)
        if m:
            out.append((m.group(1), m.group(2))); continue
        m = re.match(rf'^\s*FAIL\s+({TEST_FILE})\s*$', l)
        if m:
            out.append((m.group(1), '')); continue
        m = re.match(r'^(?:##\[error\]|::error )\s*file=(?P<file>[^,]+),title=(?P<title>.*?),line=\d+,(?:col|column)=\d+::', l)
        if m:
            parts = m.group('title').split(' > ')
            if re.fullmatch(TEST_FILE, parts[0]):
                out.append((parts[0], ' > '.join(parts[1:])))
    seen, res = set(), []
    for f, t in out:
        if (f, t) not in seen:
            seen.add((f, t)); res.append((f, t))
    named = {f for f, t in res if t}
    return [(f, t) for f, t in res if t or f not in named]


def masked_log_lines(text):
    """The cleaned log, masked whole and then split into lines: an excerpt cut from these lines never holds a part of
    a secret whose start or end it leaves out (self-run R20261204-3 D-31)."""
    return mask_secrets('\n'.join(clean_log(text))).split('\n')


def failing_step_excerpt(text, lines=40):
    """The failing step's log: from its `##[group]Run ...` line to the first `##[error]` (+2), cut from the masked
    log (masked_log_lines)."""
    ls = masked_log_lines(text)
    err = next((i for i, l in enumerate(ls) if l.startswith('##[error]')), None)
    if err is None:
        pick = ls[-lines:]
    else:
        start = max([i for i in range(err) if ls[i].startswith('##[group]Run')] or [max(0, err - lines)])
        pick = ls[start: err + 3]
        if len(pick) > lines:
            pick = pick[:8] + ['...'] + pick[-(lines - 9):]
    return '\n'.join(pick)[-4000:]


def test_excerpt(text, lines=60):
    """vitest's own failure report (Failed Suites/Tests through the Test Files summary), cut from the masked log."""
    ls = masked_log_lines(text)
    st = next((i for i, l in enumerate(ls) if re.search(r'Failed (Tests|Suites) \d+', l)), None)
    if st is None:
        return failing_step_excerpt(text, lines)
    en = next((i for i in range(st, len(ls)) if re.match(r'^\s*Tests\s+\d+', ls[i])), min(len(ls) - 1, st + lines))
    pick = ls[st: en + 1]
    if len(pick) > lines:
        pick = pick[:lines - 3] + ['...'] + pick[-2:]
    return '\n'.join(pick)[-4000:]


def log_excerpt(job_id, lines=30, text=None):
    if text is None:
        text = job_log(job_id)
    if not text:
        return ''
    if parse_vitest_failures(text):
        return test_excerpt(text)
    return failing_step_excerpt(text, max(lines, 40))


def job_log(job_id, timeout=60):
    if NO_FETCH:      # no gh under NO_FETCH=1: no log is read, and the caller gets the same '' as for a failed read
        return ''
    try:
        r = sp.run(['gh', 'api', f'repos/{UP}/actions/jobs/{job_id}/logs'], capture_output=True, text=True, timeout=timeout)
    except (OSError, sp.TimeoutExpired):
        return ''
    return r.stdout if r.returncode == 0 else ''


def job_info(job_id, timeout=30):
    """{'name', 'conclusion', 'failed_steps'} from the jobs API (an Actions check run id is its job id)."""
    j = gh_json(['api', f'repos/{UP}/actions/jobs/{job_id}'], 2, timeout)
    return dict(name=j.get('name'), conclusion=j.get('conclusion'),
                failed_steps=[s.get('name') for s in j.get('steps') or [] if s.get('conclusion') in ('failure', 'timed_out', 'cancelled')])


def wait_ci(sha, timeout_s=CI_TIMEOUT_S, poll_s=CI_POLL_S, fetch=fetch_ci, sleep=time.sleep, now=time.time, required_jobs=None):
    """Poll until not pending or timeout. Returns (verdict, detail); verdict 'pending' means timed out."""
    if required_jobs is None:
        required_jobs = ci_required_jobs()[0]
    t0 = now()
    while True:
        verdict, detail = classify_ci(*fetch(sha), required_jobs=required_jobs)
        if verdict != 'pending' or now() - t0 >= timeout_s:
            return verdict, detail
        sleep(poll_s)


# ---------- flaky-vs-real triage of a red head ----------

def triage_plan(failed, logs, infos=None, aggregate=FALLBACK_AGGREGATE):
    """Sort the failures of a red head. failed: classify_ci detail['failed']; logs: {job id: log text}; infos: {job id:
    job_info()}. The aggregate job only reports the others, so it counts only when nothing else failed; the CI
    workflow's own 'workflow CI' row likewise. Returns {'tests': [(job, file, test)], 'files': [..],
    'non_test': [{job, conclusion, step, excerpt}], 'excerpts': {job: text}}."""
    infos = infos or {}
    jobs = [f for f in failed if not str(f.get('name', '')).startswith('workflow ')] or list(failed)
    if len(jobs) > 1:
        jobs = [f for f in jobs if f.get('name') != aggregate] or jobs
    tests, non_test, excerpts = [], [], {}
    for f in jobs:
        name, log = f.get('name'), logs.get(f.get('id')) or ''
        steps = (infos.get(f.get('id')) or {}).get('failed_steps') or []
        fails = parse_vitest_failures(log)
        test_job = bool(re.match(r'^unit \(', str(name))) or any(re.search(r'test:all|vitest|npm (run )?test', s or '') for s in steps)
        if test_job and fails and f.get('conclusion') == 'failure':
            tests += [(name, fl, t) for fl, t in fails]
            excerpts[name] = test_excerpt(log)
        else:
            why = f.get('conclusion') or '?'
            ex = failing_step_excerpt(log) if log else mask_secrets(f.get('output') or '(no log text)')
            non_test.append(dict(job=name, conclusion=why, step=', '.join(s for s in steps if s) or '?', excerpt=ex))
            excerpts[name] = ex
    files = []
    for _, fl, _ in tests:
        if fl not in files:
            files.append(fl)
    return dict(tests=tests, files=files, non_test=non_test, excerpts=excerpts)


def triage_decision(plan, reruns, prior_flaky_files=()):
    """(kind, reasons). reruns: {file: [passed bool, ...]} (FLAKY_RUNS each). Non-test failure -> real. Test failures:
    any file failing every local run -> real; every file passing every run -> flaky; otherwise flaky-suspect (treated
    as real). A file already called flaky on an earlier CI attempt of this head that fails CI again -> flaky-suspect."""
    why = []
    if plan['non_test']:
        why += [f"non-test failure: {n['job']} ({n['conclusion']}), step {n['step']}" for n in plan['non_test']]
        return 'real', why
    if not plan['files']:
        return 'real', ['no failing test file could be read from the CI log']
    if len(plan['files']) > TRIAGE_MAX_FILES:
        return 'real', [f"{len(plan['files'])} test files failed (more than {TRIAGE_MAX_FILES}); not re-run locally"]
    outcome = {}
    for fl in plan['files']:
        rs = reruns.get(fl) or []
        if len(rs) < FLAKY_RUNS:
            return 'real', [f'{fl}: only {len(rs)} local runs recorded (needs {FLAKY_RUNS})']
        outcome[fl] = 'fail' if not any(rs) else 'pass' if all(rs) else 'mixed'
        why.append(f"{fl}: {sum(rs)}/{len(rs)} local runs passed")
    if 'fail' in outcome.values():
        return 'real', why
    if 'mixed' in outcome.values():
        return 'flaky-suspect', why + ['mixed local results: treated as real']
    again = sorted(set(prior_flaky_files) & set(plan['files']))
    if again:
        return 'flaky-suspect', why + [f'failed CI again after an earlier flaky call on this head: {again}; treated as real']
    return 'flaky', why


def rerun_file(wt, f, runs=FLAKY_RUNS, timeout=RERUN_TIMEOUT_S, logdir=None):
    """Run ONE test file `runs` times at the worktree's HEAD (TZ=UTC, CI's Node 22, --maxWorkers=1). Never runs an
    empty list (that would be the full suite). Returns [passed, ...]."""
    if not f or not re.fullmatch(TEST_FILE, f) or not os.path.isfile(os.path.join(wt, f)):
        raise GateError(f'refusing to re-run {f!r}: not a test file at this head (an empty list would run the full suite)')
    env = dict(os.environ, PATH=suite_path('/opt/homebrew/opt/openssl@3/bin'), TZ='UTC', CI='1')
    env.pop('GITHUB_ACTIONS', None)
    res = []
    for k in range(runs):
        try:
            r = sp.run(['node', 'node_modules/vitest/vitest.mjs', 'run', f, '--maxWorkers=1'], cwd=wt, env=env,
                       capture_output=True, text=True, timeout=timeout)
            out, ok = r.stdout + r.stderr, r.returncode == 0
        except sp.TimeoutExpired as e:
            out, ok = f'TIMED OUT after {timeout}s\n' + str(e.stdout or ''), False
        clean = '\n'.join(clean_log(out))
        ok = ok and bool(re.search(r'Test Files\s+\d+ passed', clean)) and not re.search(r'Test Files\s+\d+ failed', clean)
        if logdir:
            os.makedirs(logdir, exist_ok=True)
            open(os.path.join(logdir, f"{os.path.basename(f)}.run{k + 1}.log"), 'w').write(mask_secrets(clean))
        res.append(ok)
    return res


def ci_red_md(sha, detail, excerpts, kind='untriaged', attempt=None, triage=None):
    out = [f'CI RED at {sha}', f'HEAD: {sha}', f'KIND: {kind}', f"ATTEMPT: {attempt or detail.get('ci_attempt') or 1}", '', 'Failing jobs:']
    for f in detail['failed']:
        out.append(f"- {f['name']}: {f['conclusion']} {f.get('url') or ''}".rstrip())
    if triage:
        out += ['', '## Triage'] + [mask_secrets(f'- {w}') for w in triage.get('why', [])]
        for job, fl, t in triage.get('tests', []):
            out.append(mask_secrets(f"- failing test: {job}: {fl}{' > ' + t if t else ''}"))
        if kind == 'flaky-suspect':
            out.append('- flaky-suspect is treated as real: repair, but say in comment.md that the failure was not stable locally.')
    for name, ex in excerpts:
        out += ['', f'## {name} (log excerpt)', '```', mask_secrets(ex).strip() or '(no log text)', '```']
    for f in detail['failed']:
        if f.get('output'):
            out += ['', f"## {f['name']} (check output)", mask_secrets(f['output'])[:1500]]
    if kind == 'untriaged':
        # 2026-12-05 (self-run R20261204-3 D-8): no script of this kit triages a red head (agents/coordinator-publish.md,
        # step 7), so the line sends the reader to the logs instead of naming a watcher the kit does not hold.
        out += ['', 'Next: triage by hand. No script in this kit triages a red head: read the log of each failed job '
                    'above and sort the red into flaky or real (agents/coordinator-publish.md, step 7).']
    else:
        out += ['', 'Next: this folder goes back to a repair fixer; push again only after repair + adversary + review.']
    return '\n'.join(out) + '\n'


def flaky_rerun_prefix(fl):
    """The start of a file's local re-run line in CI-FLAKY.md: the file name, masked. prior_flaky_files masks the
    current file names with it as well, so a name the mask changes still matches (self-run R20261204-3 D-32)."""
    return mask_secrets(f'- {fl}: ')


def prior_flaky_files(folder, sha, files):
    """The files in `files` that CI-FLAKY.md at sha already called flaky. Its re-run lines hold masked file names, so
    each current name is masked the same way (flaky_rerun_prefix) before it is compared; the raw names an earlier
    unmasked CI-FLAKY.md lists are read as well."""
    if ci_state_file_head(folder, 'CI-FLAKY.md') != sha:
        return []
    lines = open(os.path.join(folder, 'CI-FLAKY.md')).read().splitlines()
    raw = {x for x in (l.split(': ', 1)[1].split(' > ')[0] for l in lines if l.startswith('- ') and ': ' in l)
           if re.fullmatch(TEST_FILE, x)}
    reruns, inside = [], False
    for l in lines:
        if l.startswith('Local re-runs at '):
            inside = True
        elif inside and not l:
            break
        elif inside:
            reruns.append(l)
    return [fl for fl in files if fl in raw or any(l.startswith(flaky_rerun_prefix(fl)) for l in reruns)]


def ci_flaky_md(sha, pr, attempt, plan, reruns, wt_note, outbox_line):
    out = [f'CI FLAKY at {sha}', f'HEAD: {sha}', f'ATTEMPT: {attempt}', f'PR: #{pr}', '',
           'Failing in CI (job: file > test):']
    out += [mask_secrets(f"- {job}: {fl}{' > ' + t if t else ''}") for job, fl, t in plan['tests']]
    out += ['', f'Local re-runs at {sha} ({wt_note}; TZ=UTC, Node 22, --maxWorkers=1, one file at a time):']
    out += [flaky_rerun_prefix(fl) + ', '.join('pass' if x else 'fail' for x in reruns.get(fl, [])) for fl in plan['files']]
    for job, ex in plan['excerpts'].items():
        out += ['', f'## {job} (CI log excerpt)', '```', ex.strip() or '(no log text)', '```']
    out += ['', 'Verdict: flaky. Every failing file passed all 3 local runs at this exact head. Not a repair.',
            'Caveat: a file run alone passes; a failure that depends on the order of files inside a shard looks the same.',
            # 2026-12-06 (self-run R20261205-4 D-3): the kit writes no re-run request (agents/coordinator-publish.md,
            # step 7), so the line names no one to ask.
            "Next: a CI re-run. Outside contributors cannot re-run upstream workflows, and how a re-run is asked for is "
            "the owner's call each time (agents/coordinator-publish.md, step 7). Outbox line:", outbox_line]
    return '\n'.join(out) + '\n'


def flaky_outbox_line(pr, sha, attempt, plan):
    job, fl, t = plan['tests'][0]
    more = f' (+{len(plan["tests"]) - 1} more)' if len(plan['tests']) > 1 else ''
    t = mask_secrets(t)       # masked before it is cut, as every text copied out of a CI log
    name = (t[:100] + '...') if len(t) > 100 else t
    return mask_secrets(f'PR #{pr} CI flaky at head {sha} (attempt {attempt}): {job} {fl}{" > " + name if name else ""}{more} '
                        f'failed in CI and passed {FLAKY_RUNS}/{FLAKY_RUNS} local runs at that head; please re-run CI')


def _rm(folder, *names):
    for n in names:
        p = os.path.join(folder, n)
        if os.path.exists(p):
            os.remove(p)


def _read_field(folder, name, field):
    p = os.path.join(folder, name)
    if not os.path.exists(p):
        return None
    for l in open(p).read().splitlines()[:6]:
        if l.startswith(field + ':'):
            return l.split(':', 1)[1].strip()
    return None


def red_kind(folder, sha):
    """KIND of CI-RED.md at sha: 'untriaged' (also for files written before 2026-11-04b), 'real', 'flaky-suspect'."""
    if ci_state(folder, sha) != 'red':
        return None
    return _read_field(folder, 'CI-RED.md', 'KIND') or 'untriaged'


def recorded_attempt(folder, name):
    v = _read_field(folder, name, 'ATTEMPT')
    return int(v) if v and v.isdigit() else 1


def pending_since(pushed_at, detail):
    """Start of the wait: the push, or the newest CI run's creation when later (a re-run restarts the clock)."""
    import datetime
    t = pushed_at
    c = (detail or {}).get('ci_created_at')
    if c:
        try:
            ct = datetime.datetime.fromisoformat(c.replace('Z', '+00:00')).timestamp()
            t = max(t or 0, ct)
        except ValueError:
            pass
    return t


def ci_incomplete_md(sha, detail, waited_s=None):
    out = [f'CI INCOMPLETE at {sha}', f'HEAD: {sha}', f"ATTEMPT: {detail.get('ci_attempt') or 1}", '']
    for k in ('missing_workflows', 'missing_jobs', 'pending', 'not_success'):
        if detail.get(k):
            out.append(f'- {k}: {detail[k]}')
    if waited_s is not None:
        out.append(f'- waited {int(waited_s // 60)} min (timeout {CI_TIMEOUT_S // 60} min)')
    if detail.get('why'):
        out.append(f"- {detail['why']}")
    out += ['', 'Not green: CI did not produce every required job (all unit shards and the aggregate) with success.',
            "Outside contributors cannot re-run upstream workflows: how a re-run is asked for is the owner's call each "
            "time (agents/coordinator-publish.md, step 7). Or push again after repair."]
    return '\n'.join(out) + '\n'


def masked_failed(detail):
    """A copy of a red detail whose failed checks have every text field (name, url, output) masked: CI-RED.md and
    ci-red-detail.json are both written from it (self-run R20261204-3 D-32)."""
    return dict(detail, failed=[{k: mask_secrets(v) if isinstance(v, str) else v for k, v in f.items()}
                                for f in detail['failed']])


def write_ci_result(folder, sha, verdict, detail, ledger, outbox_line_for=None, excerpt=log_excerpt, pushed_at=None, now=time.time):
    """Write CI-GREEN / CI-RED.md (KIND: untriaged) / CI-BLOCKED.md / CI-INCOMPLETE.md / CI-PENDING for sha; append the
    ledger. pending past CI_TIMEOUT_S since the push (or since a later CI run started) becomes incomplete. A red that
    is already triaged at this sha for the same CI attempt is kept. A red's CI text is masked before it is written
    (masked_failed). Returns the verdict written."""
    import datetime
    at = datetime.datetime.now().isoformat(timespec='seconds')
    if verdict == 'pending' and pushed_at is not None:
        t0 = pending_since(pushed_at, detail)
        if now() - t0 >= CI_TIMEOUT_S:
            verdict = 'incomplete'
            detail = dict(detail, waited_s=int(now() - t0))
    if verdict == 'green':
        open(os.path.join(folder, 'CI-GREEN'), 'w').write(f'{sha}\n{json.dumps(detail)}\n')
        _rm(folder, 'CI-PENDING')
    elif verdict == 'red':
        att = detail.get('ci_attempt') or 1
        st = ci_state(folder, sha)
        kept = ((st == 'red' and red_kind(folder, sha) != 'untriaged' and recorded_attempt(folder, 'CI-RED.md') >= att) or
                (st == 'flaky' and recorded_attempt(folder, 'CI-FLAKY.md') >= att))
        if not kept:
            detail = masked_failed(detail)
            ex = [(f['name'], excerpt(f['id'])) for f in detail['failed'] if f.get('id')][:4]
            open(os.path.join(folder, 'CI-RED.md'), 'w').write(ci_red_md(sha, detail, ex))
            json.dump(dict(head=sha, detail=detail), open(os.path.join(folder, 'ci-red-detail.json'), 'w'))
        _rm(folder, 'CI-PENDING')
    elif verdict == 'blocked':
        open(os.path.join(folder, 'CI-BLOCKED.md'), 'w').write(f'CI BLOCKED at {sha}\nHEAD: {sha}\n\n{json.dumps(detail, indent=1)}\n'
                                                              'Not a test failure: a workflow needs maintainer approval. Human decision; no repair fixer.\n')
    elif verdict == 'incomplete':
        open(os.path.join(folder, 'CI-INCOMPLETE.md'), 'w').write(ci_incomplete_md(sha, detail, detail.get('waited_s')))
        _rm(folder, 'CI-PENDING')
    else:
        open(os.path.join(folder, 'CI-PENDING'), 'w').write(f'{sha}\n{at}\n{json.dumps(detail)}\n')
    open(ledger, 'a').write(json.dumps(dict(folder=os.path.basename(folder.rstrip('/')), head=sha, ci=verdict, at=at)) + '\n')
    return verdict


def triage_red(folder, sha, pr, outbox, wt, wt_note='PR worktree', fetch_log=job_log, fetch_info=job_info,
               rerun=rerun_file, aggregate=None):
    """Triage CI-RED.md at sha: fetch failing job logs, parse failing vitest files, re-run each locally FLAKY_RUNS times
    in `wt` (at sha), then rewrite CI-RED.md with KIND real|flaky-suspect or write CI-FLAKY.md (+ outbox line,
    CI-RED.md removed). Returns (kind, outbox line or None)."""
    red = open(os.path.join(folder, 'CI-RED.md')).read()
    attempt = recorded_attempt(folder, 'CI-RED.md')
    dj = os.path.join(folder, 'ci-red-detail.json')
    rec = json.load(open(dj)) if os.path.exists(dj) else {}
    if rec.get('head') == sha:
        failed = rec['detail']['failed']
    else:  # CI-RED.md written without the sidecar: read its 'Failing jobs' list
        failed = []
        for l in red.split('Failing jobs:', 1)[-1].splitlines()[1:]:
            if not l.startswith('- '):
                break
            m = re.match(r'^- (.+?): (\S+)(?: (\S+))?$', l)
            if m:
                url = m.group(3) or ''
                jid = re.search(r'/(?:runs|job)/(\d+)$', url)
                failed.append(dict(name=m.group(1), conclusion=m.group(2), url=url, output='',
                                   id=int(jid.group(1)) if jid and not m.group(1).startswith(('workflow ', 'status ')) else None))
    agg = aggregate or ci_required_jobs()[1]
    ids = [f['id'] for f in failed if f.get('id')]
    logs = {i: fetch_log(i) for i in ids}
    infos = {}
    for i in ids:
        try:
            infos[i] = fetch_info(i)
        except GateError:
            infos[i] = {}
    plan = triage_plan(failed, logs, infos, agg)
    reruns = {}
    if not plan['non_test'] and plan['files'] and len(plan['files']) <= TRIAGE_MAX_FILES:
        for fl in plan['files']:
            reruns[fl] = rerun(wt, fl, logdir=os.path.join(folder, 'ci-triage'))
    kind, why = triage_decision(plan, reruns, prior_flaky_files(folder, sha, plan['files']))
    why = why + [f'local re-runs in {wt_note}' if reruns else 'no local re-run']
    detail = dict(failed=failed, ci_attempt=attempt)
    if kind == 'flaky':
        line = flaky_outbox_line(pr, sha, attempt, plan)
        open(os.path.join(folder, 'CI-FLAKY.md'), 'w').write(ci_flaky_md(sha, pr, attempt, plan, reruns, wt_note, line))
        _rm(folder, 'CI-RED.md')
        append_line(outbox, line)
        return kind, line
    ex = list(plan['excerpts'].items())[:4]
    open(os.path.join(folder, 'CI-RED.md'), 'w').write(ci_red_md(sha, detail, ex, kind=kind, attempt=attempt,
                                                                 triage=dict(why=why, tests=plan['tests'])))
    return kind, None


def ci_state_file_head(folder, name):
    p = os.path.join(folder, name)
    if not os.path.exists(p):
        return None
    ls = open(p).read().splitlines()
    m = re.match(r'HEAD:\s*([0-9a-f]{7,40})', ls[1]) if len(ls) > 1 else None
    return m.group(1) if m else None


def ci_state(folder, sha):
    """'green' | 'red' | 'flaky' | 'incomplete' | 'blocked' | None for the files recorded at sha."""
    def at(name, line):
        p = os.path.join(folder, name)
        if not os.path.exists(p):
            return False
        ls = open(p).read().splitlines()
        return len(ls) > line and sha in ls[line]
    if at('CI-GREEN', 0):
        return 'green'
    if at('CI-RED.md', 1):
        return 'red'
    if at('CI-FLAKY.md', 1):
        return 'flaky'
    if at('CI-INCOMPLETE.md', 1):
        return 'incomplete'
    if at('CI-BLOCKED.md', 1):
        return 'blocked'
    return None


def append_line(path, line):
    """Append line to path unless the file already has it. True when it was added."""
    if os.path.exists(path) and line in open(path).read().splitlines():
        return False
    open(path, 'a').write(line + '\n')
    return True


def append_outbox(path, pr, sha):
    line = f'PR #{pr} ready, head {sha}'
    append_line(path, line)
    return line


GITLEAKS_FILES = ('.gitleaks.toml', '.gitleaksignore')    # what gitleaks reads from the folder it scans
GITLEAKS_DEFAULT = b'[extend]\nuseDefault = true\n'       # gitleaks' default rules, named as a config file
GITLEAKS_ENV = ('GITLEAKS_CONFIG', 'GITLEAKS_CONFIG_TOML')  # settings that would choose the rules instead


def file_at(wt, rev, path):
    """The bytes of the file path at rev; None when rev has no such path; GateError when it is there and is not a
    plain file, or cannot be read."""
    import netloc   # GIT_READ (imported here, as in kit_shape_hits)
    r = sp.run([*netloc.GIT_READ, 'ls-tree', '-z', '--end-of-options', rev, '--', path], cwd=wt, capture_output=True)
    if r.returncode:
        raise GateError(f'{path} could not be listed at {rev}')
    if not r.stdout:
        return None
    mode, kind, oid = r.stdout.split(b'\t', 1)[0].decode().split()
    if kind != 'blob' or mode not in ('100644', '100755'):
        raise GateError(f'{path} at {rev} is not a plain file')
    r = sp.run(['git', 'cat-file', 'blob', oid], cwd=wt, capture_output=True)
    if r.returncode:
        raise GateError(f'{path} could not be read at {rev}')
    return r.stdout


GITLEAKS_EXTEND_OK = ('usedefault', 'disabledrules')   # the [extend] keys that name no other rules file


def _toml_key(k):
    return '.'.join(p.strip().strip('"\'').strip().lower() for p in k.split('.'))


def gitleaks_extends(rules):
    """The [extend] key of the config text rules (bytes) that makes gitleaks read another rules file, None when
    there is none. Every [extend] key but useDefault and disabledRules counts (path, url, a subtable, a key not
    known here), written as a table, a dotted key or an inline table. Keys are read without case, as gitleaks reads
    them; triple-quoted strings and comments hold no key."""
    text = re.sub(r"'''.*?'''|\"\"\".*?\"\"\"", "''", rules.decode('utf-8', 'replace'), flags=re.S)
    table = ''
    for line in (l.strip() for l in text.splitlines()):
        head = re.match(r'\[\[\s*([^\[\]]+?)\s*\]\]|\[\s*([^\[\]]+?)\s*\]', line)
        if head:
            table = _toml_key(head.group(1) or head.group(2))
            continue
        m = re.match(r'([A-Za-z0-9_\-."\' ]+?)\s*=(.*)', line)
        if not m:
            continue
        key = _toml_key(f'{table}.{m.group(1)}' if table else m.group(1))
        if key == 'extend':                                           # an inline table: extend = { ... }
            inner = [_toml_key(k) for k in re.findall(r'([A-Za-z0-9_\-"\']+)\s*=', m.group(2))]
            bad = [k for k in inner if k not in GITLEAKS_EXTEND_OK]
            if bad or not inner:
                return bad[0] if bad else 'extend'
        elif key.startswith('extend.') and key.split('.')[1] not in GITLEAKS_EXTEND_OK:
            return key.split('.', 1)[1]
    return None


def worktree_ignore(wt):
    """The bytes of .gitleaksignore at the top of the worktree, None when there is none; b'' marks one that is not
    a plain file, which never equals the base's."""
    p = os.path.join(wt, '.gitleaksignore')
    if not os.path.lexists(p):
        return None
    if os.path.islink(p) or not os.path.isfile(p):
        return b'\0not a plain file'
    with open(p, 'rb') as f:
        return f.read()


def _gitleaks_tail(r):
    return (r.stdout + r.stderr).strip()[-1200:]


def _git_paths(wt, *args):
    """The paths a `git <args> -z` run in wt prints, as text; GateError when git fails. A plain `git`, not
    netloc.GIT_READ: whether the worktree differs from the index is read as the user's own git reads it (the reason is
    in test_netloc.py, OneGitReadPrefix.LEFT_OUT_FUNCTIONS)."""
    r = sp.run(['git', *args], cwd=wt, capture_output=True)
    if r.returncode:
        raise GateError(f'git {args[0]} failed in the worktree: {r.stderr.decode("utf-8", "replace").strip()[:200]}')
    return {os.fsdecode(p) for p in r.stdout.split(b'\0') if p}


def push_scope(wt):
    """(paths, index_only, left_out): what the gitleaks tree scan reads, relative to wt. paths: every file tracked at
    HEAD, every file in the index and every untracked file git does not ignore (an untracked folder that holds its
    own repository is listed with a trailing /). index_only: the index entries whose staged copy is not what the
    worktree holds (changed or removed there), so the staged copy is read as well. left_out: how many untracked
    files git ignores; they are not read. Approved by the owner for self-run R20261205-4: ignored files cannot be
    pushed or published without `git add -f`, which puts them in the index, where this scan reads them."""
    head = _git_paths(wt, 'ls-tree', '-r', '-z', '--name-only', 'HEAD')
    index = _git_paths(wt, 'ls-files', '-z', '--cached')
    others = _git_paths(wt, 'ls-files', '-z', '--others', '--exclude-standard')
    ignored = _git_paths(wt, 'ls-files', '-z', '--others', '--ignored', '--exclude-standard')
    differs = _git_paths(wt, 'diff', '-z', '--name-only', '--no-renames', '--relative')
    paths = head | index | others
    return paths, sorted(differs & index), len(ignored - paths)


def copy_scope(wt, paths, dest):
    """Copy each path of push_scope from wt into dest, at the same relative path: a file as a file, a link as the
    same link (gitleaks does not follow links), a folder (a submodule or a nested repository) whole. A path the
    worktree no longer holds is skipped: its committed copy is read by the commit run or is the base's, and its
    staged copy is read through index_only. Any other failure raises OSError, and the scan fails closed."""
    for rel in sorted(paths):
        rel = rel.rstrip('/')
        src, dst = os.path.join(wt, rel), os.path.join(dest, rel)
        if not os.path.lexists(src):
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.islink(src):
            os.symlink(os.readlink(src), dst)
        elif os.path.isdir(src):
            shutil.copytree(src, dst, symlinks=True)
        else:
            shutil.copyfile(src, dst)


def gitleaks_scan(wt, base=None):
    """(ok, lines) for the local gitleaks runs, before any push. It fails CLOSED and is never skipped: a missing
    binary, a missing or changed hash, a base whose rules cannot be read, or a run that ends with anything but exit 0
    is ok=False, and the first line says which ('gitleaks could not run...' or 'gitleaks flags ...'). The binary
    lives in $ROOT/tools/gitleaks with a recorded sha256 (2026-11-29: a copy in pruned scratch once turned the scan
    off).
    Two runs, both by the rules at the base: `gitleaks dir` over what could be pushed (push_scope: every file tracked
    at HEAD, every file in the index, every untracked file git does not ignore, copied at the same relative paths; a
    third `gitleaks dir` reads the staged copies that differ from the worktree), and `gitleaks git` over the branch's
    own commits (<base>..HEAD) with --ignore-gitleaks-allow, so every line a branch commit adds is read, including
    one with an allow comment and one a later commit removes. Merge commits are read too: git log -p shows no diff for
    a merge, so --log-opts also passes --diff-merges=remerge, and a line that only a merge commit adds is read (a
    plain range, or --cc, misses it; review repair of self-run R20261204-2 D-41). The base's own allow comments are
    honoured by the tree run and are outside the commit run's range.
    Rules: read at the base, never from the branch under check (as secret_check.mjs reads its rules): the base's
    .gitleaks.toml and .gitleaksignore are copied to a temp folder and named on the command line, so a copy of
    either in the worktree is not read. gitleaks always reads a .gitleaksignore at the top of the folder it scans, so
    the scan refuses when that file is not byte for byte the base's (or is there when the base has none). A
    .gitleaks.toml at the base whose [extend] names another rules file is refused (gitleaks_extends): that file
    would be read from the worktree. Without .gitleaks.toml at the base: gitleaks' default rules and a line
    starting 'WARN: ' that says the repository's own rules were not found. GITLEAKS_CONFIG and GITLEAKS_CONFIG_TOML
    are not passed on.
    Ignored files are not read by the tree run (self-run R20261205-4, approved by the owner: the bytecode the
    repository's own tests leave in gates/__pycache__/ was refused in every fix whose worktree ran them); a line that
    starts 'INFO: gitleaks tree scan:' says how many were left out."""
    import hashlib
    d = os.path.join(ROOT, 'tools/gitleaks')
    g = os.path.join(d, 'gitleaks')
    if not os.path.exists(g) or not os.path.exists(os.path.join(d, 'gitleaks.sha256')):
        return False, [f'gitleaks could not run: binary or gitleaks.sha256 missing in {d}; reinstall it (see SOURCE.txt) before pushing']
    want = (open(os.path.join(d, 'gitleaks.sha256')).read().split() or [''])[0]
    if hashlib.sha256(open(g, 'rb').read()).hexdigest() != want:
        return False, ['gitleaks could not run: binary hash does not match gitleaks.sha256; refusing to trust it']
    base = base or BASE_REF
    sha = resolve(wt, base) if REF_RE.fullmatch(base) and '..' not in base else None
    if sha is None:
        return False, [f"gitleaks could not run: the base {base} does not name a commit in the worktree, so the "
                       "repository's own gitleaks rules cannot be read at the base; refusing"]
    try:
        rules, ignore = (file_at(wt, base, f) for f in GITLEAKS_FILES)
    except GateError as e:
        return False, [f'gitleaks could not run: {e}; refusing']
    extends = None if rules is None else gitleaks_extends(rules)
    if extends:
        return False, [f"gitleaks could not run: the .gitleaks.toml at the base {base} extends another rules file "
                       f"([extend] {extends}); the scans take every rule from the base's own file; refusing"]
    if worktree_ignore(wt) != ignore:     # gitleaks reads the scanned folder's own copy whatever it is told
        return False, [f"gitleaks could not run: the worktree's .gitleaksignore is not the one at the base {base}; the tree "
                       "scan takes its ignore list from the base only; refusing"]
    try:
        paths, index_only, left_out = push_scope(wt)
    except GateError as e:
        return False, [f'gitleaks could not run: {e}; refusing']
    staged_ignore = sp.run(['git', 'cat-file', 'blob', ':.gitleaksignore'], cwd=wt, capture_output=True).stdout \
        if '.gitleaksignore' in index_only else ignore
    if staged_ignore != ignore:
        return False, [f"gitleaks could not run: the staged .gitleaksignore is not the one at the base {base}; the tree "
                       "scan takes its ignore list from the base only; refusing"]
    env = {k: v for k, v in os.environ.items() if k not in GITLEAKS_ENV}
    staged = None
    with tempfile.TemporaryDirectory(prefix='gitleaks-base-') as td:
        cfg, ign = os.path.join(td, 'gitleaks.toml'), os.path.join(td, 'ignore')
        tree_dir, staged_dir = os.path.join(td, 'tree'), os.path.join(td, 'staged')
        os.mkdir(ign); os.mkdir(tree_dir); os.mkdir(staged_dir)
        with open(cfg, 'wb') as f:
            f.write(GITLEAKS_DEFAULT if rules is None else rules)
        if ignore is not None:
            with open(os.path.join(ign, '.gitleaksignore'), 'wb') as f:
                f.write(ignore)
        common = ['--redact', '--no-banner', '--exit-code', '1', '--config', cfg, '--gitleaks-ignore-path', ign]
        try:
            # the tree run reads a copy of what could be pushed, at the same relative paths, so the base's
            # .gitleaksignore entries still match; ignored files are not in the copy
            copy_scope(wt, paths, tree_dir)
            if index_only:
                r = sp.run(['git', 'checkout-index', f'--prefix={staged_dir}{os.sep}', '-z', '--stdin'], cwd=wt,
                           input=b'\0'.join(os.fsencode(p) for p in index_only), capture_output=True)
                if r.returncode:
                    raise OSError(f'git checkout-index failed: {r.stderr.decode("utf-8", "replace").strip()[:200]}')
            tree = sp.run([g, 'dir', '.', *common], cwd=tree_dir, capture_output=True, text=True, env=env)
            if index_only:
                staged = sp.run([g, 'dir', '.', *common], cwd=staged_dir, capture_output=True, text=True, env=env)
            commits = sp.run([g, 'git', f'--log-opts=--diff-merges=remerge {sha}..HEAD', '--ignore-gitleaks-allow', *common, '.'],
                             cwd=wt, capture_output=True, text=True, env=env)
        except OSError as e:
            return False, [f'gitleaks could not run: {e}']
    own = rules is not None
    notes = [] if own else [f"WARN: the repository's own gitleaks rules were not found (no .gitleaks.toml on the base {base}): "
                            "gitleaks ran with its default rules"]
    notes.append(f'INFO: gitleaks tree scan: read {len(paths)} path(s) tracked at HEAD, in the index or untracked and not '
                 f'ignored, and {len(index_only)} staged cop(ies) that differ from the worktree; left out {left_out} '
                 'ignored file(s), which git does not push')
    bad = []
    for run in (tree, staged):
        if run is None:
            continue
        if run.returncode == 1:
            bad.append('gitleaks flags this tree (values redacted):\n' + _gitleaks_tail(run))
        elif run.returncode:
            bad.append(f'gitleaks could not run (exit {run.returncode}):\n' + _gitleaks_tail(run))
    if commits.returncode == 1:
        bad.append("gitleaks flags the branch's commits (allow comments not honoured; values redacted):\n" + _gitleaks_tail(commits))
    elif commits.returncode:
        bad.append(f"gitleaks could not run on the branch's commits (exit {commits.returncode}):\n" + _gitleaks_tail(commits))
    if bad:
        return False, bad + notes
    return True, notes + ["gitleaks ok: no finding in the worktree or in the branch's commits (" +
                          ('.gitleaks.toml at the base' if own else 'default rules') + ')']


def gitleaks_if_present(wt):
    """True when gitleaks_scan(wt) is clean. Kept for callers of the earlier name; it prints the scan's lines."""
    ok, lines = gitleaks_scan(wt)
    for l in lines:
        print(l if l.startswith(('WARN: ', 'gitleaks')) else 'gitleaks: ' + l)
    return ok
