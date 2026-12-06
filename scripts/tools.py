#!/usr/bin/env python3
"""The outside tools the kit uses: one table, and (v0.9.2) checking them and bringing them up to date at Start.

    python3 scripts/tools.py check      for each tool: the version installed here and the newest upstream. Reads only
    python3 scripts/tools.py update     bring each tool to its newest version, and say what changed
    python3 scripts/tools.py start      what the Coordinator runs at Start, before preflight. By TOOL_UPDATE:
                                        auto: `update`; ask (the default): `check`, and a line that starts `ASK:`
                                        when a tool is behind; off: the installed versions only, with no network

TOOLS below is the one table. A new tool is one entry: its name, the loop.env setting that says where it is on this
machine, what that setting holds (a command, a folder, a file), where it comes from upstream, and whether it is a
checklist-audit skill that HUNT_SKILLS may name (agents/methods/checklist-audit.md). A tool whose setting is empty
is skipped with a NOTE.

How each kind is checked and brought up to date:
- A command installed by Homebrew (`brew`, the entry's formula): installed and latest from `brew info --json=v2`,
  and `brew upgrade <formula>`. A command not installed by Homebrew is reported and never changed.
- A folder that is a git clone (or sits inside one): installed = HEAD; latest = the remote's head of the branch it
  tracks (`git ls-remote`). Update: `git fetch`, then a fast-forward only. A clone with local changes, or whose
  history does not lead to the new head, is refused and left as it is. A folder inside a repository it is not the
  top of, with any PROVENANCE file beside it, is a copy (below), and that repository is never fetched or moved.
- A folder that is an unmodified copy of a folder of a repository, with a file `PROVENANCE-*.md` beside it that names
  the source (a line `Source: <url>`), the folder inside it (`Folder: <path>`) and the commit (40 hex digits):
  latest = upstream HEAD. Update: a fresh clone of upstream, a check that the copy is still the folder at its
  commit (a copy that differs is refused), a fresh copy of the folder at HEAD, and the PROVENANCE file rewritten.
  The new copy is staged in <folder>.update-<12> and the old one moved to <folder>.old-<12> for the swap; the
  .old- folder is deleted only after the PROVENANCE file names the new commit. Either folder still there (an update
  stopped part way) is refused before anything is read, and a tool folder that is missing beside one is an error
  that names it. File names are read as git stores them (`-z`, no quoting); a name in either commit that is not a
  plain path inside the folder is refused before anything is written. Two or more PROVENANCE-*.md files beside the
  folder, not exactly one of them naming it, are refused: which one is its own cannot be told, and nothing is touched.
- Neither: its version cannot be told, and it is not changed (a NOTE).
For a skill folder the files that changed are listed.

Every command writes what it found to $STATE_DIR/tools/LAST.json (`manifest.py tools` copies it into the run
manifest as `tools`), and `update` adds one line per tool that changed to $STATE_DIR/config-changes.md.
`update`, and `start` under auto, refuse to run inside a role (LOOP_ROLE is set by loop.py run-role): only the
Coordinator updates tools, at Start. NO_FETCH=1 keeps the target repository unfetched; it does not stop these
commands from using the network. TOOL_UPDATE=off does.

Standard library only. Importing this file reads no settings file and starts nothing.
"""
import json
import os
import re
import shutil
import stat
import subprocess as sp
import sys
import tempfile
import time


class Tool:
    """One outside tool.

    name      the tool's name; for a skill, the name HUNT_SKILLS and a Hunter's task file use
    setting   the loop.env setting that says where it is here
    form      'cmd' (a command on PATH or a path), 'dir' (a folder) or 'file' (a file in the skill's folder)
    upstream  where it comes from: a git URL. Empty when only the folder's own clone or PROVENANCE file can say
    folder    for a skill copied out of a larger repository: the folder inside upstream it is a copy of
    brew      for a command installed by Homebrew: the formula
    skill     True for a checklist-audit skill
    """
    def __init__(self, name, setting, form, upstream='', folder='', brew='', skill=False):
        self.name, self.setting, self.form = name, setting, form
        self.upstream, self.folder, self.brew, self.skill = upstream, folder, brew, skill


