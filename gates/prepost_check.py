#!/usr/bin/env python3
"""prepost_check.py: mechanical first-try checks for a fix before push (2026-11-11; any repository since 2026-12-01).

Catches the return reasons a script can see (REVISION-DIAGNOSIS.md): AC ids that disagree
across title/story/tests, AC ids already taken on main, in open PRs or in Brad's recent
claude/* branches, PR bodies calling a changed file untouched, AC examples with no test,
oversized diffs, and retyped string lists that already exist elsewhere.

Usage: prepost_check.py --worktree W --title-file T --body-file B [--base upstream/main] [--pr N]
                        [--github-dir DIR [--github-max-age-min 240]]
--github-dir DIR: read the open PRs and the maintainer's recent branches from files the Coordinator saved (shapes in
GATES.md) and start no gh process and no git read of GitHub. A role that runs signed out of GitHub uses this.
A read that failed is a FAIL, never "none": live, a failing gh call or a failing git read of the maintainer's
branches; saved, a list whose receipt file (<file>.exit) is not 0 or an empty list with no receipt; either way a
list of exactly as many open PRs as one read asks for (200), since it may be cut short.
Exit 0 = no FAIL (WARN lines still need a look). Exit 1 = at least one FAIL. Every way out prints the summary line
"prepost_check: N FAIL, M WARN, K N/A; ..." last on stdout: a log without that line means the gate could not run,
never a pass.

Order (GATES.md, "On another repository"): the general checks run first, and all of them run on any repository.
  1. from the fix folder and the PR text alone: hold and pause files, house prose, the sign-off line, the generated
     block, claims.md, the "Not tested" section, and no 'VERDICT:' line or harm class in the title or the body;
  2. from the diff against the base: universal claims, "untouched" claims, size, lines removed from a test file that
     exists at base (check 15: a WARN only), stated net prod-LOC, and in every commit message the same two refusals,
     and an AI tool's trailer (check 14: a WARN, or a FAIL under AI_TRAILER_CHECK=block);
  3. the checks written for one repository: the story ids (check 1, 2 and 4) and the shared health logic rule.
A check of group 3 that does not apply prints a line starting "N/A: " with the reason; it is counted in the summary.
Settings (environment; unset keeps the first repository's value): BASE_REF (the default of --base), STORY_FILE
(a path, or the word none), UPSTREAM_REPO (the default of --repo), NO_FETCH (1: no gh process is started and nothing
is fetched. Without --github-dir the open PRs and the maintainer's branches each print an N/A line. With --github-dir
on the folder scripts/save_reads.py writes for a repository with no remote, NO-REMOTE.md and two empty lists each with
a receipt of 0, they are read as none, by fact), ALLOW_AI_TRAILER (1: a commit message may carry an AI tool's trailer),
AI_TRAILER_CHECK (warn, the default: check 14 prints a WARN; block: it prints a FAIL; anything else is refused).
"""
import argparse, hashlib, json, os, re, subprocess, sys, time, traceback
if __name__ == '__main__':
    # Run as a command, read the kit's loop.env first, as the scripts in scripts/ do: a setting set in the
    # environment wins, an unset one comes from the file. Why: on 2026-12-02 the publisher, run by hand outside the
    # Coordinator's shell, did not see the run's NO_FETCH=1 and its text gate fetched the maintainer's branches.
    # Importing this module (the tests do) reads no file.
    # loopenv.py is looked for in the kit's scripts/ folder, then beside this file (a mutant copy in a temp folder
    # has it there: gates/run_mutants.py copies it in).
    sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts'),
                    os.path.dirname(os.path.abspath(__file__))]
    import loopenv  # noqa: E402
    loopenv.load()

out = []
files, add, ac_ids_story, ac_in_title = [], 0, [], []   # the summary line prints these, also when the run stops early
def res(level, msg): out.append((level, msg))

def report():
    """Print every result, then the summary line; 1 when a FAIL was recorded. Every way out of this script ends here."""
    for l, m in out: print(f'{l}: {m}')
    n = sum(l == 'FAIL' for l, _ in out)
    print(f'prepost_check: {n} FAIL, {sum(l == "WARN" for l, _ in out)} WARN, {sum(l == "N/A" for l, _ in out)} N/A; '
          f'files={len(files)} added={add} AC(story)={ac_ids_story} title AC={ac_in_title}')
    sys.stdout.flush()
    return 1 if n else 0

def stop(msg, code=1):
    """A stop this script chooses (bad argument, failed git command): a FAIL line, the summary line, nonzero exit."""
    res('FAIL', f'prepost_check could not run to the end, so this is not a pass: {msg}')
    report()
    sys.exit(code)

def _crash(kind, err, tb):
    """An error nothing handles: the traceback, then a FAIL line and the summary line (the exit status is already 1)."""
    traceback.print_exception(kind, err, tb)
    res('FAIL', f'prepost_check stopped on an error it does not handle ({kind.__name__}: {err}), so this is not a pass')
    report()
sys.excepthook = _crash

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # callers run python3 -I
import gates as G  # noqa: E402  (safe_path / checked: the arguments are agent-chosen)
import pr_facts as _PF  # noqa: E402
import netloc as _NL  # noqa: E402

# The -U0 diffs below are read line by line (a '+' line is added text; @@ starts a hunk whose added lines are numbered
# from its start). The user's git config must not change that shape: no colour codes before the '+', no external diff
# tool in place of git's own, the file's own text and not a textconv driver's output, a text diff even for a file the
# attributes call binary, and no context lines between two nearby edits (diff.interHunkContext).
DIFF_U0 = ['diff', '-U0', '--no-color', '--no-ext-diff', '--no-textconv', '--text', '--inter-hunk-context=0']

def sh(args, cwd=None, check=True):
    p = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    if check and p.returncode:
        stop(f'command failed: {args}: {p.stderr.strip()[:300]}')
    return p.stdout

class _Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        stop(f'bad arguments: {message}', 2)

ap = _Parser()
ap.add_argument('--worktree', required=True)
ap.add_argument('--title-file', required=True)
ap.add_argument('--body-file', required=True)
ap.add_argument('--base', default=G.BASE_REF, help='the ref the fix is compared with (default: the BASE_REF setting, else upstream/main)')
ap.add_argument('--pr', type=int, default=0, help='this PR number, if it already exists')
ap.add_argument('--repo', default=G.UP, help='the GitHub repository (default: the UPSTREAM_REPO setting)')
ap.add_argument('--github-dir', help='folder of saved GitHub reads (open-prs.json, pr-diffs/, branches.json); no gh call is made')
ap.add_argument('--github-max-age-min', type=int, default=240, help='WARN when a saved read is older than this many minutes')
a = ap.parse_args()
if a.github_dir == '': ap.error('--github-dir needs a folder')
if a.github_max_age_min < 1: ap.error('--github-max-age-min must be 1 or more')
try:
    G.check_settings()
    W, title_file, body_file = G.safe_path(a.worktree), G.safe_path(a.title_file), G.safe_path(a.body_file)
    # BASE and REPO are the text the pattern matched (a plain name, never an option), not the argument passed through
    BASE = G.REF_RE.fullmatch(G.checked(a.base, G.REF_RE, 'ref')).group(0)
    REPO = G.REPO_RE.fullmatch(G.checked(a.repo, G.REPO_RE, 'repo')).group(0)
    GH_DIR = G.safe_path(a.github_dir) if a.github_dir is not None else None
