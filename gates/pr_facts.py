#!/usr/bin/env python3
"""pr_facts.py: write the facts in a PR body that go stale, at publish time, from git and GitHub (2026-11-19).

Why: in the Nov 17-19 batches about a third of review blocks were sentences that were true when written and false by
publish time ("no open PR edits this file", an open-PR count, a test total measured before the last test landed).
Reviewers spent rounds on them. Now the fixer writes the marker line

    <!-- generated-facts -->

in pr-body.md, and new_pr.py replaces it with a block built here right before posting. Reviewers skip the block.
prepost_check.py FAILs when a body states these facts by hand outside the block.

Usage (preview): pr_facts.py --worktree W --head SHA --folder F [--no-network]
Under NO_FETCH=1 (a repository with no remote) it starts no gh process and fetches nothing: the block says the open
PRs were not checked. With --no-network the open PRs are not read either, and the block says so.
"""
import argparse, datetime, glob, json, os, re, subprocess as sp, sys

MARKER = '<!-- generated-facts -->'
START, END = '<!-- generated-facts:start -->', '<!-- generated-facts:end -->'
# Settings, read from the environment under the names loop.env uses (GATES.md, "On another repository"). Unset keeps
# the values of the repository this was written for.
UP = os.environ.get('UPSTREAM_REPO') or 'DrBradStanfield/roadmap'
BASE_REF = os.environ.get('BASE_REF') or 'upstream/main'
STORY = os.environ.get('STORY_FILE') or 'docs/user-stories.md'
SHARED_DOCS = () if STORY == 'none' else (STORY,)   # in nearly every open PR; listing it as overlap is noise
_REPO_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9_.-]+')
_REF_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._/-]{0,254}')
LIMIT = 200   # how many open PRs one read asks for
NO_FETCH = os.environ.get('NO_FETCH') == '1'   # a repository with no remote: no gh call and no fetch from this file
NO_FETCH_WHY = 'NO_FETCH=1: no remote was read'


def _base(base=None):
    """The base ref as a plain name (never an option, never a range), from the argument or the BASE_REF setting."""
    b = base or BASE_REF
    m = _REF_RE.fullmatch(b)
    if not m or '..' in b:
        raise RuntimeError(f'not a valid base ref: {b!r}')
    return m.group(0)   # the text the pattern matched


def _git(wt, *a, check=True):
    """One git call, started as netloc.GIT_READ: the user's git config does not change the names and counts read."""
    import netloc as NL   # imported here, as in build(): run as a script, this folder is on sys.path only from __main__
    p = sp.run([*NL.GIT_READ, *a], cwd=wt, capture_output=True, text=True)
    if check and p.returncode:
        raise RuntimeError(f'git {a}: {p.stderr.strip()[:300]}')
    return p


def changed_rows(wt, head, base=None):
    """[(added, deleted, path, old path or None)]: each changed file by its real name (self-run R20261205-4 D-2)."""
    mb = _git(wt, 'merge-base', _base(base), head).stdout.strip()
    import netloc as NL
    return NL.numstat_rows(_git(wt, 'diff', '--numstat', '-z', f'{mb}...{head}').stdout)


def changed_files(wt, head, base=None, rows=None, show=str):
    """[(name, added, deleted)]; a renamed file is listed as 'old => new'. show writes each name (build() passes
    netloc.quoted, so a printed name is one line); rows: changed_rows' list, when the caller has read it."""
    return [(f'{show(old)} => {show(path)}' if old else show(path), add, dele)
            for add, dele, path, old in (changed_rows(wt, head, base) if rows is None else rows)]


def code_files(rows):
    return {p for p, _, _ in rows if p not in SHARED_DOCS and not p.endswith('.golden.json')}


