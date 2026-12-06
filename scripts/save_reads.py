#!/usr/bin/env python3
"""Save the GitHub reads the signed-out roles need, into $STATE_DIR/runs/<run>/github/. Standard library only.

The Coordinator runs it, signed in, before each stage that starts a signed-out role (agents/coordinator.md,
"GitHub reads for signed-out roles"). It only reads: `gh` GET calls, one `git fetch` of the maintainer's branches,
and files written under the run's github/ folder. It never posts, pushes or edits anything on GitHub.

    save_reads.py --run RUN [--ledger-csv GLOB ...] [--pin SHA] [--pr N ...] [--own-prs]
                  [--touch PATH ...] [--search NAME=WORDS ...] [--searches-for FOLDER ...] [--phrases ID=FILE ...]
                  [--owner-read ID ...]
                  [--only PART,PART] [--branches PREFIX/*]

With no --only it saves open-prs, pr-diffs, branches and issues, and READ-AT.txt. --only names some of those four,
or is the one word `searches`: then none of the four is read and READ-AT.txt is left as it is.
pr/<n>.json files are saved whenever a number is named (--ledger-csv, --pr, --own-prs), and a search whenever
--search, --searches-for or --phrases is given. pr-diffs and --own-prs need the open pull requests, so they read
open-prs.json afresh too.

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
  branches.json, branches.json.exit, branches/<name with / as ->.diff (when another branch already has that file,
        -<the first 12 hex digits of the name's SHA-256> comes before .diff, so each file holds one branch's diff)
        After `git fetch --prune <remote> refs/heads/<pattern>:refs/remotes/<remote>/<pattern>` in the clone: one
        entry per branch with name, sha, committed (Unix seconds), date (ISO 8601) and story_diff. story_diff is null
        when `git diff -U100000 --no-color --no-ext-diff --no-textconv --text <base>...<branch> -- <story file>`
        prints nothing, or when STORY_FILE is none; else the diff is saved and its path, relative to github/, is written. The pattern is `claude/*` unless --branches
        gives another.
  issues.json
        `gh issue list -R <repo> --author <GH_FORK_OWNER> --state open --limit 1000 --json number,title,body,url,updatedAt,comments`.
  searches/<NAME>.json, searches/<NAME>.json.exit, searches/INDEX.json
        One issue search each: `gh search issues <words> --repo <repo> --include-prs --limit 100 --json
        number,title,state,url`. No --state is given, so open and closed issues and pull requests are all searched
        (`gh search issues --state` takes `open` or `closed` only, and leaving it out is how both are read). The
        file is the list as gh printed it. The receipt holds 0, or the status of a search that failed, and then no
        list is written. INDEX.json has one row per search: the file, the id, the words as given to gh, the time,
        the receipt, the count of hits, and `may_be_cut` when a search returned all 100 it asked for.
        Which searches:
        --search NAME=WORDS       one search, the words as one phrase, saved as searches/<NAME>.json.
        --phrases ID=FILE         the phrases a role asked for: FILE, inside the run folder, holds one phrase per
                                  line. Each is searched as written, one phrase, and saved as searches/<ID>-<n>.json,
                                  n counting on from the files that id already has. ID must name an item folder or
                                  a candidate of the run. Nothing is sent for an ID the private rule below leaves
                                  out (item or candidate), nor for one whose privacy cannot be read; it is a FAILED
                                  line. A --search NAME that is such an id is left out the same way.
        --searches-for FOLDER     searches derived from what a stage wrote. FOLDER is inside the run folder and is
                                  $RUN/hunt (each hunt/*/candidates.json), $RUN/hunt-superseded (the candidates of a
                                  Hunter run that was cut short and started again: they still reach the Decider,
                                  2026-12-02) or $RUN/items (each items/<id>/SOURCE.md).
                                  A path that is not written out in full is taken from the run folder: `hunt`.
                                  For each candidate or item: one search per symbol it names (at most three: text
                                  in backticks, and words with an inner capital or an underscore, from the title
                                  and, for a candidate, the claim), and one search of the title's first six words
                                  that are not small words, as separate words that must all match. Saved as
                                  searches/<id>-<n>.json. A phrase already in INDEX.json for that id with receipt 0
                                  is not searched again.
        What is never sent to a search (the private rule of docs/process.md, section 4.5, as far as a script can read
        it): a candidate marked `security_sensitive`, or whose hunt folder holds private/<id>.md; a candidate one of
        whose cited lines is inside the line range map/areas.json gives a `Boundary` shape in that file; an item folder
        that holds SECURITY-ROUTE.md; and anything in a folder named `private`. A candidate's cited lines are the `line`
        of each of its `locations` and each `<path>:<line>` or `<path>:<a>-<b>` in its `trace` that names a file with a
        `Boundary` part. A candidate in a file that has a `Boundary` part elsewhere, with every cited line outside the
        range, is searched like any other (Austin approved 2026-12-02). When the map cannot be read (missing, cut short,
        not the shape mapper.md gives), no candidate is searched: they are counted in a FAILED line. When in doubt it is
        left out: a location in such a file with no line number, a `Boundary` shape whose `lines` is missing or is not
        `L<a>-L<b>` (the whole file then counts), a line that is not a number, a trace step that names such a file with
        no line. A cited path is read as the file it names after `./`, `//` and `a/../` are folded; an absolute, `~/`,
        `../` or Windows path names every Boundary file it ends in. An item folder that holds RELEASED-AWAITING-OWNER.md
        is left out too: nothing of a released item leaves the machine before the owner has read it. Each is counted in
        one line and nothing of it is read into a phrase. The script does not judge what a defect is about: that part of
        the rule is the Hunter's mark and the Decider's check.
        With PRIVATE_BY_FILE=1 the file rule is back: every candidate with a location or a trace line in a file
        that has a `Boundary` part is left out, whatever line it cites.
        While the owner's guard on released items is running (docs/process.md, section 4.5; the setting
        RELEASE_GUARD, on unless it says off), --searches-for hunt also holds back every candidate with a location
        or a trace line in a file that has a `Boundary` part, also when every line it cites is outside the range.
        The guard says nothing about a released item leaves the machine before the owner has read it, and a search
        phrase is something that leaves the machine. Such a candidate is searched once the owner's word is logged
        for it and its id is given with --owner-read ID (repeatable). The script takes an id only when a line of
        $STATE_DIR/owner-talk.jsonl written for the owner (`"who": "owner"`, through `session.py say` or
        `session.py answer HR-<id>`) holds that id as a whole word; an id with no such line is refused before any
        read. The script reads that he named the id, not what he said about it: passing the id only after a yes
        is the Coordinator's part. --owner-read lifts the hold only:
        a candidate that is marked, or cites a line inside the range, stays out, and so does every such candidate
        under PRIVATE_BY_FILE=1. The held ids are printed in one line, and nothing of theirs is read into a phrase.
        No search holds a word the kit's secret-shape rules flag (gates/gates.py kit_shape_rules, the rules
        scripts/coach/export.py runs): such a word is left out of the phrases derived from a candidate or an item
        (a line counts them), and a --search or --phrases phrase that holds one is a FAILED line, not sent and not
        written to any file. When those rules cannot be loaded no search is sent.
  READ-AT.txt
        The time of the save, the base ref and its commit in the clone.

Under NO_FETCH=1 (a repository with no remote) it calls neither gh nor git fetch, whatever options it is given.
It writes READ-AT.txt, NO-REMOTE.md, and the three lists as empty lists, each with a receipt holding 0:
open-prs.json, branches.json and issues.json (and so open-prs.json.exit, branches.json.exit, issues.json.exit).
An empty list with a receipt of 0 beside NO-REMOTE.md is how `gates/prepost_check.py --github-dir` reads "none, by
fact", where an empty list alone would read the same as a read that failed. pr/, pr-diffs/ and searches/ are not
written: there is no pull request and no issue to read, and NO-REMOTE.md says so.

A read that fails is never written as an empty file. A gh call that exits 0 and prints nothing is a failed read
(gh prints `[]` for an empty list), and so is a paged file list (nothing printed included) shorter than the part
the first read showed. For the two lists the gate reads, the receipt
(`open-prs.json.exit`, `branches.json.exit`) then holds a status that is not 0 and the older list, if any, stays as it
was: the gate refuses a list whose receipt is not 0. Every failed read is printed as a line that starts `FAILED:`,
the last line is `save_reads: N file(s) written, M read(s) failed`, and the exit status is 1 when M is not 0.

Settings (loop.env, or the environment): STATE_DIR, WORKDIR (the clone), UPSTREAM_REPO, GH_FORK_OWNER, STORY_FILE,
BASE_REF, UPSTREAM_REMOTE, NO_FETCH, PRIVATE_BY_FILE, RELEASE_GUARD. Unset, the repository settings keep the first repository's values, as in the gates.
"""
import argparse
import csv
import fnmatch
import hashlib
import importlib.util
import io
import json
import os
import posixpath
import re
import subprocess as sp
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
GATES_PY = os.path.join(os.path.dirname(HERE), 'gates', 'gates.py')    # holds the kit's secret-shape rules
_SHAPE_RULES = {}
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
SEARCH_LIMIT = 100
SMALL_WORDS = frozenset('a an the of to in on for and or is are as with no not by at it its that this be from when where '
                        'than then so if but was were has have into out up'.split())
