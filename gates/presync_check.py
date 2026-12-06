#!/usr/bin/env python3
"""presync_check.py: run before dispatching an agent onto a worktree and before every push (2026-11-28; any
repository since 2026-12-01).

Lessons from the 2026-11-26/28 pipeline (Austin approved the loop changes 2026-11-28):
- #1968: a repair agent found its worktree three commits behind the live PR head.
- #2262: a push conflicted with a main that had moved an hour earlier (#2287), and CI then failed on
  tests/declared-dependencies.test.ts, a repo-wide scanner no checker had run.

Checks, in order (each FAIL is printed; exit 1 if any). The general ones run first, on any repository:
  1. the worktree is clean (tracked files).
  2. --state STATE.json or --head SHA: that head == worktree HEAD.
  3. the base is fetched (N/A under NO_FETCH=1; a fetch that should run and fails is a FAIL) and resolves.
  4. HEAD merges with the base (git merge-tree); conflicting paths are listed.
Then the ones written for one setup; each that does not apply prints a line starting "N/A: " with the reason:
  5. --pr N: the live PR head is an ancestor of HEAD (a fast-forward push), or equal to it. Under NO_FETCH=1 no gh
     process is started and this prints an N/A line.
  6. the import boundary of the first repository (widget-src/src never imports standalone/).
  7. unless --no-tests or SCANNER_TESTS=none: the repo-wide scanner tests pass at HEAD, run with vitest
     --maxWorkers=2. A failure that also fails on the base is reported as KNOWN, not FAIL (checked only for the
     failing files).
The last line is the summary "presync_check: N FAIL, M WARN, K N/A; HEAD <sha>; <base> <sha>", also when the script
stops early (a bad argument, a failed git command): each of those prints its own FAIL line first.

Settings (environment; unset keeps the first repository's value; GATES.md, "On another repository"): BASE_REF
(default upstream/main), NO_FETCH (1: nothing is fetched and gh is never called), SCANNER_TESTS (comma-separated paths, * allowed, relative
to the worktree; the word none when the repository has none), UPSTREAM_REPO (the default of --repo).

Usage: presync_check.py --worktree W [--state STATE.json] [--head SHA] [--pr N] [--no-tests] [--repo OWNER/NAME]
"""
import argparse, glob, json, os, subprocess, sys, tempfile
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
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # callers run python3 -I
import gates as G  # noqa: E402  (safe_path / checked: the arguments are agent-chosen)
import netloc as NL  # noqa: E402  (GIT_READ: the one start of a git read whose output is parsed)

ROOT = os.environ.get('ROOT', os.path.expanduser('~/Projects/roadmap-contributions'))   # public kit: local paths come from env
NODE_BIN = G.NODE_BIN   # NODE_BIN_DIR when set, else $ROOT/tools/node22 (gates.py)
BASE = G.BASE_REF
out = []
head = main = None


def res(level, msg):
    out.append((level, msg))


def report():
    """Print every result, then the summary line; 1 when a FAIL was recorded. Every way out of this script ends here."""
    for l, m in out:
        print(f'{l}: {m}')
    fails = sum(l == 'FAIL' for l, _ in out)
    print(f'presync_check: {fails} FAIL, {sum(l == "WARN" for l, _ in out)} WARN, {sum(l == "N/A" for l, _ in out)} N/A; '
          f'HEAD {(head or "unknown")[:12]}; {BASE} {(main or "unresolved")[:12]}')
    sys.stdout.flush()
    return 1 if fails else 0


def stop(msg, code=1):
    """A stop this script chooses (bad argument, failed git or gh command): a FAIL line, the summary line, exit 1."""
    res('FAIL', f'presync_check could not run to the end, so this is not a pass: {msg}')
    report()
    sys.exit(code)


def _crash(kind, err, tb):
    """An error nothing handles (a STATE.json that is not JSON): the traceback, a FAIL line, the summary line."""
    import traceback
    traceback.print_exception(kind, err, tb)
    res('FAIL', f'presync_check stopped on an error it does not handle ({kind.__name__}: {err}), so this is not a pass')
    report()


sys.excepthook = _crash


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        stop(f'bad arguments: {message}', 2)