except G.GateError as e:
    stop(str(e))
STORY = G.MD                 # the story file's path; None when the repository has none (STORY_FILE=none)
REPO_URL = f'https://github.com/{REPO}.git'
title = open(title_file).read().strip()
body = open(body_file).read()
_slug_dir = os.path.dirname(title_file)
_batch_dir = os.path.dirname(_slug_dir)
claims_p = os.path.join(_slug_dir, 'claims.md')
hand = _PF.outside_block(body)

# ===== 1. General checks that read only the fix folder and the PR text. They run on any repository, before any git
# ===== read, so a base ref that is not there cannot keep them from running.

# --- coordination guards (2026-11-13): a pause file or a HOLD.md beside the PR text blocks posting
if os.path.exists(os.path.join(_slug_dir, 'HOLD.md')):
    res('FAIL', f'HOLD.md in {_slug_dir}: this fix is held; read it before posting')
# An ack releases only the pause it answers (2026-12-04): it names the SHA-256 of that POSTING-PAUSED.md and is not
# older than it. An ack left from an earlier pause names another file, or is older, and releases nothing.
_pause, _ack = os.path.join(_batch_dir, 'POSTING-PAUSED.md'), os.path.join(_batch_dir, 'DIRECTIVES-ACK.md')
if os.path.exists(_pause) and not os.path.exists(_ack):
    res('FAIL', f'POSTING-PAUSED.md in {_batch_dir} and no DIRECTIVES-ACK.md: read the directives file there and write the ack first')
elif os.path.exists(_pause):
    with open(_pause, 'rb') as _f:
        _pause_sha = hashlib.sha256(_f.read()).hexdigest()
    with open(_ack, encoding='utf-8', errors='replace') as _f:
        _names_it = _pause_sha in _f.read()
    if not _names_it or os.stat(_ack).st_mtime_ns < os.stat(_pause).st_mtime_ns:
        res('FAIL', f'DIRECTIVES-ACK.md does not answer the POSTING-PAUSED.md in {_batch_dir}: an ack names the SHA-256 '
                    f'of the pause it answers ({_pause_sha}) and is written after it, on a new word from the maintainer '
                    'or the owner')

# 7. house prose (the title and the body here; the added story lines once the diff is read)
def prose(name, text):
    if '\u2014' in text: res('FAIL', f'{name} contains an em dash')
    if re.search(r'load-bearing', text, re.I): res('FAIL', f'{name} says "load-bearing"')
prose('title', title); prose('body', body)
# Sign-off line: the agent's name is a setting in the public kit (AGENT_NAME); unset fails closed.
_agent = os.environ.get('AGENT_NAME', '')
if not _agent: res('FAIL', 'AGENT_NAME is not set, so the "Prepared by" attribution line cannot be checked')
elif f'Prepared by {_agent}' not in body: res('FAIL', f'body lacks the "Prepared by {_agent}" attribution line')

# 8. facts that go stale are generated, not hand-written (2026-11-19: about a third of review blocks in the Nov 17-19
# batches were overlap sentences, open-PR counts or test totals that had gone false by publish time).
if _PF.MARKER not in body and _PF.START not in body:
    res('FAIL', f'body has no "{_PF.MARKER}" line; put it where the overlap / files / test-count facts go (new_pr.py fills it)')
for pat, what in ((r'\b(?:\d+|no|none of the|no other|one|two|three) (?:other )?open (?:pull requests?|PRs?)\b', 'an open-PR count or overlap claim'),
                  (r'\bopen PRs? (?:also )?(?:edits?|touch(?:es)?|lists?|changes?)\b', 'an overlap claim'),
                  (r'\b\d+ commits? behind\b', 'a behind-main count')):
    m = re.search(pat, hand, re.I)
    if m: res('FAIL', f'body states {what} by hand ("{m.group(0)}"); the generated block says it at posting time')
m = re.search(r'\b\d+ (?:test )?files?\W{1,3}\d+ tests\b', hand, re.I)
if m: res('WARN', f'body states a test total by hand ("{m.group(0)}"); keep it only if it is the new tests, not a suite total')

# 9. claims first: claims.md beside the body, and an untested section
if not os.path.exists(claims_p):
    res('FAIL', 'no claims.md beside the PR text: write claims (input -> result -> test) before the body')
# 9c. the files the Fixer's final checks name (2026-12-02). In the third dry run one Fixer wrote edges.md into a folder
# with a mistyped run id, this gate passed, and two checkers redid the edge checks. A WARN, not a FAIL, until it has
# been replayed on the item folders of two past runs (GATES.md).
_FIXER_FILES = ('edges.md', 'surfaces.md', 'mutants.log', 'probes.log', 'timeshift.log', 'gates.md')
_lack = [n for n in _FIXER_FILES if not os.path.exists(os.path.join(_slug_dir, n))]
if _lack:
    res('WARN', f'{_slug_dir} lacks {", ".join(_lack)}: the Fixer\'s page names each of them (agents/fixer.md, "The item '
                'folder"), and a checker that does not find one redoes the work. Write it in this folder, or say in NOTES.md '
                'why this item has none')
if not re.search(r'^#+\s*(not tested|further testing needed)', body, re.I | re.M):
    res('FAIL', 'body has no "Not tested" (or "Further testing needed") section; what no test shows goes there')

# 13. nothing posted carries a 'VERDICT:' line or the loop's private harm class (v0.9, process.md rules 8 and 11).
# What is posted: the title, the body file as given (new_pr.py passes the final one) and the message of every commit
# the branch adds to its base, merge commits included (their messages are pushed too). The title and the body are
# read here; the commit messages once the base is resolved.
def posted(what, text):
    for _l in G.verdict_lines(text):
        res('FAIL', f'{what} has a line starting "VERDICT:" (the auto-ship workflow reacts to one; never post it): {_l[:60]!r}')
    for _hit in G.harm_class_hits(text):
        res('FAIL', f'{what} names the private harm class ({_hit!r}); it is the loop\'s own estimate and is never posted')
posted('title', title); posted('body', body)