TICK_RE = re.compile(r'`([A-Za-z_$][A-Za-z0-9_.$-]{2,60})`')
IDENT_RE = re.compile(r'\b(?:[a-z]+[A-Z][A-Za-z0-9]*|[A-Za-z][A-Za-z0-9]*_[A-Za-z0-9_]+)\b')
WORD_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9'_.-]*[A-Za-z0-9])?")
PRIVATE_FILE = 'SECURITY-ROUTE.md'
RELEASED_FILE = 'RELEASED-AWAITING-OWNER.md'    # a released item the owner has not read yet (publisher/new_pr.py)
WHOLE_FILE = ((1, float('inf')),)               # a Boundary shape with no readable line range: every line is inside
RANGE_RE = re.compile(r'L?(\d+)(?:\s*-\s*L?(\d+))?')
RANGES_RE = re.compile(r'\s*' + RANGE_RE.pattern + r'(?:\s*,\s*' + RANGE_RE.pattern + r')*\s*')
# A path in a trace step, with the line or lines it cites when it has them: gates/g.py:110, ./gates/g.py:L3-L9,
# /abs/copy/gates/g.py#L110, C:\copy\gates\g.py:110, or a path with no line at all.
CITED_RE = re.compile(r'(?<![A-Za-z0-9._/~\\-])([A-Za-z0-9._/~\\][A-Za-z0-9._/~\\-]*)'
                      r'(?:(?::L?|#L)(\d+)(?:\s*-\s*L?(\d+))?)?')
