#!/usr/bin/env python3
"""helper_audit.py: after helpers return, check they kept to their sandbox (2026-11-19).

Repeated slips in the Nov 17-19 batches: helpers ran `git fetch` in the shared clone, wrote files under /tmp, and
edited the operator agent's skills without review. This prints what changed since a time, so the parent can say so or undo it.
It reports; it does not undo anything.

Usage: helper_audit.py --since "2026-11-19 09:00"   (local time)   [--repo $ROOT/repo]
Env: ROOT (default ~/Projects/roadmap-contributions), SKILLS (the operator agent's skills folder).
Exit 0 = nothing found, 1 = something to look at.
"""
import argparse, datetime, os, subprocess as sp, sys

ap = argparse.ArgumentParser()
ap.add_argument('--since', required=True)
ap.add_argument('--repo', default=os.path.join(os.environ.get('ROOT', '~/Projects/roadmap-contributions'), 'repo'))
a = ap.parse_args()
since = datetime.datetime.strptime(a.since, '%Y-%m-%d %H:%M').timestamp()
repo = os.path.expanduser(a.repo)
found = []

# 1. shared clone: fetches and ref moves (reflog of remote-tracking refs), and a dirty tree
for ref in ('refs/remotes/upstream/main', 'refs/remotes/origin/main'):
    log = sp.run(['git', 'reflog', 'show', '--date=unix', '--format=%gd %gs', ref], cwd=repo, capture_output=True, text=True).stdout
    for line in log.splitlines():
        try:
            t = int(line.split('@{')[1].split('}')[0])
        except (IndexError, ValueError):
            continue
        if t >= since:
            found.append(f'shared clone {ref} moved at {datetime.datetime.fromtimestamp(t):%H:%M}: {line.split("} ", 1)[-1]} '
                         '(fine if you, the parent, fetched; a helper must not)')
dirty = sp.run(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=repo, capture_output=True, text=True).stdout.strip()
if dirty:
    found.append('shared clone has tracked changes:\n    ' + dirty.replace('\n', '\n    '))

# 2. files written under /tmp (helpers must use $SCRATCH, the agent's scratch folder); grouped by top-level entry
tops = {}
root = '/private/tmp' if os.path.isdir('/private/tmp') else '/tmp'   # /tmp is a symlink on macOS: walk once
for dp, dn, fn in os.walk(root):
    dn[:] = [d for d in dn if not d.startswith(('com.apple', 'launchd', 'tmux'))]
    for f in fn:
        p = os.path.join(dp, f)
        try:
            st = os.lstat(p)
        except OSError:
            continue
        if st.st_mtime >= since and st.st_uid == os.getuid():
            top = os.path.join(root, os.path.relpath(p, root).split(os.sep)[0])
            tops[top] = tops.get(top, 0) + 1
for top, n in sorted(tops.items()):
    found.append(f'/tmp: {top} ({n} new file{"s" if n != 1 else ""})')

# 3. skill files changed (helpers propose skill edits in a file; only the parent edits skills)
skills = os.environ.get('SKILLS', '')   # the operator agent's skills folder; unset = section skipped, said below
if not skills:
    print('NOTE: SKILLS is not set; skill files were not checked')
for dp, dn, fn in os.walk(skills):
    dn[:] = [d for d in dn if d not in ('.git', '__pycache__', '.archive')]
    for f in fn:
        if f.startswith('.') and dp == skills:   # the agent runtime's own usage/curator ledgers
            continue
        p = os.path.join(dp, f)
        if os.path.getmtime(p) >= since:
            found.append(f'skill file changed: {p} (yours? if a helper did it, review or revert)')

for f in found:
    print('CHECK:', f)
print(f'helper_audit: {len(found)} item(s) since {a.since}')
sys.exit(1 if found else 0)