# ===== 2. General checks that read the diff against the base. The base is a setting (BASE_REF, or --base): when it
# ===== does not resolve, that is one FAIL which names what did not run, and the script still ends with its summary.
_mb = subprocess.run(['git', 'merge-base', BASE, 'HEAD'], cwd=W, capture_output=True, text=True)
base = _mb.stdout.strip() if _mb.returncode == 0 and _mb.stdout.strip() else None
if base is None:
    res('FAIL', f'prepost_check could not run to the end, so this is not a pass: the base {BASE} and HEAD have no merge base in '
                f'{W} ({_mb.stderr.strip()[:200] or "git merge-base printed nothing"}). Set BASE_REF (or --base) to the ref or '
                'sha the fix was cut from. The checks above ran; the checks that read the diff did not: untouched claims, '
                'size, stated net prod-LOC, the commit messages, the added story lines and every story-id check')
added_ac, story_diff, diff = [], '', ''
if base is not None:
    # Each changed file by its real name (self-run R20261205-4 D-2): -z ends every name with a NUL, so a space is part
    # of a name and no name comes back in git's quoted form.
    files = [f for f in sh([*_NL.GIT_READ, 'diff', '--name-only', '-z', f'{base}...HEAD'], cwd=W).split('\0') if f]
    diff = sh(['git', *DIFF_U0, f'{base}...HEAD'], cwd=W)
    if STORY:   # the added AC lines in the story: house prose and universal claims read them too
        story_diff = sh(['git', *DIFF_U0, f'{base}...HEAD', '--', STORY], cwd=W)
        added_ac = [l[1:] for l in story_diff.splitlines() if l.startswith('+') and not l.startswith('+++') and re.search(r'\bAC\d+[a-z]?\b', l)]
        ac_ids_story = sorted(set(re.findall(r'\bAC(\d+[a-z]?)\b', ' '.join(l.split(':')[0] for l in added_ac))))
        prose('story', '\n'.join(added_ac))

# 10. universal claims (2026-11-28, Austin approved): the commonest send-back was a claim broader than its test
# (#2262 "any import form" took five rounds; #2255 "as on main"). Each sentence in the body or the added story lines
# that says any/every/all <forms|inputs|cases|...>, never/always, or "as on main" must be listed in claims.md under
# "## Universal claims" with the test or enumeration that proves it, or be narrowed.
def _sents(t):
    t = re.sub(r'```.*?```', '', t, flags=re.S); t = re.sub(r'`[^`]*`', '', t)
    t = re.sub(re.escape(_PF.START) + r'.*?' + re.escape(getattr(_PF, 'END', _PF.START)), '', t, flags=re.S) if _PF.START in t else t
    t = ' '.join(l for l in t.splitlines() if not l.lstrip().startswith('>'))
    return [x.strip() for x in re.split(r'(?<=[.!?])\s+', t) if x.strip()]
_UNIV = re.compile(r"\b(any|every|all)\b[^.;:]{0,40}?\b(forms?|inputs?|cases?|ways?|paths?|variants?|shapes?|values?)\b"
                   r"|\b(never|always)\b|\b(as on main|same as (?:on )?main|unchanged from main|as main does)\b", re.I)
_SKIP = re.compile(r'invented|made-up|mutant|never opened as a PR', re.I)
_univ = [x for x in _sents(body + '\n' + '\n'.join(added_ac)) if _UNIV.search(x) and not _SKIP.search(x)]
if _univ:
    _ct = open(claims_p, errors='ignore').read() if os.path.exists(claims_p) else ''
    if not re.search(r'^#+\s*universal claims\b', _ct, re.I | re.M):
        res('FAIL', f'{len(_univ)} universal claim(s) in the body/story and claims.md has no "## Universal claims" section '
                    'listing each with its proof (test, enumeration or probe), e.g. "' + _univ[0][:90] + '"')
    for x in _univ:
        res('WARN', f'universal claim, check it is proven or narrowed: "{x[:140]}"')