# The lines a step cites, each written as L<n>, :<n>, :L<n> or #L<n>, a range of them, or a comma list after one:
# `:10,736`, `L90-L95, L101`, `; :50`. In a step that names a Boundary file, each counts as a line of that file.
LINES_RE = re.compile(r'(?:(?<![A-Za-z0-9_])L|[:#]L?)\d+(?:\s*-\s*L?\d+)?(?:\s*,\s*L?\d+(?:\s*-\s*L?\d+)?)*')
PR_FIELDS = 'number,state,mergedAt,headRefOid,statusCheckRollup,comments,reviews,files,body'
LIST_FIELDS = 'number,title,headRefName,headRefOid,body,author,files'
ISSUE_FIELDS = 'number,title,body,url,updatedAt,comments'
NO_REMOTE_LISTS = ('open-prs.json', 'branches.json', 'issues.json')
NO_REMOTE_TEXT = ('This repository has no remote (NO_FETCH=1), so open pull requests, the maintainer\'s branches and issues '
                  'do not exist, by fact. No read was made and none failed.\n\n'
                  'open-prs.json, branches.json and issues.json in this folder are empty lists written by '
                  'scripts/save_reads.py, each with a receipt (<file>.exit) holding 0. gates/prepost_check.py --github-dir '
                  'reads them as "none, by fact". There is no pr/, pr-diffs/ or searches/ folder: where a role\'s page asks '
                  'for a pull request, a diff or a search result, the role writes "no remote: none exist".\n')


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


def shape_rules():
    """kit_shape_rules from gates/gates.py (the rules scripts/coach/export.py runs on what it lets out), loaded by
    path once; None when it cannot be loaded, and then no search is sent (save_search)."""
    if GATES_PY not in _SHAPE_RULES:
        try:
            spec = importlib.util.spec_from_file_location('kit_gates_for_save_reads', GATES_PY)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _SHAPE_RULES[GATES_PY] = mod.kit_shape_rules
        except Exception:    # any failure: no rules, so nothing is sent
            _SHAPE_RULES[GATES_PY] = None
    return _SHAPE_RULES[GATES_PY]


def unshaped(text, rules):
    """text without the words the secret-shape rules flag; '' when the rules still flag what is left (a shape that
    spans words). text itself when nothing is flagged."""
    words = text.split()
    kept = [w for w in words if not rules(w)]
    rest = ' '.join(kept)
    if rules(rest):
        return ''
    return rest if len(kept) != len(words) else text


def phrases_of(title, text=''):
    """The searches derived from one candidate or item: a list of argv word lists. First one per symbol (at most
    three), then the title's first six words that are not small words, as separate words. A word the kit's
    secret-shape rules flag is left out first, so no phrase holds it or a part of it (self-run R20261204-3 D-29)."""
    rules = shape_rules()
    if rules is not None:
        title, text = unshaped(title, rules), unshaped(text, rules)
    symbols = []
    for sym in TICK_RE.findall(title + ' ' + text) + IDENT_RE.findall(title + ' ' + text):
        if sym not in symbols and WORDS_RE.fullmatch(sym):
            symbols.append(sym)
    out = [[sym] for sym in symbols[:3]]
    words = [w for w in WORD_RE.findall(title) if w.lower() not in SMALL_WORDS][:6]
    if len(words) >= 2 and words not in out:
        out.append(words)
    return out


def line_ranges(text):
    """The line ranges a map shape names: 'L3-L9' is ((3, 9),), and 'L3-L9, L20' two. Anything else is the whole file,
    so a shape the script cannot read is never read as narrower than it is."""
    if not isinstance(text, str) or not RANGES_RE.fullmatch(text):
        return WHOLE_FILE
    out = tuple((int(a), int(b or a)) for a, b in RANGE_RE.findall(text))
    return out if all(1 <= a <= b for a, b in out) else WHOLE_FILE


