#!/usr/bin/env python3
"""Publish one prepared fix as a NEW PR, under the 2026-11-04 quality gates (code-standard/QUALITY-GATES-2026-11-04.md,
Austin approved 2026-11-04). Publication authorized by Austin 2026-10-31 (queue confirmed bugs for fixes;
publish as they become ready). Backup of the previous version: new_pr.py.bak-20261104.

Usage: new_pr.py <folder> --gates-20261104 [--github-dir DIR]
                                                      dry run: every gate, prints the plan. A refusal does not end the
                                                      run: each gate that can still run does, and every refusal is
                                                      printed, then "new_pr: N REFUSED, M WARN, K N/A; <mode>".
       new_pr.py <folder> --gates-20261104 --go       gates again, push the branch, gh pr create, read back, ledger,
                                                      PUSHED. CI has not run yet: nothing is reported.
       new_pr.py <folder> --gates-20261104 --ci [--wait S]   poll the PR head's check runs (default 30 min): green ->
                                                      CI-GREEN + 'PR #N ready, head <sha>' in outbox.txt; red -> CI-RED.md
                                                      (KIND: untriaged; triaged by hand from the job logs); blocked ->
                                                      CI-BLOCKED.md; required jobs missing 30 min after the push ->
                                                      CI-INCOMPLETE.md; still pending -> exit 75. (2026-11-04b)
Without --gates-20261104 it refuses: the caller is a driver started before 2026-11-04 (restart it).
Folder: STATE.json {worktree, branch, head[, base]}, review*.md (latest APPROVE on head), adversary*.md (latest
ADVERSARY: CLEAR on head, no open blocking finding), brad-adversary.md, brad-adversary2.md, ... (the highest number
BRAD-ADVERSARY: CLEAR on head; any other brad-adversary*.md name is refused), no stop
file (STOP_FILES) and no switch file (TEXT-DEFERRED.md and LEGACY-NO-FIRST-TRY are refused in v0.9: no check is waived),
pr-title.txt, pr-body.md (no full-suite claim; "Prepared by $AGENT_NAME" line);
optional WAIT-FOR-PUSH, LOCAL-SUITE (opt-in old suite: suite.json + suite-head.txt at head). All gh/git calls are argv
lists. The in-review push guard is not needed for a new branch. Exit: 0 ok; 1 refused; 75 CI still pending.
Order: the gates that read only the fix folder and its worktree run first, before any fetch (not published, stop
files, switch files, worktree on the head and clean, the three checks on the exact head, the sign-off line, the words
check, the secret scan); then the fetch of the base, whose failure is its own refusal; then the gates that need the
base. Settings (environment; unset keeps the first repository's value; gates/GATES.md, "On another repository"):
BASE_REF, NO_FETCH (1: nothing is fetched and no gh process is started, here or in a gate this script runs; the dry
run runs every gate, --go and --ci are refused; the text gate is given the run's saved GitHub reads, $RUN/github or
the folder after --github-dir, when there are any, and prints an N/A line for each GitHub read when there are none),
STORY_FILE,
SCANNER_TESTS, UPSTREAM_REPO, PUBLISH (off: this copy never publishes, so --go is refused after every gate has run; a
value that is not on or off refuses --go too. The dry run is unchanged).
"""
import datetime, json, os, re, sys, unicodedata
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
ROOT = os.environ.get('ROOT', os.path.expanduser('~/Projects/roadmap-contributions'))   # public kit: local paths come from env
CS = os.path.join(ROOT, 'code-standard')
# Gates folder: GATES_DIR if set, else the kit layout (gates beside this folder), else the private run layout.
_KIT_GATES = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'gates')
GATES_DIR = os.environ.get('GATES_DIR') or (_KIT_GATES if os.path.exists(os.path.join(_KIT_GATES, 'gates.py'))
                                            else os.path.join(CS, 'publish-gates'))