test_files = [f for f in files if re.search(r'\.test\.(t|j)sx?$', f)]
if base is not None:
    # 3. body calls a changed file untouched
    for m in re.finditer(r'`([\w./-]+\.\w+)`((?:(?!\.\s)[^\n]){0,80}?)\b(untouched|unchanged|not touched|not changed|no change)', body, re.I):
        path = m.group(1)
        if any(f.endswith(path) for f in files):
            res('FAIL', f'body says `{path}` is {m.group(3)}, but the diff changes it')
        for extra in re.findall(r'`([\w./-]+\.\w+)`', m.group(2)):
            if any(f.endswith(extra) for f in files):
                res('FAIL', f'body says `{extra}` is {m.group(3)}, but the diff changes it')
    for m in re.finditer(r'\b(untouched|unchanged|not touched|no change)[^.\n]{0,40}`([\w./-]+\.\w+)`', body, re.I):
        path = m.group(2)
        if any(f.endswith(path) for f in files):
            res('FAIL', f'body says `{path}` is {m.group(1)}, but the diff changes it')

    # 5. size budget
    # Golden files regenerated by the repo's own golden test (*.golden.json) are generated data: they are counted and
    # reported, but not against the budget, since they must move in the same commit as the behaviour (2026-11-18, Austin's
    # session; the body must still explain them).
    _num = _NL.numstat_rows(sh([*_NL.GIT_READ, 'diff', '--numstat', '-z', f'{base}...HEAD'], cwd=W))
    gen = sum(int(n[0]) for n in _num if n[0].isdigit() and n[2].endswith('.golden.json'))
    add = sum(int(n[0]) for n in _num if n[0].isdigit() and n[2] != STORY and not n[2].endswith('.golden.json'))
    if gen: res('WARN', f'{gen} added lines in regenerated *.golden.json, outside the budget; the body must say why it moved')
    if add > 250: res('FAIL', f'{add} added lines outside the story (budget 150; over 250 is split)')
    elif add > 150:
        # 2026-11-30 (Austin approved: a warning that forces a stated reason, not a hard stop): 151 to 250 lines pass only when the
        # body has a line starting 'Size:' that gives the count and why the change is not split.
        # Only text a reader sees counts: no code fences, HTML comments or generated block. Any 'Size:' line may qualify.
        # It must give the count as '<count> added lines' or '<count> lines' and a reason after 'because' (not the
        # '<why ...>' placeholder from the message below).
        _seen = re.sub(r'```.*?```|<!--.*?-->', '', hand, flags=re.S)
        _size = [l for l in re.findall(r'^Size:.*$', _seen, re.M)
                 if re.search(r'(?<![\w.,#])' + str(int(add)) + r'\s+(?:added\s+)?lines\b', l)
                 and re.search(r'\bbecause\s+(?!<)\S', l)]
        if _size:
            res('WARN', f'{add} added lines outside the story (budget 150); the body explains: "{_size[0].strip()[:120]}"')
        else:
            res('FAIL', f'{add} added lines outside the story (budget 150): add a body line "Size: {add} added lines outside '
                        f'the story, over the 150 aim, because <why it is not split>"')

    # 6. retyped string lists that already exist on base
    for l in diff.splitlines():
        if not l.startswith('+') or l.startswith('+++'): continue
        strs = re.findall(r"'([^'\n]{2,30})'|\"([^\"\n]{2,30})\"", l)
        strs = [next(x for x in s if x) for s in strs]
        if len(strs) >= 3:
            pat = '.{0,12}'.join(re.escape(s) for s in strs[:3])
            # -I skips binary files; whether a file is binary comes from git's own look at it and the repository's
            # attributes, not from the user's own attributes file (core.attributesFile): netloc.GIT_READ.
            hit = sh([*_NL.GIT_READ, 'grep', '-n', '-P', '-I', '-e', pat, base, '--', ':!*.test.*', ':!docs/', ':!extensions/*/assets/*', ':!**/*.min.js'], cwd=W, check=False).strip()
            if hit:
                res('WARN', f'added list starting {strs[:3]} already exists on base ({hit.splitlines()[0][:120]}); import it instead of retyping')

    # 11. self-mock (2026-11-29, loop-lessons A1, Austin approved): a changed test that vi.mock()s a module this diff
    # changes cannot see the change (#1968: the pin test mocked ./reminders with its own copy of the sentence; Brad asked
    # for an assertion on the real class). Let through when another changed test imports the module unmocked.
    _MOCK = re.compile(r"""vi\.(?:do)?[mM]ock\(\s*['"](\.[^'"]+)['"]""")
    _prod = {f for f in files if not re.search(r'\.(test|spec)\.[cm]?[jt]sx?$', f)}
    _tsrc = {t: open(f'{W}/{t}', errors='ignore').read() for t in files
             if re.search(r'\.(test|spec)\.[cm]?[jt]sx?$', t) and os.path.exists(f'{W}/{t}')}
    def _mock_target(t, spec):
        p = os.path.normpath(os.path.join(os.path.dirname(t), spec))
        return next((p + e for e in ('', '.ts', '.tsx', '.js', '.mjs', '.jsx', '/index.ts', '/index.tsx') if p + e in _prod), None)
    for _t, _s in _tsrc.items():
        for _spec in _MOCK.findall(_s):
            _hit = _mock_target(_t, _spec)
            if not _hit:
                continue
            _stem = re.escape(os.path.splitext(os.path.basename(_hit))[0])
            _real = any(re.search(rf"""(from\s*|import\(\s*)['"][^'"]*/{_stem}(\.[cm]?[jt]sx?)?['"]""", _o)
                        and not re.search(rf"""vi\.(?:do)?[mM]ock\(\s*['"][^'"]*/{_stem}(\.[cm]?[jt]sx?)?['"]""", _o)
                        for _u, _o in _tsrc.items() if _u != _t)
            if not _real:
                res('WARN', f'{_t} mocks {_spec}, which this diff changes ({_hit}); add one assertion on the real module '
                            'or say in NOTES why the mock is enough (#1968)')

    # 15. lines removed from a test file that exists at base (Coach trial R20261204-1, 2; a WARN that never fails).
    # docs/quality-gates.md, Gate 0: a removed line in a test that exists at base needs a person's approval, recorded
    # in the PR body. Its hand-run grep reads *.test.* and *.spec.* only, and in run R20261204-1 a fix removed a line
    # from gates/test_surfaces.py that the grep did not see; the maintainer pass blocked on it. Python test_*.py files
    # count here too. A deleted test file counts with all its lines; a rename is read as a delete and an add.
    # By the gate rule (process.md, section 8) a new check stays a WARN until it has been attacked on about 200
    # commits: in that run's history 29 of 148 commits would warn, not triaged for false warnings. A failed read
    # here is a WARN too, so this check can never block.
    _BASE_TEST = re.compile(r'(?:\.(?:test|spec)\.[^/]+|(?:^|/)test_[^/]*\.py)$')
    _rm = subprocess.run([*_NL.GIT_READ, 'diff', '--numstat', '-z', '--no-renames', '--diff-filter=MD', f'{base}...HEAD'],
                         cwd=W, capture_output=True, text=True)
    try:
        if _rm.returncode:
            raise ValueError(_rm.stderr.strip() or f'exit {_rm.returncode}')
        _rm_rows = _NL.numstat_rows(_rm.stdout)
    except ValueError as e:
        _rm_rows = []
        res('WARN', f'removed lines in base test files were not read (git diff: {str(e)[:200]}); check '
                    'docs/quality-gates.md, Gate 0 by hand')
    for _row in _rm_rows:
        if _BASE_TEST.search(_row[2]) and _row[1] not in ('0', '-'):
            res('WARN', f'{_row[2]}: {_row[1]} line(s) removed from a test file that exists at base. A change to a '
                        'test that exists at base needs a person\'s approval, recorded in the PR body (docs/quality-'
                        'gates.md, Gate 0): restore the lines, or put the change to the owner under "Needs your '
                        'decision". This line is a warning only; it does not supply that approval')

    # 12. net prod-LOC by script (2026-11-29, Meta catching-tests paper re-read, Austin approved). The maintainer sent
    # back #2235, #2244, #2255 and #2257 for a wrong or missing net prod-LOC; three of the four were raised by none of our
    # checkers, and hand counts kept folding comment lines in. netloc.py counts code lines only (CLAUDE.md: tests and
    # comments never count). The newest commit's whole-branch number, and every number in the body's own text, must match;
    # '(netloc.py +N: reason)' in that message turns a difference into a WARN with the reason shown.
    _nl = _NL.count(W, BASE, 'HEAD')
    _msgs = [m for m in sh(['git', 'log', '--no-merges', '--format=%B%x00', f'{base}..HEAD'], cwd=W).split('\0') if m.strip()]   # merges bring in the maintainer's messages
    _newest = _msgs[0] if _msgs else ''
    _net = _nl['net']
    _said = _NL.branch_number(_newest)   # the newest commit only: an older commit's number is stale by definition
    _dataf = ', '.join(_nl['data_files'])
    res('INFO', f'netloc.py net prod-LOC {_NL.fmt(_nl)}' + (f'; data files not counted: {_dataf}' if _dataf else ''))
    if _nl['files'] and _said is None:
        res('WARN', f'the newest commit message states no net prod-LOC for the whole branch (CLAUDE.md: every change states it); '
                    f'netloc.py counts {_NL.fmt(_nl)}')
    elif _said is not None and _said != _nl['net']:
        if _NL.override(_newest) == _nl['net']:
            res('WARN', f'newest commit message states net prod-LOC {_said:+d} and explains the netloc.py count {_nl["net"]:+d}; '
                        'check the reason holds')
        else:
            res('FAIL', f'newest commit message states net prod-LOC {_said:+d}; netloc.py counts {_NL.fmt(_nl)} '
                        '(comments, tests, blank lines and docs never count). Write the script\'s number, or keep yours and add '
                        f'"(netloc.py {_nl["net"]:+d}: <why a line counts differently>)"')
    for _n in _NL.stated_numbers(hand):
        if _n != _nl['net']:
            res('FAIL', f'body states net prod-LOC {_n:+d} by hand; netloc.py counts {_NL.fmt(_nl)}. The generated block prints it')

    # 13, the commit messages
    # 14. no AI tool's trailer in a commit message (2026-12-02; any repository). The agent runtime a role runs in
    # adds a 'Co-Authored-By:' or 'Generated with' line by default. In the third dry run that line blocked a fix in
    # round 1 (the repository's own rules forbid it), and taking it out meant rewriting a commit three checkers had
    # read. It is named here, before any checker runs. ALLOW_AI_TRAILER=1 (the repo profile) lets it through.
    # Austin decided 2026-12-02: it is a WARN until the check has been replayed on real history. AI_TRAILER_CHECK=block
    # makes it the FAIL below; the default, warn, prints the same facts as a WARN line and fails nothing.
    for _c in sh(['git', 'log', '--format=%h%x01%B%x00', f'{base}..HEAD'], cwd=W).split('\0'):
        _h, _sep, _m = _c.strip().partition('\x01')
        if not _sep: continue
        posted(f'commit message {_h}', _m)
        for _t in G.ai_trailer_hits(_m):
            if G.ALLOW_AI_TRAILER:
                res('INFO', f'commit message {_h} carries an AI tool\'s trailer ({_t[:80]!r}); ALLOW_AI_TRAILER=1 lets it through')
            elif G.AI_TRAILER_BLOCKS:
                res('FAIL', f'commit message {_h} carries an AI tool\'s trailer ({_t[:80]!r}). Nothing is published yet, so make a new '
                            'commit with the same tree and the message without that line, on a fresh branch head, and record '
                            'the old head (agents/fixer.md, "Commit messages"). A repository that allows such a line sets '
                            'ALLOW_AI_TRAILER=1')
            else:
                res('WARN', f'commit message {_h} carries an AI tool\'s trailer ({_t[:80]!r}). The check warns until it has been '
                            'replayed on real history (AI_TRAILER_CHECK=block makes it a FAIL). The commit rule still holds: '
                            'while nothing is published, make a new commit with the same tree and the message without that '
                            'line, and record the old head (agents/fixer.md, "Commit messages"). A repository that allows '
                            'such a line sets ALLOW_AI_TRAILER=1')

