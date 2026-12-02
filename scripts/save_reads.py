#!/usr/bin/env python3
"""Save the GitHub reads the signed-out roles need, into $STATE_DIR/runs/<run>/github/. Standard library only.

The Coordinator runs it, signed in, before each stage that starts a signed-out role (agents/coordinator.md,
"GitHub reads for signed-out roles"). It only reads: `gh` GET calls, one `git fetch` of the maintainer's branches,
and files written under the run's github/ folder. It never posts, pushes or edits anything on GitHub.

    save_reads.py --run RUN [--ledger-csv GLOB ...] [--pin SHA] [--pr N ...] [--own-prs]
                  [--touch PATH ...] [--search NAME=WORDS ...] [--only PART,PART] [--branches PREFIX/*]

With no --only it saves open-prs, pr-diffs, branches and issues, and READ-AT.txt. --only names some of those four.
pr/<n>.json files are saved whenever a number is named (--ledger-csv, --pr, --own-prs), and a search whenever
--search is given. pr-diffs and --own-prs need the open pull requests, so they read open-prs.json afresh too.

What it writes, and from which command:

  open-prs.json, open-prs.json.exit
        `gh pr list -R <repo> --state open --limit 1000 --json number,title,headRefName,headRefOid,body,author,files`.
        gh pages the list itself up to the limit. It returns at most 100 files per pull request, so for each one that
        shows 100 the whole list is read with `gh api --paginate repos/<repo>/pulls/<n>/files` and replaces `files`.
        A list of exactly 1000 may be cut short and counts as a failed read. The receipt holds 0 when every one of
        these reads worked.
  pr/<n>.json
        `gh pr view <n> -R <repo> --json number,state,mergedAt,headRefOid,statusCheckRollup,comments,reviews,files,body`,
        with `files` paged the same way when it shows 100. One for every number in the `pr` column of the ledger
        files --ledger-csv names (read from the clone at --pin, default the base ref), one for each --pr, and with
        --own-prs one for each open pull request whose author is GH_FORK_OWNER.
  pr-diffs/<n>.diff
        `gh pr diff <n> -R <repo>` for each open pull request whose files hold the story file or a --touch path.
  branches.json, branches.json.exit, branches/<name with / as ->.diff
        After `git fetch --prune <remote> refs/heads/<pattern>:refs/remotes/<remote>/<pattern>` in the clone: one
        entry per branch with name, sha, committed (Unix seconds), date (ISO 8601) and story_diff. story_diff is null
        when `git diff -U100000 <base>...<branch> -- <story file>` prints nothing, or when STORY_FILE is none; else
        the diff is saved and its path, relative to github/, is written. The pattern is `claude/*` unless --branches
        gives another.
  issues.json
        `gh issue list -R <repo> --author <GH_FORK_OWNER> --state open --limit 1000 --json number,title,body,url,updatedAt,comments`.
  searches/<NAME>.json
        For each --search NAME=WORDS: `gh search issues WORDS --repo <repo> --include-prs --json number,title,state,url`.
  READ-AT.txt
        The time of the save, the base ref and its commit in the clone.

Under NO_FETCH=1 (a repository with no remote) it calls neither gh nor git fetch: it writes READ-AT.txt and
NO-REMOTE.md and nothing else.

A read that fails is never written as an empty file. For the two lists the gate reads, the receipt
(`open-prs.json.exit`, `branches.json.exit`) then holds a status that is not 0 and the older list, if any, stays as it
was: the gate refuses a list whose receipt is not 0. Every failed read is printed as a line that starts `FAILED:`,
the last line is `save_reads: N file(s) written, M read(s) failed`, and the exit status is 1 when M is not 0.

Settings (loop.env, or the environment): STATE_DIR, WORKDIR (the clone), UPSTREAM_REPO, GH_FORK_OWNER, STORY_FILE,
BASE_REF, UPSTREAM_REMOTE, NO_FETCH. Unset, the repository settings keep the first repository's values, as in the gates.
"""
import argparse
import csv
import fnmatch
import io
import json
import os
import re
import subprocess as sp
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
PARTS = ('open-prs', 'pr-diffs', 'branches', 'issues')
LIMIT = 1000
RUN_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]*')
REPO_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9_.-]+')        # owner/name, as gates/gates.py checks it
LOGIN_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}')
REF_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._/-]{0,254}')
PATH_RE = re.compile(r'[A-Za-z0-9._][A-Za-z0-9._/-]{0,254}')
GLOB_RE = re.compile(r'[A-Za-z0-9._*][A-Za-z0-9._/*-]{0,254}')
BRANCHES_RE = re.compile(r'[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*/\*')            # a folder of branches: claude/*
NAME_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,80}')
WORDS_RE = re.compile(r'[^\s\x00-\x1f-][^\x00-\x1f]{0,300}')   # search words: one line that does not start like an option
PR_FIELDS = 'number,state,mergedAt,headRefOid,statusCheckRollup,comments,reviews,files,body'
LIST_FIELDS = 'number,title,headRefName,headRefOid,body,author,files'
ISSUE_FIELDS = 'number,title,body,url,updatedAt,comments'