# The one table. The order of the skills is the default preference order of HUNT_SKILLS: the card's order.
TOOLS = (
    Tool('fmsm', 'FMSM_SKILL_DIR', 'dir', upstream='https://github.com/XiNian-dada/Fuck_My_Shit_Mountain',
         folder='fuck-my-shit-mountain', skill=True),
    Tool('trail-of-bits', 'TOB_SKILLS_DIR', 'dir', upstream='https://github.com/trailofbits/skills', skill=True),
    Tool('tech-debt-audit', 'TECH_DEBT_SKILL', 'file', skill=True),
    Tool('open-code-review', 'OCR_BIN', 'cmd', upstream='https://github.com/alibaba/open-code-review',
         brew='open-code-review', skill=True),
)
SKILLS = tuple(t.name for t in TOOLS if t.skill)
SKILL_RE = re.compile(r'[a-z][a-z0-9-]{0,40}')


def tool(name):
    return next((t for t in TOOLS if t.name == name), None)


def setup_problem(t, get, which=None):
    """'' when the tool's setting names something that is there, else why not. get(key) reads a setting; which(cmd)
    finds a command (default shutil.which)."""
    import shutil
    val = get(t.setting) or ''
    if not val:
        return f'{t.setting} is not set'
    if t.form == 'dir':
        ok = os.path.isdir(val)
    elif t.form == 'file':
        ok = os.path.isfile(val)
    else:
        ok = bool((which or shutil.which)(val))
    return '' if ok else f'{t.setting}={val} is not {"a folder" if t.form == "dir" else "a file" if t.form == "file" else "a command"}'


def hunt_skills(text):
    """(skills, problems) for a comma-separated list of skill names, in the order given. problems: lines that start
    `ERROR:`. An empty text gives no skills and no problem."""
    out, probs = [], []
    for raw in (text or '').split(','):
        name = raw.strip().lower()
        if not name:
            continue
        m = SKILL_RE.fullmatch(name)
        known = next((s for s in SKILLS if m and s == m.group(0)), '')
        if not known:
            probs.append(f'ERROR: HUNT_SKILLS: unknown skill {name[:40]!r} (one of {", ".join(SKILLS)})')
        elif known in out:
            probs.append(f'ERROR: HUNT_SKILLS: the skill {known} is named twice')
        else:
            out.append(known)
    return out, probs


def skill_lines(text, get, source='HUNT_SKILLS'):
    """Every ERROR:, MISSING: and NOTE: line about the skills a run's Hunters may use. text: the owner's words for
    the run, else HUNT_SKILLS. Unset: the card's four skills as before, and a NOTE."""
    if not (text or '').strip():
        return [f'NOTE: HUNT_SKILLS is not set: a checklist-audit Hunter may use any of {", ".join(SKILLS)}, as before; '
                'no skill folder was checked. Set it to choose, for example HUNT_SKILLS=fmsm']
    skills, probs = hunt_skills(text)
    probs = [p.replace('HUNT_SKILLS', source, 1) for p in probs]
    for name in skills:
        why = setup_problem(tool(name), get)
        if why:
            probs.append(f'MISSING: {source}: {name} is named but not set up ({why})')
    return probs


# ---------------------------------------------------------------- check and update

HERE = os.path.dirname(os.path.abspath(__file__))
MODES = ('auto', 'ask', 'off')
SHA_RE = re.compile(r'\b[0-9a-f]{40}\b')
URL_RE = re.compile(r'(?:https://|file://|/)[A-Za-z0-9._~/@+-]{1,300}')
CMD_RE = re.compile(r'[A-Za-z0-9._/+-]{1,300}')
REL_RE = re.compile(r'[A-Za-z0-9._][A-Za-z0-9._/-]{0,200}')
TAG_RE = re.compile(r'refs/tags/v?(\d{1,6}(?:\.\d{1,6}){0,3})$')
IGNORED = ('.DS_Store',)