# ===== 3. Checks written for one repository. Each one that does not apply prints an N/A line with the reason; one
# ===== that should apply and cannot run is a FAIL. Nothing here runs before the general checks above.

_STORY_HEAD = re.compile(r'(#+)\s*US-(\d+)\b')
_ANY_HEAD = re.compile(r'(#+)\s')
# A criterion is defined by a line indented at most 3 spaces that starts with its label, unless a plain word follows
# the label ("- AC12c (2026-11-30, ...): ..." and "- AC2: ..." define; "AC39 note", "AC5 RETIRED" and "AC41 tests:"
# annotate). A per-criterion test list indented 4 or more adds no id either. On main 2026-12-01: 1,382 defining
# lines, 10 annotations, 3 indented test-list lines.
_DEFINES = re.compile(r' {0,3}[-*]?\s*\**AC(\d+[a-z]?)\b(?!\**\s+[A-Za-z])')

def story_of_lines(text):
    """{line number: story id or None}. A story runs from its heading to the next heading of the same or a higher
    level, so a later "## Epic" or "## Coverage" section belongs to no story."""
    out, current, level = {}, None, 0
    for n, line in enumerate(text.splitlines(), 1):
        m = _STORY_HEAD.match(line)
        if m:
            current, level = m.group(2), len(m.group(1))
        else:
            h = _ANY_HEAD.match(line)
            if h and current is not None and len(h.group(1)) <= level:
                current = None
        out[n] = current
    return out

def story_block(ref_text, us):
    """Every line under a heading for story US-<us> (main has carried two blocks with one id). None when the story
    is not there. Line scan, not one regex: with re.S a heading's '.*$' ran to the end of the file, so the old check
    could not fire for a story that exists and fired for any new story (2026-12-01)."""
    owner = story_of_lines(ref_text)
    found = any(o is not None and int(o) == int(us) for o in owner.values())
    if not found: return None
    return [l for n, l in enumerate(ref_text.splitlines(), 1)
            if owner[n] is not None and int(owner[n]) == int(us) and not _STORY_HEAD.match(l)]

def story_has(ref_text, us, ac):
    """True when story US-<us> on the ref already defines AC<ac>."""
    block = story_block(ref_text, us)
    return bool(block) and any(m and m.group(1) == ac for m in map(_DEFINES.match, block))

def new_labels(story_diff, head_story, base_story):
    """(us, ac) for every criterion this diff newly defines. The story is the heading above the line, not the title's.
    The same (story, id) on a removed line is an edit of that criterion, so it is not new."""
    us_new, us_old = story_of_lines(head_story), story_of_lines(base_story)
    removed, added, old_n, new_n = set(), [], 0, 0
    for l in story_diff.splitlines():
        h = re.match(r'@@ -(\d+)(?:,\d+)? \+(\d+)', l)
        if h:
            old_n, new_n = int(h.group(1)), int(h.group(2)); continue
        if l.startswith('+') and not l.startswith('+++'):
            m = _DEFINES.match(l[1:])
            if m: added.append((us_new.get(new_n), m.group(1)))
            new_n += 1
        elif l.startswith('-') and not l.startswith('---'):
            m = _DEFINES.match(l[1:])
            if m: removed.add((us_old.get(old_n), m.group(1)))
            old_n += 1
    return sorted({(us, ac) for us, ac in added if us and (us, ac) not in removed})

def taken_labels(story_diff, head_story, base_story, main_story):
    """New criterion ids that the story already defines on main."""
    return [(us, ac) for us, ac in new_labels(story_diff, head_story, base_story) if story_has(main_story, us, ac)]

# --- end of the story-label helpers (test_story_labels.py and replay_story_has.py load the lines above)

# GitHub reads. Live (the publisher, signed in): gh for the open PRs, git for the maintainer's claude/* branches. With
# --github-dir: the files the Coordinator saved, and no gh process and no git read of GitHub. Either way a read that
# cannot be made is a FAIL, because a check that did not run must not look like a check that passed.
_SAVED_HELP = 'ask the Coordinator to save it again (shapes: GATES.md, "Saved GitHub reads")'
_read_at = {}   # saved file -> its modification time, for the age WARN