def open_prs():
    if NO_FETCH:
        raise RuntimeError('the open PRs were not read: under NO_FETCH=1 gh is never called (this repository has no remote)')
    repo = _REPO_RE.fullmatch(UP)
    if not repo:
        raise RuntimeError(f'setting UPSTREAM_REPO={UP!r} is not a repository name (owner/name)')
    out = sp.run(['gh', 'pr', 'list', '-R', repo.group(0), '--state', 'open', '--limit', str(LIMIT),
                  '--json', 'number,title,headRefOid,files'], capture_output=True, text=True)
    if out.returncode:
        raise RuntimeError('gh pr list failed: ' + out.stderr.strip()[:300])
    prs = json.loads(out.stdout)
    if isinstance(prs, list) and len(prs) == LIMIT:   # a full list may be cut short: the block must not say "none" from it
        raise RuntimeError(f'gh pr list printed {LIMIT} open PRs, the number one read asks for (--limit {LIMIT}), so the list may be '
                           'cut short and the overlap with open PRs cannot be stated')
    return prs


def merge_with(wt, head, pr):
    if NO_FETCH:
        raise RuntimeError('the pull request was not fetched: under NO_FETCH=1 nothing is fetched (this repository has no remote)')
    n = int(pr['number'])   # from gh JSON; an int keeps the refspec a plain ref
    ref = f'refs/pr-facts/pr/{n}'
    remote = _base().split('/', 1)[0]   # the remote the base comes from ('upstream' for upstream/main)
    _git(wt, 'fetch', '-q', remote, f'+refs/pull/{n}/head:{ref}')
    r = _git(wt, 'merge-tree', '--write-tree', '--name-only', head, ref, check=False)
    return 'merges cleanly' if r.returncode == 0 else 'CONFLICTS'


def latest_green(folder, wt, head):
    """Counts from the newest green*.log, only if it was written after the head commit (else it may predate a test).
    A log that holds more than one test-run summary gives no counts, with a reason naming the log: which run the
    counts belong to cannot be told from it, so none is picked. It is not a refusal: build() leaves the counts line
    out and publishing goes on (2026-12-05, self-run R20261204-3 D-22 and its review repair)."""
    logs = sorted(glob.glob(f'{folder}/green*.log'), key=os.path.getmtime)
    if not logs:
        return None, 'no green*.log in the fix folder'
    log = logs[-1]
    t_head = int(_git(wt, 'log', '-1', '--format=%ct', head).stdout.strip())
    if os.path.getmtime(log) < t_head:
        return None, f'{os.path.basename(log)} is older than the head commit; rerun it'
    txt = re.sub(r'\x1b\[[0-9;]*m', '', open(log, errors='ignore').read())
    # vitest summary lines: ' Test Files  3 passed (3)', '      Tests  41 passed (41)'. The count text starts and ends
    # at a non-space, so no two quantifiers compete for the same spaces (that backtracking was super-linear).
    files = re.findall(r'Test Files\s+(\S(?:.*?\S)?)\s*\(\d+\)', txt)
    tests = re.findall(r'^[^\S\n]*Tests\s+(\S(?:.*?\S)?)\s*\(\d+\)', txt, re.M)
    if len(files) > 1 or len(tests) > 1:
        return None, f'{os.path.basename(log)} holds {max(len(files), len(tests))} test-run summaries; no counts given'
    if not files or not tests:
        return None, f'{os.path.basename(log)} has no vitest summary'
    return f'test files {files[-1]}; tests {tests[-1]}', None