def run(args, cwd=None, timeout=300, binary=False):
    """(exit code, stdout, stderr). 127 when the command cannot start."""
    try:
        p = sp.run(args, cwd=cwd, capture_output=True, text=not binary, timeout=timeout)
    except (OSError, sp.TimeoutExpired) as e:
        return 127, b'' if binary else '', str(e)
    return p.returncode, p.stdout if binary else p.stdout.strip(), p.stderr if binary else p.stderr.strip()


def short(sha):
    return sha[:12] if sha else 'unknown'


class Result:
    """What one tool was found at, and what was done."""
    def __init__(self, t):
        self.name, self.setting = t.name, t.setting
        self.kind, self.source, self.before, self.after, self.latest = '', '', '', '', ''
        self.action, self.note, self.changed = '', '', []

    def record(self):
        return {'name': self.name, 'setting': self.setting, 'kind': self.kind, 'source': self.source,
                'before': self.before or None, 'after': self.after or self.before or None, 'latest': self.latest or None,
                'action': self.action, 'changed': self.changed, 'note': self.note}


# ---- a command from Homebrew

def brew_versions(formula):
    """(installed, latest) from `brew info --json=v2`, or ('', '') when brew or the formula is not there."""
    rc, out, _ = run(['brew', 'info', '--json=v2', formula], timeout=120)
    if rc:
        return '', ''
    try:
        f = json.loads(out)['formulae'][0]
        installed = (f.get('installed') or [{}])[-1].get('version') or ''
        return installed, (f.get('versions') or {}).get('stable') or ''
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        return '', ''


def newest_tag(url):
    """The newest version tag of a git URL from the table, or ''."""
    rc, out, _ = run(['git', 'ls-remote', '--tags', '--refs', url], timeout=60)
    best = ()
    for line in out.splitlines() if not rc else []:
        m = TAG_RE.search(line)
        if m:
            best = max(best, tuple(int(x) for x in m.group(1).split('.')))
    return '.'.join(str(x) for x in best)


def command(t, r, val, mode):
    if t.brew:
        installed, latest = brew_versions(t.brew)
        if installed:
            r.kind, r.source, r.before, r.latest = 'brew', f'brew formula {t.brew}', installed, latest
            if mode == 'local':
                r.latest, r.action = '', 'not checked'
            elif mode == 'check':
                r.action = 'up to date' if installed == latest else 'update available'
                r.note = "latest is Homebrew's, as of its last update; brew upgrade updates Homebrew first"
            else:
                rc, out, err = run(['brew', 'upgrade', t.brew], timeout=900)
                after, latest = brew_versions(t.brew)
                r.after, r.latest = after or installed, latest
                if rc and after == installed and installed != latest:
                    r.action, r.note = 'error', f'brew upgrade failed: {(err or out)[-200:]}'
                else:
                    r.action = 'updated' if r.after != installed else 'already latest'
            return
    m = CMD_RE.fullmatch(val)
    rc, out, err = run([m.group(0), '--version'], timeout=60) if m else (127, '', '')
    r.kind, r.source = 'command', 'not installed by Homebrew'
    r.before = (out or err).splitlines()[0][:80] if not rc and (out or err) else 'unknown'
    r.latest = newest_tag(t.upstream) if t.upstream and mode != 'local' else ''
    r.action = 'not changed'
    r.note = (f'{t.setting} is not a Homebrew install of {t.brew}: update it by hand' if t.brew else
              'a command not installed by Homebrew is not updated by this script')


# ---- a git clone

def clone_top(folder):
    rc, top, _ = run(['git', 'rev-parse', '--show-toplevel'], cwd=folder)
    return os.path.realpath(top) if not rc and top else ''