def github_unread(what, why):
    res('FAIL', f'GitHub reads could not run ({what}: {why}), so the check that the AC id is free in the open PRs did '
                'not run. Run signed in to gh, or pass --github-dir with the reads the Coordinator saved')

def full_list(n, where):
    """A list of exactly as many open PRs as one read asks for may be cut short, so it is not read as the whole list."""
    if n == _LIMIT:
        res('FAIL', f'{where} holds {n} open PRs, the number one read asks for (--limit {_LIMIT}), so it may be cut short and the '
                    'check that the AC id is free in the open PRs is not a pass. Read every page '
                    '(gh api --paginate) and pass the whole list with --github-dir')

def branches_unread(what, p):
    res('FAIL', f"the maintainer's claude/* branches could not be read ({what}: exit {p.returncode}: {p.stderr.strip()[:200]}), so "
                'the check that the AC id is free in his recent branches did not run. Run where his repository can be '
                'reached, or pass --github-dir with the reads the Coordinator saved')

def branch_unread(name, what, p):
    res('FAIL', f"the maintainer's branch {name} was fetched and then could not be read ({what}: exit {p.returncode}: "
                f'{p.stderr.strip()[:200]}), so whether it takes the AC id is not known')

def git_read(args, unread, *named):
    """stdout of one git read of the maintainer's branches; None after the FAIL unread(*named, what, process) records."""
    p = subprocess.run(['git', *args], cwd=W, capture_output=True, text=True)
    if p.returncode:
        return unread(*named, 'git ' + args[0], p)
    return p.stdout

def gh_read(args):
    """stdout of one gh call; None after a FAIL when gh is absent, signed out or fails. args: fixed words, REPO, an int.
    Under NO_FETCH=1 no gh process is started, whoever calls: the callers below print an N/A line and do not come here."""
    what = 'gh ' + ' '.join(args[:3])
    if G.NO_FETCH:
        return github_unread(what, 'NO_FETCH=1: gh is never called on a repository with no remote')
    try:
        p = subprocess.run(['gh', *args], capture_output=True, text=True)
    except OSError as e:
        return github_unread(what, f'gh did not start: {e}')
    if p.returncode:
        return github_unread(what, f'exit {p.returncode}: {p.stderr.strip()[:200]}')
    return p.stdout

def saved_text(rel):
    """The text of one saved read inside --github-dir; None after a FAIL that names the file."""
    path = os.path.join(GH_DIR, rel)
    try:
        real = G.safe_path(path, [GH_DIR])   # a path named in branches.json must stay inside the folder
        with open(real, encoding='utf-8') as f:
            text = f.read()
        _read_at[path] = os.path.getmtime(real)
    except (G.GateError, OSError, UnicodeDecodeError) as e:
        res('FAIL', f'saved GitHub read {path} is missing or unreadable ({type(e).__name__}: {str(e)[:120]}); {_SAVED_HELP}'
                    + ('. NO-REMOTE.md is in the folder: scripts/save_reads.py writes the empty lists and their receipts for a '
                       'repository with no remote, so run it again' if _no_remote() else ''))
        return None
    return text

def _no_remote():
    """True when the saved reads say the repository has no remote: --github-dir holds NO-REMOTE.md, which
    scripts/save_reads.py writes under NO_FETCH=1 beside two empty lists, each with a receipt of 0."""
    return bool(GH_DIR) and os.path.isfile(os.path.join(GH_DIR, 'NO-REMOTE.md'))


def as_json(text):
    try:
        return json.loads(text)
    except ValueError:
        return None

def prs_shape(v):
    """True for a list of objects that each have an integer "number" and "files": a list of objects with a "path"."""
    return isinstance(v, list) and all(
        isinstance(p, dict) and type(p.get('number')) is int and isinstance(p.get('files'), list)
        and all(isinstance(x, dict) and isinstance(x.get('path'), str) for x in p['files']) for p in v)

def branches_shape(v):
    """True for a list of objects with "name" (branch), "sha" (its tip), "committed" (the tip's commit time, Unix
    seconds) and "story_diff" (null when the branch leaves the story file alone, else a path inside the folder)."""
    return isinstance(v, list) and all(
        isinstance(b, dict) and isinstance(b.get('name'), str) and bool(G.REF_RE.fullmatch(b['name']))
        and isinstance(b.get('sha'), str) and bool(G.SHA_RE.fullmatch(b['sha'])) and type(b.get('committed')) is int
        and 'story_diff' in b and (b['story_diff'] is None or (isinstance(b['story_diff'], str) and bool(b['story_diff'])))
        for b in v)

def saved_json(rel, shape, want):
    """A saved JSON read that passes shape(); None after a FAIL that names the file."""
    text = saved_text(rel)
    if text is None: return None
    v = as_json(text)
    if not shape(v):
        res('FAIL', f'saved GitHub read {os.path.join(GH_DIR, rel)} is not {want}; {_SAVED_HELP}')
        return None
    return v

def receipt(rel):
    """What the receipt of one saved read says: the text of <file>.exit, where the Coordinator wrote the exit status of
    the command that made the file. None when there is no receipt; '?' when it is there and cannot be read."""
    path = os.path.join(GH_DIR, rel + '.exit')
    if not os.path.lexists(path): return None
    try:
        with open(G.safe_path(path, [GH_DIR]), encoding='utf-8') as f:
            return f.read().strip() or '?'
    except (G.GateError, OSError, UnicodeDecodeError):
        return '?'

def saved_list(rel, shape, want):
    """A saved JSON list whose read is known to have worked; None after a FAIL that names the file. A list that is
    not empty and has no receipt is taken as it is. An empty one needs its receipt: an empty file written after a
    failed command reads the same as "none"."""
    v, r, path = saved_json(rel, shape, want), receipt(rel), os.path.join(GH_DIR, rel)
    if r is not None and r != '0':
        res('FAIL', f'saved GitHub read {path} has a receipt ({path}.exit) that says its read failed (it holds {r[:20]!r}, not 0), '
                    f'so the list is not used, whatever it holds; {_SAVED_HELP}')
        return None
    if v == [] and r is None:
        res('FAIL', f'saved GitHub read {path} is an empty list with no receipt ({path}.exit holding 0), so "none" cannot be '
                    f'told from a read that failed; {_SAVED_HELP}')
        return None
    return v

def saved_story_diff(rel):
    """A saved diff that changes the story file; None after a FAIL that names the file."""
    d = saved_text(rel)
    if d is None: return None
    if not any(l.startswith('diff --git ') and l.endswith(' b/' + STORY) for l in d.split('\n')):
        res('FAIL', f'saved GitHub read {os.path.join(GH_DIR, rel)} is not a diff that changes {STORY} '
                    f'(no "diff --git" line for it); {_SAVED_HELP}')
        return None
    return d

