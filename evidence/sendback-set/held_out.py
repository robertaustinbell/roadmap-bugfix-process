#!/usr/bin/env python3
"""List which send-back-set items are cited (#NNNN) in the loop briefs, i.e. taught, not held out."""
import json, os
S = os.path.dirname(os.path.abspath(__file__))
# Briefs folder: BRIEFS if set, else the kit layout (pipeline/briefs), else the private run layout.
B = os.environ.get('BRIEFS') or next((p for p in (os.path.join(S, '..', '..', 'pipeline', 'briefs'), os.path.join(S, '..', 'briefs'), os.path.join(S, '..', 'fixes-20261126-pipeline'))
                                     if os.path.isdir(p)), os.path.join(S, '..', 'briefs'))
def cites(text, n):
    """True when text has '#<n>' not followed by a letter, digit or '_' (the old r'#n\b'), without a regex."""
    tag, i = f'#{n}', text.find(f'#{n}')
    while i != -1:
        j = i + len(tag)
        if j == len(text) or not (text[j].isalnum() or text[j] == '_'):
            return True
        i = text.find(tag, i + 1)
    return False


briefs = {f: open(os.path.join(B, f), errors='ignore').read() for f in os.listdir(B) if f.endswith('-BRIEF.md')}
for it in json.load(open(os.path.join(S, 'MANIFEST.json')))['items']:
    n = int(it['pr'])   # a PR number; an int keeps the pattern a literal '#1234'
    hits = [f for f, t in briefs.items() if cites(t, n)]
    print(f'#{it["pr"]} {it["role"]:8} {"TAUGHT in " + ", ".join(sorted(hits)) if hits else "held out"}')