def tracked(top):
    """(remote, ref): the remote and branch the clone's branch tracks, else ('origin', 'HEAD') for a detached clone."""
    rc, up, _ = run(['git', 'rev-parse', '--abbrev-ref', '--symbolic-full-name', '@{u}'], cwd=top)
    remote, _, branch = up.partition('/') if not rc else ('', '', '')
    if remote and branch:
        return remote, 'refs/heads/' + branch
    return 'origin', 'HEAD'


def clone(t, r, folder, top, mode):
    sub = os.path.relpath(folder, top)
    sub = '' if sub == '.' else sub
    remote, ref = tracked(top)
    _, url, _ = run(['git', 'remote', 'get-url', remote], cwd=top)
    r.kind, r.source = 'clone', f'git clone of {url or remote}' + (f', folder {sub}' if sub else '')
    _, r.before, _ = run(['git', 'rev-parse', 'HEAD'], cwd=top)
    if mode == 'local':
        r.action = 'not checked'
        return
    rc, out, err = run(['git', 'ls-remote', remote, ref], cwd=top, timeout=120)
    found = SHA_RE.search(out or '')
    r.latest = found.group(0) if not rc and found else ''
    if mode == 'check':
        r.action = ('latest unknown' if not r.latest else 'up to date' if r.latest == r.before else 'update available')
        if not r.latest:
            r.note = f'git ls-remote {remote} failed: {err[-160:]}'
        return
    rc, dirty, _ = run(['git', 'status', '--porcelain'], cwd=top)
    if rc or dirty:
        r.action, r.note = 'refused', 'the clone has local changes (git status is not clean); nothing was touched'
        return
    rc, _, err = run(['git', 'fetch', '--quiet', remote, ref], cwd=top, timeout=600)
    _, new, _ = run(['git', 'rev-parse', 'FETCH_HEAD'], cwd=top)
    if rc or not SHA_RE.fullmatch(new or ''):
        r.action, r.note = 'error', f'git fetch {remote} failed: {err[-200:]}'
        return
    r.latest = new
    if new == r.before:
        r.action = 'already latest'
        return
    if run(['git', 'merge-base', '--is-ancestor', 'HEAD', 'FETCH_HEAD'], cwd=top)[0]:
        r.action, r.note = 'refused', 'the new head is not a fast-forward of this clone; nothing was changed'
        return
    on_branch = not run(['git', 'symbolic-ref', '-q', 'HEAD'], cwd=top)[0]
    step = ['git', 'merge', '--ff-only', '--quiet', 'FETCH_HEAD'] if on_branch else \
        ['git', 'checkout', '--quiet', '--detach', 'FETCH_HEAD']
    rc, _, err = run(step, cwd=top)
    if rc:
        r.action, r.note = 'error', f'the fast-forward failed: {err[-200:]}'
        return
    r.after, r.action = new, 'updated'
    r.changed = git_names(['git', 'diff', '--name-only', '-z', r.before, new, '--', sub or '.'], top)[1]


# ---- a copy with a PROVENANCE file

def provenance_names(folder):
    """The names of the PROVENANCE-*.md files beside the folder, sorted. A parent folder that cannot be listed
    raises: what is beside the folder is unknown, never "none" (the tool is then an error, look_safely)."""
    try:
        names = os.listdir(os.path.dirname(folder))
    except FileNotFoundError:
        return []
    return sorted(n for n in names if n.startswith('PROVENANCE-') and n.endswith('.md'))


def provenance_pick(folder, names):
    """The names among names that are the folder's own PROVENANCE file: the only one there, else each whose name
    holds the folder's name. The choice is clear only when exactly one is left."""
    return names if len(names) == 1 else [n for n in names if os.path.basename(folder) in n]


def provenance(folder):
    """(path, text) of the folder's own PROVENANCE-*.md (provenance_pick). ('', '') when there is none or the choice
    is not clear; provenance_names() tells the two apart. A parent folder that cannot be listed raises."""
    pick = provenance_pick(folder, provenance_names(folder))
    if len(pick) != 1:
        return '', ''
    path = os.path.join(os.path.dirname(folder), pick[0])
    with open(path, encoding='utf-8', errors='replace') as f:
        return path, f.read()