def whole_file(rel, d):
    """(the story file's lines on the branch as far as the diff shows them, [(0-based line number, added line)]) from a
    saved branch diff; None after a FAIL. The story a line belongs to is the heading above it, so the diff must be one
    file and one hunk that starts at line 1 (git diff -U100000)."""
    lines = d.split('\n')
    at = [i for i, l in enumerate(lines) if l.startswith('@@')]
    start = lines[at[0]].split(' ')[2:3] if at else []
    if len(at) != 1 or sum(l.startswith('diff --git ') for l in lines) != 1 or not start or start[0].split(',')[0] not in ('+1', '+0'):
        res('FAIL', f'saved GitHub read {os.path.join(GH_DIR, rel)} is not one hunk of {STORY} starting at line 1, so the '
                    f'story above each added line cannot be told; save it with "git diff -U100000"; {_SAVED_HELP}')
        return None
    btext, added = [], []
    for l in lines[at[0] + 1:]:
        if l[:1] == '+': added.append((len(btext), l[1:]))
        if l[:1] in ('+', ' '): btext.append(l[1:])
    return btext, added

def clash_pairs(story_diff, head_story, title_us):
    """(pairs, unknown) for check 2's open-PR and branch reads. pairs: (us, ac) for each AC id the story diff adds, its
    story read from the heading above the added line in the head's story file, as new_labels reads it; the title's US
    id, when it names one, is paired with each added AC id too. unknown: the added AC ids with no story either way.
    Why (2026-12-04, self-run R20261204-2 D-21, owner's decision): the story id came from the title only, so a title
    with an AC id and no US id ran neither clash check and said nothing."""
    owner, pairs, n = story_of_lines(head_story), set(), 0
    for l in story_diff.splitlines():
        h = re.match(r'@@ -\d+(?:,\d+)? \+(\d+)', l)
        if h:
            n = int(h.group(1)); continue
        if l.startswith('+') and not l.startswith('+++'):
            for ac in re.findall(r'\bAC(\d+[a-z]?)\b', l[1:].split(':')[0]):
                if owner.get(n): pairs.add((owner[n], ac))
            n += 1
    ids = sorted(set(re.findall(r'\bAC(\d+[a-z]?)\b', ' '.join(l[1:].split(':')[0] for l in story_diff.splitlines()
                                                              if l.startswith('+') and not l.startswith('+++')))))
    pairs |= {(title_us, ac) for ac in ids if title_us}
    return sorted(pairs), [ac for ac in ids if not any(a == ac for _, a in pairs)]

def pr_clash(number, d):
    for us, ac in story_pairs:
        if re.search(rf'^\+\s*[-*]?\s*\**AC{ac}\b', d, re.M) and re.search(rf'\bUS-{us}\b', d):  # label at line start only (2026-11-27: '+... US-16 AC2a' inside another AC is a reference, not a claim)
            res('FAIL', f'open PR #{number} also adds a line with AC{ac} in a US-{us} story diff')

def branch_clash(name, btext, added):
    """btext: the branch's story file as lines; added: (0-based line number in it, text) for each line the branch adds."""
    heads = [(i, m.group(1)) for i, l in enumerate(btext) for m in [re.match(r'^#+ .*?\bUS-(\d+)\b', l)] if m]
    def story_at(i):  # the US id whose section holds 0-based line i of the branch's story file
        prev = [u for j, u in heads if j <= i]
        return prev[-1] if prev else None
    for i, line in added:
        for us, ac in story_pairs:
            if re.match(rf'^\s*[-*]?\s*\**AC{ac}\b', line) and story_at(i) == us:
                res('FAIL', f"Brad's branch {name} adds US-{us} AC{ac} in the story; it will take the id first")


us_in_title = re.findall(r'\bUS-(\d+)\b', title)
us = us_in_title[0] if us_in_title else None
story_pairs = []   # (us, ac) the clash checks of check 2 look for; set with check 2 (clash_pairs)
_story_on = bool(STORY) and base is not None
main_story = None
if base is None:
    pass                                # the one FAIL above names the story-id checks among what did not run
elif not STORY:
    for _which in ('check 1, the title, the story and the tests agree on the AC id',
                   'check 2, the AC id is free on the base, in the open PRs and in the maintainer\'s recent branches',
                   'check 4, each AC example appears in a changed test'):
        res('N/A', f'{G.NA_STORY}: {_which}')
else:
    _ms = subprocess.run(['git', 'show', f'{BASE}:{STORY}'], cwd=W, capture_output=True, text=True)
    if _ms.returncode:
        _story_on = False
        res('FAIL', f'the story file {STORY} is not on {BASE} ({_ms.stderr.strip()[:160]}), so the story-id checks (1, 2 and 4) '
                    'did not run and this is not a pass. Set STORY_FILE to its path, or to the word none when this repository '
                    'has no story file')
    else:
        main_story = _ms.stdout