sys.path.insert(0, GATES_DIR)
import gates as G  # noqa: E402
from gates import GateError, run  # noqa: E402
import pr_facts as PF  # noqa: E402  (2026-11-19: stale-prone facts generated at publish time)
import netloc as NL  # noqa: E402  (GIT_READ: the one start of a git read whose output is parsed)
import subprocess as sp  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PREPOST = os.path.join(GATES_DIR, 'prepost_check.py')
UP = G.UP
KNOWN = {'app/lib/matched-content.test.ts', 'tools/test-chatbot-matching.test.ts', 'ios/engine/blood-pressure.test.ts', 'app/lib/app-routes.server.test.ts'}
LEDGERS = os.environ.get('PUBLISH_LEDGER_DIR', HERE)   # where the ledgers and outbox live; default: beside this script
LEDGER = os.path.join(LEDGERS, 'published.jsonl')
CI_LEDGER = os.path.join(LEDGERS, 'ci.jsonl')
OUTBOX = os.path.join(LEDGERS, 'outbox.txt')
# A folder holding one of these is stopped (process.md 4.6 and 7; NO-TRIGGER, DUPLICATE and ALREADY-RULED are the
# Fixer's and Decider's "do not publish this" results). The file's presence is the refusal; its text is not read.
STOP_FILES = ('HOLD.md', 'PUSH-REFUSED.md', 'NOT-REPRODUCED.md', 'DECISION-NEEDED.md', 'PREREQ.md', 'SECURITY-ROUTE.md',
              'STALLED.md', 'NO-TRIGGER.md', 'DUPLICATE.md', 'ALREADY-RULED.md',
              # 2026-12-02: an item the line rule released from the private route (process.md 4.5) is not published
              # before the owner has read it. The Decider writes the file; the Coordinator deletes it on his logged word.
              'RELEASED-AWAITING-OWNER.md')
# Switch files of the earlier pipeline that let a failing check through. v0.9 honours neither: present = refused.
REFUSED_SWITCHES = ('TEXT-DEFERRED.md', 'LEGACY-NO-FIRST-TRY', 'LEGACY-NO-FIRST-TRY.md')
PUSHED_LEDGERS = [f'{CS}/round-{d}/pushed.jsonl' for d in ('20261031', '20261102', '20261103', '20261104')]


def ledger_rec(branch):
    if not os.path.exists(LEDGER):
        return None
    recs = [json.loads(l) for l in open(LEDGER) if l.strip()]
    recs = [r for r in recs if r['branch'] == branch]
    return recs[-1] if recs else None


def load_state(F):
    """(STATE.json, branch, head). Agents write this file, so the branch must be a plain ref name and the head a sha
    before either reaches git or gh."""
    st = json.load(open(f'{F}/STATE.json'))
    return st, G.checked(st['branch'], G.REF_RE, 'branch'), G.checked(st['head'], G.SHA_RE, 'sha')


def suite_ok(F, wt, head):
    """The opt-in local suite: suite.json at the head, every file passed or a known one rerun green. A report with no
    test result in it (an empty or missing testResults list, numTotalTests 0, a result that is not an object), or with
    no test that passed (numPassedTests 0, or every file's assertionResults holding none with status passed), is
    could_not_run, which counts as a fail (docs/quality-gates.md, "Three outcomes": an empty test selection is
    could_not_run, and vitest's JSON reporter lists a file whose tests were all skipped as passed)."""
    if open(f'{F}/suite-head.txt').read().strip() != head:
        raise GateError('LOCAL-SUITE: suite not at head')
    rep = json.load(open(f'{F}/suite.json'))
    results = rep.get('testResults') if isinstance(rep, dict) else None
    if (not isinstance(results, list) or not results or not all(isinstance(f, dict) for f in results)
            or rep.get('numTotalTests', 1) == 0 or rep.get('numPassedTests', 1) == 0
            or (all(isinstance(f.get('assertionResults'), list) for f in results)
                and not any(isinstance(a, dict) and a.get('status') == 'passed'
                            for f in results for a in f['assertionResults']))):
        raise GateError('LOCAL-SUITE: suite.json holds no test result that passed, so the suite could not run '
                        '(could_not_run counts as fail)')
    bad = []
    for f in results:
        if f['status'] == 'passed':
            continue
        rel = f['name'].split(wt.rstrip('/') + '/')[-1]
        lg = f'{F}/rerun-{os.path.basename(rel)}.log'
        if not (rel in KNOWN and os.path.exists(lg) and open(lg).readline().strip() == head and re.search(r'Tests\s+(\d+) passed \(\1\)', open(lg).read())):
            bad.append(rel)
    if bad:
        raise GateError(f'LOCAL-SUITE failures: {bad}')