def _loop_settings():
    """Fill unset settings from the kit's loop.env (scripts/loopenv.py)."""
    sys.path.insert(0, HERE)
    import loopenv
    loopenv.load()


def run_cmd(argv, cwd=None):
    """(exit status, stdout, stderr) of one command. Tests replace this through Saver(runner=...)."""
    try:
        r = sp.run(argv, cwd=cwd, capture_output=True, text=True, timeout=600)
    except (OSError, sp.TimeoutExpired) as e:
        return 127, '', str(e)
    return r.returncode, r.stdout, r.stderr.strip()


class BadInput(Exception):
    pass


def checked(value, rx, what):
    """The text rx matched when it matches all of value; BadInput for anything else, for '..' and for a leading / or -.
    What is returned is the match, so what reaches a command or a path is a plain name."""
    m = rx.fullmatch(value) if isinstance(value, str) else None
    if m is None or '..' in value or value.startswith(('/', '-')):
        raise BadInput(f'{what} {value!r} is not a plain name')
    return m.group(0)


def inside(path, root):
    """The real path of path; BadInput unless it is root or lies inside it (links followed on both sides)."""
    real, base = os.path.realpath(path), os.path.realpath(root)
    if real != base and not real.startswith(base.rstrip(os.sep) + os.sep):
        raise BadInput(f'path {path!r} is outside {root!r}')
    return real