def build(wt, head, folder, prs=None, now=None, base=None, unread=None):
    """The generated block. base: the ref the fix is compared with (default: the BASE_REF setting). unread: a reason
    the open PRs were not read (NO_FETCH=1, or the preview's --no-network); the block then says so and no gh call is
    made. Under NO_FETCH=1 that reason is set here when the caller gave none, whether or not it gave a list: no list
    was read from a remote, so the block never says "none" for it (2026-12-04, self-run R20261204-2 D-7: the preview
    passed an empty list and the block said none)."""
    if NO_FETCH and unread is None:
        unread = NO_FETCH_WHY
    base = _base(base)
    name = base.split('/', 1)[1] if '/' in base else base
    left_out = ('`' + STORY + '` and golden files') if SHARED_DOCS else 'golden files'
    import netloc as NL   # 2026-11-29: the count CLAUDE.md asks for, by script (comments, tests and docs not counted)
    numstat = changed_rows(wt, head, base)
    mine = code_files(changed_files(wt, head, rows=numstat))   # real names: an open PR's file list holds them
    behind = int(_git(wt, 'rev-list', '--count', f'{head}..{base}').stdout.strip() or 0)
    main_sha = _git(wt, 'rev-parse', base).stdout.strip()
    now = now or datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    out = [START, '### Checked at posting time', '',
           f'Generated by a script at {now}, not written by hand. Base `{name}` at `{main_sha[:9]}`; '
           f'this branch is {behind} commit{"s" if behind != 1 else ""} behind it.', '']
    out.append('Files changed:')
    # Each name on one line (self-run R20261205-4 D-2, review repair): a name with a line break or another control
    # character is written in git's quoted form, so no part of it is a line of the posted body.
    for p, a, d in changed_files(wt, head, rows=numstat, show=NL.quoted):
        out.append(f'- `{p}` (+{a} / -{d})')
    out.append('')
    nl = NL.count(wt, base, head)
    out.append(f'Net prod-LOC, counted by netloc.py (code lines only; tests, comments, blank lines and docs not '
               f'counted): {NL.fmt(nl)}.' + (f' Data files changed, not counted: {", ".join(f"`{NL.quoted(d)}`" for d in nl["data_files"])}.'
                                             if nl['data_files'] else ''))
    out.append('')
    hits = []
    if unread:
        prs = []
    for pr in (prs if prs is not None else open_prs()):
        shared = sorted(mine & {f['path'] for f in pr.get('files') or []})
        if shared and pr.get('headRefOid') != head:
            hits.append((pr, shared))
    if unread:
        out.append(f'Open PRs on the same code files: not checked ({unread}).')
    elif not mine:
        out.append('Open PRs on the same code files: none checked, this change edits no code file.')
    elif not hits:
        out.append(f'Open PRs on the same code files: none ({left_out} left out, '
                   'since most open PRs edit them).')
    else:
        out.append(f'Open PRs on the same code files ({left_out} left out):')
        for pr, shared in sorted(hits, key=lambda h: h[0]['number']):
            files = ', '.join(f'`{NL.quoted(s)}`' for s in shared)
            out.append(f'- #{pr["number"]} {pr["title"]}: {files}; {merge_with(wt, head, pr)} with this branch')
    out.append('')
    counts, why = latest_green(folder, wt, head)
    # 2026-11-30: the reason ("green3.log is older than the head commit; rerun it") speaks to the agent, not to the
    # reader, and reached two public PR bodies. It now goes to stderr and the body carries no line at all.
    if counts:
        out.append(f'Targeted tests, last local run after the final commit: {counts}.')
    else:
        print(f'pr_facts: targeted test counts left out of the body ({why})', file=sys.stderr)
    out.append(END)
    return '\n'.join(out)


def render(body, block):
    """Put the block in place of the marker (or of an earlier generated block). Body without either: unchanged."""
    if START in body and END in body:
        return re.sub(re.escape(START) + r'.*?' + re.escape(END), lambda _: block, body, flags=re.S)
    return body.replace(MARKER, block) if MARKER in body else body


def outside_block(body):
    return re.sub(re.escape(START) + r'.*?' + re.escape(END), '', body, flags=re.S)


if __name__ == '__main__':
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # run with python3 -I
    import gates as G
    ap = argparse.ArgumentParser()
    ap.add_argument('--worktree', required=True); ap.add_argument('--head', required=True)
    ap.add_argument('--folder', required=True); ap.add_argument('--no-network', action='store_true')
    a = ap.parse_args()
    try:
        wt, head, folder = G.safe_path(a.worktree), G.checked(a.head, G.SHA_RE, 'sha'), G.safe_path(a.folder)
    except G.GateError as e:
        raise SystemExit(f'pr_facts: {e}')
    # --no-network reads no open PR, so the block says they were not checked, never "none" (NO_FETCH=1's reason first).
    print(build(wt, head, folder, unread=NO_FETCH_WHY if NO_FETCH else
                ('--no-network: the open PRs were not read' if a.no_network else None)))