def maintainer_pass_ok(F, head):
    """(ok, why) for the maintainer's-reviewer pass: the newest brad-adversary*.md must read 'BRAD-ADVERSARY: CLEAR' on
    line 1 and 'HEAD: <the full head>' on line 2 (the repo's own adversary prompt, run on the fix merged onto main).
    The reports are the series brad-adversary.md, brad-adversary2.md, brad-adversary3.md, ... (agents/maintainer-pass.md)
    with no gap, and the highest number is the newest. Any other brad-adversary*.md name (a date, a suffix, a copy, a 1
    or a leading zero), or a gap in the series, is refused, so which report is the newest is never a guess. The same
    rule holds for review*.md and adversary*.md (gates.report_series reads all three)."""
    ba, off = G.report_series(F, 'brad-adversary')
    if off:   # a name outside the series
        return False, off
    if not ba:
        return False, 'no brad-adversary*.md (the repo .claude/agents/adversary.md pass on the fix merged onto main)'
    lines = open(ba[-1]).read().splitlines() + ['', '']
    if lines[0].strip() != 'BRAD-ADVERSARY: CLEAR' or lines[1].strip() != f'HEAD: {head}':
        return False, f'{os.path.basename(ba[-1])} is not "BRAD-ADVERSARY: CLEAR" on HEAD {head[:12]}'
    return True, 'maintainer pass CLEAR on head'


class Report:
    """What one run found. A refusal does not end the run: every gate that can still run does, so one dry run shows
    everything that is wrong. Nothing is pushed while there is a refusal."""
    def __init__(self):
        self.refused, self.warns, self.nas, self.info = [], [], [], []

    def attempt(self, fn, *args):
        """fn(*args); a GateError (or a missing file, key or value) becomes a refusal and None is returned."""
        try:
            return fn(*args)
        except (GateError, OSError, KeyError, ValueError) as e:
            self.refused.append(str(e))
            return None

    def print(self, mode):
        for l in self.info:
            print(l)
        for l in self.nas:
            print(f'N/A: {l}')
        for l in self.warns:
            print(f'WARN: {l}')
        for l in self.refused:
            print(f'REFUSED: {l}')
        print(f'new_pr: {len(self.refused)} REFUSED, {len(self.warns)} WARN, {len(self.nas)} N/A; {mode}')
        sys.stdout.flush()


def not_published(branch):
    if ledger_rec(branch):
        raise GateError('already published')


def no_stop_file(F, f):
    if os.path.exists(f'{F}/{f}'):
        raise GateError(f'{f} present')


def no_switch_file(F, f):
    if os.path.exists(f'{F}/{f}'):
        raise GateError(f'{f} present: v0.9 does not honour it (nothing publishes with a failing check); remove the file and clear the checks')


def on_head(wt, head):
    if run(['git', 'rev-parse', 'HEAD'], wt) != head:
        raise GateError('worktree HEAD != STATE head')


def clean(wt):
    # Plain git, as the user's own `git status` (self-run R20261205-4 D-46, review repair): the user's attributes file
    # wrote the checkout, so it reads it back; without it a clean eol=crlf checkout reads as changed.
    if run(['git', 'status', '--porcelain', '--untracked-files=no'], wt):
        raise GateError('worktree dirty')