class Saver:
    def __init__(self, out, repo, owner, story, base, clone, remote='upstream', runner=run_cmd, now=time.time):
        self.out, self.repo, self.owner, self.story = out, repo, owner, story
        self.base, self.clone, self.remote, self.run, self.now = base, clone, remote, runner, now
        self.written, self.failed = [], []
        self.open_prs = None          # the list as saved, or None when it was not read or the read failed

    # ---- files
    def path(self, rel):
        """Where one file goes: joined, then checked to lie inside the run's github/ folder."""
        return inside(os.path.join(self.out, rel), self.out)

    def write(self, rel, text):
        try:
            p = self.path(rel)
        except BadInput as e:      # a link inside the folder that points out of it: nothing is written through it
            self.fail(rel, 1, str(e))
            return
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + '.tmp', 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(p + '.tmp', p)
        self.written.append(rel)

    def fail(self, what, rc, err):
        self.failed.append(what)
        print(f'FAILED: {what}: exit {rc}: {(err or "no error text").strip()[:300]}')

    # ---- gh
    def gh_json(self, argv, what):
        """The parsed JSON one gh call prints, or None after a FAILED line."""
        rc, out, err = self.run(['gh'] + argv)
        if rc:
            self.fail(what, rc, err or out)
            return None
        try:
            return json.loads(out or 'null')
        except ValueError:
            self.fail(what, 1, 'gh printed something that is not JSON')
            return None

    def all_files(self, number):
        """Every file of one pull request, page by page, in the shape `gh pr view --json files` gives. None on failure."""
        rc, out, err = self.run(['gh', 'api', '--paginate', f'repos/{self.repo}/pulls/{int(number)}/files?per_page=100',
                                 '-q', '.[] | {path: .filename, additions, deletions}'])
        if rc:
            self.fail(f'the file list of pull request {number}', rc, err or out)
            return None
        try:
            return [json.loads(ln) for ln in out.splitlines() if ln.strip()]
        except ValueError:
            self.fail(f'the file list of pull request {number}', 1, 'gh printed something that is not JSON')
            return None

    def whole_files(self, pr, number):
        """True when pr['files'] is the whole list: as read, or replaced by the paged read when it showed 100."""
        files = pr.get('files')
        if isinstance(files, list) and len(files) >= 100:
            paged = self.all_files(number)
            if paged is None:
                return False
            pr['files'] = paged
        return True

    # ---- the parts
    def save_open_prs(self):
        ok = True
        prs = self.gh_json(['pr', 'list', '-R', self.repo, '--state', 'open', '--limit', str(LIMIT), '--json', LIST_FIELDS],
                           'open-prs.json')
        if prs is not None and (not isinstance(prs, list) or any(not isinstance(p, dict) or not isinstance(p.get('number'), int) for p in prs)):
            self.fail('open-prs.json', 1, 'gh did not print a list of pull requests')
            prs = None
        if prs is not None and len(prs) >= LIMIT:
            self.fail('open-prs.json', 1, f'{len(prs)} open pull requests, the number one read asks for, so the list may be cut short')
            prs = None
        if prs is None:
            ok = False
        else:
            for p in prs:
                ok = self.whole_files(p, p['number']) and ok
        if ok:
            self.write('open-prs.json', json.dumps(prs, indent=1) + '\n')
            self.open_prs = prs
        self.write('open-prs.json.exit', '0\n' if ok else '1\n')
        return ok

    def save_pr(self, number):
        what = f'pr/{number}.json'
        pr = self.gh_json(['pr', 'view', str(int(number)), '-R', self.repo, '--json', PR_FIELDS], what)
        if pr is None:
            return False
        if not isinstance(pr, dict):
            self.fail(what, 1, 'gh did not print one pull request')
            return False
        if not self.whole_files(pr, number):
            self.fail(what, 1, 'its file list could not be read whole, so nothing was written')
            return False
        self.write(what, json.dumps(pr, indent=1) + '\n')
        return True

    def save_prs(self, numbers):
        numbers = sorted(set(int(n) for n in numbers))
        if numbers:
            with ThreadPoolExecutor(max_workers=6) as pool:
                list(pool.map(self.save_pr, numbers))
        return numbers

    def own_open_prs(self):
        if self.open_prs is None:
            self.fail('the owner\'s open pull requests (--own-prs)', 1, 'open-prs.json was not read in this call')
            return []
        return [p['number'] for p in self.open_prs if ((p.get('author') or {}).get('login') or '').lower() == self.owner.lower()]

    def save_pr_diffs(self, touch):
        if self.open_prs is None:
            self.fail('pr-diffs/', 1, 'open-prs.json was not read in this call, so the pull requests to diff are not known')
            return
        want = set(touch) | ({self.story} if self.story != 'none' else set())
        for p in self.open_prs:
            paths = {f.get('path') for f in p.get('files') or [] if isinstance(f, dict)}
            if not (paths & want):
                continue
            rel = f'pr-diffs/{p["number"]}.diff'
            rc, out, err = self.run(['gh', 'pr', 'diff', str(int(p['number'])), '-R', self.repo])
            if rc or not out.strip():
                self.fail(rel, rc or 1, err or 'gh printed no diff')
            else:
                self.write(rel, out)

    def git(self, *args):
        """One git call in the clone: the clone is git's working folder (cwd), never an argument."""
        return self.run(['git'] + list(args), self.clone)

    def save_branches(self, pattern):
        """branches.json, its receipt and the story diffs. The receipt is 0 only when the fetch and every read worked."""
        prefix = f'refs/remotes/{self.remote}/'
        rc, _, err = self.git('fetch', '--prune', self.remote, f'+refs/heads/{pattern}:{prefix}{pattern}')
        if rc:
            self.fail('branches.json', rc, 'git fetch: ' + err)
            self.write('branches.json.exit', f'{rc}\n')
            return False
        rc, out, err = self.git('for-each-ref', '--format=%(refname)\t%(objectname)\t%(committerdate:unix)',
                                prefix + pattern[:-2])      # the folder: every branch under it, at any depth
        if rc:
            self.fail('branches.json', rc, 'git for-each-ref: ' + err)
            self.write('branches.json.exit', f'{rc}\n')
            return False
        rows, ok = [], True
        for line in out.splitlines():
            ref, sha, when = (line.split('\t') + ['', ''])[:3]
            name = ref[len(prefix):] if ref.startswith(prefix) else ''
            if not name or not REF_RE.fullmatch(name) or '..' in name or not when.isdigit():
                self.fail('branches.json', 1, f'a branch line git printed is not a plain name: {line[:80]!r}')
                ok = False
                continue
            diff = None
            if self.story != 'none':
                rc, text, err = self.git('diff', '-U100000', f'{self.base}...{self.remote}/{name}', '--', self.story)
                if rc:
                    self.fail(f'the story diff of {name}', rc, err)
                    ok = False
                    continue
                if text.strip():
                    diff = 'branches/' + name.replace('/', '-') + '.diff'
                    self.write(diff, text)
            rows.append({'name': name, 'sha': sha, 'committed': int(when),
                         'date': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(int(when))), 'story_diff': diff})
        if ok:
            self.write('branches.json', json.dumps(rows, indent=1) + '\n')
        self.write('branches.json.exit', '0\n' if ok else '1\n')
        return ok

    def save_issues(self):
        got = self.gh_json(['issue', 'list', '-R', self.repo, '--author', self.owner, '--state', 'open', '--limit', str(LIMIT),
                            '--json', ISSUE_FIELDS], 'issues.json')
        if got is None:
            return
        if not isinstance(got, list) or len(got) >= LIMIT:
            self.fail('issues.json', 1, 'not a list, or as many issues as one read asks for, so it may be cut short')
            return
        self.write('issues.json', json.dumps(got, indent=1) + '\n')

    def save_search(self, name, words):
        rel = f'searches/{name}.json'
        got = self.gh_json(['search', 'issues', words, '--repo', self.repo, '--include-prs', '--json', 'number,title,state,url'], rel)
        if got is not None:
            self.write(rel, json.dumps(got, indent=1) + '\n')

    def read_at(self, extra=''):
        rc, sha, _ = self.git('rev-parse', '--verify', '--quiet', self.base + '^{commit}')
        stamp = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(self.now()))
        commit = sha.strip() if not rc and sha.strip() else 'unknown: the base ref does not name a commit in the clone'
        self.write('READ-AT.txt', f'saved at {stamp}\nbase ref {self.base}\nbase commit {commit}\n{extra}')

    def ledger_numbers(self, globs, pin):
        """Every number in the `pr` column of the ledger files the globs name, read from the clone at `pin`."""
        rc, out, err = self.git('ls-tree', '-r', '--name-only', pin)
        if rc:
            self.fail('the ledger files (--ledger-csv)', rc, err)
            return []
        files = [f for f in out.splitlines() if any(fnmatch.fnmatchcase(f, g) for g in globs)]
        if not files:
            self.fail('the ledger files (--ledger-csv)', 1, f'no file at {pin} matches {", ".join(globs)}')
            return []
        numbers = set()
        for f in files:
            rc, text, err = self.git('show', f'{pin}:{f}')
            if rc:
                self.fail(f'the ledger file {f}', rc, err)
                continue
            for row in csv.DictReader(io.StringIO(text)):
                for n in re.findall(r'\d+', row.get('pr') or ''):
                    numbers.add(int(n))
        return sorted(numbers)