def boundary_files(path, boundary):
    """The files of boundary that a cited path names. A repo-relative path, after `./`, `//` and `a/../` are folded,
    names each Boundary file it is the whole of or the tail of, segment by segment from the end: `sender.py` and
    `send/sender.py` name `scripts/send/sender.py`, `lib/gates/g.py` does not name `gates/g.py`. A path the
    script cannot place in the repository (an absolute path, one under `~`, one that climbs out with `..`, or a
    Windows path) names every Boundary file it ends in."""
    if not isinstance(path, str):
        return []
    p = path.strip().replace('\\', '/')
    p = p.rstrip('.') or p                           # a sentence's full stop after a path
    if not p:
        return []
    placed = not (p.startswith(('/', '~')) or re.match(r'[A-Za-z]:/', p))
    p = posixpath.normpath(p)
    if p == '..' or p.startswith('../'):
        placed = False
    out = []
    for key in boundary:
        k = posixpath.normpath(key.replace('\\', '/')).lstrip('/')
        if p == k or (k.endswith('/' + p) if placed else p.endswith('/' + k)):
            out.append(key)
    return out


def cited_in(text, boundary):
    """(the Boundary files text names, whether one of them is named with no line after it, and (files, first, last)
    for each line text cites after a Boundary file is named). A line written after a Boundary file is named, as
    L<n>, :<n>, #L<n> or in a comma list, counts as a line of every Boundary file named before it in the text."""
    named, bare = [], False
    for m in CITED_RE.finditer(text):
        keys = boundary_files(m.group(1), boundary)
        if keys:
            named.append((m.start(), keys))
            bare = bare or not m.group(2)
    cited = []
    for m in LINES_RE.finditer(text):
        keys = [k for at, ks in named if at < m.start() for k in ks]
        for a, b in RANGE_RE.findall(m.group(0).lstrip(':#')) if keys else ():
            cited.append((keys, *sorted((int(a), int(b or a)))))
    return [k for _, ks in named for k in ks], bare, cited


def marked_private(hunt_sub, c):
    """True when a candidate is marked private: it sets security_sensitive, or its hunt folder holds private/<id>.md.
    searches_for and private_reason both ask this one test, so --searches-for and --phrases or --search give one
    answer for a candidate (self-run R20261205-4 D-44)."""
    cid = c.get('id')
    return bool(c.get('security_sensitive')) or (
        isinstance(cid, str) and os.path.exists(os.path.join(hunt_sub, 'private', cid + '.md')))


def cites_boundary(cand, boundary):
    """True when a line the candidate cites is inside a Boundary range of its file, or cannot be shown to be outside.
    boundary is {path: ranges}. The cited lines are each location's `line` and the lines its path and each trace step
    cite (cited_in). A path is matched by boundary_files, so `./a`, `x/../a`, an absolute path ending in `/a` and a
    tail of `a` (`g.py` for `gates/g.py`) all name `a`; in a step that names a Boundary file, a later L<n>, :<n> or
    comma-listed line is a line of that file. A trace step or a location path that names a Boundary file with no
    line the script can read counts as inside."""
    def hit(keys, first, last):
        return any(first <= b and a <= last for key in keys for a, b in boundary.get(key, ()))
    def bad_line(line):
        return isinstance(line, bool) or not isinstance(line, int) or line < 1
    locations = cand.get('locations')
    for loc in locations if isinstance(locations, list) else []:
        path = loc.get('path') if isinstance(loc, dict) else None
        if not isinstance(path, str):
            continue
        line = loc.get('line')
        keys = boundary_files(path, boundary)
        if keys:
            if bad_line(line) or hit(keys, line, line):
                return True                          # no line number, or one that is inside: private
            continue
        keys, _, cited = cited_in(path, boundary)    # a path written with its lines, `gates/g.py:110,120`
        if any(hit(*c) for c in cited) or (keys and (bad_line(line) or hit(keys, line, line))):
            return True
    trace = cand.get('trace')
    for step in trace if isinstance(trace, list) else [trace]:
        _, bare, cited = cited_in(step if isinstance(step, str) else '', boundary)
        if bare:
            return True                              # a Boundary file named with no line: cannot be shown outside
        if any(hit(*c) for c in cited):
            return True
    return False


def owner_named(talk_file, ids):
    """The ids, of those given, that the owner's logged words name: a line of owner-talk.jsonl with `who` owner whose
    `text` or `item` holds the id as a whole word, with or without the `HR-` that `session.py answer` asks for in
    front. A file that is missing, or a line that does not parse, names none. It reads that a line names the id, not
    what the line says about it."""
    named = set()
    try:
        with open(talk_file, encoding='utf-8') as f:
            lines = f.read().splitlines()
    except OSError:
        return named
    for ln in lines:
        try:
            row = json.loads(ln)
        except ValueError:
            continue
        if not isinstance(row, dict) or row.get('who') != 'owner':
            continue
        said = ' '.join(str(row.get(k) or '') for k in ('text', 'item'))
        for i in ids:
            if re.search(r'(?<![A-Za-z0-9._-])(?:HR-)?' + re.escape(i) + r'(?![A-Za-z0-9_-])(?!\.[A-Za-z0-9])', said):
                named.add(i)
    return named