def review_clear(F, head):
    ok, why = G.latest_review_ok(F, head)
    if not ok:
        raise GateError('review check: ' + why)


def adversary_clear(F, head):
    ok, why = G.latest_adversary_ok(F, head)
    if not ok:
        raise GateError('adversary check: ' + why)


def maintainer_clear(F, head):
    ok, why = maintainer_pass_ok(F, head)
    if not ok:
        raise GateError('maintainer pass: ' + why)


def wait_for_push(F):
    if os.path.exists(f'{F}/WAIT-FOR-PUSH'):  # PR numbers whose round-repair push this body's wording depends on
        pushed = {json.loads(l)['pr'] for p in PUSHED_LEDGERS if os.path.exists(p) for l in open(p) if l.strip()}
        missing = [n for n in open(f'{F}/WAIT-FOR-PUSH').read().split() if int(n) not in pushed]
        if missing:
            raise GateError(f'waiting for round pushes of {missing} (body wording depends on them)')


def words_check(F, wt, head, base_sha):
    """No 'VERDICT:' line and no private harm class in the title, the body as written, or a commit message of the
    branch. The same two refusals as check 13 of prepost_check.py, made here before any fetch so a publisher that
    cannot reach a remote still makes them. Without a base the commit messages cannot be listed: that is said."""
    texts = [('title', open(f'{F}/pr-title.txt').read()), ('body', open(f'{F}/pr-body.md').read())]
    if base_sha:
        for c in run(['git', 'log', '--format=%h%x01%B%x00', f'{base_sha}..{head}'], wt).split('\0'):
            h, sep, m = c.strip().partition('\x01')
            if sep:
                texts.append((f'commit message {h}', m))
    bad = []
    for what, text in texts:
        bad += [f'{what} has a line starting "VERDICT:": {l[:60]!r}' for l in G.verdict_lines(text)]
        bad += [f'{what} names the private harm class ({h!r})' for h in G.harm_class_hits(text)]
    if bad:
        raise GateError('words check: ' + '; '.join(bad))
    return len(texts) - 2


def text_ok(title, body):
    """The sign-off line in the body; a title of 1 to 199 characters on one line: no line break and no control
    character of any kind (unicode categories Cc, Zl, Zp), since the title is posted and read back as one line."""
    if not G.AGENT_NAME or G.AGENT_NAME not in body or not title or len(title) >= 200:
        raise GateError('pr-body.md needs the "Prepared by $AGENT_NAME" line (AGENT_NAME must be set); title 1..199 chars')
    bad = sorted({f'U+{ord(c):04X}' for c in title if unicodedata.category(c) in ('Cc', 'Zl', 'Zp')})
    if bad:
        raise GateError(f'pr-title.txt must be one line of text: it holds a line break or control character ({", ".join(bad)})')


def added_lines_scan(wt, head):
    """The lines the branch adds, by the repository's own secret rules at the base; when it has no rules file, by the
    kit's shape rules, and the text then starts with a WARN line that says so. A base that cannot be read refuses."""
    return G.secret_check(wt, head)


def tree_scan(wt):
    """gitleaks over what could be pushed from the worktree (ignored files left out, and counted on an INFO line),
    and over the branch's own commits with allow comments not honoured, both by the
    rules at the base: the base's .gitleaks.toml and .gitleaksignore, never the branch's own copies. It fails closed
    without its binary or a base it can read; without a .gitleaks.toml at the base it runs with gitleaks' default
    rules and says so. Returns the scan's lines."""
    ok, lines = G.gitleaks_scan(wt)
    if not ok:
        raise GateError('\n'.join(lines))
    return lines


