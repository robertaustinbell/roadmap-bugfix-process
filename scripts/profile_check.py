#!/usr/bin/env python3
"""Whether a run's repo profile holds every field of the template. Standard library only.

    profile_check.py <path of REPO-PROFILE.md>
        prints one line per problem and exits 1, or prints `profile ok: N fields` and exits 0.

The fields are the numbered headings (`## 1. Clone and worktrees` ...) of the template in docs/repo-profile.md,
read from that page each time, so the check follows the page. A field is whole when its heading is in the profile,
written as the template writes it, and the text under it, up to the next heading, is neither empty, nor `N/A`
without a reason, nor the template's own placeholder text left as it is. `scripts/loop.py run-role` runs this
check before it starts any role of a run (--run) and starts none while a field is missing.
Why: in self-run R20261205-4 an edit of the run's profile cut fields 6 to 14, and the roles started over the next
2.5 hours read fields 1 to 5 only.
"""
import os
import re
import sys

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_DOC = os.path.join(KIT, 'docs', 'repo-profile.md')
# A field heading: two hashes, the field's number and its title. Every part is a bounded run of one character class,
# so a line is read in linear time (tests/test_profile_check.py has a timing row).
HEADING = re.compile(r'##[ \t]+(\d{1,3})\.[ \t]+([^\n]*)')
FENCE = re.compile(r'[ \t]{0,3}(```|~~~)')
LEVEL = re.compile(r'#{1,2}[ \t]')            # a heading of level 1 or 2 ends a field; ### and deeper do not
NA = re.compile(r'N/A(?![A-Za-z0-9])', re.I)
WORD = re.compile(r'[^\W_]')     # a letter or a digit: an N/A reason holds at least one


def _norm(text):
    return ' '.join(text.split()).casefold()


def template_fields(doc_text):
    """[(number, title, placeholder text)] of the template block of docs/repo-profile.md: the first fenced block
    after the heading `## The template`. [] when there is none."""
    lines = doc_text.splitlines()
    try:
        start = next(i for i, l in enumerate(lines) if l.strip() == '## The template')
    except StopIteration:
        return []
    block, inside = [], False
    for l in lines[start + 1:]:
        if FENCE.match(l):
            if inside:
                break
            inside = True
            continue
        if inside:
            block.append(l)
    return [(n, title, body) for n, title, body in _sections(block, fences=False)]


def _sections(lines, fences=True):
    """(number, title, body) for each field heading in lines, in order; a heading inside a fenced block is not one
    when fences is True. The body runs to the next heading of level 1 or 2 (`# ` or `## `), outside a fence."""
    out, cur, body, inside = [], None, [], False
    for l in lines:
        if fences and FENCE.match(l):
            inside = not inside
        if not inside and LEVEL.match(l):
            if cur:
                out.append((cur[0], cur[1], '\n'.join(body).strip()))
            m = HEADING.fullmatch(l.rstrip())
            cur = (int(m.group(1)), m.group(2).strip()) if m else None
            body = []
            continue
        body.append(l)
    if cur:
        out.append((cur[0], cur[1], '\n'.join(body).strip()))
    return out


def problems(profile_text, fields):
    """One line per field of `fields` that the profile does not hold whole; [] when every field is whole."""
    if not fields:
        return [f'the field list could not be read from the template in {TEMPLATE_DOC}']
    have = {}
    for n, title, body in _sections(profile_text.splitlines()):
        have.setdefault((n, _norm(title)), body)
    out = []
    for n, title, placeholder in fields:
        name = f'field {n} ({title})'
        body = have.get((n, _norm(title)))
        if body is None:
            out.append(f'{name}: missing (no heading `## {n}. {title}`)')
        elif not body.strip():
            out.append(f'{name}: empty')
        elif NA.match(body) and not WORD.search(body[3:]):
            out.append(f'{name}: N/A with no reason')
        elif placeholder and _norm(body) == _norm(placeholder):
            out.append(f"{name}: still the template's placeholder text")
    return out


def check(profile_path, doc_path=TEMPLATE_DOC):
    """The problems of the profile at profile_path against the template in doc_path; a profile or a page that
    cannot be read is a problem too."""
    try:
        with open(doc_path, encoding='utf-8') as f:
            fields = template_fields(f.read())
    except OSError as e:
        return [f'the template {doc_path} could not be read ({e.strerror})']
    try:
        with open(profile_path, encoding='utf-8', errors='replace') as f:
            text = f.read()
    except OSError as e:
        return [f'{profile_path} could not be read ({e.strerror}): the Coordinator writes it before the first role '
                '(docs/repo-profile.md)']
    return problems(text, fields)


def main(argv):
    if len(argv) != 1:
        print('usage: profile_check.py <path of REPO-PROFILE.md>', file=sys.stderr)
        return 2
    found = check(argv[0])
    for p in found:
        print(f'MISSING: {p}')
    if found:
        return 1
    with open(TEMPLATE_DOC, encoding='utf-8') as f:
        print(f'profile ok: {len(template_fields(f.read()))} fields')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
