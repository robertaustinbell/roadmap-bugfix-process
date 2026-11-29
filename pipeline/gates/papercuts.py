#!/usr/bin/env python3
"""Collect agent papercuts (2026-11-29, idea from Uber's skill-evals post; Austin approved).

Agents append one line per tool/doc/check misbehaviour to <slug>/PAPERCUTS.md:
    - tried: ... | expected: ... | happened: ... | fix: ...
This script gathers every such line under a pipeline root, groups repeats by the 'tried' text,
and writes PAPERCUTS-ALL.md there. Run: python3 -I papercuts.py <pipeline-root>
"""
import os, re, sys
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


def collect(root):
    groups, bad = defaultdict(list), []
    for d, _, fs in os.walk(root):
        if 'node_modules' in d or '/.git' in d:
            continue
        if 'PAPERCUTS.md' in fs:
            p = os.path.join(d, 'PAPERCUTS.md')
            for n, l in enumerate(open(p, errors='ignore'), 1):
                if not l.strip() or l.lstrip().startswith('#'):
                    continue
                g = parse(l)
                if g:
                    key = re.sub(r'\s+', ' ', g['tried'].lower()).strip()[:80]
                    groups[key].append((os.path.relpath(p, root), n, g))
                else:
                    bad.append(f'{os.path.relpath(p, root)}:{n}')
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