def secret_scan(R, wt, head):
    """Both secret scanners, each on its own, so one that cannot run does not keep the other from running; neither
    is ever skipped. Returns (the line the plan prints or None, the WARN texts, the INFO lines of the tree scan)."""
    sec, tree = R.attempt(added_lines_scan, wt, head), R.attempt(tree_scan, wt)
    warns = [l[6:] for l in (sec or '').splitlines() + (tree or []) if l.startswith('WARN: ')]
    infos = [l for l in tree or [] if l.startswith('INFO: ')]
    return (sec.splitlines()[-1] if sec and tree else None), warns, infos


def fetch_base(R, wt):
    """Fetch the base unless NO_FETCH=1. A fetch that should run and fails is its own refusal, reported after the
    folder gates; the base is then read as it stands locally so the later gates still run."""
    plan = G.fetch_plan()
    if plan[0] == 'na':
        R.nas.append(plan[1])
    elif plan[0] == 'error':
        raise GateError(f'the base was not fetched: {plan[1]}')
    else:
        try:
            run(['git', 'fetch', '-q', plan[1], plan[2]], wt)
        except GateError as e:
            raise GateError(f'the base {G.BASE_REF} was not fetched, so it may be stale or missing (set BASE_REF to the ref the '
                            f'fix was cut from, and NO_FETCH=1 when this repository has no remote): {e}')


def base_known(base_sha):
    if base_sha is None:
        raise GateError(f'the base {G.BASE_REF} does not name a commit in the worktree, so these did not run: commits above the '
                        'base, the merge check, the story checks and the generated facts. Set BASE_REF to the ref or sha the '
                        'fix was cut from')


def with_facts(wt, head, F, body):
    """The body with the generated block in place of its marker. Under NO_FETCH=1 no remote is read, and the block
    says the open PRs were not checked."""
    try:
        return PF.render(body, PF.build(wt, head, F, unread='NO_FETCH=1: no remote was read' if G.NO_FETCH else None))
    except (RuntimeError, OSError, sp.CalledProcessError) as e:
        raise GateError(f'generated facts: {e}')


def above_base(wt, head, base_sha):
    if int(run(['git', 'rev-list', '--count', f'{base_sha}..{head}'], wt) or 0) == 0:
        raise GateError(f'head has no commits above {G.BASE_REF}')


def merges(wt, head, base_sha):
    mt = sp.run([*NL.GIT_READ, 'merge-tree', '--write-tree', '--name-only', base_sha, head], cwd=wt, capture_output=True,
                text=True)
    if mt.returncode:
        raise GateError(f'conflicts with current {G.BASE_REF}:\n' + mt.stdout[-1500:])


def sub_gate(R, F, script, log, args):
    """Run one gate script, keep its whole output in the fix folder, show its summary line, refuse on a nonzero exit."""
    p = sp.run([sys.executable, '-I', os.path.join(os.path.dirname(PREPOST), script), *args], capture_output=True, text=True)
    open(f'{F}/{log}', 'w').write(p.stdout + p.stderr)
    name = script[:-3]
    last = [l for l in p.stdout.splitlines() if l.startswith(name + ': ')]
    R.info.append(f'{last[-1] if last else name + ": no summary line (the gate did not run)"}  [{F}/{log}]')
    if p.returncode:   # the gate's own lines are indented, so only this script's lines start with REFUSED, WARN or N/A
        raise GateError(f'{name} failed:\n' + '\n'.join('    ' + l for l in p.stdout[-1500:].splitlines()))


def not_on_origin(wt, branch, head):
    remote = run(['git', 'ls-remote', 'origin', f'refs/heads/{branch}'], wt).split()
    if remote and remote[0] != head:
        raise GateError(f'origin already has {branch} at {remote[0][:12]}')