class Saver:
    def __init__(self, out, repo, owner, story, base, clone, remote='upstream', runner=run_cmd, now=time.time):
        self.out, self.repo, self.owner, self.story = out, repo, owner, story
        self.base, self.clone, self.remote, self.run, self.now = base, clone, remote, runner, now
        self.written, self.failed = [], []
        self.by_file = False       # PRIVATE_BY_FILE=1: a file with a Boundary part is Boundary as a whole
        self.guard = True          # RELEASE_GUARD: the owner's guard on released items is running (process.md 4.5)
        self.owner_read = frozenset()   # candidate ids the owner's logged word names (--owner-read)
        self.open_prs = None          # the list as saved, or None when it was not read or the read failed
        self._index = None            # the rows of searches/INDEX.json, once read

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
        if not out.strip():      # gh prints [] for an empty list: nothing at all is not an answer (TRUTH-1)
            self.fail(what, 1, 'gh exited 0 and printed nothing')
            return None
        try:
            return json.loads(out)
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
            if len(paged) < len(files):     # the whole list cannot be shorter than the part already shown
                self.fail(f'the file list of pull request {number}', 1,
                          f'the paged read gave {len(paged)} file(s), fewer than the {len(files)} the first read showed')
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
        rows, ok, taken = [], True, set()
        for line in out.splitlines():
            ref, sha, when = (line.split('\t') + ['', ''])[:3]
            name = ref[len(prefix):] if ref.startswith(prefix) else ''
            if not name or not REF_RE.fullmatch(name) or '..' in name or not when.isdigit():
                self.fail('branches.json', 1, f'a branch line git printed is not a plain name: {line[:80]!r}')
                ok = False
                continue
            diff = None
            if self.story != 'none':
                # git's own plain text diff of the story: no colour, no external diff tool, no textconv driver, and
                # a text diff even when the attributes call the story binary.
                rc, text, err = self.git('diff', '-U100000', '--no-color', '--no-ext-diff', '--no-textconv', '--text',
                                         f'{self.base}...{self.remote}/{name}', '--', self.story)
                if rc:
                    self.fail(f'the story diff of {name}', rc, err)
                    ok = False
                    continue
                if text.strip():
                    # Each branch's own file (self-run R20261205-4 D-18): a name whose '/'-for-'-' file another branch
                    # already took gets the first 12 hex digits of its SHA-256 added; a file still taken is a failed read.
                    stem = 'branches/' + name.replace('/', '-')
                    diff = stem + '.diff'
                    if diff in taken:
                        diff = f"{stem}-{hashlib.sha256(name.encode('utf-8')).hexdigest()[:12]}.diff"
                    if diff in taken:
                        self.fail(f'the story diff of {name}', 1, f'its file {diff} holds another branch\'s diff')
                        ok = False
                        continue
                    taken.add(diff)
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

    # ---- searches
    def index(self):
        """The rows of searches/INDEX.json, read once. A file that is missing or does not parse gives none."""
        if self._index is None:
            try:
                with open(self.path('searches/INDEX.json'), encoding='utf-8') as f:
                    got = json.load(f)
            except (OSError, ValueError, BadInput):
                got = []
            self._index = [r for r in got if isinstance(r, dict)] if isinstance(got, list) else []
        return self._index

    def save_search(self, name, words, item=''):
        """One search. `words` is the list of words handed to gh: one entry is one phrase, several must all match.
        Writes the list on success, the receipt always, and one INDEX row. True when the search worked."""
        rel = f'searches/{name}.json'
        rules = shape_rules()
        hit = None if rules is None else rules(' '.join(words))
        if rules is None or hit:   # nothing is written either: the words stay out of every file
            self.fail(rel, 1, f'secret-shaped text ({", ".join(hit)}), by the kit\'s shape rules: not sent' if hit else
                      'the kit\'s secret-shape rules (gates/gates.py) cannot be loaded, so no search is sent')
            return False
        rc, out, err = self.run(['gh', 'search', 'issues'] + list(words) + ['--repo', self.repo, '--include-prs',
                                 '--limit', str(SEARCH_LIMIT), '--json', 'number,title,state,url'])
        got = None
        if not rc:
            try:
                got = json.loads(out or 'null')
            except ValueError:
                rc, err = 1, 'gh printed something that is not JSON'
            if not rc and not isinstance(got, list):
                rc, err = 1, 'gh did not print a list'
        if rc:
            self.fail(rel, rc, err or out)
        else:
            self.write(rel, json.dumps(got, indent=1) + '\n')
        self.write(rel + '.exit', f'{rc}\n')
        row = {'file': rel, 'id': item or name, 'words': list(words), 'exit': rc,
               'saved_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(self.now())), 'states': 'open and closed',
               'hits': len(got) if not rc else None, 'may_be_cut': bool(not rc and len(got) >= SEARCH_LIMIT)}
        self._index = [r for r in self.index() if r.get('file') != rel] + [row]
        return not rc

    def write_index(self):
        if self._index is not None:
            self.write('searches/INDEX.json', json.dumps(self._index, indent=1) + '\n')

    def next_number(self, item):
        """The next free n for searches/<item>-<n>.json, from the folder and the index."""
        used = [0]
        folder = os.path.join(self.out, 'searches')
        names = (os.listdir(folder) if os.path.isdir(folder) else []) + [os.path.basename(r.get('file', '')) for r in self.index()]
        for n in names:
            m = re.fullmatch(re.escape(item) + r'-(\d+)\.json(?:\.exit)?', n)
            if m:
                used.append(int(m.group(1)))
        return max(used) + 1

    def save_phrases(self, item, phrases):
        """Search each phrase (a list of words) for one id, skipping one the index already has with receipt 0.
        A phrase whose earlier search failed is searched again under the name it had. Returns how many were
        searched now."""
        done = [r.get('words') for r in self.index() if r.get('id') == item and r.get('exit') == 0]
        n = 0
        for words in phrases:
            if words in done:
                continue
            was = next((re.fullmatch(r'searches/(' + re.escape(item) + r'-\d+)\.json', str(r.get('file'))) for r in self.index()
                        if r.get('id') == item and r.get('words') == words), None)
            self.save_search(was.group(1) if was else f'{item}-{self.next_number(item)}', words, item)
            done.append(words)
            n += 1
        return n

    def boundary_ranges(self, run_dir):
        """{path: line ranges} for every file map/areas.json gives a `Boundary` shape. A shape whose `lines` is
        missing or is not `L<a>-L<b>` (several, with commas, are read too) makes the whole file Boundary. None when
        the Boundary ranges cannot be known: no map, one that does not parse, no `areas` list, or a part of it that
        is not the shape mapper.md gives (an area, a file or a shape that is not an object, a `files` or `shapes`
        that is not a list, a file with no path). Unknown is never read as "no Boundary" (self-run R20261204-3
        D-27). Under PRIVATE_BY_FILE=1 every such file is Boundary as a whole: the file rule."""
        try:
            with open(inside(os.path.join(run_dir, 'map', 'areas.json'), run_dir), encoding='utf-8') as f:
                areas = json.load(f).get('areas')
        except (OSError, ValueError, AttributeError, BadInput):
            return None
        if not isinstance(areas, list):
            return None
        out = {}
        for area in areas:
            files = area.get('files') if isinstance(area, dict) else None
            if not isinstance(area, dict) or not isinstance(files if files is not None else [], list):
                return None
            for f in files or []:
                shapes = f.get('shapes') if isinstance(f, dict) else None
                if not isinstance(f, dict) or not isinstance(f.get('path'), str) or not isinstance(shapes if shapes is not None else [], list):
                    return None
                for sh in shapes or []:
                    if not isinstance(sh, dict):
                        return None
                    if sh.get('shape') == 'Boundary':
                        out[f['path']] = out.get(f['path'], ()) + line_ranges(sh.get('lines'))
        return {path: WHOLE_FILE for path in out} if self.by_file else out

    def searches_for(self, folder, run_dir):
        """Derived searches for every candidate under a hunt folder, or every item under an items folder."""
        boundary, searched, skipped, seen, unmapped, shaped = self.boundary_ranges(run_dir), 0, 0, 0, 0, 0
        # While the owner's guard on released items runs, a hunt candidate in a file with a Boundary part is held
        # back by the file rule's own test (the same read of the map, every Boundary file whole), until the owner's
        # logged word names it.
        by_file, held = {path: WHOLE_FILE for path in boundary or {}} if self.guard else {}, []
        for name in sorted(os.listdir(folder)):
            sub = os.path.join(folder, name)
            if name == 'private' or not os.path.isdir(sub) or not NAME_RE.fullmatch(name):
                continue
            cand, source = os.path.join(sub, 'candidates.json'), os.path.join(sub, 'SOURCE.md')
            if os.path.exists(os.path.join(sub, PRIVATE_FILE)) or os.path.exists(os.path.join(sub, RELEASED_FILE)):
                skipped += 1                       # a private item, or a released one the owner has not read: no
                continue                           # file in its folder is opened
            if os.path.isfile(cand):
                try:
                    with open(cand, encoding='utf-8') as f:
                        data = json.load(f)
                except (OSError, ValueError):
                    self.fail(f'the candidates of {name}', 1, 'candidates.json cannot be read or does not parse')
                    continue
                rows = data.get('candidates') if isinstance(data, dict) else data
                for c in rows if isinstance(rows, list) else []:
                    if not isinstance(c, dict):
                        continue
                    seen += 1
                    if boundary is None:           # which lines are Boundary is unknown: nothing of it is sent
                        unmapped += 1
                        continue
                    if marked_private(sub, c) or cites_boundary(c, boundary):
                        skipped += 1
                        continue
                    cid = c.get('id') if isinstance(c.get('id'), str) else ''
                    m = NAME_RE.fullmatch(cid)
                    if cites_boundary(c, by_file) and cid not in self.owner_read:
                        held.append(m.group(0) if m else 'one with no plain id')
                        continue
                    if m is None or '..' in cid:
                        self.fail(f'a candidate of {name}', 1, 'its id is not a plain name, so no file can be named for it')
                        continue
                    title, claim = str(c.get('title') or ''), str(c.get('claim') or '')
                    shaped += self.shaped(title + ' ' + claim)
                    searched += self.save_phrases(m.group(0), phrases_of(title, claim))
            elif os.path.isfile(source):
                seen += 1
                with open(source, encoding='utf-8', errors='replace') as f:
                    lines = f.read().splitlines()
                title = next((ln[2:].strip() for ln in lines if ln.startswith('# ')), '')
                shaped += self.shaped(title)
                searched += self.save_phrases(name, phrases_of(title))
        print(f'searches for {os.path.relpath(folder, run_dir)}: {seen} candidate(s) or item(s) read, {searched} search(es) made, '
              f'{skipped} left out as private (marked, citing a line inside a Boundary range, on the private route, or '
              f'released and not yet read by the owner); nothing of theirs was sent')
        if shaped:
            print(f'secret-shaped text: {shaped} candidate(s) or item(s) held words the kit\'s shape rules flag; those words '
                  'were left out of their searches')
        if unmapped:
            self.fail(f'searches for {os.path.relpath(folder, run_dir)}', 1,
                      f'map/areas.json is missing or cannot be read, so which lines are Boundary is unknown: {unmapped} '
                      'candidate(s) were left out and nothing of theirs was sent')
        if held:
            print(f'held for the owner: {len(held)} candidate(s) cite a file with a Boundary part, all lines outside its range. '
                  f'While his guard on released items runs, nothing of them is sent to a search until his word is logged '
                  f'for each and its id is given with --owner-read: {", ".join(held)}')

    def private_reason(self, item, run_dir, unknown_ok=False):
        """Why nothing may be searched under this id, or '' when it may. The rule searches_for applies, by id: an
        item folder that holds SECURITY-ROUTE.md or RELEASED-AWAITING-OWNER.md, or sits in a folder named private;
        a candidate (under hunt/ or hunt-superseded/) that is marked, has a private/<id>.md, sits in a folder named
        private, cites a line inside a Boundary range, or is held for the owner. A map or a candidates.json that
        cannot be read, and (unless unknown_ok) an id that names no item and no candidate, are reasons too: whether
        the id is private cannot be read."""
        items = os.path.join(run_dir, 'items')
        if os.path.exists(os.path.join(items, 'private', item)):
            return 'it is in a folder named private'
        folder = os.path.join(items, item)
        if os.path.exists(os.path.join(folder, PRIVATE_FILE)) or os.path.exists(os.path.join(folder, RELEASED_FILE)):
            return 'its item is on the private route, or released and not yet read by the owner'
        known = os.path.isdir(folder)
        for top in (os.path.join(run_dir, 'hunt'), os.path.join(run_dir, 'hunt-superseded')):
            for name in sorted(os.listdir(top)) if os.path.isdir(top) else []:
                sub = os.path.join(top, name)
                cand = os.path.join(sub, 'candidates.json')
                if not os.path.isfile(cand):
                    continue
                try:
                    with open(cand, encoding='utf-8') as f:
                        data = json.load(f)
                except (OSError, ValueError):
                    return f'the candidates of {name} cannot be read, so whether the id is private cannot be read'
                rows = data.get('candidates') if isinstance(data, dict) else data
                for c in rows if isinstance(rows, list) else []:
                    if not isinstance(c, dict) or c.get('id') != item:
                        continue
                    known = True
                    if name == 'private' or marked_private(sub, c):
                        return 'it is a candidate marked private'
                    boundary = self.boundary_ranges(run_dir)
                    if boundary is None:
                        return 'map/areas.json is missing or cannot be read, so whether the candidate is private cannot be read'
                    if cites_boundary(c, boundary):
                        return 'it is a candidate that cites a line inside a Boundary range'
                    if self.guard and cites_boundary(c, {p: WHOLE_FILE for p in boundary}) and item not in self.owner_read:
                        return 'it is a candidate held for the owner'
        if not known and not unknown_ok:
            return 'it names no item folder and no candidate of this run, so whether it is private cannot be read'
        return ''

    @staticmethod
    def shaped(text):
        """1 when the kit's secret-shape rules flag something in text, else 0."""
        rules = shape_rules()
        return int(bool(rules and rules(text)))

    def phrases_file(self, item, path, run_dir):
        """The phrases a role asked for, one per line of a file inside the run folder, each searched as written,
        unless private_reason gives a reason for the id: then none is read or sent."""
        why = self.private_reason(item, run_dir)
        if why:
            self.fail(f'the phrases of {item}', 1, f'left out: {why}; nothing of them was sent')
            return
        try:
            with open(path, encoding='utf-8') as f:
                lines = [ln.strip().strip('"').strip() for ln in f if ln.strip() and not ln.lstrip().startswith('#')]
        except OSError as e:
            self.fail(f'the phrases of {item}', 1, str(e))
            return
        phrases = []
        for ln in lines:
            m = WORDS_RE.fullmatch(ln)
            if m is None:
                shown = '(not shown: secret-shaped)' if self.shaped(ln) else repr(ln[:60])
                self.fail(f'a phrase of {item}', 1, f'{shown} is not one line of words, or starts like an option')
                continue
            phrases.append([m.group(0)])
        n = self.save_phrases(item, phrases)
        print(f'phrases for {item}: {len(phrases)} asked for, {n} searched now')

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
    ap.add_argument('--searches-for', action='append', default=[], metavar='FOLDER',
                    help='derive and save searches for each candidate under $RUN/hunt or $RUN/hunt-superseded, or each item under '
                         '$RUN/items (repeatable)')
    ap.add_argument('--phrases', action='append', default=[], metavar='ID=FILE',
                    help='save one search per line of FILE (inside the run folder) as searches/<ID>-<n>.json (repeatable)')
    ap.add_argument('--owner-read', action='append', default=[], metavar='ID',
                    help="a hunt candidate in a file with a Boundary part that the owner's logged word names: it is searched "
                         'while his guard on released items runs (repeatable; refused when owner-talk.jsonl has no such line)')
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
        only_searches = only == ['searches']
        for p in [] if only_searches else only:
            if p not in PARTS:
                raise BadInput(f'--only {p!r} is not one of {", ".join(PARTS)}, or the one word searches')
        run_dir = os.path.dirname(out)
        folders = []
        for f in a.searches_for:
            real = inside(f if os.path.isabs(f) else os.path.join(run_dir, f), run_dir)   # only a folder of this run
            if not os.path.isdir(real) or os.path.basename(real) not in ('hunt', 'hunt-superseded', 'items'):
                raise BadInput(f'--searches-for {f!r} is not the hunt, hunt-superseded or items folder of this run')
            folders.append(real)
        phrase_files = []
        for s in a.phrases:
            name, eq, f = s.partition('=')
            if not eq or not f:
                raise BadInput(f'--phrases {s!r} is not ID=FILE')
            real = inside(f if os.path.isabs(f) else os.path.join(run_dir, f), run_dir)
            if not os.path.isfile(real):
                raise BadInput(f'--phrases file {f!r} is not a file in this run\'s folder')
            phrase_files.append((checked(name, NAME_RE, '--phrases id'), real))
        if any(n <= 0 for n in a.pr):
            raise BadInput('--pr takes a pull request number')
        clone = env.get('WORKDIR') or ''
        no_fetch = env.get('NO_FETCH') == '1'
        by_file = checked(env.get('PRIVATE_BY_FILE') or '0', re.compile('[01]'), 'setting PRIVATE_BY_FILE') == '1'
        guard = checked(env.get('RELEASE_GUARD') or 'on', re.compile('on|off'), 'setting RELEASE_GUARD') == 'on'
        owner_read = [checked(i, NAME_RE, '--owner-read') for i in a.owner_read]
        unnamed = sorted(set(owner_read) - owner_named(os.path.join(os.path.dirname(runs), 'owner-talk.jsonl'), owner_read))
        if unnamed:
            raise BadInput(f'--owner-read {", ".join(unnamed)}: no line of owner-talk.jsonl written for the owner names '
                           'that id (session.py say --who owner)')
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
    s.by_file, s.guard, s.owner_read = by_file, guard, frozenset(owner_read)
    if no_fetch:
        s.read_at()
        s.write('NO-REMOTE.md', NO_REMOTE_TEXT)
        for name in NO_REMOTE_LISTS:          # "none, by fact": an empty list and a receipt that says its read is sound
            s.write(name, '[]\n')
            s.write(name + '.exit', '0\n')
        print(f'save_reads: NO_FETCH=1, gh was not called; {len(s.written)} file(s) written, 0 read(s) failed')
        return 0

    def want(part):
        return False if only_searches else (part in only if only else True)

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
        why = s.private_reason(name, run_dir, unknown_ok=True)   # a --search name need not be an id
        if why:
            s.fail(f'the search {name}', 1, f'left out: {why}; nothing of it was sent')
            continue
        s.save_search(name, [words])
    for folder in folders:
        s.searches_for(folder, run_dir)
    for item, path in phrase_files:
        s.phrases_file(item, path, run_dir)
    if searches or folders or phrase_files:
        s.index()               # so the index is written even when no search was due: zero candidates is a fact too
    s.write_index()
    if not only_searches:
        s.read_at()
    print(f'save_reads: {len(s.written)} file(s) written, {len(s.failed)} read(s) failed')
    return 1 if s.failed else 0


if __name__ == '__main__':
    _loop_settings()
    sys.exit(main(sys.argv[1:]))