ap = _Parser()
ap.add_argument('--worktree', required=True)
ap.add_argument('--state')
ap.add_argument('--head', help='expected head, used in place of the STATE.json head (a repair checks its new commit before it writes STATE.json last)')
ap.add_argument('--pr', type=int, default=0)
ap.add_argument('--no-tests', action='store_true')
ap.add_argument('--repo', default=G.UP, help='the GitHub repository (default: the UPSTREAM_REPO setting)')
a = ap.parse_args()
try:
    G.check_settings()
    W = G.safe_path(a.worktree)
    STATE = G.safe_path(a.state) if a.state else None
    REPO = G.REPO_RE.fullmatch(G.checked(a.repo, G.REPO_RE, 'repo')).group(0)   # the text the pattern matched
    WANT = G.checked(a.head.lower(), G.SHA_RE, 'head') if a.head is not None else None
except G.GateError as e:
    stop(str(e))
ENV = {k: v for k, v in os.environ.items() if k not in ('GIT_CONFIG_GLOBAL', 'GIT_CONFIG_NOSYSTEM', 'NODE_ENV')}
ENV.update(PATH=G.suite_path(), TZ='UTC', CI='1')   # NODE_BIN, then EXTRA_PATH when set (self-run R20261205-4 D-7)


def sh(args, cwd=W, check=True):
    try:
        p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, env=ENV)
    except OSError as e:
        stop(f'command did not start: {" ".join(args[:3])}: {e}')
    if check and p.returncode:
        stop(f'command failed: {" ".join(args)}: {p.stderr.strip()[:300]}')
    return p


# ===== General checks: they read only the worktree, so they run on any repository and before any fetch.
head = sh(['git', 'rev-parse', 'HEAD']).stdout.strip()
# Plain git, as the user's own `git status` (self-run R20261205-4 D-46, review repair): the user's attributes file
# (core.attributesFile) wrote the checkout, so it reads it back; without it a clean eol=crlf checkout reads as changed.
if sh(['git', 'status', '--porcelain', '--untracked-files=no']).stdout.strip():
    res('FAIL', 'worktree has uncommitted changes to tracked files')

if WANT:   # 2026-11-30: full or short sha; it must name the worktree HEAD
    if not head.startswith(WANT):
        res('FAIL', f'--head {WANT[:12]} != worktree HEAD {head[:12]}')
    if STATE: res('INFO', 'STATE.json head not compared (--head given)')
elif STATE:
    st = json.load(open(STATE))
    if st.get('head') != head:
        res('FAIL', f'STATE head {str(st.get("head"))[:12]} != worktree HEAD {head[:12]}')

# ===== The base: fetched unless NO_FETCH=1, then resolved. A fetch that should run and cannot is a FAIL, and the
# ===== base is then read as it stands locally so the merge check below still runs.
plan = G.fetch_plan(BASE)
if plan[0] == 'na':
    res('N/A', plan[1])
elif plan[0] == 'error':
    res('FAIL', f'the base was not fetched: {plan[1]}')
else:
    f = sh(['git', 'fetch', '-q', plan[1]], check=False)
    if f.returncode:
        res('FAIL', f'the base was not fetched (git fetch -q {plan[1]}: {f.stderr.strip()[:200]}), so {BASE} may be stale or '
                    'missing. Set BASE_REF to the ref the fix was cut from, and NO_FETCH=1 when this repository has no remote')
main = G.resolve(W, BASE)
if main is None:
    res('FAIL', f'the base {BASE} does not name a commit in {W}, so the merge check, the import boundary and the scanner '
                'tests did not run and this is not a pass. Set BASE_REF to the ref or sha the fix was cut from')
    sys.exit(report())

mt = sh([*NL.GIT_READ, 'merge-tree', '--write-tree', '--name-only', main, head], check=False)
if mt.returncode:
    paths = [l for l in mt.stdout.splitlines()[1:] if l and not l.startswith(('Auto-merging', 'CONFLICT'))]
    res('FAIL', f'HEAD conflicts with {BASE} {main[:12]} in: {", ".join(paths[:10]) or mt.stdout[-300:]} '
                f'(merge {BASE} into the branch as a normal merge commit, then rerun the touched tests)')

# ===== Checks written for one setup. Each that does not apply prints an N/A line with the reason.
if a.pr and G.NO_FETCH:   # no gh under NO_FETCH=1: the live PR head is not read
    res('N/A', f'live head of PR #{a.pr} not read (NO_FETCH=1): gh is never called on a repository with no remote, so '
               'whether the push would be a fast-forward was not checked')
