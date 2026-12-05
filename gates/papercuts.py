#!/usr/bin/env python3
"""Collect agent papercuts (2026-11-29, idea from Uber's skill-evals post; Austin approved).

Agents append one line per tool/doc/check misbehaviour to <slug>/PAPERCUTS.md:
    - tried: ... | expected: ... | happened: ... | fix: ...
A Hunter writes the same lines, without the leading dash, as strings in the list `papercuts` at the top level of
its run.json (agents/hunter.md, "run.json"). This script gathers every such line under a pipeline root, from both
places, groups repeats by the 'tried' text, and writes PAPERCUTS-ALL.md there. It reads no folder named `private`
and not the Coach's folder (`coach/` at the root: the Coach's count scripts keep copies of run files there, and a
copy would count a line twice). Run: python3 -I papercuts.py <pipeline-root>
"""
import json, os, re, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # run with python3 -I
import gates as G  # noqa: E402  (safe_path: the root is agent-chosen)

# A papercut line is "- tried: ... | expected: ... | happened: ... | fix: ...". It is split with str.find, not a regex:
# each field ends at the first '|' that is followed (after spaces) by the next label, as the old lazy regex read it.
_LABELS = ('expected:', 'happened:', 'fix:')


def parse(line):
    """The four fields of a papercut line, or None."""
    s = line[:-1] if line.endswith('\n') else line
    t = s.lstrip()
    if not t.startswith('-'):
        return None
    t = t[1:].lstrip()
    if t[:6].lower() != 'tried:':
        return None
    rest, fields = t[6:], []
    for label in _LABELS:
        i = rest.find('|')
        while i != -1 and rest[i + 1:].lstrip()[:len(label)].lower() != label:
            i = rest.find('|', i + 1)
        if i == -1:
            return None
        fields.append(rest[:i])
        rest = rest[i + 1:].lstrip()[len(label):]
    tried, exp, hap = (f.strip() for f in fields)
    return {'tried': tried, 'exp': exp, 'hap': hap, 'fix': rest.lstrip()}


RUN_KEY = 'papercuts'      # the list in a Hunter's run.json, as agents/hunter.md names it
SKIP_DIRS = ('node_modules', '.git', 'private')


def run_json_lines(path):
    """(lines, problem). The papercut strings of one run.json. A file that does not parse, or a `papercuts` value
    that is not a list, gives no lines and a problem text; a file with no `papercuts` key gives neither."""
    try:
        with open(path, errors='ignore') as f:
            data = json.load(f)
    except (OSError, ValueError):
        return [], 'does not parse'
    if not isinstance(data, dict) or RUN_KEY not in data:
        return [], ''
    lines = data[RUN_KEY]
    if not isinstance(lines, list):
        return [], f'`{RUN_KEY}` is not a list'
    return lines, ''


def collect(root):
    groups, bad = defaultdict(list), []

    def add(rel, n, line):
        g = parse(line)
        if g:
            key = re.sub(r'\s+', ' ', g['tried'].lower()).strip()   # the whole text: no cut, so no two merge
            groups[key].append((rel, n, g))
        else:
            bad.append(f'{rel}:{n}')

    for d, dirs, fs in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and not (d == root and x == 'coach'))
        rel_dir = os.path.relpath(d, root)
        if 'PAPERCUTS.md' in fs:
            p = os.path.join(d, 'PAPERCUTS.md')
            for n, l in enumerate(open(p, errors='ignore'), 1):
                if not l.strip() or l.lstrip().startswith('#'):
                    continue
                add(os.path.relpath(p, root), n, l)
        if 'run.json' in fs:
            rel = os.path.normpath(os.path.join(rel_dir, 'run.json'))
            lines, problem = run_json_lines(os.path.join(d, 'run.json'))
            if problem:
                bad.append(f'{rel}: {problem}')
            for n, l in enumerate(lines, 1):       # n is the place in the list, from 1
                if not isinstance(l, str):
                    bad.append(f'{rel}:{RUN_KEY}[{n}]')
                    continue
                t = l.strip()
                add(f'{rel} {RUN_KEY}', n, t if t.startswith('-') else '- ' + t)
    return groups, bad


def main():
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]):
        sys.exit('usage: papercuts.py <pipeline-root>')
    try:
        root = G.safe_path(sys.argv[1])
    except G.GateError as e:
        sys.exit(f'papercuts: {e}')
    groups, bad = collect(root)
    out = ['# Papercuts (collected)', '']
    for key, items in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        g = items[0][2]
        out.append(f'## x{len(items)}: {g["tried"]}')
        out.append(f'- expected: {g["exp"]}\n- happened: {g["hap"]}\n- fix: {g["fix"]}')
        out += [f'- seen: {p}:{n}' for p, n, _ in items]
        out.append('')
    if bad:
        out += ['## Lines not in the papercut shape', *[f'- {b}' for b in bad]]
    open(os.path.join(root, 'PAPERCUTS-ALL.md'), 'w').write('\n'.join(out) + '\n')
    print(f'papercuts: {sum(map(len, groups.values()))} lines in {len(groups)} groups; {len(bad)} malformed')


if __name__ == '__main__':
    main()
