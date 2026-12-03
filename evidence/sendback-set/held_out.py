#!/usr/bin/env python3
"""List which send-back-set items are cited (#NNNN) in the loop's prompts, i.e. taught, not held out.

Usage: python3 -I held_out.py [--prompts]
Prompts read, first that applies:
  1. --prompts: the v0.9 prompts, agents/*.md and agents/methods/*.md in the kit, whatever else is there.
  2. $BRIEFS, when set: every *-BRIEF.md in that folder (a set folder that does not exist is an error).
  3. An old briefs folder, when one is there (the private run layout; the kit's own pipeline/briefs folder left
     the tree when the v0.9 prompts replaced it).
  4. No briefs folder, which is the case in the kit: the v0.9 prompts, as in 1.
Prints one line per test-set item (taught in which prompts, or held out), then one line per prompt (which items it
cites). A citation is the PR number as '#1234'; a prompt that teaches an item's lesson without its number is not seen.
"""
import glob, json, os, sys

S = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.normpath(os.path.join(S, '..', '..'))
OLD_BRIEFS = (os.path.join(KIT, 'pipeline', 'briefs'), os.path.join(S, '..', 'briefs'),
              os.path.join(S, '..', 'fixes-20261126-pipeline'))


def cites(text, n):
    """True when text has '#<n>' not followed by a letter, digit or '_' (the old r'#n\\b'), without a regex."""
    tag, i = f'#{n}', text.find(f'#{n}')
    while i != -1:
        j = i + len(tag)
        if j == len(text) or not (text[j].isalnum() or text[j] == '_'):
            return True
        i = text.find(tag, i + 1)
    return False


def _read(path):
    with open(path, errors='ignore') as f:
        return f.read()


def prompts(briefs=None, old=OLD_BRIEFS, kit=KIT, v09=False):
    """(what was read, {prompt name: text}). briefs: the BRIEFS setting, or None. v09: skip every briefs folder."""
    folder = None if v09 else (briefs or next((p for p in old if os.path.isdir(p)), None))
    if folder:
        if not os.path.isdir(folder):
            raise SystemExit(f'held_out.py: BRIEFS folder {folder!r} does not exist')
        return f'briefs in {folder}', {f: _read(os.path.join(folder, f)) for f in sorted(os.listdir(folder))
                                       if f.endswith('-BRIEF.md')}
    files = sorted(glob.glob(os.path.join(kit, 'agents', '*.md')) + glob.glob(os.path.join(kit, 'agents', 'methods', '*.md')))
    return 'v0.9 prompts (agents/*.md, agents/methods/*.md)', {os.path.relpath(p, kit): _read(p) for p in files}


def report(items, texts):
    """(one line per item, one line per prompt)."""
    per_item, per_prompt = [], {name: [] for name in texts}
    for it in items:
        n = int(it['pr'])   # a PR number; an int keeps the pattern a literal '#1234'
        hits = sorted(name for name, t in texts.items() if cites(t, n))
        for name in hits:
            per_prompt[name].append(f'#{n}')
        per_item.append(f'#{it["pr"]} {it["role"]:8} {"TAUGHT in " + ", ".join(hits) if hits else "held out"}')
    return per_item, [f'{name}: {"cites " + ", ".join(c) if c else "cites none"}' for name, c in sorted(per_prompt.items())]


def main(argv):
    if [a for a in argv if a != '--prompts']:
        raise SystemExit(__doc__)
    what, texts = prompts(os.environ.get('BRIEFS'), v09='--prompts' in argv)
    if not texts:
        raise SystemExit(f'held_out.py: no prompt files found ({what})')
    with open(os.path.join(S, 'MANIFEST.json')) as f:
        items = json.load(f)['items']
    per_item, per_prompt = report(items, texts)
    print(f'Read {len(texts)} {what}.')
    print('\n'.join(per_item))
    print('\nPer prompt:')
    print('\n'.join(per_prompt))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