if _story_on:
    ac_in_title = re.findall(r'\bAC(\d+[a-z]?)\b', title)
    # 1. title, story, tests and comments agree on the AC id
    if not ac_in_title:
        res('WARN', 'title names no AC id')
    for ac in ac_in_title:
        if added_ac and ac not in ac_ids_story:
            res('FAIL', f'title says AC{ac} but the story diff adds {["AC"+x for x in ac_ids_story]}')
    for ac in ac_in_title:
        hits = [f for f in test_files if re.search(rf'\bAC{ac}\b', open(f'{W}/{f}', errors='ignore').read())]
        if test_files and not hits:
            res('FAIL', f'no changed test file names AC{ac}')
    for f in files:
        if f == STORY: continue
        for l in sh([*_NL.GIT_READ, *DIFF_U0, f'{base}...HEAD', '--', f':(literal){f}'], cwd=W).splitlines():
            if l.startswith('+') and not l.startswith('+++'):
                for ac in re.findall(r'\b(?:US-\d+ )?AC(\d+[a-z]?)\b', l):
                    if ac_in_title and ac not in ac_in_title and ac not in ac_ids_story:
                        res('WARN', f'{f} adds a line naming AC{ac}, not the title AC (check it is a reference, not a stale id): {l[1:80].strip()}')

    # 2. AC id free on main, open PRs, recent claude/* branches
    _head_story = sh(['git', 'show', f'HEAD:{STORY}'], cwd=W, check=False) if STORY in files else ''
    _base_story = sh(['git', 'show', f'{base}:{STORY}'], cwd=W, check=False) if STORY in files else ''
    for _us, _ac in taken_labels(story_diff, _head_story, _base_story, main_story):
        res('FAIL', f'US-{_us} AC{_ac} already exists on {BASE}; pick the next free id or a letter suffix')
    story_pairs, _no_story = clash_pairs(story_diff, _head_story, us)
    for _ac in _no_story:
        res('WARN', f'the story diff adds AC{_ac} under no US heading and the title names no US id, so whether an open PR '
                    "or the maintainer's recent branches take the same id could not be checked; name the US id in the title "
                    'or add the line under its story heading')
    _LIMIT = 200   # what one read asks for, here and in the Coordinator's saved read
    _LIST = ['pr', 'list', '-R', REPO, '--state', 'open', '--limit', str(_LIMIT), '--json', 'number,files']
    if GH_DIR:
        prs = saved_list('open-prs.json', prs_shape, 'a JSON list of objects with an integer "number" and "files" (a list of objects with a "path")')
    elif G.NO_FETCH:   # no gh under NO_FETCH=1: the open PRs are not read
        prs = None
        res('N/A', 'open PRs not read (NO_FETCH=1): gh is never called on a repository with no remote, so check 2 does not '
                   'cover the open PRs. Pass --github-dir with the reads scripts/save_reads.py wrote for the run, and "none, '
                   'by fact" is checked from them')
    else:
        _raw = gh_read(_LIST)
        prs = as_json(_raw) if _raw is not None else None
        if _raw is not None and not prs_shape(prs):
            prs = github_unread('gh pr list', 'its output is not the JSON list of number and files that was asked for')
    full_list(len(prs or []), os.path.join(GH_DIR, 'open-prs.json') if GH_DIR else 'gh pr list')
    for p in prs or []:
        if p['number'] == a.pr or not any(x['path'] == STORY for x in p['files']): continue
        d = saved_story_diff(f'pr-diffs/{p["number"]}.diff') if GH_DIR else gh_read(['pr', 'diff', str(int(p['number'])), '-R', REPO])
        if d is not None: pr_clash(p['number'], d)
    if GH_DIR:
        brs = saved_list('branches.json', branches_shape, 'a JSON list of objects with "name", "sha", "committed" (integer Unix seconds) and "story_diff" (null or a path inside the folder)')
        if _no_remote() and prs is not None and brs is not None:
            # A repository with no remote: the two lists are empty, by fact, and each receipt says 0 (an empty list
            # with no receipt already failed above). A list that holds something contradicts NO-REMOTE.md.
            if prs or brs:
                res('FAIL', f'{os.path.join(GH_DIR, "NO-REMOTE.md")} says this repository has no remote, yet open-prs.json holds '
                            f'{len(prs)} and branches.json {len(brs)} entries: one of the two is wrong, so the check that the AC id '
                            f'is free is not a pass; {_SAVED_HELP}')
            else:
                res('INFO', 'the saved reads say this repository has no remote (NO-REMOTE.md): open PRs none and the '
                            "maintainer's branches none, by fact, each list with a receipt of 0")
        for b in brs or []:
            if b['committed'] < time.time() - 7 * 86400 or b['story_diff'] is None: continue
            d = saved_story_diff(b['story_diff'])
            parts = whole_file(b['story_diff'], d) if d is not None else None
            if parts: branch_clash(f'brad/{b["name"]} (saved at {b["sha"][:9]})', *parts)
        if _read_at:
            _oldest = min(_read_at, key=_read_at.get)
            _age = int((time.time() - _read_at[_oldest]) / 60)
            if _age > a.github_max_age_min:
                res('WARN', f'the saved GitHub reads are {_age} min old ({_oldest}; limit {a.github_max_age_min} min): an AC id may '
                            'have been taken since. Ask the Coordinator for fresh reads if that matters for this fix')
    elif G.NO_FETCH:   # no fetch under NO_FETCH=1: the maintainer's branches are not read
        res('N/A', "fetch not run (NO_FETCH=1): the maintainer's recent claude/* branches were not read, so check 2 "
                   'covers the base only')
    else:
        # A read of his branches that fails is a FAIL (2026-12-01; before, each failure skipped the check in silence).
        refs = git_read(['ls-remote', REPO_URL, 'refs/heads/claude/*'], branches_unread)
        br = [r.split('\t')[1] for r in (refs or '').split('\n') if '\t' in r]
        _refspecs = [f'+{b}:refs/remotes/brad/{b[len("refs/heads/"):]}' for b in br]
        if br and git_read(['fetch', '-q', REPO_URL] + _refspecs, branches_unread) is not None:
            for b in br:
                name = 'brad/' + b[len('refs/heads/'):]
                age = (git_read(['log', '-1', '--format=%ct', name], branch_unread, name) or '').strip()
                if not age or int(age) < int(sh(['date', '+%s']).strip()) - 7 * 86400: continue
                d = git_read([*DIFF_U0, f'{BASE}...{name}', '--', STORY], branch_unread, name)
                if not d or not d.strip(): continue
                if not any(l.startswith('+') and not l.startswith('+++') for l in d.split('\n')): continue   # adds no line
                btext = git_read(['show', f'{name}:{STORY}'], branch_unread, name)
                if btext is None: continue
                btext = btext.split('\n')
                for hunk in re.finditer(r'^@@ -\S+ \+(\d+)(?:,(\d+))? @@.*\n((?:[-+].*\n?)*)', d, re.M):
                    start = int(hunk.group(1)) - 1
                    added = [l[1:] for l in hunk.group(3).split('\n') if l.startswith('+')]
                    branch_clash(name, btext, [(start + k, line) for k, line in enumerate(added)])

    # 4. AC examples appear in a test
    tests_text = '\n'.join(open(f'{W}/{f}', errors='ignore').read() for f in test_files)
    for l in added_ac:
        for ex in re.findall(r'`([^`]{2,30})`|"([^"]{2,30})"', l):
            ex = next(x for x in ex if x)
            if re.search(r'\.(tsx?|jsx?|mjs|md|json|swift)$', ex): continue
            if ex.lower() not in tests_text.lower():
                res('WARN', f'AC example "{ex}" does not appear in any changed test file')

# 9b. readers of a changed shared rule (the first repository's shared health logic, by its path)
_SHARED = 'packages/health-core/src'
if base is not None:
    if any(f.startswith(_SHARED + '/') and not re.search(r'\.test\.tsx?$', f) for f in files):
        ct = open(claims_p, errors='ignore').read() if os.path.exists(claims_p) else ''
        if not re.search(r'^#+\s*readers\b', ct, re.I | re.M):
            res('FAIL', 'shared health logic changed: claims.md needs a "## Readers" section listing every reader of the '
                        'changed rule (plan, reminders, form, upload, iPhone engine, MCP/CLI) and the test that makes them agree')
    elif subprocess.run(['git', 'cat-file', '-e', f'{base}:{_SHARED}'], cwd=W, capture_output=True).returncode:
        res('N/A', f'this repository has no {_SHARED} on the base, so the "## Readers" rule for a change to shared health logic does not apply')

sys.exit(report())
