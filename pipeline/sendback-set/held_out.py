#!/usr/bin/env python3
"""List which send-back-set items are cited (#NNNN) in the loop briefs, i.e. taught, not held out."""
import json, os, re
S = os.path.dirname(os.path.abspath(__file__))
# Briefs folder: BRIEFS if set, else the kit layout (pipeline/briefs), else the private run layout.
B = os.environ.get('BRIEFS') or next((p for p in (os.path.join(S, '..', 'briefs'), os.path.join(S, '..', 'fixes-20261126-pipeline'))
                                     if os.path.isdir(p)), os.path.join(S, '..', 'briefs'))
briefs = {f: open(os.path.join(B, f), errors='ignore').read() for f in os.listdir(B) if f.endswith('-BRIEF.md')}
for it in json.load(open(os.path.join(S, 'MANIFEST.json')))['items']:
    n = int(it['pr'])   # a PR number; an int keeps the pattern a literal '#1234'
    hits = [f for f, t in briefs.items() if re.search(rf'#{n}\b', t)]
    print(f'#{it["pr"]} {it["role"]:8} {"TAUGHT in " + ", ".join(sorted(hits)) if hits else "held out"}')