def saved_reads(F, argv):
    """The folder of saved GitHub reads the text gate is given under NO_FETCH=1, or None. It is the folder after
    --github-dir when the caller names one, else the run's own github/ folder beside items/ (the fix folder is
    $RUN/items/<id>, so $RUN/github) when it holds open-prs.json. Under NO_FETCH=1 the text gate starts no gh process
    either way: with the folder it reads "none, by fact" from the saved lists, and without it it prints an N/A line
    for each read. With a remote this returns None and the gate reads GitHub itself, signed in, which is fresher than
    any saved read; --github-dir is then refused."""
    if '--github-dir' in argv:
        i = argv.index('--github-dir')
        if i + 1 >= len(argv):
            raise GateError('--github-dir needs a folder')
        if not G.NO_FETCH:
            raise GateError('--github-dir is only for NO_FETCH=1: with a remote the publisher reads GitHub itself, signed in, '
                            'and a saved read may be stale')
        named = G.safe_path(argv[i + 1])
        if not os.path.isdir(named):
            raise GateError(f'--github-dir {argv[i + 1]!r} is not a folder')
        return named
    if not G.NO_FETCH:
        return None
    try:
        own = G.safe_path(os.path.join(os.path.dirname(os.path.dirname(F)), 'github'))
    except GateError:           # a fix folder at the top of an allowed root: there is no run folder above it
        return None
    return own if os.path.isfile(os.path.join(own, 'open-prs.json')) else None


def gates_before_publish(F, R, argv=()):
    """Every gate, in this order: the ones that read only the fix folder and its worktree (no fetch, no gh), then the
    fetch, then the ones that need the base. A refusal is recorded in R and the next gate still runs; only a
    STATE.json that cannot be read ends the run, since nothing can be checked without it. Returns the plan."""
    st, branch, head = load_state(F)
    wt = G.safe_path(st['worktree'])
    # ---- folder-only gates: they run on any repository and before any fetch. v0.9: none can be waived by a file.
    R.attempt(not_published, branch)
    for f in STOP_FILES:
        R.attempt(no_stop_file, F, f)
    for f in REFUSED_SWITCHES:
        R.attempt(no_switch_file, F, f)
    R.attempt(on_head, wt, head)
    R.attempt(clean, wt)
    R.attempt(review_clear, F, head)
    R.attempt(adversary_clear, F, head)
    R.attempt(maintainer_clear, F, head)
    if G.local_suite_on(F):
        R.attempt(suite_ok, F, wt, head)
    R.attempt(wait_for_push, F)
    title = R.attempt(lambda: open(f'{F}/pr-title.txt').read().strip()) or ''
    body = R.attempt(lambda: open(f'{F}/pr-body.md').read()) or ''
    R.attempt(text_ok, title, body)
    R.attempt(G.no_suite_claim, body, 'pr-body.md')
    before = G.resolve(wt, G.BASE_REF)            # the base as it stands locally, before any fetch
    R.attempt(words_check, F, wt, head, before)
    if not before:
        R.warns.append(f'words check: the base {G.BASE_REF} does not resolve, so only the title and the body were read, '
                       'not the commit messages')
    n_before = len(R.refused)
    sec = secret_scan(R, wt, head)
    scan_refusals = R.refused[n_before:]          # dropped and made again if the fetch moves the base
    # ---- the fetch, as its own refusal after the gates above
    R.attempt(fetch_base, R, wt)
    base_sha = G.resolve(wt, G.BASE_REF)
    behind = None
    R.attempt(base_known, base_sha)
    if base_sha is not None:
        if base_sha != before:                    # the fetch moved the base: the rules and the commit list are read again
            R.attempt(words_check, F, wt, head, base_sha)
            R.refused[:] = [r for r in R.refused if r not in scan_refusals]
            sec = secret_scan(R, wt, head)
        R.attempt(above_base, wt, head, base_sha)
        behind = R.attempt(lambda: int(run(['git', 'rev-list', '--count', f'{head}..{base_sha}'], wt) or 0))
        R.attempt(merges, wt, head, base_sha)
        if G.NO_STORY:
            R.nas.append(f'{G.NA_STORY}: the story checks (the generated page is not in the diff, no story is dropped, '
                         'no criterion id collides)')
        else:
            R.attempt(G.story_checks, wt, head)   # HTML not in the diff, no dropped story, next free AC on main
    # 2026-11-28 (Austin approved): repo-wide scanner tests at head (#2262 went red in CI on
    # tests/declared-dependencies.test.ts after three clean checks); failures that also fail on main are KNOWN.
    R.attempt(sub_gate, R, F, 'presync_check.py', 'presync-check.log', ['--worktree', wt, '--state', f'{F}/STATE.json'])
    # Facts that go stale (overlap with open PRs, behind-count, file list, test counts) are generated now, in place of
    # the <!-- generated-facts --> marker, into pr-body.final.md; that file is what prepost checks and what is posted.
    body_file = f'{F}/pr-body.md'
    if base_sha is not None and (PF.MARKER in body or PF.START in body):
        final = R.attempt(with_facts, wt, head, F, body)
        if final is not None:
            body, body_file = final, f'{F}/pr-body.final.md'
            open(body_file, 'w').write(body)
    # The mechanical text check (claims, story ids, size, stated counts, house prose, and no 'VERDICT:' line or harm
    # class in the title, body or commit messages) runs on every publish, on the file that will be posted. v0.9
    # removed the LEGACY-NO-FIRST-TRY opt-out, so no folder skips it.
    text_args = ['--worktree', wt, '--title-file', f'{F}/pr-title.txt', '--body-file', body_file]
    gh_dir = R.attempt(saved_reads, F, list(argv))
    if G.NO_FETCH and gh_dir:   # NO_FETCH=1: the text gate reads the saved reads
        text_args += ['--github-dir', gh_dir]
        R.info.append(f'NO_FETCH=1: the text gate read the saved GitHub reads in {gh_dir}')
    R.attempt(sub_gate, R, F, 'prepost_check.py', 'prepost-check.log', text_args)
    if G.NO_FETCH:   # NO_FETCH=1: origin is not read
        R.nas.append('the push and the pull request are not available on this repository (NO_FETCH=1: nothing is fetched, '
                     f'so there is nothing to push to); whether origin already has {branch} was not read')
    else:
        R.attempt(not_on_origin, wt, branch, head)
    R.warns += sec[1]
    R.info += sec[2]
    return dict(wt=wt, branch=branch, head=head, title=title, body=body, body_file=body_file, behind=behind,
                secret=sec[0] or 'secret scan: see the refusal')