elif a.pr:
    live = sh(['gh', 'pr', 'view', str(int(a.pr)), '-R', REPO, '--json', 'headRefOid', '-q', '.headRefOid']).stdout.strip()
    if live == head:
        res('INFO', f'PR #{a.pr} live head already equals HEAD {head[:12]} (nothing to push)')
    elif not G.SHA_RE.fullmatch(live):
        res('FAIL', f'gh gave {live[:60]!r} as the live head of PR #{a.pr}, not a sha')
    elif sh(['git', 'cat-file', '-e', live], check=False).returncode:
        res('FAIL', f'live PR head {live[:12]} is not in this repo: fetch the PR branch before building on it')
    elif sh(['git', 'merge-base', '--is-ancestor', live, head], check=False).returncode:
        res('FAIL', f'live PR head {live[:12]} is not an ancestor of HEAD {head[:12]}: the push would not be a fast-forward '
                    '(rebuild on the live head; never force-push)')

# 4b. Import boundary (2026-11-28, lazyskills backtest: #2262's first head had widget-src/src importing
# widget-src/standalone, which the repo says never happens; Brad sent it back). A src import of standalone that
# is new against the base fails.
BOUNDARY = r"""from ['"](\.\./)+standalone/|import\(['"](\.\./)+standalone/|require\(['"](\.\./)+standalone/"""


def boundary_hits(rev):
    """{(path, line)} for each src import of standalone/ at rev: its file and its whole line, kept as a pair (self-run
    R20261205-4 D-17 and its review repair), so a colon in either is part of it and no two hits share a key. git
    grep -z writes each hit as 'rev:path', NUL, the line number, NUL, the line, newline: a name may hold a newline and
    a line may hold a NUL, so each hit is read field by field. A grep that fails (exit 2 or more), or a hit it does
    not write so, stops the gate, since it is not "no import"."""
    g = sh([*NL.GIT_READ, 'grep', '-z', '-n', '--text', '-E', BOUNDARY, rev, '--', 'widget-src/src', ':!*.test.*',
            ':!**/__tests__/**'], check=False)
    if g.returncode > 1:
        stop(f'the import boundary could not be read at {rev[:12]} (git grep: {g.stderr.strip()[:200]})')
    hits, out, i = set(), g.stdout, 0
    while i < len(out):
        a = out.find('\0', i)
        b = out.find('\0', a + 1) if a >= 0 else -1
        e = out.find('\n', b + 1) if b >= 0 else -1
        name, n = out[i:a], out[a + 1:b]
        if e < 0 or not name.startswith(f'{rev}:') or not n.isdigit():
            stop(f'the import boundary could not be read at {rev[:12]}: git grep wrote {out[i:i + 120]!r}')
        hits.add((name[len(rev) + 1:], out[b + 1:e].strip()))
        i = e + 1
    return hits


if sh(['git', 'cat-file', '-e', f'{head}:widget-src/src'], check=False).returncode:
    res('N/A', 'this repository has no widget-src/src at HEAD, so the import boundary (src never imports standalone/) does not apply')
else:
    new_hits = sorted(boundary_hits(head) - boundary_hits(main))
    if new_hits:
        # Each hit on this one line (self-run R20261205-4 D-2, review repair): a name or a line with a line break or
        # another control character is written in git's quoted form.
        res('FAIL', 'new widget-src/src import of standalone/ (src must not import standalone): '
                    + '; '.join(f'{NL.quoted(p)}:{NL.quoted(t)}' for p, t in new_hits[:5]))