def main(argv, runner=run_cmd, environ=None):
    env = os.environ if environ is None else environ
    ap = argparse.ArgumentParser(prog='save_reads.py', description='Save the GitHub reads the signed-out roles need.')
    ap.add_argument('--run', required=True, help='the run id; the files go to $STATE_DIR/runs/<run>/github/')
    ap.add_argument('--ledger-csv', action='append', default=[], metavar='GLOB',
                    help='ledger files in the clone whose `pr` column lists pull requests to save (repeatable)')
    ap.add_argument('--pin', default='', help='the commit the ledger files are read at (default: the base ref)')
    ap.add_argument('--pr', action='append', default=[], type=int, metavar='N', help='one more pull request to save (repeatable)')
    ap.add_argument('--own-prs', action='store_true', help='also save pr/<n>.json for each open pull request by GH_FORK_OWNER')
    ap.add_argument('--touch', action='append', default=[], metavar='PATH',
                    help='also save the diff of each open pull request that changes this file (repeatable)')
    ap.add_argument('--search', action='append', default=[], metavar='NAME=WORDS', help='save one issue search (repeatable)')
    ap.add_argument('--only', default='', help='comma-separated parts to save: ' + ', '.join(PARTS) + ' (default: all four)')
    ap.add_argument('--branches', default='claude/*', metavar='PREFIX/*', help="the maintainer's branches to read (default claude/*)")
    a = ap.parse_args(argv)
    try:
        run_id = checked(a.run, RUN_RE, '--run')
        sd = env.get('STATE_DIR')
        if not sd:
            raise BadInput('STATE_DIR is not set (loop.env)')
        runs = os.path.join(os.path.abspath(os.path.expanduser(sd)), 'runs')
        out = inside(os.path.join(runs, run_id, 'github'), runs)   # the run's folder cannot leave $STATE_DIR/runs
        repo = checked(env.get('UPSTREAM_REPO') or 'DrBradStanfield/roadmap', REPO_RE, 'setting UPSTREAM_REPO')
        story = checked(env.get('STORY_FILE') or 'docs/user-stories.md', PATH_RE, 'setting STORY_FILE')
        base = checked(env.get('BASE_REF') or 'upstream/main', REF_RE, 'setting BASE_REF')
        remote = checked(env.get('UPSTREAM_REMOTE') or 'upstream', NAME_RE, 'setting UPSTREAM_REMOTE')
        pin = checked(a.pin, REF_RE, '--pin') if a.pin else base
        pattern = checked(a.branches, BRANCHES_RE, '--branches')
        globs = [checked(g, GLOB_RE, '--ledger-csv') for g in a.ledger_csv]
        touch = [checked(t, PATH_RE, '--touch') for t in a.touch]
        searches = []
        for s in a.search:
            name, eq, words = s.partition('=')
            if not eq or not words.strip() or words.startswith('-'):
                raise BadInput(f'--search {s!r} is not NAME=WORDS')
            searches.append((checked(name, NAME_RE, '--search name'), checked(words, WORDS_RE, '--search words')))
        only = [p.strip() for p in a.only.split(',') if p.strip()]
        for p in only:
            if p not in PARTS:
                raise BadInput(f'--only {p!r} is not one of {", ".join(PARTS)}')
        if any(n <= 0 for n in a.pr):
            raise BadInput('--pr takes a pull request number')
        clone = env.get('WORKDIR') or ''
        no_fetch = env.get('NO_FETCH') == '1'
        if not clone or not os.path.isdir(clone):
            raise BadInput('WORKDIR is not set or is not a folder (loop.env): the clone the base ref and the branches are read in')
        clone = os.path.realpath(clone)
        owner = env.get('GH_FORK_OWNER') or ''
        if not no_fetch:
            owner = checked(owner, LOGIN_RE, 'setting GH_FORK_OWNER')
    except BadInput as e:
        print(f'save_reads: {e}; nothing was read or written')
        return 2
    os.makedirs(out, exist_ok=True)
    s = Saver(out, repo, owner, story, base, clone, remote, runner)
    if no_fetch:
        s.read_at()
        s.write('NO-REMOTE.md', 'This repository has no remote (NO_FETCH=1), so open pull requests, the maintainer\'s branches '
                'and issues do not exist, by fact. No read was made and none failed.\n')
        print(f'save_reads: NO_FETCH=1, gh was not called; {len(s.written)} file(s) written, 0 read(s) failed')
        return 0

    def want(part):
        return part in only if only else True

    if want('open-prs') or want('pr-diffs') or a.own_prs:
        s.save_open_prs()
    numbers = list(a.pr)
    if globs:
        numbers += s.ledger_numbers(globs, pin)
    if a.own_prs:
        numbers += s.own_open_prs()
    if numbers:
        print(f'pr/: {len(s.save_prs(numbers))} pull request(s) asked for')
    if want('pr-diffs'):
        s.save_pr_diffs(touch)
    if want('branches'):
        s.save_branches(pattern)
    if want('issues'):
        s.save_issues()
    for name, words in searches:
        s.save_search(name, words)
    s.read_at()
    print(f'save_reads: {len(s.written)} file(s) written, {len(s.failed)} read(s) failed')
    return 1 if s.failed else 0


if __name__ == '__main__':
    _loop_settings()
    sys.exit(main(sys.argv[1:]))