def ci_step(F, argv):
    _, branch, head = load_state(F)
    rec = ledger_rec(branch)
    pushed = open(f'{F}/PUSHED').read().split()[0] if os.path.exists(f'{F}/PUSHED') else None
    if not rec or pushed != head:
        raise GateError('not published by the 2026-11-04 publisher at this head (no PUSHED)')
    if G.ci_state(F, head):
        print(f'CI already recorded for {head[:12]}: {G.ci_state(F, head)}'); return 0 if G.ci_state(F, head) == 'green' else 1
    v = G.gh_json(['pr', 'view', str(rec['number']), '-R', UP, '--json', 'headRefOid,state'])
    if v['headRefOid'] != head:
        raise GateError(f"PR head {v['headRefOid'][:12]} != published {head[:12]}")
    wait = int(argv[argv.index('--wait') + 1]) if '--wait' in argv else G.CI_TIMEOUT_S
    verdict, detail = G.wait_ci(head, timeout_s=wait)
    verdict = G.write_ci_result(F, head, verdict, detail, CI_LEDGER, pushed_at=os.path.getmtime(f'{F}/PUSHED'))
    # every text in the CI detail is masked before the line is cut (self-run R20261204-3 D-32)
    print(f"CI {verdict} for PR #{rec['number']} at {head[:12]}: {json.dumps(G.masked_value(detail))[:400]}")
    if verdict == 'pending':
        return 75
    if verdict != 'green':
        return 1
    print('outbox:', G.append_outbox(OUTBOX, rec['number'], head))
    return 0