def field(text, name):
    m = re.search(r'(?mi)^' + name + r':[ \t]*(\S+)[ \t]*$', text)
    return m.group(1) if m else ''


def git_names(args, cwd):
    """(exit code, [names]) of a git command run with -z: each name as git stores it (no quoting, no escapes), and
    one that is not UTF-8 by its bytes (os.fsdecode). Self-run R20261205-4 D-43."""
    rc, out, _ = run(args, cwd=cwd, binary=True)
    return rc, [os.fsdecode(n) for n in (out or b'').split(b'\0') if n] if not rc else []


def tree_files(tmp, sha, sub):
    """{path inside the folder: (mode, blob)} for the folder `sub` at commit `sha` of the clone in tmp. Each path is
    the name git stores; one that is not a plain path inside the folder is kept as it is, and plain_path() says so."""
    rc, entries = git_names(['git', 'ls-tree', '-r', '-z', '--full-tree', sha, '--', sub or '.'], tmp)
    norm = os.path.normpath(sub) if sub else '.'
    prefix = '' if norm == '.' else norm + '/'
    files = {}
    for entry in entries:
        meta, _, path = entry.partition('\t')
        mode, kind, blob = (meta.split() + ['', '', ''])[:3]
        if kind == 'blob':   # a path outside the folder is kept with a leading '/', so plain_path() refuses it
            files[path[len(prefix):] if path.startswith(prefix) else '/' + path] = (mode, blob)
    return files


def plain_path(rel):
    """Whether rel is a plain path inside a folder: relative, and no part of it empty, `.` or `..`. Only such a name
    is written or compared; any other is refused before anything is written."""
    return bool(rel) and all(part not in ('', '.', '..') for part in rel.split('/'))


def local_files(folder):
    out = set()
    for d, dirs, names in os.walk(folder):
        dirs[:] = [x for x in dirs if x != '.git']
        out.update(os.path.relpath(os.path.join(d, n), folder) for n in names if n not in IGNORED)
    return out


def differs(tmp, folder, files):
    """The first file in which the copy differs from the tree, or ''."""
    extra = sorted(local_files(folder) ^ set(files))
    if extra:
        return extra[0]
    for rel, (_, blob) in sorted(files.items()):
        _, data, _ = run(['git', 'cat-file', 'blob', blob], cwd=tmp, binary=True)
        with open(os.path.join(folder, rel), 'rb') as f:
            if f.read() != data:
                return rel
    return ''


def writable(folder):
    """The folder's real path when it lies under HOME, ROOT or SCRATCH, else ''. This script writes nowhere else."""
    real = os.path.realpath(folder)
    home = os.path.expanduser('~')
    for root in filter(None, (home if home != '~' else '', os.environ.get('ROOT'), os.environ.get('SCRATCH'))):
        base = os.path.realpath(root)
        if real.startswith(base.rstrip(os.sep) + os.sep):
            return real
    return ''


