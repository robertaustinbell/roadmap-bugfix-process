#!/usr/bin/env python3
"""Collect agent papercuts (2026-11-29, idea from Uber's skill-evals post; Austin approved).

Agents append one line per tool/doc/check misbehaviour to <slug>/PAPERCUTS.md:
    - tried: ... | expected: ... | happened: ... | fix: ...
This script gathers every such line under a pipeline root, groups repeats by the 'tried' text,
and writes PAPERCUTS-ALL.md there. Run: python3 -I papercuts.py <pipeline-root>
"""
import os, re, sys
from collections import defaultdict

LINE = re.compile(r'^\s*-\s*tried:\s*(?P<tried>.*?)\s*\|\s*expected:\s*(?P<exp>.*?)\s*\|\s*happened:\s*(?P<hap>.*?)\s*\|\s*fix:\s*(?P<fix>.*)$', re.I)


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
                m = LINE.match(l)
                if m:
                    key = re.sub(r'\s+', ' ', m['tried'].lower()).strip()[:80]
                    groups[key].append((os.path.relpath(p, root), n, m.groupdict()))
                else:
                    bad.append(f'{os.path.relpath(p, root)}:{n}')
    return groups, bad


def main():
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]):
        sys.exit('usage: papercuts.py <pipeline-root>')
    root = sys.argv[1]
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