def no_fetch_refuses(what):
    if G.NO_FETCH:
        raise GateError(f'{what} is not available under NO_FETCH=1: nothing is fetched on this repository, so there is '
                        'nothing to push to or to read back. Unset NO_FETCH on a repository with a remote')


def publish_off_refuses(what):
    """PUBLISH=off: the owner set this copy of the loop never to publish. A value that is neither on nor off is refused
    as well, so a typing mistake cannot publish."""
    v = (os.environ.get('PUBLISH') or 'on').strip().lower()
    if v != 'on':
        raise GateError(f'{what} is not available under PUBLISH={v}: this copy of the loop is set never to publish. Only PUBLISH=on, or PUBLISH unset, lets it run')


def main(argv):
    if '--gates-20261104' not in argv:
        print('REFUSED: called without --gates-20261104 by a driver started before the 2026-11-04 quality gates '
              '(it would publish on a local full suite with no adversary pass, secret check or CI gate). '
              'Restart the publish driver from round-20261104/driver.py (or the updated round-20261102/driver.py); '
              'then delete this folder\'s PUSH-REFUSED.md.')
        return 1
    go, ci = '--go' in argv, '--ci' in argv
    R = Report()
    mode = '--ci' if ci else '--go' if go else 'dry run (nothing pushed)'
    try:
        G.check_settings()
        F = G.safe_path(argv[1])   # the fix folder: inside $ROOT (or scratch/temp), never an arbitrary path
        if ci:
            no_fetch_refuses('--ci')
            return ci_step(F, argv)
        p = gates_before_publish(F, R, argv)
        if not R.refused:
            behind = f"{p['behind']} commits behind {G.BASE_REF}; merge clean"
            R.info.append(f"{p['branch']} @{p['head'][:8]} ({behind}): {p['title']}; {p['secret']}")
        if go:
            R.attempt(no_fetch_refuses, '--go')
            R.attempt(publish_off_refuses, '--go')
        if go and not R.refused:
            owner = G.checked(G.AUSTIN, G.LOGIN_RE, 'GH_FORK_OWNER')   # the fork owner: setting GH_FORK_OWNER, else the default
            pr_base = G.base_branch()
            run(['git', 'push', 'origin', f"{p['head']}:refs/heads/{p['branch']}"], p['wt'])
            url = run(['gh', 'pr', 'create', '--repo', UP, '--base', pr_base, '--head', f"{owner}:{p['branch']}", '--title', p['title'], '--body-file', p['body_file']])
            # The pull request exists from here on, so its ledger line is written whatever the read-back does: verified
            # only when the read-back ran and matched, else with the URL gh pr create printed and verified false.
            m = re.search(r'/pull/(\d+)\s*$', url)
            rec = dict(folder=os.path.basename(F), branch=p['branch'], number=int(m.group(1)) if m else None, url=url,
                       head=p['head'], verified=False, ci='pending', at=datetime.datetime.now().isoformat(timespec='seconds'))
            ok = False
            try:
                v = G.gh_json(['pr', 'view', url, '--json', 'number,url,author,baseRefName,headRefOid,isDraft,title,body,state'])
                ok = (v['author']['login'] == owner and v['baseRefName'] == pr_base and v['headRefOid'] == p['head'] and not v['isDraft']
                      and v['title'] == p['title'] and v['body'].strip() == p['body'].strip() and v['state'] == 'OPEN')
                rec.update(number=v['number'], url=v['url'], verified=ok)
            finally:
                open(LEDGER, 'a').write(json.dumps(rec) + '\n'); R.info.append('PUBLISHED ' + json.dumps(rec))
            if not ok:
                raise GateError('READBACK MISMATCH')
            open(f'{F}/PUSHED', 'w').write(p['head'] + '\n')
    except (GateError, OSError, KeyError, ValueError) as e:
        R.refused.append(str(e))
    R.print(mode)
    return 1 if R.refused else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