def copy(t, r, folder, mode):
    path, text = provenance(folder)
    names = provenance_names(folder) if not path else []
    if names:     # self-run R20261205-4 D-16, review repair: which file is the folder's own cannot be told
        r.kind, r.action = 'unknown', 'refused'
        r.note = (f'{len(names)} PROVENANCE-*.md files are beside it and '
                  f'{"more than one" if provenance_pick(folder, names) else "none"} names the folder '
                  f'({", ".join(names[:5])}): which one is its own cannot be told, so it was not checked or changed')
        return
    if not path:
        r.kind, r.action = 'unknown', 'not changed'
        r.note = ('neither a git clone nor a copy with one PROVENANCE-*.md beside it: its version cannot be told, '
                  'so it was not checked or changed')
        return
    m_url = URL_RE.fullmatch(field(text, 'Source') or t.upstream or '')
    sub_text = field(text, 'Folder').strip('/') if field(text, 'Folder') else t.folder
    m_sub = REL_RE.fullmatch(sub_text) if sub_text else None
    old = SHA_RE.fullmatch(field(text, 'Commit')) or SHA_RE.search(text)
    r.kind, r.before = 'copy', old.group(0) if old else ''
    if not m_url or (sub_text and not m_sub) or not old:
        r.action, r.note = 'error', f'{os.path.basename(path)} does not name a source URL, a folder and a 40-digit commit'
        return
    url, sub = m_url.group(0), m_sub.group(0) if m_sub else ''
    r.source = f'copy of {url}' + (f' folder {sub}' if sub else '') + f' ({os.path.basename(path)})'
    if mode == 'local':
        r.action = 'not checked'
        return
    if mode == 'check':
        rc, out, err = run(['git', 'ls-remote', url, 'HEAD'], timeout=120)
        found = SHA_RE.search(out or '')
        r.latest = found.group(0) if not rc and found else ''
        r.action = ('latest unknown' if not r.latest else 'up to date' if r.latest == r.before else 'update available')
        return
    real, prov = writable(folder), writable(path)
    if not real or not prov:
        r.action, r.note = 'refused', 'the folder is not under HOME, ROOT or SCRATCH; this script writes nowhere else'
        return
    left = leftovers(real)
    if left:   # self-run R20261204-3 D-12: a stopped update left them; the next one is not run over them
        r.action, r.note = 'refused', (f'{", ".join(left)} beside it is left from an update that was stopped (an .old- '
                                       'folder holds the copy from before it); nothing was touched')
        return
    tmp = tempfile.mkdtemp(prefix=f'tools-{t.name}-')
    try:
        update_copy(r, real, prov, url, sub, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def leftovers(real):
    """The folders an update of the copy at real stages beside it (<name>.update-<12>, <name>.old-<12>) that are
    there now, by name. Each is left only by an update that was stopped part way. A parent folder that is not there
    holds none; one that cannot be listed raises, and the tool is an error (look_safely), never "none left"."""
    parent, base = os.path.split(real)
    try:
        names = os.listdir(parent)
    except FileNotFoundError:
        return []
    return sorted(n for n in names if n.startswith((base + '.update-', base + '.old-')))


def update_copy(r, real, prov, url, sub, tmp):
    rc, _, err = run(['git', 'clone', '--quiet', '--no-checkout', url, tmp], timeout=900)
    _, new, _ = run(['git', 'rev-parse', 'HEAD'], cwd=tmp)
    if rc or not SHA_RE.fullmatch(new or ''):
        r.action, r.note = 'error', f'git clone of {url} failed: {err[-200:]}'
        return
    r.latest = new
    if run(['git', 'cat-file', '-e', r.before + '^{commit}'], cwd=tmp)[0]:
        r.action, r.note = 'refused', 'the commit the PROVENANCE file names is not in the upstream repository'
        return
    old_files = tree_files(tmp, r.before, sub)
    new_files = tree_files(tmp, new, sub)
    odd = next((n for n in sorted(old_files) + sorted(new_files) if not plain_path(n)), None)
    if odd is not None:
        r.action, r.note = 'refused', (f'upstream holds a file name that is not a plain path inside the folder '
                                       f'({odd!r}); nothing was touched')
        return
    bad = differs(tmp, real, old_files)
    if bad:
        r.action, r.note = 'refused', f'the copy differs from {short(r.before)} (first: {bad}); nothing was touched'
        return
    if new == r.before:
        r.action = 'already latest'
        return
    stage, aside = real + '.update-' + new[:12], real + '.old-' + r.before[:12]
    os.makedirs(stage)
    for rel, (fmode, blob) in new_files.items():
        dest = os.path.join(stage, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        _, data, _ = run(['git', 'cat-file', 'blob', blob], cwd=tmp, binary=True)
        with open(dest, 'wb') as f:
            f.write(data)
        if fmode == '100755':
            # Owner execute bit only: git records just "executable", and the copy belongs to the owner alone.
            os.chmod(dest, os.stat(dest).st_mode | stat.S_IXUSR)
    os.rename(real, aside)
    os.rename(stage, real)
    r.changed = git_names(['git', 'diff', '--name-only', '-z', r.before, new, '--', sub or '.'], tmp)[1]
    with open(prov + '.tmp', 'w', encoding='utf-8') as f:
        f.write(f'# Provenance of {os.path.basename(real)}\n\n'
                f'Source: {url}\nFolder: {sub or "."}\nCommit: {new}\n'
                f'Copied: {now()} by scripts/tools.py update, from upstream HEAD\nPrevious commit: {r.before}\n\n'
                'An unmodified copy of that folder at that commit. Do not edit it: `tools.py update` refuses a copy '
                'that differs from its commit.\n')
    os.replace(prov + '.tmp', prov)
    # Only now, with the PROVENANCE file naming the new commit, is the .old- folder deleted: until then it marks the
    # update as stopped (self-run R20261205-4 D-5). It was checked above to be the folder at its commit, so nothing of
    # the owner's is lost.
    shutil.rmtree(aside)
    r.after, r.action = new, 'updated'


# ---- one tool, all tools

def look(t, mode, get):
    """The Result for one tool. mode: local (no network), check, or update."""
    r = Result(t)
    val = get(t.setting) or ''
    if not val:
        r.action, r.note = 'skipped', f'{t.setting} is not set'
        return r
    if t.form == 'cmd':
        command(t, r, val, mode)
        return r
    folder = val if t.form == 'dir' else os.path.dirname(val)
    if not os.path.isdir(folder):
        left = leftovers(os.path.realpath(folder))
        if left:      # a stop between the two renames of an update: the copy is not lost, and that is said
            r.action, r.note = 'error', (f'{t.setting}={val} is not there, and {", ".join(left)} beside it is left from '
                                         'an update that was stopped (an .old- folder holds the copy from before it)')
        else:
            r.action, r.note = 'skipped', f'{t.setting}={val} is not there'
        return r
    folder = os.path.realpath(folder)
    top = clone_top(folder)
    # A folder inside a repository it is not the top of, with any PROVENANCE file beside it, is a copy: the repository
    # around it (a dotfiles or project repository) is not the tool's, and is never fetched or moved (self-run
    # R20261205-4 D-16). Two or more such files, not exactly one naming the folder, still make it a copy, which copy()
    # refuses (D-16, review repair). A folder that is the top of its clone, or one inside a clone with no PROVENANCE
    # file beside it, is a clone.
    if top and (top == folder or not provenance_names(folder)):
        clone(t, r, folder, top, mode)
    else:
        copy(t, r, folder, mode)
    return r


def now():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


def line(r):
    if r.action == 'skipped':
        return f'NOTE: {r.name}: skipped ({r.note})'
    v = (lambda x: short(x) if SHA_RE.fullmatch(x or '') else (x or 'unknown'))
    head = {'refused': 'REFUSED: ', 'error': 'ERROR: '}.get(r.action, '')
    if r.action in ('updated',):
        text = f'{r.name}: {v(r.before)} -> {v(r.after)}, updated' + (f', {len(r.changed)} file(s) changed'
                                                                       if r.kind in ('clone', 'copy') else '')
    elif r.action in ('already latest', 'not checked', 'not changed'):
        text = f'{r.name}: {v(r.before)}, {r.action}' + (f'; upstream newest {v(r.latest)}' if r.latest else '')
    else:
        text = f'{r.name}: installed {v(r.before)}, latest {v(r.latest)}, {r.action}'
    return head + text + f' ({r.source or r.kind})' + (f'. {r.note}' if r.note else '')


def record(command_name, mode_word, results):
    """Write $STATE_DIR/tools/LAST.json and, for each tool that changed, a line of $STATE_DIR/config-changes.md."""
    sd = os.environ.get('STATE_DIR')
    if not sd:
        print('NOTE: STATE_DIR is not set: what was found is not recorded for the run manifest')
        return
    folder = os.path.join(sd, 'tools')
    os.makedirs(folder, exist_ok=True)
    data = {'at': now(), 'command': command_name, 'tool_update': mode_word, 'tools': [r.record() for r in results]}
    with open(os.path.join(folder, 'LAST.json.tmp'), 'w') as f:
        json.dump(data, f, indent=1)
    os.replace(os.path.join(folder, 'LAST.json.tmp'), os.path.join(folder, 'LAST.json'))
    changed = [r for r in results if r.action == 'updated']
    if changed:
        with open(os.path.join(sd, 'config-changes.md'), 'a', encoding='utf-8') as f:
            for r in changed:
                f.write(f'- {data["at"]} tools.py update: {r.name} {short(r.before)} -> {short(r.after)} ({r.source})'
                        + (f', files changed: {", ".join(r.changed[:20])}' if r.changed else '') + '\n')


def summary(results):
    done = [r.name for r in results if r.action == 'updated']
    behind = [r.name for r in results if r.action == 'update available']
    bad = [r.name for r in results if r.action in ('refused', 'error')]
    skipped = [r.name for r in results if r.action == 'skipped']
    return (f'tools: {len(done)} changed' + (f' ({", ".join(done)})' if done else '')
            + (f', {len(behind)} behind ({", ".join(behind)})' if behind else '')
            + (f', {len(bad)} refused or failed ({", ".join(bad)})' if bad else '')
            + f', {len(skipped)} skipped')


def look_safely(t, mode, get):
    """look(), with anything it raises turned into an error for that tool, so every other tool is still looked at
    and LAST.json is still written (self-run R20261204-3 D-12: one leftover folder ended the command)."""
    try:
        return look(t, mode, get)
    except Exception as e:     # the tool's line says what failed; the exit is 1 under update
        r = Result(t)
        r.action, r.note = 'error', f'{type(e).__name__}: {str(e)[:300]}'
        return r


def go(mode, command_name, mode_word):
    get = os.environ.get
    results = [look_safely(t, mode, get) for t in TOOLS]
    for r in results:
        print(line(r))
    record(command_name, mode_word, results)
    print(summary(results))
    return results


def _loop_settings():
    """Fill unset settings from the kit's loop.env (scripts/loopenv.py). Called by main, never on import: loopenv.py
    imports this file for the skill names."""
    sys.path.insert(0, HERE)
    import loopenv
    loopenv.load()


def main(argv):
    _loop_settings()
    cmd = argv[0] if argv else ''
    if cmd not in ('check', 'update', 'start'):
        print(__doc__)
        return 2
    word = (os.environ.get('TOOL_UPDATE') or 'ask').strip().lower()
    if word not in MODES:
        print(f'ERROR: TOOL_UPDATE must be auto, ask or off (got {word[:20]!r})')
        return 2
    updating = cmd == 'update' or (cmd == 'start' and word == 'auto')
    if updating and os.environ.get('LOOP_ROLE'):
        print(f'REFUSED: tools.py {cmd} runs inside a role ({os.environ["LOOP_ROLE"][:40]}). Only the Coordinator '
              'updates tools, at Start, before any role starts')
        return 2
    if cmd == 'start' and word == 'off':
        print('NOTE: TOOL_UPDATE=off: no tool was checked against upstream or updated; the installed versions follow')
        go('local', 'start', word)
        return 0
    if os.environ.get('NO_FETCH') == '1':
        print('NOTE: NO_FETCH=1 keeps the target repository unfetched. It does not stop this script: checking and '
              'updating tools use the network unless TOOL_UPDATE=off')
    results = go('update' if updating else 'check', cmd, word)
    if updating:
        return 1 if any(r.action in ('refused', 'error') for r in results) else 0
    behind = [r.name for r in results if r.action == 'update available']
    if cmd == 'start' and behind:
        print(f'ASK: TOOL_UPDATE=ask and {len(behind)} tool(s) have a newer version ({", ".join(behind)}). Ask the owner '
              'whether to update; on his yes run `python3 scripts/tools.py update`, then go on to preflight')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