def vitest(cwd, files):
    """(the files that failed, '') from a vitest run of these files in cwd, or (None, why) when the run is
    could_not_run, which counts as a fail (docs/quality-gates.md, "Three outcomes"; 2026-12-04, as publisher/new_pr.py
    suite_ok): no JSON report; a report with no test result (an empty or missing testResults list, a result that is
    not an object); no file failed and numTotalTests or numPassedTests is 0; a file given that the report does not
    list; or a file listed with a status other than failed and no test that passed (vitest's JSON reporter lists a
    file whose tests were all skipped as passed). Only status failed is a failure. File names are compared by real
    path (2026-12-04, self-run R20261204-2 D-8): node reports the real path of a folder reached through a symlink, as
    the default temp folders on macOS are (/var -> private/var, /tmp -> private/tmp)."""
    js = tempfile.NamedTemporaryFile(suffix='.json', delete=False).name
    p = subprocess.run(['node', 'node_modules/vitest/vitest.mjs', 'run', *files, '--maxWorkers=2', '--reporter=json',
                        f'--outputFile={js}'], cwd=cwd, capture_output=True, text=True, env=ENV)
    try:
        data = json.load(open(js))
    except (OSError, ValueError):
        return None, p.stdout[-800:] + p.stderr[-800:]
    results = data.get('testResults') if isinstance(data, dict) else None
    if (not isinstance(results, list) or not results
            or not all(isinstance(r, dict) and isinstance(r.get('name'), str) for r in results)):
        return None, 'the report holds no test result (testResults empty, missing or not a list of results)'

    real = os.path.realpath(cwd)

    def rel(name):
        return os.path.relpath(os.path.realpath(os.path.join(real, name)), real)

    failed, ran = set(), set()
    for r in results:
        tests = r.get('assertionResults')
        if r.get('status') == 'failed':
            failed.add(rel(r['name']))
        elif r.get('status') == 'passed' and (not isinstance(tests, list) or any(
                isinstance(t, dict) and t.get('status') == 'passed' for t in tests)):
            ran.add(rel(r['name']))
    if not failed and (data.get('numTotalTests', 1) == 0 or data.get('numPassedTests', 1) == 0):
        return None, 'the report counts no test that passed (numTotalTests or numPassedTests is 0)'
    not_run = [f for f in files if rel(f) not in failed | ran]
    if not_run:
        return None, f'no test ran in {", ".join(not_run)} (not in the report, or no test in it passed)'
    return sorted(failed), ''


def scanner_files():
    """The files the SCANNER_TESTS setting names that exist in the worktree, in the order given; a name with * is a
    glob. Each path must stay inside the worktree."""
    found = []
    for t in G.SCANNER_TESTS:
        hits = sorted(glob.glob(os.path.join(W, t))) if '*' in t else ([os.path.join(W, t)] if os.path.exists(os.path.join(W, t)) else [])
        for h in hits:
            rel = os.path.relpath(G.safe_path(h, [W]), W)
            if rel not in found:
                found.append(rel)
    return found


if a.no_tests:
    res('N/A', 'scanner tests not run (--no-tests)')
elif G.NO_SCANNER_TESTS:
    res('N/A', 'no repo-wide scanner tests on this repository (SCANNER_TESTS=none)')
else:
    try:
        files = scanner_files()
    except G.GateError as e:
        stop(str(e))
    # Set or left at the default list, a list that names no file is a FAIL (2026-12-04): vitest given no file runs the
    # whole suite, which is not the scanner check.
    if not files:
        _which = '' if G.SCANNER_TESTS_SET else '; unset, so the default list'
        res('FAIL', f'SCANNER_TESTS names no file in this worktree ({", ".join(G.SCANNER_TESTS)}{_which}), so no scanner test ran; '
                    'name the files, or set SCANNER_TESTS=none when this repository has none')
        sys.exit(report())
    failed, err = vitest(W, files)
    if failed is None:
        res('FAIL', f'scanner tests did not run: {err}')
    elif failed:
        # Same files on the base, in a temporary detached worktree that shares node_modules.
        tmp = os.path.realpath(tempfile.mkdtemp(prefix='presync-main-'))
        sh(['git', 'worktree', 'add', '-q', '--detach', tmp, main])
        try:
            os.symlink(f'{W}/node_modules', f'{tmp}/node_modules')
            base_failed, base_err = vitest(tmp, failed)
        finally:
            sh(['git', 'worktree', 'remove', '--force', tmp], check=False)
        for f in failed:
            # A base run that is could_not_run says nothing about the base: the FAIL says so (review repair of D-1).
            if base_failed is None:
                res('FAIL', f'{f} fails at HEAD, and the same file could not run on {BASE} {main[:12]}, so whether it '
                            f'fails there too is not known: {" ".join(base_err.split())[-400:]}')
            elif f in base_failed:
                res('KNOWN', f'{f} fails at HEAD and on {BASE} {main[:12]} too (not this change)')
            else:
                res('FAIL', f'{f} fails at HEAD and passes on {BASE}: this change breaks a repo-wide scanner')
    else:
        res('INFO', f'{len(files)} scanner test files pass at HEAD')

sys.exit(report())
