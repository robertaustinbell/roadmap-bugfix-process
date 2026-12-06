#!/usr/bin/env python3
"""Whether a run's repo profile holds every field of the template. Standard library only.

    profile_check.py --run <run id>
        checks $STATE_DIR/runs/<run id>/REPO-PROFILE.md: prints one line per problem and exits 1, or prints
        `profile ok: N fields` and exits 0. It takes a run id, never a path.

The fields are the numbered headings (`## 1. Clone and worktrees` ...) of the template in docs/repo-profile.md,
read from that page each time, so the check follows the page; a template of fewer than 14 fields is itself a
problem (MIN_FIELDS), so a page cut short cannot shorten the check. A field is whole when its heading is in the
profile, written as the template writes it, outside a fenced block, and the text under it, up to the next heading,
is neither empty, nor `N/A` without a reason, nor only a placeholder word (TBD, TODO ...), nor the template's own
placeholder text left as it is. Empty means no letter or digit once HTML comments and the fence lines are taken
out: a body of only `<!-- ... -->`, an empty fenced block or `-` is empty. A fenced block opened with ``` closes
only on a line of ``` (as many or more, nothing after them), and one opened with ~~~ only on ~~~. `scripts/loop.py run-role` runs this
check before it starts any role of a run (--run) and starts none while a field is missing.
Why: in self-run R20261205-4 an edit of the run's profile cut fields 6 to 14, and the roles started over the next
2.5 hours read fields 1 to 5 only.
"""
import os
import re
import sys

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_DOC = os.path.join(KIT, 'docs', 'repo-profile.md')
# A field heading: two hashes, the field's number and its title. The title group starts at the one space or tab
# after the dot, so no two parts can take the same characters and a line is read in linear time
# (tests/test_profile_check.py has a timing row); callers strip the title.
HEADING = re.compile(r'##[ \t]+(\d{1,3})\.([ \t][^\n]*)')
FENCE = re.compile(r'[ \t]{0,3}(`{3,}|~{3,})(.*)')    # a fence line: its run of ` or ~, and what follows it
LEVEL = re.compile(r'#{1,2}[ \t]')            # a heading of level 1 or 2 ends a field; ### and deeper do not
NA = re.compile(r'N/A(?![A-Za-z0-9])', re.I)
WORD = re.compile(r'[^\W_]')     # a letter or a digit: an N/A reason holds at least one
WORDS = re.compile(r'[^\W_]+')
PROFILE_NAME = 'REPO-PROFILE.md'
RUN_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}')   # as scripts/loop.py
MIN_FIELDS = 14                  # the template's fields when this check was written: fewer means the page was cut
PLACEHOLDER_WORDS = frozenset(('tbd', 'tba', 'tbc', 'todo', 'fixme', 'xxx'))   # words that stand for text to come


def _fence(line, open_run):
    """The fence state after line: open_run is the run of ` or ~ that opened the block the line is in, '' outside
    one. A fence line outside opens a block; inside, only a run of the same character, at least as long, with
    nothing after it, closes it."""
    m = FENCE.match(line)
    if not m:
        return open_run
    run, rest = m.group(1), m.group(2)
    if not open_run:
        return run
    if run[0] == open_run[0] and len(run) >= len(open_run) and not rest.strip():
        return ''
    return open_run


def _content(body):
    """body without its HTML comments (one never closed runs to the end) and without its fence lines."""
    kept, i = [], 0
    while True:
        j = body.find('<!--', i)
        if j < 0:
            kept.append(body[i:])
            break
        kept.append(body[i:j])
        k = body.find('-->', j + 4)      # the comment's text starts after <!--
        if k < 0:
            break
        i = k + 3
    return '\n'.join(l for l in ''.join(kept).splitlines() if not FENCE.match(l)).strip()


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
    block, run = [], ''
    for l in lines[start + 1:]:
        after = _fence(l, run)
        if run and not after:
            break                       # the line that closes the template's block
        if not run and after:
            run = after                 # the line that opens it
            continue
        if run:
            block.append(l)
    return [(n, title, body) for n, title, body in _sections(block, fences=False)]


def _sections(lines, fences=True):
    """(number, title, body) for each field heading in lines, in order; a heading inside a fenced block is not one
    when fences is True. The body runs to the next heading of level 1 or 2 (`# ` or `## `), outside a fence."""
    out, cur, body, run = [], None, [], ''
    for l in lines:
        before = run
        if fences:
            run = _fence(l, run)
        if not before and not run and LEVEL.match(l):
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
    if len(fields) < MIN_FIELDS:
        return [f'the template in {TEMPLATE_DOC} names {len(fields)} field(s); it holds at least {MIN_FIELDS}']
    have = {}
    for n, title, body in _sections(profile_text.splitlines()):
        have.setdefault((n, _norm(title)), body)
    out = []
    for n, title, placeholder in fields:
        name = f'field {n} ({title})'
        body = have.get((n, _norm(title)))
        if body is None:
            out.append(f'{name}: missing (no heading `## {n}. {title}`)')
            continue
        content = _content(body)
        words = WORDS.findall(content.casefold())
        if not words:
            out.append(f'{name}: empty')
        elif all(w in PLACEHOLDER_WORDS for w in words):
            out.append(f'{name}: only a placeholder such as TBD or TODO')
        elif NA.match(content) and all(w in PLACEHOLDER_WORDS for w in WORDS.findall(content[3:].casefold())):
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


def _loop_settings():
    """Fill unset settings from the kit's loop.env (scripts/loopenv.py), as scripts/loop.py does."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import loopenv
    loopenv.load()
    return loopenv


def main(argv):
    """python3 scripts/profile_check.py --run <run id>: checks $STATE_DIR/runs/<run id>/REPO-PROFILE.md, the file
    loop.py run-role checks. Only a run id is taken, never a path, so the command reads a run's profile and nothing
    else."""
    if len(argv) != 2 or argv[0] != '--run' or not RUN_ID.fullmatch(argv[1]):
        print('usage: profile_check.py --run <run id>', file=sys.stderr)
        return 2
    _loop_settings()
    sd = os.environ.get('STATE_DIR')
    if not sd:
        print('refused: STATE_DIR is not set (loop.env)', file=sys.stderr)
        return 2
    runs = os.path.realpath(os.path.join(sd, 'runs'))
    path = os.path.realpath(os.path.join(runs, argv[1], PROFILE_NAME))
    if not path.startswith(runs + os.sep):     # a link inside the run folder that leads out of it
        print(f'refused: the profile of run {argv[1]} is not inside {runs}', file=sys.stderr)
        return 2
    found = check(path)
    for p in found:
        print(f'MISSING: {p}')
    if found:
        return 1
    with open(TEMPLATE_DOC, encoding='utf-8') as f:
        print(f'profile ok: {len(template_fields(f.read()))} fields')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
